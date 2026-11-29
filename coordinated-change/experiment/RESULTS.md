# Experiment 4 (user's "Experiment 2"): can agents coordinate one change across independent repos?

Everything here is synthetic: fictional services, fictional data, and a story written by the experimenter.
Agents are Devin sessions in `normal` mode. The platform does not report the underlying model, so results
describe Devin in that mode, not any named model.

## Setup

- **Repos.** Four independent git repos, each published as its own orphan branch `exp2/start/<repo>`
  (start SHAs in [`start_shas.json`](start_shas.json)):
  - `platform-contracts`: JSON schemas, version 2.3.0.
  - `metadata-graph`: metadata API and events. Strict validation, pins `platform-contracts==2.3.0`.
  - `query-gateway`: strict consumer that applies masking. Pins `platform-contracts==2.3.0`.
  - `usage-metering`: tolerant consumer. Should be left unchanged.
- **Story.** [DP-1501](task.md): column sensitivity levels suggested from tags, a steward override endpoint, and
  PII masking in the gateway unless the caller has `pii:read`. It also requires backward compatibility and a
  minor contracts release adopted by both services. The story fixes behaviour, not wire names, so independent
  agents have to agree on the interface.
- **Arms.** 3 trials each, run by one dynamic workflow ([`workflow.py`](workflow.py)):

  | Arm | Execution |
  |---|---|
  | A | A human lead names the 3 impacted repos. One repo agent per repo starts in parallel, each with the story. |
  | B | A planning agent writes interface decisions and per-repo tasks with `depends_on`. Repo agents run in that order. |
  | C | B, plus an integration orchestrator. It checks out every delivered branch, runs the tests across repos, and sends fixes to repo agents (max 2 rounds). |

- **Scoring.** All arms got the same scripted human review. The hidden suite
  ([`hidden/test_hidden.py`](hidden/test_hidden.py), 30 checks) plus each repo's pytest and flake8 make
  36 checks per trial. They cover the contract (17), each repo (8 + 10 + 8 including tests and lint), and
  end-to-end integration (5). A failed review sent one fixed reviewer note per failed check to the repo that
  owns it ([`feedback.py`](feedback.py)), at most 2 rounds. The reference solution passes all 36 checks. The
  start state fails every check except 5 regression checks, which it is expected to pass.
- **Rescoring.** Scores in the tables come from the commit SHAs that agents reported
  ([`rescore.py`](rescore.py)), not branch heads; see disclosures.

## Results

"First pass" means what the human reviewer received. For arm C, that is after the orchestrator loop.
Full per-trial tables are in [`RESULTS_TABLES.md`](RESULTS_TABLES.md).

| Metric | A: human assigns | B: planner + repo agents | C: B + integration orchestrator |
|---|---|---|---|
| Correct decomposition (planner, of 4 points) | given by human | 4/4 in 3/3 | 4/4 in 3/3 |
| Repos accepted first pass | 8/9 | 9/9 | 9/9 |
| Trials accepted first pass | 2/3 | 3/3 | 3/3 |
| Contract checks first pass | 50/51 | 51/51 | 51/51 |
| Integration checks first pass | 13/15 | 15/15 | 15/15 |
| Final accepted | 3/3 | 3/3 | 3/3 |
| Human review rounds | 1 (A-t1) | 0 | 0 |
| Human interventions per trial (assignment + reviews) | 1.33 | 0 | 0 |
| Orchestrator fix rounds | n/a | n/a | 2 of 3 trials, 1 round each |
| Agent invocations per accepted change | 4.0 | 4.0 | 6.3 |
| Contracts commit included `__pycache__` files (not in hidden suite) | 1/3 | 3/3 | 0/3 at hand-off (orchestrator caught both cases) |

Decomposition points: impacted set = the 3 repos; tasks only for those; both services depend on
`platform-contracts`; minor release `2.4.0`. All 6 planners also correctly excluded `usage-metering`.

### What happened

- **Arm A failed exactly where the repos meet.** In A-t1 the contracts agent named the new schema
  `metadata.dataset.column.sensitivity.request.v1`, while the metadata-graph agent used
  `metadata.column.sensitivity.request.v1`. The override endpoint failed, which broke 4 hidden checks and
  metadata-graph's own tests against the delivered contracts. One human review round fixed it. A-t2's agents
  did not read each other's branches and happened to pick the same name, so its first pass was correct by
  convention alone. A-t3 does not show that: its metadata-graph and query-gateway agents read the contracts
  branch once it was pushed and aligned to it ([`runs/A-t3.json`](runs/A-t3.json)). The arm A prompt only
  permitted reading start branches; A-t1 and A-t2 agents treated other branches as off limits.
- **Arms B and C had no interface mismatches.** Every planner wrote binding interface decisions: field name
  `sensitivity`, exact enum, default `INTERNAL`, schema id, version `2.4.0`, error codes, and order. Every repo
  agent followed them.
