---
role: "fabric-coordinator"
class: solution
topic: "j1201-resume-projects-fallback-landed"
description: "fabric-resume fresh start order is binding working copy, then ~/projects, then home — landed in #738 (j281), why home is last"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5de8a2d9fa19b0c8
---

## fabric-resume fresh start order is binding working copy, then ~/projects, then home — landed in #738 (j281), why home is last

`tools/fabric/resume.py` `plan()` on a fresh start tries the binding's working copy,
then `~/projects`, then home, each only if the account owns it. Before this change,
a binding that named a removed worktree skipped `~/projects` and started in home,
where Claude Code stops on its workspace-trust prompt. rust-services-dev-02 hit this
on 2026-12-01.

Landed on main 2026-12-01 in BlueTeam-OU/agent-fabric#738 (efd84603d, 85d48264d),
as python-dev-01's j281, carried on its j279 PR. Tests are in
`tests/test_fabric_resume.py`. Home still comes last, so an account without
`~/projects` can still reach the trust prompt.

*Anchors: `tools/fabric/resume.py::~/projects`*

*Observed 2026-12-01 (fabric-coordinator)*
