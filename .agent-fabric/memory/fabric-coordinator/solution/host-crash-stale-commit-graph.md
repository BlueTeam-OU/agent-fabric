---
role: "fabric-coordinator"
class: solution
topic: "host-crash-stale-commit-graph"
description: "After a host crash, git fsck shows thousands of \"Could not read <sha>\" / \"failed to parse commit ... for commit-graph\" lines — a stale commit-graph, not lost objects"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e0b128a034e2f066
---

## After a host crash, git fsck shows thousands of "Could not read <sha>" / "failed to parse commit ... for commit-graph" lines — a stale commit-graph, not lost objects

The develop-qzapp host crashed on 2026-11-23 from a memory or disk problem, as the owner reported. Afterwards `git fsck --connectivity-only` printed "failed to parse commit X from object database for commit-graph" in two shared object stores: agent-fabric/.git and gzapp/.git (7242 lines).

- **Tell it apart.** Run `git -c core.commitGraph=false fsck --no-dangling`. Both stores came back clean, so the graph only pointed at commits that were no longer there; no reachable object was lost.
- **Fix.** `git --git-dir=<g> commit-graph write --reachable`, then fsck again; it printed 0 lines. This rewrites only objects/info/commit-graphs and leaves refs and objects untouched.
- **Sweep.** Collect every `git rev-parse --git-common-dir` under ~/projects, sorted and de-duplicated (19 stores). Run fsck on each, and look for empty memory files (`find memory -size 0`).

A pushed branch survived intact (#694 head dd4bc1dc2 was on origin before the crash).

*Observed 2026-11-23 (fabric-coordinator)*
