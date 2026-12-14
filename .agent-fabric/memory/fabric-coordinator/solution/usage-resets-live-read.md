---
role: "fabric-coordinator"
class: solution
topic: "usage-resets-live-read"
description: "how to read each account's usage_resets.weekly from the coordinator store, and when the keeper rewrites it"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 743182bcf8a5f3af
---

## how to read each account's usage_resets.weekly from the coordinator store, and when the keeper rewrites it

The weekly reset per account is read from the coordinator's secrets store
(`secretstore.core.store_dir()`), file `settings/accounts/<slug>.json`, key
`usage_resets.weekly` = {weekday, time_utc, next}. Read the remote head:
`git -C <store> fetch` then `git show FETCH_HEAD:settings/accounts/<slug>.json`.
agentd's accounts keeper writes it every 4 h (ACCOUNTS_KEEPALIVE_MS, first tick
30 s after start) from each template's probe, one settings-put commit only when
a value changes; silence in `journalctl --user -u agent-fabric-agentd` means no
failure. 2026-12-07 (j899): 3/3 accounts carried it, last write 797d365;
info-gzapi-ge's sign-in reads no-report and its weekly still comes from the
template. A "next" in the past for up to 4 h after a reset is normal, not stale.
Rollover read-back is j1348.

*Observed 2026-12-07 (fabric-coordinator)*
