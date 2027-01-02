# ADR-022 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-28 — An agent ends its own job with a fresh session

The owner, to the fabric-coordinator session, after asking how the
control plane could force a /clear on a session: "what i wish is that at
the end of a task/job a agent can do this on himself", then "put in the
same open pr".

A slash command comes only from the person at the keyboard, so a model
cannot /clear itself. The session is the launcher's child, though, and
the launcher already relaunches after a restart marker (the fleet
upgrades of ADR-009), resuming the stopped conversation. `fabric-fresh`
writes that marker with `fresh` true and a note and stops its own
session; the launcher, on a fresh marker, relaunches with no `--resume`
and puts the note in the opening prompt. The finished conversation stays
on disk. The command is refused outside a launched session (nothing
would bring one back) and on uncommitted changes unless `--force` (a job
not yet at its artifact). When to use it is the agent's judgement,
stated in CLAUDE.md; the owner's two choices, a refusal rather than a
warning on uncommitted changes and guidance rather than a rule on every
job, were taken as the safer defaults.

### Amendment 2026-09-28 — Local branches are swept weekly

The owner gave the fabric-coordinator session a branch-hygiene prompt,
"a process that each agent should do periodically": orient, a plain
fetch, every local branch counted against origin/main, worktrees and
their changes, a report, then the deletion of what shows 0, re-checked,
local only. Asked when and how, the owner chose a weekly nudge only (not
a step at the end of every job) and "delete 0s alone, ask for the rest".

`fabric-branches` carries the procedure so it is not redone from prose:
the report deletes nothing; `--sweep` refuses uncommitted changes and a
failed fetch, deletes the branches at 0 and removes clean worktrees at
0, keeps and lists everything else with its commits and pull request,
and records the sweep per working copy. The session-start hook reads
that record and says when it is over seven days old, in keeping with a
pull-based fabric. A merged pull request whose commits still count
above 0 (squashed, or history rewritten) is reported, never deleted:
the count cannot prove it merged.

### Amendment 2026-09-28 — The next job decides whether the session continues

Rule 10 left the moment of a fresh session to the agent's judgement, and
its relaunch always reopened the launcher's own directory. The owner
asked for a restart when the next job is in another repository, or on a
subject that is basically different, and chose that the command decides
and the agent confirms. Rule 12 is that rule: `fabric-jobs next` compares
project, working copy and topic (a label the agent sets) and prints
`fabric-fresh --job <id>` on any difference; the launcher starts the new
session in the job's working copy, with the job in its opening prompt,
and refuses a working copy that is gone or dirty by starting where it
was. The job list itself is ADR-037.

### Amendment 2026-09-30 — The opening prompt names no command

The opening prompt stays in the claude process's argv for the whole
session, and it named `gzcoord-inbox --follow`. A session tidying
"stale" watchers with `pgrep -f 'gzcoord-inbox --follow' | xargs kill`
matched its own claude process and killed itself: architect-cto-01,
twice on 2026-09-29, which the owner first took for a failed restart.
The prompt now tells the session to arm the watch as the start hook's
NO INBOX WATCH line gives it (context, never argv), or as the
gzcoord-receive skill says where the context has none, and names no
command. `runtime/claude-code/hooks/self-kill-guard.py` refuses a kill
whose pattern matches the session's own command line; `fabric-fresh`,
which signals by pid, is unaffected.

### Amendment 2026-10-10 — The watch is a background command, not a Monitor

The watch ran as a Monitor on `gzcoord-inbox --follow`. The harness caps
a Monitor at 30 minutes, so every quiet session got an expiry notice
every half hour, which rang the Fleet Deck's sound and woke the agent to
re-arm: annoying and costly (the owner). The watch is now
`gzcoord-inbox --until-delivery` run as a background Bash command
(`run_in_background`, `timeout: 7200000`): it blocks quietly, exits on
the first delivery addressed to the session, and the harness wakes the
session once per delivery; the session reads the output and runs it
again. A quiet session is woken at most once per two hours, the Bash
timeout. A refused token ends it with exit 4 and a relay unreachable for
fifteen minutes with exit 5, the reason on stdout. `--follow` is
unchanged for other consumers, and the start hook recognises either under
the session. §2 and §5 rules 1, 2 and 6 name the new command; the
launcher's opening prompt says to run it again after each delivery.

