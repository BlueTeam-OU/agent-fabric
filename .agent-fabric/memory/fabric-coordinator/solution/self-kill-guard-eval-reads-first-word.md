---
role: "fabric-coordinator"
class: solution
topic: "self-kill-guard-eval-reads-first-word"
description: "why a word window before canonical() misses a wrapped command in the harness's eval, and what still misses (j761)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0fb888536e15354a
---

## why a word window before canonical() misses a wrapped command in the harness's eval, and what still misses (j761)

runtime/claude-code/hooks/self-kill-guard.py is_inbox() asks every argv word as a command start, but the harness's
`eval '…'` string only from its first word. A three-word window (NAMING_WORDS) before canonical() therefore missed
`X=1 env command fabric gzcoord inbox` there; fixed 66c29f272 (j761, on #747) by passing the rest of the words whole.
Still missed inside eval: `timeout 600 fabric gzcoord inbox` (canonical() does not skip timeout), and any wrapper when
the command table is unreadable (the _spelled() fallback reads named[:3] only). Probe with SHELL_HEAD/SHELL_TAIL
around the command, not with a bare argv list, or the any-word loop hides the miss.

*Anchors: `runtime/claude-code/hooks/self-kill-guard.py::_names_inbox`, `runtime/claude-code/hooks/self-kill-guard.py::_spelled`*

*Observed 2026-12-01 (fabric-coordinator)*
