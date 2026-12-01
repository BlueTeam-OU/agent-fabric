---
role: "fabric-coordinator"
class: workflow
topic: "sixteen-work-commits-not-a-limit"
description: "SUPERSEDED 2026-11-24: owner now: warn at 16 work commits, refuse at 32 (see branch-size-warn-16-refuse-32); the 11-12 \"16 is not a limit\" no longer stands"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 24aad023b9d6a64d
  - 412116b29ebc92d7
---

## the charter's "at most sixteen work commits" does not stop the next piece of work riding the open PR; the owner said add it there

2026-11-12 (j766 PR, then at 16 work commits): I proposed putting j801's auto-mode entry on a later PR because the charter says "at most sixteen work commits". The owner: "16 is not a limit, add there". It landed as 61c39a35, the 17th.

**Why:** the owner reads the open PR as the place for the next piece of work; splitting by a count makes a second PR, which is what the one-PR rule exists to prevent.

**How to apply:** when the open PR reaches 16 work commits, still put the next piece of work on it and say the count in the report; do not move work to a later PR or squash commits to fit 16 without asking. The charter text is fabric-coordinator's to propose changing ([[next-work-rides-the-open-pr]]).

*References: next-work-rides-the-open-pr*

*Anchors: `identities/roles/fabric-coordinator/charter.md::at most sixteen work commits`*

*Observed 2026-11-12 (fabric-coordinator)*

## SUPERSEDED 2026-11-24: owner now: warn at 16 work commits, refuse at 32 (see branch-size-warn-16-refuse-32); the 11-12 "16 is not a limit" no longer stands

2026-11-12 (j766 PR, then at 16 work commits): I proposed putting j801's auto-mode entry on a later PR because the charter says "at most sixteen work commits". The owner: "16 is not a limit, add there". It landed as 61c39a35, the 17th.

**Why:** the owner reads the open PR as the place for the next piece of work; splitting by a count makes a second PR, which is what the one-PR rule exists to prevent.

**How to apply:** when the open PR reaches 16 work commits, still put the next piece of work on it and say the count in the report; do not move work to a later PR or squash commits to fit 16 without asking. The charter text is fabric-coordinator's to propose changing ([[next-work-rides-the-open-pr]]).

**Superseded 2026-11-24** by the owner's word after InterWeave#752 (220 work) and my #692 (48 work): a branch warns at 16 work commits and is refused at 32 without the owner's word. See [[branch-size-warn-16-refuse-32]].

*References: branch-size-warn-16-refuse-32, next-work-rides-the-open-pr*

*Anchors: `identities/roles/fabric-coordinator/charter.md::at most sixteen work commits`*

*Observed 2026-11-12 (fabric-coordinator)*
