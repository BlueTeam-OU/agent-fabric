---
role: "fabric-coordinator"
class: solution
topic: "guard-gap-switch-c-other-copy"
description: "job-copy guard refuses git merge in another working copy but lets git switch -C <branch> <ref> through, which moves a branch ref there"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c91ba59bd0410ee2
---

## job-copy guard refuses git merge in another working copy but lets git switch -C <branch> <ref> through, which moves a branch ref there

2026-12-13 (j767): from the j767 session, `git merge --ff-only` in ~/projects/blueteam-fabric was refused by the
PreToolUse job-copy guard (ADR-037 rule 3), but `git switch -q -C main origin/main` in the same copy ran — it resets
a branch ref, which is a write outside the job's copy. Harmless that time (main was 0 ahead). Don't use it as a
way round the fence; the guard's verb list should cover switch -C / checkout -B / branch -f. See [[j767-step-d-sequence]].

*References: j767-step-d-sequence*

*Observed 2026-12-13 (fabric-coordinator)*
