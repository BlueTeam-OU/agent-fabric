---
role: "fabric-coordinator"
class: workflow
topic: "j680-gzapp-dead-links-readback"
description: "How to measure a project corpus's dead memory links against two fabric revisions; j680 result 195 -> 103 on gzapp"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6c17291f9caf9ac0
---

## How to measure a project corpus's dead memory links against two fabric revisions; j680 result 195 -> 103 on gzapp

To read back a lint change on a project's memory corpus (2026-12-05, j680):
a detached worktree of the project at origin/main (git archive drops
.agent-fabric — export-ignore — so use `git worktree add --detach`), a
detached agent-fabric worktree at the control revision, then for each root
`AGENT_FABRIC_ROOT=<root> python3 <root>/tools/fabric/lint.py --fabric <root>
--no-siblings --working-copy <project>=<wt>` and count the
"links to no slice its reader has" warnings on `<project>:` lines, grouped by
the "(why)". Result on gzapp 5c2d3e024: 141 slices/195 links before #780,
95/103 after, 0 "no such record"; record in
operator/docs/live-checks/2026-12-05-gzapp-dead-links-after-references-resolver.md
(commit c40ac9394, landing tracked by j1269). Remaining 103 = j1257.

*Anchors: `tools/fabric/lint_rules/slices.py::links to no slice its reader has`*

*Observed 2026-12-05 (fabric-coordinator)*
