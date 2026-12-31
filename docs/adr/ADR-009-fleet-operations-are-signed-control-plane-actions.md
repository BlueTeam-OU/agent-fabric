# ADR-009 — Fleet operations are signed control-plane actions

**Date:** 2026-09-24
**Status:** Accepted
**Ratified:** owner, 2026-09-27, by arming agent-fabric #51 (ratification by merge, the owner's rule of 2026-09-27)
**Decision Makers:** the owner (the control plane over sudo, 2026-09-24; account operations by signed message, 2026-09-25; distribution in the control plane and fabric commands by name, 2026-09-26); fabric-coordinator
**Scope:** bin/fabric-ctl and its `upgrade` pieces (tools/fabric/control/agentd.py, tools/fabric/control/upgrade.py), bin/fabric-accounts, runtime/claude-code/harness.json, the operator's signing key, distribution after a merge, runtime/claude-code/commands.json and the fabric commands' links and allow rules
**Pillar:** P1
**Class:** engine
**Evidence:** docs/live-checks/2026-09-25-first-fleet-upgrade.md, docs/live-checks/2026-09-26-first-upgrade-fabric.md, docs/live-checks/2026-12-01-resume-starts-outside-home.md, docs/live-checks/2026-12-02-restart-action-resumes-where-it-ran.md, docs/live-checks/2026-12-27-session-end-reason-by-exit-kind.md

## 1. Context and Problem

Until 2026-09-24 the coordinator upgraded Claude Code on sixteen accounts
with a hand-written `hostexec` loop, and distributed the fabric with
another. Neither could bring a running session onto the new version, and
their checks were the coordinator's, not the account's. On 2026-09-25 the
coordinator moved eleven logins to another Claude account the same way;
the owner: "this process must be fully done by control plane via message."
On 2026-09-26 the loop's `git pull --ff-only origin main`, run in a
checkout sitting on a branch, fast-forwarded that *branch* to main and
reported rc=0 — harmless that time, and invisible.

On 2026-09-23 a merge was followed by a broadcast asking agents to
relaunch; the owner: a broadcast is not distribution. An agent that does
not relaunch runs on the old fabric, and one whose checkout sits on a
branch cannot launch at all.

Separately, the harness asks for approval before any command carrying a
shell expansion, whatever the mode or the rules; the inbox watch, re-armed
every thirty minutes, asked every time.

## 2. Decision

An operation on accounts is a **signed action** that each account's
control daemon (`runtime/control/agentd.mjs`, one per login, running
whether or not a session is open) verifies, performs and answers with its
own verdict — never a `hostexec` or sudo loop per login. The owner chose
the daemon over the coordinator's sudo: it already runs as each login,
needs no per-host loop and answers in real time.

- `fabric-ctl <login|all> upgrade claude [--version V]` brings each
  account to the Claude Code version pinned in
  `runtime/claude-code/harness.json`, stopping a running session
  gracefully and resuming it on the new version.
- `fabric-ctl <login|all> upgrade fabric` (PR #47) is
  **distribution after every merge, and the coordinator's duty**: every
  account's `~/projects/agent-fabric` fast-forwarded to `origin/main` and
  bootstrapped.
- `fabric-accounts assign` moves logins between Claude accounts by the same
  kind of signed message.
- Every session-facing fabric command **runs by name, with no approval
  prompt**: `runtime/claude-code/commands.json` is
  the one list.

## 3. Alternatives Considered

- **The `hostexec` loop** (sudo per login). Rejected: no session comes
  back on the new version, the checks are not the account's, and the pull
  silently moves a checked-out branch. It stays only for a daemon that
  predates a change to `upgrade` itself, and for a host whose daemons are
  down.
- **Unsigned actions over the relay.** Rejected: the relay verifies no
  sender, so any relay-token holder could claim the operator's address —
  tolerable for reports, not for an op that stops a session and installs.
- **A broadcast and the launcher's own pull.** Rejected: the
  launcher pulls but never bootstraps, and a branch checkout refuses.
- **A broad allow rule, or a path through `$AGENT_FABRIC_ROOT`.** Rejected:
  a shell expansion always asks, and in auto mode a broad rule is set aside
  while a narrow `Bash(<name> *)` rule is resolved before the classifier.

## 4. Rationale

The account is the one that knows its own state; a signed action lets it
act, verify and report, and a fleet run that is not all green says so.
Pinning the target in the repository makes a fleet move a reviewed,
revertable one-line change.

## 5. Binding Rules

1. An operation that changes accounts (upgrade, distribution, account
   move, secrets sync, restart) is a signed control-plane action with the
   verification in the reply; when none exists, adding it is the work.
2. An unsigned or wrongly signed action does nothing; an action dated
   more than a minute in the future is refused. The ledger is
   `<fabric state>/agents/<login>/actions-seen.json`.
3. `upgrade claude`: the version is the coordinator's (its pin or
   `--version`) in the signed request; at that version nothing moves.
   Installs queue on the host lease `claude-install` **before** anything is
   stopped (thirteen at once failed nine times,
   `docs/live-checks/2026-09-25-first-fleet-upgrade.md`); a session is
   stopped by SIGTERM only, never SIGKILL — one not stopped in 90 s is a
   failure; the install is `claude install <v>` within 5 minutes, verified
   by `claude --version`, a failure reported by the installer's last line.
   The requester's own session is never stopped.
