---
role: "fabric-coordinator"
class: workflow
topic: "rereview-brief-by-file"
description: "a long re-review brief can be dispatched as its dispatch block plus \"read the rendered brief at <scratchpad path>\"; the gate counted all five rounds of #685"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7b5b5b51286950d5
---

## a long re-review brief can be dispatched as its dispatch block plus "read the rendered brief at <scratchpad path>"; the gate counted all five rounds of #685

`fabric-review next` renders a re-review brief that carries the whole previous report (42 KB on round 2 of
BlueTeam-OU/agent-fabric#685, 2026-11-22). Dispatching the `agent-fabric-dispatch v1` block verbatim, followed by
"the complete rendered brief is the file <scratchpad>/brief-<pr>-r<n>.md; read it whole and follow it", worked: the
code-review agent read it, answered by number, and `fabric-pr gate 685` read "head reviewed: claude ✓"; the arm
passed. Also: `fabric-review next` needs the previous request's range pinned to commit ids (it refuses `HEAD`), and
the report is extracted from the subagent transcript's SubagentHandback input by a script, never read whole.
A small fix range keeps surfacing one prose slip per round; wrap and resolve every citation before committing.
See [[review-rounds-without-saved-request]].

*References: review-rounds-without-saved-request*

*Anchors: `bin/fabric-review::next REQUEST`*

*Observed 2026-11-22 (fabric-coordinator)*