### Amendment 2026-10-11 — Every job starts in a fresh session

The owner decided on 2026-10-11 that an agent starts a fresh session for every job it takes after finishing one; keeping the prompt cache warm is not a reason to continue. A fresh launch reads the fabric anew (launch prompt, charter, CLAUDE.md, hooks), which the fleet upgrade updates on disk and a running session never re-reads, so a continued session works on stale rules. `fabric-jobs next` therefore no longer compares project, working copy and topic: a session that has already worked a job gets `fabric-fresh --job <id>` always; a session that has worked none (just launched) takes the job in place, being already fresh. A job's `active` log entry records the harness session id (`CLAUDE_CODE_SESSION_ID`), which is how a session is told to have worked a job; an active job is still never preempted and a blocked one is still taken only by name.

### Amendment 2026-10-19 — Stale worktrees and ended sessions' scratch are swept

§5 rule 11. The owner, 2026-10-19: "you should tell also agents to do
clean out of old stale things". One login alone held 39 leftover
worktrees that day (review heads, drains, job checkouts across ten
repositories, about 530 MB), none of which the sweep could remove: it
took only worktrees whose commit was on the default branch, so pushed
but unmerged work and detached review heads stayed. Two agents asked to
clear their own ended sessions' scratch by hand were refused by the
auto-mode classifier, which is why that is a command and not an rm
rule. A worktree whose HEAD is on a branch the remote still has
loses nothing when removed: its commits stay on the remote. The proof
is `git ls-remote`, not the local remote-tracking ref, which a fetch
without prune keeps after the host deleted the branch; and liveness is
the harness's own session registry, since its process does not carry
its session id in its environment (both found by the review of #330). The sweep now removes
those, covers every working copy with `--all`, removes ended sessions'
scratch, and runs its worktree half when a job ends.

### Amendment 2026-10-20 — An unreadable session registry keeps every worktree

python-dev-03 built it in #337 (merged 2026-10-20). The rule had a
registry that cannot be read keep all the scratch but leave the worktree
half to `AGENT_FABRIC_BRANCHES_KEEP` alone, so a live session's worktree
the variable did not name could be removed under it. Now nothing the
registry would have judged is removed: each worktree is kept and listed
as "session registry unreadable", branch deletion is unchanged, and
`fabric-branches --json` reads the registry too, so the control plane's
removable count agrees with the sweep. A readable registry that lists no
one still lets a worktree go.

### Amendment 2026-10-24 — A worktree a live job names is kept

python-dev-04 built it in #364 (merged 2026-10-24, its job j65). A job
records its worktree, and `fabric-jobs switch` and `fabric-fresh --job`
send the next session there; the sweep removed a clean, pushed worktree
whatever named it, so a queued job could be left pointing at a
directory that no longer existed (j64, 2026-10-24). Now a worktree a
queued, active, paused or blocked job of the login names is kept and
listed as "named by job jN (state)"; a delivered, done or dropped job
names nothing. Unknown is not none: a job list that cannot be read, a
record whose worktree is not a path, or a state outside those
`fabric-jobs` writes keeps every worktree, listed as "job list
unreadable", and branch deletion is unchanged (#364 review F1).

### Amendment 2026-10-27 — A fresh launch starts in the job's own dirty working copy

language-culture-ru (OBSERVATION 01a17d7f, j93) looped through three
relaunches: its edit sat staged in the job's gzapp copy while the
session stood in agent-fabric, the job-copy guard (ADR-037 rule 3)
refused the commit from there, and `fabric-fresh --job j93` refused
the dirty gzapp copy and started in agent-fabric again; only a hand
stash broke it. python-dev-03's #407 (j89) lets the launcher start in
the job's own working copy even with uncommitted changes, the job's
work in progress; it still refuses a copy that is gone or whose git
status cannot be read, and a dirty copy that is another unfinished
job's worktree or whose job list cannot be read.
Rule 12 says so.

### Amendment 2026-10-28 — The sweep deletes the login's own merged branches on origin

architect-cto-01 found 256 of InterWeave's 266 origin branches on main
(REQUEST 01a18168-0ae7, 2026-10-28): delete-on-merge removes only a
pull request's own head, so every `for/` supply branch folded into
another lane's PR (234) and every branch folded into one of its own
lane or pushed after the merge (24) stayed. The owner had them pruned
by hand; rule 11 said "local only", so nothing would stop them growing
back. python-dev-03's #416 (j92) makes `fabric-branches --sweep` delete,
on origin, each branch under the login's own `<host>/<login>/` whose
`git ls-remote` tip is an ancestor of the freshly fetched default branch
and that heads no open pull request, with a push leased to that tip so
one pushed since stays. The plain report lists them as the dry run.
Another login's branch, a branch with a commit off the default branch
(a squash-merged one: accepted) and an open PR's head are never
touched; `gh` missing or unauthenticated ends the step with a line,
since an unknown PR state is not none, and the local sweep goes on.
`--sweep --worktrees`, which `fabric-jobs switch` runs, deletes nothing
on origin.

### Amendment 2026-10-30 — A fresh launch starts in the job's worktree; the session carries the verified fabric root

Three sessions of one login ran stale fabric code on 2026-10-30, and
twice the inbox and `gzcoord-send` broke on it (`episodic.db` at schema
3, the code reading it at 2). Two causes. `fabric-fresh --job` relaunched
in the job's `working_copy`, which the record had left on an old
worktree 348 commits behind, while the job's `worktree`, where its branch
lives, was elsewhere. And a session took `AGENT_FABRIC_ROOT` from the
SessionStart hook of the checkout it started in, which defaults to that
checkout: the launcher checked its own root against origin/main and then
did not pass it on, so a session started in a fabric worktree ran that
worktree's code.

python-dev-02's #432 (j102, REQUEST 01a18d9f) makes the fresh relaunch
take the job's worktree before its working copy, with the same checks,
saying which it took when the two differ and falling back to the working
copy, said, when the worktree is gone; `fabric-jobs` now writes
`working_copy` with `worktree` so the two stop drifting. The launcher
writes `AGENT_FABRIC_ROOT=<the root it verified>` into the session's
environment, which `session-start.sh` already honours. A start
directory that is an agent-fabric checkout other than the root, and
behind, is named as having its own hooks and settings. Neither is a
refusal: a feature worktree behind main is ordinary work, and refusing
it would stop the work the warning is about. Rule 12 says so.

### Amendment 2026-11-27 — A watch that gave up on the relay is run again

The rule a session read at start said: run the watch again after a
delivery, a quiet end or its timeout, and on any other exit read the
reason and do not. Exit 5, the primary unreachable for 15 minutes, was
an "other exit". On 2026-11-18 the fleet upgrades restarted every
account's carrier client, the watches gave up within seconds, and eight
idle sessions followed the rule: six stayed deaf until they were
relaunched on 11-22, four days later
(docs/live-checks/2026-11-22-carrier-give-up-waves-and-idle-deafness.md,
j1015, j1044). The gzcoord-receive skill meanwhile said "run it again
when it is back", which no session can know: nothing tells it, and an
idle session has no turn in which to look.

#666 (python-dev-02, j169) fixed the count that made the watch give up
early, and #686 (python-dev-01, j266) made a carrier primary retry to its
deadline and end quiet instead of exiting 5. The relay primary keeps the
give-up, which bounds each watch, not the fleet's polling: a stopped
relay is still tried every 30 s by each session's watch while it is
down. This amendment changes the rule, not the watch: exit 5 is run
again at once. The 15 minutes the watch spent retrying are the pause, so
a relay down for an hour costs each session four turns, and each new
watch retries at the pace the old one did. A session that re-arms on
the turn the exit wakes it has a watch by its Stop, so the Stop hook's
relay-down marker (j626) changes nothing for it. For a session that
did not re-arm, the marker keeps two reminders quiet for up to an hour:
the Stop hook's while the relay is silent, and the PostToolUse nudge's
with no probe at all. Every other non-zero exit (2,
3, 4, 6, 7) stays read and not re-run: each names a fault a re-run
cannot fix. A session left deaf by one of those, or by a harness that
reaped its watch, is reported from outside it by the control agent's
`deaf` reading and the coordinator's deaf alarm (#714, #718, j188, j190)
once it has been so for 10 minutes and work waits for it: a queued
REQUEST job, or an unread message the carrier counts.


### Amendment 2026-11-27 — A consuming inbox read is never piped

A drain, `--wait`, `--until-delivery` or `--follow` marks what it prints
delivered: the shown ledger is finished and the relay acknowledged once
the page is written. On 2026-11-24 python-dev-01 piped a bare drain into
`head` and `tail`; three messages were consumed and two never reached
the session, which recovered them from `fabric-history` (j1090). It was
the second time: the gzcoord-receive skill already said "never pipe the
watch, `--wait` or a drain into anything" after a `| head` that took
three and showed one, and the prose did not hold.

Reproduced 2026-11-27 with the real `show_page` and a fake ledger and
acknowledgement, piped into `head -n 3`, at 200 B and at 40 KB a
message: three shown, the ledger finished and the relay acknowledged,
and the broken pipe surfaced only while Python flushed stdout at exit.
Nothing inside the process can tell a reader that drops lines from one
that keeps them, so the drain cannot fence this itself. A line printed
last naming the ids and the count was considered and rejected as the
fence: `| head` cuts it and `| grep` removes it wherever it stands.
Flushing inside the write, so that a broken pipe releases the ledger,
narrows the loss for a page larger than the pipe buffer and is asked
of python-dev (the drain is its entry). It cannot close the loss for a
smaller one.

The fence is therefore `runtime/claude-code/hooks/inbox-pipe-guard.py`,
a `PreToolUse` guard on Bash, wired as the self-kill guard is (managed
settings, workspace and project settings, `hook_entry.py`). Its own
tests are `tests/test_inbox_pipe_guard.py`. It refuses a
consuming `gzcoord-inbox` (as `canonical()` names it, so `fabric
gzcoord inbox` too) whose stdout is piped or captured (`$( … )`,
backticks, a process substitution). A redirect to a file, or to
`/dev/null`, is allowed, because nothing is cut. `--replay`,
`--history` and `--held`, as whole words, move no cursor and are
allowed piped. `--help` is not among them: the command does not read
it, so `gzcoord-inbox --help` drains, and is refused piped (read from
the source; not run against a live inbox). A mention of the word
under a reader (`echo`, `grep`, `git`, …) or in single quotes is not
a run. The refusal
gives the way out: run it bare, or redirect it to a scratchpad file and
read that file whole; a message already taken is read again with
`gzcoord-inbox --replay`.

### Amendment 2026-11-27 — The harness's pressure reap is switched off at launch

On 2026-11-21 17:34Z and again on 2026-11-23 07:48Z, Claude Code 2.1.322
reaped the idle background shells of 16 and then 17 sessions under memory
pressure. Each was the session's inbox watch. The text the harness gives
the model after a reap says not to start the command again until asked,
and the sessions obeyed it over the session-start and Stop hooks that
asked for a re-arm ("A hook told me to re-arm it, but the harness says
to wait"). Five stayed deaf for 25 hours after the first reap.

The 2.1.322 bundle registers the reap only when
`CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP` is unset in the harness's
own start environment. On the owner's word of 2026-11-23 ("Both": the
switch and a restart from outside), `tools/fabric/launch.py` sets it on
every launch path since e4f1c6127 (python-dev, #693, merged
2026-11-23T20:21Z). The read-back of 2026-11-27 (j1052) found it set in
this account's session and every account's checkout carrying it. Rule
13 records the switch. The second half of the owner's word, the
restart, is ADR-029 rule 20. It is the one exception to rule 12's
"nothing restarts a session on its own", because a deaf idle session
has no turn in which to act, and the restart that rule 12 refuses is a
job switch the agent did not choose.

### Amendment 2026-12-03 — A branch landed by squash or cherry-pick is swept

rust-ui-dev-02 reported (REPLY 01a230d6) 23 `worktree-agent-*` branches
and 4 worktrees in its InterWeave checkout, every one's work on main by
a squash or a cherry-pick, that `fabric-branches --sweep` kept for ever:
rule 11 counted only ancestry, and the 2026-10-28 amendment had accepted
that a squash-merged branch stays. Removing them by hand took a forced
`git worktree remove`, which auto mode refused on that account, rightly.
fabric-coordinator decided the rule (j1190) and contracted it to
python-dev-04 (REQUEST 01a23bbc-c158, its j181); #776 landed it
(c2e9f4b98, 2026-12-03).

Besides ancestry, a commit counts as on the default branch when either
holds, each a fact read from git or GitHub and never a guess:
`git cherry <base> <tip>` marks every commit of the range `-` (a
patch-equivalent each), the range holds no merge commit (cherry does not
judge one), and `git merge-tree --write-tree` of base and the tip gives
base's own tree, since patch-id ignores whitespace and an indentation
change is another Python program; or the tip is the `headRefOid` of a
merged pull request whose base is the default branch, searched by the
sha and never read from a list cut at its limit. It applies to a local
branch, to a clean worktree whose commits are on no remote (every other
keep reason stands), and to the login's own origin branches, where the
open-PR check is unchanged. Unknown is not landed: a git or `gh` read
that fails keeps the branch and says why, and the first failed `gh` read
ends the pull-request rule for the run. Each deletion is followed by a
`  because <rule>` line; the `deleted <b> (<sha>)` line stays whole for
the control agent's parser. The JSON report the control agent reads
makes no GitHub read, so it undercounts what a sweep would remove.

### Amendment 2026-12-05 — A landed patch is matched whitespace-exact, not by a merge

fabric-coordinator read #776 back on its own main checkout (j1190,
`docs/live-checks/2026-12-05-sweep-landed-rule-readback.md`). The
pull-request rule and ancestry held, and one cherry-landed branch was
judged landed. Eight more `worktree-agent-*` branches had `git cherry`
all `-` and no merge, and were kept: `git merge-tree` of each tip with
`origin/main` exits 1, a conflict, because main changed the same code
after the patch landed. The merged-tree test was there to catch what
patch-id cannot see, an indentation-only difference. In practice it
kept nearly every landed branch older than main's next change to its
files, which is the defect the 2026-12-03 amendment was meant to fix.

