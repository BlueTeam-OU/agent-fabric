---
role: "brand-comms"
class: workflow
topic: "consistency-check-after-freeze"
description: What a repository consistency check after a host freeze or reboot covers, per working copy, and how to keep it cheap
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "brand-comms-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5c2256fabf16ee42
---

## What a repository consistency check after a host freeze or reboot covers, per working copy, and how to keep it cheap

A consistency check after a host freeze or reboot covers, for every working copy under projects/:
- `git fsck --no-dangling` once per object store (`git rev-parse --git-common-dir`), not once per worktree. Worktrees share the store, so running it per worktree only repeats the same work.
- Stale `*.lock` files in the store and in each worktree's git dir.
- `git worktree prune -n -v` for worktrees whose directory is gone.
- An interrupted operation: `rebase-merge`, `rebase-apply`, `MERGE_HEAD`, `CHERRY_PICK_HEAD` or `REVERT_HEAD` in the git dir.
- Zero-length tracked files, the usual trace of a write cut off by the freeze.
- `git status --porcelain`, so uncommitted work is named before anyone deletes or resets anything.

Run it as one script that prints only findings (Compute, then read). Delete nothing: a finding goes to the owner. The 2026-11-23 run (REQUEST 01a209de, REPLY 01a209e2) found nothing. A broken commit-graph, found separately the same day, was fixed by rebuilding it with `git commit-graph write --reachable`.

*Observed 2026-11-29 (brand-comms)*
