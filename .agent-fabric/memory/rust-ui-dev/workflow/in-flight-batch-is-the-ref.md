---
role: "rust-ui-dev"
class: workflow
topic: "in-flight-batch-is-the-ref"
description: "While a multi-branch batch is open, main is not where in-flight contracts, bounds and rulings live; read the batch head and supply branches, name the sha, fold supplies by current tip"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bc5881d982d70368
---

## While a multi-branch batch is open, main is not where in-flight contracts, bounds and rulings live; read the batch head and supply branches, name the sha, fold supplies by current tip

"Read the remote ref, not your checkout" is not enough while a batch PR collects supplies from
several roles: the contract text, a bound or a ruling can live only on the batch head or an
unfolded supply branch while main's copy is stale. In one week (InterWeave Stage 22) I answered
a bound question from main when the batch head already held the answer, built to a STATE.md
text whose ruling sat unfolded on a supply branch, and folded a supply at a commit an older
message named after its tip had moved.

- Before answering a contract question or building to spec text, read `origin/<batch head>`
  and every open supply branch touching that document, not only `origin/main`.
- Name in the answer the ref and sha read ("at <batch>@<sha>").
- Fold a supply by its CURRENT tip, fetched now; acceptance is "<tip> is an ancestor of my
  head", never a commit id quoted in a message.

- A ruling written on an open, unreviewed design PR is provisional: review rounds changed it
  after the first answer. Build to the merged text and re-read it at merge.

**How to apply:** at the start of any answer about a document the open batch touches, run
`git fetch` and `git log origin/main..origin/<batch> -- <doc>` plus the same for each supply
branch; if any shows commits, that is the text.

*Observed 2026-12-01 (rust-ui-dev)*
