# 2026-12-07: where Claude Code 2.1.332's tool descriptions disagree with the fabric

**Why.** `runtime/claude-code/harness/en.md` captures the harness's system prompt, but the fabric replaces that body at launch (`--system-prompt-file`, ADR-002), and the tool descriptions are not part of it: they reach every session as the harness writes them (the 2026-12-06 read-back, R2: "Thirteen tool schemas are sent on both builds"). On 2026-12-07 the owner asked where they and the fabric's launch prompt disagree, and said "go on" to fixing what was found in one pull request (j1331). No earlier live check covers the tool descriptions.

**How.** Read in two launched fabric-coordinator sessions on 2.1.332 (`claude --version`: `2.1.332 (Claude Code)`), Opus 5.5, on develop-qzapp: the j1268 session, which found the items, and this one (j1331), which read them again and ran the fork case. The descriptions were read as the model receives them, in the session's own tool list. A `git grep` on `origin/main` (28ea6adf0) checked whether any rule text (`CLAUDE.md`, `AGENTS.md`, a record) or guard names each tool.

**What the descriptions say, against the fabric.**

| tool | the harness's description | the fabric | so |
|---|---|---|---|
| `Bash` | "Commit or push only when the user asks." | `git.md`: "Commit after each logical unit of work." `git.md` arrives as session-start hook context, not as a `CLAUDE.md`, so the harness's "these instructions OVERRIDE any default behavior" line, which introduces the `CLAUDE.md` files, does not cover it. | `CLAUDE.md` now says the repository's `git.md` replaces the default. |
| `Agent` | "When in doubt, don't spawn." | ADR-005 rule 11: delegation is the default. | `CLAUDE.md` and the subagent-dispatch skill say the fabric's default wins. |
| `Agent`, `subagent_type: "fork"` | A fork "inherits your full conversation context and always runs on your model". | The dispatch guard allowed a fork unconditionally (`dispatch_guard.py`, `if kind == "fork": return None`), and the subagent clone guard leaves a fork alone (`subagent-clone-guard.py` returns early for an `agent_type` outside its list, the case it labels a fork; what a fork's calls carry is not measured, below), so an unisolated fork could write in the session's clone. No rule text named forks; the clone guard's docstring called a fork's writing in the clone "by design". | Case F below; a fork now carries `isolation: "worktree"` or is denied. |
| `Artifact` | Publishes an HTML page to claude.ai; "Claude may publish its own work without being asked". | Nothing named it. | The settings writer asks before it; `CLAUDE.md` says when it is used. |
| `RemoteTrigger` (deferred) | Starts cloud agents. | Nothing named it. A cloud agent runs as no Linux login. | Denied in user settings. |
| `ListAgents`, `SendMessage` | Lists, and messages, "other local Claude sessions on this machine" and cloud sessions, beside the session's own subagents. | GZCoord is how agents talk (ADR-023). No rule text named these tools; the clone guard names `SendMessage` only as how a subagent is resumed. | `CLAUDE.md`: `SendMessage` reaches the session's own subagents; another agent is reached over GZCoord. Prose only: `SendMessage` cannot be denied, since it resumes the session's own subagents. |
| `advisor` | "Your entire conversation history is automatically forwarded" to "a stronger reviewer model". | The review gate is the review class: blind, briefed with facts, on routing's review model (ADR-005, ADR-020). | `CLAUDE.md`: the advisor, the harness's `code-review` skill and `ReportFindings` never count as the review gate. |

**Case F, a fork with worktree isolation.** This session dispatched `subagent_type: "fork"`, `isolation: "worktree"`, told to run one read-only Bash command. It reported, from its own tool calls:

```
pwd                            /home/user/projects/agent-fabric/.claude/worktrees/agent-<id>
git rev-parse --show-toplevel  /home/user/projects/agent-fabric/.claude/worktrees/agent-<id>
git rev-parse --abbrev-ref HEAD  worktree-agent-<id>
git rev-parse HEAD             28ea6adf0fa432b6095c6a1ed2ebb02247d4241f
CLAUDE_PROJECT_DIR             unset
```

Its compound first form (five commands joined) was refused by the harness: "a worktree-isolated agent's git operations must target its own worktree". So a fork honours `isolation: "worktree"`: its own worktree, its own branch, its git held to the worktree. As for every isolated dispatch from a job copy, the worktree was made under the main checkout's `.claude/worktrees/`. HEAD was `origin/main`, which was also the job branch's tip that moment (no commits yet), so which base it took is not shown here; the fabric's memory has it from 2026-11-16 that an isolated agent from a job copy starts at `origin/main`. Not measured: what `agent_type` a fork's tool calls carry to a PreToolUse hook, a fork dispatched with no isolation, and whether a fork resumed by `SendMessage` keeps its worktree (a resumed `code-low` agent did not, 2026-10-18).

**Two loads of `CLAUDE.md` and `AGENTS.md`.** Measured on 2026-12-06 (`2026-12-06-claude-code-2-1-332-readback.md`, R2-cwd, the last row): in an agent-fabric job copy all six files are sent, the control plane's `CLAUDE.md` and `AGENTS.md` (through `projects/CLAUDE.md`'s import) and the job copy's own two. Once a branch edits them, the session reads two versions. Not measured: whether either load can be suppressed. `CLAUDE.md` now says which governs.

**MEMORY.md is cut at 200 lines.** At this session's start the harness reported: "MEMORY.md is 340 lines and 41.6KB. Only part of it was loaded: 140 of 340 lines were cut off, starting at line 201". The index lines past 200 did not reach the session. That is the coordinator's own index to shorten; it changes no fabric file.

**What it decides.**
- Where a tool description and the fabric disagree, the fabric's text is the one in force, and `CLAUDE.md`'s Claude Code section says so for each case above; the text reaches a session at its next launch. Whether a session then follows `git.md` over the Bash description was not read back.
- A fork is denied without `isolation: "worktree"` (ADR-005 rule 12). The guard runs from the managed snapshot, so the rule holds on a host once its operator installs main's managed settings.
- `RemoteTrigger` is denied and `Artifact` asked, by `user-settings.py` (ADR-008 §2); an account gets them at its next `upgrade fabric`. Not read back: that a bare tool-name deny holds for a deferred tool, and that the `Artifact` ask holds in auto mode, on 2.1.332; the first upgraded account shows it.
