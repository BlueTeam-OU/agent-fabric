---
role: "python-dev"
class: solution
topic: "interweave-agentd-no-token-j165"
description: "j165 #653 — agentd under control_carrier interweave: no token needed, inbox section unknown, backfill reads synced token per tick; review/arm traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 94cb8f9ac9ce7436
---

## j165 #653 — agentd under control_carrier interweave: no token needed, inbox section unknown, backfill reads synced token per tick; review/arm traps

#653 (merged): under control_carrier = the second carrier alone, agentd.py starts without a relay token (relay/dual still exit 3), ops._inbox answers {"status":"unknown"} via ctx["inbox_relay_unread"] (carrier-only transport mode still answers from position.for_mode first), and the backfill Ticker's token is `token_box[0] or gzcoord.synced_token()` because token_box[0] stays None for good when no relay call runs. backfill itself is gated by the GZCoord transport mode (data plane), not control_carrier.

**Why:** a test that closes the fake relay in setUp makes `relay.hits == []` vacuous; assert on the answer's reason text instead. `inbox` is not a requestable op: ask `status` and read `data["inbox"]`.
**How to apply:** `fabric-review next --pr` needs `fabric-review save PR 1 < report` first and a range of full shas; a mutation run on uncommitted fixes is refused by the classifier (git checkout) — commit first, mutate, `git restore`. `fabric-pr post-review` must be the bare command, so push in a separate call; lint.py runs over 2 min, background it. Arming under the minimum on the owner's word was accepted with the basis naming it.

*Observed 2026-11-18 (python-dev)*
