---
role: "fabric-coordinator"
class: workflow
topic: "fleetdeck-push-over-ssh"
description: "Pushing from an agent-fabric-fleetdeck job worktree on fabric-h2 fails over HTTPS origin; push to the SSH URL instead"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric-fleetdeck"
    working_copy: "agent-fabric-fleetdeck"
derived_from:
  - c8cce36b4bf83287
---

## Pushing from an agent-fabric-fleetdeck job worktree on fabric-h2 fails over HTTPS origin; push to the SSH URL instead

On fabric-h2, the agent-fabric-fleetdeck job worktrees (e.g. j89's, 2026-12-12) have `origin` set to `https://github.com/BlueTeam-OU/agent-fabric-fleetdeck.git`, and `git push` there fails with "could not read Username" (no HTTPS credential for operator-fabric-h2). `git push -u git@github.com:BlueTeam-OU/agent-fabric-fleetdeck.git HEAD` works.

**Why:** the account's GitHub access is the SSH key; the worktree was cloned from the HTTPS remote that `projects/registry.json` also lists.

**How to apply:** push fleetdeck branches to the SSH URL (run from the job worktree itself; the job-copy hook refuses a push via `git -C` into another checkout). Not checked: whether the fabric's clone step should prefer the SSH remote; that's a provisioning question to look at. See [[fleetdeck-remit-rename]].

*References: fleetdeck-remit-rename*

*Anchors: `agent-fabric:projects/registry.json::https://github.com/BlueTeam-OU/agent-fabric-fleetdeck`*

*Observed 2026-12-12 (fabric-coordinator)*
