# ADR-046 — Fleet views: the fleet's state read on demand; a view acts on nothing

**Date:** 2026-10-09
**Status:** Accepted
**Ratified:** owner, 2026-10-13, in the session ("record adr accepted", answering which Proposed records to accept)
**Decision Makers:** the owner (the views, the two stages, the layout); drafted by fabric-coordinator
**Scope:** `tools/fabric/fleet.py`, `tools/fabric/fleet_proc.py`, `bin/fabric-fleet`; the views in the herdr fork (`fleet-deck/fabric_view.py`, its plugin manifest); what a view may read and do
**Pillar:** P1
**Class:** engine

## 1. Context and Problem

Fleet Deck, the operator's console (the herdr fork), shows each account's
session state and, in a status pane, its own status, jobs and pull
requests. The owner wants the fleet in view as a fleet and per agent:
resources, jobs open and done, what each agent is doing, a side-by-side
comparison, and reports such as a Gantt of plan steps (ADR-047), with the
data fetched when a view is opened or looked at, never polled in the
background.

The control plane answers most of it already (ADR-029: `host`, `disk`,
`tokens`, `usage`, `accounts`, `jobs`, `presence`, the state stream), but
not per-login CPU or memory, not a closed job or a job's times, and no new
operation can be added before Wave 8's cutover deletes the Node code
(ADR-040 §7).

## 2. Decision

The fleet's state is read by one module, `tools/fabric/fleet.py`, and
drawn by views that run in herdr panes. A view fetches when it opens and
while it has focus, and stops when focus leaves. The views act on nothing. Until
the cutover the module reads what exists, through two named bridges; after
it, new control-plane operations replace the bridges without changing what
a view receives.

## 3. Alternatives Considered

- **A collector that samples the fleet all the time** and keeps a history
  for the views. Rejected: a standing load on every account for a screen
  that is mostly closed, and the owner asked for reads on demand.
- **The views calling `fabric-ctl` themselves.** Rejected: several views
  would each fan out to every account; one module with a shared cache
  answers them all and keeps the sources in one place.
- **Waiting for the cutover** to build the views once with new operations.
  Rejected by the owner: the views come now, on the data that exists.

## 4. Rationale

The cost of a read is paid when someone looks: a pane's process lives as
long as the pane, and terminal focus reporting tells it when it is looked
at. Every account is on one host today, so `/proc` gives per-login CPU and
memory without a new operation; a second host needs Stage 2's operation,
which the source list absorbs. Tagging every value with its source keeps a
bridge visible rather than silent.

## 5. Binding Rules

1. `tools/fabric/fleet.py` is the one reader of the fleet's state for a
   view: a record per placed account, every value carrying its source
   (`src`) and the time it was read (`at`). A section that cannot be read
   is a value with its failure, never a missing account.
2. Sections have a cost class and a time to live: per-login resources,
   states and presence (cheapest); open jobs, usage, host and fabric;
   pull requests, closed jobs and accounts (read only when a view shows
   them); tokens and disk (read only when asked for). A shared cache under
   `$XDG_RUNTIME_DIR/fabric-fleet/`, a directory of mode 0700, serves a fresh entry to
   every view. Pull requests are read in every repository
   `projects/registry.json` names, not only agent-fabric's; a pull
   request's detail (body, reviews, commits, files) only when a view opens
   that pull request, never for every row. A job's worktree state (clean,
   dirty, missing, ahead, pushed) is read only when a view shows it, and
   only through the account's own control agent (ADR-029's `worktree`
   read): a view never reads another account's checkout itself, through
   `sudo`, the host executor or `/proc`, since rule 5's bridge is for
   closed jobs alone.
3. A view fetches when it opens, and refreshes only while it has focus
   (terminal focus reporting); it stops when focus leaves, and `r`
   refetches. Fleet Deck itself adds no polling for the views.
