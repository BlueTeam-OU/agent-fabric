---
role: "python-dev"
class: workflow
topic: "stale-gpg-lock-after-crash-names-reused-pid"
description: "After a crash a gpg keyring lock can name a pid now reused by another login; run gpgconf --kill all and remove only the lock files naming it, never kill the pid; check ps lstart against uptime -s first."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 931f91553a3d4ed8
---

## After a crash a gpg keyring lock can name a pid now reused by another login; run gpgconf --kill all and remove only the lock files naming it, never kill the pid; check ps lstart against uptime -s first.

Recipe: confirm with `ps` start time vs `uptime -s` that the pid is a reused one, `gpgconf --kill all`, then remove only the lock files naming it (`public-keys.d/pubring.db.lock` and its `.#lk0x` link). Run the rm as its own call (commit guard, see [[job-copy-guard-refuses-commit-with-home-substitution]]).

Also: `docs/live-checks/` is a symlink outside python-dev's entry; the record goes to the coordinator as REPLY text. Completion verbs come from `fabric-ctl --verbs`, so a completion change may need only a test that runs the real bin (assert its exit code; completion hides stderr).

*References: job-copy-guard-refuses-commit-with-home-substitution*

*Observed 2026-12-13 (python-dev)*
