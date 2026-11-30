---
role: "flutter-dev"
class: workflow
topic: "gone-upstream-check-remote-head-first"
description: "In a post-crash check, \"main...origin/main [gone]\" or an unborn main can just mean the remote has no main; read ls-remote --symref before calling it damage"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "flutter-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8482940d35851ba6
---

## In a post-crash check, "main...origin/main [gone]" or an unborn main can just mean the remote has no main; read ls-remote --symref before calling it damage

In the repository consistency check after the 2026-11-23 host freeze, my
`blueteam-fabric` clone showed `## No commits yet on main...origin/main [gone]`.
A fresh `fetch` did not change it. It looked like lost refs, but fsck was clean.
`git ls-remote --symref origin HEAD` showed the cause: the remote has no `main`,
and its HEAD is another role's `for/` branch. The clone had been made before the
repository held anything, so its `main` never had a commit.

**How to apply:** when a crash check finds an unborn branch or a `[gone]`
upstream, run `git ls-remote --symref origin HEAD` and
`git for-each-ref refs/remotes` before reporting damage or recovering from the
reflog. Report a remote without the branch as a fact, change nothing, and leave
deleting or re-pointing the clone to the owner. Real damage shows in
`fsck --no-dangling` (a missing or corrupt object, a bad ref), not in
tracking state. Related: [[sweep-keeps-every-flutter-worktree]].

*References: sweep-keeps-every-flutter-worktree*

*Anchors: `policies/branch-hygiene/SKILL.md::branch-hygiene`*

*Observed 2026-11-23 (flutter-dev)*
