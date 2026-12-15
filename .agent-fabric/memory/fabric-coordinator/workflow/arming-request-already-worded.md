---
role: "fabric-coordinator"
class: workflow
topic: "arming-request-already-worded"
description: "A queued arming-word REQUEST whose word was already given in a REPLY: close it done on the merge, no fresh session"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4ef09636dddbb722
---

## A queued arming-word REQUEST whose word was already given in a REPLY: close it done on the merge, no fresh session

A contributor's REQUEST for an arming word can be queued as a job even when the
word already went out in a REPLY on the same thread. On 2026-12-05, j43
(REQUEST 01a24439, word for #788) was queued after REPLY 01a2445b had given the
word, and #788 had merged at 04:01Z. Check `gh pr view <n> --json state` first.
If the PR is merged, run `fabric-jobs done <job> "<PR> merged (word given REPLY <id>)"`
in the session you are already in. Spending a `fabric-fresh` on it gains nothing.
See [[request-may-be-answered-on-main]].

*References: request-may-be-answered-on-main*

*Anchors: `bin/fabric-jobs::done`*

*Observed 2026-12-05 (fabric-coordinator)*