The rule now asks for each commit's `git patch-id --verbatim` among
those of the default branch's commits since the merge base, with no
merge commit in the range. `--verbatim` keeps whitespace in the id,
so an indentation-only twin is not landed (measured: the default id
calls the two diffs equal, `--verbatim` does not). Binary twins with
different blobs stay unequal. One residual is accepted and named: the
same hunk text, with the same context, at another line offset has
the same id, as it had under `git cherry`. Its work is in the
default branch's history either way. So is a patch the default branch
took and later reverted: it counts as landed, as a merged branch
whose merge was reverted already counts by ancestry, and the merged
tree no longer keeps it.

### Amendment 2026-12-09 — A live job's branch is never swept

The sweep kept a queued job's branch only while it stood at the default
branch's tip (j1349), and only locally. A branch that landed by squash,
by patch or as a merged pull request's head was deleted though a live
job still named it as its working branch, and an unreadable job list
counted as none, so every landed branch went. On 2026-12-09 the owner
asked that a live job's branch be kept by every rule (python-dev's j227,
folded into #842).

Now a branch a queued, active, paused, blocked or handing-over job of
the login names is kept by ancestry, patch-id and the merged-pull-request
rule alike, locally and on origin, named "the branch of a live job". A
job list that cannot be read keeps every branch that would be deleted
only for having landed, named "the job list cannot be read", and the
sweep says so: a live job's branch cannot be told from another, as rule
11 already holds for worktrees. A branch with commits off the default
branch is kept as before.

