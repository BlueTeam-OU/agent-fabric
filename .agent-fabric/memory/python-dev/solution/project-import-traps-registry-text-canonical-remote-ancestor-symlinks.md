---
role: "python-dev"
class: solution
topic: "project-import-traps-registry-text-canonical-remote-ancestor-symlinks"
description: "Editing projects/registry.json by text insert, comparing remotes with workingcopy.canonical_remote, checking symlinks on every ancestor, and using roots helpers in tests avoid the review findings and CI reds that fabric-project import hit."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 63c4f858d8b49d7c
---

## Editing projects/registry.json by text insert, comparing remotes with workingcopy.canonical_remote, checking symlinks on every ancestor, and using roots helpers in tests avoid the review findings and CI reds that fabric-project import hit.

Building `bin/fabric-project import` (`tools/fabric/project.py`, `tests/test_project_import.py`) taught:
- `registry.json` is hand-formatted (inline tools lists): insert the new entry as text after the last project and re-parse to compare; never re-dump.
- Compare remotes with `workingcopy.canonical_remote` (ports, case, ssh/https), never a home-made key: a P2 was an entry shadowed behind a registered one.
- `tests/test_roots_seam.py` flags `os.path.join(root, "projects", ...)`: use `roots.projects_registry/clients_registry/role_catalog/project_integration(root=root)`.
- A test that copies the live tree needs a DELIBERATE entry in `tests/test_tests_read_fixtures.py` and a skip when the registry is absent; verify with `tests/stripped_run.py`.
- A dry run importing modules writes `__pycache__`: set `sys.dont_write_bytecode` before imports.
- lint `arm_declared_findings` reads git-tracked files: a test must `git add -A` the imported tree before linting it.
- CI `static` runs ruff (unused import failed platform-smoke and static): run `tests/static.sh` before pushing.
- A symlink check must cover every ancestor directory of a planned file (a class), not just the two levels named; reviewers found deeper levels twice.
- Re-review brief needs `card_base:` when the range base is a branch commit.
- Follow-on edits to a command's skill/commands.json/auto-mode lists are the coordinator's, outside the python entry.

*Anchors: `tools/fabric/project.py::canonical_remote`, `tests/test_project_import.py::tree-moved`*

*Observed 2026-12-13 (python-dev)*
