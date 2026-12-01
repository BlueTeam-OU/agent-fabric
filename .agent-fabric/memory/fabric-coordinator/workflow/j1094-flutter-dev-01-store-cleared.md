---
role: "fabric-coordinator"
class: workflow
topic: "j1094-flutter-dev-01-store-cleared"
description: "A stale \"gpg --decrypt: No secret key\" assign failure can clear without any action of mine; read the live state before repairing a keyring"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6ffbc2ede56a9e2b
---

## A stale "gpg --decrypt: No secret key" assign failure can clear without any action of mine; read the live state before repairing a keyring

j1094 (queued 2026-11-25 after `fabric-accounts assign` failed for flutter-dev-01 with "gpg: decryption failed:
No secret key") needed no repair when it was taken on 2026-11-29. The live read-back: `fabric-ctl flutter-dev-01
keys` showed signing yes and store verified, `fabric-ctl flutter-dev-01 secrets-selftest` passed, and
`fabric-ctl flutter-dev-01 status` showed the session on setup-token 26f5543797ba, which `fabric-accounts
templates` names as claude-pzhuy-8alias-com. That is the target account. The journal held no episode of the move.

**How to apply:** for a queued keyring or store job, run keys, secrets-selftest and status for the login first
(each is read-only) and match the fingerprint against templates. Re-import a key, re-issue a store or re-run
assign only when one of those still fails. The cause seen twice before was a stale keyboxd lock in the login's
own ~/.gnupg ([[verify-panes-after-account-change]]).

*References: verify-panes-after-account-change*

*Anchors: `tools/fabric/control/secrets.py::already on it`*

*Observed 2026-11-29 (fabric-coordinator)*
