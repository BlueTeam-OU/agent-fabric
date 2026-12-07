---
role: "fabric-coordinator"
class: solution
topic: "blocker-test-harness-ids-and-cleared-cache"
description: "adding a case to tests/test_jobs_blockers.py — a new job shifts later fixed ids; a cleared blocker spec is never re-checked, so reuse fails"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - be99523a9c603b5f
---

## adding a case to tests/test_jobs_blockers.py — a new job shifts later fixed ids; a cleared blocker spec is never re-checked, so reuse fails

In `tests/test_jobs_blockers.py` (j730, PR BlueTeam-OU/agent-fabric#795):
- The early sections address seeded jobs by fixed id (`j3`…`j7`); an `add` placed there takes the next id and breaks a later
  case (`next` … j7 failed). Put a case that adds a job after the journal section, where cases read ids with `re.search(r"added (j\d+)")`.
- A blocker spec cached `cleared` is never checked again (blockers.refresh), so a new fresh-check case needs a new peer job spec
  (e.g. `job:peer-1/j21`) listed in `ctl.json`, not one an earlier case cleared.
- Mutation for the start/switch fresh check: `decide=True` → `False` in `tools/fabric/jobsparts/needs.py` `_blockers_cleared`;
  both the start and the switch case go red. Start and switch share that one call.

*Anchors: `tools/fabric/jobsparts/needs.py::decide=True`, `tests/test_jobs_blockers.py::switch <id> decides on a fresh check`*

*Observed 2026-12-05 (fabric-coordinator)*
