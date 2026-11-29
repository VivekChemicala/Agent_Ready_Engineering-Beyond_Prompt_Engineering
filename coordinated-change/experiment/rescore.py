"""Re-score every trial from the commit SHAs its agents reported (not branch heads).

Workflow resumes after quota pauses re-ran score.py against the then-current branch heads, so the in-run
review_rounds can describe later commits than the round they are labelled with. This replays the delivery
sequence from runs/<trial>.json: implementation, then each orchestrator fix round, then each review round.
Writes runs/<trial>.rescored.json.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
REPO_ROOT = HERE.parents[1]
REPOS = ["platform-contracts", "metadata-graph", "query-gateway"]


def score(shas):
    p = subprocess.run([sys.executable, str(HERE / "score.py"), "--trial", "x", "--shas", json.dumps(shas)],
                       capture_output=True, text=True, timeout=900)
    if p.returncode:
        raise RuntimeError(f"score.py failed: {p.stderr[-2000:]}")
    r = json.loads(p.stdout)
    return {k: r[k] for k in ("accepted", "failed", "per_repo", "contract_compliance", "integration", "shas")}


def on_branch(trial, repo, sha):  # same rule as workflow.score: only commits on the repo's own trial branch count
    return subprocess.run(["git", "merge-base", "--is-ancestor", sha, f"origin/exp2/{trial}/{repo}"],
                          cwd=REPO_ROOT, capture_output=True).returncode == 0


def repo_of(label):
    m = re.match(r"[ABC]-t\d/(?:impl|orchfix|review)/([\w-]+)", label)
    return m.group(1) if m else None


def stage_of(label):
    m = re.match(r"[ABC]-t\d/(impl|orchfix|review)/[\w-]+(?:/r(\d+))?", label)
    return (m.group(1), int(m.group(2) or 0)) if m else (None, None)


def main():
    subprocess.run(["git", "fetch", "-q", "origin", "+refs/heads/exp2/*:refs/remotes/origin/exp2/*"],
                   cwd=REPO_ROOT, check=True)
    for path in sorted((HERE / "runs").glob("?-t?.json")):
        rec = json.loads(path.read_text())
        state, stages = {}, []
        groups: dict[tuple, dict] = {}
        for a in rec["agents"]:
            stage, rnd = stage_of(a["label"])
            if stage and a["output"].get("commit_sha"):
                repo, sha = repo_of(a["label"]), a["output"]["commit_sha"]
                groups.setdefault((stage, rnd), {})[repo] = sha if on_branch(rec["trial"], repo, sha) else ""
        order = sorted(groups, key=lambda k: ({"impl": 0, "orchfix": 1, "review": 2}[k[0]], k[1]))
        for key in order:
            state.update(groups[key])
            stages.append({"after": f"{key[0]}" + ("" if key[0] == "impl" else f"/r{key[1]}"),
                           **score(dict(state))})
        out = {"trial": rec["trial"], "arm": rec["arm"], "stages": stages}
        path.with_suffix(".rescored.json").write_text(json.dumps(out, indent=2))
        print(rec["trial"], [(s["after"], s["accepted"], len(s["failed"])) for s in stages])


if __name__ == "__main__":
    main()
