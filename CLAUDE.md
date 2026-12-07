@AGENTS.md

## Claude Code

What follows holds only in a Claude Code session; everything above is
the same in any harness (ADR-054).

- **Memory.** Durable new knowledge goes to your own Claude memory, one
  fact per file, with a `roles_class` in its `metadata:` block; only a
  file that opts in is drained.
- **Subagents** name a capability class in `subagent_type` — the five
  are `code-low`, `code-medium`, `code-high`, `code-plan` and the review
  class `code-review` — and in `model` the harness tier alias that class
  rides (`runtime/claude-code/aliases.json`): `code-low` `haiku`,
  `code-medium` `sonnet`, `code-high` `opus`, `code-plan` and
  `code-review` `fable`; never a vendor model. What a class resolves to
  is `routing/`, decided at launch. The dispatch guard refuses a class
  dispatch whose `model` is not its alias (unset included), a review on
  anything but `fable`, and a writing dispatch without worktree
  isolation; `code-plan` asks, `code-high` does not.
  The read-only harness types (`Explore`, `Plan`, `claude-code-guide`)
  name a model and no isolation. `locale-worker` exists on the
  language-culture logins only. A `fork` sets `isolation: "worktree"`
  or is denied: it has every tool, rides the session's model, and
  unisolated it writes in your clone.
- **How much a class thinks is routed too** (`routing/effort.json`),
  written into each class's agent file at launch. Never set it per
  dispatch, and never through `CLAUDE_CODE_EFFORT_LEVEL`, which the
  launcher refuses (ADR-006).
- **Where a harness tool's description disagrees, the fabric's text
  wins** (ADR-008 rule 8). The Bash tool's "commit only when the user
  asks" gives way to the repository's `git.md`, which arrives as
  session-start context (`fabric-git-rules`); the Agent tool's "when in
  doubt, don't spawn" to delegation as the default (ADR-005 rule 11).
- **The review gate is the review class's report only**, posted with
  `fabric-pr post-review`. The `advisor` tool sends your whole transcript
  to a model routing did not choose, and is not blind; the harness's
  `code-review` skill and `ReportFindings` are your own session's read.
  Neither is ever a review a PR counts.
- **Outward tools.** `Artifact` publishes to claude.ai: only a page the
  owner asked for in this session, and the settings ask first.
  `RemoteTrigger` starts cloud agents, which are no Linux login: denied.
  `SendMessage` is for your own subagents; another agent, on this host
  or not, is reached over GZCoord, never through `ListAgents` and
  `SendMessage`.
- **Two copies of these files in an agent-fabric job copy.** This file
  and `AGENTS.md` load twice: the control plane's, through
  `projects/CLAUDE.md`, and the job copy's own. The control plane's is
  in force for the session; the job copy's is the text your branch
  edits.
