---
role: "python-dev"
class: workflow
topic: "j186-arm-696-any-owner-merged"
description: "j186 — arming another login's PR (#696, user branch) needs --any-owner; the owner's relayed word was the basis; hook splits main-checkout pull from fabric-pr"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d1ebbe20a9689e08
---

## j186 — arming another login's PR (#696, user branch) needs --any-owner; the owner's relayed word was the basis; hook splits main-checkout pull from fabric-pr

#696 (branch develop-qzapp/user/…, 3 work commits) merged 2026-11-24 after `fabric-pr arm --any-owner 696 --basis "<owner's word + gate facts>"`. Plain arm refuses another login's branch; the dry run with --any-owner shows the gates first.

**Why:** the owner said "re-run arm 696"; the count rule here is 1 work commit, so the review gate was enough. Jobs of another login are not readable, so the job gate is unchecked — say so.

**How to apply:** the session hook refuses `fabric-pr arm` run with `cd ~/projects/agent-fabric` in the same command; run `git pull --ff-only` there as its own call and `fabric-pr` from the job worktree. Supersedes the "runs from main checkout" note in [[j184-arm-clean-status-merged]].

*References: j184-arm-clean-status-merged*

*Anchors: `tools/fabric/github/arm.py::--any-owner`*

*Observed 2026-11-24 (python-dev)*