4. A view acts on nothing: it writes only rule 2's cache and the
   selection file below. It calls no herdr socket (`server.socket_access`
   refuses a pane's process), sends no signed action (ADR-029 rule 5), and
   reads no process environment and no session transcript. One action
   stands beside the views, and it is not a view's: a person's key on a
   job opens a new herdr pane running `moveto` for that job's account,
   with the job's worktree path shown above its prompt. It
   is a herdr `[[actions]]` entry, run by herdr outside the panes, fired
   by the person's key and never by a view; it opens a new pane and never
   types into a running one; it takes the job's id from the view, never a
   path, and reads the worktree path again from the jobs data; it signs
   nothing and sends nothing to any agent's session. It runs `moveto
   <account>` with no clone and no `--via`, so the account is entered as
   moveto enters it by default, in the account's `~/projects`: over its
   host's pinned sshd (ADR-048 §5 rule 4); by sudo only for an account
   on the deck's own host whose sshd is not pinned, as rule 7 keeps it;
   and an account on another host with none pinned is refused by moveto,
   which the new pane shows. The action never chooses sudo itself. It prints the worktree's path, its escapes stripped (rule 8),
   and the person changes into it: a shell started in the worktree
   itself would need a clone over ssh, which `enter-ssh`'s one word does
   not carry, or sudo, which ADR-048 §5 rule 7 keeps for break-glass.
   Whether `enter-ssh` takes a worktree is ADR-048's to decide, and it
   is not decided. The job's id reaches
   the action through one file, the only thing a view writes besides rule
   2's cache: while a job's detail is shown, the view keeps
   `$XDG_RUNTIME_DIR/fabric-fleet/selection/<HERDR_PANE_ID>.json`, in a
   `selection/` directory of mode 0700, holding
   the login, the job, the time it was written, and the view's own
   process id with that process's start time, mode 0600, owned by the
   operator, and removes it when it leaves the job's detail and when it
   exits. The file is a hand-over the action reads, not an action of the
   view's. The action takes the focused pane's file, and opens nothing for
   a file not owned by the operator or not 0600, for one whose login and
   job the jobs data does not list now, or for one whose process is not
   running now with that start time. A view that was killed cannot remove
   its file, and a pane id can be reused. The process check, not the file's
   age, is what keeps such a file from opening a pane.
5. Two bridges stand until the operations that replace them exist, and
   are named in every value they produce: per-login CPU, memory and swap
   from `/proc` on the host the views run on (`proc-local`); closed jobs
   and their times through `fabric-host <host> run --as <login> --
   fabric-jobs list --all --json` (`hostexec`), the fallback ADR-029 keeps
   for a host whose control agents are down, used here read-only.
6. After the cutover (ADR-040 §7), `jobs --all` and `resources` operations
   replace the bridges as the first source of their sections; the bridges
   stay as the fallback for an account whose control agent does not
   answer. A view's record keeps its shape; only `src` changes.
7. A comparison across agents shows resources and job counts, as
   operational facts, never `fabric-results`' verified work (ADR-026 §5
   rule 4).
8. Text that comes from outside the fabric — a pull request's body, a
   review, a comment, a commit message — is shown as data: terminal
   control and escape sequences are stripped before it is drawn, and a
   link in it is never opened without a person's key.

## 6. Consequences

- Per-login resources are visible today on the host the deck runs on, and
  nowhere else until Stage 2.
- A closed job is read with the operator's sudo through the host executor
  until Stage 2; every such value says so.
- The views are the herdr fork's (rust-ui-dev); the module is agent-fabric's.

## 7. Future Evolution

- The `jobs --all` and `resources` operations, after the cutover.
- Views of other hosts, once `resources` answers from each daemon.

## 8. Decision Status

Accepted (the header names the owner's word).

## References

- ADR-026 (the results number), ADR-029 (the control plane), ADR-040 §7
  (Wave 8, the frozen wire), ADR-047 (plans).
- `docs/fleet-deck/tab-states.md` (the deck's tabs).

## Amendments

The body above reads current; each change's full note is in [history/ADR-046-amendments.md](history/ADR-046-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-12-13 | A view may open a pane at a job's worktree; outside text is data; worktree state through the control plane | §5 rule 2: pull requests in every registered repository, their detail when opened; a job's worktree state through ADR-029's `worktree` read only; rule 4: a person's key opens a new pane running `moveto` at a job's worktree (the owner's word); rule 8: outside text shown as data, escapes stripped |
| 2026-12-13 | The worktree action learns the job from a per-pane selection file | title, §2, §5 rule 2 (0700), §5 rule 4: while a job's detail is shown the view keeps a 0600 per-pane file naming the login and job; the action takes the focused pane's, trusts only the job's id, opens nothing for an unexpected file |
| 2026-12-14 | the worktree action opens the account's shell and shows the worktree's path | §5 rule 4: the action runs `moveto <account>` with no clone and no `--via`, entered as moveto enters it by default (refused for another host's account with no pinned sshd), prints the worktree's path (escapes stripped) for the person to change into, and never chooses sudo; a worktree over ssh stays ADR-048's |
| 2026-12-14 | the selection file opens a pane only while its view runs | §5 rule 4: the file also names the view's process id and its start time; the action opens nothing unless that process runs now with that start time, so a file a killed view left opens nothing |
