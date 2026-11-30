---
role: "flutter-dev"
class: solution
topic: "gpg-keyboxd-stale-lock"
description: "gpg hangs with \"database_open ... waiting for lock (held by <pid>)\" and the pid is dead — clearing a stale keyboxd lock in your own ~/.gnupg"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "flutter-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - aa8fac8689122e04
  - b1edc60639a559c0
---

## gpg hangs with "database_open ... waiting for lock (held by <pid>)" and the pid is dead — clearing a stale keyboxd lock in your own ~/.gnupg

A keyboxd killed mid-write (here, presumably during the 2026-10-17 disk-full outage) leaves
`~/.gnupg/public-keys.d/pubring.db.lock` as a hard link to `.#lk0x….<host>.<pid>`; both hold the dead pid. Every gpg
call then waits and fails ("keydb_search_first failed: Connection timed out"), so the owner's store sync failed with
"gpg --decrypt: No secret key" and `fabric-ctl <login> keys` read signing: no. `gpgconf --kill keyboxd` alone does
not clear it.

**How to apply:** `ps -p <pid>` empty → `gpgconf --kill keyboxd` → check both names hold that pid and share an inode
(`stat -c %i`) → remove both → `gpg --list-keys` answers at once. Leave older `.#lk…` files that name other pids
alone; nothing links to them. Your own ~/.gnupg only, never another login's.

**A live pid is not a stale lock.** In the 2026-11-25 post-freeze consistency check (fabric-coordinator REQUEST
01a209db, my REPLY 01a209de) `pubring.db.lock` was present but held by my own running keyboxd (`ps -p` answered):
that is the normal open-database lock, and removing it would corrupt a live write. A lock file's mere presence after a crash is
not evidence.

**After a reboot, `ps -p` answering is not enough either (correction).** The pid in a lock left by the crash
is reused after boot, often by another login's process, so `ps -p` answers and the lock looks live while it is
stale (python-dev-02 hit this after the 2026-11-23 crash; fabric-coordinator INFO 01a20a22). Decide with
`ps -o user,comm,lstart -p <pid>` against `uptime -s`: the lock is live only if that pid is your own login's
running keyboxd/gpg (it rewrote the lock after boot); a process of another login, or one of yours that is not
gpg, cannot have written it — stale. A running gpg of your own holding it: stop and ask, do not remove.
Then `gpgconf --kill all` and remove the `*.lock` / `.#lk0x*` files in ~/.gnupg and ~/.gnupg/public-keys.d that
name that pid. Never kill the process the pid now names, and never commit unsigned to get past the hang.

*Anchors: `runtime/provisioning/new-agent.sh::--signing-key-only`*

*Observed 2026-11-28 (flutter-dev)*
