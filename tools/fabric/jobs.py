#!/usr/bin/env python3
"""tools/fabric/jobs.py — the agent's own job list (agent-fabric ADR-037),
behind bin/fabric-jobs.

    fabric-jobs add "<title>" [--topic T] [--project P] [--working-copy W] [--priority P]
    fabric-jobs add --request <MESSAGE-ID|seq> [--topic T] [--working-copy W] [--priority P]
    fabric-jobs list [--all] [--json] [--stored] [--cached]
    fabric-jobs prio <id> <blocking|high|normal|low>
    fabric-jobs start <id> [--despite job:<login>/j<n>… "<why>"]   --despite: the peer's job waits on this very start; recorded in the log
    fabric-jobs pause <id> "<why>"
    fabric-jobs block <id> "owner: <the decision awaited>"
    fabric-jobs block <id> --on-request <MESSAGE-ID> ["<on what>"]
    fabric-jobs block <id> --on <blocker> [--on <blocker>…] ["<on what>"]   blocker: pr:<owner/repo>#<n> | request:<message-id> | job:<login>/j<n> | clock:<YYYY-MM-DDTHH:MM[:SS]Z>
    fabric-jobs hand <id> --to <host>/<login> --request <MESSAGE-ID> [--expires <UTC>]   hand a queued or blocked job over: it stays here, handing-over, until the taker answers (jobsparts/handover.py)
    fabric-jobs accept <request>                                 the taker: the request's job on this list, then the REPLY "ACCEPTED jN" to the giver
    fabric-jobs decline <request> --reason "<why>"               the taker: the REPLY "DECLINED jN" and the reason; the job dropped
    fabric-jobs deliver <id> <artifact>...
    fabric-jobs retract <id> <artifact>                          remove one artifact, exactly as recorded, in any state; noted in the log
    fabric-jobs done <id> [<artifact>...] [--no-artifact "<what was done>"]   the artifacts named are recorded and are the evidence (a pull request merged before `deliver` ran: `deliver` refuses it as done, not delivered); the reason is the evidence of work that leaves no artifact
    fabric-jobs sweep [--dry-run]                                delivered jobs whose evidence has landed become done
    fabric-jobs tidy [--dry-run] [--idle [--quiet-minutes N]]    build output (target, node_modules) of every checkout under ~/projects no open job holds; --idle: any that nobody uses, open jobs ignored
    fabric-jobs drop <id> "<why>"
    fabric-jobs project <id> <project> [--working-copy W] [--forget-checkout]        re-point a job that has no branch or worktree yet (or sync it to its own worktree; or, when its recorded project is no registry id, one whose worktree is the repository of the checkout named); an id the registry does not hold is refused; logged on the job; --forget-checkout clears a branch and worktree recorded from another repository than W (j164), refused for any other
    fabric-jobs show <id> [--json]
    fabric-jobs export                                           this login's whole list, every state, as one versioned JSON document on stdout
    fabric-jobs import                                           that document on stdin into this login's EMPTY list; ids kept
    fabric-jobs switch [<id>] [--json] [--type feat|fix|docs|chore|test|refactor] [--needs-merged] [--repoint] [--keep-targets]
    fabric-jobs next [<id>] ...                                  alias of switch
    fabric-jobs pool-list [--role R] [--json]
    fabric-jobs pool-claim <pool id> [--topic T] [--working-copy W]

The list is agents/<login>/jobs.json, read and written only through
runtime/identity.py, under the agent lock. A job's project and working
copy are the ones the directory it was added in resolves to, unless given;
its topic is a label the agent sets, never guessed.
At most one job is active: `start` refuses a second, because "what am I
doing" has one answer.

`add --request` is how a receiver puts a GZCoord request it takes on its
list: the title, sender and project are read from the message through the
inbox's own replay (addressed to this login, or refused, SPEC §17; it
may take FABRIC_INBOX_REPLAY_WAIT_S seconds, 15 unless set, a malformed
value refused by name; the automatic intake's own 20 s bound on the run still applies), and a message already on the list is refused by name. Only the receiver runs
it (ADR-037 rule 4). The automatic intake in the GZCoord send
(tools/fabric/gzcoord/send.py) calls it with
--auto, which skips quietly what is not a REQUEST or is already listed;
that path runs only under AGENT_FABRIC_JOBS_AUTO_INTAKE=1, which nothing
sets (rule 5). A REQUEST addressed to a login is another path, always on:
the inbox queues it on delivery and the host operator's send asks the control
plane's jobs-add for it (tools/fabric/gzcoord/intake.py), both under the
title "<SUBJECT> (REQUEST <MESSAGE-ID>)". One REQUEST is one job whichever
path adds it and in whatever order or at once: every add checks, under the
list's lock, for a job holding the message as its source or naming it in its
title. `add --request` for such a message is refused by name; `add -- <title>`
with such a title prints "already listed jN ..." and adds nothing.

A REQUEST's project is, in order: --project; the project the registry maps the message's REPOSITORY to (the repository the
work is in: gzcoord-compose stamps PROJECT from the sender's directory unless it was given --repository, when it is the registry's project for it); PROJECT, only when
REPOSITORY is absent, unregistered, registered by two projects, or the registry cannot be read; `show` then prints why. Nothing a
REQUEST carries is a reason not to queue it.
The working copy is this login's of that project; when there is none the job is still listed, with none, and `start` refuses
by name until `project <id> <project> --working-copy DIR` names one, unless the job has no branch (`start` takes it: its work may be a REPLY, which changes no repository, j754); `switch` refuses a job with no working copy as before.
`project` re-points a job whose headers were both wrong; it is refused while the job has a branch or a worktree, but for naming that worktree and its own project, or for a job whose recorded project is no registry id when --working-copy is the target project's checkout and the repository its worktree is in (the one-job guard
and the sweep key on them) or is closed, and the old and new project are logged on the job. `show` prints "project from": the
--project, REPOSITORY, PROJECT or re-pointing that decided it (a job added before it was recorded, from the pool, or in a working copy with no --project shows none; one the sending side added
through the control plane says so, until the receiving side, which reads REPOSITORY, replaces that label while the job is queued and its project is the one the receiving side resolves).

`sweep` looks again at every delivered job of this list (`switch` looked once, when the agent left it) and moves to done the ones
whose evidence has landed, by the test `switch` applies to a done job: a pull request merged, a commit or a branch tip (a branch
that is on origin now) on origin's default branch, a reply sent, and for a reflection job the fabric-reflect cursor. The artifacts are read as old jobs hold them: owner/repo#N, a pull request
URL, "<project> #N" or "<project> PR #N" (the project's first github.com remote in projects/registry.json; a number that names
no repository, "PR #N" or "#N" alone, is unresolved and keeps the job delivered), "branch:<name>" or a branch name holding a slash, and any commit sha in an artifact (asked of the
job's working copy; a word that is no commit there is not evidence). A job closes only when something landed and nothing its artifacts name is
still open, could not be asked or could not be resolved to a repository; anything else stays delivered and the line says why.
One line per delivered job: "would close (<evidence>)" under --dry-run, "closed (<evidence>)" without it, or "stays (<why>)". The
transition carries the evidence as its note ("swept: …") and is applied under the list's lock, to a job still delivered with the
artifacts the evidence was read from. Each account's control agent runs it hourly (tools/fabric/control/agentd.py, ADR-037 rule 12). One gh lookup per distinct pull request in the run, each with a timeout; a lookup that
fails leaves the job delivered and says so. No other state is touched, no artifact removed, and a second run changes nothing.

A supply job names its branch. A REQUEST whose DELIVER-TO section names a branch of this login under for/ (<host>/<login>/for/<caller>/<what>)
is recorded with it as the job's `deliver_to`, by whichever path adds it (a later receiver intake fills it into the job the
sender's title-only add made first, only while that job is queued with no branch of its own, and never replaces one);
another login's branch is not recorded. `switch` to such a job checks that branch out first, fetched and up to date (a new one
off the default branch when it exists nowhere yet), in a worktree of its own, ahead of an open pull request or a new feat/ branch,
unless the job already has another branch of its own (it keeps that) or a pull request from the for/ branch merged (step 3
below): the job-copy guard then sees a job copy.

`export` and `import` move the list to another host (the j422 design, gap F2): export prints this login's whole list, every state,
as one JSON document (format fabric-jobs-export, version 1: agent, host, seq, last, jobs, blocker_cache — the blocker cache's entries for the specs the jobs name, whose
seen_open memory the destination cannot re-derive; the source host is recorded, not applied) and no secret, in UTF-8, nothing needing a tty; import
reads it on stdin into an EMPTY list of the same login and keeps every id, so job:<login>/jN, blockers and a REQUEST's intake stay valid.
Each refusal is one line and changes nothing: a list that has a job or a used id counter, another login's document, a version or format
this tool does not know, a document that is not valid JSON or fails the checks on its jobs (types, times, and the control characters `add` refuses in a title). Job state stays runtime state, never in git.

A job has a priority (ADR-037 rule 7): blocking, high, normal or low;
normal when none was set, and in a list written before priorities
existed. A stored value outside the four is not read as normal: `next`
refuses to order a queue it cannot rank, and names the job.

A job blocked on a request names it (`block --on-request`, rule 8): the
message id is kept as `waits_on`, and this account's control agent says it
in its state record (tools/fabric/control/sessions.py) while the job stays
blocked, so the job that request asked for ranks blocking wherever it is
queued. Leaving `blocked` drops it: an id kept on a job that no longer
waits would be said by nobody, and read as a wait by a person.

A job can be blocked on something the tool can check (`block --on`, tools/fabric/jobsparts/blockers.py is the
contract): a pull request (`pr:<owner/repo>#<n>`, cleared when it is merged or closed), a request this login sent
(`request:<message-id>`, answered when a message of any type, a DECISION as well as a REPLY, with a non-empty IN-REPLY-TO naming it is in the journal;
a REPLY does not deliver the work, so the job the request became on the answerer's board (a title ending "(REQUEST <id>)"; failing the board,
the one job of the sender the body names, as job:<login>/j<n> or a bare j<n>) replaces the blocker, `request:<id> answered; now waiting on
job:<login>/j<n>` is said once and the job stays blocked; with no such job it clears, and with the board unreadable and no body match it is unknown,
never cleared, except for a message this login sent as anything but a REQUEST (an OBSERVATION, a QUESTION), which any answer clears without a board (j751); `block` refuses an id the journal does not hold (j746); blockers.py has the whole) or a peer's job (`job:<login>/j<n>`, cleared
when it is delivered, or closed after it was seen open; read from this login's own list for job:<me>/j<n>, through fabric-ctl for a host operator, through the peer's public `job-state` op for any other login: blockers.py, PEER READS) or a
time of your own (`clock:<YYYY-MM-DDTHH:MM[:SS]Z>`, UTC with the Z, cleared once now is at or after it; `block`
refuses one already past; it reads only the clock, so it is evaluated on every look, `--stored` and `--cached`
included), several
allowed and all of them must clear. `list`, `next` and `block` check them, a blocker at most once every ten
minutes (a cleared one never again: <state dir>/jobs-blockers.json), and a job whose blockers have all cleared reads
"blocker cleared: <what>", is listed first, and is what `next` takes before anything queued: the agent moves it on
itself. `--stored` and `--cached` check nothing and read that cache (a clock blocker is still evaluated, and cached) (the control agent's `jobs` op, a hook).
`list --json` and the control plane's `jobs` carry, for such a job only, `blockers` ([{spec, state, detail,
checked_at}]; state cleared, waiting or unknown, and unknown never clears) and `cleared` (true, false, or null
while none is told). A request blocker is also kept as `waits_on`, as `--on-request` always kept it, and
`--on-request` is now the same blocker. Free text alone is refused unless it states an owner's decision ("owner: <what is awaited>",
rule 14, R6), and the refusal names the checkable forms. Leaving `blocked` drops the blockers.

A job handed over (`hand`, jobsparts/handover.py is the contract, rule 14 R11 to R13) is `handing-over`: kept on the giver's list with the
REQUEST, the taker and an expiry (--expires, else 48 h), apart from queued and blocked, and never taken by `start`, `switch` or `next`. It
leaves only on the taker's word, read by `list` and `switch` when they refresh the blockers (no timer): a REPLY answering the REQUEST from the
taker, its sender verified by the carrier, whose REPLY section starts with ACCEPTED closes it (dropped, naming the taker and the REQUEST);
one starting DECLINED, or the expiry, puts it back to queued with a note saying why. A bare delivery, a REPLY from anyone else and a REPLY
with neither word settle nothing, nor does a journal that cannot be read. The first verdict is final.

The other half: a queued job whose source message is in any account's
waits_on ranks blocking, its stored priority kept. `list` and `next` read
the state stream for it through tools/fabric/control/queue.py (the control
plane's shapes stay in that module) — only when a queued job came from a message,
since nothing else can match — and `list` shows both priorities and the
address that waits. A stream that cannot be read leaves stored priorities
to decide, and is said on stderr; it never fails the command. A waiter
whose state record is older than the stream's bound still counts (rule
8: the block is in its jobs.json whether or not its agentd runs), and is
named with the record's age and said stale. `--stored`
skips the stream (the control agent's `jobs` op, which answers in
seconds).

A role has an open pool (rule 9), held by one control agent
(tools/fabric/control/pool.py). `pool-list` lists the bound role's (or
--role's) unclaimed jobs, highest priority first; `pool-claim` asks the
holder for one — the holder checks the role this login's own control
agent reports — and puts the job it gets on this list as queued, source
`pool`. A claim the holder recorded but this list could not take is said
with the command that lands it: the same login claiming again gets the job
again, and a job already on the list by its pool id is not added twice.
With nothing queued, `next` offers the pool's first job and says so; it
claims nothing.

THE TABLE (rule 14, A 2026-11-08): a job changes state only by a row of the transition table, which is data in tools/fabric/work/table.py
and is checked against the record's own text by tests/test_work_table.py. tools/fabric/work/lifecycle.py is the only code that writes a
job's state into a list, and tools/fabric/work_writes.py the check that says so. Each verb takes the states its row names and asks the
row's needs at the moment it makes the change (tools/fabric/jobsparts/needs.py), refusing, naming what is missing, when one is not true:
  start     queued, paused, blocked or delivered, no other job active, no fleet hold, a working copy (none for a job with no branch); out of blocked, every checkable
            blocker cleared (an owner's decision has none to check: starting the job is the agent saying it came)
  pause     the active job, with a reason and its branch pushed (or its head already on origin's default branch; or, when the push fence
            refuses this session's pushes, the unpushed branch and head recorded, and said by start and switch, j744); a job on no branch
            cannot be paused, since nothing would hold its work
  block     queued, active, paused or blocked, on a checkable blocker or on "owner: <the decision awaited>"; free text is refused
  deliver   the active or blocked job, with an artifact that is open (a pull request, a branch on origin not on the default branch, a
            commit a live branch of origin holds and the default branch does not, a sent reply); a pull request, a branch or a
            commit already on the default branch is done, not delivered. On a job already delivered, `deliver` adds artifacts
            held to the same need; on a done one it adds evidence (no transition)
  done      the active or delivered job, on rule 10's `done` test, or a recorded --no-artifact reason where it names no artifact
  drop      any open job, with a reason, and the REQUEST it came from answered
  sweep     delivered jobs, on the same `done` test as the verb (tools/fabric/jobsparts/settle.py done_test, the artifacts read by
            artifacts.py for both): a bare commit sha and "<project> #N" count alike
`switch` makes the rows of `start` (a delivered job included, by id) and the one that blocks a job on the pull request it needs first.
Retitle, rename, `prio`, `retract` and evidence on a closed job are field edits, not transitions.

`pause <id> "<why>"` sets the active job aside (rule 2: blocked is a wait the agent does not control, paused is its own
choice). It records the branch checked out where it runs, unless that is the default branch, and asks that this
branch is pushed (switch asks again when it leaves the job). A paused job is offered before queued jobs of the same priority, never ahead of a higher one, and is
taken back by `switch <id>` or when it is first in the order.

`switch` (alias `next`) is the transition between jobs (rule 10, amended 2026-10-14), three steps, a refusal naming every
check that failed and changing nothing:
  1. The job this session worked last is settled with its evidence, by the state it is left in. done: a pull request merged or
     a commit or a branch (a contributor branch: name or origin/<name>) whose head is on origin's default branch; delivered: a pull
     request open, or a branch or commit of its work on a live branch of origin and not on the default branch; blocked: a checkable blocker not yet cleared, or
     "owner: <the decision awaited>" as text; paused: its branch pushed, or its head (or its pull request's merge) on origin's default branch; dropped: a reason. Evidence is read from the job's
     artifacts (owner/repo#N, #N, a pull request URL, a commit sha, or reply:<MESSAGE-ID>, the reply's own id or the id it
     answers, which counts for a job whose artifact is an answer, a message of this login with an IN-REPLY-TO, a REPLY or a DECISION alike, when the journal holds it as sent: accepted by the carrier); a job with topic reflection is also landed by this login's
     fabric-reflect cursor, closed after the job started (ADR-058 rule 4). Whatever the outcome: no uncommitted change in the job's working
     copy, its worktree or this directory's checkout; every inbound REQUEST or QUESTION received since the job or this session started, whichever is earlier, addressed to this login with REPLY-EXPECTED: yes
     (one whose receipt time cannot be read counts as inside the window, all of them when neither start is known) or whose record cannot be read, has an answer of this login in the journal (any accepted outbound message whose IN-REPLY-TO names it, a DECISION as well as a REPLY); and a file changed since the job last became active in the memory directory of
     the working copy, of its repository's main checkout, or of an ancestor of either below the home (any memory directory
     of the login for a job with topic reflection). A check that cannot be told is a failure, said as such, never a pass.
     A reflection that found nothing to write says so: `switch --no-memory "<why>"` stands for the memory change when the directory was read and had not changed (the reason is in the job's log); an unreadable or missing directory stays a failure.
     `done <id> --no-artifact "<what was done>"` records the reason on the job (shown by show and list) and settle takes it as the
     evidence of a done job that has none; on a job already done without evidence it adds the reason. An empty reason is refused,
     and it never outweighs a problem the artifacts raise (an open pull request, an unfolded branch).
     `done <id> <artifact>...` records the artifacts named (a pull request, a commit) on the job as it closes it, and they are the evidence:
     a pull request that merged before `deliver` was run is refused by `deliver` (done, not delivered), and this is how it is kept.
     Each name must land on its own; a squash-merged branch, which is not on the default branch, lands when the merged pull request
     that ended at its tip is named beside it.
     `deliver <id> <artifact>` on a done job appends evidence and leaves it closed (a dropped job takes none).
     `retract <id> <artifact>` removes one recorded artifact whatever the job's state, so a mistaken one cannot hold the job; it refuses,
     naming the artifacts, when the string is not there, and notes what was removed in the job's log.
  2. The next job starts in a fresh session after a worked one (rule 3, unchanged): `fabric-fresh --job <id>` is printed.
  3. Its branch is chosen before any work: the for/ branch a supply job records (`deliver_to`) when the job has no other branch of
     its own and no pull request from it merged (the open-pull-request refusal and --needs-merged below do not apply to it); else the job's own branch, whenever it records one: it is resumed there, its worktree made again from the branch when a sweep removed it, and a
     recorded branch that a pull request landed, or that is on neither this clone nor origin, is refused and said, never replaced by another job's
     (j201); except that a BLOCKED job (every blocker cleared, as `switch` requires) whose recorded branch a pull request landed is a job with
     no branch (unless --repoint was asked, which applies to a paused job only and is refused for it): it is given one as below, and the landed branch is replaced in its record (the work on it is on the default branch); and
     except that `--repoint` takes a paused job whose branch a pull request landed to this login's one open pull request in the
     repository (j641: the work continued there), when that can take more commits (fewer than 16 work commits, not queued; an armed one in
     no merge queue too, only where the repository has disarm-on-push.yml on its default branch or a ruleset on it requiring fabric/armed,
     else refused naming why, also when either lookup cannot be read; the output and the --json `note` then say it is armed and that the first push disarms it): the job records that branch and its worktree, in the
     same R4 transition as any switch, and with none or several open the refusal stands and says how many; every switch that has a branch names the other
     open jobs recording it (the text, the log, and the --json `sharing` list, empty when none); only a job with no branch is given one: this
     login's open pull request in the repository when it can take more commits (not armed or queued, fewer than 16 work
     commits), with the default branch merged into it first (locally, not pushed; a merge that conflicts is undone, the switch goes on, and the
     fresh session is told to merge it by hand, j258); else, with --needs-merged, the job is blocked
     on that pull request and not started; else a new branch <host>/<login>/<type>/<job id and title words> off the freshly
     fetched default branch. Each is checked out in a worktree beside the job's working copy, which becomes that worktree (the job's record names one place); the
     job keeps `branch` and `worktree`, and the opening prompt of its fresh session names them. Two open pull requests of this
     login, no working copy, or an origin that cannot be asked are refused.
  Once the switch has committed (a refusal leaves everything as it was) and the sweep of what the job left has run, `switch` clears
  the cargo targets of the left job's `worktree` (j75, the owner 2026-10-21: a target is 60 to 75 GB and every worktree builds its
  own), in every state it is left in: each `target` beside a Cargo.toml, at most 4 levels below that worktree. Only a linked worktree
  under the home is cleared: a field that is a plain directory, or is at, above or below the working copy or worktree of this or
  another job, is refused and said. No link is followed, no filesystem crossed. One target is kept, and
  the line says why, when a process of this uid stands in it, its `.cargo-lock` is held, or a cargo configuration (the directory
  and every parent up to the root, `$CARGO_HOME`) sends the target directory outside the worktree, or (j210, as `tidy`, ADR-010 rule 13)
  a process of this uid stands anywhere in the checkout around the target or holds a file under it open or mapped (a loaded library; not the session running `switch`, its parents, nor, for a process only standing there, the rest of that session's tree: its MCP servers, an inbox watch), the line naming the process;
  what cannot be told, the process table included, is kept. One
  line per directory; a failure is a warning, never a refusal. `--keep-targets` skips it, for a job to be resumed within the hour (a
  paused or blocked job pays a rebuild). A target is also kept when git tracks a file under it (or cannot be asked) or when a file
  in it belongs to another uid.
`tidy` (j90, the owner 2026-10-27: /home at 97%) is the same clearing for every checkout, not one job's: the directories directly
under ~/projects that have a `.git` are the trees; one that is, holds or lies in the worktree or working copy of an active, queued,
paused or blocked job (a delivered job is not open here; a main clone, or a linked worktree whose head is an ancestor of the remote default branch as last fetched (`origin/HEAD`, else the only one of `origin/main` and `origin/master`; nothing is fetched, and anything unreadable stays held), named, in either field, only by jobs that are not active is not held, the released worktree's line saying `(merged head)`; a process of this uid standing in it keeps it, and the line names the process or says `process table unreadable`), or is a link, another uid's, or on another filesystem, is kept whole,
said. In the others each `target` beside a Cargo.toml and `node_modules` beside a package.json (at any depth, unlike `switch`'s 4 levels; the keep rules above)
goes; one line per directory, a directory that cannot be listed or is another filesystem said as well (never read as holding no build output), then `freed: <size>` (`would free:` under --dry-run, which removes nothing). Exit 1, nothing removed,
and the reason on stderr when the job list (an entry that is no job or has an unknown state included) or ~/projects cannot be
read; a missing ~/projects is exit 0, "nothing to tidy". A process standing anywhere in the checkout that holds a build directory (the nearest directory above it with a `.git`: a
build at its crate, a dev server at the package root, a subagent in its worktree), or with a file under it open, mapped (a loaded library) or running from it, keeps it, the
line naming `process <pid> (<comm>)` (j206; open files that cannot be listed keep everything; a main clone or landed worktree no active job holds is the exception: any process standing in it keeps the whole tree). The job list is read once, before the walk. Run daily by a user timer as
the account, which must resolve the same state directory the sessions use. A tree kept because an open job holds it says how much build output
it keeps (measured, never removed; a directory that cannot be listed makes the size "could not be measured", never a smaller number), and
when the filesystem under ~/projects is 85% full or more a `warning:` line follows `freed:` as the last line. The run says `looking at N checkout(s) under <projects>` and, for a tree with no build output, `checked <tree>: no build output`. The first line says `job list: <path>`, and an absent list
with any tree under ~/projects is exit 1, nothing removed, the path named (an empty list that is there is valid).
`tidy --idle` (j250, the owner 2026-12-18) is the sweep of build output nobody is using, run every 15 minutes by a user timer. It does not read the job list, so an open job keeps nothing, and a process standing elsewhere in the checkout (an idle shell, the session) keeps nothing: a process with its cwd inside the build directory or a file open or running under it, a held .cargo-lock, a git-tracked file under it, or any change under it (a directory included) within the quiet threshold keeps it, checked before the scan and again before the removal (the process table too, read afresh for each target), as do the keeps `tidy` has (another uid's files, another filesystem, a cargo configuration sending the target directory elsewhere, anything unknown). A file mapped by a process (a loaded library) counts as held. The threshold is 3 h, or 15 min when the filesystem holding $HOME has under 10 % free (control/space.py; unreadable is not low, said); `--quiet-minutes N` (N >= 1, else exit 2) replaces it, and is refused without `--idle`. Output lines as for `tidy`.
Each switch appends one line to the old and one to the new job's log: the outcome and its evidence, and the branch.
`switch` still never passes an active job, takes the job named or the first in the order (a blocked job whose blockers
cleared first, then queued and paused by priority, paused first, then the oldest), and with nothing queued settles the job being left and clears its build output, as under a hold, then offers the pool's.
A session that has worked no job (a request closed with no artifact is none) has nothing to fence and takes the job in place, from inside the job's copy (below); "worked" is read from the list: a
transition whose old or new state is `active` (a start, a block, a delivery, a finish or a drop of the active job) writes
the harness session id (CLAUDE_CODE_SESSION_ID), when the environment has one, into the job's log entry, and a session is one
that appears in any entry, so a session launched with its job already active is known once it finishes it. A request closed
with no artifact flags its entries `unfenced`: `switch` still settles that request and counts the replies owed since its start,
but neither its fresh verdict nor the job copy guard counts the entries as work.
With no session id in the environment (an unlaunched shell) the job that last left `active` counts, so `switch` says fresh.
"Inside the job's copy" (the job copy guard's own, job-copy-guard.py): the real path of the current directory's git toplevel (the
directory itself outside a checkout) equal to, or under, the job's `working_copy` or `worktree`, read before the list is locked.
Standing elsewhere the verdict is fresh with `reason` "outside_copy" (--json also carries `here` and `copies`) and the text says
where and why; a place that cannot be read (git silent, the directory gone) is fresh with `reason` "place_unreadable" and `here`
null: a false fresh costs one launch, a false in-place leaves a session the guard refuses. A job that records neither copy keeps
the in-place answer, the guard asking there. A session that has worked a job is fresh as before, `reason` "worked". A branch whose
default-branch merge conflicted (undone, never half-merged) is always fresh, `reason` "conflict", whatever the session worked or where it stands:
the merge is handed to the session launched for the job, not made here; the text names the ref and the worktree, and the job's log note says "<ref> conflicts: merge it first".
The fleet hold (ADR-037 rule 13; hold.json, read by hold_view.py): while this login is held, or its hold.json cannot be read
(which holds), `switch` and `next` settle the job being left as above and its build output is cleared, then stop with exit 1
naming the hold (reason, decision, who set it, how long ago): no job is started, no fabric-fresh printed, nothing queued or
paused is touched, and "no queued job" never hides the hold. `start` of a job, whatever its state, refuses the same way.
Every other verb works as before, so nothing asked of the agent is lost.
Every job starts in a fresh session (the owner, 2026-10-11): a fresh launch reads the fabric anew, which a running session
never does, and a warm prompt cache is no reason to continue. The agent runs the command it prints, never the owner.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import sys

# The parts, a package loaded BY PATH as fabric_jobs: the shim runs this file
# without -I's sys.path help, and a fixture fabric on sys.path must not answer
# for its imports. A second jobs.py in one process (a fixture's copy beside the
# real one) loads its own parts, never the first one's from sys.modules.
for _name in [n for n in sys.modules if n in ("fabric_jobs", "fabric_work") or n.startswith(("fabric_jobs.", "fabric_work."))]:
    del sys.modules[_name]
_spec = importlib.util.spec_from_file_location(
    "fabric_jobs", os.path.join(os.path.dirname(os.path.realpath(__file__)), "jobsparts", "__init__.py"),
    submodule_search_locations=[os.path.join(os.path.dirname(os.path.realpath(__file__)), "jobsparts")])
sys.modules["fabric_jobs"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sys.modules["fabric_jobs"])
# Every name the parts define, from here as before: the tests and the intake reach them as jobs.<name>.
from fabric_jobs.base import HERE, FABRIC_ROOT, _JobKeys, Job, _load, identity, STATES, OPEN, TERMINAL, MESSAGE_ID, POOL_ID, PRIORITIES, DEFAULT_PRIORITY, Refused, NothingQueued, Stale, mutate  # noqa: E402, F401
from fabric_jobs.ranking import stored_priority, message_of, waiters, effective_priority, queue_order, named  # noqa: E402, F401
from fabric_jobs.queue import QUEUE, QUEUE_TIMEOUT_S, Unreachable, ask_queue, stream_waits  # noqa: E402, F401
from fabric_jobs import blockers  # noqa: E402, F401
from fabric_jobs.records import find, active, transition, own_project, working_copy_of, new_job, INBOX, fetch_message, request_job, request_project, SENDER_ADD_LABEL, listed_request, deliver_branch, request_id_of  # noqa: E402, F401
from fabric_jobs.pool import Unanswered, ask_pool, pool_offer, PROJECT_SLUG, claim_generation, claimed_job, pool_job, printable, pool_line  # noqa: E402, F401
from fabric_jobs.render import line, show, summary  # noqa: E402, F401
from fabric_jobs.branching import TYPES  # noqa: E402, F401
from fabric_jobs.sweep import sweep  # noqa: E402, F401
from fabric_jobs.tidy import tidy  # noqa: E402, F401
from fabric_jobs.transfer import export_jobs, import_jobs  # noqa: E402, F401
from fabric_jobs.handover_verbs import hand, accept, decline  # noqa: E402, F401
from fabric_jobs.verbs import decide, outside_copy, standing, add, repoint, pool_list, pool_claim, list_jobs, show_job, switch_job, change  # noqa: E402, F401


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fabric-jobs", description="this agent's job list (agent-fabric ADR-037)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="add a queued job")
    a.add_argument("title", nargs="?")
    a.add_argument("--request", metavar="MESSAGE-ID", help="a GZCoord message addressed to this login")
    a.add_argument("--auto", action="store_true", help=argparse.SUPPRESS)
    a.add_argument("--owner", metavar="ADDRESS", help=argparse.SUPPRESS)   # the control agent's jobs-add
    a.add_argument("--topic")
    a.add_argument("--project")
    a.add_argument("--working-copy")
    a.add_argument("--priority", choices=PRIORITIES, default=DEFAULT_PRIORITY)
    ls = sub.add_parser("list", help="open jobs (--all: closed ones too)")
    ls.add_argument("--all", action="store_true")
    ls.add_argument("--json", action="store_true")
    ls.add_argument("--stored", action="store_true", help="stored priorities only; the state stream is not read, nor a blocker checked (a clock: blocker is still evaluated)")
    ls.add_argument("--cached", action="store_true", help="checkable blockers are read from the cache, not checked (a clock: blocker is still evaluated)")
    pr = sub.add_parser("prio", help="set a job's priority")
    pr.add_argument("id")
    pr.add_argument("priority", choices=PRIORITIES)
    ha = sub.add_parser("hand", help="hand a queued or blocked job over: it stays on this list, handing-over, until the taker accepts, declines or the time runs out")
    ha.add_argument("id")
    ha.add_argument("--to", required=True, metavar="HOST/LOGIN", help="the taker's address, the one the REQUEST was sent to")
    ha.add_argument("--request", required=True, metavar="MESSAGE-ID", help="the REQUEST this login sent to the taker")
    ha.add_argument("--expires", metavar="UTC", help="YYYY-MM-DDTHH:MM[:SS]Z; after it the job is queued again (default: 48 hours from now)")
    ac = sub.add_parser("accept", help="accept a REQUEST addressed to this login: its job is on this list, and the giver is told ACCEPTED")
    ac.add_argument("request", metavar="MESSAGE-ID")
    de = sub.add_parser("decline", help="decline a REQUEST addressed to this login: the giver is told DECLINED, and its job is dropped")
    de.add_argument("request", metavar="MESSAGE-ID")
    de.add_argument("--reason", required=True, metavar="TEXT")
    sp = sub.add_parser("start", help="start a job; --despite waives a peer's job: blocker that waits on this very start")
    sp.add_argument("id")
    sp.add_argument("--despite", action="append", metavar="job:LOGIN/jN", help="a job: blocker of another login the holder starts despite, because it cannot clear before this start; repeatable, each unmet one named")
    sp.add_argument("why", nargs="?", help="why the peer's job waits on this start, recorded in the job's log")
    dn = sub.add_parser("done", help="close a job; --no-artifact records why its work leaves nothing to name")
    dn.add_argument("id")
    dn.add_argument("artifacts", nargs="*", metavar="ARTIFACT", help="what landed (a merged pull request, a commit on the default branch), recorded on the job with the close")
    dn.add_argument("--no-artifact", metavar="WHAT", help="what was done, for work with no PR, commit, branch or reply to name")
    b = sub.add_parser("block")
    b.add_argument("id")
    b.add_argument("on", nargs="?")
    b.add_argument("--on", dest="on_spec", action="append", metavar="BLOCKER",
                   help="a checkable blocker: pr:<owner/repo>#<n>, request:<message-id>, job:<login>/j<n> or clock:<YYYY-MM-DDTHH:MM[:SS]Z> (UTC); repeatable, all must clear")
    b.add_argument("--on-request", metavar="MESSAGE-ID", help="the GZCoord request this job waits on")
    d = sub.add_parser("deliver")
    d.add_argument("id")
    d.add_argument("artifacts", nargs="+")
    rt = sub.add_parser("retract", help="remove one artifact from a job, exactly as recorded")
    rt.add_argument("id")
    rt.add_argument("artifact")
    sw = sub.add_parser("sweep", help="move delivered jobs whose evidence has landed to done")
    sw.add_argument("--dry-run", action="store_true", help="say what would close and why the rest stay; change nothing")
    ti = sub.add_parser("tidy", help="remove build output (target beside Cargo.toml, node_modules beside package.json) from the checkouts under ~/projects that no open job holds")
    ti.add_argument("--dry-run", action="store_true", help="say what would go and why the rest stays; remove nothing")
    ti.add_argument("--idle", action="store_true", help="the idle sweep (j250): ignore open jobs; remove build output no process holds and nothing under it changed for 3 h (15 min when the disk is low)")
    ti.add_argument("--quiet-minutes", type=int, metavar="N", help="with --idle: the quiet threshold in minutes, in place of the 3 h / 15 min rule")
    dr = sub.add_parser("drop")
    dr.add_argument("id")
    dr.add_argument("why")
    s = sub.add_parser("show")
    s.add_argument("id")
    s.add_argument("--json", action="store_true")
    s.add_argument("--line", action="store_true", help="one line, for an opening prompt")
    s.add_argument("--field", help="one field's value, for the launcher")
    rp = sub.add_parser("project", help="re-point a job to another project (and working copy); refused once it has a branch or worktree, but for naming that worktree (or, for a recorded project no registry holds, its own repository's checkout); an unregistered id is refused")
    rp.add_argument("id")
    rp.add_argument("project")
    rp.add_argument("--working-copy")
    rp.add_argument("--forget-checkout", action="store_true", help="clear a branch and worktree recorded from another repository than --working-copy (j164); refused for any other")
    pa = sub.add_parser("pause", help="set the active job aside, to be taken back by name")
    pa.add_argument("id")
    pa.add_argument("why")
    for name, helptext in (("switch", "settle the job being left with its evidence, start the next and choose its branch"),
                           ("next", "alias of switch")):
        n = sub.add_parser(name, help=helptext)
        n.add_argument("id", nargs="?")
        n.add_argument("--json", action="store_true")
        n.add_argument("--type", choices=TYPES, default="feat", help="the kind of a new branch's name (default feat)")
        n.add_argument("--no-memory", metavar="WHY", help="the reflection on the job being left found nothing to write: the reason stands for the memory change the switch asks for (recorded in the job's log)")
        n.add_argument("--keep-targets", action="store_true", help="do not clear the left job's cargo target directories (a job resumed within the hour)")
        n.add_argument("--repoint", action="store_true", help="a paused job whose recorded branch a pull request landed: take it to this agent's one open pull request in the repository (refused with none or several)")
        n.add_argument("--needs-merged", action="store_true", help="the job needs this agent's open pull request merged first: if it cannot take more commits, block on it")
    sub.add_parser("export", help="print this login's whole job list as one versioned JSON document")
    sub.add_parser("import", help="read that document on stdin into this login's empty list, keeping every id")
    pl = sub.add_parser("pool-list", help="the open jobs of a role's pool (default: the bound role)")
    pl.add_argument("--role")
    pl.add_argument("--json", action="store_true")
    pc = sub.add_parser("pool-claim", help="claim a pool job; it lands on this list, queued")
    pc.add_argument("id")
    pc.add_argument("--topic")
    pc.add_argument("--working-copy")
    args = ap.parse_args(argv)

    verb = {"add": add, "pool-list": pool_list, "pool-claim": pool_claim, "list": list_jobs, "show": show_job, "switch": switch_job, "next": switch_job, "sweep": sweep, "tidy": tidy, "project": repoint, "hand": hand, "accept": accept, "decline": decline, "export": export_jobs, "import": import_jobs}.get(args.cmd, change)
    try:
        return verb(args)
    except Refused as exc:
        print(f"fabric-jobs: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
