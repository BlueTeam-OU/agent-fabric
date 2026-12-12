# ADR-006 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-28 — The session's level is judged like a class's

`routing.py check()` judged every class's level against its model but
never the session's: `session_effort()` clamped it at launch and nothing
refused a session level its model would lose (PE1 of the #40 review,
still open at the coordinator's 2026-09-28 queue audit). Measured before
the change: the session asks for `medium`; Opus 5.5 applies it, and
DeepSeek V4 Pro serves `high` by its own mapping — neither is a finding
under the class rule, so the check adds none today. `xhigh` on the
broker would be served `high` and `none` on Opus 5.5 raised to `low`;
both are now refused until written down.

### Amendment 2026-11-10 — `CLAUDE_CODE_SUBAGENT_EFFORT` is refused like `CLAUDE_CODE_EFFORT_LEVEL`

The pin's move to Claude Code 2.1.322 (ADR-043, A 2026-11-10) brings a variable that 2.1.311 does not read; the changelog embedded in the 2.1.322 binary lists it under 2.1.316. Read in the 2.1.322 binary, `CLAUDE_CODE_SUBAGENT_EFFORT` sets the level of a subagent whose definition names no effort, instead of the session's. It is skipped for a definition that has one. Every class file the fabric writes has one, unless the class's model has no effort capability (rule 4), so the variable reaches the harness types (`Explore`, `Plan`, `general-purpose`), the language-culture logins' `locale-worker`, whose file names no effort by design, and any class on a model with no effort line. A launch's environment reaches every subagent, so one value there would move all of them off the session's routed level, with nothing in routing saying so. It is refused in any value, as `CLAUDE_CODE_EFFORT_LEVEL` is, `inherit` and empty included: a value that changes nothing today is still a channel routing does not see. The live read-back is `docs/live-checks/2026-11-10-claude-code-2-1-322-readback.md`. The launcher's refusal is python-dev's code (REQUEST `01a1c63c`). The committed-settings guard's `env` names are the coordinator's, and moved in the same change.

### Amendment 2026-11-12 — plan and review ask high on plain claude

The owner, 2026-11-12, with ADR-005's amendment of the same day: `code-plan` moves to Fable 5.2, whose effort guidance starts it at `high`, where most of its gain is, for complex reasoning, difficult coding problems and agentic tasks, and the review class, which stays Opus 5.5, moves to `high` for the same kind of work. The level is held in `routing/effort.json` `providers.anthropic.classes`, not in `classes`: it is the choice for those two Anthropic models, and the broker already serves both classes at `high` (DeepSeek and GLM have no medium) and Codex's review is chosen `high`, so `classes` would change nothing there but the nominal ask. Sessions stay at `medium`. The read-back of both dispatches at `high` is pending (docs/live-checks/2026-11-12-fable-5-2-code-plan.md).

### Amendment 2026-12-12 — A profile layer may name the session's level

The owner, 2026-12-12: the legal-expert role's session runs on Fable 5.2 at high (ADR-005, A 2026-12-12). The session's level was fleet-wide: `routing/effort.json` `session`, and `session_effort()` took no role or agent into account, so a role layer could move its session's model and never its level. A profile layer's `providers.<p>.effort` now takes `session` beside the classes, merged nearest layer first as a session model is, and `session_effort()` reads it ahead of the file's value. A class's level stays in `routing/effort.json`, and a layer's class level is fitted to its model as before. A layer's session level is a decision for one model, so it is judged as a `chosen` level is: `routing.py check` fails unless the layer's session model takes it exactly, and there is no acknowledgement to write. The alternative, a `roles` table in `routing/effort.json`, was rejected: it would split a role's session between two files, the model in the operator's `profiles.json` and the level in the engine's `effort.json`, and an agent's local layer could not name one. The local layer can now (`model-profile.local.json`), as it can a class's level. The launch reaches the level as `--effort` (rule 5) with no change there. The read-back of each holder's next launch is pending (`docs/live-checks/`).
