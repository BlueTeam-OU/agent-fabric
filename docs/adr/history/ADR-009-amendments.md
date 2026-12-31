# ADR-009 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-28 — A fresh marker is not a resume

Rule 4 said the launcher resumes the stopped session from the restart
marker. Since `fabric-fresh` (ADR-022 rule 10) the marker can say
`fresh`, and then the launcher starts a new session with no `--resume`;
the blind review of that pull request found this rule still describing
only the upgrade case. The upgrade path is unchanged.

### Amendment 2026-09-30 — Doppler is retired: the stores replace it

Doppler is removed (ADR-038, agent-fabric #69): the signing key lives in the operator's own store.

### Amendment 2026-12-02 — A resume never starts in $HOME

On 2026-12-01, 14 of 31 accounts' sessions came back from a restart
sitting at Claude Code's workspace-trust prompt for their home
directories, until the owner answered each one by hand ("this should
not happen again"). One of them, web-dev-02, answered a control-plane
`restart` request; what restarted the other 13 was not traced. Rule 4
said where a resume comes from, the marker, but not where it starts.
The launcher ran `--resume` in its own folder, and a launcher started
from a login shell stands in `$HOME`.

python-dev-04's #746 is the launcher's fix (`launch_folder`,
`settle_start_folder`). A resume starts in the folder its transcript
last names. When that folder is gone or not this account's, or no
transcript names one and the launcher stands in `$HOME`, it starts in
the binding's working copy, else `~/projects`. A resume with no
transcript launched from any other folder stays there. A launch that
would start in `$HOME` starts in `~/projects`, and a `~/projects` this
account does not own refuses the launch rather than starting where the
prompt waits. With no absolute `HOME`, or for a help read, the folder
is left as it is. The `launch:` line names the folder the session
starts in. #749 made `fabric-resume` (the `harness-restart` path) read
the transcript's latest folder rather than its first.

Read back live on 2026-12-01 through `harness-restart`, and on
2026-12-02 through the `restart` action. The 12-02 run takes #746's
launcher path, unchanged since the first read-back; it does not read
back #749.

### Amendment 2026-12-15 — A resume never starts in a scratchpad

On 2026-12-10 language-culture-en's session was stopped by a control-plane
restart and resumed in its own scratchpad: the session had moved its
working directory there (`~/agent-fabric-tmp/.../scratchpad`), and rule 4
started a resume in the folder its transcript last names whenever the
account owns it. Claude Code had never been asked to trust that folder,
so the resumed session stopped at the workspace-trust prompt. The deaf
alarm then restarted it twice, at 10:15Z and 10:25Z, into the same
prompt (ADR-029 A 2026-12-15).

A folder the account owns is not therefore a folder to start in. The
transcript's folder now counts only when it is under `~/projects` or
inside a git working copy, and under none of the session scratch roots
(the launcher's `TMPDIR`, `~/agent-fabric-tmp`, and the harness's
`claude-<uid>` caches under `$CLAUDE_CODE_TMPDIR` and `$TMPDIR`). The
resume takes the newest folder in the transcript that counts, which is
where a job's session was working before it moved into its scratch;
when none does, the binding's working copy, else `~/projects`, as for a
folder that is gone. `fabric-resume` reads the transcript the same way,
so the folder it prints is still the one the launch uses.

The choice rests on a read-back on Claude Code 2.1.332
(`docs/live-checks/2026-12-15-resume-from-another-folder.md`): `--resume
<id>` from a folder other than the one the session ran in finds it, appends
to its original transcript, and records the new folder as `cwd`; an
unknown id from the same folder is refused, the control. Built by
python-dev (j1420's contract); recorded by fabric-coordinator, job j1420.

### Amendment 2026-12-19 — A launch into a project's copy trusts it first

On 2026-12-18 at about 12:40Z operator-fabric-h2 on fabric-h2 relaunched
for its job j307 into a fresh job copy,
`~/projects/agent-fabric-settings-j307-drain-2026-12-14-settings-blueteam`,
a linked worktree of the settings-blueteam checkout. The session stopped at
Claude Code's workspace-trust prompt, with 18 queued REQUESTs behind it,
until a person answered it. Bootstrap trusts `~/projects`, the fabric's
checkout and each registered working copy it finds, and the launcher had
trusted only a drain copy (j1368).

A read-back on Claude Code 2.1.332 (j1559, scratch `CLAUDE_CONFIG_DIR`,
interactive in tmux, a clone with a linked worktree beside it, the session
started in the worktree) shows which entry counts:

- with nothing trusted, the prompt shows: the control;
- with only the parent folder trusted, as `~/projects` is, the prompt still shows;
- with only the main checkout trusted, there is no prompt;
- with only the worktree trusted, there is no prompt.

The binary agrees. A folder counts when the entry of the project's
config key (the main checkout, for a worktree) is trusted, or when an
entry is trusted on the walk from the start folder up to its own git top.
The walk never goes past the top, so a trusted `~/projects` covers no
repository inside it. A job copy is a worktree. Its main checkout's
trust is what decides, and bootstrap writes that trust only when it
runs. Why the settings checkout on fabric-h2 had no trust entry is not
read back: answering the prompt writes one, and that account's bootstrap
dry run now reports nothing to change.

Every launch now does what bootstrap does, for the one folder it starts
in. When the start folder's git top is a registered project's working
copy or a linked worktree of one, the launcher records trust for that top
and its main checkout before Claude Code starts. It says so on its
`launch:` line, and a failure is said and does not stop the start. The
drain copies stay trusted as before. A folder no registry entry names
keeps the trust it has, so the launch widens nothing bootstrap would
not write. The read-back is
`docs/live-checks/2026-12-19-worktree-trust-reads-main-checkout.md`.
Built by python-dev (j1559's contract); recorded by fabric-coordinator,
job j1559.

### Amendment 2026-12-20 — The coordinator signs beside the operators

§5 rule 10 (new). The hosts registry names one `coordinator`, an
address (`<host>/<login>`) and its public key in the `operator_key`
form. Every account's daemon accepts an action signed by it for all of
`ACTION_OPS`, as it does a host operator's, with its own ledger floor,
and `fabric-ctl`'s refusal of a caller that no daemon would answer
admits it. Four things that the engine ties to "the host operator"
today follow the coordinator instead: the account switch controller
(ADR-052), the Codex ChatGPT sign-in refresh (ADR-053 rule 8), the pool
holder, and the sender whose REQUEST the addressee's intake queues as
a job. These are the coordinator's account's work; the code says so in
its comments ("the coordinator's account: the host operator's"), and
the two were one login until now. A host operator keeps what is the
host's: sudo, provisioning, managed settings, the registry's `fabric`
checkout, and carrier fix hints.

Why: ADR-010 rule 14 (A 2026-12-02) gives a multi-agent host an
operator of its own, `operator-<host id>`, and develop-qzapp's operator
is `user`, the coordinator. The daemons accept a signed action only
from a host's registry operator (`agentd.operator_list`,
`operator_keys`, `accept()`), so moving that host's operator to its own
agent would have cut the coordinator off from every `fabric-ctl all`
operation, though ADR-009 rule 6 and the coordinator's charter make
distribution its work. The owner, 2026-12-20, asked how the
coordinator runs fleet operations afterwards: "Coordinator key accepted
too"; and which login keeps the four other operator duties:
"Coordinator keeps them". Rejected: the coordinator asking the operator
by REQUEST for each fleet operation, and leaving develop-qzapp's
operator `user` for good.

What this widens: a second key that can order any action on any
account, as fabric-h2's operator's already can (ADR-069 A 2026-11-29).
It is the coordinator's present key, the one develop-qzapp's
`operator_key` names today, moved into the new entry, not a new one.
develop-qzapp's operator is re-keyed by its own login when it takes
over (ADR-038), so that one key does not sign under two names.

The order, each step leaving a way in:

1. Engine: the daemons, `fabric-ctl`, break-glass and intake read the
   `coordinator` entry; a registry without one behaves as today. Built
   by python-dev, distributed by `fabric-ctl all upgrade fabric`.
2. Registry: the `coordinator` entry added, with develop-qzapp's
   present `operator_key`; read back by a signed `fabric-ctl all status`.
3. operator-develop-qzapp made: a narrow `operator` role (ADR-010
   rule 14, A 2026-12-20), a pooled subscription, a deck tab in the
   Operators workspace, its sudoers by the owner's root script.
4. Switch: develop-qzapp's `operator` becomes operator-develop-qzapp,
   its `operator_key` re-keyed by `fabric-ctl keygen --force` run as
   that login, and lint's `OPERATOR_TRANSITION` entry dropped. The
   registry change and the engine's drop land as one pair: the
   operator repository's `engine-ref` names the engine commit without
   the entry. Read back: an action signed by each of the two keys is
   accepted, and one signed by neither is refused.

Not decided here: whether operator-fabric-h2, fabric-coordinator's
second holder since 2026-12-02, moves to the narrow role.

Written by fabric-coordinator as job j1218.

### Amendment 2026-12-27 — A plain launch resumes an interrupted session

On 2026-12-27, after a reboot, the owner launched fabric-coordinator
plainly (`runtime/openrouter/launch --provider anthropic`, no `--resume`)
from `~/projects/agent-fabric`. The launcher started a new session in
that folder; the session the reboot interrupted, in the j1335 job copy,
was not resumed. The new session's SessionStart then rewrote
`binding.session`, so `fabric-resume` could no longer find the old one
either (owner: "is a issue to fix"). Rule 4 resumed only from a restart
marker, which a reboot never writes.

A plain launch now resumes the account's last session, in the folder
rule 4 gives a resume, when that session was interrupted: its entry in
`session-state.json` is there, its process is gone, and restart.json
carries no `fresh` marker. A launch with a resume flag, its own prompt,
`-p` or `--help`, and a restart's relaunch, are not touched. A reading
that is unknown (an unreadable file, an entry naming no process, no
valid session in the binding) never resumes. An interrupted session
with no transcript starts fresh with a said line, never a `--resume`
Claude Code refuses. `--fresh` is the launcher's flag for a new session.
The launcher decides before Claude Code starts, so before the new
session's SessionStart rewrites the record. `fabric-resume` takes its
session from the same reading (`tools/fabric/last_session.py`).

The reading needed the hook to change. A read-back on Claude Code
2.1.332 (`docs/live-checks/2026-12-27-session-end-reason-by-exit-kind.md`,
measured by python-dev-01, with a SessionEnd logging hook as the
control) shows a SIGTERM, a shutdown's stop, sends SessionEnd with reason
`other`, as a closed terminal does, where `/exit` sends
`prompt_input_exit`; only SIGKILL sends nothing. The hook removed the
entry on every SessionEnd, so a reboot read as a clean exit. It now
keeps the entry, marked `ended: <reason>`, for any reason outside
`ENDED_CLEAN`, a reason the harness has not named yet included: a
session wrongly kept is resumed once and `--fresh` is the way out, where
one wrongly dropped is lost.

Not decided here, and not read back: a headless `claude -p` on the
account (`tools/fabric/memory_hint.py` runs one) ends with reason
`other`. If its SessionStart also rewrites `binding.session`, the next
plain launch finds that session as the last, has no transcript for it,
and starts fresh with a said line, as `fabric-resume` would. A real
reboot has not been run.

Built by python-dev (python-dev-01's j346, BlueTeam-OU/agent-fabric#950,
the hook hunk folded from its `for/` branch); recorded by
fabric-coordinator, job j1680.

### Amendment 2026-12-28 — A kept entry is readable only until another session writes

The 2026-12-27 amendment keeps a SessionEnd entry whose reason is not a
clean exit. Two limits of it, both in the hook
(`runtime/claude-code/hooks/session-state.py`), are stated in rule 4.

The entry is kept only when it names a pid (6e7e19155). `alive()` keeps
what names no process, so an entry without a pid would read as alive for
ever and never as interrupted. An unclean end whose entry names no pid
is therefore removed, as a clean end is, and the next launch reads it as
a clean end.

A kept entry's process is dead, which is what makes it read as
interrupted, so the next write to `session-state.json` by any session of
the account prunes it as dead (`alive()` is false). The entry is
readable only until another session writes, so a plain launch resumes
only while no other session has started or changed state since the
interruption.

The pid condition is new (6e7e19155); the prune by the next write was always in the code, and the record now says both. Recorded by
fabric-coordinator, job j1680.

### Amendment 2026-12-31 — A refused fresh relaunch keeps its fresh start; a moved target is pulled again

§5 rule 4. On 2026-12-09 about 20:15Z devex-tooling's relaunch after a
finished job (j395, next j397) was refused, and the next start reopened
the finished conversation. Two defects, both in the launcher.

The pull. The first pass fast-forwarded the engine to `900903b54`; the
re-exec, marked `AGENT_FABRIC_PULLED=1`, fetched again, judged a
different target and died "still 5 behind". The second target was then
read from `.agent-fabric/fabric-ref`, a pin ADR-045 A 2026-12-09 has
since ruled is never the engine's (`engine-ref` is), but any target
that moves between two passes did the same: the marker allowed one pull
and could not tell a loop from progress. `AGENT_FABRIC_PULLED` now
carries `<pulls>:<commit reached>` (a bare `1` reads as one pull, commit
unrecorded); a relaunch pulls again while each pull moved HEAD, at most
`MAX_PULL_PASSES` = 3 pulls, each said ("pull 2 of at most 3"). A pull
that reports success and leaves HEAD where it was, the bound spent, and
a marker that cannot be read refuse the launch.

The fresh start. `restart()` removed `restart.json` and carried
`fresh:<job>` only in the relaunch's environment, so a refused relaunch
lost it, and `fabric-resume` resumed `binding.session` either way. The
refused path now writes the marker back (`fresh` true, job, note,
`requested_at`, and `session`: the finished session's id). A plain
launch that finds a fresh marker naming the bound session consumes it
and starts the job fresh through the code `restart()` uses
(`relaunch_fresh`); `fabric-resume` reads the same marker
(`last_session.kept_fresh`) and plans no `--resume`. The session field
keeps `fabric-fresh`'s own marker, which names none and is read by the
launcher alive for it, and another session's marker out of this rule.
An explicit `--resume <id>` overrides the marker for that launch only:
the marker stays while it names the bound session, so resuming the
finished session itself leaves it for the next plain launch, and it is
removed at a session's end once the binding has moved to another
session.

Built by python-dev-02 on REQUEST 01a2c7e1 (j271,
BlueTeam-OU/agent-fabric#967, merged 2026-12-30 as `8688a5444`), with
tests in `test_operator_checkout`, `test_last_session`,
`test_fabric_resume` and `test_launch_cli`. Not yet read back: a live
relaunch against a moved pin. Recorded by fabric-coordinator, job j1407.
