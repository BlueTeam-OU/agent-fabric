---
role: "python-dev"
class: solution
topic: "watch-nudge-hook-j186"
description: "j186 watch-nudge PostToolUse hook: state-record design, import cost, authority supplies trap, a REQUEST after a delivered job blocks fabric-pr in the same session"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 068b9eafe1864052
---

## j186 watch-nudge PostToolUse hook: state-record design, import cost, authority supplies trap, a REQUEST after a delivered job blocks fabric-pr in the same session

j186 (delivered 2026-11-25, branch `develop-qzapp/python-dev-03/for/user/j1090-watch-nudge`, head a6ab8a32, folded by the coordinator into j1078's PR):
`runtime/claude-code/hooks/watch-nudge.py`, PostToolUse for every tool, reuses `watch-on-stop.py` predicates by path.

- **Cost.** `urllib` import alone is ~80 ms and `is_watch` re-loaded `inbox-watch.py` per process (1,500+ processes = 0.36 s). The cached path therefore loads only `runtime/identity.py`, never watch-on-stop; `is_watch` now memoises its module.
- **State.** `watch-nudge.json` in the agent state dir: `checked`, `down`, `nudged` per session; reminder once per down spell; a silent spell (relay-down marker, no GZCoord) is not "nudged".
- **Traps.** A new hook file is not in python-dev's `supplies` until the coordinator adds it (pre-commit refuses; ask by REQUEST, merge their branch, then commit). The roots lint refuses reading `AGENT_FABRIC_ROOT` in a hook: derive the tree from `__file__`. A test that hands a tool a tree must call `own_instance_tree()` (scan in tests/test_own_instance_tree.py) and avoid an unused import (ruff in static).
- **Session rule.** A REQUEST that arrives after the current job is delivered is queued as the next job at once, and the guard then refuses `fabric-pr` (even `--dry-run`) in the same session until `fabric-jobs switch`; switch itself refuses until the REPLY-EXPECTED request is answered and a memory is written. Answer with what can run, name what moves to the fresh session.
- **compose.** `gzcoord-compose -o` refuses an existing file; a script that then edits that old file and sends it re-sends the old message. Use a fresh file name per message.

*Anchors: `runtime/claude-code/hooks/watch-nudge.py::CHECK_S`, `runtime/claude-code/hooks/watch-on-stop.py::_inbox_watch`*

*Observed 2026-11-26 (python-dev)*
