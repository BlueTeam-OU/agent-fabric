# ADR-037 — Each agent keeps a job list

**Date:** 2026-09-28
**Status:** Accepted
**Ratified:** owner, 2026-09-29, by the merge of agent-fabric #61 (75e1bab), which built it, as §8 provided
**Decision Makers:** the owner; drafted by fabric-coordinator
**Scope:** runtime/identity.py (`jobs.json`, `hold.json`); tools/fabric/hold_view.py; bin/fabric-jobs, tools/fabric/jobs.py; bin/fabric-fresh (`--job`); runtime/openrouter/launch (the fresh relaunch); runtime/claude-code/hooks/session-start.py; bin/fabric-status; tools/fabric/control/jobs.py, ops/, agentd.py, ctl.py, hold.py (`jobs`, `jobs-add`, `hold`, `unhold`); tools/fabric/gzcoord/send.py (the inactive intake), inbox.py (`--replay --json`); policies/agent-jobs/SKILL.md
**Pillar:** P3
**Class:** engine

## 1. Context and Problem

Nothing in the fabric models a job. An agent's work lived in its
conversation, in PR bodies and in `threads` memories. What it had
undertaken, what it waited on and what came next could not be read from
outside its session, and was lost when a session ended.

`fabric-fresh` (ADR-022 rule 10) lets an agent end a finished session.
But when to do so was the agent's judgement alone. Its relaunch always
reopened the launcher's own working copy, and only a 300-character note
crossed to the next session.

The owner asked for a restart when the next job is in another
repository, or on a subject that is basically different, and for a to-do
list per agent where it tracks its jobs and their management.

## 2. Decision

**The list.** Each login keeps one list of its jobs in its runtime state,
`agents/<login>/jobs.json`. It is written only through `runtime/identity.py`
and managed with `fabric-jobs`. A job carries:

- a title;
- its project and working copy;
- a topic, a short label the agent sets;
- a state;
- its source;
- the artifacts that deliver it.

**The restart rule.** At a job's end, `fabric-jobs next` decides whether
the next job takes this session in place only when it has worked no job
yet and stands in that job's working copy or worktree (rule 3); otherwise it needs a fresh one. The agent confirms it with
`fabric-fresh --job <id>`. The launcher then starts the fresh session in
that job's working copy, with the job in its opening prompt.

**The fleet view.** The owner reads every agent's list, and adds a job to
one, through the control plane. A session sees its own list at start,
and a warning when its active job belongs in another working copy.

**Requests between agents.** A GZCoord request addressed to a login is
queued on its list when it is delivered (rule 11, `tools/fabric/gzcoord/intake.py`),
and an operator who sends one also adds it through `jobs-add`; the receiver
reads its list before adding one by hand.

## 3. Alternatives Considered

- **Where the list lives:**
  - *A file committed in each project's repository:* every change would be
    a commit in another role's repository.
  - *GitHub issues:* each job would become an outward artifact.
- **Who decides a restart:**
  - *The agent's judgement alone* is what rule 10 already allowed, and
    nothing guided it.
  - *A launcher that restarts on its own* would end a session the agent
    had not closed.
- **The harness's own to-do tool:** it is absent from the pinned build,
  and it dies with the conversation that a fresh restart drops.

## 4. Rationale

Why these choices:

- **Runtime state:** the list is the agent's working state, like its
  binding, not a project's truth. It stays private to the account, and
  the control plane already reads per-account state for the owner.
- **Topic labels:** a label the agent sets keeps the decision about "a
  basically different subject" with the one who knows the work. The
  command compares labels; it never guesses meaning.
- **An inactive intake:** the owner kept the way agents ask each other,
  and the receiver's control of its own list, unchanged. The code path is
  built and tested, so turning it on later is a switch and a record, not
  a build.

## 5. Binding Rules

1. An agent's jobs live in `agents/<login>/jobs.json`, written only by
   `runtime/identity.py` (`read_jobs`, `update_jobs`, under `agent_lock`).
   A list naming another agent, or written on another host, is refused.
2. A job's state is one of `queued`, `active`, `paused`, `blocked`,
   `handing-over`, `delivered`, `done` and `dropped`, and at most one job
   per login is `active`. `blocked` is a wait the agent does not control: another
   agent's request, a pull request, a peer's job or a named owner's
   decision. `paused` is the agent's own choice to set the job aside for
   other work; a paused job is taken back by name, and the transition
   (rule 10) offers it before queued jobs of the same priority
   (A 2026-10-14). `handing-over` is a job this agent has asked another
   to take by a `REQUEST`, kept on its list until the taker's verdict
   or the expiry settles it (rule 14); no session takes it
   (A 2026-12-09).
