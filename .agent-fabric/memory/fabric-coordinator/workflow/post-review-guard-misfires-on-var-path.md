---
role: "fabric-coordinator"
class: workflow
topic: "post-review-guard-misfires-on-var-path"
description: "A Bash call that runs gzcoord-send on a $VAR path, after a heredoc in the same call, is refused by the post-review hook; use literal paths and separate calls"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b29c5befc17e2c19
---

## A Bash call that runs gzcoord-send on a $VAR path, after a heredoc in the same call, is refused by the post-review hook; use literal paths and separate calls

2026-12-01 (j1145): `S=<scratch> && python3 - <<'EOF' … EOF` followed by
`gzcoord-send $S/msg.txt` in one call was refused by the PreToolUse
fabric-pr post-review guard ("a command word the walk cannot name").
Nothing in that call was a review post.

**Why:** the guard walks every command word. A variable-built path,
or the words in a heredoc, trip its review pattern.

**How to apply:** fill the message file in one call, then run
`gzcoord-send <literal absolute path>` bare in a second call. See
[[guard-reads-heredoc-beside-bash]].

Hit twice more on 2026-12-01 (j1063): `cat > $D/req.yaml <<'EOF'` then `fabric-review brief $D/…` in one call; and a `for` loop with `read … <<<"$spec"` and `gzcoord-send $S/…`. Any `<` (heredoc, here-string, redirect) plus a $-built path trips it: write files with the Write tool, then one bare command per call.

*References: guard-reads-heredoc-beside-bash*

*Anchors: `runtime/claude-code/hooks/post-review-shape-guard.py::a command word the walk cannot name`*

*Observed 2026-12-01 (fabric-coordinator)*
