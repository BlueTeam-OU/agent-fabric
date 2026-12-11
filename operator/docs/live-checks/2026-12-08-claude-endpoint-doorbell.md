# 2026-12-08 — the `claude` endpoint on InterWeave 0.4.0: self-send, no lease, lease held, contention

Measured on develop-qzapp, login `user`, 2026-12-08 16:16Z–16:24Z (job j1356, a follow-up to j1355),
using scratch profiles only. The account's own `gzcoord` profile, its config, daemon, carrier units and
~/.claude were not touched.

## Versions

- InterWeave 0.4.0, the fleet pin (`runtime/interweave/release.json` `current`). The release archive
  `interweave-0.4.0-x86_64-unknown-linux-gnu.tar.gz` was downloaded again from the pinned asset URL (asset
  764291449). It is 125730583 bytes with sha256 `22108168ae5c29a7336015f83eb9b0164efc77993c63ab8c819704cd0f65a2e9`,
  which matches the pin's size and sha256. Its minisign signature was not checked here.
- The installed programs in ~/.local/bin were used for both daemons and the client:
  - `transport-daemon 0.4.0+1b285844952b`, sha256 `42a38f77…5c034`
  - `transportctl 0.4.0+1b285844952b`, sha256 `a07d1dcf…fbff9`

  Both equal the pin's `program_sha256`.
- The plugin came from the archive's `claude-plugin/` (plugin.json `version: 0.4.0`). Its five files are
  byte-identical (sha256) to ~/.local/share/interweave/claude-plugin. The bridge is `claude-channel`,
  sha256 `151a8a64…0ecfa`, and reports `claude-channel: started, version 0.4.0, delivery push`.
- Claude Code 2.1.332. The sessions' model was `claude-sonnet-5-5`, the scratch config dir's default.

## How

- **Scratch XDG roots.** `XDG_CONFIG_HOME`, `XDG_DATA_HOME` and `XDG_STATE_HOME` pointed under the session
  scratchpad, and `XDG_RUNTIME_DIR` was `/run/user/1000/lcj1356`. The daemon, transportctl and the bridge
  all honoured them. The real `~/.config/interweave/profiles` and `~/.local/share/interweave/profiles` held
  only `gzcoord` before and after the run.
- **Two identities.** `transportctl --profile lcA|lcB identity init` made them:
  - A = `12D3KooWPc8CiMDFFVw2n9b1SWJDdSAmQoJQYXkpCK93Abj7tfxc`
  - B = `12D3KooWKpaYoHCWe4TrF2XtacNx9PGUKVtQuJ8ZgBeDCx9dWBFA`
- **Configs.** They were written by hand in `render_config`'s shape:
  - `schema_version: 2`, with `static-allowlist` trust naming only the other PeerId.
  - Static bootstrap to the other daemon's loopback address.
  - Listen on `127.0.0.1:47341` (A) and `127.0.0.1:47342` (B). Both ports were checked free in 47300–47399 first.
  - `default_direct_endpoint: gzcoord`.
  - A declares `{ id: gzcoord, allowed_client_kinds: [automated-client] }`.
  - B declares that entry and `{ id: claude, allowed_client_kinds: [claude-channel] }`.
  - Differences from the fleet render: no `fabric-control` entry, and `observability.log_level: debug`.
- **Daemons.** `transport-daemon --profile lcA|lcB` ran in the foreground, not as systemd units.
  `transportctl --profile lcA peers list` showed B `connected`, and B's `endpoints list` showed
  `claude enabled` and `gzcoord enabled, default`.
- **Client.** Each send was a one-shot `ipc.Session.open(<XDG_RUNTIME_DIR>/interweave/<p>.sock,
  endpoint="gzcoord", kind="automated-client")`, then `session.direct_send(peer, endpoint,
  secrets.token_hex(16), media_type, data, timeout=20)`. It used this tree's
  `tools/fabric/gzcoord/carrier/ipc.py`, wrapped so that the raw `response` frame is printed.
- **Plugin.** A scratch `CLAUDE_CONFIG_DIR` was used. `claude plugin marketplace add <archive>/claude-plugin`
  and `claude plugin install interweave@interweave --config profile=lcB --config endpoint=claude
  --config log_level=debug` both succeeded ("declared in user settings", scope user, of the scratch dir).
- **Sessions.** Each ran `claude -p --input-format stream-json --output-format stream-json --verbose
  --channels plugin:interweave@interweave --debug-file <f>`, with `--disallowedTools Bash Edit Write
  NotebookEdit WebFetch WebSearch Agent`:
  - Stdin was held open by a driver, which wrote user messages on demand.
  - The cwd was an empty scratch dir.
  - The credential was only `CLAUDE_CODE_OAUTH_TOKEN` from ~/.config/agent-fabric/secrets.env, exported
    alone and never printed.
