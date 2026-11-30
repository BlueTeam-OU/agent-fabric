---
role: "python-dev"
class: workflow
topic: "j175-step-b-fixtures-state"
description: "j175 ADR-045 step B — fixtures fixed on my branch, coordinator owes lint/authority diffs (its j1021); subagent worktree and stray-shell traps"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bf250819a75810f5
---

## j175 ADR-045 step B — fixtures fixed on my branch, coordinator owes lint/authority diffs (its j1021); subagent worktree and stray-shell traps

j175 (branch develop-qzapp/python-dev-02/feat/j175-adr-045-step-b-operator-root, pushed head 8dc82efa, 29 commits over the coordinator's supply 65813642): 41+ suites failed unset because fake engine trees used the old layout. Five code-medium agents fixed fixtures (tests/ only); I cherry-picked their commits. hostexec.py now reads roots.hosts_registry(environ={}, engine=ROOT) (was the shim path); its roots_seam exemption removed.

**Why:** the move-plan says no reader may depend on a shim; fixtures that add a shim symlink (test_hostexec_cli earlier, githook_fixtures authority) hide a reader that does.
**How to apply:**
- Subagent worktrees branch from the MAIN checkout's old main, not my branch: first step in every prompt is `git fetch origin <branch> && git reset --hard FETCH_HEAD`, and say the hook refuses commits on worktree-agent branches (they rename to a for/ or test/ branch). Do not SendMessage-resume a writing agent: the clone guard makes it read-only in the session clone.
- A completed agent "waiting on its own background work" re-notifies the same report; TaskStop it. Their leftover `until ... sleep 5` shells and test pollers cannot be killed from my session (guard) and make tests/test_self_kill_guard fail ("killall sleep").
- Files my entry excludes (lint.py, lint_rules/, test_contributors/charter_authority/agent_fabric_dir_authority): hand over as a HANDOFF with fenced diffs; `git commit -am` is refused when they are modified — commit named paths.
- A test converted from a path join to a roots helper leaves tests/test_tests_read_fixtures DELIBERATE stale; move it to STRIPPED_RED.
- Open: coordinator pushes lint/authority/commit_hooks diffs (j1021); test_roots_readers lint-copy case red until lint handles an operator inside the engine; strip_instance still strips only old top-level paths; the operator-set run must be re-run on the final head. See [[ci-env-for-lint-and-mutations]].

*References: ci-env-for-lint-and-mutations*

*Anchors: `tools/fabric/hostexec.py::roots.hosts_registry`, `tests/test_tests_read_fixtures.py::STRIPPED_RED`*

*Observed 2026-11-22 (python-dev)*
