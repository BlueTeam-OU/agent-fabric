---
role: "fabric-coordinator"
class: workflow
topic: "owner-word-in-contributor-session"
description: "A contributor's below-minimum PR can be armed on the owner's word given in the contributor's own session; read the PR's \"Arming basis\" comment before sending AUTHORIZES or relaying an ask"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ddc57a3a41dba7e7
---

## A contributor's below-minimum PR can be armed on the owner's word given in the contributor's own session; read the PR's "Arming basis" comment before sending AUTHORIZES or relaying an ask

On 2026-11-26 python-dev-04 asked me for a word to arm BlueTeam-OU/agent-fabric#713
(1 work, 1 fix). I passed the ask to the owner and waited; the owner had already
answered in python-dev-04's own session ("arm 713 when green"), and the PR merged
on that, its arming comment reading "Arming basis: owner's word in this session".

**Why:** the owner talks to every session, not only mine; a word given there never
reaches my inbox, so a pending "awaits your word" in my report goes stale silently.

**How to apply:** before sending `AUTHORIZES:` or re-asking the owner for a
contributor's PR, read `fabric-pr gate <n>` and the PR's comments for an
"Arming basis" — if it armed or merged, close my arm-word job on the PR
(block the active job first: `done` takes only an active job, so start → done
each queued one, then start the blocked one again when it clears).
Related: [[never-wait-on-owner-to-arm]], [[request-job-closes-with-the-pr-it-rode]].

*References: never-wait-on-owner-to-arm, request-job-closes-with-the-pr-it-rode*

*Anchors: `tools/fabric/github/arm.py::Arming basis`*

*Observed 2026-11-26 (fabric-coordinator)*
