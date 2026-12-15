---
role: "python-dev"
class: workflow
topic: "review-pointer-prompt-not-ledgered-paste-brief-j211"
description: "a code-review dispatch whose prompt only points at a brief file left no ledger dispatch row, so post-review refused"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2a9c1b284eed51eb
---

## a code-review dispatch whose prompt only points at a brief file left no ledger dispatch row, so post-review refused

j211 (#854): dispatching code-review with a prompt "read the brief at <file>" gave a ledger row with `purpose: other-subagent`, `dispatch_id: null`; `fabric-pr post-review` then refused ("no dispatch row"). The same review re-dispatched with the brief text, header fence first, pasted as the prompt was ledgered and posted. Corrects [[review-dispatch-brief-by-file-when-too-long]]: the pointer worked once, not reliably; paste the brief.

**Why:** the ledger row is made from the prompt's header; an unledgered report cannot be posted, and the head may have moved by the time you notice.

**How to apply:** paste `fabric-review brief` output verbatim as the prompt (about 6 KB is fine); check `grep -c <dispatch_id> ledger.jsonl` only if post-review refuses. A review-fix commit moves the head: the owner's arm word is per head, so ask again; post-review must be the bare command with `<` redirect.

*References: review-dispatch-brief-by-file-when-too-long*

*Anchors: `runtime/claude-code/review/README.md::agent-fabric-dispatch`*

*Observed 2026-12-10 (python-dev)*
