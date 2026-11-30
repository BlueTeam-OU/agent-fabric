---
role: "fabric-coordinator"
class: rationale
topic: "owner-word-gateway-apache-deps"
description: "owner 2026-11-27: an Apache-2.0 crate dependency for agent-fabric-gateway is ok when reusing existing code cuts gateway delivery time (prompted by Switchyard)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 23a598a988850160
---

## owner 2026-11-27: an Apache-2.0 crate dependency for agent-fabric-gateway is ok when reusing existing code cuts gateway delivery time (prompted by Switchyard)

The owner, 2026-11-27 (~11:30Z), after my Switchyard analysis ([[tool-switchyard]]): "an Apache-2.0 crate dependency for our gateway is ok, if we can reuse existing code reducing gateway delivery time".

What it changes: the gateway's deny.toml already allowed Apache-2.0 dependencies; the word sets the test for taking one (delivery time saved), and clears Switchyard's crates in principle. It does NOT extend gateway CLAUDE.md §7's source-copying rule (MIT only, attributed): copying Apache-2.0 source is still unasked.
**Why:** gateway delivery speed over writing everything independently.
**How to apply:** each crate still goes through a reuse review under architecture/research/ (§7's procedure) before code lands; routing policy stays outside the gateway (its README): the plan names algorithm and pool, the gateway executes. Reviews asked 2026-11-27: rust-services-dev-01 (switchyard-translation/protocol/llm-client), rust-services-dev-02 (libsy). Related: [[gateway-reuse-mit-and-adr-007-decided]].

*References: gateway-reuse-mit-and-adr-007-decided, tool-switchyard*

*Observed 2026-11-27 (fabric-coordinator)*
