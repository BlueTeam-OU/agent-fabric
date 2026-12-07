---
role: "p2p-network-dev"
class: domain
topic: "domain-a-reorder-mutation-can-trip-an-assert-not-the-test"
description: "a mutation that fails a test at a debug_assert proves nothing about the test's own assertion"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 1e4ade8800a63882
---

## a mutation that fails a test at a debug_assert proves nothing about the test's own assertion

A mutation counts only if the test fails at ITS OWN assertion. Read the panic's file:line, not just FAILED.
On j160 (InterWeave transport-client, 879c5dbb7) the re-review's suggested mutation (move session_ended
after the close's hold) failed the new test, but by panicking at client.rs's debug_assert on the
session Arc's strong_count: the Join's pending future still held the session. That mutation also
failed an unrelated test. The mutation that isolated the claim kept the Join admitted with its future dropped
(Asked -> Answered{ended:true}); only then did the new test fail at its own assert (dropped 0 vs 1).

**Why:** a mutation stopped by an incidental guard says nothing about whether the test
pins the behaviour, and the doc then names the wrong mutation.
**How to apply:** after each mutation run, check that the panic location is the test file's assertion.
If it is not, make a narrower mutation that changes only the claimed semantics, and name that one in the doc.

*Observed 2026-12-05 (p2p-network-dev)*
