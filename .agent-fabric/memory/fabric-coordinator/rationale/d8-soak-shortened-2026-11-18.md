---
role: "fabric-coordinator"
class: rationale
topic: "d8-soak-shortened-2026-11-18"
description: "owner shortened the cutover's D8 soak — 2 h on python-dev-02/03, then every account in carrier-record for 1 day"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 70885a0c8b0d210f
---

## owner shortened the cutover's D8 soak — 2 h on python-dev-02/03, then every account in carrier-record for 1 day

Owner, 2026-11-18, in the coordinator's session: D8 of the InterWeave-only cutover plan
(docs/proposals/gzcoord-interweave-only-cutover.md §7) needs "by far less testing time":
two hours on python-dev-02 and python-dev-03 in `carrier-record`, then every account in
`carrier-record` for one day (coordinator's account last, as before). Replaces "three
working days on two accounts, seven days on the fleet". Asked the same day, the owner
said it applies to the `carrier-only` rung too: 2 h on two accounts, then the fleet 1 day.

**Why:** the owner's words were only that much less testing time is needed; no reason given beyond that.
**How to apply:** the plan's D8 entry and §8 item 2 are rewritten on #650 (job j941;
the 2 h clock starts when the two accounts' mode
switch is read back, after the send.py ledger fix (REQUEST 01a1ed4e-82ec) and #650 merge.
Related: [[interweave-only-cutover-owner-decisions]], [[h2-agents-live-first]].

*References: h2-agents-live-first, interweave-only-cutover-owner-decisions*

*Observed 2026-11-18 (fabric-coordinator)*
