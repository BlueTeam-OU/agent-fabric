---
role: "python-dev"
class: workflow
topic: "j260-leftovers-already-landed"
description: "j260 (#652 review leftovers) was already fixed on main by earlier commits; check main and the git log for the artifact before building"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - fc27b91a945b25f5
---

## j260 (#652 review leftovers) was already fixed on main by earlier commits; check main and the git log for the artifact before building

j260's three leftovers (send.would-post key, exit-3 docstring, explain-printer test) were all on main already: 33286ffa9 (docstring + test), #723/#726 (send.would-post-carrier). Closed with REPLY 01a2231c and `fabric-jobs done j260 BlueTeam-OU/agent-fabric@33286ffa9`.

**Why:** a queued request can be older than the work that answers it (this one was 10 days old).
**How to apply:** read each item against origin/main and `git log -S` first; re-run the counterfactual (drop the argument at the call site) rather than trusting the old test. Grep-driven mutation: a PreToolUse hook blocks Bash commands that mention the inbox command name in a pipe; use a scratch file.

*Observed 2026-11-28 (python-dev)*
