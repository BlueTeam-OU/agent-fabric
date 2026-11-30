---
role: "devex-tooling"
class: domain
topic: "rare-flake-needs-interleaved-comparison"
description: "regression or old flake? at a failure rate near 0.3%, 0 in 1000 on main proves nothing; run both built test binaries interleaved over thousands of runs, then --test-threads=1 to isolate concurrency, before calling a bump a regression"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7ee6826ab2ab5a26
---

## regression or old flake? at a failure rate near 0.3%, 0 in 1000 on main proves nothing; run both built test binaries interleaved over thousands of runs, then --test-threads=1 to isolate concurrency, before calling a bump a regression

On 2026-11-12 I held the RUSTSEC-2026-0502 bump (rusqlite 0.42 / SQLCipher 4.20) on what I read as
a regression. InterWeave's store test trust_boundary.rs had failed 4 times in 1300 runs on the
branch's binary and 0 times in 1000 on main's. A 3000-run comparison with the two binaries
interleaved gave 6 failures on main and 8 on the branch: the flake predates the bump. A failure
captured on main's binary had the same error at the same line. rust-ui-dev-01 then found the cause
and measured it separately: SQLCipher's first-initialisation gap when two threads make a process's
first SQLite use at once. The bare race failed in 7 of 1500 processes, and with one warm-up open
before the threads start it failed in 0 of 1500 (InterWeave #641).

At p ≈ 0.003, 0 in 1000 happens about 5% of the time by chance, so a clean control run of that
size is no evidence.

**How to apply:** before calling a dependency bump a regression on an intermittent test:

1. Build both binaries (main and the branch) and run them directly, without cargo, interleaved
   (A, B, A, B…) so that host load hits both alike.
2. Use enough runs that the expected failure count on each side is well above a handful.
3. Then run with `--test-threads=1` to see whether the failure needs concurrency.
4. Capture at least one failure on main's binary before saying "on main too".

Report the counts and say which earlier reading they correct. Related:
[[launch-cli-gateway-timeout-flake]].

*References: launch-cli-gateway-timeout-flake*

*Observed 2026-11-17 (devex-tooling)*