- **The orchestrator found nothing the hidden suite checks.** In 2 of 3 trials it rejected the contracts branch
  because it committed `__pycache__` bytecode. This was a real hygiene defect, caused by the start fixture lacking
  a `.gitignore` (see disclosures). The repo agent removed it. Arm B shipped the same defect in 3/3 trials.
- **Planners over-serialized.** All 6 plans made `query-gateway` depend on `metadata-graph`, as well as on the
  contracts. The gateway only needs the contracts, so this adds one sequential stage.

### Cycle time and cost

- **End-to-end cycle time could not be measured.** The org ran out of quota twice mid-run, and the run was
  resumed days later, so wall-clock time includes suspension gaps. Agent durations recorded by the workflow are 0
  for replayed calls.
- **What could be measured:**
  - The critical path is 1 parallel stage for A. For B it is 4 sequential stages: planner, contracts,
    metadata-graph, then query-gateway, because every plan made the gateway wait for metadata-graph and the
    workflow waits for every declared dependency. C adds the orchestrator loop as a fifth stage.
  - In the uninterrupted final segment, the orchestrator loop added about 7–8 minutes of wall time per arm C
    trial (orchestrator, fix, re-check).
- **ACUs were reported as 0.0 for every child session**, so cost per accepted change is unavailable. The proxy is
  agent invocations per accepted change (table above). Arm C used 58% more invocations than A or B for the same
  accepted outcome on this story.

## Interpretation for AI-PODs

1. **The planning step is what makes a cross-repo change safe, not more agents.** One planning agent that writes
   explicit interface decisions (names, versions, compatibility, order) removed the only cross-repo failure
   seen. That is the same artifact a tech lead's design note provides.
2. **Put integration verification in CI; it does not need an agent.** Here the orchestrator's extra cost bought
   only a hygiene catch. A deterministic job that checks out the delivered branches together and runs the
   contract and E2E suite, plus a lint rule for committed build artifacts, gives the same protection more
   cheaply. Keep an orchestrator agent for changes where integration failures need diagnosis, not just
   detection.
3. **Parallel agents without a plan work only when conventions are strong enough to guess the interface.**
   That held cleanly in 1/3 trials here (A-t2), on a small and conventional story. A-t3 also passed, but its
   agents aligned by reading the delivered contracts branch. Expect it to hold less often as stories
   grow.

## Disclosures and limitations

- **The hidden suite was corrected after A-t1.** `contracts_reject_invalid_level` set a level on only one column
  of a multi-column payload. A-t1's contracts require every column to carry a level once any column does. That
  is compatible with the story, since old payloads have none, but it failed the check. The scripted note
  ("restrict to the four values") could not help, and the agent made two unnecessary reworks. The check now sets
  the level on every column. All trials were rescored with the corrected suite. Under the original suite, A-t1
  would never have been accepted, making arm A 2/3 final. No other trial's result changes.
- **The workflow re-scored branch heads on resume.** After the quota pause, the resumed workflow re-ran
  `score.py` against branch heads, so its in-run round records describe later commits. All tables use
  `rescore.py` on the SHAs the agents reported. A-t1's review-round-0 reworks to metadata-graph and query-gateway
  dropped out of the replayed record. That stage was rebuilt from git history
  ([`runs/A-t1.reconstructed.json`](runs/A-t1.reconstructed.json)).
- **A first launch was discarded after 74 seconds.** Its planner prompts were identical across trials, and two
  of them shared one session. Agents could also have seen workflow-wide shared notes. The fix gave each trial a
  unique planner prompt and told agents not to use shared notes. The 2 branches that launch pushed were deleted
  before the real run.
- **Quota restarts.** Some calls were restarted with fresh child sessions after the quota pauses. They are not
  counted as rework.
- **Fixture asymmetry.** `platform-contracts` had no `.gitignore`, while the service repos did. It affected all
  arms equally, but it is the only reason the orchestrator had something to catch.
- **`masked_columns` is ambiguous in the story.** DP-1501 asks for `[]` "when nothing is masked" but does not say
  whether a PII column whose values are all null (or a result with no rows) counts as masked. The reference
  solution and every plan list each PII column whenever the caller lacks `pii:read`. The hidden suite does not
  test that case, so no score depends on the reading.
- **Small and scripted.** 3 trials per arm, one small story, one experimenter-written suite, and a scripted
  reviewer. B and C hit the ceiling, so this cannot separate them on the hidden checks.

## Reproduce

```bash
python3 score.py --dirs reference/platform-contracts reference/metadata-graph reference/query-gateway  # 36/36
python3 rescore.py     # rescoring from reported SHAs -> runs/*.rescored.json
python3 aggregate.py   # -> RESULTS_TABLES.md
```

`score.py` runs delivered code in a Linux user-namespace sandbox: no network, this repository and the home
directory hidden. The run itself was scored without it; rescoring every trial in the sandbox gives the same
results.

Trial branches: `exp2/<arm>-t<n>/<repo>`.
