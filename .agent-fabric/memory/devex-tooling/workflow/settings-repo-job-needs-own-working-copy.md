---
role: "devex-tooling"
class: workflow
topic: "settings-repo-job-needs-own-working-copy"
description: "a REQUEST whose commits land in a settings repo is queued under agent-fabric; job-copy-guard refuses the commit — add a job per settings clone"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 736154ab6bc3f977
  - b86813ad1ee596b0
  - e7080251d9a4faae
---

## a REQUEST whose commits land in a settings repo is queued under agent-fabric; job-copy-guard refuses the commit — add a job per settings clone

Intake queues a REQUEST by its PROJECT (agent-fabric), so a job whose
work is in BlueTeam-OU/ or gzapi-org/agent-fabric-settings gets the
agent-fabric clone as working copy, and runtime/claude-code/hooks/job-copy-guard.py
refuses `git commit` in the settings clone (ADR-037 rule 3). fabric-jobs
cannot re-point a job; `fabric-jobs add --working-copy <settings clone>`
one job per repo, block them, keep the umbrella for verify + reply.
Seen 2026-10-24, j208 -> j209/j210; reported to fabric-coordinator as
OBSERVATION 01a16ce1. Check the job's working copy before preparing edits.
`--working-copy` is the main settings clone even with my PR open there: `fabric-jobs switch` picks that open PR's
branch when it is addable and makes its worktree (tools/fabric/jobsparts/branching.py choose). A worktree path as
working copy is refused, and a delivered job's worktree is swept away by switch (j217 -> j218 -> j219, 2026-10-24).
Again 2026-11-21: j358 (owner's arming-authority keys in both settings repos) -> j359 (gzapi-org, new PR) and
j360 (BlueTeam-OU, rides open #13); j358 blocked on both with `--on job:devex-tooling/j359 --on ...`, keeps the
read-backs and the REPLY. Split at intake, before any read-only prep, and give the sub-jobs priority high so
switch takes them before older normal jobs.
`--project` takes the registry id, not the repo name: `settings-gzapi` / `settings-blueteam` ("agent-fabric-settings"
is refused). Again 2026-12-09: j396 (gzapi.legal import) -> j401 (settings-gzapi) + j402 (gzapi.legal CI, cloned
fresh to ~/projects/gzapi.legal, blocked on its j170 PR #1).

*Observed 2026-12-09 (devex-tooling)*
