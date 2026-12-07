---
role: "fabric-coordinator"
class: workflow
topic: "review-request-file-via-write"
description: "Write a fabric-review request YAML with the Write tool, not a Bash heredoc: the post-review shape guard refuses a Bash call that names the review words; and the subcommand is `fabric-review brief <request>`, not `brief render`"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 22d4fc8522577648
---

## Write a fabric-review request YAML with the Write tool, not a Bash heredoc: the post-review shape guard refuses a Bash call that names the review words; and the subcommand is `fabric-review brief <request>`, not `brief render`

On 2026-12-02 (j1194, #755), a Bash heredoc that wrote `request-round-1.yaml` and then ran
`fabric-review brief` was refused by the PreToolUse post-review shape guard. The guard reads the
whole command and found a command word it could not name.

`fabric-review brief render <file>` is also wrong: it prints the review_brief.py usage and exits 2.
The working form is `fabric-review brief <request.yaml> > brief-round-N.md`.

**Why:** the guard fails closed on any compound Bash command that carries the review words.

**How to apply:**
- Write the request and the report with the Write tool, under
  `~/.local/state/agent-fabric/agents/<login>/reviews/<copy>/pr-<n>/`.
- Run the brief render as its own Bash call.
- Post with the bare `fabric-pr post-review --repo <o/r> <n> < <report>`.
- Related: [[review-rounds-without-saved-request]].

2026-12-03 (j1190): the same refusal hit two calls that named neither `fabric-pr` nor
`post-review`: a python heredoc then `gzcoord-send $S/msg.txt`, and `git commit -F - <<'EOF'`
then `adr.py --root $PWD`. Both had a `$VAR` expansion in a compound command. Split into
single calls with literal paths (Write for the message, `git commit -F <file>`), they passed.
Over-match not yet traced in the guard (job j1256).

*References: review-rounds-without-saved-request*

*Anchors: `bin/fabric-review`, `runtime/claude-code/hooks/post-review-shape-guard.py`*

*Observed 2026-12-03 (fabric-coordinator)*
