---
role: "python-dev"
class: solution
topic: "j173-hygiene-own-scope-state"
description: "j173 hygiene \"own\" scope — tests pushed c20e28cc, layout.py diff handed to coordinator, what waits"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ee5a65d6bc0430f6
---

## j173 hygiene "own" scope — tests pushed c20e28cc, layout.py diff handed to coordinator, what waits

j173 (2026-11-19): `"scope": "own"` in a project hygiene.json. layout.py is on the lint never-list, so the commit hook refuses it; tests (test_assemble, test_lint) are committed at c20e28cc on branch develop-qzapp/python-dev-02/feat/j173-hygiene-scope-own-an-entry-that, pushed. The layout.py diff went as HANDOFF 01a1f363-c74a-7703-9206-8b6be36f848c to develop-qzapp/user (the coordinator's login; role addresses refuse assignments).

**Why:** never-list files go as a diff, see [[never-list-files-go-as-handoff-patch]]. for_project None keeps "own" entries (domain slices are read everywhere).

**How to apply:** open no PR until the coordinator has committed the diff and the ADR-013 amendment onto the branch; then full suite (stripped env, background), review, arm. Lint findings name only the file, so two projects' fixtures need distinct slice filenames. Mutations passed: drop own branch, own in fabric list, drop from HYGIENE_SCOPES, None leaves own out.

**Update 2026-11-21:** coordinator committed layout.py (1f797122) and the ADR-013 amendment (d915ccce) onto the j173 branch (head d915ccce, 3 work commits). Queued as j174 (REQUEST 01a1fc96, own branch name feat/j174-..., worktree agent-fabric-j174-j173-layout-py-and-adr-013): run tests/run.sh stripped in background, open the one PR from the j173 branch, blind review, `fabric-pr arm --dry-run` for the minimum and authority, tell develop-qzapp/user the number when open and merged. A finding on the coordinator's two commits goes back to them.

*References: never-list-files-go-as-handoff-patch*

*Anchors: `tools/fabric/layout.py::HYGIENE_SCOPES`*

*Observed 2026-11-19 (python-dev)*
