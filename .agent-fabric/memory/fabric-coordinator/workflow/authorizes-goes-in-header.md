---
role: "fabric-coordinator"
class: workflow
topic: "authorizes-goes-in-header"
description: "Relaying an arm word to a merging contributor — AUTHORIZES must be a header field (gzcoord-compose --authorizes), never a body line"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f2f36092551df250
---

## Relaying an arm word to a merging contributor — AUTHORIZES must be a header field (gzcoord-compose --authorizes), never a body line

2026-12-10 (#850, owner "arm 850 when green"): I put `AUTHORIZES: <repo>#<n>@<sha>` in the REPLY body; gzcoord-send
warned it grants nothing, because fabric-pr arm reads it from the header only. Resent with
`gzcoord-compose REPLY ... --authorizes BlueTeam-OU/agent-fabric#850@d7b0cfc3` (01a25fc3-a104).

**Why:** the contributor arms with `--authorization <message-id>`; a body line leaves it refused.
**How to apply:** for an owner's below-minimum word on a contributor's PR, compose with `--authorizes`, quote the
owner's words and date in the body, and read the gate (head sha, checks) first. agent-fabric has no arm.json, so no
role holds below_min_authority: the word is always the owner's, never mine. Related: [[arming-prs]].

*References: arming-prs*

*Anchors: `tools/fabric/github/arm_policy.py::below_min_authority`*

*Observed 2026-12-10 (fabric-coordinator)*
