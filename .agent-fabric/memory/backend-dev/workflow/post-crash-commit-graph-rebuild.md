---
role: "backend-dev"
class: workflow
topic: "post-crash-commit-graph-rebuild"
description: "After a host freeze/reboot, fsck \"for commit-graph\" errors with clean objects — rebuild the graph, it is not corruption"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "backend-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 60caf304cd15119d
---

## After a host freeze/reboot, fsck "for commit-graph" errors with clean objects — rebuild the graph, it is not corruption

After the 2026-11-23 host freeze, `git fsck --connectivity-only` in ~/projects/agent-fabric printed 25 "Could not read … / failed to parse commit … for commit-graph" lines. `git -c core.commitGraph=false fsck --no-dangling` exited 0, so the objects were intact and only the commit-graph file was stale; `git commit-graph write --reachable` cleared it (j89/j90, REPLYs 01a209d0, 01a209dc). gzapp's store was clean.

**Why:** the commit-graph names commits that a pack lost or never flushed at the crash; git reads the graph first and reports it as unreadable commits, which looks like corruption but is not.

**How to apply:** after any crash, fsck each object store once (`git rev-parse --git-common-dir`). Lines that say only "for commit-graph": confirm with fsck under core.commitGraph=false, then rebuild. Any other line is a real finding: report it and change nothing.

*Anchors: `agent-fabric:docs/adr::ADR-022`*

*Observed 2026-11-23 (backend-dev)*
