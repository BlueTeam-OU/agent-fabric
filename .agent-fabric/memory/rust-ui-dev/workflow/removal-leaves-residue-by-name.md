---
role: "rust-ui-dev"
class: workflow
topic: "removal-leaves-residue-by-name"
description: "A removal is not done when `name(` grep is empty: point-free uses, last-use dev-deps, SECURITY-MATRIX rows naming deleted tests, READMEs and e2e cases outlive it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d1030ff5e86f7c62
---

## A removal is not done when `name(` grep is empty: point-free uses, last-use dev-deps, SECURITY-MATRIX rows naming deleted tests, READMEs and e2e cases outlive it

Four times in one batch (InterWeave Stage 22, 2026-11-23..24) another agent or the review found
leftovers of an API, flow or test I had removed and reported done:
- point-free uses (`.map(Type::fn)`) that a `git grep 'Type::fn('` misses;
- a dev-dependency whose last use moved, which the unused-dependency check then failed;
- SECURITY-MATRIX rows naming deleted tests, which the matrix check then failed;
- e2e cases and README sentences still using or describing the removed flow.

A move or rename leaves the same residue: a trait moved between crates left the old crate
declaring an unused dependency (CI's unused-dependency check failed the merge); a renamed test's
old name stayed cited in a doc. Run the same sweep after any move or rename.

**How to apply:** before supplying a removal, delete the item and let the compiler list the
callers (or grep `name([^_a-zA-Z0-9]|$)`), run the unused-dependency and matrix checks locally,
grep every deleted test's name across docs and the matrix, and grep the flow's user-facing name
across READMEs, design notes and e2e. Related: [[gap-records-close-in-the-closing-pr]].

*References: gap-records-close-in-the-closing-pr*

*Observed 2026-12-01 (rust-ui-dev)*
