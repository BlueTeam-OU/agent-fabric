---
role: "fabric-coordinator"
class: workflow
topic: "drain-on-h2-needs-hygiene-checkouts"
description: "assemble.py on fabric-h2 refuses for want of 14 projects' hygiene lists; sparse-clone each .agent-fabric/ and pass --working-copy PID=DIR; lint needs --fabric . in a worktree"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 813d89f57a1bf60b
---

## assemble.py on fabric-h2 refuses for want of 14 projects' hygiene lists; sparse-clone each .agent-fabric/ and pass --working-copy PID=DIR; lint needs --fabric . in a worktree

fabric-h2 has few project checkouts, so `assemble.py --bundle` exits with
"no hygiene list can be found for …". Do not pass --allow-missing-hygiene:
sparse-clone each project's `.agent-fabric/` (`--filter=blob:none --depth 1
--no-checkout`, `sparse-checkout set --no-cone /.agent-fabric/`) into the
scratchpad and pass `--working-copy <pid>=<dir>` for each. A checkout with
no hygiene.json counts as "no list", which is accepted (on 2026-12-07 only gzapp had one).
Remotes come from projects/registry.json. Script used in j65: scratchpad sparse.sh.

`tools/fabric/lint.py --working-copy . --no-siblings` in a job worktree reports
~800 "index has drifted" against ../agent-fabric (the main checkout); with
`--fabric .` it is clean. Always pass `--fabric .` from a worktree.
Related: [[adr-py-root-in-worktree]].

*References: adr-py-root-in-worktree*

*Anchors: `tools/fabric/assembler/intake.py::no hygiene list can be found`*

*Observed 2026-12-07 (fabric-coordinator)*
