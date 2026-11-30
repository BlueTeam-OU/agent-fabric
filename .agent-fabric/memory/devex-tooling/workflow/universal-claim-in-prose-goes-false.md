---
role: "devex-tooling"
class: workflow
topic: "universal-claim-in-prose-goes-false"
description: "after adding a branch, an exception, a bypass or a new neighbour, grep the comments, docstrings, help and docs about that behaviour for every/all/each/always/never/\"does not exist yet\" — those sentences go false silently and only readers…"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 66c450f9697fb695
---

## after adding a branch, an exception, a bypass or a new neighbour, grep the comments, docstrings, help and docs about that behaviour for every/all/each/always/never/"does not exist yet" — those sentences go false silently and only readers catch them

Between 2026-10-31 and 2026-11-08, six separate findings, from blind reviews and other roles, were
the same defect: a quantified sentence that the code had outgrown. No check caught any of them.

- A docstring said "every git call of a trial goes through" a helper. One call site did not.
- arm.py's gate 4b comment said "Every PR needs each engine's review". A decision-record PR armed
  on the owner's ruling needs none.
- arm's help text still said every PR needs a review after the record path landed.
- A ci.yml comment said a step runs "every case". It ran only the two `#[ignore]`d ones
  (`--run-ignored only`).
- A lib.rs comment said a check "does not exist yet" after it had landed.
- LOCAL-IPC.md's version prose went stale in three places on one PR.

AGENTS.md (ADR-015) already says to update a comment whose assumption you changed. The trap is that
the author doesn't see the sentence as an assumption: it is somewhere else and reads as a plain fact.

**How to apply:** when a change adds a path that skips, exempts or bypasses something, or lands the
thing a comment says is missing:

1. grep the touched modules, their help strings and the docs that describe them for
   `every|all|each|always|never|only|does not exist|not yet` near the behaviour's name.
2. Narrow each sentence that is now false, or route the code so the sentence holds.
3. Do it in the same commit.

When a reviewer finds one such sentence, sweep for its siblings before you answer. Related:
[[check-label-states-what-it-proves]], [[sibling-file-header-carries-sibling-reason]].

*References: check-label-states-what-it-proves, sibling-file-header-carries-sibling-reason*

*Anchors: `agent-fabric:AGENTS.md::comment whose assumption you changed is updated or removed`*

*Observed 2026-11-17 (devex-tooling)*
