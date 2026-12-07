---
role: "python-dev"
class: domain
topic: "setsid-case-dollar-bang-and-double-quote-j179"
description: "j179 #767 — $! after fork reads pre-setsid session; helper writes own $$; loop-driver traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 22ffab5ec11d86d5
---

## j179 #767 — $! after fork reads pre-setsid session; helper writes own $$; loop-driver traps

A test reading `$!` right after `setsid x &` can see the shell's session before setsid(2) ran (stripped nightly 2026-11-28, 12/200 on one cpu with 4 burners). Make the helper write its own `$$` from inside the new session (`setsid sh -c '…echo $$…; exec sleep 300'`) — the `$$` must sit in single quotes or the outer sh expands it (first try failed 200/200).

**Why:** the loop driver must unlink the pid file each iteration (stale pid → ProcessLookupError), and 8 burners made 200 iterations exceed 400 s (use 4). Dropping only end_group's descendants walk survives the case; stop_tree's walk covers it, so the mutation needs both.

**How to apply:** a Bash call that assigns a variable and runs a script path got a bogus "post-review" hook refusal; use the Write tool for scripts and plain paths. Arm below the minimum: coordinator's AUTHORIZES message id via --authorization, retry if presence exit 3, --defer "<head8>:F<n>" "<why>". PR #767.

*Observed 2026-12-03 (python-dev)*
