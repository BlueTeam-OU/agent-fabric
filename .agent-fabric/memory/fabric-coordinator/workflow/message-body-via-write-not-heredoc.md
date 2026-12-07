---
role: "fabric-coordinator"
class: workflow
topic: "message-body-via-write-not-heredoc"
description: "filling a GZCoord message body inside a Bash heredoc can trip the post-review PreToolUse guard; write the file with Write instead"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ad66ab84cf6342a1
---

## filling a GZCoord message body inside a Bash heredoc can trip the post-review PreToolUse guard; write the file with Write instead

On 2026-12-04 (fabric-h2, j14), a Bash call that filled a REPLY body via a python heredoc and then ran gzcoord-send was refused by the PreToolUse hook that guards `fabric-pr post-review`: the body named a PR and a read-back/review, and the call held a variable and `;`, so the walk refused it as an unnameable command word.

**Why:** the guard scans the whole Bash command text, the heredoc body included.

**How to apply:** compose with `gzcoord-compose -o <scratch>/msg.txt`, write the full message with the Write tool, then run `gzcoord-send <absolute path>` bare in its own call. Related: [[fabric-h2-setup-lane]].

*References: fabric-h2-setup-lane*

*Anchors: `runtime/claude-code/hooks/post-review-shape-guard.py::Post the review as the bare command`*

*Observed 2026-12-04 (fabric-coordinator)*
