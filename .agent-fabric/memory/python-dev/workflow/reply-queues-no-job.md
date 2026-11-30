---
role: "python-dev"
class: workflow
topic: "reply-queues-no-job"
description: "a REPLY is not queued as a job on the receiver; a patch or key promised \"in a REPLY\" can reach nothing, so request what you need to act on in a REQUEST"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 121fe786c8ff747e
---

## a REPLY is not queued as a job on the receiver; a patch or key promised "in a REPLY" can reach nothing, so request what you need to act on in a REQUEST

Delivery queues only a REQUEST on the receiver's job list; a REPLY is read late or not kept. The coordinator's en-US patch sent as a REPLY (01a1fd3c) started nothing on my side and its text was not retained, so j262 stalled until I asked for a resend in a REQUEST (01a1fff5). The same pattern: "supply by locator in a REPLY" (01a1f397) depends on a session reading it.

**Why:** the stall costs a day and neither side sees it.
**How to apply:** when I wait on content from another agent, my REQUEST says the artifact it must come as (branch, commit on mine) and that a resend is a REQUEST; when I send work that must be acted on, it is a REQUEST, with REPLY only for answers.

*Observed 2026-11-28 (python-dev)*
