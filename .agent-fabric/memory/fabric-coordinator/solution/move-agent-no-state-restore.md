---
role: "fabric-coordinator"
class: solution
topic: "move-agent-no-state-restore"
description: "how move_agent.py restores a moved agent's Claude memory and state files (step 5b, #822), its limits, and the manual restore it replaced"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - dec09e477000ed90
---

## how move_agent.py restores a moved agent's Claude memory and state files (step 5b, #822), its limits, and the manual restore it replaced

Fixed 2026-12-08: BlueTeam-OU/agent-fabric#822 (python-dev-04, merge 7332cf015) adds step 5b to
tools/fabric/move_agent.py. After the jobs it runs `fabric-secrets state apply --rev <probe store head>
--except state/jobs.json` on the target, as the moved account. It restores the backup committed at the carried
store revision, never the newest one. A file whose mtime is later than the backup is kept and named, not
overwritten. Then `fabric-secrets state count` runs on both hosts and prints per-class counts side by side.
Limits: the move takes no fresh backup, so run `fabric-secrets state backup` on the source before the move.
role-history.jsonl is merged (review fix F1, 961948f00), although the PR body still says "kept, not merged":
read the code, not the PR body. Whether episodic.db created on the target is kept is unverified.
The real two-host run is unexercised until the next move; read the 5b lines then.
Before the fix (2026-12-07), edge-hosting arrived on fabric-h2 with an empty memory (OBSERVATION 01a25204).
It recovered 29 files by hand from store commit 05088a5 with `git show <rev>:state/<id>.tar.gpg` +
`fabric-secrets state restore DIR --from FILE`. The default restore would have returned the post-move backup (7 files).
Related: [[edge-hosting-move-to-fabric-h2]].

*References: edge-hosting-move-to-fabric-h2*

*Anchors: `tools/fabric/move_agent.py::state apply`, `tools/fabric/secretstore/statecopy.py::HARNESS_MEMORY`*

*Observed 2026-12-08 (fabric-coordinator)*
