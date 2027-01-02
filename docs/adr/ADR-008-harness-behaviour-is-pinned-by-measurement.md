# ADR-008 — Harness behaviour is pinned by measurement

**Date:** 2026-09-17
**Status:** Accepted
**Ratified:** owner, 2026-09-27, by arming agent-fabric #51 (ratification by merge, the owner's rule of 2026-09-27)
**Decision Makers:** the owner (attribution off, 2026-09-18; thinking summaries and verbose, 2026-09-20; fabric commands without approval and auto mode, 2026-09-26); fabric-coordinator (the captures and read-backs)
**Scope:** runtime/claude-code/user-settings.py and the keys it writes into every login's `~/.claude/settings.json`; runtime/claude-code/harness.json (the pinned version); runtime/claude-code/harness/ (the captured harness prompt); how a harness behaviour becomes a fabric rule
**Pillar:** P1
**Class:** engine
**Evidence:** docs/live-checks/2026-09-17-claude-code-harness-prompt.md, docs/live-checks/2026-09-18-attribution-reminder-off.md, docs/live-checks/2026-12-07-claude-code-2-1-332-tool-descriptions.md, docs/live-checks/2026-12-09-additional-directories.md

## 1. Context and Problem

Claude Code is Anthropic's, and it changes with every build: its system
prompt, the reminders it injects, the settings it honours. Several times
a documented or assumed behaviour turned out different when measured:

- The attribution reminder asking for a `Co-Authored-By:` trailer is
  built by the harness from the `attribution` settings key, injected as a
  `<system-reminder>` on the first turn and after every model switch,
  outside any launch prompt, and only when the session has Bash (read out
  of 2.1.276, 2026-09-18). No fabric prompt carried it.
- `autoUpdates: false` in `~/.claude.json` is not honoured on a native
  install whose `autoUpdatesProtectedForNative` is true (read from 2.1.282):
  the coordinator's account installed 2.1.282 on its own on 2026-09-24.
- The harness's own system prompt has no flag that prints it; it was
  captured from a live session on 2.1.274 (2026-09-17).

## 2. Decision

A harness behaviour the fabric depends on is **measured, not assumed**:
read back live, or read out of the installed binary, with the build and
date as the claim, in `docs/live-checks/`. What the fabric wants on every
agent is then written into **user scope** — the login's
`~/.claude/settings.json`, by `runtime/claude-code/user-settings.py` from
`bootstrap.sh` — because user scope reaches every session whatever
directory it starts in. The keys, and why:

- `attribution` `{commit: "", pr: "", sessionUrl: false}` — the harness
  sends no attribution request (2.1.276 sent the "do not add" form, 2.1.277
  no reminder at all); `sessionUrl` false drops the `Claude-Session:`
  trailer.
- `env.DISABLE_AUTOUPDATER` `"1"` — checked first, unconditionally; it
  stops background updates only, so `claude install <v>` still works. The
  fleet's version is the one `runtime/claude-code/harness.json` pins,
  moved by `fabric-ctl … upgrade claude` and nothing else.
- `showThinkingSummaries` true, `verbose` true and `tui` `"default"`
  — an agent's session is read by the person operating the fleet; a
  stalled or misdirected session must be visible from its terminal, and
  the normal-screen renderer keeps the terminal's scrollback, which the
  full-screen one does not (A 2026-09-28).
- `permissions.allow` `Bash(<name> *)` for each fabric command, and
  `permissions.defaultMode` `"auto"` — the command
  rule is the fleet-operations record's, which follows; auto mode because eight hand-provisioned
  accounts had no mode and asked for what the classifier would allow.
- one `hooks.PostToolUse` entry, `Write|Edit`, running
  `runtime/claude-code/hooks/memory-write-check.py` at this checkout's
  path — the memory model's write-time check (ADR-013 rule 14), at user
  scope because a memory is the account's; the account's own hooks are
  kept (A 2026-09-28).
