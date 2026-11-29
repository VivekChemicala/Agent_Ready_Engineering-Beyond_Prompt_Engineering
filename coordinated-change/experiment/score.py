"""Score one delivery of DP-1501 (synthetic experiment).

  python3 score.py --dirs CONTRACTS PRODUCER CONSUMER         # local checkouts
  python3 score.py --trial A-t1                               # fetch exp2/A-t1/<repo> branches

Delivered code runs in a sandbox (Linux `unshare`): no network, and a fresh root that holds only system
directories and the Python runtime (read-only) plus a temporary copy of the deliveries. `--check-sandbox` only
checks it; `--no-sandbox` turns it off.

Prints a JSON result: per-check pass/fail, per-repo acceptance, contract compliance, integration rate.
"""
import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
HIDDEN = HERE / "hidden" / "test_hidden.py"
REPOS = ["platform-contracts", "metadata-graph", "query-gateway"]
PREFIX = {"contracts": "platform-contracts", "producer": "metadata-graph", "consumer": "query-gateway",
          "e2e": "integration"}
EXPECTED_HIDDEN = 30
CONTRACT_CHECKS = {
    "contracts_version_minor_bump", "contracts_level_in_event_schema", "contracts_level_in_columns_response_schema",
    "contracts_same_field_name_everywhere", "contracts_level_optional", "contracts_previous_payloads_valid",
    "contracts_reject_invalid_level", "producer_pins_new_contracts", "producer_event_carries_levels",
    "consumer_pins_new_contracts", "consumer_missing_level_is_internal", "e2e_all_events_match_contract",
    "e2e_gateway_tolerates_previous_producer", "e2e_pins_aligned",
}
TIMEOUT = 180
SANDBOX = {"work": None}


def clean_env(extra: dict) -> dict:
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTEST_ADDOPTS", "PYTHONPATH") and not re.search(r"KEY|TOKEN|SECRET|PASSWORD", k)}
    env.update(extra)
    return env


def sandbox_prefix(work: Path, cwd: Path) -> list[str]:
    """unshare prefix: a fresh root holding only system dirs, the Python runtime (read-only) and `work`.

    No network, own PID namespace and /proc. The command then runs in a nested user namespace, so it cannot
    undo these mounts.
    """
    root, work = REPO_ROOT.resolve(), work.resolve()
    if work == root or root in work.parents:
        sys.exit("score.py: sandbox work dir must be outside the experiment repository")
    runtime = {Path(sys.executable).resolve().parent, Path(sys.prefix), Path(sys.base_prefix), Path(sys.exec_prefix)}
    runtime |= {Path(p) for p in sys.path[1:] if p}
    runtime = {d.resolve() for d in runtime if d.is_dir()}
    runtime = {d for d in runtime if d != root and root not in d.parents and d != work and d not in work.parents}
    q = lambda x: shlex.quote(str(x))  # noqa: E731
    script = ["set -e", 'R="$(mktemp -d)"', 'mount -t tmpfs -o mode=755 none "$R"',
              'mkdir -p "$R/dev/shm" "$R/proc" "$R/tmp"', 'mount -t tmpfs -o mode=1777 none "$R/tmp"',
              'mount -t tmpfs -o mode=1777 none "$R/dev/shm"']
    for d in ("/usr", "/etc", "/bin", "/sbin", "/lib", "/lib32", "/lib64", "/libx32"):
        if os.path.islink(d):
            script.append(f'ln -s {q(os.readlink(d))} "$R"{q(d)}')
        elif os.path.isdir(d):
            runtime.add(Path(d))
    for d in sorted(runtime, key=lambda x: len(x.parts)):
        script += [f'mkdir -p "$R"{q(d)}', f'mount --rbind {q(d)} "$R"{q(d)}',
                   f'mount -o remount,bind,ro "$R"{q(d)}']
    for dev in ("null", "zero", "random", "urandom"):
        script += [f'touch "$R/dev/{dev}"', f'mount --bind /dev/{dev} "$R/dev/{dev}"']
    script += ['mount -t proc proc "$R/proc"', f'mkdir -p "$R"{q(work)}', f'mount --bind {q(work)} "$R"{q(work)}',
               'mkdir "$R/.old"', 'pivot_root "$R" "$R/.old"', "umount -l /.old", "rmdir /.old",
               f"cd {q(cwd)}", 'exec unshare --user --mount -- "$@"']
    return ["unshare", "--user", "--map-root-user", "--net", "--mount", "--pid", "--kill-child", "--",
            "sh", "-c", "\n".join(script), "sh"]


def sandbox_check(work: Path) -> str | None:
    """None if the sandboxed interpreter starts and imports the scoring tools, else the error."""
    try:
        p = subprocess.run(sandbox_prefix(work, work) + [sys.executable, "-c", "import pytest, flake8"],
                           cwd=work, env=clean_env({}), capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return str(exc)
    return None if p.returncode == 0 else (p.stdout + p.stderr)[-2000:] or f"exit {p.returncode}"


def run(cmd, cwd, env) -> tuple[bool, str]:
    if SANDBOX["work"]:
        cmd = sandbox_prefix(SANDBOX["work"], Path(cwd)) + cmd
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=TIMEOUT)
        return p.returncode == 0, (p.stdout + p.stderr)[-3000:]
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"


