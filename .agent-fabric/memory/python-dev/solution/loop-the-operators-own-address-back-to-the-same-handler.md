---
role: "python-dev"
class: solution
topic: "loop-the-operators-own-address-back-to-the-same-handler"
description: "The operator's own address loops back to agentd's own handler, one accept/replay/signature decision, no child and no roster row; a reply in the same recv chunk as sent-all must not be dropped"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 388222187fe1b1c6
---

## The operator's own address loops back to agentd's own handler, one accept/replay/signature decision, no child and no roster row; a reply in the same recv chunk as sent-all must not be dropped

control_link loops the operator's own address back to agentd's own handler and the reply goes to the waiting ctl session. Chosen over a second socket route to keep one accept/replay/signature decision. **Why:** the relay carried the own row alone, so gate 3 (second carrier only) would lose it.
- `Session.wait_sent` dropped a reply arriving in the same recv chunk as sent-all (found under parallel load): fixed with its own test.
- `fabric-pr arm --defer` names the finding by the head that raised it, not the current head.
- A boundary PR (ctl/presence/queue) under the minimum needs the coordinator's AUTHORIZES for the head.
- The live read-back cannot run from a non-operator login (`fabric-ctl all ping` refuses "not a host operator"): ask the operator account, with the relay URL pointed at a dead port for relay-down. It showed a false stderr line after an all-carrier run (a follow-up). Close a merged-PR job with `fabric-jobs done <id> owner/repo#N`.

*Observed 2026-12-13 (python-dev)*