4. The launcher resumes the stopped session (`--resume <id>`) from the
   restart marker; a failed upgrade still brings it back; a marker older
   than the launch is removed, never obeyed. A marker with `fresh` true,
   the session's own (ADR-022 rule 10), starts a new session instead,
   unless the launch carried its own prompt: then the marker is removed
   and nothing is relaunched, so a finished job is never replayed
   (A 2026-09-28). A resume starts in the folder its transcript last
   names. When that folder is gone or not this account's, or no
   transcript names one and the launcher stands in `$HOME`, it starts
   in the binding's working copy, else `~/projects`; with no transcript
   from any other folder it stays where it was launched. With an
   absolute `HOME`, no launch starts in `$HOME`, where Claude Code stops
   at its workspace-trust prompt and nobody answers it, and a
   `~/projects` this account does not own refuses the launch
   (`launch_folder` in `tools/fabric/launcher/session.py`,
   `settle_start_folder` in `tools/fabric/launch.py`) (A 2026-12-02).
   The folder a transcript names counts only when it is under
   `~/projects` or inside a git working copy, and under no scratch root
   (the launcher's `TMPDIR`, `~/agent-fabric-tmp`, and the harness's
   `claude-<uid>` caches): the resume takes the newest such folder the
   transcript names, else the binding's working copy, else `~/projects`
   (A 2026-12-15). A session that moved into its scratchpad otherwise
   resumed there, at the trust prompt. `fabric-resume` reads the
   transcript the same way. Before Claude Code starts, every launch
   records trust for its start folder's git top and that top's main
   checkout when the top is a registered project's working copy or a
   linked worktree of one, as bootstrap does for the copies it finds,
   so a job copy made after bootstrap ran never waits at the prompt;
   a folder no registry entry names keeps the trust it has
   (A 2026-12-19). A plain launch (no resume flag, no prompt of its
   own, no `-p`, no `--help`, not a restart's relaunch) resumes the
   account's last session, `binding.session`, when it was
   interrupted: its session-state entry is there with its process
   gone and restart.json has no `fresh` marker. A SessionEnd whose
   reason is not a clean exit keeps the entry, marked `ended`, since
   a shutdown's SIGTERM sends SessionEnd with reason `other` as a
   terminal's close does (`ENDED_CLEAN` in the session-state hook),
   when its entry names a pid. A kept entry's process is dead, so the
   next write to `session-state.json` by any session of the account
   prunes it as dead: it is readable only until then.
   A reading that is unknown never resumes, a session with no
   transcript starts fresh and says so, and `--fresh` starts a new
   one. The launcher decides before the new session's SessionStart
   rewrites the record, and `fabric-resume` takes the same reading
   (`tools/fabric/last_session.py`) (A 2026-12-27) (A 2026-12-28).
   A relaunch refused after a restart that asked for a fresh start
   writes the `fresh` marker back, naming the finished session; the
   next plain launch whose bound session that marker names starts the
   job fresh, as the restart would have, and `fabric-resume` plans the
   same, never `--resume`. A marker naming no session or another one
   is not this rule's; an explicit `--resume <id>` overrides it. A
   launcher behind its target (ADR-045 §5 rule 8) fast-forwards and
   relaunches, and pulls again while each pull moved HEAD and the
   target moved on, at most three pulls in all, each said; a pull that
   leaves HEAD where it was, the bound spent, or a pull count it cannot
   read refuses the launch (`MAX_PULL_PASSES` in
   `tools/fabric/launch.py`) (A 2026-12-31).
5. `upgrade fabric` sends `origin/main`'s sha, never HEAD; an account whose
   fetch lacks it refuses. Fast-forward or nothing: a checkout on a branch
   is refused by name, a `main` that cannot fast-forward fails; neither is
   forced. Bootstrap runs every time, for the provider of the running
   session; no session is stopped; the daemon restarts itself after
   replying.
6. After every merge to the fabric's `main`, the coordinator runs
   `fabric-ctl all upgrade fabric` from a checkout on main; a broadcast is
   not distribution.
7. Any failed row makes `fabric-ctl` exit 1.
8. Every fabric command a session is told to run is listed in
   `runtime/claude-code/commands.json`, in the same change that tells a
   session to run it; `bootstrap.sh` links it into `~/.local/bin`
   (refusing, by name, a file there it did not make) and `user-settings.py`
   writes a narrow `Bash(<name> *)` allow rule. A skill, hook message or
   project snippet names the command, never a path through
   `$AGENT_FABRIC_ROOT` (`tests/test_session_commands.py`).
9. A wrapper that runs another command (`fabric-lease`, `fabric-host`) is
   linked but listed in `not_allowed` with its reason, and still asks. An
   account's own `ask` rule wins over any allow rule.
10. **The coordinator signs beside the operators** (A 2026-12-20). The
    hosts registry names one `coordinator`, an address and its public
    key. Every daemon accepts its signed action for all of `ACTION_OPS`
    as it does a host operator's, and `fabric-ctl` sends from it. The
    coordinator's account, not a host operator's, runs the account
    switch controller (ADR-052) and the Codex sign-in refresh
    (ADR-053 rule 8), holds the pool, and is the sender whose REQUEST
    is queued on delivery. A host operator keeps the host: sudo,
    provisioning, managed settings and the registry's `fabric`
    checkout. Until the engine reads the entry, a host whose operator
    is the coordinator stays so (ADR-010 rule 14).

## 6. Consequences

- One session per login is assumed: the marker and the binding's session
  id are per login.
- The signing key lives in the operator's login (`fabric-ctl keygen`,
  its own store, `fabric-secrets sync`) (A 2026-09-30); it protects the fleet from the relay
  token's other holders, not from the operator's own sessions.
