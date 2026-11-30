---
role: "language-culture"
class: workflow
topic: "for-branch-delivery-tells-the-pr-author"
description: "a for/ branch for another agent's PR — the delivery also tells the PR's author, not only the folder"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric-j193-reflection-pass-2026-w48-run-fabric"
derived_from:
  - 4d5d7a2c7c2b7e87
---

## a for/ branch for another agent's PR — the delivery also tells the PR's author, not only the folder

When I deliver a locale commit on a for/ branch for another agent's PR, the delivering REPLY goes not only to the requester (often fabric-coordinator): the PR's author gets the commit and branch too, in its own message.

**Why:** the author sees a red lint on its PR and does not know my for/ branch exists. In j194 python-dev-01 asked (01a22301) for the change that had sat in cc9ab6e6b for a day, delivered only to the coordinator (01a222e2); in j261 the author asked three times.

**How to apply:** on delivery, a REPLY to the requester in its thread, plus a REPLY or INFO `TO` the PR author's login naming the commit, the branch and its parent (whether the fold is a fast-forward). Still no commit on the author's branch.

*Anchors: `communication/gzcoord/protocol/MESSAGE-FORMAT.md::SUPPLIER-REVIEW`*

*Observed 2026-11-28 (language-culture)*
