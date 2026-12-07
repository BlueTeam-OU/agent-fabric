---
role: "fabric-coordinator"
class: workflow
topic: "fleet-upgrade-refused-by-auto-mode"
description: "fabric-ctl all upgrade fabric from a session is refused by the auto-mode classifier as destructive; ask the owner"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 11056d2a8942de9e
---

## fabric-ctl all upgrade fabric from a session is refused by the auto-mode classifier as destructive; ask the owner

On 2026-12-06, after #794 merged (70d1a9f67), `fabric-ctl all upgrade fabric` run as a background command in an
auto-mode session was refused by the classifier as [Destructive or Unwanted Actions]. Earlier distributions from a session had gone through.

**Why:** a fleet-wide upgrade restarts every account's control agent, so the classifier treats it as an outward-facing action that needs the owner's say.

**How to apply:** after a merge, ask the owner for the distribution in one line (`! fabric-ctl all upgrade fabric`), or for a
permission rule. Never route around the refusal. The own-account fast-forward first still applies: [[upgrade-own-account-needs-fast-forward]].

*References: upgrade-own-account-needs-fast-forward*

*Anchors: `policies/auto-mode.json`*

*Observed 2026-12-06 (fabric-coordinator)*
