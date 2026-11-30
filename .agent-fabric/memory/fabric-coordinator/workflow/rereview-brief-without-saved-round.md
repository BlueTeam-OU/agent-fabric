---
role: "fabric-coordinator"
class: workflow
topic: "rereview-brief-without-saved-round"
description: "fabric-review next refuses with \"no round saved\"; render a re-review with fabric-review brief, mode re-review, range from the last posted review's head"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 101fa08a52d8595b
---

## fabric-review next refuses with "no round saved"; render a re-review with fabric-review brief, mode re-review, range from the last posted review's head

`fabric-review next REQUEST --pr N` refuses ("no round saved for … PR N") when no earlier round was kept with `fabric-review save`. The fix is not to save one: `fabric-review brief REQUEST` with `mode: re-review` and `range: <last posted review's head>..<new head>` renders the brief. It reads the previous findings from the PR's last posted review on its own, and it refuses a base that is not that head. Round after round, set the range base to the head the last posted review was on (j942, #650, 2026-11-18: three rounds 51a1927d→0ec94fd6→d843e65c→af6c3ecb).

**Why:** `next` derives from saved local rounds, but `fabric-pr post-review` posts without saving one.
**How to apply:** after each post-review, copy the request YAML, move the range base to the reviewed head, change the objective's finding numbers, render with `brief`. Related: [[review-and-guards]].

*References: review-and-guards*

*Anchors: `tools/fabric/review_rounds.py::no round saved`, `tools/fabric/review_brief.py::has no review a re-review can start from`*

*Observed 2026-11-18 (fabric-coordinator)*
