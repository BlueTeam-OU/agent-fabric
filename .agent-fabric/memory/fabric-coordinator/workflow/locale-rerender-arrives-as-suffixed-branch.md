---
role: "fabric-coordinator"
class: workflow
topic: "locale-rerender-arrives-as-suffixed-branch"
description: "when a PR's English source moves after a locale fold, the re-render comes on a new for/ branch with a -2 suffix; check every for/user/<job>* branch, not the one the job names"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f572d0e1366153a9
---

## when a PR's English source moves after a locale fold, the re-render comes on a new for/ branch with a -2 suffix; check every for/user/<job>* branch, not the one the job names

j1010 (2026-11-21): the job named language-culture-ru's `for/user/j718-ru-team-md` (17fc6875), already folded into #676.
Head 45cd8f4d then changed team.md's arming sentence again, and ru delivered the re-render as
`for/user/j718-ru-team-md-2` (7043b694); ge's re-render is a new job of theirs (language-culture-ge j179), not the one the
first REQUEST queued (j174, delivered). Before calling a locale fold done: `git branch -r | grep for/user/<job>` and
`git merge-base --is-ancestor` each against the PR head, then `fabric-ctl <locale-login> jobs` for an active re-render.
The PR branch was held by another worktree (the j718 job copy), so the fold went on a throwaway branch off
origin/<PR branch>, `git push origin HEAD:<PR branch>` (309cccd3), then the throwaway was deleted. See
[[supply-commit-from-remote-head]].

*References: supply-commit-from-remote-head*

*Anchors: `identities/prompt/locale/ru/team.md`*

*Observed 2026-11-21 (fabric-coordinator)*
