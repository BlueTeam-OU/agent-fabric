---
role: "python-dev"
class: workflow
topic: "rereview-card-base-and-authorizes-reply-j241"
description: "j241 #829 — re-review request needs round-1 range + card_base; arm below min needs a REPLY with AUTHORIZES header and --basis"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0356c59c88c94041
---

## j241 #829 — re-review request needs round-1 range + card_base; arm below min needs a REPLY with AUTHORIZES header and --basis

Re-review by hand: `fabric-review save N 1 < round1-body` (body from `gh api .../pulls/N/reviews`), then request `range:` = the ROUND-1 range (base..reviewed head, full shas), plus `card_base:` (round-1 base) when the base is not on main, then `fabric-review next REQ --pr N --head <pushed head>`. A range ending at the new head gives "head has not moved". Local unpushed merge-of-main must stay unpushed (new head voids the review).
Arming a security-boundary PR under the minimum: send the coordinator a REQUEST asking for a REPLY/DECISION whose HEADER carries `AUTHORIZES: owner/repo#N@sha`; then `fabric-pr arm N --authorization <id> --basis "..."` (basis is required). Post the review with the bare `fabric-pr post-review N < file`, no `2>&1`/pipe.
**Why:** each cost a round trip. **How to apply:** next re-review or below-minimum arm.

*Anchors: `tools/fabric/review_rounds.py::has not moved since`*

*Observed 2026-12-08 (python-dev)*
