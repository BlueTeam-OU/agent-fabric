---
role: "rust-ui-dev"
class: domain
topic: "test-waits-end-on-condition"
description: A test wait whose own timeout reads as a clean stop fails far from its cause under load; end each wait on its condition, bound it generously, fail loud naming the wait
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 622bae1f003921fb
---

## A test wait whose own timeout reads as a clean stop fails far from its cause under load; end each wait on its condition, bound it generously, fail loud naming the wait

On a loaded host (full workspace run, the host's other test binaries in parallel) end-to-end
tests fail far from their cause when a wait carries its own short timeout and the code under test
treats that timeout as a normal stop: InterWeave's `listen` drained 28 of 60 rows inside its 10 s
stop and the assertion failed on the count, not on the wait (2026-11-17). The same week two
Claude Channel tests failed only under full-suite load (a discovery dial rescheduled 30 s, a
status read early) and passed alone six times (2026-11-25).

- Every wait ends on the condition it waits for, under a generous bound (~120 s) whose expiry
  FAILS the test, names the wait and quotes what was printed so far.
- A negative window ("nothing arrives for N s") is timed from the event that would cause it,
  not from the start of the test.
- An assertion on how much work happened within wall-clock time is a speed floor, the same
  flaw: count what met its preconditions instead.
- Fix the class at once (every test sharing the helper), not the one that flaked.

- Put the bound in the shared helper, one funnel that panics with the step's name past the
  patience, so every caller inherits it (#797 review).
- A wait holds ONE connection across its polls: an admin connection opened per 100 ms poll
  exhausted the daemon's admin slots under load ("Overloaded") and the merge queue evicted an
  unrelated PR. Reopen only after transient refusals, keep the last refusal for the deadline
  message, and route one-shot opens through the same retry.

**How to apply:** when a test fails only under load, find the wait that stopped "cleanly" before
blaming the code; when writing one, grep the helper's other users and fix them together.

*Observed 2026-12-01 (rust-ui-dev)*