- `autoMode`, from `policies/auto-mode.json` — what the auto-mode
  classifier is told about the fleet. The classifier reads it from user
  and managed settings only, never from a project's `.claude/`. The
  environment is the pinned harness's own list (`claude auto-mode
  defaults`) with each slot the policy names replaced in place; the
  allow and block lists are the built-in ones plus the policy's. And
  `skillOverrides` `auto-mode-setup` `"off"`: a login's own setup wizard
  sees one project's transcripts and would write that project's picture
  over the fleet's (A 2026-10-01).
- `permissions.deny` `RemoteTrigger` and `permissions.ask` `Artifact`
  — the two tools that reach outside the host on their own: a cloud
  agent runs as no Linux login, and a page published to claude.ai is
  published, so it waits for the person at the keyboard (A 2026-12-07).
- `permissions.additionalDirectories`, the real path of each of
  `~/projects`, `~/drain-wc` and the launcher's scratch root that exists
  when the writer runs, added beside the account's own, so that a
  session that moves to a job worktree, a drain checkout or its scratch
  is not asked for folder access (A 2026-12-09). On 2.1.332 a listed
  directory is a working directory, and a running session takes the key
  when the writer rewrites the file, without a relaunch; what a missing
  entry does is not read back, so the writer lists only what exists
  (A 2026-12-09).
- `enabledMcpjsonServers` and `disabledMcpjsonServers`, written by the
  launcher at each launch, never by the bootstrap: only the launch knows
  the role. Every server named in a registered project's `.mcp.json` is
  in one of the two lists, enabled when that project's taxonomy names it
  for the bound role (`roles[].mcp_servers`) and disabled otherwise, so
  no session asks the person at the keyboard (A 2027-01-02).

The harness's system prompt is kept verbatim as
`runtime/claude-code/harness/en.md`, the source a locale translates.

## 3. Alternatives Considered

- **The workspace `.claude/settings.json`.** Rejected: a session starts
  inside its clone and the workspace settings never reach it.
- **Carry the keys through the launcher's `--settings`.** Rejected:
  `--settings` is the broker's provider fence.
- **`autoUpdates: false`.** Not the switch on a protected native install
  (above); `DISABLE_UPDATES` would also stop the upgrade's own install.
- **The deprecated `includeCoAuthoredBy`.** Replaced by `attribution`.

## 4. Rationale

The fabric outlives any build of its harness only if what it relies on is
written down with the build it was true of, and re-measured when the build
moves. User-scope keys written on every bootstrap make the wanted
behaviour a property of the account, not of where a session was started.

## 5. Binding Rules

1. A harness behaviour a fabric rule depends on is recorded as a live
   check naming the build and date; a later build is expected to be
   re-read, not assumed.
2. `user-settings.py` writes exactly the fabric's keys, keeps every other
   key as read, prints one line (`+` written, `=` current, `!` refused),
   and refuses any unknown `-` argument rather than take it for the path.
3. Attribution stays off by `attribution` in user scope, and
   `policies/ban_generated_by_attribution.sh` stays at `commit-msg`, in CI
   and in the suite: the switch reaches an account only through a pull and
   a bootstrap, and a stale account still receives the old reminder.
4. Background auto-update is off on every account
   (`env.DISABLE_AUTOUPDATER`); the version moves only by a reviewed
   change to `runtime/claude-code/harness.json` and `fabric-ctl … upgrade
   claude`.
5. `runtime/claude-code/harness/en.md` is the captured text as sent,
   slips included (a sentence glued to the next, as in "publish
   again.When"), with the memory
   directory as `{memory_dir}`. Refreshing it is a live-check duty on a
   new build; a translation that lags by digest is served and named by
   lint, never a launch failure. The launcher stamps
   `AGENT_FABRIC_LAUNCH_CLAUDE_VERSION` so a build past the capture is
   visible, never a gate.
6. A `-p` probe that disallows tools passes its prompt on stdin:
   `--disallowedTools` is variadic and eats a following positional.
7. The auto-mode classifier's picture of the fleet is
   `policies/auto-mode.json`, the same on every account: a fact true of
   every agent on every host, never one project's. A login does not keep
   its own; the setup wizard stays off, and `user-settings.py` puts back
   an `autoMode` edited by hand. When the harness's defaults cannot be
   read, an existing `autoMode` is kept and the run says so (A 2026-10-01).
8. Where a harness tool's description disagrees with the fabric's text,
   the fabric's text is in force, and `CLAUDE.md`'s Claude Code section
   names each such case (A 2026-12-07): `git.md` over the Bash tool's
   commit default, delegation as the default over the Agent tool's
   caution, GZCoord over `SendMessage` to another session, and only the
   review class's report as the review gate, never the `advisor` tool or
   the harness's own review skill. The tool descriptions are read on
   each new build, as the harness prompt is (rule 5).
9. A project's `.mcp.json` servers are settled per role at user scope,
   never in a checkout (A 2027-01-02). On 2.1.332 a checkout's
   `.claude/settings.local.json` reaches its linked worktrees only when
   the folder is trusted, and never reaches a clone. User scope reaches
   all three. A server in neither list still asks, and
   `enableAllProjectMcpServers: false` does not deny it. So the launcher
   sorts every server it can see into one of the two lists, and a server
   added to a `.mcp.json` after a launch asks until the next launch.
   Enabling by name approves whatever command the project later puts
   under that name: such a change is the project's reviewed change to
   `.mcp.json`, and ADR-043's rule that code an MCP server runs passes
   the fleet's guards still holds.

## 6. Consequences

- A `--system-prompt-file` replacement drops the harness text and the
  per-machine Memory section only; tool schemas, listings, CLAUDE.md and
  the reminders stay — which is why the Memory section is in `en.md`.
- Every account's behaviour depends on its last bootstrap; distribution
  after a merge is therefore a duty (ADR-009).

## 7. Future Evolution

The harness text and reminders change with each build; the next capture
is due on a build past `en.md`'s `build`. A read-back on a later build
should expect either attribution outcome of 2.1.276/2.1.277.

## 8. Decision Status

Accepted and in force for every key: attribution, thinking, verbose,
the auto-updater, the allow rules and auto mode.

## References

- `runtime/claude-code/user-settings.py` (docstring: each key and why),
  `runtime/claude-code/bootstrap.sh`, `runtime/claude-code/harness.json`.
- `runtime/claude-code/harness/README.md`, `runtime/claude-code/harness/en.md`,
  ADR-027 (the prompt in the locale).
- `policies/ban_generated_by_attribution.sh`.
- The live checks in Evidence. ADR-002 (the launch prompt the harness text
  precedes).

## Amendments

The body above reads current; each change's full note is in [history/ADR-008-amendments.md](history/ADR-008-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-09-28 | The terminal keeps its scrollback | §2: `tui` "default" joins the display keys the settings writer pins |
| 2026-09-28 | The settings writer adds the memory-write check | §2: a user-scope PostToolUse hook for ADR-013 rule 14 |
| 2026-10-01 | The fleet's auto-mode picture is written centrally | §2 the keys and §5 rule 7: `autoMode` from policies/auto-mode.json, the setup wizard off |
| 2026-11-07 | Rule 5's example slip follows the 2.1.311 capture | §5 rule 5 |
| 2026-12-07 | The fabric's text wins over a tool description; two outward tools fenced | §2: `RemoteTrigger` denied, `Artifact` asked; §5 rule 8 |
| 2026-12-09 | A session's job directories are working directories | §2: `permissions.additionalDirectories` |
| 2026-12-09 | The job directories' lift is read back | §2: `permissions.additionalDirectories` read back, hot-reloaded |
| 2027-01-02 | A project's `.mcp.json` servers are settled per role at launch | §2: `enabledMcpjsonServers`/`disabledMcpjsonServers`; §5 rule 9 |
