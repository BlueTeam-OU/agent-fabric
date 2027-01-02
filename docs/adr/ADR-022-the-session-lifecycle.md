# ADR-022 — The session lifecycle: auto mode, the watch armed at launch, the inbox held while planning and visible to senders

**Date:** 2026-09-13
**Status:** Accepted
**Ratified:** owner, 2026-09-27, by arming agent-fabric #52 (ratification by merge, the owner's rule of 2026-09-27)
**Decision Makers:** the owner; drafted by fabric-coordinator
**Scope:** runtime/claude-code/user-settings.py (`permissions.defaultMode`); tools/fabric/launch.py and tools/fabric/launcher/currency.py (the fresh relaunch's directory, the session's fabric root); runtime/openrouter/launch (the opening prompt, the restart marker); bin/fabric-fresh; bin/fabric-branches and policies/branch-hygiene/SKILL.md; runtime/claude-code/workspace/settings.json and each managed project's `.claude/settings.json` (the hook wiring); runtime/claude-code/hooks/session-start.py (the watch check), runtime/claude-code/hooks/plan-hold.sh; tools/fabric/gzcoord/inbox.py and send.py; tools/fabric/control/ops/, tools/fabric/control/presence.py, tools/fabric/control/ctl.py (presence); communication/gzcoord/skills/gzcoord-receive/SKILL.md
**Pillar:** P3
**Class:** engine
**Evidence:** docs/live-checks/2026-09-16-inbox-hold-while-planning.md, docs/live-checks/2026-11-27-bg-shell-pressure-reap-switch-and-deaf-alarm.md

## 1. Context and Problem

An agent's session is how it takes part in the team: it hears other
agents through its GZCoord inbox and acts through tools its permission
mode allows. Three gaps showed up in how a session starts and runs.

The inbox watch is a command only the session itself can arm, and a
session acts only on a turn. A session left alone after a launch or a
resume had no watch and no sign of it: after their restarts on
2026-09-25 two roles' inboxes went quiet, and the skill that said to
re-arm was not reread by a resumed session. Eight accounts provisioned
by hand had no permission mode and asked for what the classifier would
allow. And a delivery that landed while a session was writing a plan
changed the plan's inputs without anyone deciding it should, so the
approval that followed judged a plan whose inputs had moved (2026-09-16);
once the hold existed, a sender could not tell a planning session from a
running one and waited on an answer that could not come.

## 2. Decision

**Every session watches its inbox from its first turn to its last**,
with one watch per session: `gzcoord-inbox --until-delivery`
as a background Bash command that exits on each delivery. The launcher opens every
interactive session it starts without a prompt of its own with one that
arms the watch, and the session-start hook says so, on start, resume and
after a compaction, whenever no watch runs for the session.

**Every session starts in auto mode**:
`user-settings.py` writes `permissions.defaultMode: "auto"` into each
login's user settings, beside the narrow allow rules for the fabric's
commands (ADR-008, ADR-009), which assume it.

**While a session plans, its inbox is held**:
nothing new lands in a plan. A hook marks the account held while the
session's permission mode is `plan`; the watch polls nothing while a
marker names a live harness of the login; the first poll after the plan
is approved delivers the whole planning span at once. A doorbell rung
into the session's channel (ADR-064 rule 15) starts no turn in a plan:
the hook turns it away, and the watch delivers its message after
approval (A 2026-12-31).

**The hold is visible to senders**: presence
reports `planning`, `fabric-ctl presence` shows it in place of
`running`, and `gzcoord-send` tells the sender — without refusing — that
the message waits in the carrier's spool and no answer comes before the plan is
approved.

## 3. Alternatives Considered

- **Leave arming to the start hook's instruction.** The first shape; a
  hook cannot start a Monitor, and its instruction waited for whatever
  prompt came first. The opening prompt makes the watch the session's
  first turn; the hook's line gives the exact call, at start and for a
  resume or compaction that lost the watch.
- **A shell loop, or `--wait` with a budget, as the watch.** Replaced by
  `--follow`: one process that prints only deliveries, re-armed only on
  a timed Monitor's expiry.
- **Pause notifications in the harness.** Not offered, and not needed: a
  delivery becomes a notification only because the watch prints it, so
  the hold lives in the fabric's own lane.
- **Hold on the `EnterPlanMode`/`ExitPlanMode` calls.** Rejected: a
  rejected plan stays in plan mode, and a plan entered by launch flag
  never calls the tool; the marker follows the event's `permission_mode`.
