---
role: "fabric-coordinator"
class: workflow
topic: "commit-message-with-dollar-pairs-via-file"
description: "a commit message heredoc holding `$$`, `$[` or `${` can trip the harness's rm safety check (\"could not be checked\"); write the message to a file and git commit -F it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5b3be4321c2ec5a1
---

## a commit message heredoc holding `$$`, `$[` or `${` can trip the harness's rm safety check ("could not be checked"); write the message to a file and git commit -F it

On 2026-12-05 (#786, j39), `git commit -q -F - <<'EOF' … EOF` whose message quoted shell syntax (`$${`, `$$[`, `$[ ]`, `${ }`)
was denied by the harness's built-in removal check ("could not be checked for dangerous rm operations: the shell may read
it differently than it was parsed"), though the command removed nothing. The same message written with Write to the
scratchpad and committed with `git commit -F <file>` went through.

**Why:** the check parses the whole command; quoted heredoc text with `$` pairs is read ambiguously, and it fails closed.
**How to apply:** when a commit message quotes shell metacharacters beyond a plain `$x`, Write it to a scratchpad file and
`git commit -F` it, as with GZCoord bodies ([[message-body-via-write-not-heredoc]]). This is no way around a real removal:
the command held none.

*References: message-body-via-write-not-heredoc*

*Anchors: `identities/prompt/git.md::passed through a quoted heredoc`*

*Observed 2026-12-04 (fabric-coordinator)*
