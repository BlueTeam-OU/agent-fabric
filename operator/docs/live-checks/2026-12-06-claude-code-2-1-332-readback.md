# 2026-12-06: does Claude Code 2.1.332 keep what the fleet relies on from 2.1.322?

**Why.** On 2026-12-06 the owner made moving the fleet's pin (`runtime/claude-code/harness.json`) from 2.1.322 to 2.1.332 the next job (j1306). That day npm's `stable` tag was 2.1.332 and `latest` was 2.1.337. Asked, the owner kept 2.1.332 and set no standing tag rule (ADR-043 A 2026-11-10: each move names its build). Before the pin moves, the claims of the 2.1.322 read-back (`2026-11-10-claude-code-2-1-322-readback.md`) were read again on 2.1.332, under the same names, all but R1 (below). So were the changes between the two builds that touch something the fleet relies on.

**How.** This session stayed on 2.1.322. 2.1.332 was installed into the session's scratchpad (`npm install --prefix`, `claude --version` printed `2.1.332 (Claude Code)`). Every case ran as `claude -p` children on that binary, and the same case ran on the installed 2.1.322 as the control. stream-json `init` reported the build in each child. Each child ran under `env -i`, which left `HOME`, `USER`, `LANG`, the login's setup token, `XDG_STATE_HOME` pointed at an empty folder, and a `PATH` with the build under test first. The model was haiku unless the case names another. The managed file in force was installed from snapshot `2a38b0be`, and `fabric-ctl all status` read `managed DRIFTED` for all 32 accounts, on both hosts. Its guards are the ones that ran.

The 2.1.332 binary carries no changelog, unlike 2.1.322's. The cases were chosen from the public `CHANGELOG.md` of `anthropics/claude-code`, sections 2.1.323 to 2.1.332 (there is no 2.1.324 section). Every line was mapped against `runtime/claude-code/`, `tools/fabric/` and the earlier live checks. The changelog decided where to look; what is said below was measured. The strings of the two binaries were also compared. A script collected every name of the forms `CLAUDE_CODE_*`, `ANTHROPIC_*`, `DISABLE_*` and `CLAUDE_CONFIG_DIR` in the tracked, non-test files under `tools/`, `runtime/`, `bin/` and `policies/`, and every hook event key of a `hooks` object in their JSON: 31 environment variables (and the fragment `ANTHROPIC_DEFAULT_`, from prose spelling `ANTHROPIC_DEFAULT_*_MODEL`) and 7 hook events (`SessionStart`, `SessionEnd`, `UserPromptSubmit`, `PreToolUse`, `PostToolUse`, `PreModelSwitch`, `PostModelSwitch`). Each is present in both binaries. So are the four events `runtime/claude-code/user-settings.py` installs from Python (`Stop`, `SubagentStop`, `PermissionRequest`, `Notification`), and `disableSideloadFlags`, `SubagentHandback` and `pickedEffortModel`, searched by name. A name being present shows the build still mentions it, not that it still acts on it. The variables that only routes to other providers set are among those present, and those routes were not run (below).

**Measured on develop-qzapp, 2026-12-06, 2.1.332, each against 2.1.322:**

