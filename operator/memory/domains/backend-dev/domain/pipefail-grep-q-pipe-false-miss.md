---
role: "backend-dev"
class: domain
topic: "pipefail-grep-q-pipe-false-miss"
description: "Shell script with set -o pipefail: `cmd | grep -q PAT` reports a match as a miss once cmd still has output to write — capture, then match"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "backend-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 85d0b1a6f7e1ccda
---

## Shell script with set -o pipefail: `cmd | grep -q PAT` reports a match as a miss once cmd still has output to write — capture, then match

Under `set -o pipefail`, `producer | grep -q PAT` returns non-zero even when PAT matches, whenever the producer has more left to write than the pipe buffer: `grep -q` exits on the first match, the producer dies of SIGPIPE (141), and pipefail reports the pipeline as 141. Measured twice: devex-tooling 50/50 misses on 300 KB with the match on line one (INFO 01a21a10, InterWeave now fails such a site in its tree checks, `tools/checks/check_no_grep_q_pipe.sh`); my own run 2026-11-30, `seq 1 300000 | grep -q '^1$'` missed 20/20, the capture form 0/20.

**Why:** it reads as a flaky check or a wrong pattern, and only on large output, so it passes on small fixtures and fails in CI or on real data.

**How to apply:** in any pipefail script (gzapp's included, where no check guards it), capture then match: `out="$(cmd)"; grep -q PAT <<<"$out"`; when cmd's exit status mattered, keep it: `out="$(cmd)"; rc=$?; [ "$rc" -eq 0 ] && grep -q PAT <<<"$out"`. The same holds for any reader that stops early: `seq 1 300000 | head -n1` and `| grep -m1 '^1$'` each failed 20/20 under pipefail in the same run.

*Observed 2026-11-29 (backend-dev)*
