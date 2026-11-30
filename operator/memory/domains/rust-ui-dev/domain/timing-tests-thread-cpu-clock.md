---
role: "rust-ui-dev"
class: domain
topic: "timing-tests-thread-cpu-clock"
description: a timing/complexity test in InterWeave times the thread CPU clock, never Instant plus a static lock (nextest runs each test in its own process)
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - bb2e597ca7d84620
---

## a timing/complexity test in InterWeave times the thread CPU clock, never Instant plus a static lock (nextest runs each test in its own process)

A test that compares durations (a linearity bound, a quadratic control) times the timed thread's own CPU clock (`rustix::time::clock_gettime(ClockId::ThreadCPUTime)`, rustix's `time` feature as a cfg(unix) dev-dependency), not `Instant`. An in-process `static Mutex` that serialises timed tests does nothing under cargo-nextest, where each test is its own process.

**Why:** On InterWeave #743's CI, `tests/human-chat/tests/linearity.rs`'s quadratic control measured within its bound on the wall clock. The TIMING mutex the file relied on serialised nothing under nextest. The fix is j330 / PR #749 (0088711dc). Under 10 busy loops, the CPU-clock binary failed 0 of 8 runs and a wall-clock mutant failed 1 of 8.

**How to apply:** Any new test that times work uses the thread clock. A static that a test relies on across its siblings must be listed in `.config/nextest.toml`'s statics survey (devex-tooling's file), or the test must stop relying on it.

*Observed 2026-11-23 (rust-ui-dev)*
