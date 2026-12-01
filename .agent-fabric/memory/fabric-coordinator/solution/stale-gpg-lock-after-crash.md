---
role: "fabric-coordinator"
class: solution
topic: "stale-gpg-lock-after-crash"
description: "After a host crash, git commit signing hangs \"waiting for lock (held by <pid>)\" and the pid belongs to another login — the lock is stale and the pid was reused"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 06ef48a51a89509d
---

## After a host crash, git commit signing hangs "waiting for lock (held by <pid>)" and the pid belongs to another login — the lock is stale and the pid was reused

After the 2026-11-23 crash, python-dev-02 could not sign its commits. gpg said `database_open … waiting for lock (held by 160996)` and then `signing failed: Connection timed out`. Pid 160996 was rust-ui-dev-01's sshd-session, so python-dev-02 waited for someone else to kill it.

- **What happened.** That process started after boot (`ps -o lstart -p <pid>` against `uptime -s`). The lock file was older than the crash, and after the reboot its pid number went to an unrelated process. gpg's dotlock check sees the pid alive and waits.
- **The tell.** Another login's process cannot hold a file in your own ~/.gnupg.
- **Fix, by the keyring's own login.** Run `gpgconf --kill all`. Remove only the `*.lock` and `.#lk0x*` files in ~/.gnupg (and public-keys.d) that name that pid. Kill nothing.

My own Bash read of another login's ~/.gnupg was refused as [Unauthorized Access], so the fix goes to its owner as a REQUEST (01a20a20). Related: [[host-crash-stale-commit-graph]].

*References: host-crash-stale-commit-graph*

*Observed 2026-11-23 (fabric-coordinator)*
