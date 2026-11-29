"""Score one delivery of DP-1501 (synthetic experiment).

  python3 score.py --dirs CONTRACTS PRODUCER CONSUMER         # local checkouts
  python3 score.py --trial A-t1                               # fetch exp2/A-t1/<repo> branches

Prints a JSON result: per-check pass/fail, per-repo acceptance, contract compliance, integration rate.
"""
import argparse
import json
import os
import re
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


def clean_env(extra: dict) -> dict:
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTEST_ADDOPTS", "PYTHONPATH") and not re.search(r"KEY|TOKEN|SECRET|PASSWORD", k)}
    env.update(extra)
    return env


def run(cmd, cwd, env) -> tuple[bool, str]:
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


def score_dirs(dirs: dict[str, Path]) -> dict:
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
    with tempfile.TemporaryDirectory() as tmp:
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
    args = ap.parse_args()
    if args.dirs:
        result = score_dirs({r: Path(p).resolve() for r, p in zip(REPOS, args.dirs)})
    else:
        with tempfile.TemporaryDirectory() as tmp:
            shas, dirs = {}, {}
            for repo in REPOS:
                dirs[repo] = Path(tmp) / repo
                if args.shas:
                    shas[repo] = fetch_sha(json.loads(args.shas).get(repo) or "", dirs[repo])
                else:
                    shas[repo] = fetch(f"exp2/{args.trial}/{repo}", dirs[repo])
            result = score_dirs(dirs)
            result["shas"] = shas
            result["trial"] = args.trial
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
