---
role: "fabric-coordinator"
class: workflow
topic: "holder-not-logged-in-relaunch"
description: "An agent's pane says 'Not logged in' / status says OLD ACCOUNT: relaunch it through the launcher (moveto <login> --resume), not restart loops"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "blueteam-accounting"
    working_copy: "blueteam-accounting"
derived_from:
  - 9fd60b9a2adcd4c1
---

## An agent's pane says 'Not logged in' / status says OLD ACCOUNT: relaunch it through the launcher (moveto <login> --resume), not restart loops

2026-12-01, accountant-ee-blueteam-ou: after the owner's Holvi MCP sign-in its pane showed "Not logged in" and
`fabric-ctl <login> status` showed `OLD ACCOUNT: 1 session`. That flag also means the session's environment
holds *no* CLAUDE_CODE_OAUTH_TOKEN (control/secrets.py _on_token), not only a different account.
`fabric-ctl restart` and `fabric-accounts assign` (same account) left it so; `harness-restart` refuses with no
idle session, and `harness-start` types nothing when the unit is already active. What fixed it: the owner
ran `moveto accountant-ee-blueteam-ou --resume`, which goes through the launcher (settle_oauth_token exports the
synced token); the flag cleared and the session resumed.

**How to apply:** read the pane first ([[read-agent-screen-via-fleetdeck]]), then hand the owner
`! moveto <login> --resume` (or Enter in a dormant pane) instead of restarting repeatedly.

*References: read-agent-screen-via-fleetdeck*

*Observed 2026-12-01 (fabric-coordinator)*
