---
role: "fabric-coordinator"
class: solution
topic: "pre-move-supply-refused-by-authority-guard"
description: "folding a for/ branch written before ADR-045 step B fails the .agent-fabric/ authority check — its commits touch docs/legal/ (now a symlink); CI runs the guard from main"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e0b9a2edf41cc00b
---

## folding a for/ branch written before ADR-045 step B fails the .agent-fabric/ authority check — its commits touch docs/legal/ (now a symlink); CI runs the guard from main

A contributor commit made before ADR-045 step B touched paths like `docs/legal/…`. Those paths are now symlinks into `operator/`. `contributors.admitted` matches the touched path text against the entry's `paths`, which name only the new location (`operator/docs/legal/`). So `agent_fabric_dir_authority` refuses the commit: "do not declare Fabric-Role: fabric-coordinator".

A merge applies the content to the renamed path cleanly, so only the suite's authority block shows the problem.

How to apply:
- CI runs this guard from `origin/main`'s code (`ci.yml` ~l.177, `git archive origin/main`), and the authority file comes from the base too. A fix on the PR that needs it does nothing for that PR. Land the guard fix first, then fold.
- Before folding any old `for/` branch, check its unlanded commits against main's symlinks: `git ls-tree -r origin/main`, mode 120000. On 2026-12-05 there were 6 branches from 4 holders: legal-expert-ee-eu j17, j27 and j29, legal-expert-ch fadp, devex-tooling dispatch-evidence, and python-dev-01 p1-ledger.
- Fix: j1287, commit 9dac574ea on #795 (branch j730), ADR-018 A 2026-12-05. `through_base_links` judges a path at a base link's target when no parent holds the link and the commit's tree lacks the target. Blocked on it: j775 — fold the legal branches only after #795 merges.
- Read-back 2026-12-05 (each branch tip, base origin/main): only the 4 legal branches (fadp, j17, j27, j29; 10 commits) fail main's guard. dispatch-evidence, p1-ledger and both language-culture-ru branches already pass. Their symlinked paths are coordinator-declared, or a locale path that LOCALE_PATH matches in either spelling.
- Run a guard from its own tree against a branch: `cd <branch worktree> && python3 <guard-tree>/tools/fabric/guards/agent_fabric_dir_authority.py`. Copying the guard into an old tree mixes in that tree's modules and gives tracebacks.
- `adr.py index --write` defaults to operator/docs/adr; engine records need `--root $PWD`.
- An unpushed fold comes back off with `git reset --keep <pre-fold>`. A revert won't do, because the guard examines every commit the branch adds.

Related: [[never-list-supply-tier]], [[fence-exclusion-held-by-lint]].

Done 2026-12-06: all four legal branches (fadp, j17, j27, j29) plus j57 folded in #800 (merged 380fb74ef) after #795; guard admitted every commit. Two fold conflicts were "file location" only: git add the operator/docs/legal/ path.

*References: fence-exclusion-held-by-lint, never-list-supply-tier*

*Anchors: `tools/fabric/guards/contributors.py::def admitted`, `tools/fabric/guards/agent_fabric_dir_authority.py::contributors.admitted(authority, declared, touched)`*

*Observed 2026-12-05 (fabric-coordinator)*
