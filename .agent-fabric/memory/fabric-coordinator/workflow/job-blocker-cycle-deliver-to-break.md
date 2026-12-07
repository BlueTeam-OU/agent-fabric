---
role: "fabric-coordinator"
class: workflow
topic: "job-blocker-cycle-deliver-to-break"
description: "two jobs blocked on each other (job:A <-> job:B) never clear; deliver the side whose answer is sent (reply:<id>) and tell the peer"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ef6123333d7ad00b
---

## two jobs blocked on each other (job:A <-> job:B) never clear; deliver the side whose answer is sent (reply:<id>) and tell the peer

On 2026-12-02 I found a cycle. p2p-network-dev-01's j248 was blocked on job:user/j1149. My j1149 was blocked on job:p2p-network-dev-01/j248. I had already answered their REQUEST (REPLY 01a232cd), so the answer existed, but the board showed both jobs as waiting forever.

The fix: `fabric-jobs deliver j1149 reply:<reply id>`, then a REPLY telling the peer that the blocker is clear (01a234d4). Their follow-up REQUEST queues as a new job of mine. `deliver` with `msg:<id>` is refused; the form is `reply:<id>`.

**Why:** the blocker checker clears a job: blocker only on the target's state, and nothing detects a cycle.

**How to apply:** before blocking a job on job:<peer>/jN, check the peer's job is not itself blocked on yours (`fabric-ctl <peer> jobs`). If the asked-for answer is sent, deliver instead of blocking. Related: [[peer-job-blocker-operator-only]], [[jobs-and-switching]].

*References: jobs-and-switching, peer-job-blocker-operator-only*

*Observed 2026-12-02 (fabric-coordinator)*
