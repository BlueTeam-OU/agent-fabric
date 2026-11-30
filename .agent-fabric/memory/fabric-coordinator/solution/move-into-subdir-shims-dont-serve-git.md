---
role: "fabric-coordinator"
class: solution
topic: "move-into-subdir-shims-dont-serve-git"
description: "before a git mv of instance data behind symlink shims, sweep git-object readers, path regexes and base-ref guard reads — shims serve only open()"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b2cc75f30186814b
---

## before a git mv of instance data behind symlink shims, sweep git-object readers, path regexes and base-ref guard reads — shims serve only open()

ADR-045 step B (#692, 2026-11-23) moved instance data into `operator/` with symlink shims at the old paths. A shim serves a plain `open()`, but not:
- `git show <rev>:<old path>` or `cat-file`: a link blob holds the link text;
- `ls-tree` run from `-C operator/`: it lists nothing, with rc 0;
- `-- docs/adr` pathspecs;
- regexes and fullmatch over changed-file paths, including the `boundary.paths` in every `arm.json`, the locale carve-outs and `agent_text`.

The blind review found 11 instances, and an Explore sweep driven by `roots._MOVING` found 4 more. Every one was silent: guards went green while judging nothing.

A guard that reads the BASE at the new path fails on the moving branch itself, because main is pre-move until the PR merges. The fix is `contributors.authority_git_path_at` (06675ee3): fall back to the old path only when the rev has no operator tree AND has the old file. Never use that fallback for an "is this the fabric" test.

**How to apply:** for any rename or move of the control plane's data, run the sweep before the review, and run the branch's own guards against `origin/main` (as `tests/run.sh` does) before pushing.

*Anchors: `tools/fabric/guards/contributors.py::authority_git_path_at`, `tools/fabric/roots.py::_MOVING`*

*Observed 2026-11-23 (fabric-coordinator)*
