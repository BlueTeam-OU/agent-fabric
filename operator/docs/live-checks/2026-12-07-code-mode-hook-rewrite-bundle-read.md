# 2026-12-07: does Code Mode refuse the calls the fleet's guards rewrite? (2.1.332, read from the binary)

**Why.** Three fleet guards answer a `PreToolUse` call with `updatedInput` instead of a decision alone. `tools/fabric/guards/dispatch_guard.py` drops `model` from every review dispatch under a fabric launch. `runtime/claude-code/hooks/subagent-clone-guard.py` passes on the answer of `review-bash-guard.py`, which wraps an unisolated subagent's Bash command in `env -i` with `CLEAN_ENV`. Claude Code 2.1.332 carries an experimental Code Mode: a `REPL` tool whose JavaScript calls the other tools. Its auto-mode refusal reads: "In Code Mode, auto mode doesn't run code after a hook changed its call from what you wrote. This also applies when a hook changed an earlier tool call in the same response." The question was whether the fleet would have to change those guards from rewriting to denying before any Code Mode trial (job j1332).

**How.** Read, not run. `strings -n 8` of `~/.local/share/claude/versions/2.1.332` was traced by offsets with short Python slices, by this session and by a read-only subagent; short names were resolved through the main chunk's imports. Nothing below was observed in a running session. Each point is marked traced (followed in code) or inferred (from names or messages only).

**What the binary says:**

| point | finding | how known |
|---|---|---|
| C1 | The refusal fires only on the `REPL` call itself (`wo = "REPL"`), and only while Code Mode is accepted (`vC()`). | traced |
| C2 | Its first condition, `inputChangedByHook`, is computed per call from that call's own input: a mod or managed rewrite before the hook stage, or its own `PreToolUse` answer. Nothing carries it from an earlier call. | traced |
| C3 | Its second condition, `serverClassifierInputRewritten`, is the cross-call one: a hook rewrote an earlier call in the same response, the response carries server-classifier results, and the `REPL` call got a not-flagged server verdict. The text then lets the model resend the code alone in a response. | traced |
| C4 | Calls a script makes fire `PreToolUse` under their own tool name (`Bash`, not `REPL`). A hook deny of one is a deny. | traced |
| C5 | An inner call's `updatedInput` is applied, and no refusal for it was found; it rides the script's verdict. | inferred |
| C6 | In the arbiter auto mode a script may not call `Agent` or `SendMessage` at all, hooks or not. | traced |
| C7 | Without Code Mode, a hook rewrite already costs the call (and later calls in the same response) the server classifier's precomputed verdict, and a rewritten call loses the safer-input alternative offered for a dangerous removal. | traced |
| C8 | A headless session turns Code Mode on only with `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1` in the `env` block of `--settings` (a shell variable alone is refused), on opus or sonnet 5.5 or later or fable 5.2 or later, without a gateway, API-key helper or auth-token credential, unless the server flag `tengu_rustling_blossom` (default on) turns it off. | traced, the flag's source inferred |

**What it decides.** None of the three guards matches `REPL`, so C1 and C2 never fire from them. A review dispatch never comes from a script (C6), and the clone guards still see every Bash call a script makes (C4). Only C3 can reach a fleet session, and then as one refused call that may be sent again. The guards keep rewriting: a deny cannot do what `review-bash-guard.py` does (strip an unisolated subagent's environment), and replacing the dispatch guard's rewrite with "omit `model`" would reverse the review-model rule every text states. Code Mode is not adopted (ADR-043 A 2026-12-07); the old note that the guards' calls "would not run" under it overstated the scope.

**Not verified.** C5, and everything about a running session: no Code Mode session was started. A proposal to adopt Code Mode reads C3 to C5 back live first, under `--settings`, with the fleet's managed file in force.
