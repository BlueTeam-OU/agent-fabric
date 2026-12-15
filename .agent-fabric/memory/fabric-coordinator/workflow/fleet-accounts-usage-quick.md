---
role: "fabric-coordinator"
class: workflow
topic: "fleet-accounts-usage-quick"
description: "Owner's common ask 'which Claude account each agent uses + weekly allowance + time to reset': fabric-accounts observe (every account, unused too) + templates fingerprints joined to fabric-ctl all status"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 87c75fbdc8e7e004
---

## Owner's common ask 'which Claude account each agent uses + weekly allowance + time to reset': fabric-accounts observe (every account, unused too) + templates fingerprints joined to fabric-ctl all status

The owner asks often: every agent's Claude account, and per account the weekly allowance left
and time to reset. Owner 2026-12-10: use the real source, not a workaround; it must also cover
accounts no agent runs on.

The way (three reads, ~1 min):
1. Windows per ACCOUNT: `fabric-accounts observe` (dry; prints each template account's
   seven_day utilization/resets_at, weekly_reset, overage — unused accounts included). Exit 1
   can mean only an observer sign-in "no-report"; the windows still print.
2. Account fingerprints: `fabric-accounts templates` (account → `setup-token <sha12>`).
3. Login → token: `fabric-ctl all status --json`, field `email` = `setup-token <sha12>`; join on it.

Wrong (the workaround, 2026-12-10): `fabric-usage` grouped by reset time and naming the account
from a remembered reset hour — it misses accounts with no login and infers names.
`fabric-accounts list/read` cover only the coordinator's own sign-ins. Job j1413 asks for one
command doing 1-3. Related: [[account-usage-observe-no-login-needed]], [[account-metadata-in-store]].

*References: account-metadata-in-store, account-usage-observe-no-login-needed*

*Anchors: `bin/fabric-accounts`, `tools/fabric/control/account_observe.py`*

*Observed 2026-12-10 (fabric-coordinator)*
