---
role: "python-dev"
class: workflow
topic: "j277-roster-rerender-merged-727"
description: "Review and arm mechanics for a boundary PR under 8 work commits - pinned re-review range, AUTHORIZES id per head, lint bans project names in comments"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4cea4a70b8bd7460
---

## Review and arm mechanics for a boundary PR under 8 work commits - pinned re-review range, AUTHORIZES id per head, lint bans project names in comments

The change these lessons came from (j277 + j278, 2026-11-29): `carrier_install.rerender_running` shared with `carrier_start`, `upgrade.rerender_roster`, and fabric-ctl running the operator's own `upgrade fabric` last by hostexec under the second carrier alone, queueing its agentd restart itself.

**Why / how to apply (things that cost rounds):**
- The lint bans managed-project names (e.g. "InterWeave") in generic files' comments and docstrings, not only code: say "the second carrier".
- `fabric-review next` needs a request whose `range:` is pinned `base-sha..head-sha` (full shas); pass the PREVIOUS round's request plus `--head <new>`, not a request already ending at the new head ("head has not moved").
- A security-boundary PR under 8 work commits arms on the coordinator's AUTHORIZES message bound to one head: `fabric-pr arm N --authorization <message-id> --basis "..."`. A merge of main onto the branch is a new head and lapses the word; ADR conflicts are the coordinator's to resolve (ask by REQUEST, they merge main in), then re-review the merge range.
- The hook refuses commands that carry heredocs mentioning post-review; write helper scripts with Write and run plain commands. Post a subagent's report verbatim from a Write-d file, indentation stripped.
- "The reply says X" has two readers: the JSON key and fabric-ctl's table. A success that lives only in a reply key never reaches `_table_upgrade` (prints reason/note); the first live fleet upgrade showed no "re-rendered" line though the config and unit start times proved it ran. Check the table row, not just the key.
- Not measured live: whether other accounts' replies survive their own daemon restart under the carrier alone; the first fleet upgrade after this restarts every pair, clients twice, and about 31 renders queue on one 600 s render lease.

*Anchors: `tools/fabric/control/carrier_install.py::rerender_running`, `tools/fabric/control/ctl.py::_operator_last`*

*Observed 2026-11-29 (python-dev)*
