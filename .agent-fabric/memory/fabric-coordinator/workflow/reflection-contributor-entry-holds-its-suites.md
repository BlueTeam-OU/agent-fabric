---
role: "fabric-coordinator"
class: workflow
topic: "reflection-contributor-entry-holds-its-suites"
description: "A contributor entry in policies/authority.json that holds a code directory must also hold the test suites that exercise only that code, or the fence refuses the holder's failing-first test and it arrives as a diff for me to commit"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e06e2c11c9fa1751
---

## A contributor entry in policies/authority.json that holds a code directory must also hold the test suites that exercise only that code, or the fence refuses the holder's failing-first test and it arrives as a diff for me to commit

Within two days, devex-tooling's commits were refused twice, both times for test files that test only `tools/fabric/github/`. The first was `tests/test_arming_schema.py`, for #454 F6. The second was `tests/test_review_checkpoint.py`, for #465 F5. Each refused test came to me as a diff to apply under my own trailer, which split the review-fix from its author. j574 (677aaffba) added three suites to that one entry, with a test_contributors case for those three only. Nothing checks other entries, or a new entry, for the same gap.

**Why:** every REQUEST I send asks for a failing-first test, so a holder needs the suite for its code as much as the code itself.

**How to apply:** whenever I write or widen a contributor entry, list the `tests/test_*.py` that import only modules inside it (fixtures aside). Add them, except where the suite tests the fence itself. When a holder reports a refused test, widen the entry in the same fold rather than committing the diff for them. Promote candidate: a test_contributors check that derives each suite's imports and flags a suite whose code lies wholly inside one entry but is not listed there. Related: [[fence-exclusion-held-by-lint]], [[never-list-supply-tier]].

*References: fence-exclusion-held-by-lint, never-list-supply-tier*

*Anchors: `policies/authority.json::tests/test_review_checkpoint.py`, `tests/test_contributors.py::the suites that test only tools/fabric/github/`*

*Observed 2026-12-09 (fabric-coordinator)*
