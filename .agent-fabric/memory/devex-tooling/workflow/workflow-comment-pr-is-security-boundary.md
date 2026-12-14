---
role: "devex-tooling"
class: workflow
topic: "workflow-comment-pr-is-security-boundary"
description: "In gzapi-org/kutaisi-shop-transit, any PR touching .github/workflows/ci.yml (even comment-only) is a security-boundary change needing a review-class review and, under 8 work commits, architect-cto's or the owner's word"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 32a6acad888271d2
---

## In gzapi-org/kutaisi-shop-transit, any PR touching .github/workflows/ci.yml (even comment-only) is a security-boundary change needing a review-class review and, under 8 work commits, architect-cto's or the owner's word

`fabric-pr arm 7 --dry-run` on gzapi-org/kutaisi-shop-transit#7 (2026-11-28, a
comment-only edit of `.github/workflows/ci.yml`) refused twice: first "security
boundary: 1 changed file(s) match — .github/workflows/ci.yml … no review-class review
of the current head", then, reviewed, "a security-boundary change under 8 arms only on
the owner's word or architect-cto's … whatever class is stated". The word is a REPLY or
DECISION TO the author carrying `AUTHORIZES: <owner/repo>#<n>@<sha>` in its header,
then `fabric-pr arm <n> --authorization <id>`. Confirmed 2026-11-28: armed with
architect-cto-01's AUTHORIZES at b3bc5f7b, the gate printed "count gate AUTHORIZED …
in the owner's place" and #7 merged at once (no other required wait).

**Why:** the path decides the boundary, not the content of the diff.
**How to apply:** for a small workflow-file fix, send the arming REQUEST to
architect-cto as soon as the review is posted, rather than waiting to bundle; and
arm another job's PR only after `fabric-jobs switch` to it — the PreToolUse guard
refuses `fabric-pr arm` in a working copy that is not the current job's (ADR-037
rule 3). Related: [[fabric-review-next-needs-saved-round]].

*References: fabric-review-next-needs-saved-round*

*Anchors: `kutaisi-shop-transit:.github/workflows/ci.yml::name: CI`*

*Observed 2026-11-28 (devex-tooling)*
