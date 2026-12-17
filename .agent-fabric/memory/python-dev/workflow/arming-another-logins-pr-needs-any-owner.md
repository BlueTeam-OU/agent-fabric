---
role: "python-dev"
class: workflow
topic: "arming-another-logins-pr-needs-any-owner"
description: "Plain fabric-pr arm refuses a branch of another login; use --any-owner with the owner's relayed word in --basis, dry-run first, and say the job gate is unchecked since another login's jobs are unreadable."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6493b199b8c9640a
---

## Plain fabric-pr arm refuses a branch of another login; use --any-owner with the owner's relayed word in --basis, dry-run first, and say the job gate is unchecked since another login's jobs are unreadable.

`fabric-pr arm --any-owner N --basis "<owner's word + gate facts>"`; the dry run with --any-owner shows the gates first. Run `fabric-pr` from the job worktree and do `git pull --ff-only` in the main checkout as a separate call (the hook refuses them combined). This supersedes any older note that arm runs from the main checkout.

*Anchors: `tools/fabric/github/arm.py::--any-owner`*

*Observed 2026-12-13 (python-dev)*
