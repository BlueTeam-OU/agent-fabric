---
role: "fabric-coordinator"
class: workflow
topic: "sixteen-work-commits-not-a-limit"
description: "RETIRED: '16 is not a limit' (11-12), superseded 11-24 by warn 16 / refuse 32 (branch-size-warn-16-refuse-32)"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 24aad023b9d6a64d
  - 412116b29ebc92d7
  - 627a5ff9b1547dfe
  - ed1b3f4db58df5cb
---

## RETIRED: '16 is not a limit' (11-12), superseded 11-24 by warn 16 / refuse 32 (branch-size-warn-16-refuse-32)

Retired. On 2026-11-12 the owner said "16 is not a limit, add there" (j766's PR took a 17th work commit). That was
superseded on 2026-11-24, after InterWeave#752 (220 work) and #692 (48 work): a branch lands at 16 work commits and a
work commit past 32 is refused without the owner's word. On 2026-11-30 the owner had the advice from 16 to 32 worded
as an instruction (stop adding work, land; it still arms up to 32), BlueTeam-OU/agent-fabric#742.

**How to apply:** nothing here; read [[branch-size-warn-16-refuse-32]] and git.md. Never put new work on a branch at
or over 16 work commits.

*References: branch-size-warn-16-refuse-32*

*Anchors: `identities/prompt/git.md::A branch lands at`*

*Observed 2026-11-30 (fabric-coordinator)*