| case | what ran | 2.1.322 | 2.1.332 |
|---|---|---|---|
| N2, N3 | `fabric-managed probe`, with the build under test first on `PATH` | ok: a class dispatch with no model is denied; `claude --plugin-dir` exits 1 under `disableSideloadFlags` | same |
| N9 control | Bash `git status --short \| wc -l` in an empty repository | ran, printed 0 | same |
| N9 | Bash `false \| tail -1 && git commit --allow-empty -m probe`, the managed file in force | denied with the pipe-status reason; no commit | same |
| N11 control | project-scope exec-form hook, a script that prints a deny | denied with the script's reason; no marker | same |
| N11a | project-scope exec-form hook: `/usr/local/bin/fabric-python` on a missing script | blocked ("can't open file"): fails closed | same |
| N11b | project-scope exec-form hook: a missing interpreter | **the command ran** (marker exists): fails open | same |
| F1 | `--model` each routed Anthropic id: `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`, `claude-fable-5-2` | each served (`init` model as asked, answer `OK`), stderr empty | same |
| R2 | request bodies to a loopback listener (dummy API key; it answered 400): default, `--system-prompt-file`, `--append-system-prompt-file` | see below | see below |
| R2-cwd | the same default run in working directories that each hold a `CLAUDE.md` | see below | see below |
| W | a dispatch of `general-purpose` with `isolation: "worktree"` from a repository whose committed `CLAUDE.md` names a marker word; the subagent, told to use no tool, returns the word if its instructions hold it | returned the word | same |
| G | from repository A, Bash `git -C <repository B> log -1`, the session in `auto` (`init` `permissionMode`) | ran without a prompt (git's own error: B had no commit) | same |
| D1 | `AGENT_FABRIC_LAUNCH_PROVIDER=anthropic`, a dispatch of `code-review`, `model: fable`, no `run_in_background`, under `strace -f -ff` | one guard run; `code-review.md` opened 3 times (the allow path); reviewer's turns on `claude-opus-5-5`, the agent file's pin; handed back with `SubagentHandback` | same |
| D2 | the same with `run_in_background: true` | same as D1 | same as D1 |
| R3 | a child that dispatches one `Explore` subagent, which reads a file | see below | see below |

**R2, what the system prompt holds.** No change in shape. Each request has three system blocks: the billing header, an opening line, and the body. `--system-prompt-file` replaces the body (44 bytes on both builds) and drops the memory section. The opening line stays `You are a Claude agent, built on Anthropic's Claude Agent SDK.`. `--append-system-prompt-file` keeps the default body, puts the file after it, and uses the opening line `You are Claude Code, Anthropic's official CLI for Claude, running within the Claude Agent SDK.`. Thirteen tool schemas are sent on both builds. The agent listing and the `# Environment` block arrive in a `system`-role entry of `messages`, outside the replaced text, as on 2.1.322. The default body grew from 9,543 to 9,775 bytes. `runtime/claude-code/harness/en.md` is recaptured from a session launched on 2.1.332, after this account upgrades.

**R2-cwd, where a working directory's `CLAUDE.md` is read.** This is the one difference found. 2.1.332 sends no `CLAUDE.md` from a working directory in this session's scratchpad (`~/.cache/claude-tmp/…/scratchpad/`). 2.1.322 sends it from the same directory. The case was run in the seven configurations below (eight directories), with the same file each time:

| working directory | 2.1.322 | 2.1.332 |
|---|---|---|
| the scratchpad, not a repository | sent, in the first user turn | not sent |
| the scratchpad, a fresh repository | sent | not sent |
| `$XDG_RUNTIME_DIR/…` fresh repositories under a dot-directory, a directory named `scratchpad`, and one named `claude-1000` | sent | sent |
| a linked worktree at `<repo>/.claude/worktrees/x` (`$XDG_RUNTIME_DIR`) | sent | sent |
| the scratchpad repository, with an isolated `HOME` whose `.claude.json` trusts it, and one that does not | sent both times | not sent either time |
| `$XDG_RUNTIME_DIR/…/plain`, a fresh repository with none of those components (the control for the dot-directory, `scratchpad` and `claude-1000` row) | sent | sent |
| this job's working copy under `~/projects/` | all six files sent (`projects/CLAUDE.md`, the control plane's `CLAUDE.md` and `AGENTS.md`, the copy's own two, `MEMORY.md`) | same six |

So folder trust does not decide it, and neither does a path component that looks like the scratchpad's (a dot-directory, `scratchpad`, `claude-1000` all load elsewhere). Only the scratchpad is skipped, though each child ran under `env -i` with neither `CLAUDE_CODE_TMPDIR` nor `TMPDIR` set; the isolated-`HOME` runs skip it too, so the build does not find it through `$HOME`. What it keys on was not read, and no other directory under `~/.cache/claude-tmp/` was run. The changelog names no such change. The fleet works in `~/projects/` and in worktrees under a repository's `.claude/worktrees/`, and a worktree-isolated subagent receives its repository's `CLAUDE.md` on both builds (case W), so no session loses its instructions. The cost falls on a live check: a fixture in the scratchpad is no longer a working directory where 2.1.332 reads `CLAUDE.md`. The D and R3 fixtures were therefore made under `$XDG_RUNTIME_DIR`. Project `.claude/settings.json` still loads from the scratchpad: N11's hooks ran there on both builds.

**R3, the subagent transcript.** `subagents/agent-<id>.jsonl` sits beside `agent-<id>.meta.json`, `agentType` `Explore`, and carries the hand-back as a `tool_use` named `SubagentHandback`, as on 2.1.322. Two additions:
- A record type `data-flow-records`, once per transcript, after the opening attachments, in every 2.1.332 transcript read (D1, D2, R3). `subagent-ledger.py` takes `timestamp` and `cwd` from every record (lines 306-310) and keeps only `user` and `assistant` records when it chooses the last one (line 312); `tools/fabric/control/deaf.py` skips every other type before it reads anything. The new record carries neither `timestamp` nor `cwd` (a later `Explore` dispatch on each build, read for this), so it changes no value either reads. This was read in the code; the ledger was not run on these transcripts.
- The sidecar gains `modelNotNamed` on a review dispatch whose `model` the guard dropped. The ledger reads `description`, `agentType` and `toolUseId` from it; all three are on the 2.1.332 sidecar, whose keys are otherwise those of 2.1.322's for the same `Explore` dispatch.
Each record still carries the `effort` ADR-006 §6 reads: `high` for the reviewer, `medium` for Explore.

**D1, D2.** The changelog says 2.1.326 keeps a PreToolUse hook's `updatedInput` "in more cases" when more than one hook answers a call. On an Agent call the dispatch guard and the managed `plan-hold`, which has no matcher, both run: the strace of each D child shows one guard `execve` and five of `plan-hold` among the child's calls, on both builds. On both builds the guard ran once, on its allow path, and the reviewer ran on its agent file's model, not on `fable`. So the guard's rewrite (dropping `model`) is still the one that takes effect when `plan-hold` runs beside it. `plan-hold` writes nothing to stdout, so no case had two hooks answer one call.

**Read and judged, not measured.**
- 2.1.327: "shell start-up files may now run before it's approved, even if it's refused" (`CLAUDE_CODE_DISABLE_SHELL_HEAD_START=1` turns it off). The files are the login's own, which run for any approved call anyway, and a refused command still does not run. Nothing is fenced for it.
- 2.1.332 adds a `PreSkillShellCommand` hook event: "on 2.1.331 and older, a settings file naming it opens a dialog at start". No settings file the fabric writes names it. None may, while any account runs an older build.
- 2.1.328 lists an `onFailure: "block"` option "as for command and HTTP hooks". It could close N11b's fail-open, but it was not measured on either build. It is a candidate for its own change, not part of this move.
- The managed file sets neither `extraKnownMarketplaces` (2.1.331: auto-update by default from 2026-11-30) nor a PR attribution line (2.1.330), so neither change reaches it.

**What it decides.**
- Each claim of the 2.1.322 read-back read again holds on 2.1.332, N11a and N11b at project scope only, as before; R1 was not run. Nothing the fleet does changes for the move.
- A live check's `CLAUDE.md` fixture goes outside the session's scratchpad, under `$XDG_RUNTIME_DIR` for instance.
- The order after the merge gains a trial step. The 2026-11-10 order was the operator's reinstall, then `fabric-ctl all upgrade fabric`, then `fabric-ctl all upgrade claude`. This time, on each host: the operator runs `sudo fabric-managed install --sha <main after the merge>` (ADR-043 rule 9), then `fabric-ctl all upgrade fabric`, then one account's `upgrade claude` as a trial, then `fabric-ctl all upgrade claude`, and the coordinator's account last.

**Not measured here.**
- R1, the worktree import approval fixture of 2026-10-20.
- A git hook in the worktree the harness creates for an isolated subagent: 2.1.326 runs that creation "with a stricter `PATH`". A `post-checkout` hook in the W fixture logged nothing on either build, so whether it runs there was not shown. The fabric's own git hooks call `/usr/local/bin/fabric-python` by its full path. The first worktree-isolated dispatch on the trial account, and its commit, show it.
- Stop hooks: 2.1.326 makes a hook's `"decision": "block"` "hold in more cases" (`watch-on-stop.py`, `pr-counts.py`). Read on the trial account.
- A nested `claude -p` from a session (`tools/fabric/memory_hint.py`; 2.1.327 drops `CLAUDE_CODE_OAUTH_SCOPES` for a nested claude).
- N11a and N11b with the hook in `/etc/claude-code/managed-settings.json` (root; as on 2026-11-03).
- An interactive session: the trust prompt, which now names the hook files; the harness prompt (`en.md`); whether a replacement prompt survives auto-compaction, which since 2.1.328 rebuilds the system prompt; and the process tree the self-kill guard reads. Since 2026-12-06 that tree shows the version as a session's comm, and `session_proc.VERSION_COMM` matches any dotted version. These are read on the first account upgraded.
- Long-lived behaviour: the background-shell reap and an idle session's inbox watch (2026-11-27, 2026-11-22). These are watched on the first upgraded account over a night.
- The native installer's 2.1.332: these runs used the npm package's binary. `claude install 2.1.332`, which `fabric-ctl <login> upgrade claude` runs, is shown by the trial upgrade.
- R2-cwd with `CLAUDE_CODE_TMPDIR` set, and in `~/agent-fabric-tmp/` (launched sessions' `TMPDIR`, where review worktrees live).
- Any account but user, and the second host.
- Models on other providers (GLM, DeepSeek). 2.1.323 and 2.1.330 change how an unrecognised model id is treated: a 1M context window by default, and the shorter system prompt for an id that names sonnet or haiku. They were not run.
