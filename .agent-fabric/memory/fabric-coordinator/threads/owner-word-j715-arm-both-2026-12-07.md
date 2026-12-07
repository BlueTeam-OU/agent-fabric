---
role: "fabric-coordinator"
class: threads
topic: "owner-word-j715-arm-both-2026-12-07"
description: "owner 2026-12-07: arm both j715 PRs (roster row + ADR-064 amendment; edge-hosting placement) under the minimum, each after green suite + clean review"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e8003e1d4bf36ea7
---

## owner 2026-12-07: arm both j715 PRs (roster row + ADR-064 amendment; edge-hosting placement) under the minimum, each after green suite + clean review

The owner's word, 2026-12-07, in the coordinator's session, answering "Do I have your word to arm both under the minimum?": "Arm both".

It covers:
1. The roster PR: edge-hosting's countersigned row on fabric-h2 with the old row removed (ADR-064 rule 3), plus the ADR-064 amendment recording the 12-05 word and plan j422 §3.4 rotate→carry.
2. The placement PR: runtime/hosts/registry.json edge-hosting → fabric-h2, between the two cut-over runs.

Each PR still needs a green suite and a clean blind review first. Quote it as the `Owner-Word:` / arm word: 2026-12-07 "Arm both".

The same answer said "I ran it" for the step-10 managed install on fabric-h2. My read-back right after still showed `drifted` at snapshot 124661778, 14 paths, so the install had not taken effect. Related: [[edge-hosting-move-to-fabric-h2]].

*References: edge-hosting-move-to-fabric-h2*

*Observed 2026-12-07 (fabric-coordinator)*
