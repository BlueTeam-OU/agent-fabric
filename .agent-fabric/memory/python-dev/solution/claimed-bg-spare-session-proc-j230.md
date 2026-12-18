---
role: "python-dev"
class: solution
topic: "claimed-bg-spare-session-proc-j230"
description: "j230/j234 — under claude 2.1.332 a claimed `claude --bg` spare keeps argv[0] 'claude bg-spare'; claim socket gone tells it from an idle spare"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e50f1f224e1e7240
---

## j230/j234 — under claude 2.1.332 a claimed `claude --bg` spare keeps argv[0] 'claude bg-spare'; claim socket gone tells it from an idle spare

Measured on develop-qzapp 2026-12-07 (claude 2.1.332): a bg session started while a spare is free is the spare process itself: comm 2.1.332, argv[0] `claude bg-spare`, argv[2] `<dir>/<id>.claim.sock`, MCP servers as children; session_proc, fresh.session_pid and review_brief returned None. A bg session started with no spare free has argv[0] the versioned binary path and was found. Only fact separating a claimed from an idle spare: the claim socket file is removed on claim (idle spare: socket present, no children, cwd the spare dir). A `claude --bg` from the agent shell has no token ("Not logged in"), so a logged-in read-back is not doable there.
**Why:** #804's rule refused every bg-spare (j888 read an idle one). **How to apply:** fix = `is_claimed_spare` (title + --bg-spare + *.claim.sock + FileNotFoundError); the patch is `a session scratch path` (plus the mutation script j234-mut.py) and a stash entry tagged j230-wip-tag; job j234 turns it into a PR. Traps: `claude --bg` then `claude stop`/`rm` the session; a commit after a worked job needs a fresh session (`fabric-jobs switch`) and the PreToolUse guard refuses `$(...)` loops, so write /proc scripts to a file.

*Anchors: `agent-fabric:tools/fabric/session_proc.py::matches`*

*Observed 2026-12-07 (python-dev)*
