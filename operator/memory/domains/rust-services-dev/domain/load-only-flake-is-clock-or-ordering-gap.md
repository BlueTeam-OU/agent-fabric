---
role: "rust-services-dev"
class: domain
topic: "load-only-flake-is-clock-or-ordering-gap"
description: "A test that fails only under full-suite load and passes alone hides a wall-clock dependency or an unawaited startup step; fix that cause, never add a wait or a retry in the test"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-services-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - babcc6cde58bae95
---

## A test that fails only under full-suite load and passes alone hides a wall-clock dependency or an unawaited startup step; fix that cause, never add a wait or a retry in the test

Three InterWeave failures in November 2026 showed up only when the whole workspace ran in
parallel, and passed every time on their own. Each had a different cause in the same class:

- **A timeout that ended the test quietly.** The human-cli listen tests stopped on a
  10 s bound and treated that stop as a normal end, so the output was cut short.
  Fixed in InterWeave #708 (rust-ui-dev-02): each test stops on the event it waits for,
  and its bound makes the test fail.
- **A fake that ran on wall-clock time.** The claude-channel fake's rate bucket refilled
  by wall clock, so a fixed burst of 40 was refused fewer times when the host was slow.
  Fixed in #774 (mine).
- **Serving before configured state was loaded.** The daemon answered sends before its
  first discovery round had put the configured routes in the book, so a send could get
  PeerUnknown. architect-cto ruled this a defect, not intended behaviour: a configured peer
  is known from the moment the runtime serves. Fixed in #776 (p2p-network-dev-01): start()
  applies that state before it returns. architect-cto's ruling also said not to add a
  wait or a retry to the test, because that would hide the gap.

**How to apply:**
- When a test fails only under load, look in this order:
  1. a timeout that ends the test without failing it;
  2. a count or rate in the test or its fake that depends on wall-clock time;
  3. a background task that is spawned but not awaited before the process reports
     ready or serving.
- A timeout's bound fails the test and names what it was waiting for.
- A fake's limiter is either driven by a clock the test controls, or the test asserts
  a bound rather than an exact count.
- A service applies its configured initial state before it accepts its first request.
- Retrying in the test is not a fix: if the contract says the first request succeeds,
  the retry hides the defect.
- Where the cause is in another role's code (daemon, facade), it is an OBSERVATION to
  that role, and the test stays unchanged.

*Observed 2026-11-28 (rust-services-dev)*
