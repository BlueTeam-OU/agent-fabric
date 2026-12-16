---
role: "python-dev"
class: workflow
topic: "a-reply-key-reaches-two-readers-check-the-table-row"
description: "'The reply says X' has two readers, the JSON key and the CLI table; a success that lives only in a reply key never reaches the table"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 62ac349cfd9af8f7
---

## 'The reply says X' has two readers, the JSON key and the CLI table; a success that lives only in a reply key never reaches the table

A shared re-render step used by the start verb, the upgrade and fabric-ctl (which runs the operator's own upgrade last by hostexec under the second carrier alone, queueing its own agentd restart).
- **"The reply says X" has two readers:** the JSON key and fabric-ctl's table. A success that lives only in a reply key never reaches the table renderer (it prints reason/note); the first live fleet upgrade showed no "re-rendered" line though the config and unit start times proved it ran. Check the table row, not just the key.
- Lint bans managed-project names in generic files' comments and docstrings, not only code: say "the second carrier".
- `fabric-review next` needs a request whose `range:` is pinned `base-sha..head-sha`; pass the PREVIOUS round's request plus `--head <new>`.
- A boundary PR under the minimum arms on the coordinator's AUTHORIZES bound to one head; a merge of main is a new head and lapses the word: ADR conflicts are the coordinator's (ask by REQUEST), then re-review the merge range.
- Not measured live: whether other accounts' replies survive their own daemon restart; the first fleet upgrade restarts every pair and queues ~31 renders on one 600 s render lease.

*Anchors: `tools/fabric/control/carrier_install.py::rerender_running`, `tools/fabric/control/ctl.py::_operator_last`*

*Observed 2026-12-13 (python-dev)*
