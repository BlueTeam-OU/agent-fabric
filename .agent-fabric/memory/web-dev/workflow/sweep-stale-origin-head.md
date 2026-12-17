---
role: "web-dev"
class: workflow
topic: "sweep-stale-origin-head"
description: "fabric-branches counts against the clone's local origin/HEAD, which can point at someone's feature branch; check the \"commits not on origin/<X>\" header"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "web-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5d02a25f20f56d24
---

## fabric-branches counts against the clone's local origin/HEAD, which can point at someone's feature branch; check the "commits not on origin/<X>" header

`fabric-branches` counts against the clone's local `refs/remotes/origin/HEAD`, and a plain fetch does not correct it. On 2026-12-09, in blueteam-fabric, it pointed at another login's `for/` branch while `git ls-remote --symref origin HEAD` said `main`. The sweep then reported `main` as 1410 commits ahead and kept it.

**Why:** with the wrong base, merged branches count as unmerged, so the sweep keeps them and the report misleads the person.

**How to apply:** read each working copy's header line `branches (commits not on origin/<X>)`. When `<X>` is not the default branch, run `git remote set-head origin --auto` and sweep again. Related, from the same sweep: `pnpm store prune` (pnpm v11) freed nothing after the worktrees were gone. Removing `~/.local/share/pnpm/store/v11` once no `node_modules` of mine existed freed 3.3 GB. See [[branch-hygiene]].

*References: branch-hygiene*

*Anchors: `tools/fabric/branches.py::commits not on`*

*Observed 2026-12-09 (web-dev)*
