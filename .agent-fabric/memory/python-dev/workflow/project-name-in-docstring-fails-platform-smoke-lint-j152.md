---
role: "python-dev"
class: workflow
topic: "project-name-in-docstring-fails-platform-smoke-lint-j152"
description: "a managed project's name in a generic tools/ docstring passes plain lint but fails platform-smoke (lint --no-siblings); j152 PR 660"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - eb19c695c0ab0143
---

## a managed project's name in a generic tools/ docstring passes plain lint but fails platform-smoke (lint --no-siblings); j152 PR 660

j152: my docstring said "gzapp #1231"; local `lint.py` was clean and the suite passed, but platform-smoke (shards 1 and 3, all distros) failed "names a managed project in a generic file" and test_roots_readers' operator-copy case. Run `python3 tools/fabric/lint.py --no-siblings` before pushing, and read `gh pr checks` after the push instead of reporting the PR before CI.
**Why:** the earlier fixture-name memory already warned; the docstring is where it recurs.
**How to apply:** cite a request's thread by "a project's review", never the project's name.

*Observed 2026-11-19 (python-dev)*
