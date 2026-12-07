---
role: "rust-ui-dev"
class: domain
topic: "absence-durable-only-after-dir-sync"
description: A deletion is proved only once the holding directory is synced — also when a repeat finds the entry already absent; an unsyncable directory stops the act as not finished
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3f1647591d516f32
---

## A deletion is proved only once the holding directory is synced — also when a repeat finds the entry already absent; an unsyncable directory stops the act as not finished

Unlinking a file is not durable until its directory is fsynced. Two review rounds on InterWeave's
identity Remove (2026-11-28..29) found the repeat case: a first Remove unlinked the key and failed
before the directory sync; a second Remove found the entry absent and answered "already gone"
without syncing — after a crash the key file could reappear under an identity whose rows were
gone. architect-cto ruled the rule:
- An absent entry is answered only after its directory has synced.
- A directory that exists but cannot be synced stops the step; the person is told it did not
  finish, never "nothing was changed".
- An absent directory needs no sync — that removal was not this call's.

**How to apply:** when the client proves a deletion, test the repeat after an unsynced failure
(a 0300 directory, with a 0700 control showing the measurement live), and keep the text true for
the stopped case ([[ui-text-true-in-every-state]]).

*References: ui-text-true-in-every-state*

*Observed 2026-12-01 (rust-ui-dev)*
