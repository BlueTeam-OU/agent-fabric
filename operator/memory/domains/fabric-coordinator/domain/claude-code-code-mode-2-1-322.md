---
role: "fabric-coordinator"
class: domain
topic: "claude-code-code-mode-2-1-322"
description: "Code Mode (REPL tool, scripts calling tools) on 2.1.332: CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1 alone changes nothing headless; gated by opt-in + server experiment + model; in auto mode it refuses code after a PreToolUse hook changed a…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 49e78ca189bb0eb6
  - 80a8980569349c99
---

## Code Mode (REPL tool, scripts calling tools) on 2.1.332: CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1 alone changes nothing headless; gated by opt-in + server experiment + model; in auto mode it refuses code after a PreToolUse hook changed a call, which three fabric guards do

**2.1.332, 2026-12-07 (j1268 session, owner asked "is Code Mode useful for us?").**

Measured: headless `claude -p --output-format stream-json --max-turns 1`, with the login's synced
setup token in env, from a scratch cwd. On opus the variable set or unset gave the same 35 tools,
and the "on" request was fully cached on the "off" one (cache_creation 0, cache_read 22,901), so the
prompt was byte-identical. On haiku it was the same 35 tools; one run showed 31 because
fabric-memory was still `pending` at init (an MCP start race, not Code Mode). The 2.1.322 result
(WebFetch gone, ~3k fewer tokens, 2026-11-16) no longer holds.

Read from the bundle (not observed running): Code Mode is a `REPL` tool running JavaScript that
calls the other tools with `await`. It is gated by an opt-in (`CODE_MODE_OPT_IN_GATE`,
`confirmHeadlessCodeModeOptIn`, an interactive opt-in dialog), a server experiment
(`isCodeModeExperimentEnabled`, `isCodeModeOffByCloudGroup`), the model (`isAcceptedModel`), sandbox
host lists and an engine check (pinned Bun). It can hide tools so they are reachable only from a
script (`isCodeModeOnly`, `codeModeHidesToolNamesFromApi`), can turn MCP servers off
(`isOffInCodeMode`; which ones was not found), and a script can outlive its turn.

The blocker for the fleet, verbatim from the bundle: "In Code Mode, auto mode doesn't run code after
a hook changed its call from what you wrote." Three fabric hooks return `updatedInput`:
`tools/fabric/guards/dispatch_guard.py` (every review dispatch, since it strips `model`),
`runtime/claude-code/hooks/subagent-clone-guard.py` and `review-bash-guard.py`. The fleet runs in
auto mode, so under Code Mode those calls would not run, and the harness tells the model to ask the
user to turn the hook off.

How to apply: not a fleet default, and not a launcher env change. A trial needs the opt-in mechanism
understood first, and the three guards would have to deny instead of rewriting. Whether REPL-made
tool calls fire PreToolUse under their own tool names is not verified. The fabric's "compute, then
read" rule already asks for script-first work through Bash. Related: [[harness-pin-2-1-322-latest]].

*References: harness-pin-2-1-322-latest*

*Observed 2026-12-07 (fabric-coordinator)*
