---
role: "fabric-coordinator"
class: workflow
topic: "cross-repo-edit-needs-own-job"
description: "a job's tail edit in another repository is refused at commit; add it as its own job with --working-copy before editing"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9f55b1e7d7b58370
---

## a job's tail edit in another repository is refused at commit; add it as its own job with --working-copy before editing

A job bound to one working copy (j83: the agent-fabric job copy) cannot
commit in another repository's worktree: the PreToolUse job guard refuses
`git commit` outside the job's working copy (ADR-037 rule 3), even for a
one-paragraph edit the job's own note names (fleetdeck rust-ui-dev remit,
2026-12-15).

**Why:** a session works one job's working copy; the guard reads the path,
not the job's intent.

**How to apply:** when a job's remaining step lands in another repository,
`fabric-jobs add --project <id> --working-copy <new worktree>` for it first
(here j319), close or block the parent, and switch; make the worktree and
the edit there, never under the parent. Related: [[supply-job-needs-own-worktree]],
[[switch-activation-counts-as-worked]].

*References: supply-job-needs-own-worktree, switch-activation-counts-as-worked*

*Anchors: `docs/adr/ADR-037-each-agent-keeps-a-job-list.md::working copy`*

*Observed 2026-12-15 (fabric-coordinator)*
