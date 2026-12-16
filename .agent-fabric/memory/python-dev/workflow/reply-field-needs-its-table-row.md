---
role: "python-dev"
class: workflow
topic: "reply-field-needs-its-table-row"
description: "A control-op reply field or state the fabric-ctl table/status never prints is invisible success; a state held only on the account (hold) is invisible from the coordinator — surface it and test the rendering"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bf215ee05ad5cb94
---

## A control-op reply field or state the fabric-ctl table/status never prints is invisible success; a state held only on the account (hold) is invisible from the coordinator — surface it and test the rendering

Seen twice in reflection pass 2026-W50: `upgrade fabric` replied `roster: re-rendered` but `_table_upgrade` printed only reason, note and settings, so a live check read the success as "nothing happened" (2026-11-29, fix in #738); and a missed `unhold` on one account stayed held three days because `status` never read hold.json (2026-12-01..04, fix in #792).

- When a control op adds a field to its reply, add it to the human table in the same change and test the table text, with a mutation that drops the column. A failure already lands in `reason`; success has no word unless the table gives it one.
- State that lives only on the account is invisible from the coordinator until a status op reads it. Name it in `status` and mark the account in the fabric-ctl table.
- A live check says which fact it read (config.yaml mtime, unit start time, `grep -c` of the PeerId), not what the table showed.

**How to apply:** any new `ops/*.py` reply field or per-account state; see [[j279-738-roster-table-state]].

*References: j279-738-roster-table-state*

*Observed 2026-12-07 (python-dev)*
