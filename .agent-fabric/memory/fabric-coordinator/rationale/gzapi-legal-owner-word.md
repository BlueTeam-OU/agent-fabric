---
role: "fabric-coordinator"
class: rationale
topic: "gzapi-legal-owner-word"
description: "where Gzapi LLC's legal documents live — gzapi-org/gzapi.legal, remit-only privacy, owner's word 2026-12-09"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0365ede65af65522
---

## where Gzapi LLC's legal documents live — gzapi-org/gzapi.legal, remit-only privacy, owner's word 2026-12-09

The owner decided on 2026-12-09, in fabric-coordinator's session (j167, from legal-expert-ge's REQUEST 01a25a3e), that Gzapi LLC's legal documents (opinions, drafts for signature and the advice behind them) live in a new private repository, gzapi-org/gzapi.legal (client gzapi). fabric-coordinator creates it. The owner chose "remit-only": readers are limited by the remit and taxonomy, not by any credential. The alternatives offered were in-tree encryption to legal-expert-ge's key and the recovery key, and a dedicated Proton Drive account; both were declined.

**Why:** GH_TOKEN is a fleet-shared name (store_provision.SHARED_NAMES), the owner's GitHub account with repo and admin:org scope. Every agent login can therefore technically read any gzapi-org repository, and the owner is the org's only member. The owner accepted that gap for the partners' personal data.

**How to apply:** do not describe gzapi.legal as technically confidential. Its readers are legal-expert and the owner by rule. If isolation is ever needed, it is the encrypted variant, and that is a new decision for the owner.

*Observed 2026-12-09 (fabric-coordinator)*
