---
role: "fabric-coordinator"
class: workflow
topic: "step-b-pr-is-coordinators"
description: "ADR-045 step B (or any PR moving role definitions) must be opened from a fabric-coordinator login's branch; the charter guard refuses it on a contributor's branch, and the local suite's authority checks mislead during the move"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - cad13d313fba902d
---

## ADR-045 step B (or any PR moving role definitions) must be opened from a fabric-coordinator login's branch; the charter guard refuses it on a contributor's branch, and the local suite's authority checks mislead during the move

j1021 (2026-11-23): step B's move puts identities/roles/*/{charter,brief}.md and .agent-fabric/taxonomy.json
under operator/. charter_authority.py admits a change to those only on a branch whose second segment is a
fabric-coordinator holder, so python-dev-02's branch (j175) can never carry the step B PR, even though python-dev
"merges" its own PRs. The PR is mine: fold their branch unrebased into develop-qzapp/user/feat/j1021-..., open it.

How to judge the authority guards on a branch whose base lacks operator/: tests/run.sh runs the branch's roots,
which reads origin/main:operator/policies/authority.json (absent) — the dir-authority suite then fails every
contributor commit and charter says "no holder can be named". CI instead runs main's tools/fabric
(.github/workflows/ci.yml:105-109); reproduce that by git archive origin/main tools/fabric + policies into a
scratch base and running both guards from it. At 09d43be3 that gave dir-authority rc 0, charter rc 1.

*Anchors: `tools/fabric/guards/charter_authority.py::AUTHORITY BELONGS TO THE ROLE`, `.github/workflows/ci.yml::git archive origin/main tools/fabric`*

*Observed 2026-11-23 (fabric-coordinator)*
