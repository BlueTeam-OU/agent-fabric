---
role: "fabric-coordinator"
class: workflow
topic: "adr-catch-up-read-code-at-main"
description: "writing an ADR amendment that records a merged PR — read the code at origin/main's head, not the PR body; later PRs change what the rule must say"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1598ad65446c5583
---

## writing an ADR amendment that records a merged PR — read the code at origin/main's head, not the PR body; later PRs change what the rule must say

j832 (#683, 2026-11-22): I wrote ADR-029 rule 18's W12 bullet from #586's PR body. The review found four
false claims (6 findings over 4 rounds). They came from things #586's description never said:
- later code on main: `carrier-only` mode in presence.py (#623, #638) and InterWeave alone (e494899a);
- relay replies taken on their claimed `from` and read first;
- the error naming both carriers only when the post and the socket's opening both fail.

Before writing such a rule, read the functions at main's head for every branch on the carrier config and
the transport mode. Also grep the other records that state the old behaviour, which here meant ADR-030 §6.
A fix to the branch's own amendment needs an `ADR-Editorial:` trailer, or staged-check refuses the commit.
Related: [[adr-amend-date-not-wrapped]].

*References: adr-amend-date-not-wrapped*

*Anchors: `tools/fabric/control/presence.py::carrier_only`, `tools/fabric/adr.py::ADR-Editorial`*

*Observed 2026-11-22 (fabric-coordinator)*
