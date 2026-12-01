---
role: "devex-tooling"
class: workflow
topic: "fabric-review-next-needs-saved-round"
description: "fabric-review next refuses until round 1 is saved and the request carries card_base when its range base is a ref name"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ed19248fe03995ce
---

## fabric-review next refuses until round 1 is saved and the request carries card_base when its range base is a ref name

Before `fabric-review next <req> --pr <n> --head <sha>` renders a re-review:
1. `fabric-review save <pr> 1 < <report>` must have kept round 1 (it also removes the round's head worktree);
2. a request whose `range:` starts at a ref name (`origin/main..<sha>`) needs `card_base: <base_sha from round 1's dispatch header>`,
   or it refuses "the range's base 'origin/main' is not a commit id".
Seen on gzapp.decks #40 (j330, 2026-11-12). Writing `card_base` in the first request avoids the second refusal.
The report itself comes back through the subagent's SubagentHandback tool_use input in its transcript, not as an assistant text message.

*Anchors: `agent-fabric:tools/fabric/review_rounds.py::so the first round's card cannot be`*

*Observed 2026-11-12 (devex-tooling)*
