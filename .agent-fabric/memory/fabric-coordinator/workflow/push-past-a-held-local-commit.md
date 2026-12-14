---
role: "fabric-coordinator"
class: workflow
topic: "push-past-a-held-local-commit"
description: "a commit held back from origin must live on its own local hold/<job> branch; parked on the PR branch it was pushed by a later session (j275 revert)"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b6f0d3ec184079c8
---

## a commit held back from origin must live on its own local hold/<job> branch; parked on the PR branch it was pushed by a later session (j275 revert)

j143 (2026-12-13, #881): j111's hygiene commit sat unpushed on the branch on purpose (it reds
corpus lint until the source rewrites drain, [[runtime-dir-pattern-service-paths]]). The new
ADR amendment went on top of it, and the suite went red on test_project_import and
test_roots_readers. Those failures were j111's, not the amendment's.

Fix: back the branch up to a ref, `git reset --hard <pushed head>`, cherry-pick the new commit
and then the held one. Check `git diff <backup> HEAD` is empty. Re-run only the failing tests in
a scratch `git worktree add --detach` at the new commit. Then
`git push origin <sha>:refs/heads/<branch>`, so the held commit stays local.

`git cherry-pick -q` is refused (no -q flag). A cherry-pick changes the sha, so fix any message
that names the old one before sending it.

**It did not hold (j275, 2026-12-13):** a later session pushed the branch whole and eff879246
went to origin, red platform-smoke shards 1 (corpus lint on an unrewritten slice). Fixed by a
revert commit (f48557782, `ADR-Editorial:` for the withdrawn amendment). **How to apply:** never
park a held commit on a branch that will be pushed; keep it on its own local branch
(`hold/<job>`) and name that branch in the job's blocker.

*References: runtime-dir-pattern-service-paths*

*Anchors: `tests/test_roots_readers.py::case_lint_with_an_operator_copy_says_what_it_says_without_one`*

*Observed 2026-12-13 (fabric-coordinator)*
