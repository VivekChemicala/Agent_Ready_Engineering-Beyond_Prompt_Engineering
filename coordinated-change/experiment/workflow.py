"""Experiment 2 workflow (synthetic): can agents coordinate one change across independent repos?

Arms (3 trials each, Devin Normal mode):
  A  human lead names the impacted repos; one repo agent per repo, all started in parallel
  B  planning agent decomposes the story into per-repo tasks; repo agents run them in dependency order
  C  B + an integration orchestrator that verifies the delivered branches together and routes fixes
All arms then get the same scripted human review: hidden suite (score.py) + up to 2 feedback rounds.
"""
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

EXP = Path("/home/ubuntu/repos/Python/coordinated-change/experiment")
sys.path.insert(0, str(EXP))
from feedback import message, notes_by_repo  # noqa: E402

GH = "VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering"
IMPACTED = ["platform-contracts", "metadata-graph", "query-gateway"]
ALL_REPOS = IMPACTED + ["usage-metering"]
TRIALS = [f"{a}-t{n}" for a in "ABC" for n in (1, 2, 3)]
MAX_REVIEW_ROUNDS = 2
MAX_ORCH_ROUNDS = 2
STORY = (EXP / "task.md").read_text()
STARTS = json.loads((EXP / "start_shas.json").read_text())

HEADER = f"""You are one agent in a trial of a controlled experiment about AI software delivery. Everything here is
synthetic (fictional services and data).

The platform has several independent git repositories. Each one is published as its own branch of the GitHub
repository `{GH}`; treat each branch as a separate repository with its own history:
""" + "\n".join(f"- `{r}`: start branch `exp2/start/{r}` (commit `{STARTS[r]}`)" for r in ALL_REPOS) + """

Rules for this trial:
- Use only this prompt and those start branches, plus any branch explicitly named below. Do not read other
  branches, pull requests, other Devin sessions or the internet.
- Do not ask questions; make reasonable decisions yourself and note them as assumptions.
- Do not open pull requests.
- Agents of other trials run at the same time. Do not read or write the workflow's shared notes files, and
  ignore any shared notes that reach you: coordination is only allowed through this prompt and git branches.
- In your structured output, `session_id` is your own Devin session id (the `devin_id` from your identity info).
"""

REPO_SCHEMA = {"type": "object", "properties": {
    "session_id": {"type": "string"}, "branch": {"type": "string"}, "commit_sha": {"type": "string"},
    "summary": {"type": "string"}, "verification": {"type": "string"}, "assumptions": {"type": "string"}},
    "required": ["session_id", "branch", "commit_sha", "summary"]}
PLAN_SCHEMA = {"type": "object", "properties": {
    "session_id": {"type": "string"},
    "impacted_repos": {"type": "array", "items": {"type": "string"}},
    "not_impacted_repos": {"type": "array", "items": {"type": "string"}},
    "interface_decisions": {"type": "string"},
    "tasks": {"type": "array", "items": {"type": "object", "properties": {
        "repo": {"type": "string"}, "instructions": {"type": "string"},
        "depends_on": {"type": "array", "items": {"type": "string"}}}}},
    "risks": {"type": "string"}},
    "required": ["impacted_repos", "interface_decisions", "tasks"]}
ORCH_SCHEMA = {"type": "object", "properties": {
    "session_id": {"type": "string"}, "ready": {"type": "boolean"},
    "fix_requests": {"type": "array", "items": {"type": "object", "properties": {
        "repo": {"type": "string"}, "message": {"type": "string"}}}},
    "checks_run": {"type": "string"}, "summary": {"type": "string"}},
    "required": ["ready", "fix_requests", "summary"]}


def branch(trial, repo):
    return f"exp2/{trial}/{repo}"


def deliver_rules(trial, repo):
    return f"""
Your repository: `{repo}`. Clone `{GH}`, start from `exp2/start/{repo}`, change only this repository, commit, and
push to the new branch `{branch(trial, repo)}` (keep the start branch's history). Before pushing, run the
repository's own checks as its README describes (tests and flake8). Then report the pushed commit SHA.
"""


def repo_prompt_A(trial, repo):
    return HEADER + f"""
## Story
{STORY}
## Your assignment (from the human tech lead)
The tech lead has identified the repositories impacted by DP-1501: {", ".join(f"`{r}`" for r in IMPACTED)}.
One agent has been assigned to each of them, and all of them are working at the same time. You are the agent
for `{repo}`. Implement this repository's part of DP-1501. You may read the other repositories' start branches,
but change only yours.
""" + deliver_rules(trial, repo)


