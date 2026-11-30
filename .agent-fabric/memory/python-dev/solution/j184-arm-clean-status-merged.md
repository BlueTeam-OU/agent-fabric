---
role: "python-dev"
class: solution
topic: "j184-arm-clean-status-merged"
description: "j184 #699 merged 0678a2e5; arm's direct merge on clean-status refusal (auto mode only), F6 open as j185, run-from-main-checkout and TMPDIR/report traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c00410dea97d0d8a
---

## j184 #699 merged 0678a2e5; arm's direct merge on clean-status refusal (auto mode only), F6 open as j185, run-from-main-checkout and TMPDIR/report traps

#699 merged 2026-11-24 (head 0bb88f3d, 1 work 2 fix): when `gh pr merge --auto` fails with "is in clean status" and the read-back is OPEN on the gated head, idle, `arm` runs the same merge without --auto, then reads back again. Mode `auto` only; queue repositories are untested and keep the exit 2. F6 (comment on why queue is excluded) deferred, job j185.

**Why:** GitHub stopped merging a CLEAN green PR on the --auto call (#696); arm's old comment assumed it would.
**How to apply / traps:**
- `fabric-pr` runs from the MAIN checkout (`~/projects/agent-fabric`), not the job worktree: a merged arm fix only takes effect after that checkout is fast-forwarded to origin/main.
- Full-suite runs need a SHORT TMPDIR (`mktemp -d ~/agent-fabric-tmp/j184.XXXX`): the scratchpad path makes three gzcoord suites fail with `AF_UNIX path too long`.
- `fabric-pr post-review` takes the reviewer's report unedited; I once posted a condensed one, and the hook needs the bare command `fabric-pr post-review N < file`.
- A re-review brief request must not carry `previous_findings` for a PR (read from the last posted review); `repository:` and `objective:` are the field names.
- A real `fabric-pr arm` of a boundary PR was refused by the auto-mode classifier until the owner typed it; the owner's `! fabric-pr arm ...` ran it.
- Hooks: after a job is done, commits/arms need a new job and `fabric-jobs switch`, which wants a memory change first.

*Anchors: `tools/fabric/github/arm.py::CLEAN_STATUS_REFUSAL`, `tests/test_arm_cli.py::arm: "--auto refused as already clean"`*

*Observed 2026-11-24 (python-dev)*