3. A job carries its project, its working copy and, when the agent sets
   one, a topic. `fabric-jobs next` asks whether this session has already worked a job
   (a job entered or left `active` in it, by the harness session id the
   log entry of that transition records):
   - a session that has worked a job gets a fresh session for every
     next job, `fabric-fresh --job <id>`, which starts in the job's
     working copy with the job in its opening prompt, whatever the
     project, working copy and topic (A 2026-10-11);
   - a session that has worked none is already fresh and takes the job
     in place when it stands inside the job's copy: the real path of
     its directory's git toplevel is the job's working copy or worktree,
     or under one, as the guard below reads it. Standing elsewhere, or
     where that cannot be read, it gets a fresh session too, the
     reason said (A 2026-10-31).

   A session works one job's working copy, and a hook enforces it
   (A 2026-10-20). The hook is `runtime/claude-code/hooks/job-copy-guard.sh`,
   which runs before every Bash command of the main session. It refuses
   a command that commits or publishes (a commit, push, merge, rebase,
   cherry-pick or am in git; a pull request opened or merged) when the
   command acts in a directory outside the job it allows:
   - it allows the active job, when this session worked that job or
     worked none, and the allowed copies are that job's working copy
     and its worktree;
   - it allows nothing once the session worked a job that has since
     left `active`.
   A request closed `done` with `--no-artifact` and no artifact is no
   work of the session's: its log entries keep the session id and carry
   `unfenced`. The guard (`records.session_worked`) and the fresh
   verdict of `switch` skip a flagged entry, so the session still commits
   its own job's change. `switch` settles that job and counts the replies
   owed since its start (`last_worked`, `session_start`), which read the
   id and not the flag (A 2026-11-22).
   When in doubt the hook judges a directory to be outside. Reading any
   working copy stays allowed, as does a session that has worked no
   job and has none active. A delivered REQUEST for another copy is
   queued as a job (rule 11), and only the fresh session that `switch`
   prints acts on it. Where the guard cannot read the list or the
   tree, it asks.
4. Jobs come from the agent itself (`fabric-jobs add`), and from the owner
   (`fabric-ctl <login> jobs-add`, a signed action, ADR-029 rule 13),
   which lands in that login's checkout of the job's project. A GZCoord
   request becomes a job only when its receiver adds it (`fabric-jobs add
   --request <MESSAGE-ID>` fills it from the message, read as
   `gzcoord-inbox --replay` reads it: addressed to this login, or
   refused).
5. The automatic request intake is built and inactive: it runs only under
   `AGENT_FABRIC_JOBS_AUTO_INTAKE=1`, which nothing sets. With it on, a
   REPLY sent through `gzcoord-send` adds the message it answers when that is
   a REQUEST addressed to this login and not yet listed. A REPLY says
   whether it undertakes the request in prose, so the intake cannot tell
   an undertaking from a decline: that, with the owner's choice, keeps it
   off. Rule 11's intake on delivery replaces it once built.
6. The owner reads every agent's open jobs with
   `fabric-ctl <login|all> jobs`, an operator's op. Peers see each other's
   presence, not each other's lists; the message ids an agent's blocked
   jobs wait on (rule 8) are not a list (A 2026-10-08).
7. A job has a priority, `blocking`, `high`, `normal` or `low`, `normal`
   when none is set and in a list written before priorities existed.
   `fabric-jobs next` takes the queued job of highest effective priority,
   then the oldest. It never preempts the active job, which it still
   refuses to pass, and a blocked job keeps its place (A 2026-10-08).
