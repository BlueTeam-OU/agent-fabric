---
role: "fabric-coordinator"
class: workflow
topic: "closing-a-pr-is-no-job-artifact"
description: "fabric-jobs done refuses a closed (unmerged) PR as evidence; a job whose work is closing PRs ends with --no-artifact"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9bd99f1b0ebb85a0
---

## fabric-jobs done refuses a closed (unmerged) PR as evidence; a job whose work is closing PRs ends with --no-artifact

`fabric-jobs done <id> <closed PR URL>` is refused: "did not land, so it is not recorded" — evidence must be merged/on the default branch. A job whose whole work is closing superseded PRs (j102, 12-10: gzapp.decks#42, radicle-spike#8) closes with `--no-artifact "<which PRs, superseded by which, read back CLOSED>"`.

**Why:** done evidence means "landed"; a close lands nothing.
**How to apply:** read back the state, then `done --no-artifact`; a step still gated on another job (kutaisi-shop-transit#6 on j139) becomes its own queued job (j189) instead of keeping the job open.

*Anchors: `tools/fabric/jobs.py::--no-artifact`*

*Observed 2026-12-10 (fabric-coordinator)*
