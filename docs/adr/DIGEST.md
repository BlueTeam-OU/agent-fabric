# Decision digest — looked up, never read whole

What is true now, one entry per record. Non-normative: where an entry and
its record disagree, the record wins. Look it up, never read it whole:
`fabric-adr lookup <word>…` answers the entries that mention every word,
`fabric-adr lookup` alone this table.

| Looking for | Record |
|---|---|
| what the fabric is for, the pillars | ADR-000 |
| how a decision is recorded, amended, accepted | ADR-001 |
| who an agent is; role binding; the launch prompt | ADR-002 |
| writing per-agent state; binding.json; rename a working copy | ADR-003 |
| adding a role or a project; the order of the commits | ADR-004 |
| which model a class runs on; review-grade; shims; fabric-model | ADR-005 |
| how hard a class thinks; effort levels; CLAUDE_CODE_EFFORT_LEVEL | ADR-006 |
| a safeguard flag; model fallback; "Switched to" | ADR-007 |
| Claude Code settings on every account; attribution; auto-update; the harness prompt | ADR-008 |
| upgrading the fleet; distributing after a merge; fabric commands without approval | ADR-009 |
| hosts and placement; hostexec; provisioning an account; fabric-lease and host memory | ADR-010 |
| fabric-ref; a project's CI red from a fabric push; landing a drain | ADR-011 |
| secrets, keys, tokens; Doppler; reporting a leaked secret | ADR-012 |
| where knowledge lives; memory classes; the drain; INDEX.md; hygiene | ADR-013 |
| a drain stopped by a collision; supersede, keep-both, drop; merge_target; a dead link or a missing section in a slice; deleting a memory the drain applied | ADR-014 |
| what a comment is for; stale comments; the stronger executable form | ADR-015 |
| writing a SKILL.md; dates and PR numbers in skills; skill-creator | ADR-016 |
| live checks; read-back; evidence; a prompt change before pushing | ADR-017 |
| who may commit here; Fabric-Role; the hooks; the locale carve-out; what a guard is | ADR-018 |
| opening, counting and arming a PR; pr-gate; Kind: trailer; Co-authored-by; GitHub settings; direct push to main (arm.json direct) | ADR-019 |
| the blind review; code-review dispatch; post-review; what counts as coverage | ADR-020 |
| scratch a suite leaves; TMPDIR; containers after a test; cleaning caches | ADR-021 |
| the inbox watch at start; auto mode; plan mode holds the inbox; planning in presence | ADR-022 |
| TO-ROLE; who gets a REQUEST; two holders of one role; claiming an assignment | ADR-023 |
| a message is advisory; working on a request together; OWNER-WORD | ADR-024 |
| branches with no PR; what shares my paths; do two branches combine | ADR-025 |
| measuring progress; supervision; verified result (proposed) | ADR-026 |
| the language-culture role; the locale worker; the prompt in the locale; locale search | ADR-027 |
| dictionaries; the i18n standard; the inbox in the reader's language; GZCOORD_DEFAULT_LOCALE_ONLY | ADR-028 |
| the control agent; fabric-ctl; the control channel; what an account reports; the drain over the relay | ADR-029 |
| is an agent online; HELLO and GOODBYE; send exits 4; --force | ADR-030 |
| which Claude account a login runs on; moving logins; setup-token; usage windows | ADR-031 |
| changing the GZCoord protocol; the grammar freeze; GZCOORD/2 | ADR-032 |
| the relay; the human relay; transports; Telegram; the adapter contract | ADR-033 |
| what a failure may take; single points; degraded modes; the scheduled drain | ADR-034 |
| working with another organization; portable trust; what may be shared | ADR-035 |
| cost per verified result; spend; shared resources | ADR-036 |
| your job list; fabric-jobs; the next job and a fresh session | ADR-037 |
| an agent's key and secrets; the store; provision; recovery; backup | ADR-038 |
| the agent id; UUIDv7; renaming a login | ADR-039 |
| a human login; identity kinds; the deck's operator | ADR-044 |
| the engine/operator/client split; roots; publishing the engine | ADR-045 |
| which language a tool is written in; which bash stays (pre-Python list, forwarders) and the allowlist; porting a script; gh.py, git.py | ADR-040 |
| your GZCoord history; the episodic journal; fabric-history | ADR-041 |
| signed store commits; trusted base; trust-base; a refused store | ADR-042 |
| Claude Code mods; managed settings; where the guards live; the fleet's own mods | ADR-043 |
| the operator over ssh; sshd; enter-ssh; host keys; known_hosts; fabric-ssh-hosts | ADR-048 |
| a stale slice; anchors; memory_check; a flag for the role's holder; review horizons; a lesson, not a record | ADR-050 |
| reading a web page; moli; moli fetch; moli serve; the CDP port; when to use Chrome | ADR-051 |
| when a gateway session changes Claude account; land and eject thresholds; perishable quota; the switch controller | ADR-052 |
| a harness other than Claude Code; Codex sessions; AGENTS.md and CLAUDE.md; --harness | ADR-054 |
| a model at capacity or over allowance; retries; review divert; availability report | ADR-055 |
| an agent's name, surname, avatar; the "AI" prefix; personas | ADR-056 |
| signing commits; an agent's own key; ssh or gpg signing; fabric-sign; timestamps; Verified on GitHub | ADR-057 |
| lessons in messages; reflection pass; fabric-reflect; turning the journal into memory | ADR-058 |
| a holder's own specialization of a role; charter or brief addendum; holder.json; jurisdiction of a legal holder; locale chosen per holder | ADR-060 |
| errors per actor; review findings and red CI counted the same for people and agents | ADR-061 |
| hidden Unicode; bidi, zero-width, tag characters in skills, slices and charters | ADR-062 |
| fabric-ctl assist; asking about the fabric with the fleet down; the operator's assist API key; who may spend an API key | ADR-063 |
| GZCoord over InterWeave; the InterWeave carrier; dual run beside the relay; the agents' PeerIds and roster; switching transport | ADR-064 |
| the reviewer's tools; the review sandbox; coverage blocks; the v2 review marker; where a re-review starts | ADR-065 |
| the reviewer's own accuracy; calibrating the review class; owner labels; seeded defects; a review routing change's evidence | ADR-066 |
| one owning module per mechanism; a reimplementation; tools/fabric/mechanisms.json; a checker and its exceptions | ADR-067 |
| the fabric command; fabric <noun> <verb>; fabric help; one front door for the bin/ commands; a second spelling of a guarded command | ADR-068 |
| gateway failover alternatives; plan schema 2; session-level failover; a model served in place of the routed one; failover.json; hold_idle_seconds, a route hold | ADR-072 |

### ADR-000 — The enduring organization (Accepted)

- agent-fabric is infrastructure for **enduring organizations** of people
  and agents; the promise is turning temporarily available intelligence
  into lasting collective capability (§2).
- The principle: separate what must endure from what must be able to
  change — identity ≠ model, expertise ≠ session, collaboration ≠
  orchestrator, a project's knowledge ≠ the infrastructure (§2).
- Seven pillars, each with a Today and a Direction: P1 Outlives its tools
  · P2 Learns, not merely remembers · P3 Autonomy with verifiable
  commitments · P4 Diversity of expertise · P5 Autonomy from
  infrastructure · P6 Federation · P7 Sustainable operation (§5 rule 1).
- A decision that ties what must endure to what will change must justify
  it (§5 rule 3). The record changes only by the owner's amendment (§5
  rule 4).
- A 2026-09-27 — the coordinator's proposals, P7 among them, adopted
  by the owner; the body no longer marks them.
- Keywords: vision, purpose, pillars, principle, endure, direction.

### ADR-001 — Decision records (Accepted)

- Decisions live in `docs/adr/` on gzapp's engine: numbered records,
  amended in place with a history note, superseded with a point map; a
  generated index (§2).
- fabric-coordinator writes; the owner accepts, and `Accepted` needs a
  `Ratified:` line naming where the owner's word is; merging ratifies a
  practised record, a new one only when the PR says so and the owner arms
  it (§5 rules 1–2).
- An ADR body edit needs an Amendments row or an `ADR-Editorial:` trailer
  (§5 rule 4); from outside, cite "agent-fabric ADR-NNN" (§5 rule 6).
- Live checks are immutable evidence (§5 rule 8); `sources/` keeps the
  verbatim texts records paraphrase (§5 rule 9).
- A 2026-09-27 — a source's edit, rename or removal is refused whatever
  the commit's trailers (§5 rule 9).
- A 2026-09-27 — no inline attribution: who and when are the header's
  and the history's (§5 rule 10).
- A 2026-09-27 — a record reads current: no date in §2 to §8; §1 may date an
  incident (§5 rule 11).
- A 2026-09-29 — the DIGEST is looked up (`fabric-adr lookup`), never read
  whole (§2).
- A 2026-10-09 — an exception keeps the past; new work follows the
  direction unless the exception admits it in words (§5 rule 12).
- A 2026-10-18 — also checked at commit time (§5 rule 4).
- A 2026-11-09 — the budget is per bullet, at most 60 words; the
  250-word entry total is gone (§2).
- A 2026-11-12 — a Class header, engine or organisational; a number in
  `docs/adr/reserved.json` counts as present and is never reused (§2).
- Keywords: ADR, amendment, supersede, ratify, index, digest, rationale, class, reserved.

### ADR-002 — Role, login and model are kept apart (Accepted)

- The Linux login is the agent; directory, repository, branch, project and
  session are context. Agent, role, project, working copy, host, session
  and capability/model are kept apart — the canonical table is §2 (§5
  rules 1–2).
- A role is bound from a login shell only (`fabric-role bind`), refused
  inside a session; a different role is a relaunch (§5 rule 3).
- The role rides in the system prompt (`--append-system-prompt-file`):
  header, charter, brief, team, memory — byte-stable, no project; a
  language-culture login with a locale harness translation replaces the
  prompt instead (`--system-prompt-file`, the translation last). The
  project remit arrives from the SessionStart hook (§5 rules 4–5).
- Drift is printed by `fabric-status`; a binding is per (agent, host)
  (§5 rules 6–7). Brief is identifier-free, the remit anchored (§5 rule 8).
- A 2026-10-17 — the holder's charter and brief addenda follow the role's (§5 rule 4, ADR-060).
- A 2026-11-04 — bind and unbind read another host's binding to replace it (§5 rule 7).
- A 2026-12-04 — a renamed project keeps its old id in `renamed_from`; every reader resolves it (§5 rule 10).
- Keywords: identity, login, whoami, role, bind, launch prompt, charter,
  brief, remit, drift, binding, dimensions, project id, renamed_from.

### ADR-003 — Per-agent state is one layer (Accepted)

- Every write under `agents/<login>/` goes through `runtime/identity.py`
  (`atomic_write`, `update_binding`, `append_history`); no caller opens a
  state file for writing but the control code (`tools/fabric/control/`),
  which replaces by rename, appends its logs (r1).
- Every read-modify-write holds `agent_lock`, but control code's (r2).
- A binding is per (agent, host), refused on another host (r3).
- A working-copy rename merges history, never overwrites (r4); the
  session-start hook stays non-blocking (r5).
- A 2026-09-28 — `fabric-fresh` writes `restart.json` through
  `identity.py`; `fabric-branches` records sweeps.
- A 2026-09-28 — `jobs.json`, the job list, by `update_jobs` (r1).
- A 2026-10-05 — `episodic.db`, a self-contained transactional store,
  written only by `episodic.py` (r1).
- A 2026-10-05 — GZCoord logs (`journal-bypass.jsonl`, send ledger) are a
  writer class; unlocked trim a named gap (r1).
- A 2026-10-30 — `actions-seen.json`'s writers, agentd and `fabric-op`,
  claim under the state directory's flock (§2/r1–2).
- A 2026-10-30 — `pool.json` rewritten under a flock on `pool.json.lock`
  (§2/r2).
- A 2026-10-31 — a lock file, only `flock`ed, never written, read or
  removed, is not state (§2/r1).
- A 2026-11-01 — the session hooks write by `atomic_write`, under own
  lock files (§2/r2).
- A 2026-11-03 — `state_writes.py` guards rule 1 (lint, pre-commit);
  `tools/fabric/state-writers.json` lists exceptions, gaps (r1).
- A 2026-11-08 — send ledger trim locked (r1).
- Keywords: atomic write, flock, XDG_STATE_HOME, actions-seen.json, action ledger, fabric-op.jsonl, session-state.json.

### ADR-004 — Adding a role without breaking anyone's CI (Accepted)

- A role is added in four steps, in order: the role here; the binding PR
  in the project; the drain, both sides; the account (`new-agent.sh`)
  (§2, §5 rule 1).
- No generic file names the project; the remit does (§5 rule 2).
- In the drain the project side is committed first and the fabric commit
  pushed before the project's checks run (§5 rule 4); a colliding claim
  waits for the owner (§5 rule 5).
- A failing intermediate state is fixed by landing the missing half,
  never by loosening the lint (§5 rule 6).
- A 2026-12-04 — a name in a project's `programs` is not its name in a generic file (§5 rule 2).
- Keywords: new role, onboarding, catalog, taxonomy, remit, INDEX, drain,
  new-agent, merge queue, CI, programs, generic file.

### ADR-005 — Models are routed by capability class (Accepted)

- A task names one of five classes (`code-low`, `code-medium`,
  `code-high`, `code-plan`, `code-review`); `routing/capabilities.json`
  and the per-provider profile layers decide the model (§2, §5 rules 1, 4).
- A dispatch's `model` is its class's tier alias, checked by the dispatch
  guard; writing classes run in a worktree (§5 rules 1–3).
- The review class's model reaches its agent file, never an export, and
  is gated by `routing/policies/review-grade.json` (rules 5–6).
- No settings scope pins a model; shims are live-tested per family; a
  model enters routing only after a read-back (§5 rules 7–10).
- Today: on plain claude, Sonnet 5.5 for low and medium, Fable 5.2 for
  plan and Opus 5.5 for high and review;
  on the broker, DeepSeek V4 Pro for session, high, plan and review, GLM
  for low and medium (§2).
- A 2026-09-29 — `code-low` and `code-medium` on plain claude are
  `claude-sonnet-5-5`, read back live before the change (§2).
- A 2026-10-07 — code-low is Haiku 5.5 on plain claude (§2).
- A 2026-10-09 — python-dev's session is Sonnet 5.5, a role layer (§2).
- A 2026-11-09 — architect-cto-01's session is Fable 5.2, read back first (§2).
- A 2026-11-10 — architect-cto-01's session is Opus 5.5 again: harness 2.1.311 does not know Fable 5.2 (§2).
- A 2026-11-10 — architect-cto-01's session is Fable 5.2 again, with the pin on 2.1.322, which knows it (§2).
- A 2026-11-12 — delegation to subagents is the default for every role: contract work to a worktree class agent, searches to Explore, the session commits (§5 rule 11).
- A 2026-11-12 — `code-plan` is Fable 5.2 and the review class stays Opus 5.5, both at high effort; read-back pending (§2).
- A 2026-11-27 — a `code-high` dispatch is no longer asked; `code-plan` still is (§5 rule 2).
- A 2026-12-07 — a `fork` dispatch is denied without `isolation: "worktree"`; its model is not checked (§5 rule 12).
- A 2026-12-12 — the legal-expert role's session is Fable 5.2, a role layer (§2).
- Keywords: model, routing, capability class, alias, provider, OpenRouter,
  broker, review-grade, shim, preset, Opus 5.5, Sonnet 5.5, Fable 5.2, DeepSeek, GLM, profile.

### ADR-006 — Effort is routed (Accepted)

- Each class's reasoning effort is routed beside its model, in
  `routing/effort.json`, one seven-level ordinal vocabulary (§2, §5 rule 1).
- The fabric fits a level to what the model admits before the request
  leaves — the vendor's mapping, else down, and up to the model's floor;
  a lost, raised or inexpressible level is a committed override with a
  note, or `routing.py check` fails (§5 rules 2–3).
- A class's level reaches its subagent via the agent file's `effort:`
  line; the session's via `--effort`, stamped (§5 rules 4–5).
- `CLAUDE_CODE_EFFORT_LEVEL` is refused in any value; committed settings
  carry no effort keys; never set per dispatch (§5 rules 6–7).
- Today every class and session asks `medium` but plain claude's plan
  and review, which ask `high`; broker `code-low` is committed at `low` (§2).
- A 2026-09-28 — the session's level is judged on its model like a class's;
  `providers.<p>.session` acknowledges a downgrade.
- A 2026-11-10 — `CLAUDE_CODE_SUBAGENT_EFFORT` is refused like
  `CLAUDE_CODE_EFFORT_LEVEL`: it moves the level of every subagent whose file names none (§5 rule 6).
- A 2026-11-12 — plain claude's `code-plan` and `code-review` ask `high`, the rest `medium` (§2).
- A 2026-12-12 — a profile layer may name its session's level (`providers.<p>.effort.session`), judged exact on its model; legal-expert asks `high` (§2, §5 rules 1, 3).
- Keywords: effort, reasoning, thinking, level, clamp, medium, high,
  --effort, agent file, CLAUDE_EFFORT, Opus 5.5 default, CLAUDE_CODE_SUBAGENT_EFFORT.

### ADR-007 — A flagged request is contagious (Accepted)

- A session whose request a model's safeguards flagged holds text that
  flags every session it reaches; the fabric tells it at the switch (§2).
- `model-fallback-note.sh` on `PostModelSwitch` (`source: "auto"`) names
  the models, the category and the stickiness; a per-pid marker makes
  `gzcoord-send` repeat the reminder; `fabric-status` shows it as drift (§5
  rules 1–3).
- After a flag a finding travels by locator and class, never content;
  a delivery that flags you is answered by locator (§5 rule 4).
- Each project's `.claude/settings.json` wires the hook (§5 rule 5).
- Keywords: safeguards, flagged, fallback, contagion, PostModelSwitch,
  classifier, locator, broadcast.

### ADR-008 — Harness behaviour is pinned by measurement (Accepted)

- A harness behaviour the fabric relies on is read back live or out of the
  binary, with build and date, in a live check (§2, §5 rule 1).
- The fabric's keys go into user scope via `user-settings.py`:
  attribution off, `DISABLE_AUTOUPDATER`, thinking summaries and verbose,
  fabric-command allow rules, `defaultMode` auto (§2, §5 rule 2).
