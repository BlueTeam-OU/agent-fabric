---
role: "fabric-coordinator"
class: solution
topic: "guard-drop-stop-rule-not-safe-side"
description: "self-kill-guard here-document drop — \"stop dropping\" is NOT the safe side; gate any change by a differential of decision() against main before review (#689, 2026-11-23)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - accf7be15a9458ac
---

## self-kill-guard here-document drop — "stop dropping" is NOT the safe side; gate any change by a differential of decision() against main before review (#689, 2026-11-23)

In `runtime/claude-code/hooks/self-kill-guard.py`, ending the here-document drop early (keeping a body judged)
can WEAKEN the guard: a kept quoted body with a stray quote (`it's`) makes shlex swallow a later kill line.
Probe: `[ -f x ]` / `cat <<'X'` / `it's` / `X` / `k"$p"i"$q"l"$r"l"$t" -1` / `'` — main denies, a stop rule passes it.

#689 (j895) went six review rounds with a P1 each: a hand-written closer/stack rule, then a stateless
opener rule, then shared `strip_non_arguments` edits (escaped-char tracking broke backslash-newline + `#`).
Owner chose to revert the guard to main's and merge the records alone; findings F18, F20-F23 deferred to j895.

How to apply when j895 resumes:
- Gate BEFORE review: seeded multi-line differential of `decision()` at the tree against main loaded from
  `git show origin/main:…` — nothing main denies may come back None/ask (except named cases).
- A `bash -n` single-line oracle is too weak alone; it misses balanced-but-misread lines (P-8: `<<"n\"'"\'`).
- Prefer a dual reading (bodies dropped vs kept, stricter verdict wins) over new stop rules.
- Don't touch `strip_non_arguments` for the drop path: `segments` shares it.
- "Unkillable by the suite" means a missing input, not a redundant check (removing the quote test made F14).
Related: [[review-and-guards]], [[owner-arm-word-689]].

*References: owner-arm-word-689, review-and-guards*

*Observed 2026-11-23 (fabric-coordinator)*
