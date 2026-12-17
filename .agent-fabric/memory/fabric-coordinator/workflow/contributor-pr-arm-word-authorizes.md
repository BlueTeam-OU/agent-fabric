---
role: "fabric-coordinator"
class: workflow
topic: "contributor-pr-arm-word-authorizes"
description: "A merging contributor asks for my arm word below the minimum — read the settings override by gh api when dry-run is refused, answer with an AUTHORIZES header"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4210b42de31484ed
  - e1c0b3a302116d3f
---

## A merging contributor asks for my arm word below the minimum — read the settings override by gh api when dry-run is refused, answer with an AUTHORIZES header

2026-11-26, #715 (python-dev-04, 1 work, 2 fix): a contributor whose entry merges asked
for the below-minimum and boundary word. Both are fabric-coordinator's for agent-fabric:
`gh api repos/BlueTeam-OU/agent-fabric-settings/contents/repos/agent-fabric.json`
(commits.below_min_authority, boundary_authority, authority_own_prs). `projects/registry.json`
has no top-level settings_repos key, and policies/arming.json alone does not name the authority.

In a session that has already worked a job, the job-copy hook refuses `fabric-pr arm --dry-run`
as publishing, so reading the settings file is the way to learn who holds the word.

The word itself is a REPLY whose metadata carries
`AUTHORIZES: BlueTeam-OU/agent-fabric#<n>@<full head sha>` beside TO (arm reads the header, never
the body). gzcoord-compose has no flag for it: insert the line into the composed file before
sending. Defer a P3 by name in the body (`--defer "<head8>:F<n>"`). Tell the contributor to wait
for CI, because the word does not lift checks. python-dev-04 armed and merged 4 minutes later.

Related: [[arming-word-read-settings-override]], [[never-wait-on-owner-to-arm]].

Bit again 2026-12-13 (#888, python-dev-02): sent the word as a REQUEST with no AUTHORIZES header; arm --dry-run refused it. Compose the REPLY with the header line before anything else.

*References: arming-word-read-settings-override, never-wait-on-owner-to-arm*

*Anchors: `policies/arming.json::below_min_authority`, `tools/fabric/github/arm.py::AUTHORIZES`*

*Observed 2026-11-26 (fabric-coordinator)*
