---
role: "fabric-coordinator"
class: solution
topic: "stale-project-hooks-sibling-path"
description: "Why the clone guard asks on every Bash call in a drain worktree — a project's committed .claude/settings.json resolving hook scripts via $CLAUDE_PROJECT_DIR/../agent-fabric; the --project render that replaces it"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d669ccb98ef52fdc
---

## Why the clone guard asks on every Bash call in a drain worktree — a project's committed .claude/settings.json resolving hook scripts via $CLAUDE_PROJECT_DIR/../agent-fabric; the --project render that replaces it

Six managed projects (gzapp, gzapi.ge, gzapi.brand, blueteam.ee, blueteam.brand,
InterWeave; swept 2026-12-09) committed `.claude/settings.json` hooks as
`$CLAUDE_PROJECT_DIR/../agent-fabric/...`, prescribed by
`projects/gzapp/integration/gzcoord/INSTALL.md`. In a worktree not beside
agent-fabric (`~/drain-wc/<date>/<project>-j<N>-…`) the clone guard's fallback asks
on every Bash call. Interim: symlink `~/drain-wc/2026-12-07/agent-fabric`.

Fix (j162, on PR #838): `fabric_settings.py --project <wc> --write|--check` renders
the workspace template with `${AGENT_FABRIC_ROOT:-$HOME/projects/agent-fabric}`
(the launcher exports the variable into the claude process, launch.py; hooks
inherit it), keeping the project's other keys. ADR-022 rule 9 A 2026-12-09;
read-back `docs/live-checks/2026-12-09-project-hooks-any-worktree.md`.

Lanes: gzapp and InterWeave bind `.claude/` to devex-tooling; the four brand repos
bind it to no role (taxonomy gap; brand-comms-01 wrote those files).

Also seen in j132: the job guard judges a `git commit` by the shell's cwd, not by
`git -C <path>`; cd into the job worktree before committing. A memory written from
a worktree-started session lands under that worktree's key, which the drain and
`fabric-jobs switch` do not read — write to the main checkout's key.

*Anchors: `tools/fabric/fabric_settings.py::PROJECT_ROOT_REF`, `docs/adr/ADR-022-the-session-lifecycle.md::rule 9`*

*Observed 2026-12-09 (fabric-coordinator)*
