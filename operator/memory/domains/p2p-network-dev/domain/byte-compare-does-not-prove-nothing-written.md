---
role: "p2p-network-dev"
class: domain
topic: "byte-compare-does-not-prove-nothing-written"
description: "A test asserting \"nothing written\" by comparing file bytes passes on a rewrite, since a deterministic serializer reproduces the bytes; make any write fail instead"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - b3d4e40e352b4c39
---

## A test asserting "nothing written" by comparing file bytes passes on a rewrite, since a deterministic serializer reproduces the bytes; make any write fail instead

A "nothing written" assertion that compares the file's bytes before and after cannot fail when the code rewrites the same content. A deterministic serializer (serde_json over BTreeMap members, written whole) produces byte-identical output, so a mutation that turns a no-op into a write still passes.

Discriminate by making any write fail instead. Make the directory read-only (0o500, restored before any assert) or queue a write fault, so a write answers an error the test can see. Keep the byte compare only as a secondary check.

**Why:** found on InterWeave PR #833, round 2, F3, 2026-12-04. `a_disable_the_overlay_already_holds_is_published_and_revokes_the_lease` passed with `self.endpoint_overlay = new.clone();` deleted (runtime.rs:1865), confirmed by running it. Fixed in 3db61e731, which makes the directory read-only and adds a second-clause test.

**How to apply:**
- Whenever a contract says "nothing written", the test runs the call where a write would fail, beside a writable control.
- A uid-0 run defeats chmod, so a `fail_overlay_writes` fault is the uid-independent form.
- Related: [[status-tests-must-watch-fields-move]].

*References: status-tests-must-watch-fields-move*

*Observed 2026-12-04 (p2p-network-dev)*
