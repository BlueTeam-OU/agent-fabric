---
role: "devex-tooling"
class: workflow
topic: "unprotected-repo-pr-merged-by-owner-hand"
description: "A newly imported repository whose settings are not yet applied (no ruleset, auto-merge off) cannot be armed; its first CI PR is merged by the owner by hand, pinned to the reviewed head"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 59fe4525fd0dbad1
---

## A newly imported repository whose settings are not yet applied (no ruleset, auto-merge off) cannot be armed; its first CI PR is merged by the owner by hand, pinned to the reviewed head

BlueTeam-OU/blueteam-accounting#2 (repo-lifecycle B7, the CI that names the policy's
required check) could not go through `fabric-pr arm`: the settings repo had not yet
been applied to the repository (auto-merge off, no ruleset), so there was nothing to
arm. The owner merged it by hand on 2026-11-28 (merge commit 111d5a83) with the
one-line command I handed them:
`gh pr merge <n> -R <owner/repo> --merge --match-head-commit <reviewed head sha>`.

**Why:** B7 must land before B5's protect/apply, or the ruleset would require a check
context nothing reports yet and block every merge (the same trap as a renamed required
job, see [[workflow-comment-pr-is-security-boundary]]).
**How to apply:** in an import, hand the owner that command once the B7 PR is green
and reviewed on its head; `--match-head-commit` stands in for the arm's head-pinning.
Then the blocked job does not clear by itself: `fabric-jobs switch <the B7 job>`,
`done` it with the PR, and only then the protect/apply job can start.

*References: workflow-comment-pr-is-security-boundary*

*Anchors: `blueteam-accounting:.github/workflows/ci.yml::tree-checks`*

*Observed 2026-11-28 (devex-tooling)*