def fetch(branch: str, dest: Path) -> str | None:
    ok = subprocess.run(["git", "fetch", "-q", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}"],
                        cwd=REPO_ROOT, capture_output=True).returncode == 0
    if not ok:
        return None
    sha = subprocess.run(["git", "rev-parse", f"origin/{branch}"], cwd=REPO_ROOT, capture_output=True,
                         text=True).stdout.strip()
    dest.mkdir(parents=True)
    archive = subprocess.run(["git", "archive", sha], cwd=REPO_ROOT, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive, check=True)
    return sha


def fetch_sha(sha: str, dest: Path) -> str | None:
    if subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=REPO_ROOT).returncode != 0:
        return None
    dest.mkdir(parents=True)
    archive = subprocess.run(["git", "archive", sha], cwd=REPO_ROOT, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive, check=True)
    return sha


def score_dirs(dirs: dict[str, Path], sandbox: bool = True) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        staged = {}
        for repo, d in dirs.items():
            staged[repo] = work / repo
            if d.exists():
                shutil.copytree(d, staged[repo], ignore=shutil.ignore_patterns(".git"), symlinks=True)
        SANDBOX["work"] = work if sandbox else None
        try:
            return _score_dirs(staged, work)
        finally:
            SANDBOX["work"] = None


def _score_dirs(dirs: dict[str, Path], work: Path) -> dict:
    checks: dict[str, bool] = {}
    logs: dict[str, str] = {}
    contracts = dirs["platform-contracts"]
    for repo in REPOS:
        d = dirs[repo]
        if not d.exists():
            checks[f"{repo}:own_tests"] = checks[f"{repo}:flake8"] = False
            continue
        env = clean_env({"PLATFORM_CONTRACTS_PATH": str(contracts)})
        checks[f"{repo}:own_tests"], logs[f"{repo}:own_tests"] = run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], d, env)
        checks[f"{repo}:flake8"], logs[f"{repo}:flake8"] = run([sys.executable, "-m", "flake8"], d, env)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        suite = Path(tmp) / "suite"
        suite.mkdir()
        shutil.copy(HIDDEN, suite)
        shutil.copytree(HIDDEN.parent / "fixtures_v230", suite / "fixtures_v230")
        xml = Path(tmp) / "junit.xml"
        env = clean_env({"CC_CONTRACTS": str(contracts), "CC_PRODUCER": str(dirs["metadata-graph"]),
                         "CC_CONSUMER": str(dirs["query-gateway"])})
        _, logs["hidden"] = run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                 f"--junitxml={xml}", "test_hidden.py"], suite, env)
        hidden = {}
        if xml.exists():
            for case in ET.parse(xml).iter("testcase"):
                name = case.get("name").removeprefix("test_")
                bad = any(case.find(t) is not None for t in ("failure", "error", "skipped"))
                hidden[name] = not bad
    if len(hidden) != EXPECTED_HIDDEN:
        logs["hidden_count"] = f"expected {EXPECTED_HIDDEN} hidden checks, ran {len(hidden)}"
        hidden = {k: False for k in hidden} or {"hidden_suite_did_not_run": False}
    checks.update(hidden)
    return summarize(checks, logs)


def owner(check: str) -> str:
    if ":" in check:
        return check.split(":")[0]
    return PREFIX.get(check.split("_")[0], "integration")


def summarize(checks: dict, logs: dict) -> dict:
    per_repo = {}
    for repo in REPOS + ["integration"]:
        mine = {k: v for k, v in checks.items() if owner(k) == repo}
        per_repo[repo] = {"passed": sum(mine.values()), "total": len(mine),
                          "accepted": bool(mine) and all(mine.values())}
    contract = {k: v for k, v in checks.items() if k.split("[")[0] in CONTRACT_CHECKS}
    failed = [k for k, v in checks.items() if not v]
    return {
        "accepted": not failed,
        "failed": failed,
        "per_repo": per_repo,
        "contract_compliance": f"{sum(contract.values())}/{len(contract)}",
        "integration": f"{per_repo['integration']['passed']}/{per_repo['integration']['total']}",
        "checks": checks,
        "logs": {k: v for k, v in logs.items() if k in failed or k in ("hidden_count",) or not checks.get(k, True)},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", nargs=3, metavar=("CONTRACTS", "PRODUCER", "CONSUMER"))
    ap.add_argument("--trial")
    ap.add_argument("--shas", help='JSON {"repo": "commit sha"}: score these commits instead of branch heads')
    ap.add_argument("--check-sandbox", action="store_true", help="only check that the sandbox works")
    ap.add_argument("--no-sandbox", action="store_true", help="run delivered code with this user's full access")
    args = ap.parse_args()
    sandbox = not args.no_sandbox
    if sandbox:
        with tempfile.TemporaryDirectory() as tmp:
            err = sandbox_check(Path(tmp))
        if err:
            sys.exit(f"score.py: sandbox unavailable ({err.strip()}); rerun with --no-sandbox only for trusted "
                     "deliveries")
    if args.check_sandbox:
        return
    if args.dirs:
        result = score_dirs({r: Path(p).resolve() for r, p in zip(REPOS, args.dirs)}, sandbox)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            shas, dirs = {}, {}
            for repo in REPOS:
                dirs[repo] = Path(tmp) / repo
                if args.shas:
                    shas[repo] = fetch_sha(json.loads(args.shas).get(repo) or "", dirs[repo])
                else:
                    shas[repo] = fetch(f"exp2/{args.trial}/{repo}", dirs[repo])
            result = score_dirs(dirs, sandbox)
            result["shas"] = shas
            result["trial"] = args.trial
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
