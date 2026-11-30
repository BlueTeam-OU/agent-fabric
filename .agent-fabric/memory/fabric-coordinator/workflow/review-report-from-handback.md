---
role: "fabric-coordinator"
class: workflow
topic: "review-report-from-handback"
description: "post a code-review subagent's report by extracting the SubagentHandback tool_use input from its task JSONL; fabric-review next needs `save PR N` first"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 03f0f1354c88fca9
  - 5241f9a693b809bc
---

## post a code-review subagent's report by extracting the SubagentHandback tool_use input from its task JSONL; fabric-review next needs `save PR N` first

In a code-review dispatch, the report text is the input string of the `SubagentHandback` tool_use inside the task output JSONL. Extract it with a short Python script: pick the string value that contains `Finding:` and write it to `report-round-N.md`. Then `fabric-pr post-review <PR> < file`, run bare, nothing else in the call. Then `fabric-review save <PR> <N> < file`.

`fabric-review next REQ --pr <PR> --head HEAD` refuses with "no round saved" until that save has run. It writes the next request as `<req>-rrK.json`.

A fix commit made by a subagent may carry `Kind: work`. Amend it to just `Answers:`, and the hook stamps it review-fix. (#706, j1086, 2026-11-25)

Related: [[review-rounds-without-saved-request]].

*References: review-rounds-without-saved-request*

*Observed 2026-11-25 (fabric-coordinator)*