- **Refuse a send to a planning session.** Rejected: messages are
  advisory and late by nature; the sender is told, and the message
  waits.

## 4. Rationale

Agents coordinate among themselves (ADR-000, P3), which needs each of
them reachable from the moment it runs; a watch that depends on the model
remembering to start it is reachability by luck. A plan is bounded by an
approval, so holding deliveries until then costs a sender at most that
span, and saying so to the sender turns a silent wait into a known one.
Auto mode is what the fabric's allow rules were written for; without it
the same command asks on one account and not on another.

## 5. Binding Rules

1. An interactive launch through `runtime/openrouter/launch` that the
   caller gave no prompt of its own — no `-p`, no `--version`/`--help`,
   no positional word, no caller-written `--`, and no
   `AGENT_FABRIC_NO_OPENING` — ends its command line with `--` and an
   opening prompt that tells the session to arm its inbox watch exactly
   as the start hook's `NO INBOX WATCH` line gives it (the gzcoord-receive
   skill, where the context has none) and to run it again after each
   delivery. The prompt names no command: it stays in the process's argv,
   where a kill by a pattern built from that command matched the session
   itself (A 2026-09-30).
2. The session-start hook, on start, resume and after a compaction,
   prints a `NO INBOX WATCH` line naming the background Bash call whenever
   no `gzcoord-inbox --until-delivery` (or `--follow`, or `inbox.mjs
   --follow`) runs under the session; the watch is never a Monitor, whose
   30-minute cap rang the Fleet Deck every quiet half hour; the
   workspace settings also drain the inbox once at session
   start, which a hold does not stop, and end every outcome in the one
   verdict line on stdout that is true: a snapshot, nothing new, did not
   run, FAILED with its exit, mktemp failed, or no drain ran
   (A 2027-01-02). The line, the opening prompt and
   the gzcoord-receive skill say when the watch is run again: after a
   delivery, a quiet end at its deadline and its Bash timeout; on any
   other exit the session reads the reason and does not
   (A 2026-11-27). An unreachable carrier is retried to the deadline
   and ends quiet, so the watch has no give-up exit (A 2026-12-10).
3. One watch per session: the cursor is per address, and a second
   consumer steals deliveries from the first. The watch is run by the bare
   command name, never through an expansion (ADR-009 §5 rule 8).
   A consuming read (the drain, `--wait`, `--until-delivery`,
   `--follow`) marks what it prints delivered, so its stdout reaches the
   session whole or a file, never a pipe; `inbox-pipe-guard.py`, a
   `PreToolUse` guard on Bash, refuses one that is piped (A 2026-11-27).
4. Every login's user settings carry `permissions.defaultMode: "auto"`,
   written by `user-settings.py` on every bootstrap.
5. `plan-hold.sh`, wired on `PreToolUse` (no matcher), `UserPromptSubmit`
   and `SessionEnd`, writes `~/.cache/agent-fabric/hold/<pid>.json` —
   the harness pid, its start time from `/proc`, the session id — while
   the event's `permission_mode` is `plan`, and removes it otherwise; it
   ignores a subagent's event, writes nothing unless the directory is
   the login's, mode 700 and not a symlink, sweeps markers whose harness
   is gone or whose pid was reused, and writes nothing at all without
   `jq`. On `UserPromptSubmit` while the mode is `plan`, a prompt that
   begins `<channel source="plugin:interweave:` (the doorbell of ADR-064
   rule 15) is blocked once the marker is written, with a reason naming
   the held inbox; a typed prompt, any other mode and a subagent's event
   are never blocked. The doorbell is not rung again: its MESSAGE-ID is
   delivered by the watch when the hold ends (A 2026-12-31).
6. `gzcoord-inbox --until-delivery` (and `--follow`) polls nothing while any marker names a live
   harness of this login (a pid of another login is never a hold),
   checked before each slice, once a second during one and when it
   returns; nothing is acknowledged while held, so the relay re-shows
   it. Held and released are one line each on stderr, never stdout.
   Sending, the session-start drain and a deliberate `--wait` read are
   not held; `gzcoord-inbox --held` says whether the inbox is held and by
   which session.
7. The hold is per address: every planning session under a login holds
   with its own marker, and the account is released when the last leaves
   plan mode.
8. The control agent's `presence` reports `planning` when a session runs
   and the hold is on; `fabric-ctl presence` prints `planning` in place of
   `running`; `gzcoord-send` prints, without refusing, that the addressee
   is planning. A role is planning only when every running holder is.
