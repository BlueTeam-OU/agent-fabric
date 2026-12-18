---
role: "fabric-coordinator"
class: threads
topic: "arm-word-845-handover"
description: "a contributor PR under the minimum that carries my record commits: give the arm word conditional on a clean review of the final head, and count merges apart (gate, not the contributor's count)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 16bc832314975a9f
---

## a contributor PR under the minimum that carries my record commits: give the arm word conditional on a clean review of the final head, and count merges apart (gate, not the contributor's count)

2026-12-09, j1393: I supplied the record onto python-dev-04's #845
(branch develop-qzapp/python-dev-04/feat/j206-j1390-transactional-job-handover-in-fabric):
855726383 (ADR-037 A 2026-12-09 handover rows + rules 2/11/13; GZCoord SEMANTICS
"A verdict on a request"; ADR-032 A 2026-12-09) and b31c025a7 (agent-jobs skill).
Gate then: 6 work, 0 fix, 1 merge, minimum 8 — the contributor's "5 work" had counted
its main merge.

My arm word, sent in REPLY 01a25b74: arm when CI is green and the claude review-class
report on the final head is clean, or its findings answered and the fix range re-reviewed
clean. A finding that changes a rule (not wording) comes back to me to decide.

After merge: distribute (`fabric-ctl all upgrade fabric`), then my j1390 (blocked on
job:python-dev-04/j206) closes. Lesson from writing the note: a transport-verified sender
is SPEC §14 (transport boundary); §5 is discovery and presence — cite §14.
Related: [[supply-onto-pr-branch-in-job-copy]], [[engine-pin-collision-j1388]].

*References: engine-pin-collision-j1388, supply-onto-pr-branch-in-job-copy*

*Observed 2026-12-09 (fabric-coordinator)*
