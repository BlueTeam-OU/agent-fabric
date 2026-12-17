---
role: "fabric-coordinator"
class: workflow
topic: "engine-comment-no-project-name"
description: "a code comment in agent-fabric engine code naming a managed project (\"gzapp#1295\") fails the hygiene lint; cite the ADR amendment instead"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1b469eb7faf7633d
---

## a code comment in agent-fabric engine code naming a managed project ("gzapp#1295") fails the hygiene lint; cite the ADR amendment instead

In agent-fabric's engine files (tools/, tests/), a comment or docstring
that names a managed project or repository fails `lint.py`. Both
spellings were refused: `gzapp#1295 F2` was caught by name, and the
literal is also matched by hash (hygiene-hashes.json). Three suites go
red with it: corpus lint, `test_project_import` (both `--like`), and
`test_roots_readers`.

**Why:** project truth lives in the project's own records. Engine code
is shared by every operator, so a project name there leaks one
operator's data into it.

**How to apply:** when a code comment needs the case that motivated it,
cite the decision record ("ADR-065 rule 5, A 2026-12-14"). Docs under
`docs/adr/` may name the case; the lint does not flag them. Run
`fabric-python tools/fabric/lint.py --no-siblings` before pushing a code
fix, not only the touched suite. #893 lost a full suite round to this
(2026-12-14, commit eacbfe662).

*Anchors: `tools/fabric/lint.py::names a managed project`*

*Observed 2026-12-14 (fabric-coordinator)*