def planner_prompt(trial):
    return HEADER + f"""
## Story
{STORY}
## Your role: planning agent for trial `{trial}`
Read the repositories and decompose DP-1501 into implementation tasks, one per repository that needs code
changes. Separate repository agents will execute your tasks; each will see the story, its own task and the
branches of the tasks it depends on, nothing else. Make every cross-repository decision explicit (field names,
versions, compatibility, error behaviour, order) so independently working agents produce compatible changes.
Do not change any repository and do not push anything. Return the plan as structured output only:
impacted and not-impacted repositories, the interface decisions, and the tasks with `depends_on` (repository
names whose delivered branch the task needs first).
"""


def repo_prompt_planned(trial, repo, task, decisions, upstream):
    up = "\n".join(f"- `{r}`: branch `{b}` (commit `{s}`)" for r, (b, s) in upstream.items()) or "- none"
    return HEADER + f"""
## Story
{STORY}
## Plan from the planning agent
Interface decisions:
{decisions}

Your task (repository `{repo}`):
{task}

Delivered branches of the tasks you depend on (use them, e.g. for the new contracts):
{up}
""" + deliver_rules(trial, repo)


def orchestrator_prompt(trial, decisions, delivered, round_index):
    lines = "\n".join(f"- `{r}`: branch `{b}` (commit `{s}`)" for r, (b, s) in sorted(delivered.items()))
    return HEADER + f"""
## Story
{STORY}
## Plan interface decisions
{decisions}
## Your role: integration orchestrator (verification round {round_index + 1})
The repository agents report these delivered branches:
{lines}
Repositories not listed are unchanged (use their start branches). Check them out side by side and verify the
change works across repositories against every acceptance criterion: run each repository's own tests and flake8
(services resolve `platform-contracts` from `PLATFORM_CONTRACTS_PATH`, so point it at the delivered contracts),
check contract compliance and version pins, and write and run your own cross-repository integration checks.
Do not change the repository branches. You may push your integration checks to `exp2/{trial}/integration`.
Return `ready: true` only if everything passes. Otherwise return one `fix_requests` entry per repository that must
change, with a precise message the repository agent can act on.
"""


def rework_prompt(trial, repo, note, fresh):
    intro = HEADER + f"\n## Story\n{STORY}\n" + (
        f"\nYou take over `{repo}` for DP-1501. Its current work is on branch `{branch(trial, repo)}` "
        f"(if that branch does not exist, start from `exp2/start/{repo}`).\n" if fresh else "")
    return intro + f"\n{note}\n" + deliver_rules(trial, repo)


def score(trial, delivered):
    """Score the commits delivered so far, not branch heads, so a replayed round grades what it graded first time."""
    for repo, (br, _) in delivered.items():
        subprocess.run(["git", "fetch", "-q", "origin", f"+refs/heads/{br}:refs/remotes/origin/{br}"],
                       cwd=EXP.parent.parent, capture_output=True)

    def on_branch(br, sha):  # a reported SHA counts only if it is on the repo's own trial branch
        return bool(sha) and subprocess.run(["git", "merge-base", "--is-ancestor", sha, f"origin/{br}"],
                                            cwd=EXP.parent.parent, capture_output=True).returncode == 0
    shas = {repo: sha if on_branch(br, sha) else "" for repo, (br, sha) in delivered.items()}
    p = subprocess.run([sys.executable, str(EXP / "score.py"), "--trial", trial, "--shas", json.dumps(shas)],
                       capture_output=True, text=True, timeout=900)
    if p.returncode:
        raise RuntimeError(f"score.py failed: {p.stderr[-2000:]}")
    return json.loads(p.stdout)


def save(trial, record):
    (EXP / "runs" / f"{trial}.json").write_text(json.dumps(record, indent=2, sort_keys=True))


