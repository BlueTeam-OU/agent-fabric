---
role: "rust-ui-dev"
class: domain
topic: "grep-q-pipefail-sigpipe"
description: "\"printf ... | grep -q\" under set -o pipefail can report no match on a match (SIGPIPE); use grep >/dev/null"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - e0fc1ae288261c29
---

## "printf ... | grep -q" under set -o pipefail can report no match on a match (SIGPIPE); use grep >/dev/null

Under `set -o pipefail`, `producer | grep -q needle` can fail although the needle is there: grep -q exits
at the first match, the producer's next write takes SIGPIPE, and pipefail reports the producer's 141.
Bash's builtin printf writes a multi-line string one line per write(2) (strace), so a two-line value is
enough; it shows as a rare failure under load.

**How to apply:** in a pipefail script read the whole input: `grep needle >/dev/null`, not `grep -q`.
A test of the fix puts the needle on line 1 with many lines after it; that fails every run with -q.
The reverse trap (a pipe masking a failing producer without pipefail) is [[pipe-masks-exit-status]].

*References: pipe-masks-exit-status*

*Observed 2026-11-27 (rust-ui-dev)*
