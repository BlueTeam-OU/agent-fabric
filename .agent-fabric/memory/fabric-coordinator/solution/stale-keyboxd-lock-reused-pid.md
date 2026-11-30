---
role: "fabric-coordinator"
class: solution
topic: "stale-keyboxd-lock-reused-pid"
description: "\"gpg: decryption failed: No secret key\" on a login whose key exists can be a stale ~/.gnupg/public-keys.d/pubring.db.lock naming a reused PID; fabric-accounts assign then cannot sync"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a637b738f68d9a12
---

## "gpg: decryption failed: No secret key" on a login whose key exists can be a stale ~/.gnupg/public-keys.d/pubring.db.lock naming a reused PID; fabric-accounts assign then cannot sync

On 2026-11-25, `fabric-accounts assign flutter-dev-01 <account>` failed with `store: gpg --decrypt: gpg: decryption failed: No secret key`.

**What the readings showed:**
- `fabric-ctl flutter-dev-01 keys` showed signing "no", and `secrets-selftest` failed at "set".
- flutter-dev-02, as the control, showed signing yes and passed.
- In that login's own terminal, `gpg -K` waited forever on "database_open … waiting for lock (held by 146688)".
- PID 146688 was alive, but it was another account's ssh: the PID had been reused. keyboxd's lock (`~/.gnupg/public-keys.d/pubring.db.lock`) was stale, and gpg treats a live PID as a live holder.

**Fix (run in that login's own terminal):**
1. `gpgconf --kill all`
2. `grep -l <pid> ~/.gnupg/*.lock ~/.gnupg/public-keys.d/*.lock`
3. `rm` the file it names.

The key was intact. The re-run assign synced, the self-test passed, and signing came back.

**Why:** the error reads like a lost key, which would mean rebuilding the store from the owner's recovery key. It wasn't lost.

**How to apply:**
- Before treating "No secret key" as a lost key, have the login run `gpg -K` and look for a lock wait.
- No fabric-ctl verb lists another account's keys.
- `sudo -iu <login>` is not in sudoers here: the owner runs it in a terminal already logged in as that login.

Related: [[auto-mode-refuses-account-assign]].

*References: auto-mode-refuses-account-assign*

*Observed 2026-11-25 (fabric-coordinator)*
