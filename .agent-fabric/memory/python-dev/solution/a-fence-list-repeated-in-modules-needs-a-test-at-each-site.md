---
role: "python-dev"
class: solution
topic: "a-fence-list-repeated-in-modules-needs-a-test-at-each-site"
description: "A variable named in five places that must agree goes stale silently: grep the old name across tools and tests, test every site, mutate each"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 70ba65089851cfc1
---

## A variable named in five places that must agree goes stale silently: grep the old name across tools and tests, test every site, mutate each

An env variable was named in five places that must agree: the settings scan + process-env refusal, launch docstrings, the model audit (`PRINTED`, `of_interest`), status `present`, and the guard's own list (coordinator's). The audit and status had no test naming the variable until review round 1: reverting those hunks passed every suite.

**Why:** a fence list repeated in several modules goes stale silently.
**How to apply:** when adding a name to a fence, grep the old name across tools/ and tests/, test each site, and mutate each by cp+restore. A re-review brief can be ~20 KB to pass verbatim; `fabric-review next` needs a pinned `range: base..head` (not HEAD). Post round 1 with the bare `fabric-pr post-review N < file` (no chaining), then `fabric-review save N 1 < file`. `fabric-jobs done <id> owner/repo#N` closes a merged PR. Related: [[post-review-needs-a-file-the-owner-can-run]].

*References: post-review-needs-a-file-the-owner-can-run*

*Observed 2026-12-13 (python-dev)*
