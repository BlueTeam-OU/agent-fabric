---
role: "fabric-coordinator"
class: workflow
topic: "arm-boundary-needs-covering-review"
description: "fabric-pr arm refuses a security-boundary PR whose head review's range does not include the boundary file; a clean re-review of a later fix range is not enough"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric-j933-j159-gate-1-evidence-w1-read"
derived_from:
  - bf08cc9408561994
---

## fabric-pr arm refuses a security-boundary PR whose head review's range does not include the boundary file; a clean re-review of a later fix range is not enough

2026-11-19, #658: rounds 1-5 were clean up to head beef4a9a and the gate showed "claude ✓", yet `fabric-pr arm --dry-run`
refused: "a security-boundary change with no review-class review of the current head". policies/hygiene.json is a
boundary file, and the last re-review's range (a merge plus a docs commit) did not contain it. post-review takes only a
full range (merge-base..head) or one starting at the last posted head, so the way out was a fresh full-range review at
the head. That review found a real P2 (F9: the self-start could undo an operator's stop) that five narrow rounds missed.

**Why:** a narrow fix-range re-review never re-reads the boundary file; the guard insists on one that does.
**How to apply:** when a PR touches a boundary file (the dry-run names them), plan a full-range review at the final head
before arming, after the last merge of main; and run `fabric-pr arm --dry-run --basis ...` right after each posted round
to see the refusal early. Related: [[arming-prs]].

*References: arming-prs*

*Anchors: `bin/fabric-pr`, `policies/hygiene.json`*

*Observed 2026-11-19 (fabric-coordinator)*
