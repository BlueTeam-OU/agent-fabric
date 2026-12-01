---
role: "python-dev"
class: workflow
topic: "duplicate-breakdown-recount-j171"
description: "j171 — recounting a parity report's duplicate sub-breakdown from the evidence collection; what the figures were"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2ad52c73cb836e89
---

## j171 — recounting a parity report's duplicate sub-breakdown from the evidence collection; what the figures were

j171 (#658 F4): a reviewer found the W2 trace's duplicate arithmetic inconsistent. Recount: group `*/arrivals.jsonl` (carrier interweave, in the window) by (mid, addressee); extras = n-1 per pair. Total 516 / 38 pairs stood; the sub-split was wrong: 477 broadcast (28x17 + 1) + 32 (two messages with 17 copies) + 7 two-copy pairs.

**Why:** a hand-typed breakdown beside a machine total drifted by one at each step.
**How to apply:** when writing a report's sub-breakdown, compute it with the same query as the total and check the sums (extras and pairs) before filing; a no-code reply-only job closes with `fabric-jobs done jN reply:<id>`. Collection lives under a host scratch path; no PR was needed.

*Observed 2026-11-19 (python-dev)*