- Attribution off plus the commit-msg guard (§5 rule 3); the version moves
  only through `harness.json` and `upgrade claude` (§5 rule 4).
- `harness/en.md` is the captured harness prompt, verbatim, refreshed on a
  new build (§5 rule 5).
- A 2026-09-28 — `tui` "default" is pinned, so a session's terminal keeps its
  scrollback.
- A 2026-09-28 — the settings writer adds the memory-write check hook (ADR-013 rule 14).
- A 2026-10-01 — the auto-mode classifier's picture of the fleet is
  policies/auto-mode.json, written into every login's user settings; the
  setup wizard is off (§5 rule 7).
- A 2026-11-07 — rule 5 cites the 2.1.311 capture's slip (§5 rule 5).
- A 2026-12-07 — the fabric's text wins over a tool description (`git.md`, delegation, GZCoord, the review gate); `RemoteTrigger` denied, `Artifact` asked (§2, §5 rule 8).
- A 2026-12-09 — `permissions.additionalDirectories` lists the existing `~/projects`, `~/drain-wc` and scratch root as real paths (§2).
- A 2026-12-09 — read back on 2.1.332: a listed directory is a working directory, and a running session takes the key without a relaunch (§2).
- A 2027-01-02 — a project's `.mcp.json` servers are settled per role at user scope by the launcher: each is enabled when the project's taxonomy names it for the role, else disabled; a checkout's local approval never reaches a clone (§2, §5 rule 9).
- Keywords: Claude Code, harness, settings.json, attribution, Co-Authored-By,
  auto-update, DISABLE_AUTOUPDATER, verbose, auto mode, system prompt, build,
  MCP, .mcp.json, enabledMcpjsonServers.

### ADR-009 — Fleet operations are signed control-plane actions (Accepted)

- An operation on accounts is a signed action each account's daemon
  verifies, performs and answers; never a hostexec/sudo loop per login
  (§2, §5 rules 1–2).
- `upgrade claude`: the pinned version, installs queued on a host lease
  before any stop, SIGTERM only, the session resumed (§5 rules 3–4).
- `upgrade fabric`: origin/main's sha, fast-forward or nothing, bootstrap
  every time, no session stopped; run by the coordinator after every
  merge (rules 5–6). Any failed row exits 1 (§5 rule 7).
- Fabric commands run by name from `commands.json`, linked into
  `~/.local/bin` with narrow allow rules; wrappers still ask (§5 rules 8–9).
- A 2026-09-28 — a `fresh` restart marker starts a new session, not a resume
  (rule 4, ADR-022 rule 10).
- A 2026-09-30 — the signing key is in the operator's own store (§6).
- A 2026-12-02 — a resume starts where its transcript ran; from `$HOME`,
  or when that folder is gone, the binding's working copy, else
  `~/projects`; nothing starts in `$HOME`, where the trust prompt waits;
  a foreign `~/projects` refuses the launch (rule 4).
- A 2026-12-15 — a resume's transcript folder counts only under
  `~/projects` or in a git working copy, never a scratchpad; else the
  working copy, else `~/projects` (rule 4).
- A 2026-12-19 — every launch trusts its start folder's git top and its
  main checkout when a registered project's copy or job worktree; a
  trusted `~/projects` does not cover a repository in it (rule 4).
- A 2026-12-20 — the registry's `coordinator` entry: its key is accepted
  for all `ACTION_OPS` beside every host operator's; account switch,
  Codex sign-in, pool and queued REQUESTs follow the coordinator, the
  host follows its operator (rule 10).
- A 2026-12-27 — a plain launch resumes the last session when it was
  interrupted (entry kept, process gone, no `fresh` marker); a SessionEnd
  that is not a clean exit keeps the entry; unknown never resumes;
  `--fresh` starts new (rule 4).
- A 2026-12-28 — an unclean SessionEnd keeps the entry only when it names
  a pid, and any session's next write prunes it as dead; with no pid it
  is removed, so the next launch reads a clean end (rule 4).
- A 2026-12-31 — a refused fresh relaunch writes its `fresh` marker back
  naming the finished session, so the next plain launch and
  `fabric-resume` start the job fresh, not the finished conversation; a
  launcher whose target moved after a pull pulls again, at most three
  pulls (rule 4).
- Keywords: interrupted session, --fresh, SessionEnd reason, coordinator key, fabric-ctl, upgrade, distribution, signed, control plane,
  agentd, hostexec, harness.json, commands.json, approval, allow rule,
  resume folder, trust prompt, scratchpad, job copy, workspace trust.

### ADR-010 — Hosts, provisioning, host execution and resources (Accepted)

- `runtime/hosts/registry.json` holds hosts and placements; `hostexec`
  runs one command on a host — local or over ssh, the same worker (§2).
- Nothing touches an account's host but through `hostexec`; placement is
  not identity; the host reports itself; secrets on stdin (§5 rules 1–5).
- `new-agent.sh` provisions idempotently; GitHub host keys from the
  published set; nothing about accounts in the Qubes TemplateVM (§5 rules
  6–8).
- Every memory-heavy job takes the host lease `heavy` (`fabric-lease`,
  `--need-mem`); refusals end with a `reason=` line; call sites are the
  project's (§5 rules 9–11). The fleet lease is not built (§2).
- Deferred by the owner (2026-09-26): a shared Android SDK/Gradle cache,
  until a second Flutter login needs it (§7).
- A 2026-09-30 — the coordinator keeps its own store and fills each child's, not Doppler (§2, §5 rule 1).
- A 2026-10-19 — `full-suite`: one full local test run at a time (§5 rule 9).
- A 2026-10-28 — `cpu`, N slots with a thread budget, taken by shims ahead of cargo and dotnet and by tests/run.py (§5 rules 9-11).
- A 2026-11-11 — ssh backend read back on fabric-h2, the second host; `--as` not yet (§7).
- A 2026-11-17 — build output belongs to the job that holds its tree: a daily tidy on every account, switch cleans the left job's cargo targets, 85% warning, disk read via fabric-ctl (§5 rule 13).
- A 2026-12-01 — only an active job holds a main clone, or a process standing in it; every run names each checkout it looked at (§5 rule 13).
- A 2026-12-02 — a host holding more than one agent has exactly one operator, an agent of its own named `operator-<host id>`; lint refuses any other, past a transition list whose entry for a registered host is a finding once unneeded (develop-qzapp `user`) (§5 rule 14).
- A 2026-12-03 — tidy keeps a build directory a process stands over (anywhere in its checkout) or holds open; each control agent reports its home's disk, low under 10% free, and the coordinator's disk alarm sends one message per episode (§5 rule 13).
- A 2026-12-03 — switch keeps a left job's target in use as tidy does; switch, its parents and, for standing in the checkout only, its session's other processes do not count; no session found exempts only the parents (§5 rule 13).
- A 2026-12-04 — the disk alarm's message is one per filesystem and episode, naming every low account on it (§5 rule 13).
- A 2026-12-05 — hostexec's backend follows the host it runs on: that host is local whatever its row says, another host with `ssh: null` is refused (§2).
- A 2026-12-08 — the harness unit carries `OOMPolicy=continue`, so an OOM-killed build leaves the session; no `MemoryHigh`/`MemoryMax` on the unit and no oomd on user slices; the bound is the account quota (§5 rule 16).
- A 2026-12-08 — the account quota: `MemoryMax`, per host from the operator's `host-load.json`, on every account slice, no `MemoryHigh`, oomd off, persisted by `fabric-host persist`; the cargo shim keeps `cpu` and passes a `--need-mem` floor (§2, §5 rules 9 and 15).
- A 2026-12-09 — on a rustup account, tools_install's `~/.local/bin/cargo` is a wrapper that hands cargo to the cpu shim with `AGENT_FABRIC_CPU_TOOLS=~/.cargo/bin`, so the rustup cargo runs leased. This narrows the October rejection of a per-login shim: the wrapper forwards and takes no slot itself (§5 rule 9).
- A 2026-12-12 — provisioning batches calls only inside the account's own shell; no new root helper and never one root batch to save calls; a probe's error stops the run, only ENOENT/ENOTDIR read as absent (§5 rules 6 and 17).
- A 2026-12-15 — a linked worktree that only non-active jobs name is released like a main clone once its head is on the remote default branch as last fetched; a process standing in it keeps it; tidy fetches nothing (§5 rule 13).
- A 2026-12-18 — held build output is no longer kept for good: the idle sweep (ADR-037 r10) removes what no process holds, unchanged 3 h (r13).
- A 2026-12-19 — a build directory is kept for a file under it open,
  mapped or running from it, in plain tidy and `switch` as well as
  `--idle` (§5 rule 13).
- A 2026-12-20 — a host's own operator holds the narrow `operator`
  role, not a coordinator holding; develop-qzapp's `user` gives way to
  operator-develop-qzapp in ADR-009 A 2026-12-20's order (§5 rule 14).
- A 2026-12-22 — the role is `host-operator`, held by every host's
  operator; the coordinator keeps its sudo on its own host and sends
  host work by REQUEST (§5 rule 14).
- A 2026-12-30 — with the cpu shim's payload missing, the forwarder's fallback runs `AGENT_FABRIC_CPU_TOOLS`'s
  cargo when set, not `/usr/bin/cargo`: A 2026-12-09's last accepted bypass is struck (§5 rule 9).
- Keywords: operator role, host-operator, host, placement, hostexec, fabric-host, ssh, provisioning,
  new-agent, Qubes, persist-accounts, moveto, lease, heavy, memory, crash,
  OOM, cpu, load, cargo, dotnet, shim, disk, target, tidy, OOMPolicy,
  harness unit, oomd, MemoryHigh, quota, slice, MemoryMax, swap, rustup,
  wrapper, sudo, batch, probe, root.

### ADR-011 — Managed projects consume the fabric at a pinned ref (Accepted)

- A managed project's `.agent-fabric/fabric-ref` names the fabric commit
  its indexes match; its CI checks that commit out, never the fabric's
  default branch (§2, §5 rules 1–2).
- A drain lands the operator half first, then `fabric-ref` (and, in a
  private project, `operator-ref`) written and the project PRs armed at
  once; the refs move only with matching indexes (§5 rules 3–4, 8).
- Until a project's pin is live, a fabric push that changes its index
  waits for an empty queue and goes out with the index PR (§5 rule 5).
- A 2026-12-16 — past ADR-045 step D a project's CI also checks out the
  operator at `.agent-fabric/operator-ref`, with a read-only token the
  owner holds as an organisation secret (§5 rules 6–9); a public
  project's CI checks the operator's data elsewhere instead (rule 9).
- A 2026-12-21 — a public project's own tool rules (`projects/<id>/integration/gh/`,
  InterWeave's `collisions.json` and `guards.json`) are read in its CI through
  a per-project read-only deploy key, sparse, copied out and the checkout
  removed before branch code; the project then holds `operator-ref` too, and
  a run without the key fails those guards (§5 rules 7–9).
- A 2026-12-23 — the deploy key reaches only a job that runs no branch code;
  it hands the rule files to the guard jobs as job outputs encrypted under a
  second secret, and a run without either key fails those guards (§5 rule 9).
- A 2026-12-25 — the guard jobs run branch code, so the rules key hides the
  rules from the public log only; the owner rotates it with the deploy key,
  and at once on a suspected copy or a withdrawn login (§5 rule 9, §6).
- Keywords: fabric-ref, pin, cross-repo, lint window, drain, merge queue,
  CI, project checkout, operator-ref, operator checkout, read token,
  deploy key, public project, tool rules, collisions.json, guards.json,
  rules key, rotation.

### ADR-012 — Credentials (Accepted)

- An identity's secrets live per login, in its own store (ADR-038);
  `fabric-secrets sync` applies them and refuses another login's;
  nothing is committed (§2, §5 rules 1–2).
- No tool prints a value; provisioning never passes one through a
  terminal or argv; `provision share` shares an allowlist and refuses
  the identity and the coordinator's credentials (§5 rules 3–4).
- A secret is described by shape and locator, never reproduced (SPEC §17)
  (§5 rule 5).
- A destination and its credential move together, with a check on the
  secret itself; credentials are tested by shape (§5 rules 6–7).
- A 2026-09-30 — the Doppler layout is replaced by each login's own store (§2, §5 rules 1–4, 8).
- A 2026-10-30 — the commit hooks and pre-push refuse a value of the account's own secrets.env, named by variable (§5 rule 9).
- A 2026-12-04 — in a partial clone the scan neither fetches nor reads the promisor remote's objects; `history` says how many it left unread (§5 rule 9).
- Keywords: credentials, secrets, Doppler, token, API key, fabric-secrets,
  provision, enroll, rotation, leak, shape, locator, base URL, omerta,
  secret value, pre-commit, pre-push, history audit, partial clone,
  promisor, lazy fetch.

### ADR-013 — The memory model: scopes, kinds of truth, tiers, the drain (Accepted)

- Knowledge is filed by scope (domain here, project in the project's own
  `.agent-fabric/memory/<role>/`, agent, shared) and by one of six kinds
  of truth; `layout.py` alone says where (§2, §5 rule 1). A `solution`
  slice loses to the tree, a `rationale` slice to a record (§2).
- A memory drains only with a `roles_class`; charter, brief, recall and
  index are refused; a bad class or a credential refuses the account's
  whole drain; each agent drains only its own memory, bundles verified
  (§5 rules 2–5).
- Every slice carries provenance and every section its *Observed* date;
  `INDEX.md` is generated and lint fails drift (§5 rules 6–8).
- Hygiene substitutes names and secrets and names each hit; domain-only
  evidence supports only `domain` (§5 rules 9–10). Merge mode, per-store
  watermarks, a wrong slice corrected by a memory (§5 rules 11–13).
- A 2026-09-28 — a session is given charter, brief, remit and index pointer;
  workflow slices are cued (§7).
- A 2026-09-28 — a wrong slice is corrected at its source or with
  `merge_target` (rule 12).
- A 2026-09-28 — a drain-bound memory is judged when written, by a
  user-scope hook (rule 14).
- A 2026-10-10 — the role's holder judges truth: ADR-050 (rules 11, 12, 14,
  15), built (rule 11's report half too, #252).
- A 2026-11-21 — hygiene `"scope": "own"` holds an entry in its own
  project's slices only; other projects may say the name; domain slices
  keep every entry (§2, rule 10).
- A 2026-11-21 — fabric-coordinator's domain slices are listed in
  agent-fabric's index only, never a project's (§2, rule 8).
- A 2026-12-20 — a public project's corpus lives in the operator,
  `projects/<id>/memory/`, its logical names unchanged (§3, rule 1;
  ADR-075).
- A 2026-12-21 — every project of the operator's own client keeps its
  corpus in the operator, the operator repository itself excepted, a
  customer's in its own tree (§3, rule 1;
  ADR-075).
- A 2026-12-30 — a project's hygiene list may withhold every other
  registered project's name (`other_projects`, less its `allow`) in its
  own slices only (§2, rule 10).
- A 2027-01-02 — the write-time check warns when a drainable memory is
  written in a memory directory the drain never reads, and names the one it
  reads (rule 14).
- Keywords: memory, knowledge, slice, drain, harvest, assemble, roles_class,
  domain, solution, rationale, workflow, threads, INDEX, provenance,
  watermark, bundle, hygiene, redacted, tier, hygiene scope, scope own,
  other_projects, other projects.

### ADR-014 — The memory assembler's rules: contested claims, same-agent retitle, corrections (Accepted)

- A claim that disagrees with the corpus stops the drain: nothing
  written, exit 1, every pair named with both texts and dates; sections
  compared undated (§2, §5 rule 1).
- A pair is a different text under a held heading, two claims of one
  drain under one heading, or a retitle in a topic whose own files one
  agent wrote — never inferred from the flat or carried file (§5 rule 2).
- The owner decides `supersede`, `keep-both` or `drop` per heading or
  per claim, recorded in the drain report (§5 rule 3).
- An agent's newer text replaces its own older text without a question —
  never older text, a contested heading, or two agents' texts (§5 rules 4–6).
- `merge_target` replaces the named section wherever it lives in the
  class; ambiguous refuses the run, unresolved is reported every drain;
  the correction keeps its own heading (§5 rules 7–8).
