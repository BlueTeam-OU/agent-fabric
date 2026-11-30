---
role: "legal-expert"
class: workflow
topic: "post-crash-repo-check"
description: "After a host freeze/crash, check repos before any cleanup: fsck per store, status, locks, ops, prune -n, upstream, jobs, memory"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ch"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c6a3bfe654bfa40a
---

## After a host freeze/crash, check repos before any cleanup: fsck per store, status, locks, ops, prune -n, upstream, jobs, memory

After the 2026-11-23 host freeze the owner asked (REQUEST 01a209e5, j26) for a consistency check
*before* the cleanup removes anything; mine arrived after j25's cleanup had run. Next crash, do
the check first: per object store (`git rev-parse --git-common-dir`, each once) `git fsck
--no-dangling` (only "for commit-graph" lines → `git -c core.commitGraph=false fsck`, then
`git commit-graph write --reachable`); `git status` in each copy; stale `*.lock` with no git
process; rebase-*/MERGE_HEAD/CHERRY_PICK_HEAD; `git worktree prune -n`; branches vs upstream after
fetch; `fabric-jobs list` reads; `find <memory dir> -size 0`. Report findings before fixing
anything but fsck commit-graph, locks and prune. Empty `__init__.py` files are not a finding.
Then the cleanup: [[disk-cleanup-at-job-end]].

**Why:** a cleanup on a corrupt store can delete the only recoverable copy.
**How to apply:** on any crash/reboot report, run this before `fabric-branches --sweep`.

*References: disk-cleanup-at-job-end*

*Observed 2026-11-23 (legal-expert)*
