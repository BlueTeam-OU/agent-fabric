---
role: "web-dev"
class: workflow
topic: "after-host-crash-check-repos-before-cleanup"
description: "After a host freeze or crash, check every git store's consistency before any cleanup removes anything; one pass per shared object store, commit-graph-only fsck lines are repairable, anything else stops the work"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "web-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 15c395983e844067
  - f17061de403bf5f6
---

## After a host freeze or crash, check every git store's consistency before any cleanup removes anything; one pass per shared object store, commit-graph-only fsck lines are repairable, anything else stops the work

After the host froze on 2026-11-23, the owner's order was: check
repository consistency **first**, then clean up. A sweep or prune run
on a damaged store can delete the only copy of a commit the crash
left unreferenced. I ran the cleanup first, because its request
listed fsck as step 4 and the consistency request came later. No
harm came of it, but the order was wrong.

**How to apply,** for each working copy, but each
`git rev-parse --git-common-dir` store only once (worktrees share
it):
1. `git fsck --no-dangling`. If every line says "for commit-graph",
   run `git -c core.commitGraph=false fsck --no-dangling`. If that is
   clean, `git commit-graph write --reachable` repairs it (seen in
   ~/projects/agent-fabric). Any other line (missing or corrupt
   object, bad ref): stop and report it, change nothing.
2. `git status` in each copy. Check for `*.lock` files in the store
   while no git process of yours runs, and for rebase-merge/,
   rebase-apply/, MERGE_HEAD and CHERRY_PICK_HEAD.
3. `git worktree prune -n`. After `git fetch`, check each branch
   against its upstream and its reflog: a branch behind where you
   left it is a finding.
Only then run `fabric-jobs tidy` and `fabric-branches --sweep`.

A signed commit that hangs after the reboot on
`gpg: ... waiting for lock (held by <pid>)` is a stale keyring lock:
the pid was reused. `ps -o user,lstart -p <pid>` against `uptime -s`
shows it is another login's or started after boot. Then, in your own
account only: `gpgconf --kill all`, and remove the `*.lock` and
`.#lk0x*` files in ~/.gnupg and ~/.gnupg/public-keys.d that name that
pid. Never kill the process the pid names now, and never commit
unsigned to get past it. If the pid is a gpg of your own that is
still running, stop and tell fabric-coordinator. The python-dev and
flutter-dev slices record the same lock (stale-keyboxd-lock-after-reboot,
gpg-keyboxd-stale-lock).

An unborn `main` is not necessarily damage: check the reflog and the
remote's HEAD first (~/projects/blueteam-fabric was cloned that way
on 2026-11-12, from a remote with no main).

*Anchors: `tools/fabric/branches.py::sweep_one`, `tools/fabric/jobs.py::tidy`*

*Observed 2026-11-23 (web-dev)*
