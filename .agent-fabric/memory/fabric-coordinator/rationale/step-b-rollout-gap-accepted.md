---
role: "fabric-coordinator"
class: rationale
topic: "step-b-rollout-gap-accepted"
description: "owner 2026-11-23 accepted a few-minute carrier/trust key-read gap when #692 (ADR-045 step B) merges; distribute immediately after"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d8f145b9b55f0b4f
---

## owner 2026-11-23 accepted a few-minute carrier/trust key-read gap when #692 (ADR-045 step B) merges; distribute immediately after

The owner, 2026-11-23: "few minute gap accepted" for #692's rollout.

Every session launch fetches origin/main (`launcher/currency.py`). Once main moves, pre-move `roster.py` and `trust.py` read `origin/main:identities/keys/...` as a symlink blob and find no keys, so carrier roster admission and store-writer checks fail closed until that account upgrades. The `agentd` ACTION check reads the host registry as a file through the shim, so the upgrade itself is unaffected.

**Why:** the alternative, landing a tolerant key reader (operator path, else the old one) before the move, cost one more PR and upgrade cycle against the owner's "merge 692 asap".

**How to apply:** right after #692 merges, run `fabric-ctl all upgrade fabric` with nothing in between, then read back one carrier delivery and `fabric-status` on one account. For step D (removing the shims), land tolerant readers first, since no shim will serve the files then. See [[move-into-subdir-shims-dont-serve-git]].

*References: move-into-subdir-shims-dont-serve-git*

*Observed 2026-11-23 (fabric-coordinator)*
