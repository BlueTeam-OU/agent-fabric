---
role: "fabric-coordinator"
class: solution
topic: "roster-row-host-not-login-signed"
description: "a carrier roster row's `host` can be added after roster-row: only identity_show is login-signed, host is countersigned at admit"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4008a35c8504f031
---

## a carrier roster row's `host` can be added after roster-row: only identity_show is login-signed, host is countersigned at admit

`gzcoord-carrier roster-row` (admit.make_row) signs only `identity_show`
with the login's key; `host` is optional and covered by the coordinator's
countersignature at `roster-admit` (admit.py ROW_IN_KEYS comment,
roster.canonical_row). So a row gains `host` after roster-row without
re-signing — but a row whose host is the coordinator's host is refused
(roster.py validate), so the coordinator's own accounts carry no `host`.
new_agent step 7d (tools/fabric/provisioning/carrier_step.py roster_row,
python-dev's entry) wrote no host until j1167; contracted to
python-dev-03 by REQUEST 01a23f94 on 2026-12-04.

*Observed 2026-12-04 (fabric-coordinator)*