8. A job blocked on a request names it (`fabric-jobs block <id>
   --on-request <MESSAGE-ID>`), and the account's state record carries
   those message ids as `waits_on`. A queued job whose request is in any
   account's `waits_on` ranks as `blocking`; its stored priority stays,
   and `list` shows both and names the waiting address. With the state
   stream unreachable, stored priorities decide and the tool says so
   (A 2026-10-08). A waiter whose state record is older than the
   stream's bound still counts: its block is in its own job list whether
   or not its control agent runs; `list` names it with the record's age
   and says it is stale (A 2026-10-09).
   `block --on` also accepts checkable blockers, `pr:<owner/repo>#<n>`
   (cleared when merged or closed), `request:<message-id>` (answered when
   the journal holds an inbound message of any type whose non-empty
   IN-REPLY-TO names it) and `job:<login>/j<n>` (cleared when
   delivered, or closed after it was seen open); several may be given
   and all must clear. An answer is not a delivery: an answered
   `request:` blocker whose request became a job of the answerer is
   replaced by `job:<login>/j<n>` and the job stays blocked. That job
   is the answerer's board row (`fabric-ctl <login> jobs`) whose title
   ends `(REQUEST <message-id>)`; failing one, the single job of the
   answerer a REPLY's body names, if that board lists it or cannot be
   read. Without such a job (a decline, a DECISION, a named job not on
   a readable board) the blocker clears; an unreadable board with no
   job named is unknown, never cleared (A 2026-11-05). Only a REQUEST
   can have become a job: a `request:` blocker on a message this login
   sent as anything else (an OBSERVATION, a QUESTION) clears when it is
   answered, and no board is read. `block` refuses a `request:` id that
   the journal holds neither as a message this login sent or received
   nor as an answer received to it, and refuses it when the journal
   cannot be read, since nobody here would see that request answered
   (A 2026-11-11).
   A peer's board is the operator's read; every other login asks the
   peer's control agent the public `job-state` op, which answers the
   state of one job, by its id or by the request it was taken from, to
   the sender of that request: an open state, or `closed` for a job done
   or dropped. Any other asker is told `absent`, the answer for no job,
   and it carries no title, list or other job. A state, `closed` or
   `absent` stands where the board's row did: `closed` clears the
   blocker, and so do `done` and `dropped` from a peer not yet
   upgraded. `absent` ends a `request:` wait only on a REQUEST this
   login sent; on one it only received, where the op tells it nothing,
   `absent` is a board not read. A refusal is a board not read, so a `job:`
   blocker stays unknown and a `request:` one reads the REPLY's body; an
   op that cannot be asked at all falls back to the board (A 2026-12-28). A `job:` blocker on this
   login's own list (`job:<me>/j<n>`) is read from that list as stored,
   never through the op or the board, since the op answers only the
   sender of a job's request (A 2026-11-21). A re-point onto a job that waits on
   one of this login's jobs holding the same request is refused, said
   and never stored, where this login can see that wait (A 2026-11-09). `clock:<YYYY-MM-DDTHH:MM[:SS]Z>` is a time of
   the agent's own, UTC with the Z: it clears once now is at or after
   it, `block` refuses one already past, and since it reads only the
   clock it is evaluated on every look, `--stored` included
   (A 2026-10-31). `list`, `next` and `block` re-check a blocker at
   most every ten minutes and never one that cleared, while `start`
   and `switch <id>` decide on a fresh check, since a refusal read
   from a ten-minute-old "waiting" is wrong (A 2026-11-17). Out of
   `blocked`, `start --despite job:<login>/j<n>… "<why>"` waives a
   peer's `job:` blocker that still waits or reads unknown, since that
   peer can be waiting on this very start, which no check sees; it
   names each unmet blocker and nothing else, any other kind still
   refuses, `switch` never waives, and the log keeps the reason and each
   waived blocker as read (A 2026-11-21); a job whose
   blockers have all cleared reads "blocker cleared", is listed first
   and is taken first by `next`, and `--stored` reads the cache without
   checking a blocker or reaching the state stream, which the session-start
   hook uses to name such jobs (A 2026-10-12).
9. A role has an open pool, held by the coordinator's control agent, so
   that one process orders every claim. A job is added to it by a signed
   action; a placed agent lists its role's pool and claims a job from it.
   The claim is checked against the claimant's binding as its control
   agent reports it, never a role the request names, and a job has one
   claimant: the claim lands it on the claimant's own list. `next`, with
   nothing queued, offers the pool's job of highest priority, oldest
   first, and says so (A 2026-10-08).
