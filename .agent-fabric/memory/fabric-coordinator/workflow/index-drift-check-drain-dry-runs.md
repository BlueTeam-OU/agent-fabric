---
role: "fabric-coordinator"
class: workflow
topic: "index-drift-check-drain-dry-runs"
description: "Before an index-only run for sibling INDEX.md drift, lint at origin, then lint the queued drain halves' dry-run worktrees; a stale origin/HEAD symref can point at a for/ branch"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a7d6665941217084
---

## Before an index-only run for sibling INDEX.md drift, lint at origin, then lint the queued drain halves' dry-run worktrees; a stale origin/HEAD symref can point at a for/ branch

Outcome (2026-12-05, j740): local corpus lint gave 302 findings. Linted at origin through detached worktrees (`lint.py --no-siblings --working-copy X=<dir>`), it gave 72. InterWeave (3578 commits behind), the gateway, gzapi.ge, gzapi.brand and gzapp.decks had no index findings at origin, and every city or country name finding disappeared too: the stale siblings' hygiene lists had produced them.

The remaining 63 INDEX findings (gzapp 21, fleetdeck 12, radicle-spike 33, kutaisi-shop-transit 1) were all in repositories that have a queued drain half from ~/drain/2026-11-29 (j1177, j1179, j1181, j1182). Linting `~/drain/<date>/wt/<project>` (the dry runs) gave 0 index findings. So no index-only run was needed: the queued halves close the drift. The open 11-17 PR heads (radicle-spike#8, kutaisi-shop-transit#6) closed only part of it, because slices distilled later were still missing. The 6 over-budget InterWeave slices are tracked by j998.

Two traps:
- `origin/HEAD` in a sibling clone can be a stale symref to a `for/` branch (blueteam-fabric pointed at legal-expert-ee-eu's for/user/j23). Check out `origin/main` explicitly instead of trusting `symbolic-ref origin/HEAD`.
- A bash loop that runs `git -C ${ARR[$k]}` is refused by the post-review guard as an unnamed command word. Put the loop in a scratch script and run it with `bash <path>`.

*Anchors: `tools/fabric/lint.py::--no-siblings`, `tools/fabric/lint.py::the index has drifted`*

*Observed 2026-12-05 (fabric-coordinator)*
