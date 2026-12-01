---
role: "fabric-coordinator"
class: workflow
topic: "drain-date-only-misses-crossref"
description: a project half whose role has no content change still gets crossref.json with only generated_at changed; date_only.py strips only distilled_at, so revert that crossref by hand
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "kutaisi-shop-transit"
    working_copy: "kutaisi-shop-transit"
derived_from:
  - 243af8701128bbbb
---

## a project half whose role has no content change still gets crossref.json with only generated_at changed; date_only.py strips only distilled_at, so revert that crossref by hand

In the 2026-11-17 kutaisi-shop-transit half (PR gzapi-org/kutaisi-shop-transit#6, job j969), the
domain-transit role had no slice change. `~/drain/2026-11-17/date_only.py` caught INDEX.md, solution.md and
workflow.md (their only change was `distilled_at`), but not `crossref.json`, whose only change was
`generated_at`. I reverted it by hand. Lint at agent-fabric 2629b337 stayed clean, and the blind review found
nothing.
In halves where the role's slices did change (InterWeave#735, agent-fabric #658), a crossref that changes only
`generated_at` was kept beside its changed INDEX.

**Why:** the bar from InterWeave's round-2 review is "no file in the range changes only its stamp".
**How to apply:** after date_only.py, check each staged crossref.json. Revert one that changes only
`generated_at` when its role's INDEX was reverted too; keep it when the INDEX moves.

*Anchors: `.agent-fabric/memory/domain-transit/crossref.json::generated_at`*

*Observed 2026-11-20 (fabric-coordinator)*