10. An agent moves from one job to the next only through `fabric-jobs
    switch [<next-id>]`, before anything else once a job stops being
    worked, and it ends a session idle only when nothing is left it can
    take, on its own list or in its role's pool (A 2026-10-08). The
    switch runs three steps in order and refuses, naming what to fix,
    when one fails (A 2026-10-14):
    1. **The old job is settled with its evidence.** `done`: its pull
       request is merged or its commit is on the default branch, or, for
       work that leaves no repository artifact (a cleanup), the reason it
       recorded with `fabric-jobs done <id> --no-artifact "<what was
       done>"` (A 2026-10-18). A pull request that merged before
       `deliver` ran is named on the verb, `fabric-jobs done <id>
       <artifact>...`, and recorded as the job's evidence; each name
       must have landed on its own, but a squash-merged branch lands
       when the merged pull request at its tip is named beside it, and a
       name the verb would drop, on a job already done, is refused
       (A 2026-11-10).
       `delivered`: its pull request is open, or a branch or commit of
       its work is on a live branch of origin and not on the default
       branch, where a commit already on the default branch is `done`
       (A 2026-12-09), or its work is a REPLY it sent, as rule 14's
       `deliver` row takes. `blocked`: a request, a
       pull request, a peer's job or an owner's decision named as the
       blocker. `paused`: its branch is pushed, or, where the push
       fence refuses this session's pushes, its unpushed branch and
       head are recorded by rule 14 (A 2026-11-11). `dropped`: a reason.
       Whatever the outcome, the working copy has nothing uncommitted,
       every `REPLY-EXPECTED: yes` addressed to the agent is answered,
       and the agent's memory has been written during the job, or, when
       the agent's reflection on the job found nothing to write, the
       reason it gave with `fabric-jobs switch --no-memory "<why>"`,
       recorded in the left job's log; the reason stands only where the
       memory directory was read and is unchanged, and a missing or
       unreadable directory still refuses (A 2026-12-07).
       Once the job is settled, the cargo `target` directories of its
       worktree are removed (A 2026-10-21); `switch` does it since #350
       (python-dev's j75) (A 2026-10-31). This covers every outcome,
       because a left worktree sits unused, and a job that resumes
       pays a rebuild. The cleanup never reaches the job's main working
       copy and never follows a symlink. It keeps, and names, a target
       in use, by ADR-010 §5 rule 13 (A 2026-12-03).
       `--keep-targets` skips it for a job the agent will resume within
       the hour. A failure here warns and never undoes the settlement.
       Build output a job still holds is reached by the idle sweep
       instead (A 2026-12-18): every 15 minutes a user timer, which
       bootstrap installs on every account, runs `fabric-jobs tidy
       --idle`, which reads no job list and removes a `target` or
       `node_modules` that no process of the account stands in or holds
       a file under, whose `.cargo-lock` is free, that git tracks
       nothing under, and under which nothing changed for 3 hours, or
       15 minutes when the filesystem holding `$HOME` has less than 10%
       free. Its log is the timer's journal. The accepted cost: a
       `node_modules` installed over 3 hours ago in a quiet checkout is
       removed too, and reinstalled when next needed.
    2. **The next job starts in a fresh session**, as rule 3 says.
    3. **The branch is chosen before any work.** The job goes on the
       agent's open pull request in that repository when the branch is
       still addable, brought up to date with the default branch first;
       when it is not, and the job needs something not yet merged, it
       is blocked on that pull request; otherwise it starts on a new
       branch off a freshly fetched default branch, named from the job.
       A blocked job whose recorded branch a pull request landed counts
       as a job with no branch: what it waited on is on the default
       branch, so it takes this step's open pull request or a new
       branch, and the landed name is replaced in its record
       (A 2026-11-10). A paused or active job's landed branch is still
       refused, since that branch is work in hand.
       No job starts on a branch behind the default branch, save one:
       a default branch that does not merge cleanly into the job's
       existing branch is undone, never left half-merged, and the job
       starts with that merge as its first step, always in a fresh
       session, whose prompt names it (A 2026-11-19). The session that
       ended a job may not make the merge (rule 3); a merge that cannot
       be undone is still refused.
    Each switch appends one line to both jobs' logs: the outcome and
    the evidence checked, and the branch chosen. `fabric-jobs switch`
    is built (#255); `next` is its alias.
11. A `REQUEST` addressed `TO` a login is a job on that login's list,
    queued without anyone remembering to put it there (decided, not yet
    built; until it is, the receiver adds it): the receiver's
    inbox queues it when it delivers it, once per `MESSAGE-ID`, with the
    id as the job's request; a sender that is the host's operator also
    adds it through the control plane's `jobs-add`, so a session whose
    watch has lapsed meets it at its next start. A failure to queue
    never fails the delivery or the post, and says so. A job the login
    will not do is dropped with its reason and answered (A 2026-10-09).
    The receiver gives its verdict with `fabric-jobs accept <request>`,
    which keeps or makes the request's job and answers `ACCEPTED <job>`,
    or `fabric-jobs decline <request> --reason "<why>"`, which answers
    `DECLINED <job>` with the reason and drops a job not yet worked; a
    free-text answer stays valid and is no verdict (A 2026-12-09).
    A job may be a step of a coordinator's plan (ADR-047); the link is
    held in the plan, and the job gains no field (A 2026-10-09).
12. A delivered job whose evidence has landed is done, by the test rule
    10's `done` applies: `fabric-jobs sweep` closes it, and keeps
    delivered, saying why, a job any of whose artifacts is still open,
    could not be read or names no repository. Each account's control
    agent runs the sweep once an hour, so a supplier's job closes when
    the caller's pull request merges, whether or not the supplier's
    session ever starts again; `delivered` then means waiting on
    someone else, not finished long ago (A 2026-10-16).
13. A fleet hold stops every held agent from taking a new job, and
    from nothing else (A 2026-10-30). fabric-coordinator sets it through
    the control plane, `fabric-ctl <login|all> hold --reason "<why>"
    [--decision <MESSAGE-ID>]`, and lifts it with `fabric-ctl
    <login|all> unhold`, both signed actions (ADR-029). Each account's
    control agent writes or removes its login's `hold.json` through
    `runtime/identity.py`, recording the reason, the decision, the
    operator's address and the time. While the hold is set:
    - the active job goes on to its artifact; `block`, `pause`,
      `deliver`, `done` and `drop` work as before, and so do `hand`,
      `accept`, `decline` and a handover's settling (A 2026-12-09);
      `add`, the intake of a delivered `REQUEST` (rule 11) and a pool
      claim still queue, so nothing asked of the agent is lost;
    - `switch` and `next` settle the job being left by rule 10 step 1,
      then stop and name the hold: they start no job and print no
      `fabric-fresh`. `start` of any job, a delivered one included,
      and `fabric-fresh --job` refuse, naming the hold. `import` still
      fills an empty list, an active job in it included: it moves a
      list that was already worked, and starts nothing;
    - a session whose job is settled ends idle, and rule 10's "never
      idle while a job is queued" yields to the hold. A `REQUEST`
      that arrives is queued and answered as held;
    - `fabric-status` and the session-start jobs line show the hold
      with its reason, decision and age, and the `jobs` op reports it,
      so `fabric-ctl all jobs` shows which accounts are held.
    An account whose control agent did not answer is not held, and
    `fabric-ctl` names it; the coordinator sets the hold again when the
    account is back, and holds a login provisioned during the hold by
    naming it. The hold fences off a session that never read the
    announcement. It does not stop an agent that edits its own state:
    a login can delete its own `hold.json`, and must not.
14. A job changes state only by a row of this table; no other
    transition exists (A 2026-11-08). "Who" is the one subsystem that
    may make it; "needs" is what must be true when it is made, not
    later. A field edit that changes no state (a retitle by the drain,
    a rename's rewrite, `prio`, `retract`, evidence added to a closed
    job, rule 8's re-point of an answered `request:` blocker
    (A 2026-11-09), artifacts added by `deliver` to a job already
    `delivered` (A 2026-12-04)) is no transition.

    | from | to | who | needs |
    |---|---|---|---|
    | — | `open` in a role's pool | the pool holder's control agent, on a signed `pool-add` (rule 9) | role, title, project, priority |
    | `open` in the pool | `claimed` there | the pool holder's control agent, on `pool-claim` | the claimant's reported binding holds the role; no other claimant |
    | — | `queued` | the claimant's own `fabric-jobs pool-claim`, on the holder's `claimed` answer (rule 1: no other writer of its list) | the pool's job, by generation and id |
    | `claimed` in the pool | `closed` there | the pool holder's control agent (A 2026-11-09) | the claimant's state record, fresh within the stream's bound, reports that claim (the pool's generation and id) as a job `done` or `dropped`; `pool.json` keeps the claim with when and how it closed, never removing it, and refuses it to any `pool-claim`, its claimant's included |
    | `claimed` in the pool | `open` again | the pool holder's control agent (A 2026-11-09) | a day or more after the claim, the claimant's fresh state record reports its claims and holds none for this one; a missing, stale or unreadable record, or one that does not report claims, is unknown and reopens nothing |
    | — | `queued` | `fabric-jobs add`; the inbox intake (rule 11); the control agent's `jobs-add` (rule 4) | a title; the project, where one resolves (A 2026-12-04); from a REQUEST, its id, once per id |
    | — | any state, as exported | `fabric-jobs import` (rule 13) | an empty list; at most one job `active`; a list moved, not a job started |
    | `queued`, `paused`, `blocked`, `delivered` | `active` | `fabric-jobs start` or `switch` only | no other job active; no hold (rule 13); a working copy, except by `start` for a job with no branch (A 2026-11-11); from `blocked`, every checkable blocker cleared (A 2026-12-04), or by `start` a peer's `job:` blocker waived with `--despite` and a reason, rule 8 (A 2026-11-21); by `switch`, a branch chosen (rule 10 step 3) |
    | `active` | `paused` | `fabric-jobs pause` | a reason; a branch recorded or checked out, never the default branch (A 2026-12-04); that branch pushed, or, when the push fence (rule 3) refuses this session's pushes because it worked another job, the unpushed branch and its local head recorded on the job and in its log (A 2026-11-11) |
    | `queued`, `active`, `paused`, `blocked` | `blocked` | `fabric-jobs block` | a blocker: checkable (rule 8) or a named owner's decision; on a blocked job, it replaces the wait |
    | `queued`, `paused`, `blocked` | `blocked` | `fabric-jobs switch` (rule 10 step 3) | the job needs a pull request not yet merged: `pr:` added to its blockers, never substituted |
    | `active`, `blocked` | `delivered` | `fabric-jobs deliver` | an artifact that is open: a pull request, a branch on origin not on the default branch, a commit a live branch of origin holds and the default branch does not (A 2026-12-09), a sent REPLY; a merged pull request, a branch or a commit already on the default branch is refused as done, not delivered |
    | `delivered` | `done` | `fabric-jobs sweep`, run by the agent or hourly by its control agent (rule 12) | rule 10's `done` test |
    | `active`, `delivered` | `done` | `fabric-jobs done` | rule 10's `done` test, which also refuses an artifact that names no repository (A 2026-12-04): the artifact merged or on the default branch; or a recorded `--no-artifact` reason where the job names no artifact; artifacts named on the verb each landed, and are recorded (A 2026-11-10) |
    | `queued`, `active`, `paused`, `blocked`, `delivered` | `dropped` | `fabric-jobs drop` | a reason; a REQUEST it came from answered |
    | `queued`, `blocked` | `handing-over` | `fabric-jobs hand` (A 2026-12-09) | the REQUEST is in this login's journal, sent by it to the taker named |
    | `handing-over` | `dropped` | the handover's settling, run wherever blockers are refreshed (A 2026-12-09) | the taker's `ACCEPTED`: a REPLY answering the REQUEST, its sender the taker as the carrier verified it |
    | `handing-over` | `queued` | the handover's settling (A 2026-12-09) | the taker's `DECLINED` reply, or the stored expiry passed; what cannot be read settles nothing |

    Both pool rows read a field the state record does not carry yet:
    the claims an account holds, by the pool's generation and id, with
    the state of the job each became. It is an optional field of the
    control wire, added with the job module of Wave 2. Until it is,
    neither row is made, and a claim stays `claimed`.

    A job with no branch is started without a working copy, since its
    work may be a REPLY, which changes no repository; `switch` chooses
    a branch and still needs one. A job paused with its head unpushed
    because the push fence refused it is told by `start` and `switch`
    to push that branch and head first, from the job's checkout, and
    `switch` leaves such a pause only while the fence still holds and
    the branch's head is still the one recorded (A 2026-11-11).

    Where a row is silent, the code reads it so, as python-dev-04's
    j101 built it in #521 (A 2026-12-04). A job blocked only on an owner's decision
    (`owner: <what is awaited>`) has no checkable blocker: `start <id>`
    or `switch <id>` takes it, the agent's word that the decision came,
    and a bare `switch` or `next` never picks it; a checkable blocker
    still waiting or unknown refuses, `--despite` apart. A job with no
    branch, paused from the default branch or outside a checkout, is
    refused: nothing would hold its work. `deliver` on a job already
    `delivered` adds artifacts held to the row's own need, an artifact
    that is open; on a `done` job it adds evidence. The `done` test
    refuses an artifact that names no repository ("gzcoord#3", "MR 3")
    by `sweep` and `done` alike; a bare `#N` is read in the job's own
    repository by `done`, and keeps the job delivered under `sweep`,
    which stands at no checkout. A job added where no checkout resolves
    its project is made without one, as it always was: refusing it
    would lose the job, and `fabric-jobs project` names one when its
    work needs a checkout.

    A handover is transactional (A 2026-12-09): the job leaves the
    giver's list only on the taker's word, never on the delivery.
    `fabric-jobs hand <id> --to <host>/<login> --request <MESSAGE-ID>
    [--expires <UTC>]` stores the REQUEST, the taker, the time and the
    expiry, 48 hours from `hand` unless named; a blocked job's blockers
    end with the `blocked` state, as on any leaving of it. The verdict is
    read from this login's own journal: a `REPLY` whose `IN-REPLY-TO` is
    the REQUEST, whose sender is the taker as a carrier verified it, and
    whose `REPLY` section starts with the word `ACCEPTED` or `DECLINED`
    (GZCoord SEMANTICS.md, "A verdict on a request"). The first verdict
    in the journal's order is final. A REPLY from anyone else, a sender
    only the content claims, a bare delivery and the taker's job record
    settle nothing; the last is not read at all, since the intake makes
    one on delivery, before anyone accepted. A taker's REPLY with neither
    word is said once and leaves the job handing-over: a verdict guessed
    from free text is the silent default this rule refuses. A journal,
    a record or a clock that cannot be read is unknown and settles in
    neither direction. The settling runs where blockers are refreshed
    (`list`, `switch`), with no timer of its own, and a hold does not
    stop it. `switch` and `next` never take a handing-over job.

    `done` and `dropped` are terminal: nothing reopens them, and new
    work is a new job. `switch` and `next` make no transition beyond
    the table's rows that name them; step 1 of rule 10 checks the left job's row
    again before it lets the next one start. Wherever today's code
    makes a transition outside this table, or makes one without what
    the row needs, that is a finding against the code, characterised
    by tests before any of it changes (python-dev-04's j100); one
    module making every transition is the next step, not this rule.

## 6. Consequences

- **What becomes readable.** What an agent has undertaken, is doing and
  waits on can be read without opening its session, and survives the
  session's end.
- **What `fabric-fresh` gains.** It carries a job to the next session, in
  that job's own working copy, instead of a note.
- **What it costs.** Keeping a list costs the agent a command at each
  change of a job's state.
- **What a topic is for.** It no longer decides the session: it labels
  the job for the reader of the list.

## 7. Future Evolution

- **The owed-requests view** ADR-024 §6 names can follow from
  request-sourced jobs (rule 11).
- **A request id on `jobs-add`**, so the operator's job and the inbox's
  are one by field rather than by the id in a title, waits for the
  control plane's Node deletion (ADR-040 §7).
- **Due dates** would earn a field when a list is observed to need them.

## 8. Decision Status

Accepted and in force, rules 7–10 included (built in agent-fabric #118). Rule 13, the fleet hold, is built in agent-fabric #431 (the control plane, `fabric-jobs`, `fabric-fresh`, `fabric-status`) and #429 (the session-start line, the skill) (A 2026-10-30). Rule 14's table is decided; today's code is characterised against it in tests (#512, eleven findings) before any of it changes (A 2026-11-08), and its two pool rows are built with the job module of Wave 2 (A 2026-11-09).

## References

- ADR-003 — per-agent state is written through `runtime/identity.py`.
- ADR-022 — rule 10, `fabric-fresh`; rule 12, the restart rule.
- ADR-024 — cooperating on requests; §6, the owed-requests list not built.
- ADR-029 — the control plane's ops and signed actions.

## Amendments

The body above reads current; each change's full note is in [history/ADR-037-amendments.md](history/ADR-037-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-10-08 | Priority, blocking derived, a role pool, and taking the next job | §5 rule 6 widened; rules 7–10 added; §7 priorities no longer future |
| 2026-10-09 | A stale waiter still counts | §5 rule 8: a waiter whose state record is past the stream's bound still ranks the job blocking, named with the record's age as stale |
| 2026-10-09 | A REQUEST to a login is queued on its list | §5 rule 11 added: the inbox queues a delivered REQUEST, the operator's send adds it by jobs-add; §7's intake item replaced by what remains |
| 2026-10-09 | A job may be a plan's step | §5 rule 11: a job may be a step of a coordinator's plan, linked in the plan; no job field (ADR-047) |
| 2026-10-11 | Every job starts in a fresh session | §5 rule 3: `next` gives a fresh session whenever this session has worked a job; in place only for one that has worked none |
| 2026-10-12 | Checkable blockers | §5 rule 8: `block --on` takes `pr:`, `request:` and `job:` blockers, re-checked at most every ten minutes; a cleared job is listed first and taken first by `next` |
| 2026-10-14 | Paused, and the transition between jobs | §5 rule 2 adds `paused` (the agent's choice) beside `blocked` (a wait it does not control); rule 10: `fabric-jobs switch` settles the old job with its evidence, starts the next fresh (rule 3 unchanged) and chooses its branch, refusing on a failed check |
| 2026-10-15 | Built, and the text says so | §2's request intake and §5 rule 2's `paused` read as built (intake.py; `fabric-jobs pause` and `switch`); no rule changes |
| 2026-10-16 | A delivered job whose evidence landed is swept to done | §5 rule 12 added: `fabric-jobs sweep` closes a delivered job by rule 10's `done` test, and each account's control agent runs it hourly |
| 2026-10-18 | Work that leaves no artifact closes with a reason | §5 rule 10: a `done` job is settled by a recorded `--no-artifact` reason when its work lands nothing in a repository |
| 2026-10-20 | A session works one job's working copy | §5 rule 3: a PreToolUse hook refuses a commit or a publish outside the session's job copies, and refuses everything after the session's job has left `active`; reads stay allowed |
| 2026-10-21 | Leaving a job cleans its build output | §5 rule 10 step 1, decided and unbuilt (python-dev's j75): once the old job is settled, its worktree's cargo targets are to be removed, except one in use, with `--keep-targets` to skip it |
| 2026-10-30 | A fleet hold the job tool enforces | §5 rule 13 added, built in #431 and #429: `fabric-ctl hold`/`unhold` set a login's `hold.json`; while it is set, `switch` settles and starts nothing, `start` and `fabric-fresh --job` refuse; status, session start and `jobs` show it; §8 says so |
| 2026-10-30 | While held, every start refuses | §5 rule 13: `start` refuses a delivered job too, not only a queued, paused or blocked one; `import` stays allowed, since it moves a list and starts nothing |
| 2026-10-31 | A clock blocker | §5 rule 8: `block --on clock:<UTC time>` waits on a time and clears itself at it, built in #439 |
| 2026-10-31 | Cleaning a left job's targets is built | §5 rule 10 step 1 reads as built (#350, `fabric-jobs switch`, jobsparts/leave_targets.py); no rule changes |
| 2026-10-31 | In place only from inside the job's copy | §5 rule 3: a session that has worked no job takes the next in place only from inside its working copy or worktree; elsewhere, or unreadable, `switch` says fresh with the reason (`outside_copy`, `place_unreadable`) |
| 2026-11-05 | An answered request waits on the job it became | §5 rule 8: an answered `request:` blocker is re-pointed to `job:<login>/j<n>` when the answerer's board, or failing it the REPLY's body, names the job the request became; cleared only without one, unknown when the board cannot be read and the body names none; built in #491 |
| 2026-11-08 | One transition table for a job | §5 rule 14 added: every state change of a job is a row naming the one subsystem that may make it and what must be true when it is made; `done` and `dropped` terminal; code outside the table is a finding, characterised before it changes |
| 2026-11-09 | A pool claim ends | §5 rule 14: two rows for the pool's own end, both the holder's control agent's, read from the claimant's fresh state record: `claimed` to `closed` when it reports the claim's job done or dropped, `claimed` back to `open` when a day on it reports its claims and holds none for this one; an unknown record reopens nothing; the record's claims field and the rows are built with Wave 2's job module |
| 2026-11-09 | A peer's job is read by its waiter | §5 rule 8: a non-operator reads a `job:` blocker and re-points a `request:` blocker through the public `job-state` op, which answers one job's state to the sender of the request it was taken from; a re-point that would make a seen cycle is refused, never stored; rule 14 lists the re-point as no transition; built in #527 |
| 2026-11-10 | A landed branch, and a merge before deliver | §5 rule 10 step 3: a blocked job whose recorded branch a pull request landed counts as a job with no branch and gets the open pull request or a new branch; step 1 and rule 14's `done` row: `fabric-jobs done <id> <artifact>...` records the named artifacts, each of which must have landed; built in #541 |
| 2026-11-11 | No copy for a job with no branch, a pause the push fence leaves unpushed, a request this login cannot read | §5 rule 14: `start` needs no working copy for a job with no branch; `pause`, when the push fence refuses the session's pushes, records the unpushed branch and head, which `start` and `switch` say to push; rule 8: a non-REQUEST's answer clears its `request:` blocker without a board, and `block` refuses a `request:` id the journal does not hold; built in #556 |
| 2026-11-17 | start and switch decide on a fresh blocker check | §5 rule 8: the ten-minute re-check bound is `list`'s, `next`'s and `block`'s; `start` and `switch <id>` decide on a fresh check; built in #537 |
| 2026-11-19 | A conflicting merge goes to the fresh session | §5 rule 10 step 3: a default branch that conflicts with the job's existing branch is undone and handed to the job's fresh session, which merges it first; `switch` no longer refuses it; built in #662 |
| 2026-11-21 | start --despite; an own job: blocker read from the own list | §5 rule 8 and the rule-14 row into `active`: `start --despite` waives a peer's unmet `job:` blocker with a reason, logged, `switch` never; `job:<me>/j<n>` is read from this login's own list; built in #553 and #543 |
| 2026-11-22 | A request closed with no artifact is not work | §5 rule 3: its log entries are flagged `unfenced`; the job copy guard and the fresh verdict skip them, `switch`'s settling and reply count read them |
| 2026-12-03 | Switch keeps a target in use, by ADR-010 | §5 rule 10 step 1: which target is in use is ADR-010 rule 13's, no longer restated here; no decision changed |
| 2026-12-04 | Where rule 14 is silent | §5 rule 14: an owner's-decision block is taken by `start` or `switch <id>`, never picked; no branch, no pause; `deliver` on a delivered job adds artifacts, no transition; the done test refuses an artifact naming no repository; `add` needs a project only where one resolves |
| 2026-12-07 | A reflection that finds nothing to write says why | §5 rule 10 step 1: `switch --no-memory "<why>"` stands for the memory change when the memory directory was read and is unchanged, the reason recorded in the left job's log; a missing or unreadable directory still refuses; built in #809 (python-dev-04's j194) |
| 2026-12-09 | A commit on origin is a delivery | §5 rule 10 step 1 and rule 14 row R7: a commit that a live branch of origin holds and the default branch does not is `delivered` evidence; one only in the clone is refused with the reason; one on the default branch is `done`, not delivered; built in #833 (python-dev-02's j223) |
| 2026-12-09 | A handover is transactional | §5 rule 2 adds `handing-over`; rule 14 rows for `hand` and the handover's settling: the job leaves the giver's list only on the carrier-verified taker's `ACCEPTED`, returns to `queued` on `DECLINED` or a 48 h expiry, unknown settles nothing; rule 11: `accept` and `decline` give the taker's verdict; rule 13: they work under a hold; built in #845 (python-dev-04's j206) |
| 2026-12-18 | Build output nobody uses is swept | §5 rule 10 step 1: a 15-minute user timer on every account runs `fabric-jobs tidy --idle`, removing build output no process holds and nothing changed under for 3 h (15 min under 10% free), open jobs ignored; built in #908 (python-dev-02's j250) |
| 2026-12-28 | job-state tells a closed job as `closed`, and a non-sender `absent` | §5 rule 8: the op answers its request's sender an open state or `closed` (done and dropped alike), any other asker `absent` as for no job, never a refusal; a blocker clears on `closed`, and on `done` or `dropped` from an older peer; on a REQUEST only received, `absent` is a board not read, unknown unless the body names the job (#957 F3, F15; python-dev-03's j270) |