- Hooks are unaffected by the command list: the harness runs them without
  a permission check.

## 7. Future Evolution

Not yet: other pieces (`ori` left for later — a
piece is an entry in `upgrade.mjs` `PIECES`, not a new op); signed replies
(a forged reply can still show a false row); a restart read back live —
the first upgrade that meets a running session should confirm the
SessionEnd hook ran, the session resumed, and on the broker path that the
launcher's wait returned after the SIGTERM to `claude`.

## 8. Decision Status

Accepted and in force: `upgrade claude` since PR #34/#35/#36,
`upgrade fabric` since PR #47.

## References

- `bin/fabric-ctl`, `tools/fabric/control/agentd.py`, `tools/fabric/control/upgrade.py`,
  `bin/fabric-lease`, `bin/fabric-accounts`, `runtime/claude-code/harness.json`.
- ADR-029 (the control agent and its fence), ADR-031 (Claude-account moves).
- `runtime/claude-code/commands.json`, `runtime/claude-code/bootstrap.sh`,
  `runtime/claude-code/user-settings.py`, `tests/test_session_commands.py`.
- The live checks in Evidence. ADR-008 (the harness pin and user settings).

## Amendments

The body above reads current; each change's full note is in [history/ADR-009-amendments.md](history/ADR-009-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-09-28 | A fresh marker is not a resume | §5 rule 4: a `fresh` marker starts a new session (ADR-022 rule 10) |
| 2026-09-30 | Doppler is retired: the stores replace it | §6 (the signing key's home) |
| 2026-12-02 | A resume never starts in $HOME | §5 rule 4: a resume starts where its transcript ran; from `$HOME` or a gone folder, the working copy, else `~/projects`; a foreign `~/projects` refuses |
| 2026-12-15 | A resume never starts in a scratchpad | §5 rule 4: a transcript folder counts only under `~/projects` or in a git working copy, under no scratch root; else the working copy, else `~/projects` |
| 2026-12-19 | A launch into a project's copy trusts it first | §5 rule 4: a registered project's working copy or job worktree, and its main checkout, are trusted before Claude Code starts |
| 2026-12-20 | The coordinator signs beside the operators | §5 rule 10: a registry `coordinator` entry; its key accepted for all `ACTION_OPS`; account switch, Codex sign-in, pool and queued REQUESTs follow it, the host follows its operator |
| 2026-12-27 | A plain launch resumes an interrupted session | §5 rule 4: no resume flag and the last session interrupted (entry kept, process gone, no `fresh` marker) resumes it; an unclean SessionEnd keeps the entry; unknown never resumes; `--fresh` |
| 2026-12-28 | A kept entry is readable only until another session writes | §5 rule 4: an unclean SessionEnd keeps the entry only when it names a pid, and the next write by any session prunes it; with no pid it is removed, so the next launch reads a clean end |
| 2026-12-31 | A refused fresh relaunch keeps its fresh start; a moved target is pulled again | §5 rule 4: a refused relaunch writes the `fresh` marker back naming the finished session, and the next plain launch starts the job fresh; a launcher pulls again while its target moves, at most three pulls |