- **Managed settings.** `/etc/claude-code/` held only `managed-settings.json`, with no `managed-settings.d/`.
  That file holds `channelsEnabled: true`, `allowedChannelPlugins: [{plugin: interweave, marketplace:
  interweave}]` and `disableSideloadFlags: true`.

## What was measured

1. **Self-send: `InvalidArgument`, local.** Every send naming the sending profile's own PeerId was refused
   with the same response frame: `{'type': 'response', 'id': 'r1', 'ok': False, 'error': {'code':
   'InvalidArgument'}}`. There is no `message` field, and the daemon logs show no line for it.
   - A→A `gzcoord`, at 16:17:02.534Z and again at 16:17:23.778Z.
   - A→A `claude`, at 16:17:02.771Z. A declares no `claude` endpoint.
   - B→B `claude` with no lease held, at 16:17:02.968Z.
   - B→B `gzcoord`, at 16:17:03.114Z.
   - B→B `claude` with the lease held by a session's bridge, at 16:23:17.840Z (session s4).

   (a) holds, and it holds whether or not the endpoint exists or is leased.
2. **No lease: `RemoteEndpointUnavailable`, not queued.** A→B `claude` with no client holding B's `claude`
   was refused with `{'type': 'response', 'id': 'r1', 'ok': False, 'error': {'code':
   'RemoteEndpointUnavailable'}}`.
   - Sends at 16:17:03.296Z and 16:17:23.996Z, before any session, and at 16:20:52.588Z, after the last
     holder's bridge ended.
   - The answer is coarse. The same code came back for A→B `gzcoord` with no client on B (16:17:28.315Z)
     and for A→B `nosuch`, an endpoint B does not declare (16:17:03.409Z and 16:17:24.137Z). The sender
     cannot tell "not declared" from "declared but unleased".
   - ipc.py counts this code as retryable (`RETRYABLE_CODES`).
   - **No queue.** None of these message bodies ever reached a later session: s2, s3 and s4 all held the
     lease later. A grep of every scratch session transcript and stream-json output for their texts found
     nothing.
3. **Lease held: accepted, and emitted as a channel event once the channel is registered.**
   - **The lease.** At each session start the bridge logged `claude-channel: started, version 0.4.0,
     delivery push` and then `claude-channel: a session opened, the lease held`. The lines are in its log
     `$XDG_STATE_HOME/interweave/profiles/lcB/claude-channel/claude.log` and in Claude Code's debug log as
     MCP server stderr.
   - **Registration needs a first user turn.** The debug line `MCP server "plugin:interweave:interweave":
     Channel notifications re-registered after reconnect` appears only after the session's first user
     message: s2 at 16:19:19.297Z, s3 at 16:20:34.082Z. Session s1 got no user message and never had this
     line. Its stream-json output held only the SessionStart hook lines, with no `system/init`.
   - **`text/plain;charset=utf-8`, s2, accepted.** A→B `claude` at 16:19:28.731Z, body `probe two: plain
     text, héllo ✓`, got `{'type': 'response', 'id': 'r1', 'ok': True, 'result': {'resolved_endpoint':
     'claude'}}`.
     - The debug log has `MCP server "plugin:interweave:interweave": notifications/claude/channel (30
       chars)` at 16:19:28.901Z; 30 is the body's length in characters.
     - The transcript records it as a `queue-operation` enqueue, then a `type: user`, `isMeta: true` message
       with `origin: {kind: channel, server: plugin:interweave:interweave}`, `turnOrigin: peer` and this
       content:

       ```text
       <channel source="plugin:interweave:interweave" delivery_mode="direct" source_peer="12D3KooWPc8CiMDFFVw2n9b1SWJDdSAmQoJQYXkpCK93Abj7tfxc" source_endpoint="gzcoord" destination_endpoint="claude" message_id="aca48f2ca3dcee27bf4ba93d5535052f" received_at="2026-12-08T16:19:28.873Z" reply_token="jGwyiB-iul-xoslX8H0Dwg" payload_encoding="utf8" content_type="text/plain;charset=utf-8">
       probe two: plain text, héllo ✓
       </channel>
       ```

     - The meta keys are `delivery_mode`, `source_peer`, `source_endpoint`, `destination_endpoint`,
       `message_id`, `received_at`, `reply_token`, `payload_encoding` and `content_type`; `source` is the
       server name. `message_id` is the sender's own id, unchanged. `source_endpoint` is the sending
       session's endpoint (`gzcoord`).
   - **`application/vnd.agentfabric.gzcoord.v1`, s2, accepted.** A→B `claude` at 16:19:49.031Z, body `probe
     three: gzcoord media type, ünïcode`, got the same `ok` frame.
     - Debug: `notifications/claude/channel (40 chars)`.
     - The channel tag is the same, with `payload_encoding="utf8"`, `content_type="application/vnd.agentfabric.gzcoord.v1"`
       and the body as UTF-8 text.
     - (c) holds: the media type passes through unchanged, with UTF-8 content.
   - **Stream-json output.** The channel event has no line of its own in `--output-format stream-json`. What
     shows is the turn it starts: an `assistant` message and a `result` line with `"origin": {"kind":
     "channel", "server": "plugin:interweave:interweave"}`. The model answered in text and called no tool
     (`permission_denials: []`). The `<channel …>` content is visible only in the session transcript JSONL
     and in the request the session sends to the API.
   - **The bridge writes no per-message line**, even at `--log-level debug`. Its log has only start, lease,
     retry and end lines.
