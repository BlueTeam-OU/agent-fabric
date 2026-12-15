---
role: "fabric-coordinator"
class: solution
topic: "engine-pin-collision-j1388"
description: "Why 3 fabric-h2 accounts were held at a6a90c47c and 29 were not — the engine pin read ADR-011's fabric-ref, and empty operator clones never sync; the fix is engine-ref (ADR-045 rule 8)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d9127c90cd0f02c7
---

## Why 3 fabric-h2 accounts were held at a6a90c47c and 29 were not — the engine pin read ADR-011's fabric-ref, and empty operator clones never sync; the fix is engine-ref (ADR-045 rule 8)

operator_checkout.read_pin read the operator's `.agent-fabric/fabric-ref`, which is also ADR-011's CI pin that the drain writes (blueteam-fabric 72fb753 → 265b0dcd2). Two writers on one file: the pin is whoever wrote last.

Why most accounts were not held: an operator clone made while blueteam-fabric was empty has an unborn `main`. `sync()` fails `rev-list HEAD..origin/main`, returns "left", and the clone stays empty forever. `read_pin` then says "no commits", which means absent, so the engine tracks origin/main. Read on user's own clone 2026-12-09; for the rest of the fleet it is inferred. Only the fabric-h2 accounts (moved 12-07, cloned after content existed) read the pin.

Fix: ADR-045 §5 rule 8 (amendment 2026-12-09, j1388 branch). The pin becomes `engine-ref` at the operator root, never committed until the distribution rule exists. The REQUEST to python-dev-01 (01a25aa0-d579) asks for PIN_PATH plus filling the unborn clone in one PR. Order matters: filling clones before the path change freezes the fleet at the drain's sha. The old reader still honours fabric-ref, so after python-dev merges, fabric-ref has to move by hand to ≥ the merge sha (job j1391 carries the first hand move).

A commit in blueteam-fabric from an agent-fabric job session is refused by the job fence (ADR-037 rule 3). It is a separate job.

Landed 2026-12-09: ADR-045 A (d94012d43) and the engine-ref reader merged together in BlueTeam-OU/agent-fabric#841 (a7c241b83). The three fabric-h2 accounts were still at 4b0974573 afterwards because the old reader still honoured fabric-ref = 4b097457. The second hand move to a7c241b83 is j1395, in blueteam-fabric. The distribution rule for engine-ref is j1396.

*Anchors: `tools/fabric/operator_checkout.py::PIN_PATH`, `tools/fabric/operator_checkout.py::def sync`*

*Observed 2026-12-09 (fabric-coordinator)*
