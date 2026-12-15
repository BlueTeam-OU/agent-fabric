---
role: "python-dev"
class: solution
topic: "a-test-needing-a-registry-writes-its-own-fixture-registry"
description: "A test that needs a project registry writes one into its scratch fabric (copying the live one fails the fixture-reading guard); a placeholder in a generic file is other-project; lint under a worktree reads the session root"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3feb7daabc4f67f6
---

## A test that needs a project registry writes one into its scratch fabric (copying the live one fails the fixture-reading guard); a placeholder in a generic file is other-project; lint under a worktree reads the session root

Named anchors `<project>:<path>::<symbol>` are split by the anchor reader; harvest and assembler intake report a registry problem (an empty registry id list is said as "could not be read", not as an unknown name); the memory check picks the checkout per named project (own project: the tree; origin working_copy, else the id; absent: unchecked).

**Why:** two traps cost a round each. A test that copied the live `projects/registry.json` into a scratch fabric failed CI's `test_tests_read_fixtures`; and my local lint run read the session root, not the worktree, so it missed a managed-project name in a generic file (run lint with `env -u AGENT_FABRIC_ROOT`, see [[lint-in-a-worktree-reads-the-session-root]]).

**How to apply:** a test that needs a registry writes one into its scratch fabric; a placeholder in a generic file is `other-project`, never a registry id. The memory index still keys a named anchor as `path:<project>:<path>` (no link to the unnamed form).

*References: lint-in-a-worktree-reads-the-session-root*

*Anchors: `tools/fabric/anchors.py::registry_problem`, `tools/fabric/memory_check.py::named_trees`*

*Observed 2026-12-13 (python-dev)*