9. A session started inside a managed project's working copy is held, and
   gets the start drain, only if that project's `.claude/settings.json`
   wires the same hooks as the workspace template. That file is the
   template rendered by `tools/fabric/fabric_settings.py --project
   <working copy> --write`, reaching the fabric as
   `${AGENT_FABRIC_ROOT:-$HOME/projects/agent-fabric}`, never as
   `$CLAUDE_PROJECT_DIR/../agent-fabric`; `--check` says whether a copy
   has drifted (A 2026-12-09). A project `env` key reaches every hook
   process over the launcher's export, so both flags refuse a file whose
   `env` sets a variable that steers the hooks (`HOOK_STEERING_ENV`:
   `AGENT_FABRIC_ROOT`, `HOME`, `PATH`, the shell, loader, git and
   python start-up variables) (A 2027-01-02).
10. An agent ends its own finished job with `fabric-fresh`: it writes a
    restart marker with `fresh` true and a one-line note, and stops its
    own session gracefully; the launcher relaunches with no `--resume`,
    the note in the new opening prompt. It is refused outside a launched
    session, where the launch carried its own prompt (the relaunch would
    replay it), and on a working copy with uncommitted changes, untracked
    files included, unless `--force`. It is used when a job has reached
    its artifact and nothing it still waits on needs the conversation;
    whether the next job belongs in this session is rule 12's
    (A 2026-09-28). `--job <id>` names the job the fresh session is for.
