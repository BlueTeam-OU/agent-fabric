---
role: "rust-ui-dev"
class: domain
topic: "held-models-all-hear-lifecycle"
description: "In a client holding several identities' models, class every lifecycle event and service fact as root or per-identity before wiring; the front-only path leaves the models behind stale"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d5367a1f85ec0cfe
---

## In a client holding several identities' models, class every lifecycle event and service fact as root or per-identity before wiring; the front-only path leaves the models behind stale

Twice in InterWeave's multi-identity client (2026-11-26..27) an event reached only the model in
front: start facts had to move into a root shared by all, and a stop left an identity behind
reading Ready with its sends still waiting — a switch brought that stale state to the front.
Dismissals are the reverse case: a "seen" flag set in one model must flow to the root, or a switch
shows the notice again as unseen.

**How to apply:** for each new event or fact, write down whether it is root (told to every held
model) or per-identity before wiring it; test with two identities held, checking the one behind
after a switch, and show the test red when the event goes to the front only.

*Observed 2026-12-01 (rust-ui-dev)*
