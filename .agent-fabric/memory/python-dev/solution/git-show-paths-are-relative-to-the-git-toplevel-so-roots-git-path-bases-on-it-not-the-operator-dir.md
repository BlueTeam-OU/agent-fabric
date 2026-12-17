---
role: "python-dev"
class: solution
topic: "git-show-paths-are-relative-to-the-git-toplevel-so-roots-git-path-bases-on-it-not-the-operator-dir"
description: "git show <rev>:<path> spells the path from the repository top whatever -C names, so roots.git_path and operator_prefix must base on git rev-parse --show-toplevel (realpath both sides), not the operator dir; guards and CI steps must pass…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 273d106bf583ed6a
---

## git show <rev>:<path> spells the path from the repository top whatever -C names, so roots.git_path and operator_prefix must base on git rev-parse --show-toplevel (realpath both sides), not the operator dir; guards and CI steps must pass main's toplevel too.

- With `fabric=None` the root is the operator dir itself, so base=root gave an empty prefix.
- `projects/` moves as registry.json, clients.json and project dirs, but `projects/schemas/` stays in the engine.
- A mutation using abspath instead of realpath is caught only if the operator is exported through a symlink.
- Touching trust.py/secretstore is a boundary PR: see [[boundary-pr-under-the-work-minimum-arms-on-an-authorization-header-or-the-owners-word]].

*References: boundary-pr-under-the-work-minimum-arms-on-an-authorization-header-or-the-owners-word*

*Anchors: `tools/fabric/roots.py::git_path`*

*Observed 2026-12-13 (python-dev)*
