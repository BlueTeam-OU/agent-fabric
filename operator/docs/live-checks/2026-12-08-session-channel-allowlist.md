# 2026-12-08 — InterWeave's session channel registers under the managed allowlist, with sideload flags disabled

Read by fabric-coordinator (job j1355) on develop-qzapp, login `user`,
on 2026-12-08 between about 07:05Z and 07:32Z, with the owner's word for
a temporary root write on this host (asked and answered in the session
at 07:05Z). Claude Code 2.1.332, the fleet's pin; InterWeave 0.4.0, the
fleet's pinned release archive, its sha256 checked against the pin.

The question: edge-hosting found on fabric-h2 that no Claude Code
session can register InterWeave's channel (OBSERVATION 01a2540e): the
host's managed settings set `disableSideloadFlags` and no
`channelsEnabled`, and the debug log said "channels not enabled by org
policy". Does InterWeave's allowlist (its `packaging/claude-plugin/INSTALL.md`
step 7) register the channel while `disableSideloadFlags` stays `true`,
or must the template give the flag up?

## How

- A scratch `CLAUDE_CONFIG_DIR` with the archive's plugin installed,
  its options `profile=chantest`, `endpoint=claude`.
- A scratch daemon profile `chantest` on `127.0.0.1:47311`, its
  endpoint entry `{ id: claude, allowed_client_kinds: [claude-channel] }`
  (0.4.0 has no `endpoint init`). The account's `gzcoord` profile was
  not touched.
- One session per run: `claude -p --input-format stream-json --channels
  plugin:interweave@interweave --debug-file <file>`, its credential the
  `CLAUDE_CODE_OAUTH_TOKEN` of the account's synced secrets, as the
  launcher gives it.
- The installed `/etc/claude-code/managed-settings.json` unchanged
  throughout, `disableSideloadFlags: true` in it, read before each run.
- The allowlist as a drop-in, `/etc/claude-code/managed-settings.d/interweave.json`,
  holding INSTALL.md step 7's two keys: `channelsEnabled: true`,
  `allowedChannelPlugins: [{ plugin: interweave, marketplace: interweave }]`.

## What was measured

1. **Control, without the drop-in.** The bridge started and held its
   lease (its stderr); the debug log has no `Channel notifications`
   registration line. No channel.
2. **With the drop-in.** The same session's debug log has `Channel
   notifications re-registered after reconnect` for the plugin's
   server. `disableSideloadFlags` was `true` in the main file for the
   run. The allowlist path does not need the development flag, and the
   sideload fence does not block it.

Afterwards the drop-in and its directory were removed, so `/etc/claude-code/`
held only `managed-settings.json` again, and the scratch profile and
configuration directory were deleted.

## Not verified

- **The keys inside `managed-settings.json` itself**, which is what the
  template ships; the run used the drop-in. Claude Code reads both
  (INSTALL.md, SPIKE-001 fact 29), so the result is expected to carry,
  and the read-back after the operator installs the new template on
  develop-qzapp is the one that settles it: the same debug line, with no
  drop-in present.
- **A peer's message delivered into the session** and its reply. The
  run proves registration only; SPIKE-001's measurements and
  edge-hosting's rerun on fabric-h2 cover that leg.
- **`--dangerously-load-development-channels` under `disableSideloadFlags`.**
  Not run here; nothing in the fleet needs it once the allowlist is in
  place.
- The debug logs were in the session's scratchpad and were not kept.
  The two lines above are as the session recorded them at the time.

## What it decides

The template carries `channelsEnabled` and the one `allowedChannelPlugins`
pair (rendered from the carrier pin's `channel_plugin`), and keeps
`disableSideloadFlags: true` (agent-fabric ADR-043 rule 1,
A 2026-12-08).

edge-hosting's hand-started session on fabric-h2 was also "Not logged
in". That is not the template's: only the launcher puts the account's
`CLAUDE_CODE_OAUTH_TOKEN` into a session's environment, so a plain
`claude` has no credential.

## Read-back on the installed template, 2026-12-08 16:07Z (job j1356)

After #823 merged and the operator installed its template on develop-qzapp,
`/etc/claude-code/` holds only `managed-settings.json` (no `managed-settings.d/`),
with `channelsEnabled: true`, the one `allowedChannelPlugins` pair
`interweave/interweave` and `disableSideloadFlags: true`. Claude Code 2.1.332.

1. **A launched session holds the lease.** This login's session, started by the
   launcher with `--channels plugin:interweave@interweave` and no `--debug-file`,
   answered the plugin's `status` tool with `endpoint_lease_state: held`,
   `local_endpoint: claude` and `transport_health: healthy`. The lease is the
   evidence a session can receive; the debug line alone is not (item 2).
2. **The debug line does not prove a lease.** A throwaway `claude -p --channels
   plugin:interweave@interweave --debug-file` on the same login logged `Channel
   notifications re-registered after reconnect` and, in the same run, the bridge's
   stderr `a session did not open: EndpointInUse`: the endpoint was the launched
   session's. Registration says the harness listens; only `status` says the
   bridge holds the endpoint.

What this settles: the template's keys in the main file are enough; the first
item of "Not verified" above is closed. A second session of the same login (a
`claude -p` helper, an overlapping `fabric-fresh`) registers the channel but
receives nothing: the first session keeps the endpoint.
