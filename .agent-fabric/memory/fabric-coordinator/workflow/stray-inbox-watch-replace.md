---
role: "fabric-coordinator"
class: workflow
topic: "stray-inbox-watch-replace"
description: "an inbox watch started outside the harness (shell & / disown) wakes nobody and blocks the real one"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 729998550550287d
---

## an inbox watch started outside the harness (shell & / disown) wakes nobody and blocks the real one

A `gzcoord-inbox --until-delivery` started with `&`/`disown` inside a Bash call is a stray: the harness
does not track it, so its delivery notifies no one, and the next harness-run watch exits at once with
"a watch is already running (pid N)". Killing it is refused by the pre-tool hook (by pattern and by pid).
The fix is one background Bash call: `gzcoord-inbox --until-delivery --replace` (run_in_background, timeout
7200000), which ends the stray and takes its place (fabric-h2, 2026-12-06).

**Why:** the watch must be the session's own background task, or a message waits unread.
**How to apply:** only ever arm it through Bash run_in_background; on "already running" with no watch of
this session's, use --replace, never kill.

*Anchors: `tools/fabric/gzcoord/inbox.py::REPLACE_USAGE`*

*Observed 2026-12-06 (fabric-coordinator)*