4. **Accepted is not delivered (two cases).**
   - s1 held the lease and had no user turn. A→B `claude` at 16:18:44.966Z (`probe one`) got
     `ok, resolved_endpoint: claude`, but s1's debug log has no `notifications/claude/channel` line.
   - s3 held the lease after a takeover (item 5) and had no user turn yet. A→B `claude` at 16:20:30.276Z
     (`probe five`) got `ok`, and s3's debug log has no notification for it. s3's first user message
     followed at about 16:20:33Z, and registration at 16:20:34.082Z. `probe five` never surfaced, before
     or after.
   - A send after registration (16:20:42.809Z, `probe six`) arrived at once:
     `notifications/claude/channel (29 chars)`, then an enqueue.
   - So `AcceptedV2` means the bridge's lease took it (ipc.py: "queue admission at the receiver, never
     delivery"). A `claude -p` session that has not yet had a user turn loses it.
5. **Contention: `EndpointInUse`, with the bridge retrying.** While s2 held the lease, a second session s3
   started at 16:20:06Z. Its bridge reported (debug-log MCP stderr):
   `claude-channel: started, version 0.4.0, delivery push\nclaude-channel: a session did not open:
   EndpointInUse\nclaude-channel: the next open in 250 ms`.
   - The bridge log: `warn claude-channel: a session did not open: EndpointInUse`, then `debug … the next
     open in 250 ms`, 500, 1000, 2000, 4000 and 8000 ms.
   - Claude Code still marked the MCP server "Successfully connected", so the tools are listed without a
     lease.
   - A send during contention (16:20:17.633Z, `probe four`) went to the holder s2. s2's transcript has it,
     and s3's debug log has 0 notifications.
   - After s2 stopped (`ended: a signal` at 16:20:21.890Z), s3's next retry took the lease
     (`a session opened, the lease held` at 16:20:24.534Z). The second bridge does not give up; it takes
     over on its backoff.

## Not verified

- **The wire-level `no_route` reason.** The IPC answer carries only `RemoteEndpointUnavailable`, with no
  message or detail. Neither daemon log at `log_level: debug` wrote any line for a direct send, refused or
  accepted; they log connectivity only. Whether B sent `no_route` on the wire, and A mapped it to this code,
  was not observed.
- **Where an accepted message is dropped before registration** (item 4): in the bridge, which writes no
  per-message line, or in Claude Code before it registers the channel handler. Also whether an interactive
  session or a `channel_enable` control request would avoid the loss.
- **Replies.** The `reply` tool and `reply_token` were not used, and no traffic from B's session to A was
  sent.
- **Payloads that are not UTF-8.** Binary payloads and other `payload_encoding` values were not sent. Both
  probes were valid UTF-8.
- **The archive's minisign signature.** Only the sha256 and size were checked against the pin.
- **The fleet's systemd units and the `fabric-control` endpoint.** The daemons ran in the foreground
  without them.
- The debug logs, transcripts and stream outputs were in the scratchpad and were deleted at cleanup. The
  lines above are copied from them as they stood.

## By-product: the allowlist from managed-settings.json itself

The 12-08 allowlist note left one item unverified: the keys inside `managed-settings.json` itself rather
than in a drop-in. This run settles it on develop-qzapp:
- `/etc/claude-code/` held only `managed-settings.json`, with `channelsEnabled`, `allowedChannelPlugins` and
  `disableSideloadFlags: true` in it.
- s2 and s3 logged `Channel notifications re-registered after reconnect` and received channel events.

## What it decides

agent-fabric ADR-064 rule 15 (A 2026-12-08). The receiving carrier cannot
write to its own `claude` endpoint (item 1), so the sending carrier rings it.
The ring is best effort and never retried: the sender cannot tell an unleased
endpoint from an undeclared one (item 2), `ipc.py`'s retryable class for that
code must not apply, and an accepted send is no proof the session saw it
(item 4). The message itself stays in the journal and the inbox, and the
inbox watch stays armed. A second session of the same login receives nothing
until the first one ends (item 5).
