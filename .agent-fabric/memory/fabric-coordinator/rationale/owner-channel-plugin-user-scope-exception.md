---
role: "fabric-coordinator"
class: rationale
topic: "owner-channel-plugin-user-scope-exception"
description: "owner 2026-12-08: the InterWeave channel plugin lands installed at user scope in a login-owned dir, an exception to ADR-043 rule 3; root-owned marketplace + rules 5/8 owed (j1359)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 385cca23e1244c99
---

## owner 2026-12-08: the InterWeave channel plugin lands installed at user scope in a login-owned dir, an exception to ADR-043 rule 3; root-owned marketplace + rules 5/8 owed (j1359)

Asked on #823 (round-2 review F7), the owner chose "Land now, exception" over
reworking the install into the root-owned marketplace first or holding the
install back. The risk stated to them: a session of that login could rewrite
`~/.local/share/interweave/claude-plugin/.../bin/claude-channel`, which its
next `--channels` launch starts as an MCP server outside the guards, and
`interweave-plugin-install` would still answer `current`.

Owed: j1359, the move into fabric-managed's root-owned marketplace, plus
ADR-043 rules 5 and 8 for the plugin (`claude plugin validate`, a review of
the bridge's code from the pinned archive). Recorded in ADR-043 rule 1
(A 2026-12-08). Related: [[channel-live-check-2026-12-08]].

**j1359, 2026-12-08 ~21:20Z.**
- The live check (d79a1886b) shows managed `extraKnownMarketplaces` (directory) + `enabledPlugins` + `pluginConfigs` are enough. The managed copy wins, and Claude Code withdraws the user record.
- Rules 5 and 8 pass for 0.4.0.
- On the #830 branch: the pin got `channel_bridge_sha256` (e26a4bbea), and ADR-043 A (f9dde27b4).
- The build of the root side (managed_settings.py marketplace install/check, template) is a code-high subagent.
- The launcher, retire and status parts are python-dev-02's j222 (REQUEST 01a2577d), in their own PR.
- After the merge: the owner fetches the archive and runs `sudo fabric-managed install --sha S --plugin-archive P` on both hosts.

**2026-12-09 ~00:10Z: #830 merged** (a44c1ac4). #832 merged before it (6aec74f7, python-dev-02). j1359 is done, and j1377 is the follow-up read-back.
- Owner's reinstall on develop-qzapp: `! ~/.cache/agent-fabric/interweave/reinstall-develop-qzapp.sh`, which uses the verified archive kept beside it.
- fabric-h2 needs its own archive, fetched there by `gh release download`.
- `fabric-ctl all upgrade fabric` waits on the owner's go.
- Until the reinstall, check reads `missing`, and Claude Code upgrades are refused.

*References: channel-live-check-2026-12-08*

*Observed 2026-12-09 (fabric-coordinator)*
