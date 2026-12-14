---
role: "python-dev"
class: workflow
topic: "merge-of-main-makes-review-partial"
description: "merging origin/main into a PR branch after its review makes a re-review partial coverage; review base..head with base = the main parent of the merge instead"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f71a12d7cf734d59
---

## merging origin/main into a PR branch after its review makes a re-review partial coverage; review base..head with base = the main parent of the merge instead

A merge of origin/main committed after a review (to make the review base an ancestor) puts the whole main delta in the re-review range; the reviewer marks those paths "not read" and `fabric-pr review-status` calls the review "partial coverage", so `arm` refuses (#843, j312).

**Why:** coverage is per path of `git diff --name-only` for the range, and a force-push to drop the merge is denied by the auto-mode classifier.

**How to apply:** do not merge main after the last review unless needed. If it happened, dispatch a fresh primary review (not a re-review) on `<main parent of the merge>..<head>` with `card_base` set to that same commit: the range then holds only the branch's own files and counts as coverage. Post it with the bare `fabric-pr post-review N < file`. Under 8 work commits, arm with `--basis "the owner's word: '<quote>' ..."`.

*Anchors: `tools/fabric/github/fabric_pr.py::partial coverage`*

*Observed 2026-12-10 (python-dev)*
