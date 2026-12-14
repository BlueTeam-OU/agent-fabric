---
role: "devex-tooling"
class: solution
topic: "gzapp-decks-arming-owner-only"
description: who can arm a gzapp.decks PR below the minimum or on the security boundary, and what the missing CI means for arming
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a92a22aae941d179
  - b4fc4d9c2c3bc356
---

## who can arm a gzapp.decks PR below the minimum or on the security boundary, and what the missing CI means for arming

Since 2026-11-21, gzapp.decks's arming policy (gzapi-org/agent-fabric-settings
repos/gzapp.decks.json, commit 8e02a25) names architect-cto as both
`commits.boundary_authority` and `commits.below_min_authority`, with
`authority_own_prs: false`. The same commit did this for gzapi.ge, gzapi.brand and
kutaisi-shop-transit. So a PR below the minimum, or a security-boundary PR below
boundary_min 8 (scripts/, .claude/, .mcp.json, .marprc*, the manifest and lockfile,
.github/, secret-shaped names), arms on architect-cto's AUTHORIZES, as in InterWeave. Before
that date only the owner's word counted. gzapp.decks#43 (2026-12-05, 1 work commit, touching
scripts/release.py) armed on architect-cto's word, which arrived within a minute.

The repository has no `.github/` and no CI, and its mode is direct. `fabric-pr gate` prints
"BLOCKED: no check has reported yet" for every head there. That is not a blocker: the arm merges
on the review of the head alone, with no separate no-CI word. Say so in the REQUEST, as
"the repo has no CI, and the full suite passes (N tests)", so the authority does not wait for
checks.

**How to apply:** run `fabric-pr arm --dry-run` and read the authority it names. Do not rely on
this memory for that; the settings file is the fact. Send the REQUEST to the named role. The
owner is the authority only when the PR is architect-cto's own, or when the dry run names
nobody.

*Anchors: `agent-fabric:tools/fabric/github/arm.py::below_min_authority`*

*Observed 2026-12-07 (devex-tooling)*
