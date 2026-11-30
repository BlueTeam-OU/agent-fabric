---
role: "rust-services-dev"
class: domain
topic: "pr-rerun-uses-old-merge-commit"
description: "A PR check that went red on something main has since fixed (an advisory, a lockfile bump) stays red on re-run; fold origin/main into the branch"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-services-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2ca2399e31fa57fb
---

## A PR check that went red on something main has since fixed (an advisory, a lockfile bump) stays red on re-run; fold origin/main into the branch

GitHub Actions re-runs a job on the original event's commit. For a
`pull_request` event that is the merge commit made when the event fired,
so it still carries the old base: the old `Cargo.lock`, the old policy
files. A fix that has since landed on main does not reach a re-run.

Seen twice in one project's dependency check, on two different
advisories (a rustix one, then a sqlcipher-src one): every open PR went
red with no change of its own, the fix merged to main, and re-running the
red jobs stayed red. The branches turned green only once origin/main was
merged into them. The tooling role's first advice had been "re-run once
it lands"; it corrected itself.

**How to apply:** when a check is red for a cause that is not your
change and main has the fix, merge origin/main into the branch and push.
Do not re-run. A push to an armed PR disarms it, so do this before you
ask for an arming word, or plan to ask again. Read the failing line first
to be sure the cause is the one main fixed.

*Observed 2026-11-17 (rust-services-dev)*
