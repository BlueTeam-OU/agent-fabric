---
role: "fabric-coordinator"
class: workflow
topic: "plan-guard-at-call-site"
description: "In a plan or design, a version/compat limit goes on the caller that needs it, never on a shared step other callers use; re-walk every caller after narrowing anything"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 107bd9d7e8462482
---

## In a plan or design, a version/compat limit goes on the caller that needs it, never on a shared step other callers use; re-walk every caller after narrowing anything

In the InterWeave 0.5.0 cutover plan (PR #887, j1458, 2026-12-13), answering a
review finding "ensure runs on 0.4.0" by writing "ensure runs only for an
installed 0.5.0" broke the other caller (interweave-prepare runs ensure while
0.4.0 is installed): round 2 found it as a new P2 (F8). Moving the limit to
`_start`'s call fixed it. The same round, narrowing "fabric-managed install
needs --operator-sha" to a list of three installs dropped a fourth (W9's dry
install, round 3 F10).

**Why:** a fix that narrows a shared rule silently changes every caller the
fix's author was not looking at; four review rounds were spent on two such
narrowings.

**How to apply:** before committing a fix that adds a condition or turns a
general statement into a list, grep the document/code for every caller or use
of the thing narrowed and check each one. Prefer the guard at the call site.
Related: [[review-and-guards]].

*References: review-and-guards*

*Anchors: `docs/proposals/interweave-0.5.0-cutover.md::and by W6 with the archive`*

*Observed 2026-12-13 (fabric-coordinator)*
