# 2026-12-09 — a `claude -p` helper without `--channels` and the `claude` lease

Measured on develop-qzapp by login `user` on 2026-12-09, between 02:15:30Z and 02:17:35Z, for job j1370, the
fold of j1356. The question was left open by the 12-08 doorbell check (python-dev-01 declined to measure it,
REPLY 01a25681): while a session restarts, does a `claude -p` helper of the same login that was launched
without `--channels` take the profile's `claude` lease? Only scratch profiles and a scratch
`CLAUDE_CONFIG_DIR` were used. The account's own `gzcoord` profile, its units and `~/.claude` were not
touched, and the host's real `/etc/claude-code` was never written.

## Versions

- InterWeave 0.4.0, the fleet pin. The installed `transport-daemon` was used, sha256 `42a38f77a68ec129…`,
  the same program as the 12-08 check. The bridge was the archive's `claude-channel`, sha256
  `151a8a64ba6ec574…`, which reports `version 0.4.0, delivery push`.
- Claude Code 2.1.332. The sessions' model was `claude-sonnet-5-5`, the scratch config dir's default.

## How

- **Scratch daemons, outside any namespace.** There were two profiles, `lcA` (A,
  `12D3KooWQ9TX4ouTWQgk7oEuTMtECnEbekGuwgqs73ktssKrS3eS`), which declares `gzcoord`, and `lcB` (B,
  `12D3KooWEPXdFbXhvUVs2sQ5UPpmCTYTVaokorHFp1eqX7CV6UVa`), which declares `gzcoord` and
  `{ id: claude, allowed_client_kinds: [claude-channel] }`.
  - They listened on `127.0.0.1:47370` and `47371`, each port checked free first, with scratch `XDG_*` roots
    and `XDG_RUNTIME_DIR=/run/user/1000/lcj1370`.
  - The configs were otherwise in `render_config`'s shape, as on 12-08.
  - A first attempt ran the daemons inside the namespace. The daemon refused the profile there: "/home is
    refused … an ancestor owned by uid 65534", because only uid 1000 is mapped in it. So the daemons ran
    outside, and only the Claude Code processes ran inside.
