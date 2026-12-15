---
role: "fabric-coordinator"
class: workflow
topic: "review-dispatch-header-inline"
description: "a review dispatched with only a path to its brief cannot be posted; the dispatch header must be the prompt's first fenced block"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 91b353f9b3578e66
---

## a review dispatched with only a path to its brief cannot be posted; the dispatch header must be the prompt's first fenced block

#890 round 9 (2026-12-14): I sent the code-review agent a prompt that only named the brief's file path.
The agent read the file and returned a correct report, but `fabric-pr post-review` refused it:
"the dispatch_id … names no rendered brief: the subagent ledger has no dispatch row of it".
The ledger hook takes attribution from the **first fenced block of the subagent's first user
message**, which has to be the `agent-fabric-dispatch v1` header. A bare path in the prompt gives it
no header to read.

**Why:** the whole review round was wasted for gating. The report could still be saved with
`fabric-review save`, so its findings were usable, but it could not be posted.

**How to apply:** start the prompt with the header block exactly as `fabric-review brief|next` printed
it, then point to the brief file for the rest (a 60–90 KB brief need not be pasted). Pasting the
whole brief verbatim also works. Related: [[review-request-file-via-write]].

*References: review-request-file-via-write*

*Anchors: `runtime/claude-code/hooks/subagent-ledger.py::The brief's first fenced block is an`*

*Observed 2026-12-14 (fabric-coordinator)*
