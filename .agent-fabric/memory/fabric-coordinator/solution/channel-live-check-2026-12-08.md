---
role: "fabric-coordinator"
class: solution
topic: "channel-live-check-2026-12-08"
description: "Live check, 2026-12-08 on develop-qzapp: the InterWeave session channel registers with the managed-settings allowlist while disableSideloadFlags stays true"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3867a963a5c1782f
---

## Live check, 2026-12-08 on develop-qzapp: the InterWeave session channel registers with the managed-settings allowlist while disableSideloadFlags stays true

The decisive question for j1355 (step 1) was measured with the owner's word on 2026-12-08: a temporary root drop-in on develop-qzapp, removed afterwards.

**Setup.**
- Claude Code 2.1.332 and the pinned InterWeave 0.4.0 archive (sha256 checked).
- The plugin was installed in a scratch CLAUDE_CONFIG_DIR, with profile=chantest and endpoint=claude.
- The scratch daemon profile was chantest on 127.0.0.1:47311. Its 0.4.0 config takes the entry `{ id: claude, allowed_client_kinds: [claude-channel] }`; there is no `endpoint init` before Stage 22.
- The session was `claude -p --input-format stream-json --channels plugin:interweave@interweave --debug-file`, with the token CLAUDE_CODE_OAUTH_TOKEN taken from the synced record.

**Results.**
- **Without the drop-in:** the bridge starts and holds its lease, but the debug log has no `Channel notifications` line, so no channel is registered.
- **With `/etc/claude-code/managed-settings.d/interweave.json`** (channelsEnabled true, allowedChannelPlugins interweave/interweave), and with `disableSideloadFlags: true` still in managed-settings.json: the log has `Channel notifications re-registered after reconnect`. The allowlist path is not blocked by disableSideloadFlags.

**Not verified:** end-to-end delivery of a peer's message into the session. The SPIKE-001 measurements and edge-hosting's run cover that leg.

**Why edge-hosting's hand-started session said "Not logged in":** the launcher injects CLAUDE_CODE_OAUTH_TOKEN from `~/.config/agent-fabric/secrets.env` (a line that begins with `export`). A plain `claude` gets no token ([[console-session-not-launched]]).

Follow-up job: j1355. The evidence logs were in the session scratchpad and are not durable; the record is operator/docs/live-checks/2026-12-08-session-channel-allowlist.md (a689d63d9, ADR-043 rule 1 A 2026-12-08).

Build split 2026-12-08 (owner: "give them some jobs"): account side (profile `claude` endpoint + plugin install action) to python-dev-01 (REQUEST 01a254ea-2daa, their j303); launcher `--channels` + prompt + status to python-dev-03 (01a254ea-c9de). Both deliver for/user/ branches folded into the j1355 branch: one PR. After merge: owner's root reinstall on both hosts, then REQUEST edge-hosting's rerun (launched session, not plain `claude`).

**State 2026-12-08 ~16:10Z.** #823 merged (292dfcc5); managed settings in force on develop-qzapp and fabric-h2 (owner's root install, full bin/ path); plugin installed on all 32 accounts (`fabric-ctl all interweave-plugin-install`, after `upgrade fabric` ran the old code); edge-hosting's acceptance passed steps 1-3 on throwaways (REPLY 01a25651). Closed 16:07Z (e287ca2e3): the main file alone suffices; a launched session's plugin `status` says `endpoint_lease_state: held`. j1356's route: [[claude-endpoint-doorbell-j1356]].

**Closed 2026-12-08 ~17:00Z.** j1355 done (evidence BlueTeam-OU/agent-fabric#823). edge-hosting's j48 is closed; its REPLY 01a25651 passed steps 1-3 end to end on throwaway profiles. The launched-session read-back is e287ca2e3, which rides j1356's branch and is not on main yet. After #827, `fabric-ctl all status` shows `managed DRIFTED` on 32/32. The cause is that the root snapshot fabric-292dfcc5 differs from main only in tools/fabric/provisioning/move.py, and the settings files match. The owner's next root `fabric-managed install` clears it; the channel is not affected.

*References: claude-endpoint-doorbell-j1356, console-session-not-launched*

*Anchors: `runtime/claude-code/managed/managed-settings.template.json::disableSideloadFlags`, `tools/fabric/launcher/secrets.py::CLAUDE_CODE_OAUTH_TOKEN`*

*Observed 2026-12-08 (fabric-coordinator)*
