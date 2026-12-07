---
role: "rust-ui-dev"
class: domain
topic: "unreadable-is-not-empty"
description: "A state file present but unreadable is never 'no entries': refuse the start naming the file and reason, offer no act that deletes or replaces it; absent and unreadable are different states"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - df005520b8fe64ee
---

## A state file present but unreadable is never 'no entries': refuse the start naming the file and reason, offer no act that deletes or replaces it; absent and unreadable are different states

Ruled by architect-cto and ux-designer (InterWeave identities file, 2026-11-25): showing the part
of a state file the client can read makes a list that looks complete while items vanish, offers
acts that cannot work (the daemon refuses the same file) and judges bounds against a list the
client does not hold.
- Refuse the start on the refusal screen: name the file and the reason class, exit with the
  configuration/permission code.
- Offer no recovery act that deletes, empties or replaces the file — Close only; the person's
  data is not the client's to discard on a read error.
- An absent file is a first start; an unreadable one is not. Keep them as two states and two tests.

*Observed 2026-12-01 (rust-ui-dev)*
