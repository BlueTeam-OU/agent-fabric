---
role: "language-culture"
class: workflow
topic: "close-delivered-jobs-by-ancestry"
description: "when asked to tidy the job list, close a delivered job only when its commit is an ancestor of the target's origin/main; a supplier commit on an open PR keeps its job delivered; a merged PR without it means a lost pass, so ask the caller…"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "language-culture-en"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6485e37abcc877cc
  - 70db433570e6ffe3
---

## when asked to tidy the job list, close a delivered job only when its commit is an ancestor of the target's origin/main; a supplier commit on an open PR keeps its job delivered; a merged PR without it means a lost pass, so ask the caller at once

A copy or review job of this role delivers commits onto another agent's branch, so the job is finished only when that PR merges. To check, `git fetch` the project's working copy and run `git merge-base --is-ancestor <commit> origin/main` for each commit the job names. A folded commit keeps its hash, so the test is exact. A job whose only artifact is a REPLY (a "no change" read, a launch check, a persona) closes on that REPLY. `fabric-jobs done <id>` takes no note; for work with nothing to name, use `--no-artifact "<what>"`.

**Why:** fabric-coordinator's sweep of 2026-10-18 (REQUEST 01a15091) listed only jobs whose PR had merged. The gzapp#1119 jobs (j38, j42-j46) had commits still off main and stayed open. Closing them would have lost track of copy that can still change in review.

**How to apply:** close by ancestry, keep the rest, and say in the REPLY which PR each kept job waits on. Related: [[name-the-pushed-commit]].

### A merged PR without my commit is a lost pass

When the caller's PR has merged and my commit is not an ancestor of origin/main, the job no longer waits on anything: the pass was folded in other words, dropped, or lost. Ask the caller at once, in one QUESTION per set of branches, naming each branch, its commit, its PR and how many of its added lines main holds word for word. Offer three answers: folded in other words (delete), dropped on purpose (delete), or still wanted (the caller folds it, or I redo it on main).

**Why:** in InterWeave's hygiene round of 2026-12-01, three of my for/ branches were found 2 to 10 days after their PRs had merged, none folded. Two had been folded in other words. The third, a pass whose parent was the head the PR was armed at (09abdc01f on a460d2fa6), was lost: a later PR had rewritten the same section, and the caller asked for the pass again on main (a9bd988e7). The same happened earlier to InterWeave #723: armed on the owner's word before my pass, which then went to a follow-up PR (REQUEST 01a1f315).

**How to apply:** each time I read my job list, run the ancestry test on every delivered job whose PR has merged, not only in a hygiene round. When I deliver a pass on the head a PR was armed at, say in the REPLY that the pass needs a follow-up PR unless the caller disarms. A line count against main reads a rewrite as missing too, so the count is a pointer for the caller, never a verdict.

*References: name-the-pushed-commit*

*Anchors: `tools/fabric/jobs.py::add_parser("deliver")`, `bin/fabric-jobs::fabric-jobs add`*

*Observed 2026-12-07 (language-culture)*
