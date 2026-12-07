---
role: "fabric-coordinator"
class: workflow
topic: "re-review-request-shape"
description: "fabric-review brief for a PR re-review refuses previous_findings and a repository slug; give the working-copy path, review_round, card_base and the fix range"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0b9229ddb089518a
---

## fabric-review brief for a PR re-review refuses previous_findings and a repository slug; give the working-copy path, review_round, card_base and the fix range

`fabric-review brief` (tools/fabric/review_brief.py) refuses, for a PR's re-review:
- `previous_findings:` — it reads the previous report from the PR's last posted review; leave it out.
- `repository: <owner/name>` — it must be the working copy's path ("is not a git working copy").

What worked on #794 round 2 (2026-12-05): `mode: re-review`, `repository: <worktree path>`, `pr`, `job_id`,
`review_round: 2`, `range: <reviewed head>..<new head>`, `card_base: <round-1 base>`, `requirements`.

**Why:** two refused renders cost a round-trip each.

**How to apply:** write the request in that shape the first time. Related: [[review-next-needs-commit-card-base]],
[[review-base-must-be-ancestor]].

*References: review-base-must-be-ancestor, review-next-needs-commit-card-base*

*Anchors: `tools/fabric/review_brief.py::leave previous_findings out`, `tools/fabric/review_brief.py::is not a git working copy`*

*Observed 2026-12-05 (fabric-coordinator)*
