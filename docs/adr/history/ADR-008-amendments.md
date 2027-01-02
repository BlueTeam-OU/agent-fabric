# ADR-008 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-28 — The terminal keeps its scrollback

The owner asked why the coordinator's terminal had a working scrollbar
and the other agents' did not, then: "yes, include it".

The coordinator's `~/.claude/settings.json` carried `"tui": "default"`,
written by the `/tui default` command in its own session; no other
account had the key, so their harness used its full-screen renderer on
the terminal's alternate screen, which leaves the terminal nothing to
scroll back through. The settings writer now pins `tui` "default"
beside `showThinkingSummaries` and `verbose`, for the same reason: the
person operating the fleet reads a session from its terminal. It
reaches each account at its next bootstrap and each session at its next
launch.

### Amendment 2026-09-28 — The settings writer adds the memory-write check

The settings writer gains one hook entry, for ADR-013 rule 14's
write-time memory check: a PostToolUse `Write|Edit` hook at the
account's checkout path, identified by its script name so a moved
checkout is rewritten rather than duplicated, and every other hook the
account has kept. A hook added to user settings reaches running sessions
at the next upgrade, as a display key did the same day; a hook is
additive and changes nothing on screen.

### Amendment 2026-10-01 — The fleet's auto-mode picture is written centrally

The owner asked for auto mode's setup to be done centrally, for every
agent, after the architect-cto login's own /auto-mode-setup proposed a
configuration. That proposal had read one project's transcripts. It
called the trusted repository private, so confidential material was
"fine to push", on a login that also pushes to agent-fabric, which is
public; and its Host containment entry came out six times over.

The harness's documentation settled where a fleet configuration goes:
the classifier reads `autoMode` from user and managed settings, never
from a project's settings. Managed settings would need root on every
host, and `/etc` does not persist in a Qubes AppVM; user scope is where
the fabric already writes its keys. Read back with `claude auto-mode
config` (2.1.282) from a scratch configuration: 21 environment entries,
the built-in 17 allow rules, 70 soft blocks plus the fleet's one, and 1
hard block plus the fleet's one.

### Amendment 2026-11-07 — Rule 5's example slip follows the 2.1.311 capture

`runtime/claude-code/harness/en.md` was re-captured on Claude Code 2.1.311 (`docs/live-checks/2026-11-07-claude-code-harness-prompt.md`, j579). The glued sentence rule 5 cited, 2.1.274's "clickable.Write", is no longer in the text; the build's glued sentence is now "publish again.Write". Rule 5 names that one, without a build, so the example holds as long as the capture does; the rule itself is unchanged.

### Amendment 2026-12-07 — The fabric's text wins over a tool description; two outward tools fenced

The fabric replaces the harness's system prompt, not its tool
descriptions, and nothing had read those. On 2026-12-07 the owner asked
where Claude Code 2.1.332's tool descriptions and the fabric disagree
(`docs/live-checks/2026-12-07-claude-code-2-1-332-tool-descriptions.md`)
and said "go on" to the fixes (j1331). The Bash tool says to commit only
when the user asks, where `git.md` says to commit after each logical
unit, and `git.md` arrives as hook context, outside the `CLAUDE.md`
override line; the Agent tool counsels against spawning, where ADR-005
rule 11 makes delegation the default; the `advisor` tool forwards the
whole transcript to a model routing did not choose; `ListAgents` and
`SendMessage` reach other local sessions beside GZCoord. Rule 8 says the
fabric's text is in force, and `CLAUDE.md` names each case where a
session reads it.

Two tools reach outside the host by themselves, and the settings writer
now fences them: `RemoteTrigger`, denied, since a cloud agent runs as no
Linux login (the invariant); `Artifact`, asked, since its description
tells the model to publish without being asked, and an ask rule still
holds in auto mode. `SendMessage` is not denied: a session resumes its
own subagents with it. Its limit stays prose. An account takes the two
rules at its next `upgrade fabric`.

### Amendment 2026-12-09 — A session's job directories are working directories

The owner (2026-12-08, j154): a session that moves to a job worktree
outside the directory it was launched in is asked for folder access.
A session's working directories are its launch directory, `--add-dir`
and `permissions.additionalDirectories`. The fabric moves sessions into
`~/projects/<repo>-j<n>-…` worktrees (`fabric-jobs switch`) and scratch
under `~/agent-fabric-tmp`; `~/drain-wc` is where the owner had the
2026-12-07 drain's checkouts made, a convention no tool creates.
The settings writer now lists each of those that exists, as its real
path: Claude Code 2.1.332 follows no link at a listed directory. Neither
that a listed directory lifts the prompt nor what the harness does with
a missing one was read back
(`docs/live-checks/2026-12-09-additional-directories.md`). The writer
only adds: the account's own entries are kept, and an entry the fabric
stops wanting stays until removed by hand; a value that is not a list
of paths is refused, never replaced. An account takes the key at
its next `upgrade fabric`, and a session at its next launch.

### Amendment 2026-12-09 — The job directories' lift is read back

The amendment before this one shipped the key unread: a session could
not write its own permissions, and `claude -p` had no credential. Its
read-back came from the account's own `upgrade fabric` after #837
merged (j160), on Claude Code 2.1.332. When the bootstrap reran the
settings writer, the running session reported "Additional working
directories added" for all three entries, with no relaunch. Before the
key, `cd ~/drain-wc` had been reset to the launch directory; after it,
the `cd` carried to the next call. The next session launched on the
account started with the three as working directories, and the same
`cd` carried again. So the settings file is hot-reloaded for this key,
and "a session at its next launch" understated it: a running session
takes it at once. What the harness does with a missing entry is still
not read back, so the writer keeps listing only the directories that
exist (`docs/live-checks/2026-12-09-additional-directories.md`).

### Amendment 2027-01-02 — A project's `.mcp.json` servers are settled per role at launch

gzapp commits a `.mcp.json` with four servers (job j179). The owner's
approval of them sat in the main checkout's gitignored
`.claude/settings.local.json`, so each `~/drain-wc` clone, and each
account whose checkout lacked that file, asked again. Read back on Claude
Code 2.1.332 with `claude mcp list` in a scratch configuration directory,
over a main checkout, a linked worktree and a clone (the live check
`2027-01-02-mcpjson-approval-scopes.md`). With nothing set, every server
was Pending approval. The checkout's local file approved nothing while the
folder was untrusted. Once trusted, it reached the checkout and its
worktree, never the clone. User-scope `enabledMcpjsonServers` approved, and
`disabledMcpjsonServers` hid, in all three, trusted or not. A server in
neither list stayed Pending, with or without
`enableAllProjectMcpServers: false`. The `--settings` launch flag and the
interactive dialog were not read back (`mcp list` takes no `--settings`).
Which servers a role needs is the project's, named in its taxonomy; the
fabric coordinator needs none of gzapp's. The launcher writes the two keys,
since the bootstrap runs before any role is bound. A name enabled for a
role in one project is enabled wherever that name appears, because user
scope is not per project; the union is what the launcher writes.
