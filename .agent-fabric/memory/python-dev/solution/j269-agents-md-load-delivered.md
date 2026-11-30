---
role: "python-dev"
class: solution
topic: "j269-agents-md-load-delivered"
description: "j269 AGENTS.md load — hook layer in session-start.py, branch/commit, what was out of entry, suite red = load budget"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 55d1983dba9da2d5
---

## j269 AGENTS.md load — hook layer in session-start.py, branch/commit, what was out of entry, suite red = load budget

j269 (REQUEST 01a2094f, supply): `agents_md_layer()` in `runtime/claude-code/hooks/session-start.py` gives AGENTS.md as hook context unless CLAUDE.md or .claude/CLAUDE.md imports `@AGENTS.md`. Branch `develop-qzapp/python-dev-01/for/user/j983-agents-md-load`, commit 6a06a5e6; three cases in tests/test_session_start.py.

**Why:** Claude Code reads CLAUDE.md only; a project dropping CLAUDE.md would give sessions no instructions.

**How to apply:** the live-check file belongs under `operator/docs/live-checks/`, outside python-dev's entry (hook refuses): put its text in the REPLY. At load average ~54 after the 2026-11-23 crash the full run hit the 900 s per-suite budget on test_session_start (2m36 alone) and test_work_lifecycle (4 min alone); both pass alone, so say "full green not shown". `fabric-jobs deliver` wants the bare branch name or reply:<id>, not `owner/repo@branch`. See [[pgrep-wait-loop-matches-itself]]: I again wrote a pgrep -f wait loop that matched itself.

*References: pgrep-wait-loop-matches-itself*

*Anchors: `runtime/claude-code/hooks/session-start.py::agents_md_layer`*

*Observed 2026-11-23 (python-dev)*