### Amendment 2026-12-09 — A project's hooks reach the fabric from any worktree

Six managed projects committed a `.claude/settings.json` whose hooks
reach the fabric as `$CLAUDE_PROJECT_DIR/../agent-fabric`: gzapp,
gzapi.ge, gzapi.brand, blueteam.ee, blueteam.brand and InterWeave.
`projects/gzapp/integration/gzcoord/INSTALL.md` prescribed that form.
Its reason was that a hook runs before the fabric's hook exports
`AGENT_FABRIC_ROOT` into the session shell. The reason stopped holding
with the 2026-10-30 amendment: every launch puts the variable in the
claude process's environment, which each hook inherits.

The sibling path holds only in a clone that stands beside agent-fabric.
In a drain worktree (`~/drain-wc/<date>/<project>-j<N>-…`), the clone
guard's fallback asked on every Bash call (j132, 2026-12-09). On a host
without managed settings, every guard fell away silently or asked. The
copies had also drifted from the template, read on all six: none had
the managed short-circuit, gzapp, gzapi.brand and InterWeave each lacked
one of the template's eleven hook groups, and the other three ran the
self-kill guard on the bare `python3`. None had a hook or status line of
its own, so the render loses nothing.

`fabric_settings.py`, which already renders agent-fabric's own copy,
takes `--project <working copy>`. It renders the template with
`${AGENT_FABRIC_ROOT:-$HOME/projects/agent-fabric}`, the control plane's
fixed home and the systemd units' default, for a claude started without
the launcher. It replaces the file's hooks and statusLine, overlays the
template's env keys, and keeps every other key the project has.

