---
role: "fabric-coordinator"
class: workflow
topic: "new-agent-from-project-job-needs-fabric-job"
description: "Running new_agent for a project's role from a project job: its identity files need a separate agent-fabric job to commit"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "blueteam-accounting"
    working_copy: "blueteam-accounting"
derived_from:
  - cbacd3a9d70d8105
---

## Running new_agent for a project's role from a project job: its identity files need a separate agent-fabric job to commit

`tools/fabric/new_agent.py` writes its step-5 output (identities/keys/<id>.asc, lineage.json, personas claims/surnames) into the agent-fabric checkout uncommitted, and does not add the `runtime/hosts/registry.json` placement (the dry run says to). From a job whose working copy is the project (j924, blueteam-accounting) the commit guard refuses `git commit` in agent-fabric (ADR-037 rule 3), so: stash, put the branch in an agent-fabric worktree (stash does not take the untracked .asc, move it by hand), add a job for that worktree, block the project job on it. The carrier roster row (step 9) stays open until those keys are on origin/main; re-run `gzcoord-carrier roster-row` then. Seen 2026-11-28, j924 → j1135.

*Anchors: `agent-fabric:tools/fabric/new_agent.py::roster-row`*

*Observed 2026-11-28 (fabric-coordinator)*
