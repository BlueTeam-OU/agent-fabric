# ADR-046 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-12-13 — A view may open a pane at a job's worktree; outside text is data; worktree state through the control plane

ux-designer-01 specified Fleet Deck's job and host screens from the owner's request in a session on 2026-12-07 (QUESTION 01a25195, Q-C1 to Q-C4; the spec `fleet-deck/design/2026-12-07-fleet-deck-ux.md` in agent-fabric-fleetdeck). fabric-coordinator ruled on them the same day (REPLY 01a25199). This amendment records those rulings.

Rule 4 kept views read-only, and the owner asked for "a shell in the worktree". The exception is an action herdr runs, not something a view does: a person's key opens a new pane running `moveto` at the job's worktree. It never types into a running pane, never takes a path from the view, signs nothing and reaches no session. The owner ratified it in the session on 2026-12-13 ("Ratify as written", answering whether the exception and its four conditions stand). Until it was ratified, the spec's fallback held: copy the path, then `cd` in the account's tab.

Rule 2 already read pull requests only when a view shows them, and did not limit them to one repository. It now names `projects/registry.json` as the list of repositories and reads a pull request's detail only when the pull request is opened. A job's worktree state is a new read. It goes through the account's own control agent (ADR-029 A 2026-12-13), because rule 5's host-executor bridge exists for closed jobs and nothing else. Widening it would let the deck read any checkout with the operator's `sudo`.

Rule 8 is new. The owner asked for a pull request "imported and showed as formatted text", but that text comes from outside the fabric, and a terminal draws whatever escape sequences it contains. Which credential reads the other repositories is for python-dev and devex-tooling to decide, not this record. Drafted by fabric-coordinator as job j143.

### Amendment 2026-12-13 — The worktree action learns the job from a per-pane selection file

Rule 4 now names how the action learns which job to open, at rust-ui-dev-01's request (REQUEST 01a251ba, job j144), so the hand-over is never read later as a view taking an action. A herdr action sees which pane has focus, not what that pane shows. The view therefore leaves one file per pane naming the login and job on screen, in a new `selection/` directory, mode 0700, under rule 2's cache directory. The action trusts nothing in it but the job's id: it reads the worktree again from the jobs data, and a file it did not expect (another owner, other permissions, a job no longer listed) opens nothing. The key and the action's name are the project's, not this record's. This hand-over was written after the ratification of the row above; the owner ratified it on 2026-12-14, in the coordinator's session ("ratify 046"). Rule 4's first sentence and §2 now say a view acts on nothing rather than that it only reads, since it writes this file; the title says so too, and rule 2 names its cache directory 0700, as `tools/fabric/fleet.py` makes it.

### Amendment 2026-12-14 — the worktree action opens the account's shell and shows the worktree's path

§5 rule 4. The worktree action as ratified on 2026-12-13 ran `moveto`
at a job's worktree for any account. The blind review of
BlueTeam-OU/agent-fabric#881 found it could not run for many of them
(F11). An account's forced command, `enter-ssh`, takes one word and no
clone (ADR-048 §5 rule 4), so ssh enters the workspace only; without
`--via`, moveto enters a named clone by sudo. The owner deferred the
finding to this round on 2026-12-14 ("fix all P3 that are waiting ...
in one round").

The first fix in this round limited the action to accounts on the
deck's own host, entered by `--via sudo`. The blind review of
BlueTeam-OU/agent-fabric#893 named that a standing use of the sudo
ADR-048 §5 rule 7 keeps for break-glass, which no record of ADR-048
names. Of three ways out (name the use in ADR-048, give up the
worktree as the starting folder, or let `enter-ssh` take a worktree),
the owner chose on 2026-12-14 in the coordinator's session ("as you
recommend, 2 than 3 later low priority") to give it up for now: the
action runs `moveto <account>`, entered in the account's `~/projects`
as the deck enters it anyway, and prints the worktree's path for the
person to change into, which was the spec's fallback before the action
was ratified. It never chooses sudo itself: moveto uses ssh where the
account's host has a pinned sshd, sudo only for a local account on a
host with none, and refuses an account on another host with none,
which the pane then shows (round 2 of the same review, F9). Letting `enter-ssh` take a
worktree widens a security fence and is queued as its own decision.
Nothing of the action is built yet (agent-fabric-fleetdeck has no
selection file and no worktree action), so no code changes with this.

### Amendment 2026-12-14 — the selection file opens a pane only while its view runs

§5 rule 4. The selection file recorded the time it was written, but no
rule used that time. A view killed before it could remove its file left
the file behind, and the next key on that pane, or on a pane that
reused its id, opened a worktree the person no longer had on screen.
The blind review of BlueTeam-OU/agent-fabric#881 found this (F12). The
owner deferred it to this round on 2026-12-14 ("fix all P3 that are
waiting ... in one round"). Of the review's two fixes, checking that
the pane runs a live view is the exact one. A bound on the file's age
would either expire under a person reading a job for a long time, or
leave a window open after a kill. So the file names the view's process
and that process's start time, and the action opens nothing unless that
process runs now with that start time; the start time keeps a reused
process id from passing. The action reads the operator's own process,
not an agent's, so rule 4's limit on views is unchanged. Nothing of the
action is built yet.
