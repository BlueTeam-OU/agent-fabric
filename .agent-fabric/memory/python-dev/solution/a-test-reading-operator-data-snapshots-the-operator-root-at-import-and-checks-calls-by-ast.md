---
role: "python-dev"
class: solution
topic: "a-test-reading-operator-data-snapshots-the-operator-root-at-import-and-checks-calls-by-ast"
description: "Tests read operator data through one fixture module with a root snapshot at import; a call-site guard checks calls by AST, since a substring matches 'alive(' for 'live('"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 69684d7213e082fa
---

## Tests read operator data through one fixture module with a root snapshot at import; a call-site guard checks calls by AST, since a substring matches 'alive(' for 'live('

The operator root is computed once at import from the engine root, because the instance-tree helper later pops its env and plain operator_root follows the root variable to another checkout. A tool called with a root answers a built-in default for an absent file, so require the file with the live helper first; a registry reader lets an env override outrank root=, so pass an empty environ; a subprocess a test runs needs the operator variable too.

**Why:** each is a path by which a test silently reads the wrong tree.
**How to apply:** post-review refuses reused finding numbers when a second engine's labels collide with the class review's: renumber past the highest posted. A pointer-only review prompt leaves no ledger row, so paste the rendered brief verbatim. A merge of main into the branch makes the head a merge commit, so review at the final head.

*Observed 2026-12-13 (python-dev)*
