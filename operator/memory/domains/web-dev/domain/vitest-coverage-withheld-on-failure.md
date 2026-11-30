---
role: "web-dev"
class: domain
topic: "vitest-coverage-withheld-on-failure"
description: measuring Vitest coverage on a loaded host — a run with any failed test prints no coverage report unless reportOnFailure is set
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "web-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2673d8a0c10d7db7
  - f33007ca810a4758
---

## measuring Vitest coverage on a loaded host — a run with any failed test prints no coverage report unless reportOnFailure is set

Vitest 5 (`@vitest/coverage-v8`) prints no coverage summary at all when any test fails, unless
`--coverage.reportOnFailure` is passed. On a contended host (load ~150 on 10 cores, 2026-10-19)
gzapp admin_web at full concurrency failed 32 tests, 22 of them timeouts, and printed no number;
at `--maxWorkers=3` it failed 2 and reported. Measure with
`--maxWorkers=3 --coverage.reportOnFailure --coverage.reporter=json-summary` and say in the report
which tests failed, because a failed test's lines count as uncovered and lower the number.

To prove a configured threshold is enforced without a full run, run one small test file under
`--coverage`: it must fail with "does not meet global threshold (N%)".

Seen on gzapi-org/gzapp#1137. Related: [[test-setup-must-separate-wrong-impl]].

The same load also breaks plain full runs, coverage or not. At load
average 50-60, a full advertiser_web run fails 2-6 tests, and the failing
set is different each run: findBy waits and 15 s timeouts in files the
change does not touch. Each of those files passes when run alone. Before
calling a miss load and not your change, rerun every failing file alone
and compare the failing sets of two full runs. Then report it as
"N of M, these misses, each passes alone". Never report it as green
(reflection 2026-W47; sources 01a1d771-37aa-716e-82d9-c2d73bf60391,
01a1d84d-d622-7509-847c-215840d341fd).

*References: test-setup-must-separate-wrong-impl*

*Observed 2026-11-17 (web-dev)*
