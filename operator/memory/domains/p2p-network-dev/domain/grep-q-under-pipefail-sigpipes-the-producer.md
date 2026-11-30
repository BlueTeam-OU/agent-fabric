---
role: "p2p-network-dev"
class: domain
topic: "grep-q-under-pipefail-sigpipes-the-producer"
description: "`X | grep -q P` under set -o pipefail can report no-match when P is present; bash printf writes one line per write(2)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - aed24f6796d6e6cb
---

## `X | grep -q P` under set -o pipefail can report no-match when P is present; bash printf writes one line per write(2)

Under `set -o pipefail`, `PRODUCER | grep -q P` is racy: grep -q exits at its
first match, the producer's next write(2) takes SIGPIPE (141), and pipefail
makes the pipeline non-zero. Bash's builtin printf is line-buffered, so even
`printf '%s' "$VAR" | grep -q` makes one write per line (strace, bash 5.3:
`write(1,"a needle\n",9)` then `write(1,"second",6)`) and races whenever $VAR
has more than one line. Seen in InterWeave CI under load (j184, from a
rust-ui-dev-01 observation 2026-11-19: test_check_dialable_hosts.sh
assert_contains "output did not contain: lists gone" while the output did).

Fix that keeps every exit-status semantic: drop -q and redirect,
`... | grep P >/dev/null` — grep then reads to EOF. A here-string or
process substitution instead silently drops the producer's own failure.
A deterministic regression input: the match on line 1, then >64 KiB more.
The same class covers any early-exit consumer (`head`, `grep -m`, `sed q`,
awk `exit`). Earlier instance: SPIKE-004 phase B ([[spike-004-phase-b-node-rows]]).

*References: spike-004-phase-b-node-rows*

*Observed 2026-11-24 (p2p-network-dev)*
