---
role: "python-dev"
class: solution
topic: "arm-falls-back-to-direct-merge-on-clean-status-and-runs-from-main-checkout"
description: "When gh pr merge --auto fails with 'is in clean status' and the read-back is OPEN on the gated head, arm merges without --auto (auto mode only; queue repositories keep exit 2); fabric-pr code runs from the main checkout, so an arm fix…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - "49266343e0476966"
---

## When gh pr merge --auto fails with 'is in clean status' and the read-back is OPEN on the gated head, arm merges without --auto (auto mode only; queue repositories keep exit 2); fabric-pr code runs from the main checkout, so an arm fix takes effect only after that checkout fast-forwards.

- GitHub may refuse `--auto` on a CLEAN green PR; `arm` then runs the same merge without --auto and reads back again. Queue repositories are untested and keep the exit 2.
- `fabric-pr` code runs from the MAIN checkout (`~/projects/agent-fabric`); a merged change to arm applies only after that checkout is fast-forwarded to origin/main.
- A real `fabric-pr arm` of a boundary PR is refused by the auto-mode classifier until the owner types it (`! fabric-pr arm ...`).
- After a job is done, commits and arms need a new job and `fabric-jobs switch`, which wants a memory change first.

*Anchors: `tools/fabric/github/arm.py::CLEAN_STATUS_REFUSAL`*

*Observed 2026-12-13 (python-dev)*
