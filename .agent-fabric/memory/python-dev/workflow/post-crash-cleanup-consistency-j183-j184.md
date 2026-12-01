---
role: "python-dev"
class: workflow
topic: "post-crash-cleanup-consistency-j183-j184"
description: "j183/j184: disk cleanup + repo consistency check after a host crash; order, origin deletes need gh credential helper, gpg stale lock"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7f9433b7d38fe5d0
---

## j183/j184: disk cleanup + repo consistency check after a host crash; order, origin deletes need gh credential helper, gpg stale lock

After a host crash the coordinator asks for a cleanup (`fabric-jobs tidy`, `fabric-branches --sweep` in each copy) and a consistency check (fsck, status, locks, interrupted ops, `git worktree prune -n`, branches vs upstream, job list and memory files non-empty).

**Why / how to apply:**
- Run the consistency check BEFORE the sweep when asked for it; if the request arrives after, say in the reply that every check ran after the sweep.
- All copies of a login share one object store (`git rev-parse --git-common-dir`): fsck it once. `[gone]` upstreams after a sweep are the deleted merged remote branches, not lost work.
- Sweep origin deletes need an https credential helper: supply `gh auth git-credential` through `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_0`/`GIT_CONFIG_VALUE_0` env vars to the sweep's git.
- Post-crash gpg hang "waiting for lock (held by <pid>)": a stale lock naming a pid the reboot reused; `gpgconf --kill all`, remove only the lock files naming that pid, never commit unsigned (coordinator's INFO 2026-11-23).
- `fabric-jobs switch` refuses to leave a job until the memory directory changed during it, so write the fact before switching.

*Observed 2026-11-23 (python-dev)*