11. Each working copy's local branches are swept weekly with
    `fabric-branches --sweep`, after a plain fetch: the agent deletes on
    its own what is wholly on the remote's default branch (`origin/HEAD`,
    else the project registry's; unknown, it refuses) or has landed
    there by another road: every commit of it has the same patch there
    since their merge base, whitespace included (`git patch-id
    --verbatim`), and the range holds no merge commit, or its tip is the
    head of a merged pull request into that branch; a read that fails
    keeps it, said, and the deletion names its rule
    (A 2026-12-05); and every linked
    worktree with no changes, no untracked or ignored files (Python
    bytecode does not count) and no lock whose HEAD is on a branch the
    remote still has (reachable from a remote-tracking ref that
    `git ls-remote` shows by name and commit; that ref alone is no
    proof, a fetch without prune keeps a deleted branch's) or has so
    landed, attached or
    detached, never the one it runs in nor one a live session stands in
    (by the session registry below, or `AGENT_FABRIC_BRANCHES_KEEP`),
    nor one a queued, active, paused, blocked or handing-over job (A 2026-12-19) of the
    login names as its worktree; a job list that cannot be read, or a record in it
    the sweep does not understand, keeps every worktree (A 2026-10-24);
    a branch with commits off it is kept and brought to the person.
    A branch a queued, active, paused, blocked or handing-over job of
    the login names is kept by every rule above, locally and on origin,
    and a job list that cannot be read keeps every branch that would go
    only for having landed, each named with its reason (A 2026-12-09).
    `--sweep --all` does it in every working copy of the login, each
    after its own fetch, naming and skipping one that refuses; the same
    sweep removes the scratch of the login's ended Claude Code sessions:
    a session is live while the harness's own session registry lists
    its process alive. A registry that cannot be read keeps all the
    scratch and every worktree the sweep would have removed, each named
    with that reason, and the sweep says so (A 2026-10-20).
    Never another login's. What it keeps it names with the reason, what it removes
    with its size (A 2026-10-19). On origin it deletes only the login's own
    branches (`<host>/<login>/`) whose tip, as `git ls-remote` gives it
    now, is an ancestor of the default branch, or has so landed, and
    that head no open pull request, each with a push leased to that tip; the report lists them
    first, `gh` unavailable ends that step with a line, and no other
    login's branch is deleted or anything pushed (A 2026-10-28).
    At a job's end `fabric-jobs switch` runs the worktree half
    (`--sweep --worktrees`, no branch deleted) for the job's working
    copy, and never refuses for what it kept. The session-start hook
    says when a working copy's last sweep is older than seven days;
    nothing runs on a timer (A 2026-09-28).
12. The next job decides whether the session continues (ADR-037). At a
    job's end, `fabric-jobs next` asks whether this session has already
    worked a job. If so, the next job is a fresh session however alike
    the two are: the agent runs
    `fabric-fresh --job <id>`, and the launcher relaunches in that job's
    worktree, or its working copy when it records no worktree or the
    worktree is gone, each said (A 2026-10-30), with the job in its
    opening prompt, even when that copy
    has uncommitted changes: they are the job's own work in progress. A
    copy that is gone or whose git status cannot be read, or whose
    uncommitted changes are another unfinished job's worktree or cannot
    be shown to be the job's own (the job list unreadable), is refused by
    the launcher, which starts in the old directory and says why. The command decides
    and the agent confirms; nothing restarts a session on its own
    (A 2026-09-28). A session that has worked no job yet takes the
    job in place, being already fresh (A 2026-10-11), when it stands
    in the job's copy (ADR-037 rule 3). Every launch hands
    the session `AGENT_FABRIC_ROOT`, the fabric root it checked against
    origin/main, so a session started in another agent-fabric checkout
    runs the root's fabric code, not that checkout's; when that checkout
    is behind, the launcher says its hooks and `.claude/settings.json`
    are its own, and names the root. A warning, never a refusal: a
    feature worktree behind main is normal work (A 2026-10-30).
13. Every launch path sets `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1`
    in the session's environment (`tools/fabric/launch.py`), so the
    harness never reaps the watch, an idle background command, under
    memory pressure. The reap told the model not to start it again
    until asked, which outweighed every hook that asked for a re-arm,
    and the switch is read only from the harness's own start
    environment: a shell command cannot set it. It reaches a session at
    its next launch (A 2026-11-27). A session deaf for any other
    reason is restarted from outside by the coordinator's deaf alarm
    when it is idle (ADR-029 rule 20): the one exception to rule 12's
    "nothing restarts a session on its own".

## 6. Consequences

- A resumed session is told it has no watch; a relaunched one arms it on
  its first turn. The watch is a background command that ends on each
  delivery, so running it again after the delivery is the session's job
  (`gzcoord-receive` §1); a quiet session is woken about once per 1 h 55
  min, by the watch's own deadline before the Bash background cap.
- After a plan is approved the planning span's deliveries arrive
  together, and the session reads them before acting: the tree may have
  moved.

## 7. Future Evolution

- Not read back (the live check's own list): release by plan approval
  in an interactive session, a session started inside a clone, and the
  cut of a long-poll slice in flight. `SessionEnd` was measured as a
  reliable release.
- Rule 9 is each project's to meet. gzapp, gzapi.ge, gzapi.brand,
  blueteam.ee, blueteam.brand and InterWeave wire the hold and the start
  drain in their `.claude/settings.json` through the sibling path rule 9
  now replaces, until each is re-rendered; gzapp.decks wires no
  hooks, so a session started inside it is neither held nor drained at
  start.
- Two risks stay open: a pid reused by this login's process with the same
  start tick reads as the harness, and a mode changed by keyboard while
  idle moves the hold only at the next event.

## 8. Decision Status

Accepted and in force: the watch from the first turn; the hold; the
opening prompt, auto mode and the sender's view. The note that recorded
the hold is now a stub pointing here.

## References

- `runtime/openrouter/launch` (THE WATCH STARTS WITH THE SESSION),
  `tests/test_launch_cli.py`.
- `runtime/claude-code/hooks/session-start.py` (`WATCH_MISSING`),
  `tests/test_session_start.py`; `runtime/claude-code/hooks/plan-hold.sh`
  (`tools/fabric/plan_hold.py`), `tests/test_plan_hold_cli.py`;
  `runtime/claude-code/workspace/settings.json`.
- `tools/fabric/gzcoord/inbox.py` (`holdStatus`),
  `tools/fabric/gzcoord/send.py`, `communication/gzcoord/tests/`.
- `tools/fabric/control/ops/` (`presence`), `tools/fabric/control/presence.py`,
  `tools/fabric/control/ctl.py`; ADR-030.
- `runtime/claude-code/user-settings.py`.
- `communication/gzcoord/skills/gzcoord-receive/SKILL.md` §1.
- ADR-008 (user settings), ADR-009 (commands by name), ADR-000 (P3).

## Amendments

The body above reads current; each change's full note is in [history/ADR-022-amendments.md](history/ADR-022-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-09-28 | An agent ends its own job with a fresh session | §5 rule 10: `fabric-fresh` and the launcher's fresh relaunch |
| 2026-09-28 | Local branches are swept weekly | §5 rule 11: `fabric-branches --sweep`, the weekly nudge at session start |
| 2026-09-28 | The next job decides whether the session continues | §5 rule 12: `fabric-jobs next` and `fabric-fresh --job`; rule 10 points to it |
| 2026-09-30 | The opening prompt names no command | §5 rule 1, §3: the prompt defers the exact Monitor call to the hook's line |
| 2026-10-10 | The watch is a background command, not a Monitor | §2, §5 rules 1, 2, 6: `gzcoord-inbox --until-delivery` exits on each delivery; no 30-minute expiry |
| 2026-10-11 | Every job starts in a fresh session | §5 rule 12: `next` gives a fresh session whenever this session has worked a job; in place only for one that has worked none |
| 2026-10-19 | Stale worktrees and ended sessions' scratch are swept | §5 rule 11: a clean worktree whose commits are on a branch the remote still has goes, `--sweep --all` covers every working copy, ended sessions' scratch goes, and `fabric-jobs switch` runs the worktree half at a job's end |
| 2026-10-20 | An unreadable session registry keeps every worktree | §5 rule 11: no worktree is removed when the registry cannot be read, not only the ones `AGENT_FABRIC_BRANCHES_KEEP` names (#337) |
| 2026-10-24 | A worktree a live job names is kept | §5 rule 11: a queued, active, paused or blocked job's worktree is not removed; an unreadable job list keeps every worktree (#364) |
| 2026-10-27 | A fresh launch starts in the job's own dirty working copy | §5 rule 12 |
| 2026-10-28 | The sweep deletes the login's own merged branches on origin | §5 rule 11: under `<host>/<login>/`, on the default branch, heading no open PR (#416) |
| 2026-10-30 | A fresh launch starts in the job's worktree; the session carries the verified fabric root | §5 rule 12: worktree before working copy, `AGENT_FABRIC_ROOT` exported, a behind fabric checkout named (#432) |
| 2026-11-27 | A watch that gave up on the relay is run again | §5 rule 2: exit 5 joins delivery, quiet end and timeout; every other non-zero exit is still read, not re-run |
| 2026-11-27 | A consuming inbox read is never piped | §5 rule 3: the drain, `--wait`, `--until-delivery` and `--follow` reach the session or a file whole; `inbox-pipe-guard.py` refuses a pipe after one |
| 2026-11-27 | The harness's pressure reap is switched off at launch | §5 rule 13: `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1` on every launch path (#693); a deaf idle session restarted from outside is ADR-029 rule 20, rule 12's one exception |
| 2026-12-03 | A branch landed by squash or cherry-pick is swept | §5 rule 11: every commit patch-equivalent on the default branch with no merge and an unchanged merged tree, or the tip a merged PR's head; locally, in a clean worktree and on origin; unknown keeps it (#776) |
| 2026-12-05 | A landed patch is matched whitespace-exact, not by a merge | §5 rule 11: `git patch-id --verbatim` of every commit among the default branch's since the merge base replaces cherry plus an unchanged merged tree, which kept 8 of 9 landed branches whose code main changed later |
| 2026-12-09 | A live job's branch is never swept | §5 rule 11: a branch a queued, active, paused, blocked or handing-over job names is kept by every landing rule, locally and on origin; an unreadable job list keeps every landed branch, said (j227, #842) |
| 2026-12-09 | A project's hooks reach the fabric from any worktree | §5 rule 9: a managed project's `.claude/settings.json` is the template rendered by `fabric_settings.py --project`, with `${AGENT_FABRIC_ROOT:-$HOME/projects/agent-fabric}` in place of the sibling path (j162) |
| 2026-12-10 | The watch has no exit 5 since W15-A | §5 rule 2: run again after a delivery, a quiet end and a timeout; the relay give-up (exit 5) is gone with the inbox's relay half |
| 2026-12-19 | the worktree keep names a handing-over job | §5 rule 11: a worktree a queued, active, paused, blocked or handing-over job of the login names is kept, as `WANTED_STATES` and the branch keep say (#909 round 1 F5, j1405) |
| 2026-12-31 | A doorbell starts no turn in a plan | §2, §5 rule 5: on `UserPromptSubmit` in `plan` mode the hook blocks a prompt that begins `<channel source="plugin:interweave:`, after writing the marker; the watch delivers the message on release; read back live after the managed reinstall (j1730) |
| 2027-01-02 | A project's env cannot steer the hooks | §5 rule 9: a project settings `env` key wins over the launcher's export in the hook process (read back live on Claude Code 2.1.332, SessionStart and UserPromptSubmit; PreToolUse not measured); `fabric_settings.py --project` refuses a steering key on `--write` and `--check` (#838 review Risk 1, j175) |
| 2027-01-02 | The start drain ends in a verdict | §5 rule 2: the workspace template's drain line says on stdout which of six outcomes happened; a refusal or failure on stderr alone reached the session as silence (j190, `tests/test_session_start_drain.py`) |
