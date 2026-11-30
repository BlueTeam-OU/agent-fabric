---
role: "python-dev"
class: workflow
topic: "nightly-red-check-main-run-before-fixing-j156"
description: "A stripped-nightly red report may predate the fix; dispatch the workflow on main and read the new run before writing code"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 20b0b8c201ff5c68
---

## A stripped-nightly red report may predate the fix; dispatch the workflow on main and read the new run before writing code

j156 (2026-11-22): the last red stripped-nightly run (44948370503) was a pull_request run on a pre-#677 head, and its two red files (test_fabric_role_cli, test_jobs_switch) were already fixed on main by #677 and the j154 commits. `gh workflow run stripped-nightly.yml --ref main` gave a green run (45008665947, ~5 min incl. platform legs) with no code change; the job closed with `done --no-artifact` and a REPLY.

**Why:** the red run's head and main differ; the tree is the fact.
**How to apply:** check `git merge-base --is-ancestor <run head> origin/main` and the files' log first, dispatch on main, read per-job conclusions with `gh run view <id> --json jobs`. Related: [[carried-p3s-check-main-first]], [[reported-bug-may-be-fixed-on-main-undistributed]].

*References: carried-p3s-check-main-first, reported-bug-may-be-fixed-on-main-undistributed*

*Anchors: `.github/workflows/stripped-nightly.yml::workflow_dispatch`*

*Observed 2026-11-22 (python-dev)*
