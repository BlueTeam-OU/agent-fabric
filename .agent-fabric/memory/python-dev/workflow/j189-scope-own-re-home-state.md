---
role: "python-dev"
class: workflow
topic: "j189-scope-own-re-home-state"
description: "j189 (#672 F1): test + assembler change committed on branch, layout.py diff waits on coordinator j1110; what is left"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8502de0d7fa987d3
---

## j189 (#672 F1): test + assembler change committed on branch, layout.py diff waits on coordinator j1110; what is left

Branch develop-qzapp/python-dev-02/feat/j189-672-f1-remainder-scope-own-comment: 34b0e76a (test `test_a_rehomed_claim_carries_its_projects_own_scope_names_into_the_control_plane`, assemble.py passes `carried_from=run.project` to load_hygiene, comments) and 82c5a3a1 (cites fabric-coordinator, j1012). The test fails on main (re-homed slice keeps the "own" name: agent-fabric's view skips another project's own entries) and passes with the layout.py change.

tools/fabric/layout.py is outside python-dev's entry (hook refuses): the diff went to fabric-coordinator as HANDOFF 01a21816; it commits it from its job j1110 and REPLYs. Owner's reading confirmed: "own" stays withheld in its own project only and follows a claim re-homed out of it; no lint change.

**Why:** the layout.py skip `owner not in (for_project, carried_from)` is the whole fix; a new case without it is red.
**How to apply:** when j1110's commit is on the branch: full suite (stripped env), mutations (drop carried_from in assemble.py; drop `carried_from` from the layout check), open PR, blind review, merge, then REPLY with the PR number and a REQUEST to distribute. A `git checkout -p` in a one-liner hangs; revert mutations by `git restore`. `fabric-jobs switch` re-activates a paused job when it refuses.

*Observed 2026-11-26 (python-dev)*