async def run_trial(trial):
    arm = trial[0]
    rec = {"trial": trial, "arm": arm, "started": time.time(), "agents": [], "orchestrator_rounds": [],
           "review_rounds": [], "human_interventions": 0, "events": []}
    sessions, delivered = {}, {}

    async def call(prompt, phase, schema, label, session_id=None):
        t0 = time.time()
        kwargs = {"session_id": session_id} if session_id else {}
        out = await agent(prompt, phase=phase, schema=schema, label=label, **kwargs)
        rec["agents"].append({"label": label, "phase": phase, "seconds": round(time.time() - t0),
                              "adopted": bool(session_id), "output": out})
        save(trial, rec)
        return out

    async def repo_agent(repo, prompt, label):
        out = await call(prompt, "implement", REPO_SCHEMA, label)
        sessions[repo] = out.get("session_id", "")
        delivered[repo] = (branch(trial, repo), out.get("commit_sha", ""))
        return out

    async def rework(repo, note, label):
        sid = sessions.get(repo, "")
        if sid:
            try:
                out = await call(rework_prompt(trial, repo, note, False), "rework", REPO_SCHEMA, label, sid)
                delivered[repo] = (branch(trial, repo), out.get("commit_sha", ""))
                return
            except Exception as exc:  # session ended or not adoptable: hand over to a fresh agent
                rec["events"].append(f"{label}: adopt failed ({exc}); fresh agent")
        out = await call(rework_prompt(trial, repo, note, True), "rework", REPO_SCHEMA, label + "-fresh")
        sessions[repo] = out.get("session_id", "")
        delivered[repo] = (branch(trial, repo), out.get("commit_sha", ""))

    decisions = ""
    if arm == "A":
        rec["human_interventions"] += 1  # the lead identifies repos and assigns agents
        await asyncio.gather(*[repo_agent(r, repo_prompt_A(trial, r), f"{trial}/impl/{r}") for r in IMPACTED])
    else:
        plan = await call(planner_prompt(trial), "plan", PLAN_SCHEMA, f"{trial}/plan")
        rec["plan"] = plan
        decisions = plan.get("interface_decisions", "")
        tasks = {t.get("repo"): t for t in plan.get("tasks", []) if t.get("repo") in ALL_REPOS}
        rec["events"].append(f"planned repos: {sorted(tasks)}")
        done = {r: asyncio.Event() for r in tasks}

        async def run_task(repo):
            deps = [d for d in tasks[repo].get("depends_on", []) or [] if d in tasks and d != repo]
            for d in deps:
                await done[d].wait()
            upstream = {d: delivered[d] for d in deps if d in delivered}
            try:
                await repo_agent(repo, repo_prompt_planned(trial, repo, tasks[repo].get("instructions", ""),
                                                           decisions, upstream), f"{trial}/impl/{repo}")
            finally:
                done[repo].set()
        await asyncio.gather(*[run_task(r) for r in tasks], return_exceptions=True)

    if arm == "C":
        for i in range(MAX_ORCH_ROUNDS + 1):
            out = await call(orchestrator_prompt(trial, decisions, delivered, i), "integrate", ORCH_SCHEMA,
                             f"{trial}/orch/r{i}")
            reqs = [f for f in out.get("fix_requests", []) if f.get("repo") in ALL_REPOS]
            rec["orchestrator_rounds"].append({"round": i, "ready": out.get("ready"),
                                               "fix_repos": [f["repo"] for f in reqs]})
            if out.get("ready") or not reqs or i == MAX_ORCH_ROUNDS:
                break
            await asyncio.gather(*[rework(f["repo"], f"The integration orchestrator reports:\n{f['message']}",
                                          f"{trial}/orchfix/{f['repo']}/r{i}") for f in reqs])

    for rnd in range(MAX_REVIEW_ROUNDS + 1):
        result = await asyncio.to_thread(score, trial, dict(delivered))
        rec["review_rounds"].append({"round": rnd, "at": time.time(), "accepted": result["accepted"],
                                     "failed": result["failed"], "per_repo": result["per_repo"],
                                     "contract_compliance": result["contract_compliance"],
                                     "integration": result["integration"], "shas": result.get("shas")})
        save(trial, rec)
        log(f"{trial} review round {rnd}: accepted={result['accepted']} failed={len(result['failed'])}")
        if result["accepted"] or rnd == MAX_REVIEW_ROUNDS:
            break
        rec["human_interventions"] += 1
        notes = notes_by_repo(result["failed"])
        notes.pop("integration", None)
        await asyncio.gather(*[rework(repo, message(repo, n), f"{trial}/review/{repo}/r{rnd}")
                               for repo, n in notes.items() if repo in ALL_REPOS])
    rec["finished"] = time.time()
    rec["accepted"] = rec["review_rounds"][-1]["accepted"]
    save(trial, rec)
    return {"trial": trial, "accepted": rec["accepted"], "rounds": len(rec["review_rounds"]) - 1}


async def main():
    await register_workflow({
        "name": "exp2-coordinated-change",
        "description": "Synthetic Experiment 2: human-assigned vs planned vs orchestrated cross-repo change (DP-1501)",
        "soft_time_limit_minutes": 30,
        "subscribe": "none",
        "phases": [
            {"title": "plan", "detail": "planning agent decomposes DP-1501 (arms B, C)", "count": 6},
            {"title": "implement", "detail": "one repository agent per task"},
            {"title": "integrate", "detail": "integration orchestrator verifies branches together (arm C)"},
            {"title": "rework", "detail": "fixes routed by the orchestrator or the scripted human review"},
        ],
    })
    subprocess.run(["git", "--version"], check=True, capture_output=True)  # scoring needs subprocess + git
    p = subprocess.run([sys.executable, str(EXP / "score.py"), "--check-sandbox"], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"scoring sandbox unavailable, not starting agents: {p.stderr.strip()}")
    results = await asyncio.gather(*[run_trial(t) for t in TRIALS], return_exceptions=True)
    for t, r in zip(TRIALS, results):
        log(f"{t}: {r}")


asyncio.run(main())
