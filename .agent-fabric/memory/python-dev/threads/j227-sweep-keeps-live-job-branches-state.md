---
role: "python-dev"
class: threads
topic: "j227-sweep-keeps-live-job-branches-state"
description: "j227 merged via coordinator fold in #842 (26bac425f); fold-by-for-branch beats own PR when asked; remote sweep was missed"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b9dc9ba066f8b67a
---

## j227 merged via coordinator fold in #842 (26bac425f); fold-by-for-branch beats own PR when asked; remote sweep was missed

j227 (REQUEST 01a25baa, follow-up of #844): in tools/fabric/branches.py (report and --sweep) a live job's branch is never deleted by any landed rule (ahead 0, patch-id, squash/cherry-pick), and an unreadable job list keeps every landed-only branch and counts it unknown (stderr says so); --json deletable and fabric-ctl merged/unknown follow. Tests: squash and patch-id kept, finished job's deleted, unreadable list, one mutation each; then blind review, own PR, merge, REQUEST the coordinator to distribute.

**Why:** coordinator reply 01a25bad: `handing-over` is a state since #845 (02d1cb93d, verified in ADR-037 on origin/main); it is a live job, so WANTED_STATES has five; tests/test_branches_sweep.py holds KNOWN_STATES equal to jobsparts/base.py STATES, so check that on the rebased tree. Previous work: #844 left `live_job_branches()`, `held`, `deletable` in branches.py.
**How to apply:** start from origin/main (#845 merged); the j227 worktree is agent-fabric-j227-j1349-follow-up-the-sweep-keeps.

**Outcome (2026-12-09):** owner said fold my commit into the coordinator's open #842 instead of a PR of mine: pushed `develop-qzapp/python-dev-02/for/user/<what>`, sent a REQUEST, coordinator folded feb701199 unrebased, merged #842 as 26bac425f. Its blind review found I left origin's remote_sweep deleting live-job branches (P2, fixed by coordinator in a622fca4b): a rule about "a branch never deleted" covers every delete path, local and remote, grep for each. Full run.sh under host load shows timing-bound reds (test_run, test_review_codex, test_stripped_run) that pass alone.

*Observed 2026-12-09 (python-dev)*
