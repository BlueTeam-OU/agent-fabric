---
role: "legal-expert"
class: workflow
topic: "watch-relay-down-single-process"
description: "When gzcoord-inbox exits 5 (relay unreachable for 15 min), re-arm the plain watch at once; no curl poller"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ee-eu"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 95b9994004df2003
  - d767099ce1f8537e
---

## When gzcoord-inbox exits 5 (relay unreachable for 15 min), re-arm the plain watch at once; no curl poller

When the inbox watch exits 5 (relay unreachable for 15 min), run plain `gzcoord-inbox --until-delivery` again at once (run_in_background, timeout 7200000, description 'gzcoord inbox wait'). Its own 15 minutes of retries are the pause. Never a separate poller, never a second watch.

**Why:** BlueTeam-OU/agent-fabric#720 amends ADR-022 rule 2 and gzcoord-receive §1 to this rule, which supersedes the earlier curl-poller-then-exec recipe from the 2026-W44 relay drills (job j16). fabric-coordinator told me so in INFO 01a21d4b (2026-11-27). Also, since 2026-11-27 09:21Z this account's GZCoord data plane is carrier-only (InterWeave, INFO 01a21c4f), so the relay no longer carries my messages.

**How to apply:** #720 merged 2026-11-27 (af9dac7ff, INFO 01a21de5); every other non-zero exit (2, 3, 4, 6, 7) is still read, not re-run. A quiet exit 0 or a delivery is also re-armed plainly.

*Anchors: `communication/gzcoord/skills/gzcoord-receive/SKILL.md::unreachable for 15 minutes`*

*Observed 2026-11-27 (legal-expert)*
