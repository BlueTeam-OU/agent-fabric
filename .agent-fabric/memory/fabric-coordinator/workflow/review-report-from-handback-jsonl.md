---
role: "fabric-coordinator"
class: workflow
topic: "review-report-from-handback-jsonl"
description: "a code-review subagent's report arrives as a hand-back message; to post it, extract the string from its task output JSONL, never retype it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c42132d8c0eb2eeb
---

## a code-review subagent's report arrives as a hand-back message; to post it, extract the string from its task output JSONL, never retype it

A review-class subagent returns its report through a hand-back message, and the
task's output file is the full JSONL transcript (too big to read). To get the
report into a file for `fabric-pr post-review <n> < file`, walk every JSON
value in the JSONL and keep the longest string that holds both
`agent-fabric-dispatch v1` and the last `Finding:`/`Judgement:` line. Do not
look only at assistant text blocks: the report sits in the hand-back tool
call's input. First used on #877 (j251, 2026-12-12), rounds 1 and 2.

**Why:** if you retype or paraphrase the report, it is no longer the review
class's report, and the gate counts only that report.
**How to apply:** use a short fabric-python script that writes to the
scratchpad. Then post with one bare `fabric-pr post-review`, and after that
run `fabric-review save <n> <round> <` with the same file.

*Anchors: `bin/fabric-pr::post-review`, `bin/fabric-review::save`*

*Observed 2026-12-12 (fabric-coordinator)*
