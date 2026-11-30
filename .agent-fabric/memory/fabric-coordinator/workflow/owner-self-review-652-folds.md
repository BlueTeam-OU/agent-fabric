---
role: "fabric-coordinator"
class: workflow
topic: "owner-self-review-652-folds"
description: "owner 2026-11-18 — a review finding on a folded-in commit is mine to fix; reviewed by my own review subagent, never sent back to the contributor"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - db55c506fb4ccd3b
---

## owner 2026-11-18 — a review finding on a folded-in commit is mine to fix; reviewed by my own review subagent, never sent back to the contributor

Owner 2026-11-18, on BlueTeam-OU/agent-fabric#652 (j891), after I sent round-1 F1 (a ru-RU line
in language-culture-ru's folded supply) back to its contributor: "do yourself the review of next
fold in commits … you can use YOUR reviewing subagent, but not send back to the folding in agent".

**Why:** a round trip to the contributor costs a message, a wait and a refold for what the
integrator can fix in one commit.
**How to apply:** a finding on a folded hunk: fix it myself as an `Answers:` commit on my branch,
review the range with my own code-review subagent, and do not REQUEST the contributor. Landed as
ADR-020 rule 11 (A 2026-11-21), the remit and the pull-requests skill, in #678 (merged e294d9e6, j950);
a hunk a fence keeps from the integrator (a locale's translations) is still its supplier's to fix. (#652 F1 had already been fixed by the contributor, ef5027f9, before the word.)

*Anchors: `.agent-fabric/roles/fabric-coordinator.md::back to its contributor`*

*Observed 2026-11-18 (fabric-coordinator)*
