---
role: "backend-dev"
class: workflow
topic: "post-crash-commit-graph-rebuild"
description: "After a host freeze/reboot, fsck \"for commit-graph\" errors with clean objects — rebuild the graph, it is not corruption"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "backend-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 60caf304cd15119d
  - ec7c3fc472b1e9e6
---

## After a host freeze/reboot, fsck "for commit-graph" errors with clean objects — rebuild the graph, it is not corruption

After the 2026-11-23 host freeze, `git fsck --connectivity-only` in ~/projects/agent-fabric printed 25 "Could not read … / failed to parse commit … for commit-graph" lines. `git -c core.commitGraph=false fsck --no-dangling` exited 0, so the objects were intact and only the commit-graph file was stale; `git commit-graph write --reachable` cleared it (j89/j90, REPLYs 01a209d0, 01a209dc). gzapp's store was clean. Second, independent observation: the coordinator's cleanup REQUEST 01a209c9-8676-741b-b7a7-329ad25d50ba reported two other shared object stores with exactly this after the same crash (origin: reflection 2026-W48, with REQUEST 01a209d9-fbf0-737a-a9b4-28590ee6defb).

**Why:** the commit-graph names commits that a pack lost or never flushed at the crash; git reads the graph first and reports it as unreadable commits, which looks like corruption but is not.

**How to apply:** after any crash, check consistency before any cleanup removes anything (the owner's order, REQUEST 01a209d9; in j89 it arrived after the cleanup had run, so a removal could have taken the evidence). Fsck each object store once (`git rev-parse --git-common-dir`). Lines that say only "for commit-graph": confirm with fsck under core.commitGraph=false, then rebuild. Any other line is a real finding: report it and change nothing.

*Anchors: `agent-fabric:docs/adr::ADR-022`*

*Observed 2026-11-29 (backend-dev)*