- **The plugin from managed settings, #832's shape.** The sessions ran in `unshare -Um --map-current-user
  --keep-caps`, with a tmpfs on `/etc/claude-code`. Its `managed-settings.json` was the host's installed file
  plus three keys:
  - `extraKnownMarketplaces.interweave`: a directory source, a scratch copy of the archive's
    `claude-plugin/`;
  - `enabledPlugins["interweave@interweave"]: true`;
  - `pluginConfigs["interweave@interweave"].options`: `{profile: lcB, endpoint: claude, log_level: debug}`.

  Nothing was installed at user scope in the scratch `CLAUDE_CONFIG_DIR`.
- **Sessions.** Each session had its own `--debug-file`. The cwd was an empty scratch dir, and
  `CLAUDE_CODE_OAUTH_TOKEN` was the only credential. A sampler read `/proc` every 100 ms for each
  `claude-channel --profile lcB` process and its parent chain.
  - **M1 and M2, the main session and its restart.** `claude -p --channels plugin:interweave@interweave
    --input-format stream-json --output-format stream-json --verbose`, with stdin held open.
  - **H1, memory_hint's argv as it stands.** `claude -p --tools "" --strict-mcp-config --permission-mode
    dontAsk --no-session-persistence` (only `--debug-file` was added), with the prompt on stdin. It is one-shot.
  - **H2, a plain helper.** `claude -p --input-format stream-json --output-format stream-json --verbose`, with
    no `--channels` and stdin held open, so it lives as long as a session restart takes.
  - **H3.** H2's argv plus `--strict-mcp-config`.
- **Doorbells.** Each was a one-shot `ipc.Session.open(lcA.sock, endpoint="gzcoord",
  kind="automated-client")` followed by `direct_send(B, "claude", …, "text/plain;charset=utf-8", …)`, using
  this tree's `ipc.py`.

## What was measured

1. **Positive control.**
   - M1's bridge started at 02:15:32.265Z. Claude Code's debug log shows `claude-channel: a session opened,
     the lease held`, then `Channel notifications re-registered` after the first user turn.
   - A doorbell (p1, 02:15:34.604Z) was accepted, and M1 logged `notifications/claude/channel (17 chars)`
     at 02:15:34.655Z.
2. **`--strict-mcp-config` starts no bridge.**
   - H1 ran for 4.8 s and exited 0. The sampler saw no `claude-channel` process under it. Its debug log
     registers the plugin (`plugin.register: interweave … admitted`) but has no `Starting connection` line
     for its MCP server.
   - H3, held open for 70 s, was the same: no bridge process and no MCP connection line.
3. **A helper without `--channels` and without `--strict-mcp-config` starts the bridge.**
   - H2's bridge started at 02:15:41.108Z, with H2 as its parent.
   - It logged `claude-channel: a session did not open: EndpointInUse … the next open in 250 ms` while M1
     held the lease.
   - Claude Code marked the server `Successfully connected`, as on 12-08.
   - The bridge's arguments come from the plugin's `.mcp.json` and the managed `pluginConfigs`. Nothing in
     them depends on `--channels`.
4. **During the restart, the helper takes the lease and a doorbell is lost.**
   - M1 was stopped at 02:16:00.368Z, and H2 and H3 stayed up.
   - A doorbell at 02:16:20.386Z (p2) was accepted (`ok`, `resolved_endpoint: claude`). Only H2's bridge was
     running then, so H2 held the lease.
   - H2 registers no channel, since it has no `--channels`: its debug log has no `notifications/claude/channel`
     line and no `re-registered` line. The doorbell was shown to no one.
5. **The restarted session waits behind the helper.**
   - M2 started at 02:16:25.390Z, and its bridge logged `EndpointInUse` at 02:16:26.374Z.
   - Its first user turn registered the channel at 02:16:40.416Z.
   - A doorbell at 02:16:42.647Z (p3) was accepted, and M2 logged no notification for it. The lease was
     still H2's.
6. **The helper ends, and the session takes over.**
   - H2 and H3 were stopped at 02:16:51Z.
   - A doorbell at 02:17:34.003Z (p4) was accepted, and M2 logged `notifications/claude/channel (29 chars)`
     at 02:17:34.007Z.

## Not verified

- **Which bridge held the lease, read directly.** The holder in items 4 to 6 is inferred: the daemon
  accepted the send, only one bridge was running (item 4), and the notification showed up in M2 only after
  H2 ended (items 5 and 6).
  - Claude Code's debug log keeps only the bridge's first stderr write, so a lease taken on a retry is not
    in it.
  - The bridge's own log (`$XDG_STATE_HOME/interweave/profiles/lcB/claude-channel/claude.log`) was not
    written inside the namespace. Why was not checked; the daemon's own refusal of the mapped `/home`
    suggests the same check.
  - The daemon's `status --json` counts `active_leases` and names no holder. It was not sampled during the
    run.
- **How long M2 waited after H2 ended.** p4 was sent 42 s after H2 stopped. The bridge's backoff (250 ms to
  8 s on 12-08) was not timed here.
- **The fleet's own restart path** (the harness unit, `fabric-fresh`), and how long its gap without a lease
  is. The rig stopped and started `claude -p` processes by hand.
- **Other `claude` processes of a login.** `control/accounts.py` spawns `claude` for an account's login, and
  `managed_settings.py` probes with `claude --plugin-dir /nonexistent -p x`. They were not run. Item 3
  predicts that each one starts a bridge for its whole lifetime unless it passes `--strict-mcp-config`.
- **The managed directory's root ownership.** The scratch marketplace was owned by uid 1000. As on 12-08,
  this measures what Claude Code loads, not the ownership guarantee.
- Logs and transcripts were in the scratchpad and were deleted at cleanup. The lines above are copied from
  them.

## What it decides

agent-fabric ADR-064 rule 15 and §6 (A 2026-12-08, amended on the same branch before it lands):
- With the plugin enabled for the whole host, every `claude` process of a login runs a bridge for that
  login's `claude` endpoint, unless it passes `--strict-mcp-config`.
- A bridge that is not its session's channel holds the lease uselessly whenever it wins it. A doorbell sent
  then is accepted and lost, and the session that does run the channel waits until that process ends.
- So a `claude` process the fabric starts for anything but a session passes `--strict-mcp-config`.
  `memory_hint.py` already does. The inbox watch stays the delivery of record, so a doorbell lost this way
  costs latency, not a message.

## Follow-up, later on 2026-12-09 (j1383)

- **The probe, run.** On develop-qzapp, with the managed settings in force, `claude --plugin-dir /nonexistent
  -p x` and the same argv with `--strict-mcp-config` both exited 1 with the `disableSideloadFlags` refusal.
  A sampler polling every 0.2 s saw no `claude-channel` child under either. The refusal comes before any MCP
  server starts, so on a host where the probe passes it holds no lease.
- **What follows.** The probe exists for the host where the managed settings are *not* in force. There,
  `-p x` runs a whole session and item 3 applies. So the probe passes `--strict-mcp-config` as well
  (`managed_settings.py`, with a test that pins the argv). The other spawns (`control/accounts.py`, the
  `/usage` read and the shim check) took the flag in BlueTeam-OU/agent-fabric#839.