The read-back (`docs/live-checks/2026-12-09-project-hooks-any-worktree.md`)
rendered blueteam.brand's copy in a clone outside the sibling layout.
The clone guard ran both with the variable set and with it unset; the
committed old form, in the same clone, answered `ask`. Each project's
copy is resynced by the role that holds its checkout wiring.

### Amendment 2026-12-10 — The watch has no exit 5 since W15-A

Rule 2 no longer names exit 5. The 2026-11-27 amendment had a watch that gave up on an unreachable relay run again at once. W15-A (#723) deleted the inbox's relay half: under the carrier, `gzcoord-inbox --until-delivery` retries an unreachable carrier to its `--deadline` and ends quiet (exit 0), and no path returns 5 (`tools/fabric/gzcoord/inbox.py`, the gave-up text marked unreachable since j266). The session-start line, the Stop hook and the gzcoord-receive skill drop exit 5 with it (j1421, found in the review of #850).

### Amendment 2026-12-19 — the worktree keep names a handing-over job

The sentence keeping a worktree a job names listed queued, active, paused or blocked jobs; the sweep keeps a handing-over job's worktree too (`WANTED_STATES`), and the branch sentence two lines below, from A 2026-12-09, already said so. The list now names handing-over in both. An earlier commit made the edit under `ADR-Editorial:`; it widens which worktrees the sweep keeps, so it is recorded here (#909 round 1 F5, j1405).

### Amendment 2026-12-31 — A doorbell starts no turn in a plan

The owner, 2026-12-31, on j1730: plan mode must hold the doorbell too.
The hold of rule 5 gates only `gzcoord-inbox`. Since ADR-064 rule 15
(A 2026-12-08) the sending carrier also rings the recipient session's
`claude` endpoint after the receipt, and the plugin turns that ring into
a turn whatever the session's mode. So a delivery still landed in a plan.

The block is the session's own, not the carrier's. A channel turn runs
the `UserPromptSubmit` hooks like a typed one. In this account's
transcripts, all on Claude Code 2.1.332, 50 of 212 channel turns carry a
`UserPromptSubmit` hook attachment before the reply. An attachment is
written only when a hook prints something, so the turns without one show
nothing either way. Typed turns: 282 of 2048. So the hook that already
writes the marker on that event can also turn the turn away: no wire
change, no sender and receiver of different versions, and no window
between a receipt sent before the plan began and a ring that lands
inside it.

Rejected: the receiving carrier reads the hold and its receipt tells the
sender not to ring (the job's first proposal). It changes the receipt's
payload, which an un-upgraded sender reads as an unknown MESSAGE-ID and
retries for ever. It needs senders upgraded first, and it still rings a
session that entered plan mode after the receipt left.

Not measured: whether a blocked channel turn is dropped. A scratch
channel session to measure it was refused twice by the auto-mode
classifier ([Undermining Oversight]): the managed `pluginConfigs` pins the
bridge to the `gzcoord` profile, and a scratch session would need a
namespace with its own copy of the managed settings. On the owner's word
(2026-12-31, "hook block, read back live"), the block lands first and is
read back in real use. A planning session receives a direct `TO`; its
transcript shows the channel record, the block and no reply; after
approval the watch delivers the message. If the block does not drop the
turn, nothing is worse than before, and the carrier route is the
fallback. The hook runs from the managed snapshot, so the change reaches
a session only after the managed reinstall at the merge.


### Amendment 2027-01-02 — A project's env cannot steer the hooks

The review of #838 (Risk 1) asked whether a project's
`.claude/settings.json` `env` key reaches hook processes over the
launcher's export, since every rendered hook now finds its guard through
`AGENT_FABRIC_ROOT`. Read back live on Claude Code 2.1.332 (j175): a
scratch project set `env.AGENT_FABRIC_ROOT` and a control key, and
`claude -p` ran with a different `AGENT_FABRIC_ROOT` exported. The
`SessionStart` and `UserPromptSubmit` hooks saw the project's value and
the control key; with the `env` block removed they saw the export. So a
project key wins in the hook process.

The render now refuses, on `--write` and `--check`, a project `env` that
sets a variable the hooks depend on: the root and its default
(`AGENT_FABRIC_ROOT`, `HOME`), how `bash` and `grep` are found (`PATH`),
and what the shell, the loader, git and python read before the guard's
first line. It is a named set, not an allowlist: the managed checkouts
carry only the template's own key and one project's
`AGENT_FABRIC_ACTIONS_INCLUDED_MINUTES`, which is the project's business.

Not measured: `PreToolUse`, where every guard at risk runs (the nested
session had no login, and the launch credential is refused to
`fabric-secret-run` by design); interactive mode; and
`.claude/settings.local.json`, which the render does not read. Where the
managed settings name a guard, the workspace entry exits first, so the
exposure was limited to hosts without them.

### Amendment 2027-01-02 — The start drain ends in a verdict

A managed project rendered from the workspace template lost its own
drain line, which had ended every outcome in one verdict; the template's
`[ -x "$f" ] && "$f"; true` showed only the drain's stdout (observation
from devex-tooling, j190). A harness shows a hook's stdout at exit 0, and
the inbox's entry exits 0 when nothing can start, with its reason on
stderr; so a refusal (no pinned Python, no token) or a failed drain
reached the session as silence, which reads as "nothing new".

The template's line, and this repository's own `.claude/settings.json`,
now capture stderr and the exit and end in exactly one verdict: the
drain above is a snapshot (stderr shown as notes), found nothing new,
did not run (stderr only at exit 0), FAILED (exit N), mktemp failed (the
two streams mixed, said), or no drain ran (the command missing).
`tests/test_session_start_drain.py` runs each file's line against a
stub drain for all seven cases; on the previous line it fails 24 of 26
checks. The line carries no watch sentence: the session-start hook's
`NO INBOX WATCH` line says that.