- A 2026-10-10 — a retitle replaces only the section it names; a body-less
  `merge_target` retires a section (rules 4, 7, ADR-050); built (the report's `retitles` list too, #252).
- A 2026-12-03 — dead links are reported, never rewritten; a
  *References* `ADR-NNN` is the slice's own repository's record, a PR or
  path no link (rule 11).
- A 2026-12-06 — a section named in prose ("the section X in [[Z]]", "in
  this file") is checked against Z's `###` headings and reported like a
  dead link, never rewritten (rule 11, #799).
- A 2026-12-27 — `fabric-memory tidy` deletes a login's own applied
  correction or retired memory once origin/main has the drain report row
  and the slice; never on age, unreadable keeps (rule 12, #952).
- Keywords: collision, SUPERSEDING, supersede, keep-both, drop,
  --collision-decisions, same-agent, retitle, merge_target, correction,
  observed, idempotent, budget part, dead link, unresolved_links,
  unresolved_sections, section reference, References, citation,
  fabric-memory tidy, obsolete, delete an applied memory.

### ADR-015 — Code is memory (Accepted)

- Code is memory for the session that comes after yours: a comment keeps
  the *why* a fresh session cannot reconstruct, never narrates the *what*
  (§2, §5 rules 1–2).
- A useful comment is never trimmed to save tokens; a type, assertion or
  test beats a comment, and a cross-module decision goes in a record (§5
  rules 3–4).
- A comment whose assumption a change made false is fixed in that change;
  an intentional oddity says why beside it (rules 5–6).
- The review class grades narration, a missing reason, an unenforced
  invariant and a stale comment (§5 rule 7). Reaches sessions through the
  workspace `CLAUDE.md`, not a project's own (§2).
- Keywords: comment, why, code as memory, self-documenting, stale comment,
  invariant, refactoring, oddity, review, fresh session.

### ADR-016 — Skills carry rules, not history (Accepted)

- A skill states the rule and its reason, generally; never the date, PR
  number, project or login that taught it (§2, §5 rules 1–2).
- Evidence lives in the commit, a live check or the record the skill
  applies; a pointer to a rule's home may stay, named by repository from
  outside it (§5 rules 3–4).
- Load the skill-creator skill before writing or changing a `SKILL.md`
  (§5 rule 5).
- A description names when to load the skill (§5 rule 6). Lint checks
  rules 1 and 6 — dates, PR numbers, numbered logins, the occasion; the
  rest is review (§6). pg-probe's bare pointers to a project's records
  are open (§7).
- A 2026-09-28 — lint checks a skill's occasion and description (rule 6).
- Keywords: skill, SKILL.md, skill-creator, history, incident, date, PR
  number, evidence, provenance.

### ADR-017 — Measurement before belief: live checks are evidence, prompt changes are read back (Accepted)

- A design decided from documentation is a guess until read back live,
  with a control where a silent failure would look like success (§2, §5
  rule 1).
- The read-back is a dated live check — what was run, where, on which
  build, what it measured and decides; records cite it as Evidence (§5
  rules 2–3).
- A live check is never rewritten: later read-backs are appended, a
  replaced practice gets a banner (§5 rule 4).
- A charter, brief, template or locale change is read back with
  `launch --print` as each affected holder before pushing; the suite
  renders every role under `MAX_CHARS` (§5 rule 5).
- A guard is proved on the shapes its fix removed; a finding says how it
  was verified (§5 rules 6–7). Mostly practice, not mechanised (§6).
- Keywords: live check, read-back, measurement, evidence, control,
  launch --print, MAX_CHARS, prompt ceiling, verify, guard.

### ADR-018 — Authority: one writer role per surface; a guard is hook + CI + suite; the read-only fence (Accepted)

- Authority attaches to roles and policy files, never to logins or
  directories (§2).
- agent-fabric, and every project's `.agent-fabric/`, is committed only
  by a session bound to `fabric-coordinator`; CI reads the
  `Fabric-Role:` trailer (§5 rules 1–4).
- Every commit carries its role as a trailer; a clean fold passes
  (§5 rules 2–3). A locale's holder commits its translations (§5 rule 5).
- A contributor role (`authority.json` `contributors`) commits its
  entry's paths (§5 rule 8).
- A guard is a hook, a CI check per added commit and a planted suite
  case (§5 rule 6); a proposal is a message or a branch (§5 rule 7).
- Tripwires read the base's `authority.json` (§6).
- A 2026-09-28 — the charter tripwire runs in CI.
- A 2026-09-30 — the stores are this role's (References).
- A 2026-10-01 — the contributor carve-out (§5 rules 7–8).
- A 2026-10-01 — the fence's code is in no entry.
- A 2026-10-01 — CI runs main's guards (§5 rule 4).
- A 2026-10-04 — a merge is judged on its own change.
- A 2026-10-07 — an entry that `merges` opens its PR.
- A 2026-10-08 — and may fold another's supply.
- A 2026-10-18 — prompt/locale/ is language-culture's (§5 rule 5).
- A 2026-11-07 — `supplies`, the supply tier: for/<holder> only (§5 rule 8).
- A 2026-12-05 — a pre-move contributor commit is read through the base's
  link; one that replaces the link is not (§5 rule 8).
- A 2026-12-25 — what Python would import in place of an excluded
  module, or a stdlib-named one on the fence's `sys.path`, is excluded,
  and so is tracked bytecode anywhere (§5 rule 8).
- Keywords: pre-commit, commit-msg, locale carve-out, symlink,
  never-list, import shadowing, bytecode.

### ADR-019 — Work arrives as pull requests: one open PR per agent and repository, the minimum of work commits to arm, the gate read before arming, no machine attribution, repository settings (Accepted)

- Every change reaches `main` by PR (§5 rule 1).
- One open PR per agent and repository (§5 rule 2).
- Work commits exclude review fixes (`Kind:`, §5 rule 3); the
  minimum or more arm at the gate, fewer on the owner's or an
  authority's word (§5 rule 4).
- Arm only on `pr-gate.sh`'s `MERGEABLE`, no open P1/P2 (rules 5–6).
- No machine attribution (rule 7); GitHub settings §6.
- A 2026-10-04 — `main`'s ruleset (rule 6).
- A 2026-10-05 — the ruleset requires `ci-ok` (rule 6).
- A 2026-10-05 — 8+ arm on the gate (rule 4).
- A 2026-10-06 — one open PR at a time (rule 2).
- A 2026-10-08 — every commit has a `Kind:` (rule 3).
- A 2026-10-08 — a fold's review fixes are fixes (rule 3).
- A 2026-10-09 — results.py reads a fold (rule 3).
- A 2026-10-09 — a push disarms (rule 5).
- A 2026-10-10 — arm.json `direct`, pre-push fence (rule 1).
- A 2026-10-11 — pre-push refuses unsigned commits (rule 1).
- A 2026-10-19 — an authority's word (rule 4).
- A 2026-11-01 — `fabric/armed` status required (rule 5).
- A 2026-11-03 — relayed owner's word read (rule 4).
- A 2026-11-05 — `record_paths`: the owner's ruling arms (rule 1).
- A 2026-11-10 — `fabric-pr disarm`: withdrawn with a basis; another's PR on a word (rule 5).
- A 2026-11-12 — organisation's names and counts out: direct projects, counts, account, access are policy data (rules 1, 4, 6, §6).
- A 2026-11-14 — under the minimum, bundle queued jobs of any topic first; a word only for what cannot wait (rule 4).
- A 2026-11-21 — settings and operator repositories name no arming authority; the no-CI word stays the owner's, never an authority's (rule 4).
- A 2026-11-21 — waiting on a word: REQUEST the arming authority, never the owner; a job in another repository meanwhile (rule 4).
- A 2026-11-21 — the almalinux:10 leg runs nightly in stripped-nightly.yml, outside `ci-ok`; an EL 10 break merges green and is filed at the next scheduled-red read (§6).
- A 2026-11-24 — a branch counts from its first commit, folds included: warned at `advice_over`, past `refuse_over` a commit needs an `Owner-Word:` trailer (hook, CI, gate) (rule 4).
- A 2026-11-25 — git rules are `git.md` by hook: repository, operator, engine layers; placeholders from the repository's policy; `fabric-git-rules` (rule 9).
- A 2026-12-05 — only the first-parent line is judged; a fold or upstream sync takes its `Owner-Word:` on the merge that brings it; a fast-forwarded sync commit by commit (rule 4).
- A 2026-12-10 — direct mode also for a record of documents with no build, one role writing; its `pr_paths` add the instruction files and `.agent-fabric/` (rule 1).
- A 2026-12-12 — scheduled-red's marker names the failed job (#681), so an open job for one stripped-nightly job no longer hides the other's red; the 2026-11-21 gap is closed (§6).
- A 2026-12-25 — ci-ok needs `authority`; the settings row names the one secret, OPERATOR_DEPLOY_KEY, referenced by that job alone (§6).
- A 2026-12-28 — §6 states scheduled-red: one job per red scheduled run, naming each failed job no open job covers, and covering those in any state but done or dropped; a red after a drop or a done files a new job.
- Keywords: Answers, armed_status, disarm, refuse_over, Owner-Word, git.md, fabric-git-rules, upstream sync.

### ADR-020 — The review class is the review (Accepted)

- The review class's blind review is the review of every PR: each head,
  finding's judgement, fix range; no automated reviewer assumed
  (§5 rule 1).
- Dispatch: `code-review`, `model: fable`, description "review…"/
  "re-review…", no isolation; agent file's routed model decides
  (rules 2–3).
- The reviewer writes nothing; its brief is facts, never conclusions
  (rules 4–5).
- Posted by `fabric-pr post-review` with the marker; counted when marked
  by the PR's account or a named poster, or unmarked from a trusted
  account (§5 rules 6–7); legacy markers until sunset (rule 8).
- A 2026-10-05 — clean environment, no secret (rule 4).
- A 2026-10-14 — card governs from base; only `pinned`
  review covers a head (rules 9–10).
- A 2026-10-15 — pinned reads a detached head worktree (rule 10).
- A 2026-10-16 — review covers the commit it read (rule 6).
- A 2026-10-22 — caller reviews the folded head; supplier none (rule 11).
- A 2026-10-24 — pinned read tools, proved sandbox, no Bash (rules 4/6;
  ADR-065).
- A 2026-10-25 — guard knows supplier by job's `deliver_to` (rule 11).
- A 2026-10-30 — pre-commit hook and lint judge the card cap (rule
  9).
- A 2026-11-02 — under a launch no model passes (rule 2).
- A 2026-11-03 — Dependabot PRs: push account posts (rule 7).
- A 2026-11-05 — record PR arms unreviewed (rule 1).
- A 2026-11-21 — a finding on a supplied hunk is the caller's to fix, never sent back (rule 11).
- A 2026-12-31 — a required-fix / acceptance-check / maintainer-choice
  severity shape is declined (§3).
- Keywords: blind review, fabric-review, pr-review-status, coverage,
  review card, run_in_background.

### ADR-021 — A test run leaves nothing it did not find (Accepted)

- A test run removes, however it ends, the containers, volumes and
  scratch it made; nothing goes into the tree
  (§2, §5 rule 1).
- `tests/run.sh` (forwarding to `tests/run.py`) owns a fresh `TMPDIR`
  per run and fails naming every entry left in it (§5 rule 2).
- A Python tool or suite registers the removal of its temporary
  directory where it makes it; a leftover is fixed in the suite that
  made it (§5 rules 3–4).
- A 2026-10-15 — rule 3 is Python only: the node suites and scratch.mjs
  are gone.
- A dependency-graph change cleans its build target; large caches go;
  measure first and say what was removed (§5 rule 5).
- Keywords: test, suite, leak, scratch, TMPDIR, temporary directory,
  container, volume, cache, clean up, disk.

### ADR-022 — The session lifecycle: auto mode, the watch armed at launch, the inbox held while planning and visible to senders (Accepted)

- One inbox watch per session, armed by the opening prompt; the hook
  says `NO INBOX WATCH` without one (§2, §5 r1–3).
- User settings start every session in auto mode (r4).
- While a session plans, `plan-hold.sh` holds the account, the watch
  polls nothing; held messages follow approval; sending, start drain,
  `--wait` are not (§5 r5–7).
- Presence reports `planning`; `gzcoord-send` warns, never refuses
  (§5 r8).
- A clone-started session is held only if its project wires hooks
  (r9, §7).
- A 2026-09-28 — a finished job runs `fabric-fresh` (r10).
- A 2026-09-28 — `fabric-branches --sweep` weekly (r11).
- A 2026-09-28 — `fabric-jobs next`, `fabric-fresh --job` (r12).
- A 2026-09-30 — the opening prompt names no command (r1).
- A 2026-10-10 — watch: background `--until-delivery` (r1, r2, r6).
- A 2026-10-11 — after a worked job, next is fresh (r12).
- A 2026-10-19 — at switch, pushed worktrees, scratch go (r11).
- A 2026-10-20 — unreadable registry keeps all (r11).
- A 2026-10-24 — live job's worktree kept (r11).
- A 2026-10-27 — launch into the job's dirty copy (r12).
- A 2026-10-28 — own merged origin branches swept (r11).
- A 2026-10-30 — job's worktree first; AGENT_FABRIC_ROOT set (r12).
- A 2026-11-27 — exit 5 (relay gave up) is re-run; others read (r2).
- A 2026-11-27 — a consuming inbox read is never piped; a guard refuses it (r3).
- A 2026-11-27 — launch sets `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1`;
  pressure reap off; deaf idle restart is ADR-029 r20 (r13).
- A 2026-12-03 — squash- or cherry-landed branches and worktrees swept:
  `git cherry` all `-`, no merge, same tree, or a merged PR's head (r11).
- A 2026-12-05 — a landed patch is matched whitespace-exact
  (`git patch-id --verbatim`), no merged-tree test: that test kept every
  branch whose code main later changed (r11).
- A 2026-12-09 — a live job's branch is kept by every landing rule,
  local and origin; an unreadable job list keeps every landed branch (r11).
- A 2026-12-09 — a project's `.claude/settings.json` is the template
  rendered by `fabric_settings.py --project`, reaching the fabric as
  `${AGENT_FABRIC_ROOT:-$HOME/projects/agent-fabric}`, not the sibling
  path a worktree elsewhere lacked (r9).
- A 2026-12-10 — no exit 5 since W15-A: the carrier is retried to the deadline (r2).
- A 2026-12-19 — the worktree keep names a handing-over job beside
  queued, active, paused and blocked, as `WANTED_STATES` and the branch
  keep do (§5 rule 11).
- A 2026-12-31 — a doorbell in a plan is blocked at
  `UserPromptSubmit`; the watch delivers on release (r5).
- A 2027-01-02 — a project `env` key that steers the hooks
  (`AGENT_FABRIC_ROOT`, `PATH`, ...) is refused by the render (r9).
- A 2027-01-02 — the start drain ends in one stdout verdict line,
  so a refused or failed drain is never silence (r2).
- Keywords: session, lifecycle, inbox watch, Monitor, gzcoord-inbox,
  --follow, opening prompt, resume, auto mode, defaultMode, plan mode,
  hold, planning, presence, doorbell, channel turn, branch sweep,
  stale fabric root,
  gave up, exit 5, deaf, pressure reap, bg shell, reap,
  squash-merged, cherry-pick, git cherry, landed, patch-id,
  project settings, project hooks, fabric_settings.

### ADR-023 — An assignment goes to one login (Accepted)

- A `REQUEST`, or any message with a `REQUEST:`, `ACCEPTANCE:` or
  `DELIVER-TO:` section, is addressed `TO` one login; `TO-ROLE` is for
  `INFO`, `DECISION`, `QUESTION` (§2, §5 rules
  1, 3).
- The validator refuses the role-addressed shape and `gzcoord-send` does not
  post it (§5 rule 2).
- Not knowing the holder: the one on the path, else one running now,
  else the lowest-numbered — and say which rule chose (§5 rule 4).
- One that reached a role anyway is claimed by the first `REPLY`; the
  others stand down silently (§5 rule 5).
- A 2026-09-27 — a receiver stands down on a sibling's pushed branch, PR or
  not, found by the in-flight query (§5 rule 5).
- Keywords: assignment, REQUEST, TO-ROLE, TO, holder, role address,
  duplicate work, claim, REPLY, SPEC §13.

### ADR-024 — Cooperating on requests; a decision is advisory until it reaches an artifact (Accepted)

- A GZCoord message is advisory: it authorises nothing and never stands
  in for a commit, PR, review or record; claims are verified against the
  repository, and an undo states its defect (§2, §5 rules 1–3).
- A request says what done looks like and looks for the job in flight;
  receipt is not acceptance — the `REPLY` says what is undertaken (§5
  rules 4–5).
- Renegotiate only where the agreement changes, `TO` each login; silence
  is neither consent nor release (§5 rule 6).
- A delivery names its sha or PR and what was checked; the agreement
  lives in the PR body, commits and `threads` memory (§5 rules 7–8).
- The owner's word travels verbatim under `OWNER-WORD:` (§5 rule 9).
- Keywords: GZCoord, advisory, request, undertake, dependency,
  renegotiate, delivery, agreement, HANDOFF, OWNER-WORD, artifact.

### ADR-025 — The in-flight view and the trial merge (Accepted)

- `pr-gate.sh --in-flight` lists every branch on origin not merged, PR or
  not, owner from the branch prefix, with the paths it changes;
  `--overlap` and `--path` narrow it; it reserves nothing (§2, §5 rules
  1–3).
- `trial-merge.sh` merges named refs onto the base in a throwaway
  worktree: combines, conflicts or could not merge, for the shas printed;
  the caller's clone is untouched (§5 rules 4–5).
- `--check` runs the project's declared check (`trial.json`); a verdict
  line wins over the exit code; unavailable is never a pass (§5 rule 6).
- Exit 0 combines/passed, 1 conflicts/failed, 2 could not try or
  unavailable (§5 rule 7).
- Keywords: in flight, branch, no PR, overlap, shared paths, trial merge,
  combine, conflict, worktree, trial-check, dependency.

### ADR-026 — Progress is measured as supervision per verified result (Accepted)

- P3's progress read as owner supervision events
  per verified result, as a trend beside the verified-result rate, never
  a target (§2, §5 rules 1, 4).
- A verified result: a merged PR, reviewed and green at its head, not
  reverted or fixed within a window (fourteen days proposed) (§2).
- A supervision event: an `OWNER-WORD`, an arming only the owner could
  make, an owner's correction recorded in a commit or PR, a drain
  collision the owner decided; direction-setting and machine checks are
  not (§2).
- Read only from artifacts — never message bodies beyond the
  `OWNER-WORD` marker, transcripts or memory (§5 rule 3). No counter
  exists (§6). Waits on the owner's acceptance (§8).
- A 2026-10-09 — resources side by side are not a ranking (§5 rule 4).
- Keywords: progress, supervision, verified result, measure, metric,
  owner, OWNER-WORD, autonomy, mandate, proposed.

### ADR-027 — Language-and-culture specialists shape the work, not only translate it; the bridge (Accepted)

- The role owns the words and what a market's culture changes, and says
  when a language cannot carry a meaning (§2, §5 rule 2).
- One holder per locale, `language-culture-<suffix>`; the tag is
  `locale.json`'s (`ge` is `ka-GE`) (§5 rule 1).
- Two-pass review, target first; requests translated in, answers
  rendered, the fleet gets English (§5 rules 3–4); notes in the locale,
  counted only (§5 rule 5).
- The bridge: `locale-worker`, one inert tool, a holder's login only; a
  Latin paragraph in its input is a leak (§5 rules 6–8).
- The prompt in the locale: per-piece translations with a source digest;
  `harness.md` present replaces the whole prompt, absent is the kill
  switch; lint keeps the identifiers; a lag warns and is served; only the
  holder translates (§5 rules 9–11).
- Memory rendered under `## English` by its holder, else
  `needs_rendering`; locale search is `websearch-locale` (§5 rules 12–13).
- A 2026-10-07 — en-US, the source, has no bridge.
- A 2026-10-16 — a charter is translated only for a holder using it (§5 rule 11).
- A 2026-10-16 — a holder may adopt language-culture's draft (§5 rule 11).
- A 2026-10-18 — locale from holder.json; shared pieces per language (§5 rules 1, 9).
- A 2026-10-18 — the suffix names what is authored, not rendered (§5 rules 1, 6).
- Keywords: translation, worker, Georgian, Russian, ru-RU,
  system-prompt-file, notes, script, web search, carve-out, TaskStop,
  isolation.

### ADR-028 — The house i18n standard; GZCoord speaks the reader's language (Accepted)

- A fabric dictionary is the house standard: one flat JSON per locale
  named by its BCP-47 tag, dotted-slug keys, non-empty values, `{name}`,
  `en-US` mandatory; the managed projects are read before any new format
  (§2, §5 rule 1).
- An active locale's dictionary lives in its locale directory, where its
  holder commits it; lint refuses one that is incomplete, loses an
  identifier, or is not in the locale (§5 rules 2–3).
- Every line the GZCoord tools print around a message — the validator's
  diagnostics included — is in the reader's language; the message, its
  metadata keys and type names never are (§5 rule 4).
- The login's suffix and bound role find the dictionary, `locale.json`
  its tag; a missing key or unreadable file falls back to `en-US` — a
  key-level fallback the house standard forbids its clients, kept for the
  session start and named (§4, §5 rule 5).
- `GZCOORD_DEFAULT_LOCALE_ONLY=1` pins English for suites; a new key
  reaches every active locale in the same change (§5 rules 7–8).
- Keywords: i18n, dictionary, locale, BCP-47, en-US, ru-RU, ka-GE,
  translation, inbox, validator, fallback, i18n.mjs, house standard,
  GZCOORD_DEFAULT_LOCALE_ONLY, reminder.

### ADR-029 — The control plane: a control agent per account answers signed actions over the relay (Accepted)

- Agentds answer `fabric:control`; down, requests lost
  (r1–2).
- Closed ops, no field reaches shells; actions carry fresh
  Ed25519 operator signatures (r3–5).
- Replies: no secret; silence, failure exit 1 (r6–9).
- A 2026-09-27 — actions (r12).
- A 2026-09-27 — answer budgets (r12).
- A 2026-09-28 — jobs (r13).
- A 2026-09-29 — secrets-migrate (r14).
- A 2026-09-30 — r14 withdrawn.
- A 2026-10-06 — local, local-prune (r15).
- A 2026-10-07 — session state (r16).
- A 2026-10-07 — secrets-selftest (r17).
- A 2026-10-08 — resumable (r16).
- A 2026-10-08 — public ops (r4).
- A 2026-10-09 — forged claims (r4).
- A 2026-10-09 — Scope.
- A 2026-10-09 — `tools-install` (r3/r12).
- A 2026-10-09 — closed jobs.
- A 2026-10-10 — gateway ops.
- A 2026-10-12 — switch controller.
- A 2026-10-18 — installer pins.
- A 2026-10-19 — rustup-target (§2).
- A 2026-10-25 — install/read.
- A 2026-10-25 — start/stop.
- A 2026-10-26 — client.
- A 2026-10-26 — ports.
- A 2026-10-26 — evidence.
- A 2026-10-26 — re-render.
- A 2026-10-28 — InterWeave carrier (r18).
- A 2026-10-30 — `fabric-op` (r19).
- A 2026-10-30 — busy flocks; pool lock (r19).
- A 2026-10-30 — budgets (r12).
- A 2026-10-30 — hold (r13).
- A 2026-10-31 — roles.
- A 2026-11-08 — drill sections.
- A 2026-11-09 — job-state public (r3–4).
- A 2026-11-13 — read path read back; fleet on dual (r18).
- A 2026-11-13 — backfills: fifth evidence section (§2).
- A 2026-11-14 — backfills: relay-took-send rows, send_rows (§2).
- A 2026-11-14 — open ctl session holds agentd's restart (r18).
- A 2026-11-14 — interweave-mode: the transport mode by signed action (§2).
- A 2026-11-15 — evidence takes a sixth section, watch: the watch log's starts and ends (§2).
- A 2026-11-18 — fabric-op admits one read, the signed `interweave` read, ADR-064 rule 14's fallback; action ttl cap (rule 19).
- A 2026-11-22 — on dual, presence and pool/job-state holder asks also by the account's own agentd socket; the first reply read answers; self-asks by the relay, but presence in carrier-only by the socket alone (r18).
- A 2026-11-25 — `state`, a public op: each account answers its newest state record from its own disk; `states` and the queue's readers ask it under the second carrier alone or `FABRIC_STATE_READ=op` (§2, r4, r16).
- A 2026-11-26 — the owner's word on the rule-18 control parity report; the relay stays the transport of record under dual; InterWeave becomes it with `control_carrier` naming it alone, after gate 3's read-backs (§2, r18, §8).
- A 2026-11-26 — `interweave-install` 4639 s, `interweave-start` 1695 s: the stop and start before a rollback, the TIME_WAIT wait (rule 12, ADR-064 rule 14).
- A 2026-11-27 — `deaf` and `restart` rows; the deaf alarm restarts a deaf idle session, ledger first, once per episode, twice a day at most, never at a prompt (§2, r20).
- A 2026-11-29 — `upgrade fabric` re-renders and restarts a running pair whose config the roster change makes stale; under InterWeave alone the operator's own upgrade runs last, by local hostexec (rule 18).
- A 2026-12-02 — gate 3: `control_carrier` names InterWeave alone, the transport of record; the relay-only actions go by hostexec to `fabric-op`, the read by the carrier, else hostexec; way back `dual` (§2, r18, §8).
- A 2026-12-03 — `status` gains `space` (home's disk, low under 10% free), the state record `disk_low`; the coordinator's disk alarm sends one INFO per account and episode (§2, §5 rules 16, 21).
- A 2026-12-04 — the state record's `disk_fs` names the filesystem; the disk alarm sends one INFO per filesystem and episode, naming every low account on it (§5 rules 16, 21).
- A 2026-12-04 — the deaf alarm also says an account whose control agent has not answered for 30 minutes, once per episode, agentd read from the process table without `sudo`, starting nothing (§5 rule 20).
- A 2026-12-08 — `interweave-plugin-install`: the session-channel plugin
  from the pinned archive, signed, 2370 s budget; `upgrade fabric` ends
  with it and fails with it (§2, rule 12).
- A 2026-12-08 — a carrier render may take 120 s: `interweave-install` 4729 s (own 3469 s), `interweave-start` 1785 s (rule 12).
- A 2026-12-08 — `interweave-plugin-install` retires the account's own
  copy once the host's managed settings carry the plugin, `refused` and
  unchanged until the reinstall, which upgrade says and does not fail on;
  240 s budget (§2, rule 12).
- A 2026-12-13 — `jobs` carries each job's `branch`, `worktree` and
  `working_copy`; `worktree`, an operator-only read of one open job's
  worktree by its id, local refs only, in 105 s (§2, rules 3, 12).
- A 2026-12-15 — the deaf alarm reports, never restarts, a session
  whose claude started after its transcript's last write: held at a
  prompt before its first turn (r20).
- A 2026-12-16 — `worktree` says `fetched`, when the ref `ahead` counts
  from last moved, from its log or else the clone's; it runs beside the
  read loop (§2).
- A 2026-12-19 — a memory reply's records leave in order, each
  settled; a transient failure is retried under the same id within
  100 s and the request's `ttl_s`; the fan-out within its own budget;
  the asker's inbound leg in its own child restart stays open (r18).
- A 2026-12-20 — a memory read's account with no whole answer is
  asked once more, a fresh request over the configured channel, within
  `SECOND_ASK_S` (30 s); only a whole second answer counts (r18).
- A 2026-12-20 — `status` names a `fleet_hold` section: the account's
  hold record, or `unknown` when it cannot be read (§2).
- A 2026-12-22 — `tokens` gains `days_series` per UTC day and the
  account at request time (`account_log`, else `unknown`), cache use,
  `concurrency`; `--by day|account`; older agentd reads `unknown` (§2).
- A 2026-12-28 — `clone` gets its §2 row (one `project` argument, clone or
  present, then bootstrap, restart deferred; statuses cloned, present, failed,
  refused; a renamed id cloned under its current one); `job-state` says `closed`
  for done and dropped, and `absent` to any asker but the request's sender,
  whether the job exists or not (rule 4).
- A 2026-12-29 — `tokens` takes `tiers`, {model: [prompt-size
  thresholds]}, only on `--usd`: at most 64 models, 1 to 8 strictly
  ascending positive finite thresholds; else dropped, model unsplit (r3);
  each day's model counts then carry `tiers`, per-tier buckets (§2).
- Keywords: fabric-ctl, keys, operator_key, usage, tokens, herdr,
  resume, interweave-evidence, interweave-human, fabric-control,
  control_carrier, break-glass, HOLD_MAX_S, interweave-mode,
  state op, FABRIC_STATE_READ, transport of record, deaf, deaf alarm,
  control parity, BACKOFF_S, PARTS_BOUND_S, SECOND_ASK_S, second ask,
  fleet_hold, days_series, account_log, concurrency.
### ADR-030 — Presence replaces HELLO and GOODBYE (Accepted)

- Whether a session runs is the control agent's answer from its process
  table and binding — since when, role, project, planning; unreadable is
  unknown, never offline (§2, §5 rule 1). `presence` is the one public op
  (§5 rule 2).
- `gzcoord-send` asks before a `TO` or `TO-ROLE` leaves: no session, silence
  or an unplaced address exits 4 unless `--force`; a role passes when any
  holder runs; planning is a note, never a refusal (§5 rules 3–4).
- The launcher and `fabric-role` announce nothing; the inbox acknowledges
  an old HELLO/GOODBYE and never delivers it; GZCOORD/1 has retired both
  and a parser rejects them (§5 rules 5–7).
- A request whose addressee's session ended is re-sent, with what
  changed, when presence shows a session (§5 rule 8).
- A 2026-09-27 — HELLO and GOODBYE are retired from GZCOORD/1; a parser rejects
  them (§5 rule 7).
- A 2026-11-22 — under dual, a relay that is down no longer leaves presence unknown (§6; ADR-029 r18).
- A 2026-11-28 — gate 2: in `carrier-only` presence asks the account's own agentd alone, the relay token unused; the token skip holds only where the relay is asked; a message waits in the carrier's spool (rule 3, §6).
- Keywords: presence, online, HELLO, GOODBYE, announcement, process table,
  send, --force, exit 4, fabric-ctl presence, planning, re-send.

### ADR-031 — Claude accounts: which account a login runs on is assigned, applied and proved by signed action (Accepted)

- Working sessions run on a template's setup-token: an entry of the
  coordinator's store per Claude account, its token put into each
  login's store; the launcher refuses a plain-claude session without one
  (§2, §5 rules 1–3).
- `fabric-accounts assign` writes the token into each login's store, then the
  signed `secrets-sync` action has each account sync, prove the
  template's fingerprint, and resume its session on it; any row not
  `synced` exits 1 (§5 rules 4–5).
- Sign-ins are named by fingerprint everywhere; `fabric-accounts
  templates` maps them (§5 rule 6).
- An optional observer keeps one `/login` per account, read by the
  harness's own `/usage`, never a hand-made refresh (§5 rule 7).
- A 2026-09-27 — `--no-sync` sends no action; the login applies the move at its
  next sync (§5 rule 4).
- A 2026-09-29 — on the coordinator's store, a template is its entry and an
  assignment writes the token into the login's store (§5 rules 1–2).
- A 2026-09-30 — Doppler retired: the store entry and the store write are the only ones (§5 rules 1, 2, 4).
- A 2026-10-07 — the starting account is chosen at onboarding (§5 rule 8).
- A 2026-10-08 — a setup-token account's windows come from one
  inference reply's rate-limit headers (§5 rule 9).
- Keywords: Claude account, subscription, setup-token, /login, template,
  claude-accounts, CLAUDE_CODE_OAUTH_TOKEN, fabric-accounts, assign,
  secrets-sync, fingerprint, usage windows, observer, /usage.

### ADR-032 — GZCOORD/1 is a normative contract: the grammar frozen until a transport exercises it, GZCOORD/2 for a breaking change, adoption by observation (Accepted)

- SPEC, MESSAGE-FORMAT, SEMANTICS and CONFORMANCE are GZCOORD/1's
  normative text; `gzmsg.py` (ported from gzmsg.mjs) is the reference
  validator and every example validates (§2, §5 rule 1). Only fabric-coordinator changes them (§5
  rule 2).
- The grammar (SPEC §6) is frozen until an automated transport exercises
  it; prose, conventions, tightened MUSTs and optional fields stay in
  scope; a new type waits (§5 rule 3).
- Within /1 the accepted set only narrows; a disagreement between old and
  new readers, or a widened §6, is `GZCOORD/2` — a narrowing never is
  (§5 rules 4–5).
- A change is adopted by observation: recurring, a real interoperability
  failure, the smallest fix (§5 rule 6).
- Every change to the four files lands with an amendment of ADR-032 in the
  same PR; examples and validator move with the text (§5 rules 7–8).
- A 2026-09-27 — HELLO and GOODBYE retired: a narrowing under rule 4.
- A 2026-09-28 — SPEC is Normative; CAPABILITIES and SPECIALTIES are
  optional metadata.
- A 2026-10-04 — WAIVES (SPEC §7.5): a waiver role lets one PR head arm.
- A 2026-10-15 — examples, validator renamed.
- A 2026-10-15 — citations renamed.
- A 2026-10-22 — SUPPLIER-REVIEW is the supplier's checks.
- A 2026-11-09 — a watch read at its end rides out a relay drop it
  recovers from; one read as it runs says down and back (SEMANTICS).
- A 2026-11-15 — an ask another agent must act on goes as a REQUEST; a receiver queues an ask of another type itself.
- A 2026-12-04 — a host-addressed scope (TO-HOST) declined: it widens
  §7.1 or splits readers; the disk-alert flood was the sender's keying.
- A 2026-12-09 — a REPLY section starting ACCEPTED or DECLINED is a
  verdict on a request, read only from the verified addressee; a
  convention, not a field (SEMANTICS).
- A 2026-12-31 — a cut delivery's notice names fabric-history --thread
  <MESSAGE-ID> --full, not a relay --replay line (SEMANTICS prose).
- Keywords: GZCoord, GZCOORD/1, GZCOORD/2, protocol, SPEC, grammar,
  freeze, frozen, compatibility, narrowing, conformance, validator,
  extension, X-, protocol change, WAIVES, waiver, TO-HOST, host
  addressing, ACCEPTED, DECLINED, verdict, cut delivery.

### ADR-033 — GZCoord's transports: the human relay, the adapter contract, Telegram retired; the relay is central today (Accepted)

- A transport carries GZCOORD/1 unchanged, satisfies the adapter contract,
  and never makes a native field a protocol field (§2, §5 rules 1–2).
- No transport gives an agent a human-style identity — why Telegram's
  workaround was refused; a candidate is validated with two instances
  (§5 rules 3–4).
- The transport is the Claude-Bridge relay: one user unit on the
  operator's account, loopback, one database, one channel for every
  project, the control plane beside it; the token from the account's own
  store (§2, §5 rules 5–6).
- The human relay is the fallback: validate, fenced block, 72 columns,
  minted id; normalise and check the addressee before the body (§5 rules
  7–8).
- The relay is a single point of failure, authenticates no sender and
  filters nothing — the inbox does (§6).
- A 2026-09-30 — the relay token comes from the account's own store (§5 rule 6).
- A 2026-10-04 — cccc recorded among the refused alternatives (§3).
- A 2026-10-13 — a persona marked as AI is not a human-style identity (§5 rule 3).
- A 2026-10-28 — a second host is reached over InterWeave (§7).
- A 2026-11-18 — gate 1: an account in `carrier-record` has InterWeave as its record, the relay as its mirror; control stays on the relay (§2, §7, §8).
- A 2026-11-28 — gate 2: every account in `carrier-only`, the relay carries control only; the unit keeps the relay up; the human relay when the sender's own transport of record refuses (§2, §5 rules 5 and 7, §6, §7, §8).
- A 2026-11-28 — W15: one transport, the mode picks none: InterWeave alone carries GZCoord in every mode since #723; no session start brings the relay up, the unit alone keeps it; rule 7's trigger is the account's own carrier (§2, §5 rules 5 and 7, §6, §8).
- A 2026-12-02 — gate 3: control leaves the relay too (ADR-029 A 2026-12-02); the relay carries neither GZCoord nor control and stays up until its retirement record (§2, §6, §7, §8).
- A 2026-12-19 — the Stop hook reads no mode file and probes neither
  the relay nor the carrier; `fabric-status`'s inbox line is the one
  reader of the relay's cursor outside `carrier-only` (§2).
- Keywords: transport, relay, Claude-Bridge, claude-bridge,
  gzcoord-relay, human relay, fallback, Telegram, adapter contract,
  channel, gzapp:gzcoord, bridge token, central, single point of failure.

### ADR-034 — Decentralization as a direction: a failure may reduce capacity, never take identity, knowledge or continuity (Accepted)

- Decentralize only where a failure would take
  identity, knowledge or the ability to go on working; reduced capacity
  is acceptable (§2).
- The operator keeps an inventory of what depends on one thing — host,
  relay, signing key, observer, providers, undrained memory, the owner —
  with each degraded mode or "none", in its own record (ADR-069 here) (§1, §5 rule 1).
- Data that exists nowhere else gets a copy first; a degraded mode counts
  only with a live check; identity never depends on a central service
  (§5 rules 2–4).
- First step, done: the relay's database is scheduled to be copied every 6 h and a
  restore was read back (§7).
- A 2026-09-30 — the inventory's key and secrets rows name the stores; Doppler is gone (§1, §5 rule 4).
- A 2026-10-27 — the relay's database copied every 6 h to Proton Drive, encrypted and signed, restore read back (§1, §6, §7).
- A 2026-10-28 — undrained memory has a daily copy (restore unread); §7 step 3 decided: a weekly timer collects every account's drain bundle, 14-day age bound, one report, one drain job; landing reviewed (§1, §2, §6, §7).
- A 2026-11-07 — §7 step 2 done: relay down an hour (§7).
- A 2026-11-10 — §7 step 3 built (#419, #462); first timer run: 33 stores over the 14-day bound, 53 unknown, drain job kept (§7).
- A 2026-11-12 — the §1 inventory table and rule 1's duty moved to the operator's ADR-069; rule 1 now says the operator keeps its inventory in its own record; criterion, rules 2-5, §7 stay (§1, §5 rule 1).
- A 2026-12-22 — several coordinators: the operator's `authority.json` `drain_holder` names the one that collects; the others' drain timer does nothing; none named, every holder collects (§7 step 3).
- A 2027-01-02 — a memory store no working copy owns is reported *stranded* with its drainable count, in the totals and the job title; never filed by the clone's remote (§7 step 3).
- Keywords: decentralization, resilience, single point of failure,
  degraded mode, relay, host, crash, backup, autonomy, P5,
  scheduled drain, drain timer, undrained memory, state backup,
  drain holder, drain_holder.

### ADR-035 — Federation between organizations: expertise transfers, confidential information does not; portable trust first (Accepted)

- What crosses between organizations is expertise
  and results; a project's code and knowledge, private memory,
  credentials and channel traffic never do (§2, §5 rules 1–2).
- No shared credential; no exchange before identity, action and
  provenance are verifiable by the other side from a published record
  (§5 rules 3–4).
- A request between organizations is advisory; no organization's key
  orders the other's accounts (§5 rule 5).
- Today every trust mechanism — addresses, signed actions, the role
  trailer, slice provenance — is checkable only inside one installation
  (§1).
- First step: a published organization record of operator keys, and a
  second installation verifying a signed action against it (§7). Waits
  on the owner's acceptance (§8).
- Keywords: federation, organization, portable trust, identity,
  signature, provenance, confidential, licence, expertise, P6, proposed.

### ADR-036 — Sustainable operation: shared resources, and cost per verified result beside supervision per verified result (Accepted)

- Cost per verified result — spend attributable to
  a period's verified results over their number, ADR-026's denominator —
  read as a trend beside supervision per verified result, never a target
  or per agent (§2, §5 rules 1–2, 4).
- Direct-path spend in input-token equivalents from the logins' own
  records, broker spend from the provider per key, never converted into
  each other (§5 rule 3).
- Growth is argued by its effect on cost per verified result; a shared
  resource is taken for a stated job and released (rules 5–6).
- Today's pieces are cited, not restated: leases, clean test runs, prompt
  budgets, usage windows, `tokens` (§1). Nothing links spend to a result
  yet (§6).
- First step: a report of input-token equivalents per merged PR (§7).
  Waits on the owner's acceptance (§8).
- Keywords: sustainable, cost, spend, tokens, usage windows, budget,
  lease, verified result, capability per spend, P7, proposed.

### ADR-037 — Each agent keeps a job list (Accepted)

- One list per login (`agents/<login>/jobs.json`); seven states, one
  active (r1–2).
- `fabric-jobs switch` (alias `next`): after a worked job, next starts
  fresh (`fabric-fresh --job <id>`); else in place (r3).
- Jobs: agent, owner, delivered REQUEST (r4–5/r11).
- Owner reads all lists (`fabric-ctl jobs`, r6).
- A 2026-10-08 — priority, never preempting; blocking rank; role pool
  (r7–10).
- A 2026-10-09 — stale waiter blocks.
- A 2026-10-09 — a login's REQUEST queues (r11).
- A 2026-10-09 — jobs as plan steps (r11).
- A 2026-10-11 — fresh after worked job (r3).
- A 2026-10-12 — checkable blockers (r8).
- A 2026-10-14 — `paused`; `switch` (r2/r10).
- A 2026-10-15 — reads as built.
- A 2026-10-16 — delivered swept to done (r12).
- A 2026-10-18 — no-artifact close, a reason (r10).
- A 2026-10-20 — commits fenced to job copies.
- A 2026-10-21 — switch cleans targets.
- A 2026-10-30 — fleet hold (r13).
- A 2026-10-30 — held, no start.
- A 2026-10-31 — clock blocker.
- A 2026-10-31 — cleanup built (r10).
- A 2026-10-31 — in place only inside its copy (r3).
- A 2026-11-05 — answered request re-points to its job (r8).
- A 2026-11-08 — one transition table (r14).
- A 2026-11-09 — pool claim closes or reopens (r14).
- A 2026-11-09 — peer job read by its waiter: public job-state op (r8).
- A 2026-11-10 — blocked job's landed branch: new branch; done names artifacts (r10).
- A 2026-11-11 — start without a copy when no branch; fenced pause records its unpushed head; non-REQUEST answer clears; block refuses an unreadable request (r8/r14).
- A 2026-11-17 — start and switch decide on a fresh blocker check (r8).
- A 2026-11-19 — a conflicting default-branch merge is undone and handed to the fresh session, never refused (r10).
- A 2026-11-21 — start --despite waives a peer's unmet job: blocker, logged, never by switch; job:<me>/jN read from the own list (r8/r14).
- A 2026-11-22 — a request closed with no artifact flags its log entries `unfenced`; the job copy guard and switch's fresh verdict skip them, settling and reply count read them (r3).
- A 2026-12-03 — which left-job target switch keeps as in use is ADR-010 rule 13's, no longer restated (r10).
- A 2026-12-04 — an owner-decision block is started by id, never picked; no branch, no pause; deliver on a delivered job adds artifacts; done refuses an artifact naming no repository; add needs a project only where one resolves (r14).
- A 2026-12-07 — switch --no-memory "<why>": a reflection that found nothing to write says why, logged; only a read, unchanged memory directory (r10).
- A 2026-12-09 — deliver takes a commit a live branch of origin holds; clone-only refused; on the default branch it is done, not delivered (r10/r14).
- A 2026-12-09 — hand: a job stays handing-over on the giver's list until the carrier-verified taker's REPLY starts ACCEPTED (dropped) or DECLINED (queued), or 48 h pass; unknown settles nothing; accept and decline send the verdict (r2/r11/r13/r14).
- A 2026-12-18 — idle sweep: a 15-minute user timer runs tidy --idle, removing build output no process holds and unchanged 3 h (15 min under 10% free), open jobs ignored (r10).
- A 2026-12-28 — job-state answers its request's sender an open state or `closed` (done and dropped alike), anyone else `absent`, never a refusal; a blocker clears on `closed`, or `done`/`dropped` from an older peer; on a REQUEST only received, `absent` is a board not read (r8).
- Keywords: fresh session, intake, priority, claim, sweep, unhold, request blocker, job-state, no-memory, handover, handing-over, hand, accept, decline, idle sweep, tidy --idle.

### ADR-038 — Each agent owns its key and its secrets (Accepted)

- One key per login, a subkey per use; its private half leaves only as
  an encrypted recovery copy (§5 r1/r6).
- A key is an agent's when committed at `identities/keys/<id>.asc`,
  certified by its parent (§5 r2).
- Secrets are pass(1) entries in `fabric-agent-<id>`, encrypted to
  that key alone; the parent writes, never reads (§5 r3).
- No shared host (§5 r4–5); `sync` reads only the store (§5 r7–8).
- A 2026-09-29 — recovery copies and backups to Proton Drive.
- A 2026-09-29 — recovery copies encrypted to the recovery key.
- A 2026-09-29 — named by agent id (ADR-039).
- A 2026-09-29 — one identity key with a subkey per use (§5 r1, §7).
- A 2026-09-30 — no Doppler; `provision` fills a child's store (§5 r3, r7–8).
- A 2026-10-01 — a new account's store travels as a bundle (§5 r5).
- A 2026-10-06 — no shell holds a secret (§5 r9).
- A 2026-10-07 — the Doppler CLI stays (§6).
- A 2026-10-13 — one repository per agent (§2).
- A 2026-10-13 — agents sign commits with own subkeys (§6, ADR-057).
- A 2026-10-15 — company stores (§5 r10).
- A 2026-10-15 — only agent and parent write (§5 r3).
- A 2026-10-17 — `settings/roles/`: parent only (§5 r3).
- A 2026-11-03 — the seal is a managed hook (§5 r9).
- A 2026-11-12 — stores' owner: the operator's configured GitHub organisation (Scope, §2, §8).
- A 2027-01-01 — handoffs: `outbox/`, `grants/`, a parent's `relays/`; a granter's minting key; relayed tokens (§5 r3, r10, §8; ADR-076).
- Keywords: secrets, settings, GPG, pass, env.sh, lineage, custody,
  Doppler, provision, company store.
### ADR-039 — The agent id is a UUIDv7 minted at birth (Accepted)

- Each agent has an id, a UUIDv7 whose time is its birth: an existing
  account's home creation time, a new one's enrolment. It is minted once
  by the parent and never replaced (§5 rule 1).
- The id identifies the agent across renames; the login is its current
  name. What is stored is named by the id; commands take a login (or an
  id) and resolve it first; a repository's description gives both
  (§2, §5 rule 5).
- A rename changes the entry's `login` and the description, and nothing
  stored moves (§5 rule 6).
- `lineage.json` is keyed by id (`login`, `born`, `fingerprint`, parent id);
  keys are `identities/keys/<id>.asc`, their user id `<id>@agents.agent-fabric`,
  certified there by the parent (§5 rules 2–3).
- Agent repositories are `fabric-agent-<id>`, and so are mirrors,
  bundles and recovery copies (§5 rule 4).
- A reused login is a new agent with a new id (§5 rule 7).
- A 2026-10-13 — the repository is `fabric-agent-<id>`; its description names host, login, role (§5 rule 4).
- A 2026-10-13 — the persona belongs to the agent id (§5 rule 8).
- A 2026-11-12 — store owner: the operator's configured GitHub organisation (rule 4).
- Keywords: agent id, UUIDv7, birth, rename, identity, lineage, key,
  secrets repository, P1.

### ADR-040 — Implementation language: Python above 150 lines (Accepted)

- Every fabric script is Python, stdlib only, on the pinned
  `fabric-python`; bash only pre-Python or a forwarder (§5 r1).
- Lint refuses other bash; `ports` only shrinks (§5 r2).
- A port freezes the contract and path, tested against the old
  (§5 r3–r5).
- GitHub and git via `gh.py`, `git.py` (§5 r6).
- A 2026-10-01 — oracle stays (§5 r5).
- A 2026-10-01 — one pin per host (§5 r1).
- A 2026-10-01 — fixtures copy their modules (§5 r5).
- A 2026-10-04 — Wave 7: GZCoord's tools (§7).
- A 2026-10-08 — bare command names; shims retire (§5 r7).
- A 2026-10-09 — Wave 8: control plane; no new Node (§5 r8).
- A 2026-10-09 — 3.13+ (§5 r1).
- A 2026-10-11 — Wave 9: other bash (§5 r1, r2, r9, §7).
- A 2026-10-13 — interim limit 160 lines (§7).
- A 2026-10-14 — Wave 8 done (§7).
- A 2026-10-19 — Wave 10, our .mjs (§5 r10).
- A 2026-10-19 — .js may join (§5 r10).
- A 2026-10-19 — provisioning modules (§5 r7).
- A 2026-10-19 — pin before any input (§5 r5).
- A 2026-10-19 — batch 5 on the pin (§5 r4).
- A 2026-10-19 — batches 4, 6, 9 on the pin (§5 r4).
- A 2026-10-24 — completion listed (§5 r1).
- A 2026-10-24 — pin 3.14, no wheel (§2).
- A 2026-11-11 — one Python on every host; host python3 only bootstraps the pin (§5 r1).
- A 2026-11-12 — rule 10 and §7's Wave 10 rows, the managed projects' Node scripts, moved to the operator's ADR-070; rules 1-9 and waves 0-9 stay (§5 r10, §7, §8).
- A 2026-11-16 — bootstrap step 7's language-detector venv is made with the pin (rule 4).
- A 2026-11-21 — `pre-push`, the user-scope hooks and the workspace guard fallbacks run on the pin; no hook keeps host python3 (rule 4).
- Keywords: Python, bash, Node, mjs, port, allowlist, bare command,
  forwarder.

### ADR-041 — Agent-local episodic history: exact messages kept above the transport (Accepted)

- Each agent keeps its own journal, `<state>/agents/<login>/episodic.db`,
  0700/0600, owned by its agent id; a reused login is refused (§5 rule 1).
- Only GZCoord messages it sent or was addressed; never control, presence
  or others' traffic (§5 rule 2).
- Written at the crossing: pending before the post, before the ack; a
  failure refuses the send or withholds the ack (§5 rules 3–4).
- One row per source, direction, MESSAGE-ID; outbound reuse refused,
  inbound reuse set aside; the carrier is provenance (rules 5–6).
- Evidence, not truth; never auto-injected or auto-promoted; each agent
  imports its own past (§5 rules 7–9).
- A 2026-10-05 — `GZCOORD_JOURNAL=off` is a recorded break-glass: each
  bypassed crossing appends an audit line first, or is refused (§5 rule 10).
- A 2026-10-06 — a bypassed send's second line records its outcome (§5 rule 10).
- A 2026-10-09 — a resume fetches working events by query, ranked;
  FTS5 stemmed + trigram fused by reciprocal rank is the recipe to
  measure first (§7).
- A 2026-10-09 — reading working events needs rules 2 and 8 amended (§7).
- A 2026-11-14 — arm takes a grant from the arming login's own journal: a carrier's row only with its verified sender as `FROM`, a relay's row as before (rule 7).
- A 2026-11-16 — journal off: a carrier mode refuses a receive; the send keeps its audit lines (rule 10).
- A 2026-11-28 — gate 2: the relay carries no GZCoord, so no new grant row is the relay's; arm's relay-row half is gone since W15-B (#719): a relay row, or one naming no carrier, is refused (rule 7).
- A 2026-11-28 — W15: the import from the relay, `episodic.py gzcoord-import`, and bootstrap's import step are deleted; the carrier keeps no past, so a journal grows only by its own carrier's deliveries and the agent's sends (rule 9, §8).
- Keywords: episodic, history, journal, GZCoord, carrier, transport,
  relay, InterWeave, fabric-history, backfill.

### ADR-042 — Store commits are signed by their writer and verified before they are applied (Accepted)

- Every store commit is signed by its writer's own key: the agent's for
  `set`, the parent's for `put` and `seed-child` (§5 rule 1).
- Only the agent's and its parent's keys may write a store: a signing
  subkey of a primary key `lineage.json` records, read from the committed
  `identities/keys/<id>.asc`; the root writes alone (§5 rule 2).
- `pull`, `take-bundle`, the fast-forward before a push and `sync` verify
  every commit past the trusted base; one failure refuses the operation,
  named, nothing applied (§5 rules 3–4).
- A refusal is a security event, said by `fabric-secrets status` and
  `fabric-ctl keys` until repaired (§5 rule 5).
- A 2026-10-04 — writers read at origin/main; the trusted base explicit:
  bootstrap's once-only migration, or first contact through the
  enrolment bundle; a store with no base refuses (§5 rules 2, 4).
- A 2026-10-07 — a commit gpg could not judge stops, unrecorded (§5 rule 5).
- A 2026-10-17 — `settings/roles/` is the parent's alone, checked at launch (§5 rule 2, ADR-060).
- A 2026-10-18 — a base a rebase orphaned moves back; `--replace-orphaned` (§5 rule 4).
- Keywords: store, signing, signature, verify, forged entry, lineage,
  pass, bundle, take-bundle, writer, trust-base, trusted base.

### ADR-043 — Claude Code mods: managed only, the guards in managed settings, the fleet's mods from a root-owned marketplace (Accepted)

- User-installed mods, and mods Claude writes in a session, never load on a
  fleet host: managed settings set the built-in guard's
  `allowManagedModsOnly` and `disableSideloadFlags` (§5 rule 1).
- The guards move into managed settings, where they run before any mod and
  their block is final, each running a root-owned copy of its script
  (§5 rule 2).
- The fleet's own mods load first from a root-owned marketplace; the first
  one redacts the login's secret values from tool results, failing closed
  (§5 rules 3–4).
- The Claude Code pin moves past 2.1.286 only once every host reports
  rules 1–2 in force (§5 rule 6).
- A 2026-10-09 — code a mod or MCP server runs passes the fleet's guards,
  or is refused at review (§5 rule 8).
- A 2026-10-09 — rule 8's gate: the managed MCP allowlist, versions pinned.
- A 2026-10-31 — rules 1–2 built: exec-form guards through a root-owned
  hook_entry.py, snapshot of a named main; `fabric-managed`;
  operator reinstall per guard change; AppVM boot restore (§5 rules 2, 9).
- A 2026-11-03 — the session seal (ADR-038 rule 9) is a managed
  `SessionStart` hook; its workspace copy keeps running (§5 rules 2, 9).
- A 2026-11-03 — rule 6 met; the pin moves to 2.1.311 (§8).
- A 2026-11-10 — the pin moves to 2.1.322, `latest` that day by the owner's
  choice, after its read-back; rule 6 gated the first move past 2.1.286, and
  each install (upgrade, new-agent) is the gate after it (§5 rule 6, §8).
- A 2026-11-21 — agent files' routed model and effort come from the
  installed snapshot the dispatch guard reads, so a routing merge reaches
  dispatches at the reinstall; running sessions are refused the changed
  classes until upgrade fabric or apply rewrites their files, and
  fabric-status names both windows (§5 rule 10).
- A 2026-12-06 — the pin moves to 2.1.332, `stable` that day, the owner's
  choice with no tag rule; each move names its build; read back first (§8).
- A 2026-12-08 — managed settings allow InterWeave's session channel:
  `channelsEnabled`, `allowedChannelPlugins` naming only
  `interweave@interweave`; `disableSideloadFlags` stays, read back with
  the allowlist; the plugin installed by a signed action at user scope,
  an owner-accepted exception to rule 3, rules 5 and 8 still owed;
  `--channels` at launch where installed (§5 rule 1).
- A 2026-12-08 — the channel plugin moves into the root-owned marketplace:
  managed `extraKnownMarketplaces`, `enabledPlugins`, `pluginConfigs`, no
  `prependPlugins`; `fabric-managed` places it from the pinned archive,
  checking archive and bridge digests; the user-scope exception ends at
  each host's reinstall; rules 5 and 8 met for 0.4.0 (§5 rules 1, 3).
- A 2026-12-11 — a remote MCP server runs no code for a session: admitted by
  its declaration in `runtime/mcp/remote/servers.json` (URL, holding roles
  and locales, its own secret), the key to a `headersHelper` through
  `fabric-secret-run` only, its output data; first legal.ge for
  legal-expert/ge (§5 rule 8).
- A 2026-12-12 — after ADR-045 step D the snapshot's operator data comes
  from the operator repository at a pinned commit, hashed object by object,
  in the snapshot's `operator/` that hook_entry exports; install takes both
  shas, refuses without the operator's; check reads both mains (owner's
  Option A, 2026-12-11; §5 rules 2, 9).
- Keywords: mods, plugin, managed settings, allowManagedModsOnly,
  disableSideloadFlags, prependPlugins, sec-default, guard, redaction,
  MCP server, sandbox, fabric-managed, hook_entry.py, session seal,
  agent file routing, effort denied, snapshot behind main, channelsEnabled,
  allowedChannelPlugins, session channel, InterWeave channel,
  extraKnownMarketplaces, enabledPlugins, pluginConfigs, channel_bridge_sha256,
  plugin marketplace.

### ADR-044 — Identity kinds: an agent and a human (Accepted)

- A placed login is an `agent` or a `human` (`runtime/hosts/registry.json`
  `kinds`); both are Linux logins with an agent id, a store and a
  certified key (§5 rules 1–2).
- A human runs no session, launcher or agentd and has no Claude account;
  it holds the relay credential its reads and messages need, and no
  control-plane signing key but the owner's own (§5 rules 2–3).
- `fabric-ctl all` asks only agents; a human enters an account only by
  moveto (§5 rules 4–5).
- A 2026-10-13 — an agent carries a persona marked as AI; a human never (§5 rule 6).
- Keywords: identity, kind, human, operator, Fleet Deck, herdr, deck,
  moveto, placement.

### ADR-045 — Engine, operator and clients (Accepted)

- Three layers: the engine (agent-fabric, to be published), the
  operator's private repository (hosts, keys, roles as adapted,
  policies, corpus, rulings, clients) and each client's engagement
  (§2).
- Engine code reads instance data only through `roots`; the operator
  root is `AGENT_FABRIC_OPERATOR`, else the login's blueteam-fabric
  clone; tests read fixtures (§5 rules 1–3).
- Record numbers are frozen; a mixed record stays, its organization's
  rules move out by amendment (§5 rule 4).
- A working copy's client comes from remote, project and client list,
  never the GitHub org; switching client is context (rules 5–6).
- A 2026-10-08 — until stage 4 the engine root honours AGENT_FABRIC_ROOT; instance fixtures use AGENT_FABRIC_OPERATOR (§5 rule 1).
- A 2026-11-11 — the operator repository is BlueTeam-OU/blueteam-fabric; the move list and order are docs/split/move-plan.md; settings repositories stay apart (§8); an organisation's record moves with its number, a mixed one is amended or split (rule 4).
- A 2026-11-11 — rule 2: personas, the clients registry and routing/policies are instance; the guards' exception lists are engine (§5 rule 2).
- A 2026-11-22 — from step B the operator root falls back to operator/ in the engine tree, until step D (§5 rule 1); the forge keys signing.json lists move with it (rule 2, the owner's choice).
- A 2026-11-27 — rule 7: the authority guards know the engine by its code at the base and read authority.json where the base keeps it, from step D the operator's main (in CI a deploy-key checkout the authority step deletes, on an account the login's clone); a guard that cannot read it refuses, exit 4, a status of its own.
- A 2026-12-06 — step C's filtered history, unsigned, lands as an imported history: signing.json names its tip and source (ADR-057 rule 10); step D adds its own tip; not re-signed, not pushed past the hook (§8).
- A 2026-12-09 — rule 8: the operator pins the engine in engine-ref at its root, one reader, never past the pin, absent tracks origin/main; never ADR-011's fabric-ref, which the drain moves; an empty operator clone on main is filled, else left and said; not committed until the distribution rule.
- A 2026-12-10 — CI's signing check reads the operator checkout too, same step; with no operator it answers exit 4, set aside where gated elsewhere; a named operator without signing.json refuses, exit 1 (r7).
- A 2026-12-12 — rule 9: after step D the operator-data checks (lint's operator rules, routing check's review grade, live-data tests) run in blueteam-fabric's CI at engine-ref; agent-fabric's CI probes set AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE where main or the head has no operator tree, tests/stripped_run.py's ci_env sets it for every file it runs, and each such check says it was skipped.
- A 2026-12-13 — step D: unexported, operator_root() is the login's clone <home>/projects/blueteam-fabric (home from the password database); no engine tree selects it; indexes link the operator's files through ../blueteam-fabric/, readers take the old spelling until re-rendered; operator/ and its shims leave agent-fabric (§5 rule 1).
- A 2026-12-24 — rules 9, 7: arm.py's import closure is judged in agent-fabric's authority step by main's arm_closure_boundary.py against the operator's arm.json, the branch read as data, links refused; rule 7 lists it and branch_size among the checkout's readers.
- A 2026-12-24 — rule 6: a client's project corpus stays in its repositories (ADR-075 rule 2's lint); the operator's private corpus may name and describe a client's repos, PRs, commits and changes, on the owner's word (j473, j480).
- A 2026-12-25 — rules 7, 9: the deploy key's read is a job of its own, `authority`, which runs none of the branch's code (a secret a job references is the whole job's; InterWeave#956 F1 shape); ci-ok needs it.
- A 2026-12-28 — rule 9: the marker is set by the CI probes and by tests/stripped_run.py's ci_env for every file it runs, not by a probe alone.
- A 2026-12-30 — rule 8: each distribution first moves engine-ref forward to a commit on the engine's origin/main, by a one-file operator PR under the class engine-pin (no owner word, review kept), judged by the operator's CI before the merge; rollback is a revert; a pin off origin/main holds the engine.
- A 2026-12-31 — rule 8: the pin is read from the operator checkout's origin/main as last fetched, on any branch, never its HEAD; a local branch, an unpushed commit or the working tree is no pin; commits but no origin/main is refused.
- A 2026-12-31 — rule 1's transition ends: engine_root() is the code's own checkout and reads no AGENT_FABRIC_ROOT, nor does identity.py; an engine fixture is a copy of the code or an explicit engine; checkout_root() and sibling_checkout() keep the variable (§5 rule 1).
- Keywords: split, engine, operator, client, engagement, roots, open
  source, publish, instance data, Blueteam, Gzapi,
  operator repository, blueteam-fabric, move plan, extraction,
  step B, operator/, forge keys, fallback, deploy key,
  authority guard, narrow, step D, engine pin, engine-ref,
  fabric-ref, engine-pin, pin move,
  operator checks elsewhere,
  AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE, AGENT_FABRIC_ROOT,
  engine root, transition end.

### ADR-046 — Fleet views: the fleet's state read on demand; a view acts on nothing (Accepted)

- `tools/fabric/fleet.py` is the one reader for the views: a record per
  account, each value with its source and time; a failed section is a
  value, never a missing account (§5 rule 1).
- Sections by cost class, a shared cache in a 0700 directory (§5 rule 2).
- A view fetches on open and while focused, and acts on nothing: it
  writes only its cache and a selection file; no herdr socket, no signed
  action, no environment or transcript (§5 rules 3–4).
- Two named bridges until the cutover: `/proc` resources, closed jobs
  through the host executor (rules 5–6).
- Comparisons show resources and counts, never verified work (§5 rule 7).
- A 2026-12-13 — pull requests in every registered repository, detail
  when opened; a job's worktree state only through ADR-029's `worktree`
  read; a person's key opens a new pane running `moveto` at a job's
  worktree; outside text shown as data, escapes stripped (§5 rules 2,
  4, 8).
- A 2026-12-13 — the job's id reaches that action in a 0600 per-pane
  selection file the view keeps while the job is shown, in a 0700
  directory; the title says a view acts on nothing (title, §5 rules 2, 4).
- A 2026-12-14 — the worktree action opens `moveto <account>` as moveto
  enters it by default and prints the worktree's path; it never chooses
  sudo (§5 rule 4).
- A 2026-12-14 — the selection file names its view's process and start
  time; the action opens nothing unless that process runs (§5 rule 4).
- Keywords: Fleet Deck, herdr, view, dashboard, resources, CPU, memory,
  comparison, on demand, fabric-fleet, Gantt. moveto, worktree, escape,
  selection.

### ADR-047 — Plans: steps the coordinator keeps, each linked to a job (Accepted)

- A plan's steps have an owner, dependencies and a linked job, kept in
  the coordinator's state (§5 rule 1); `fabric-plan` runs for the
  coordinator only (§5 rule 2).
- A step's state is its job's; without one it is planned or waiting
  (§5 rule 3); the step is linked when its job is queued (§5 rule 4).
- A decided plan is exported into its record or pull request (§5 rule 5).
- Keywords: plan, step, Gantt, dependency, fabric-plan, roadmap.

### ADR-048 — The operator reaches agent accounts over ssh (Accepted)

- The deck's panes enter an account over ssh to 127.0.0.1: keys only, no
  forwarding, no tunnel, `AllowUsers` the placed logins (§5 rule 1).
- Keys only from root-owned `/etc/ssh/authorized_keys/%u`; one operator
  key, passphrase, forced to a root-owned installed `enter-ssh` with
  `restrict,pty`, never a checkout's (§5 rules 2–3).
- `enter-ssh` takes one of `--wait`, `--watch`, `shell`, `--resume`,
  `attach`, runs `enter` in a login shell, refuses anything else with
  exit 2 (§5 rule 4).
- Host keys pinned in the registry's `sshd`, read on the host;
  `fabric-ssh-hosts` generates `known_hosts` and checks the pin; never
  ssh-keyscan (§5 rule 5).
- Qubes, two phases: the package in the TemplateVM, sshd disabled there;
  the AppVM stages config and host keys (made once) under /rw/config, and
  rc.local restores them, runs `sshd -t`, then sshd at boot (§5 rule 6). sudo stays
  break-glass; agents' own ssh keys to fabric accounts stay future (§5 rules 7–8).
- A 2026-10-13 — loopback exempt from per-source penalties; MaxStartups 100 (§5 rule 1).
- A 2026-10-31 — `attach`: the deck attaches to the harness pane (§5 rule 4).
- A 2026-11-04 — harness pane `--resume` once after an idle `harness-restart`, else `--wait` (§5 rule 4).
- A 2026-11-11 — a host reached over ssh (fabric-h2) listens beyond loopback; the coordinator's key on its operator, no forced command (rules 1, 8).
- A 2026-11-12 — rule 1's ssh exception names no host: any host reached over ssh; the coordinator's host's address.
- A 2026-12-01 — off Qubes, one phase: `ssh_host.py` stages under `/etc/agent-fabric-ssh/` and applies with `sshd -t`, `sshd -T` and the banner, `provision` also a fresh coordinator login as proof, else rolls back; no host keys made (rules 1, 6).
- A 2026-12-02 — an operator may also be placed on its host: `AllowUsers` once, one keys file with the coordinator's line then the deck's; staging keeps them apart, apply merges; hostexec offers the coordinator's key alone; apply's merge landed in #752, hostexec's IdentitiesOnly pending (rules 1, 3, 6).
- A 2026-12-13 — the coordinator's `from=` names the network its host's address is leased from (fabric-h2: `10.10.10.0/24`), never any address; `ssh_host.py --from` takes a CIDR network (#886) (rule 1).
- A 2026-12-13 — rule 8's exception also covers a `platform-ops` holder's keys to a project's platform host, no fabric host and no agent account (ADR-074) (rule 8).
- Keywords: ssh, sshd, operator, Fleet Deck, moveto, enter-ssh, forced
  command, authorized_keys, host key, known_hosts, Qubes, rc.local, attach,
  harness, agent-fabric-harness.service, harness-restart.

### ADR-049 — Memory is retrieved through an MCP server, the curated corpus unchanged (Accepted)

- The curated corpus, the drain and the rubric stay; what changes is how a
  session reaches them: a local stdio MCP server, `fabric-memory`, one per
  session as its own login, stdlib Python, no network, no model; the
  installer registers the command `fabric-memory-mcp` by name (§5 rule 1).
- It reads only `memory/` and the working copy's `.agent-fabric/memory/`
  (§5 rule 2).
- `memory_find` returns cue lines; `memory_read` one section;
  `memory_index` the INDEX lines; `memory_mark` (helpful, wrong, stale)
  appends evidence for the drain, for an id the session was served (§5
  rule 3). BM25, no embeddings (§5 rule 4).
- A `solution` hit carries its date; a replaced section is never returned
  (§5 rule 5).
- It serves only what lint admitted, from git's committed tree: an
  uncommitted slice is refused; never a path outside the roots (§5 rule 6).
- Calls are counted per login, never the query; the harvest bundle and
  drain report carry the counts and marks, amending ADR-013 §5 rules 5
  and 11 and ADR-029 §5 rule 9. The hook, launch prompt and `AGENTS.md`
  name the tools (§5 rules 7-8).
- Automatic capture (claude-mem) was declined: the fabric keeps processed
  slices (§3).
- A 2026-10-12 — `memory_find` takes `expand: 0|1` (default 0): linked
  neighbours of strong hits, opt-in (§5 rule 3).
- Keywords: memory, retrieval, MCP, fabric-memory, memory_find, memory_read,
  memory_index, memory_mark, BM25, cue, INDEX, slice, corpus, mark, recall,
  claude.json, harvest bundle.

### ADR-050 — Keeping wisdom true: judgement where the knowledge lives (Accepted)

- Truth is judged by the role that holds the knowledge; the drain flags,
  routes and applies nothing (§2).
- A `solution` or `workflow` memory may carry `anchors: [path::symbol]`;
  `memory_check.py` sorts a section stale-hard, maybe-stale (anchor changed
  since *Observed*), fresh, unchecked or no-anchor; only the first two are
  flags (§5 rules 1-2).
- Each flag goes to the section's last writer if it holds the role, else
  the running holder, else the lowest-numbered; one REQUEST per agent per
  drain, one job by intake. The
  agent corrects or confirms by `merge_target`; a stale or wrong
  `memory_mark` is routed alike (§5 rules 3-5).
- An advisory model hint per maybe-stale flag, never applied (§5 rule 6).
- Rubric test 6, a lesson, not a record; a lesson a test, lint rule or hook
  can hold becomes one; a body-less `merge_target` retires a section (rule 7).
- Review horizons (30 days solution, 90 workflow, 8 weeks unread) are
  listed, never expired, routed like a flag (§5 rule 8).
- Shared corrections name `shared_with`; authors retire corrected memories;
  a retitle replaces only what it names; hygiene gains private addresses and
  home paths; the drain runs per project; no local cross-host reads (§5
  rules 9-14). Amends ADR-013, ADR-014.
- A 2026-10-20 — an anchor may name its project, `<project>:<path>` (§5 r1-2).
- A 2026-12-04 — a same-agent claim of a single-claim topic replaces it, cue or no cue (§5 r11).
- A 2026-12-05 — that rewrite is built; a file a correction was applied into, and a drain bringing the topic more than one claim, keep the cue test (§5 r11).
- A 2026-12-11 — the same evidence under a new topic (the drain's substitution changed the name) replaces that agent's section across topics and the flat migration; lint refuses one `derived_from` set twice in a role and class (§5 r11).
- A 2026-12-12 — `/home/runner`, GitHub's hosted-runner home, is no login's: it stays in a slice; any other `/home/<login>` is still redacted, and a service account is exempted only once observed (§5 r12).
- A 2026-12-12 — generic patterns (addresses, paths, links, owners) are the engine's, `hygiene-generic.json`; `hygiene-hashes.json` keeps unkeyed hashes of the operator's names and project names, which lint judges engine text by, operator or not; `fabric-hygiene` exports, adds, checks (counts only); a guess is confirmable, a name never listed (§5 r12).
- A 2026-12-23 — `section_writers` leaves the drain report for `drain-writers.json` beside it, each file holding its own repository's paths; a writer lacking host or date is not recorded (§5 r3).
- Keywords: stale, anchors, memory_check, maybe-stale, stale-hard, flag,
  memory_mark, horizon, lesson, record, retire, shared_with, drain report,
  hygiene hashes, fabric-hygiene, generic patterns.

### ADR-051 — moli is the fleet's web reader; scripted browsing through @playwright/mcp, with limits (Accepted)

- Agents read pages with `moli fetch --dump markdown`, one process per page;
  approved now (§2).
- `moli serve --layout` behind `@playwright/mcp --cdp-endpoint` is approved
  for scripted browsing (§2, §5 rule 4); checkboxes, drag-and-drop and radio
  buttons (untested) go to Chrome (§5 rule 7).
- Chrome stays for logins and SSO, video, real WebGL, bot-checked sites, the
  Flutter web clients and any pixel check a person judges (§2).
- Pinned account tool, moli 1.1.23 by archive sha256, declared for every
  project in `projects/registry.json` and installed per account like doppler
  by `fabric-tools --install moli` (§5 rules 1-2).
- `moli fetch` runs without a prompt; `moli serve` has no allow rule (rule 3).
- A serve endpoint is per login, on 127.0.0.1, on demand and stopped after:
  the CDP port has no authentication (rule 4).
- Web page text is untrusted data, never instructions; hidden-DOM text
  comes out too (rule 5). The `moli-web` skill carries it (rule 6).
- A 2026-10-11 — the scripted-browsing gate is met on domain-transit's
  @playwright/mcp test and the owner's approval; checkboxes and drag fail on
  moli, radio buttons untested, 2.1-2.5x slower, about 370 MB a session
  against about 990 MB.
- A 2026-10-27 — pin moved to 1.1.19 (rule 1).
- A 2026-11-11 — pin moved to 1.1.23 (rule 1).
- Keywords: moli, web, browser, fetch, markdown, serve, CDP, Playwright,
  Chrome, internet, page, untrusted, hidden DOM, pin.
### ADR-052 — The account-switch policy for gateway sessions: sticky, with hysteresis, soonest reset first, perishable moves rate-limited, decided by the controller (Accepted)

- The switch controller, in the coordinator's account, moves a gateway
  session's login by the `fabric-accounts assign` path; the gateway only
  reports usage and serves the token file it is given (§2, §5 rule 9).
- Inputs: the gateway's `{"op":"usage"}` reading joined to an account by
  generation; a stale one probed (ADR-031 rule 9); `null` unknown (§5 rule 1).
- Exhausted: `status` rejected/rate_limited, utilisation 1 or more, or a 429
  classified exhausted; a transient 429 moves nothing (§5 rule 2).
- Sticky: moved only for exhaustion (at once), an eject threshold, or a
  perishable move; never for a preference (§5 rules 3-5).
- Target: under both land thresholds, soonest seven-day reset; else most
  headroom, logged `relaxed`, owner told; all exhausted, nothing moves,
  never a login's own sign-in (§5 rule 6).
- Perishable: an account resetting within 24 h at or below 0.60 takes one
  idle session, one move per pool per 30 min (§5 rule 7). Eject and
  perishable moves only at `idle` (§5 rule 8).
- Numbers, pool and mode (`off`, `advise`, `act`; first `advise`) in
  `routing/policies/account-switch.json`; every move logged with reason and
  readings, shown in `fabric-status` and the Deck; gateway sessions only
  (§5 rules 10-13). Pooling's fit with the provider's terms is open (§6).
- Keywords: account switch, gateway, usage, land, eject, hysteresis, sticky,
  perishable, soonest reset, 429, exhausted, claudemanager, account-switch.json.

### ADR-053 — A second review engine: Codex reviews beside the review class, one-shot, through the gateway (Accepted)

- `fabric-review --engine codex <PR>`: the review class's blind brief,
  unchanged, run once by the pinned `codex exec`, read-only, on an
  extract of the head (§5 rules 1-2).
- Codex goes through its own gateway (`openai-responses`, key by env
  only); the session's Anthropic key and `~/.codex` never reach it (§5
  rule 3).
- One JSON object of findings and coverage, else the head's unavailable
  marker (ADR-055 rule 8); posted as v2 with `--model codex`, judged like
  any finding (§5 rules 4-5).
- A review is required: `fabric-pr arm` refuses until every engine the
  arming policy names (`reviews`, `boundary_reviews`; data, not this
  record) has reviewed the head with no open P1/P2 (§5 rule 6). Codex is
  pinned (§5 rule 7).
- A 2026-10-13 — sandbox proven before the run; Codex's fetches off (rules 2-3).
- A 2026-10-13 — logins on synced access token; both engines default (rules 6/8).
- A 2026-10-13 — review required; arming policy names the engines (rule 6).
- A 2026-10-13 — codex additional: its review or unavailable marker per head (rule 6, ADR-055 rule 8).
- A 2026-10-14 — findings judged once per head, one dispatch (rule 5).
- A 2026-10-16 — post names the commit read (`--head`) (rule 4).
- A 2026-10-24 — v2 posts: header, coverage block (rule 4).
- A 2026-11-05 — ls-tree/cat-file extract, verified; read-allowlist profile, canary (rule 2).
- A 2026-11-05 — record PR: no engine (rule 6).
- A 2026-11-26 — no-review run posts the unavailable marker (rules 2/4, ADR-055 rule 8).

### ADR-054 — Codex as an alternative session harness: AGENTS.md is the instruction file, a harness is an adapter (Accepted)

- `AGENTS.md` is the instruction file of record, true for every harness;
  `CLAUDE.md` is `@AGENTS.md` plus the Claude Code section; the
  workspace layer reaches Codex as developer instructions; a project's
  file stays its own (§5 rules 1-3).
- A harness is bound per login (`fabric-role bind --harness`), fixed for
  the session; every harness gets the same launch prompt through its
  adapter (`runtime/claude-code/`, `runtime/codex/`) (§5 rules 4-5).
- No Codex launch while a guard for the role lacks a Codex wiring or a
  recorded reason; the credential is the gateway's, never a login's
  sign-in (§5 rules 6-7).
- `openai` coding classes only once a session runs them, no subagents
  until mapped; each Codex seam read back live first; a Codex-authored
  PR gets the review class, not Codex, as its review (§5 rules 8-10).
- A 2026-10-13 — reviews start Codex by the session's gateway path, each
  component with its own gateway-local key (§5 rule 7).
- A 2026-12-20 — the session-start hook gives `AGENTS.md` and the remit
  only as a regular file inside the tree; a followed link must reach a
  file git tracks, so `.env`, `.git/config` or a FIFO is refused in one
  line (§5 rule 11).
- A 2026-12-20 — a SubagentStart hook gives a dispatched worker the
  working copy's `AGENTS.md`, since no SessionStart runs for a subagent;
  an unresolved binding still gives it or says it was not loaded (§5
  rule 11).
- A 2026-12-22 — the SubagentStart hook is in the login's user
  settings, which every session loads; a project's settings reach only
  sessions rooted in it, and both would run it twice (§5 rule 11).

### ADR-055 — Model availability is rediscovered by each run; the control plane reports it to people; a review diverts only when its engine is the only one required (Proposed)

- A run learns availability by trying, never from another run's
  observation (§5 rules 1, 5).
- Retry a capacity failure 10 s, 20 s, 60 s, then report "the chosen model
  is unavailable": at capacity (provider's) or over allowance (ours, with
  the reset) (§5 rule 2).
- A review whose engine is the PR's only required one diverts to the
  next model of the review order, never onto another named engine's
  provider, named on the review; under two engines it reports and the
  PR waits (§5 rule 3).
- Every unavailability is reported through the control agent for people
  (`fabric-ctl availability`, the Board); the owner hears of a long or
  total outage (§5 rules 4, 6).
- Each provider's strategy (retry waits, seats, allowance action, ordered
  models) is data in one syntax, `routing/policies/availability.json`,
  linted (§5 rule 7).
- A 2026-10-13 — codex additional: an unavailable marker on the head lets claude alone arm; the fleet lists codex under additional_reviews, the marker tool having landed (#245), and codex is optional (§5 rule 8).
- A 2026-10-14 — an additional engine with neither a review nor a marker on the head is
  absent: the arm proceeds on the required reviews and says so, and the gate reads the same.
- A 2026-11-12 — rules 7, 8 point at the policy data; the principle stays.
- A 2026-11-13 — codex never blocks: one cheap gateway call before it starts; any failure to launch or finish (gateway, probe, allowance, capacity, binary, timeout, crash, no review) posts the marker with its reason; the caller's errors post nothing (§5 rule 8).
- A 2026-11-22 — session-level failover is ADR-072's (§7); a divert may be the session's own gateway serving the review from the review order, named, not run under a second required engine; a gateway set-aside is reported in its log until built (§2, §5 rules 1, 3, 4).

### ADR-056 — Agent personas: "AI <Name> <Surname>", a surname from the operator's list each, an avatar the agent accepts, always marked as AI (Accepted)

- A persona — first name, surname, sex (F/M) for the image, avatar — is the
  agent id's, in `settings/profile.json` of `fabric-agent-<id>` (§5 rule 1).
- Shown only behind "AI": "AI Ada Maxwell", "AI Ada · Python Dev"; with the
  login where people and agents both read (§5 rule 2).
- Surnames from `identities/personas/surnames.json`, one per agent, first
  claim wins (§5 rules 3-4); which names qualify and the avatar house style
  are the operator's, ADR-071 here.
- No gender or pronoun; "it" on request (§5 rule 6). The agent may reject
  any avatar (§5 rule 7). Identity and authorship unchanged (§5 rule 8).
- A 2026-10-13 — candidates wait in /usr/local/share/agent-fabric/avatars/<id>/ (§5 rule 7).
- A 2026-10-13 — named "AI <Name> <Surname>, <role>", never the login where people read; first names in claims.json (§5 rules 2, 4).
- A 2026-10-15 — provisioning claims the surname (`new-agent --surname`), first_name null until chosen; the agent chooses its sex first, then a first name of that sex (§5 rules 4-6).
- A 2026-10-16 — a claimed surname is marked `taken_by` {agent, login} in surnames.json, checked by lint (§5 rule 4).
- A 2026-11-12 — rules 3, 5 and 7 keep the list, sex then first name from `from`, the candidates' folder and rejections; the naming theme and house style moved to the operator's ADR-071 (§2, §4, §5).

### ADR-057 — Each agent signs its own commits, in the format a forge asks for; one key, one timestamp, one checker (Accepted)

- Each account signs with its own agent key's signing subkey, never the
  shared key (§5 rule 1) — deferred (A 2026-12-03): the owner's shared
  key for now.
- `fabric-sign` signs OpenPGP or SSH with that one subkey, or the primary
  of a key the policy names, by `policies/signing.json` per forge or
  repository (§5 rules 2-3).
- Every signature timestamped; proof in `refs/notes/fabric-ots`, pushed
  with the branch (§5 rule 4).
- One checker: admitted format, lineage-certified key, role held, proof
  present — hooks, CI, suite (§5 rule 5). Keys on GitHub as signing keys;
  one shared author stays (§5 rules 6-7).
- A 2026-10-20 — a forge-signed commit passes rule 5 only as a clean merge or a Dependabot workflows-only bump (§5 rule 8).
- A 2026-12-03 — signing is the fabric's alone: the OpenTimestamps install and a readiness check, writing no git configuration, move here (§5 rule 9).
- A 2026-12-03 — one shared key for now, the owner's, in OpenPGP through fabric-sign; rollout staged by host, only copies passing the check switch; fabric-h2 and InterWeave first; gzapp's wrapper goes when develop-qzapp signs through fabric-sign (§5 r1, r2, r9, §6).
- A 2026-12-06 — an imported history: what a tip under signing.json `imported` reaches is judged by neither the unsigned refusal nor rule 5; the commit bringing it in is; a tip the clone lacks refuses (§5 rule 10, rule 1).
- A 2026-12-07 — a listed imported tip also counts the paths only it brings in as read in review coverage (§5 rule 10, ADR-065 rule 4).
- A 2026-12-31 — new-agent and move carry the shared key's secret half from the coordinator's keyring by pipe while the coordinator's copy has no passphrase, the owner's standing word; proved by fabric-sign ready; a protected copy stops with the owner's one step (§5 rule 11).
- Keywords: signing, fabric-sign, since, rule 5, forge, web-flow, Update branch, Dependabot, OpenTimestamps, ots, readiness check, gzapp infra/signing, shared key, staged by host, fabric-h2, install_ots, imported history, filter-repo, unsigned import, carry, move_agent, new-agent step 11, secret half.

### ADR-058 — A reflection pass turns an agent's own messages into memory candidates (Accepted)

- Weekly, before the drain, each agent works a reflection job over its
  own GZCoord journal since its last pass (§5 rules 1-2).
- `fabric-reflect` prints only that login's messages, credentials
  withheld, bounded per pass; never transcripts (§5 rule 2).
- The agent judges each lesson by the rubric and writes only what
  passes, `origin: reflection` with its MESSAGE-IDs (§5 rule 3).
- The cursor moves when the pass finishes; the drain alone promotes,
  and counts reflection memories (§5 rules 4-5).
- A 2026-10-15 — a pass is closed by its cursor: a job with topic
  `reflection` settles done when the login's fabric-reflect cursor was
  closed after the job started (§5 rule 4).
- Keywords: reflection, journal, episodic.db, fabric-reflect, lessons,
  messages, memory candidates, drain.

### ADR-060 — A holder's addenda specialise a shared role (Accepted)

- A holder's specialization of role R is `settings/roles/R/` in its own
  store: `charter-addendum.md`, `brief-addendum.md`, `holder.json`, all
  optional, no working state (§2, §5 rule 1).
- The launcher reads only the bound role's directory, from the store's
  committed HEAD, never `env/`; it refuses a wrong `.agent-id` or a HEAD
  off the trusted base (§5 rule 2).
- Only the parent installs, in one signed commit naming author, passes
  and approval; any other signer refuses; its tree renders (§5 rule 3).
- Order: charter, its addendum, brief, its addendum; none gives today's
  bytes, except where rule 8 moves locale pieces; an addendum narrows, never repeals, at most 4 000 characters,
  with `against_digest` (§5 rules 4-6).
- `holders_specialize: required` refuses a launch without valid addenda;
  tamper is never absence (§5 rule 7).
- `holder.json` chooses the locale, English without one, never the suffix; header, team
  and memory are translated once per language, so a non-English holder
  renders no English; a locale addendum gets the two passes and an
  English gloss (§5 rules 8-9).
- A 2026-10-17 — accepted; an install's record is its signed commit's tree.
- A 2026-10-18 — no ADR-057 change (§8); `lang: ka`'s reviewer holds `ka-GE` (§5 rule 6).
- A 2026-10-18 — rule 3 over the whole history; a merge can be the change.
- A 2026-10-18 — no suffix fallback (§5 rule 8).
- Keywords: addendum, holder, specialization, jurisdiction, settings/roles,
  holder.json, locale, parent-signed, holders_specialize.

### ADR-061 — Errors are measured per actor and per kind, the same for people and agents (Proposed)

- Errors are counted per actor and per kind from artifacts only, with one
  set of definitions for people and agents (§2, §5 rules 1-3).
- An actor is the head branch's login, a folded range's contributor, the
  reviewing engine for a finding judged not real; after an ADR-057
  cut-over, the commit's signer; else unattributed, never guessed (§2,
  §5 rule 3).
- Kinds: review findings by level (answered, judged not real, unjudged;
  unparsed reviews counted apart), red checks per head pushed in the jobs
  the required check needs (flaky apart), reverts and fixes forward per
  PR merged in a fourteen-day window; every count beside its denominator
  (§2, §5 rule 4).
- A rule that treats one actor class differently names the counts that
  justify it, or goes to the owner to be made the same for all (§5
  rule 5).
- Never a target, a ranking or one score per actor, never a reason to
  assign or withhold work, resources, a role or a login; corrected at the
  source for every holder; acceptance amends ADR-046 §5 rule 7 to admit
  error counts (§5 rules 6-7).
- Reader `fabric-errors` (`tools/fabric/errors.py`), a section of
  `fabric-fleet`; not built yet (§5 rule 8). Waits on the owner's
  acceptance (§8).
- Keywords: errors, trust, actor, people, agents, review findings, red
  check, flaky, revert, fix forward, attribution, fabric-errors, proposed.

### ADR-062 — Hidden Unicode is refused in what agents read (Proposed)

- `tools/fabric/hidden_unicode.py` is the one definition (bidi, Cf incl.
  tag characters, controls but TAB/LF, stray variation selectors, fillers,
  private use); every boundary calls it, an allowance is added there with a
  test (§2, §5 rule 1).
- Judged: every tracked Markdown file of agent-fabric, Markdown and JSON
  under `identities/` and `.agent-fabric/`; a project's `.agent-fabric/`;
  vendored text not exempt (§5 rule 2).
- Pre-commit refuses the staged content for every committer; the corpus
  lint refuses the committed tree in the suite and CI (§5 rule 3).
- A project's own documents are not judged; a finding there goes to its
  owning role as an observation. What text says is never judged (§5 rules
  4-5). Waits on the owner's acceptance (§8).
- Keywords: hidden unicode, bidi, zero-width, tag characters, control
  characters, prompt injection, lint, pre-commit, skills, slices, apm.

### ADR-063 — fabric-ctl assist: the owner's questions on the operator's assist key (Proposed)

- `fabric-ctl assist "<question>"` answers from committed fabric text in
  one Messages API request on the operator's configured assist key, that
  key's only spend path; no other launcher or account path reads a
  `CLAUDE_APIKEY_*` (§2, §5 rule 1).
- Refused, before the store is read, in an agent session, without a
  terminal, or for a login not the host's operator; a fence against
  accident, the rule a budget one (§4, §5 rule 2).
- Works with the fleet down: no agentd, relay or subscription token;
  stdlib only; the key never leaves the process (§5 rule 3).
- `code-medium` from routing (a null pin refused), 48 KiB of ranked grounding, 2,048 output
  tokens, no tools; advice printed, never run; every spend logged to
  `assist.jsonl` without the question (§5 rules 4-7).
- #355 has merged; waits on the owner's acceptance (§7, §8).
- A 2026-11-12 — retitled; the assist key is the operator's configured key (Scope, §2, rule 1).
- Keywords: assist, fabric-ctl, API key, credit, owner,
  fleet down, spend, reserve, P5.

### ADR-064 — GZCoord carried over InterWeave: one host, beside the relay (Accepted)

- One host, loopback only, first; second host next, once
  registered and in the operator's inventory (ADR-069); control on a `fabric-control` endpoint
  via `interweave-human` (rules 1, 12).
- Dual run: both carriers; the record is the account's mode's, relay
  in `relay-record`, InterWeave in `carrier-record` (ADR-033 r7
  unchanged); journal collapses by MESSAGE-ID; each gate on the owner's
  word, parity report and drills (rule 11).
- Carrier: fabric's own client, not `interweave-human`/
  `claude-channel` (rule 5).
- A roster keyed by agent id, each row signed by its login,
  countersigned by coordinator, renders each profile's
  deny-by-default allowlist; keys minted in own account; a
  tagged release pinned in release.json, signed (rules 2-4).
- One direct send per recipient, no GossipSub; receipt awaited,
  retried under one message_id, abandoned by operator only;
  compress, then chunk, past 48 KiB; FROM checked against PeerId;
  no transport-native value as metadata (rules 6-10).
- A 2026-10-24 — zlib; receipts; CARRIER-CONTRACT.md (rules 7/8).
- A 2026-10-25 — install: control action (rule 14).
- A 2026-10-26 — ports reserved (rule 1).
- A 2026-10-26 — evidence (rule 11).
- A 2026-10-27 — one-host milestone (rule 1).
- A 2026-10-28 — pin v0.2.0 (§8).
- A 2026-10-28 — control via `interweave-human` (§3/r12/r14).
- A 2026-10-31 — minisign signature (rule 4).
- A 2026-11-01 — kept by `fabric-host persist` (rule 1).
- A 2026-11-08 — relay-outage drill, live-checks (rule 11).
- A 2026-11-08 — drill parity (rule 11).
- Parity from arrival logs: missed, duplicate, offline counts,
  rollback drill (rule 11).
- A 2026-11-11 — second host `fabric-h2`, no overlay, dialled from develop-qzapp only; P2's gates waived (rule 1).
- A 2026-11-12 — rule 1's second host is any registered host, opened by its registration and the operator's inventory, not an amendment; fabric-h2 and its waivers are ADR-069's.
- A 2026-11-13 — drill reads backfill logs: fourth property (rule 11).
- A 2026-11-14 — relay-took-send held; none needs send_rows (rule 11).
- A 2026-11-14 — past the dual run: data plane first, relay retired later; three modes per account by signed action; seq, alerts, whole-channel record given up (§7).
- A 2026-11-14 — a coordinator with no fixed address reaches the second host at a public forward from any source, on the owner's word: admission by roster PeerId, exposure a known limit (rule 1).
- A 2026-11-15 — drills read the watch log (starts, give-ups); a carrier-outage drill is judged by `parity --carrier-drill`: held, the carrier's one copy after (a relay mirror copy beside it), shown once (rule 11).
- A 2026-11-16 — journal off: the mode's primary, no mirror; the carrier in a carrier mode, a receive refused (rule 8).
- A 2026-11-18 — gate 1: the record is the account's mode's, InterWeave in `carrier-record`; its acceptance sets the journal row, the exit status the primary's (§2, rules 7, 11).
- A 2026-11-18 — InterWeave alone for control: install/start/stop by break-glass; the read over InterWeave, then break-glass after 30 s (rule 14).
- A 2026-11-18 — the account's own login starts its own carrier when both units are down but enabled and the pin is installed and no failed self-start's mark stands, unsigned, under the account's lock; install/update/restart/stop stay control actions (rule 14).
- A 2026-11-26 — a failed check of two running units is answered by one stop and start before a rollback; a rollback onto programs the pin refuses reads not carrying; the signed start waits up to 75 s for TIME_WAIT on its port (rule 14).
- A 2026-11-27 — persist opens the second host's firewall on the roster's range for `interweave_admit` (`any` or an address) (rule 1).
- A 2026-11-28 — gate 2: every account in `carrier-only`, InterWeave alone, the dual run ended; default `carrier-only` since W15-A (#723), no mode builds a relay transport; an account off the channel is carried by no one, its senders' outboxes retry (§2, §6, §7, rules 8, 11, 14).
- A 2026-11-28 — W15: one transport, the mode picks none: since #723 the carrier alone in every mode, the modes name past stages; the mode file is read by presence, the position report, the Stop hook and the send's token line; no relay-outage drill is judged (§2, §6, rules 7, 9, 11, 14).
- A 2026-11-29 — a row without `host` is on the coordinator's host (the registry's one with no `ssh`); other hosts' rows name theirs; a second host allowlists the coordinator's peers without a bootstrap dial; rule 2 now names `host` (rule 2).
- A 2026-12-07 — an agent moves to a second host on the owner's word for that move, not the parity word; `move_agent.py` carries keyring, agent id, store and jobs; transport and `fabric-control` keys minted there (rule 1).
- A 2026-12-08 — the profile gains a `claude` endpoint (client kind
  `claude-channel`) for a session's channel; the default stays `gzcoord`;
  nothing delivers to it yet (§5 rule 12).
- A 2026-12-08 — the sending carrier rings the recipient's `claude`
  endpoint after the receipt of a direct `TO`: a doorbell, best effort,
  never the message; no local delivery in InterWeave (§5 rule 15).
- A 2026-12-12 — a roster change reaches a running pair at the next
  `upgrade fabric`: re-rendered and restarted when the render differs,
  then checked; the old file put back only on a failed restart (§5 rules 2 and 14).
- A 2026-12-15 — a fabric-coordinator holder's profile takes the fan-in:
  its daemon-wide direct bucket is 120 a minute and 32 burst per peer,
  held to 60000 and 2048; others keep the defaults (§5 rule 2).
- A 2026-12-19 — the Stop hook is no reader of the mode file: it probes
  neither the relay nor the carrier; the readers are the presence ask,
  the position report and the send's token line (§5 rule 11).
- Keywords: InterWeave, carrier, relay, P5, second host, fabric-h2, doorbell, claude endpoint, session channel, re-render, fan-in, inbound rate limit, Overloaded.

### ADR-065 — The reviewer reads through pinned tools, says what it covered, and the next round starts where the last one stopped (Accepted)

- The review class loses Bash; it reads through `Read`, `Glob`, `Grep`
  and a stdlib review server whose tools run git with a fixed argv, no
  shell and a clean environment (§2 A, §5 rules 1–2).
- Its checks run one argv at a time in a bubblewrap sandbox: read-only
  filesystem, fresh `/tmp`, no network, proved by a start probe and a
  refused write per review; unproved, nothing runs (§2 B, §5 rule 3).
- A posted review carries a `v2` marker (base, head, card, config hash) and a
  coverage block naming every range path; a path `not read` uncounts
  it; a re-review's base is derived from the last marker, fail-closed (§2 C,
  §5 rules 4–5).
- The session posts the report; `review-bash-guard` stays for other
  unisolated classes (§5 rules 6–7).
- A 2026-10-31 — a full review judges earlier chains' open findings and
  numbers past their labels (§5 rule 5).
- A 2026-11-01 — a coverage block's `default` entry stands for every
  unnamed range path; `not read` makes it partial (§2 C, §5 rule 4).
- A 2026-11-04 — a moved report's re-review reads the posted body's
  `Finding:`/`Judgement:` lines, never the comment (§2 C, §5 rule 5).
- A 2026-11-13 — an adjudication based on an earlier round's head
  closes the findings raised there; never a checkpoint (§5 rule 5).
- A 2026-12-05 — `bwrap` is in the host contract: every profile
  lists `bubblewrap`, provisioning's audit names it (§6, §5 rule 3).
- A 2026-12-06 — the headers' `finding-adjudication` purpose, not the
  base, makes a report an adjudication; anything else is held to the
  merge-base or checkpoint (§5 rule 5).
- A 2026-12-07 — a path not read counts as covered when only an
  imported tip (signing.json `imported`, ADR-057 r10) brought its blob
  in; the control plane's policy; no clone, not covered (§2 C, §5 rule 4).
- A 2026-12-07 — at gate 4c a fixed or not-real judgement from a review
  whose range holds the finding's path and whose block marks it not read
  counts as absent; one left open is named not_reviewed (§5 rule 5).
- A 2026-12-14 — a path the judging range deletes is judged by the
  block's mark on it, like any path; never by the judgement's prose
  (§5 rule 5).
- A 2026-12-16 — the labels of one PR never collide: a re-review numbers
  past every used label, post-review refuses a Finding label already
  posted, and parallel reviews of one head post one at a time (§5 rule 5).
- A 2026-12-19 — post-review refuses on a marked review whose machine
  lines do not parse, its labels being unknown, unless a later trusted
  review supersedes it (`Supersedes:`), as gate 4c lifts it (§5 rule 5).
- A 2026-12-23 — a drain writers file (`drain-writers.json`) not read is
  covered where the control plane keeps one and its shape checks at the
  head; failing or unplaced, it is not read (§2 C, §5 rule 4).
- A 2026-12-27 — a review of a change to agent-fabric's review
  machinery counts only when its brief's `engine_commit` was a clean
  commit of the default branch: `post-review` refuses and gate 4d skips any other; past it
  only on the owner's word (§5 rule 8).
- A 2026-12-27 — each Claude finding cites the OBS ids of the review_*
  calls it stands on, one showing its path, on an `Evidence:` line;
  post-review warns on a bad citation and refuses nothing (§5 rule 9).
- A 2026-12-31 — the fact-check pass and per-path lenses wait on ADR-066
  measures; a dispatcher-sealed `excluded` coverage set is declined (§7).
- A 2026-12-31 — a `judged` set vouching for out-of-range paths is declined:
  no wrong closing seen; out-of-range judgements close as before (§7).
- A 2027-01-02 — a path-bound lens would first need ADR-066's configuration to
  take in lenses and the card; rule 9 compares none today (§7).
- Keywords: review class, reviewer, Bash guard, pinned tools, MCP,
  read-only, bubblewrap, bwrap, host contract, sandbox, checks, coverage manifest, imported path, imported tip, checkpoint
  marker, coverage default, moved report, re-review, card_base, open
  findings, adjudication, earlier round, dispatch purpose,
  open-code-review, P3, not_reviewed, label collision, parallel reviews,
  review machinery, engine provenance, gate 4d, observation id, evidence
  line, citation.

### ADR-066 — The review class is measured like a classifier: owner labels for its judgements, seeded defects for its recall, every rate with its interval (Accepted)

- A result belongs to one configuration: engine, resolved model id,
  effort and the instructions' sha256; never pooled (§2, §5 rule 1).
- Ground truth never comes from the review class: the owner labels
  findings blind (`real`, `not-real`, `unsure`); seeded defects are
  planted in pinned public ranges, each with a test that proves it
  (§2, §5 rules 2, 7).
- Rates: adjudication TPR/TNR against owner labels, each with its
  interval, κ and J as point values; finding precision per level
  (labelled, and Rogan-Gladen-corrected on the rest) and seeded recall
  as pass@1 and pass^3, each with its interval; adjudication and
  precision unpublished below 20 real and 20 not-real held-out labels
  (§5 rules 5, 6, 8).
- Labels hold coordinates and verdicts, never text, sha256-chained,
  fail-closed; halves by `sha256(coordinates) mod 2`; held-out never
  quoted in instructions (§5 rules 3, 4).
- A review-class routing or instruction change shows a paired McNemar
  (and TOST for a cost cut) on the same held-out items; the owner
  decides (§5 rule 9).
- `fabric-review-calibration` ports gavel's arithmetic (MIT) to stdlib
  Python, fixing undefined-as-zero, silent bootstrap drops and a
  fail-open ledger (§5 rule 10).
- A 2026-12-31 — harvested defects (a later fix's test fails before it,
  blame puts it in the range) proposed as a seeded-recall stratum (§7).
- A 2026-12-31 — the owner accepted harvested defects into rule 7: reviewed
  blind from a clone holding nothing past head, their own stratum (§5 rule 7).
- A 2026-12-31 — a fix that only adds lines is not harvested: blame must
  attribute lines of head the fix removes or rewrites (§5 rule 7).
- A 2027-01-02 — those lines are the old side of the fix's diff at its parent;
  a finding names a harvested defect on one of them at head (§2, §5 rule 7).
- A 2027-01-02 — the owner accepted leaving the fix's test files out of
  blame, a widening the 2026-12-31 note had called a narrowing (§5 rule 7).
- Keywords: review calibration, calibrate, classifier, judge, owner labels, held-out, seeded defects, recall, precision, TPR, TNR, Rogan-Gladen, McNemar, TOST, pass^k, gavel, review routing, P3.

### ADR-067 — One owning module per cross-cutting mechanism (Proposed)

- A cross-cutting mechanism is implemented only in its owning module;
  elsewhere a reimplementation is a finding unless its exceptions file
  names the module with a reason (§5 r1).
- `tools/fabric/mechanisms.json` names each mechanism's record, owner and
  status: `enforced` (checker loaded by lint, the pre-commit hook and
  a test), `pending` (the `<login>/j<n>` building it) or `planned`
  (what it waits on) (§5 r2).
- Lint reads the catalogue and refuses a claim the tree does not bear
  out (§5 r3); a new mechanism enters with its owner (§5 r4).
- A 2026-11-10 — an owner may be a package, named as its directory
  with the trailing slash and holding a tracked file (§5 rule 3).
- Keywords: mechanism, duplicate, reimplementation, owning module, catalogue, fitness function, process lifetime, killpg, evidence cap, binding read.

### ADR-068 — One `fabric <noun> <verb>` command, driven by commands.json (Proposed)

- `fabric <noun> [<verb>]` resolves through a `fabric` table in
  `commands.json` and execs today's `bin/<command>` unchanged; every
  binary stays, with no retirement date (§5 r1, r2, r10).
- The first table is mechanical from today's names; a rename is an
  amendment that keeps the old form as an alias (§5 r4).
- Allow rules are derived per noun or verb, never `Bash(fabric *)`;
  a `not_allowed` target's form asks (§5 r6).
- Hooks recognise a command through one owning function, landed with
  the dispatcher; docs move only after distribution and a read-back
  (§5 r7–r9).
- Keywords: fabric command, dispatcher, noun, verb, fabric help, commands.json, shim, alias, front door, guard bypass, second spelling.

### ADR-072 — A route's failover alternatives are authored per model, held by a live continuity check, and declared wherever the model is served (Accepted)

- A session, a subagent and a review may be served by another model of the
  same provider and account when the gateway sets the routed one aside (§2).
- Alternatives are authored per model in `routing/policies/failover.json`,
  at most three, each admitted with a live continuity check (§5 rules 1, 2).
- Every route of that model carries them, cap one more than their number;
  schema 2 only when used and read (§5 rules 3, 6).
- The review's route follows ADR-055's divert order, none under a second
  required engine; a served divert is named on the review (§5 rules 4, 5).
- The Codex review's plan declares none; failure class and health stay the
  gateway's (§5 rules 7, 9).
- A 2026-12-30 — a route with `failover` holds the alternative for the prompt cache's lifetime where its entry names one, read by a live check; none on the review's model's route, so none for the default session sharing it (§5 rule 10).
- Keywords: failover, alternatives, plan schema 2, max_attempts, session-level failover, divert, continuity, live check, failover.json, gateway health, hold_idle_seconds, route hold, prompt cache lifetime.

### ADR-074 — platform-ops: an agent's own ssh keys reach a project's platform hosts; the hypervisor account is fenced with production (Accepted)

- `platform-ops` operates a project's platform VMs through each one's
  operating account, and the hypervisor carrying them; the edge stays
  edge-hosting's; one holder per project, `platform-ops-<project>` (§5 rule 1).
- A platform host is reached, not placed: no registry row, nothing of
  the fabric on it (§5 rule 2).
- One key per platform host, made in the holder's account, under the
  owner's off-node passphrase, never in its store; used from a memory-only
  key agent. A volume key or the hypervisor credential is held opened in a
  kernel keyring entry, never its passphrase (§5 rule 3).
- Production is a fence: its key, its volume key and the hypervisor
  account's credential (one copy excepted, rule 7), are unlocked only for work an
  owner's word names, with a
  lifetime, then removed; the host's operator and the coordinator reach
  them in that window (§5 rule 4).
- The host a key or the credential is unlocked on (the agents' host;
  develop-qzapp for devex-tooling's token) has no unencrypted swap, stores
  no core dump and cannot hibernate first, read back; devex-tooling's copy is excepted
  until develop-qzapp passes (§5 rule 5).
- `from=` the narrowest network of the agents' host's leases, no
  forwarding, no forced command; the hypervisor credential is never a
  way into a guest, and reaches what its effective permissions on the
  node allow, read back before the next owner's word for any
  credential of the account (§5 rules 6, 7). ADR-048 rule 8's
  exception (rule 8).
- A 2026-12-14 — the hypervisor account is behind the production fence, devex-tooling's token of it too (rules 4, 5, 7).
- A 2026-12-14 — a platform host's keys are pinned in the holder's own
  `known_hosts.platform` from a read on the host, `UpdateHostKeys no`, a
  changed key refused (rule 2).
- A 2026-12-30 — the hypervisor account cannot be scoped; rule 7 and the
  fence hold its reach. Its token has two holders, not rotated; each
  copy is under rule 3 but devex-tooling's, in its store outside the
  fence until its host passes rule 5. A guest memory snapshot or suspend
  is open (rule 7).
- A 2026-12-31 — a secret that is no ssh key rests in a file per secret
  under a distinct fence passphrase, typed at the holder's terminal only;
  the opened secret is held in a revocable keyring entry, readable by the
  login while held; rule 5 adds hibernation and a keyring read-back (rules 3, 4, 5).
- Keywords: platform-ops, platform host, gzapp-staging-h3, gzapp-production-h4, hypervisor, operating account, op, ssh key, key agent, kernel keyring, keyctl, volume key, passphrase, production gate, swap, core dump, hibernation.

### ADR-075 — The operator's projects keep their memory in the operator repository (Proposed)

- Every project of the operator's own client, public or private, keeps
  its drained corpus in the operator repository at
  `projects/<id>/memory/`, declared in the registry's `memory` field,
  which `layout.project_memory_root` honours; the operator repository
  itself keeps the default (§5 rules 1, 2).
- Lint warns on an operator's project still on the default form (§5
  rule 2).
- Never for another client's project: its corpus stays in that client's
  private repositories (§5 rule 2; ADR-045 rule 6).
- A drain's project halves are commits on the operator's one drain pull
  request (§6).
- The project's tree carries a pointer file at `.agent-fabric/memory`
  naming the location; a slice keeps its logical name
  `.agent-fabric/memory/<role>/…` in every drain key (§5 rules 3, 4).
- Guard: hooks refuse a corpus file or a removed pointer (but on a registry back at the default), lint reports a
  stale in-tree corpus or a disagreeing pointer, offline suite cases; no
  live visibility read (§5 rule 5).
- Remits, taxonomy and hygiene files stay in the tree (§5 rule 6).
- A 2026-12-21 — every project of the operator's own client, not only a
  public one (§5 rule 2).
- A 2026-12-25 — the drain's undo guard reads a moved slice's earlier
  texts in the project's checkout before the pointer too; no checkout
  named, none holding the pointer, or a shallow one writes nothing for
  that project (§5 rule 7).
- A 2026-12-30 — the undo guard also compares by the sentence (a list
  item's too), table row and code line: a claim that brings back one a section
  held and no longer holds is held, its memory recorded obsolete;
  `merge_target` is the escape (§5 rule 7).
- Keywords: public repository, private repository, private facts, corpus location, operator memory, pointer, customer, undo guard, curation history.

### ADR-076 — A secret reaches another login sealed to its key, through the stores, never in a message (Accepted)

- A sender seals a value to the recipient's committed key in the process
  that minted it, into its own store's `outbox/`; never printed, never a
  file in clear; a failed seal after a mint revokes it; the clear
  record stays in `grants/` (§5 rules 1–2).
- ADR-038 rule 3 (`outbox/`) and rule 10 (a granter's minting key, a
  relayed client token) change, amended with the build (§5 rules 2, 8).
- The parent relays the ciphertext byte for byte into the recipient's
  store after checking it is sealed to that key alone and that the
  operator's grant policy allows sender, recipient and name; never over
  another writer's entry; the recipient's sync is the take (§5 rules 3–4).
- The GZCoord `INFO` `TO` the recipient carries the record only: id,
  name, scope, expiry, reason; never value or ciphertext (§5 rule 5).
- Mint new or widen in place; `sweep` narrows and revokes at expiry;
  who may grant what is the operator's policy (§5 rules 6–8).
- Keywords: grant, handoff, seal, relay, outbox, edge token, minting token, delegate access, secret to another login, sweep, expiry, architect-cto.
