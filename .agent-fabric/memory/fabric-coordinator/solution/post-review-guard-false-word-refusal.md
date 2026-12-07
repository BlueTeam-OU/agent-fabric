---
role: "fabric-coordinator"
class: solution
topic: "post-review-guard-false-word-refusal"
description: "post-review guard refuses `gzcoord-send $S/x`, `fabric-python … \"$f\"` or `$(( ))` beside a heredoc or `<` — cause, fix (j36) and the way through until it is distributed"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - faae6ee7daffbcbc
---

## post-review guard refuses `gzcoord-send $S/x`, `fabric-python … "$f"` or `$(( ))` beside a heredoc or `<` — cause, fix (j36) and the way through until it is distributed

runtime/claude-code/hooks/post-review-shape-guard.py refused ("a command word the walk cannot name")
any expanded argument of a program missing from its PLAIN list when the line also held a `<`, a
heredoc or the text post-review (a path like `…/post-review-shape-guard.py` counts). Of 26 refusals
in operator-fabric-h2's transcripts up to 2026-12-04, 21 were gzcoord-send / fabric-python /
fabric-review / gzcoord-inbox / fabric-ctl with `$S/…`; one was `$(( ($(date)-s)/1e6 ))` read as a
subshell. Fixed in 721d6e401 (j36, on the j5 branch): every commands.json command not in
`not_allowed` counts as plain, and `$(( ))` closed by `))` holds no command word.

Until that is merged and distributed, the guard that fires is the managed snapshot, so the old
behaviour holds: put the commands in a script file and run `bash /abs/path/script.sh` (no expansion
on the line), or Write the body file and send it bare.
Still refused after the fix, by design: `bash $S/run.sh`, a script by path with `$S` arguments,
and an array literal `args+=(… "$x")`.

*Anchors: `runtime/claude-code/hooks/post-review-shape-guard.py::fabric_plain`, `runtime/claude-code/commands.json::not_allowed`*

*Observed 2026-12-04 (fabric-coordinator)*
