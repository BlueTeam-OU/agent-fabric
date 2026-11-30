---
role: "fabric-coordinator"
class: rationale
topic: "j956-owner-roster-host-and-h2-key"
description: "owner 2026-11-24 (j956): roster host field deferred to fabric-h2's first row, develop-qzapp rows stay hostless; mint an operator_key for op@fabric-h2 (j1073); first control parity shows no parity"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 221cb089fd65cf9c
---

## owner 2026-11-24 (j956): roster host field deferred to fabric-h2's first row, develop-qzapp rows stay hostless; mint an operator_key for op@fabric-h2 (j1073); first control parity shows no parity

The owner answered two j956 questions on 2026-11-24.

1. **Roster host: deferred to j860** (fabric-h2's DNAT). develop-qzapp's 30 rows stay hostless. Three reasons:
   - a row with `host` is countersigned over it (`canonical_row`), and `admit_row` can neither take `host` nor re-sign an existing row;
   - in `render_config` an own row with a host listens on the wildcard, which ADR-064 rule 1 forbids on the first host;
   - develop-qzapp has no address that h2 can dial.

   When h2's first row is admitted, an ADR-064 rule 2 amendment says a hostless row is on the coordinator's host and h2 renders no dial for it, with the matching renderer change. That is job j1072.
2. **fabric-h2 operator_key: mint one for `op`.** Recommended against, but chosen. `op` has a checkout from 11-11, no fabric tools on its PATH and no store, so `fabric-ctl keygen` cannot run there yet. Bootstrap comes first. That is job j1073.

First control parity, 2026-11-23 (BlueTeam-OU/agent-fabric#696): the InterWeave leg missed 714 of 79,883 recorded replies under dual; whether InterWeave alone would lose them is not shown. 693 of those were no-waiter, and python-dev-04 is finding the cause as its j160. The re-run and the ADR-029 rule 18 amendment are job j1071. The tool's summary leaves out "unrecorded" pairs, those from before `sent` lines existed. That is why its table rows outnumber its counts.

The JSON `unrecorded` count is not window-scoped (89,096 against 48,264 in the window): count the pairs yourself. The agentd journal rotates in about a day, so a parity record needs the journal copied when the window closes.

*Observed 2026-11-24 (fabric-coordinator)*
