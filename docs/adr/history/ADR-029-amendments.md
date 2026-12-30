# ADR-029 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-27 — Actions run beside the read loop

The note this record replaced (`docs/control-plane.md`) said an action
runs beside the daemon's read loop and posts its reply when done, so a
request arriving meanwhile is still answered, and that one action at a
time per account is the action's own rule. The record dropped it
(review of agent-fabric #53). The code does it: `runtime/control/agentd.mjs`
keeps an `inflight` set beside the loop, and `upgrade.mjs` and
`secrets.mjs` answer `busy` while one of theirs runs. Rule 12 restores
it, with `fabric-ctl`'s default answer timeouts from `ctl.mjs`.

### Amendment 2026-09-27 — Rule 12 as the code has it

Rule 12, added the same day, gave `fabric-ctl`'s answer timeouts as 20 s
with two exceptions; `runtime/control/ctl.mjs` gives each operation its
own budget, and the two actions the rule names wait far longer. It also
left out that `upgrade.mjs` answers `busy` to an upgrade while a
`secrets-sync` is restarting the session (review of agent-fabric #54).
The rule now lists the budgets and the cross-kind refusal.

### Amendment 2026-09-28 — The owner reads and adds jobs through the control plane

The owner chose a fleet view of every agent's job list, and a way to add
a job to one agent outside any session (ADR-037). The view is a read op,
`jobs`, answered for an operator only; the intake is an action,
`jobs-add`, signed like the others, whose arguments are a closed set of
plain one-line values run by argv through `tools/fabric/jobs.py`. It
names one login: a job is one agent's, and a fleet-wide job would be the
same work started many times.

### Amendment 2026-09-29 — secrets-migrate moves an account to its own store

ADR-038 moves each account's secrets from Doppler to its own store. The
move must happen inside the account, because only the account can read
its Doppler config and write its store. It must also be verifiable
without anyone seeing a value. So it is a signed action like
`secrets-sync`, with an exact test: the store has to reproduce the
`secrets.env` that Doppler gave, or the account stays on Doppler.

### Amendment 2026-09-30 — Doppler is retired: the store holds what Doppler held

Doppler is removed from the fabric (ADR-038, agent-fabric #69): every
account reads its own store, and the coordinator's templates and
signing key live in the coordinator's store. Rule 5 names the signing key's
home; rule 14, the `secrets-migrate` action, is withdrawn with the
migration it ran.

### Amendment 2026-10-06 — Each account's settings.local.json on the control plane

After ADR-038 rule 9 took the synced secrets out of every shell, the owner
asked what the agents keep in their per-clone `.claude/settings.local.json`
— a file the relay's install notes once told each clone to hold the relay
token in. No account may read another's home, and the coordinator's
login can read none of them, so the owner ruled on 2026-10-06 that the
file be manageable from the control plane, as a report and a prune of
secrets only: the account's own control agent reads and rewrites its own
file, and nothing a request carries reaches it but the operation's name.

### Amendment 2026-10-07 — Session state on the control channel

§5 rule 16 added. The operator watches the fleet through herdr, one pane
per account, and its agent panel showed only presence: whether a
session ran, read by asking every account's control agent on a timer,
never what the session was doing. The owner asked whether polling was
the right solution and whether it would reach an agent on another host,
and approved the event-driven design: the harness's own hook events
(prompt submitted, tool call, permission prompt, idle, stop, end) are
written by the session's account into its own state directory, and the
control agent already running there says it on the control channel, on
a change only. Nothing new listens on a port and no account is asked;
the display reads one stream. A second host needs only what §7
already names, a relay its daemons reach.

Live: a hook payload on the coordinator's account reached
`fabric-ctl states` as blocked within seconds, and its end as none.

### Amendment 2026-10-07 — secrets-selftest proves an account's own secrets

§5 rule 17 added. The owner asked that every agent be able to add, use
and delete secrets in its own store, in the most secure way, and know
how. The action is how the operator verifies it per account without a
value ever leaving the account: the reply carries the steps and the
verdict only. Delete is hygiene: what the store no longer holds is not
used.

### Amendment 2026-10-08 — The state record names the last session and whether it can be resumed

§5 rule 16's record gains two fields. architect-cto's plan for Fleet
Deck (milestone 1, session recovery; owner-asked, 2026-10-07): the deck
re-enters an account's tab with `moveto <account> --resume`, and needs
to know before it acts whether there is a session to bring back and,
after, whether the same one came back. The plan asked for the working
copy too; it stays off the record, which carries no path: fabric-resume
finds the directory from the transcript itself.

### Amendment 2026-10-08 — The op table follows ops.mjs: disk, jobs, local, the pool and tools; three public ops

The table had fallen behind `ops.mjs`: `disk` (fe6fc8d7, the disk op),
`jobs`, `local` and the pool's ops were added by later changes without a
row here, and the six actions had none at all,
and python-dev-03's #123 adds `tools`, which it found unrecorded. Rule 4
still said `presence` was the only public op after ADR-037 rule 9 made a
role's pool listable and claimable by any placed account, for itself; a
pool claim is checked against the role the claimant's own daemon reports,
so it names nothing a relay-token holder could not already read. The
actions (`ACTION_OPS`: upgrade, secrets-sync, jobs-add, local-prune,
secrets-selftest, pool-add) now have rows too, each pointing at its
rule. A pool claim is public and writes the claimant into the holder's
pool: the one unsigned write, accepted when ADR-037 rule 9 was decided
(the owner, 2026-10-08: the agent's own list, then the role's pool) and
bounded here to one field. Review of #123.

### Amendment 2026-10-09 — pool-add's checker named; a forged claim is seen in the holder's pool file

#123's re-review (python-dev-03's PR, three P3s left on this record's text) found that rule 3 named no checker for `pool-add`'s arguments, though `pool.mjs` `checkPoolArgs` is it; that rule 4 sent a reader to `pool-list` to see a forged claim, though `pool-list` filters claimed jobs out (pool.mjs `poolList`), so the claimant is seen only in the holder's `pool.json`; and that the Scope line and the digest's keywords lagged the files and words a reader searches for. All three are corrected here; no rule's substance changes.

### Amendment 2026-10-09 — Scope: all of runtime/control/, and its Python package from Wave 8

#130's blind review found the Scope line, completed the same day, still missing jobs.mjs, secrets.mjs, local.mjs and selftest.mjs, which the rules name. A file list lags the directory it lists, and ADR-040 Wave 8 (the owner, 2026-10-09) replaces every module with a Python one. The Scope now names the directory and, from the cutover, its Python package.

### Amendment 2026-10-09 — tools-install installs a pinned account tool

python-dev-03's #126 (merged 2026-10-09) added `tools-install` to `OPS`, a signed action that runs `fabric-tools --install <tool> --json` as the account and carries its verdict back; the record had no row for it, rule 3 named no checker for its argument, and rule 12 listed neither its answer budget nor `disk`'s, though `ctl.mjs` has both. The row, the checker and the two budgets are added; the action decides nothing about which account gets a tool — `tools_install.py` installs only on an account with a working copy of a project that declares it, so the Doppler CLI stays off every other account (the owner, 2026-10-08). The first pin, Doppler 3.77.0, is `projects/registry.json`'s, its sha256 taken from the release's `checksums.txt` and matched against the asset.

### Amendment 2026-10-09 — Fleet views read through fleet.py, with two Stage 1 bridges

ADR-046's fleet views read closed jobs, which no operation returns until after the Wave 8 cutover (ADR-040 §7). Until then they read them through the host executor, the sudo fallback this record keeps for a host whose control agents are down, read-only and named in every value; `jobs --all` replaces it.

### Amendment 2026-10-10 — The gateway is installed and read through the control plane

python-dev-03's #176 (gateway-switch s4) added the `gateway-install` action and the `gateway` read; its review left the record to the coordinator. The owner armed it on 2026-10-10 and the first live install put 0.1.0, verified against the pin, on all 25 accounts.

### Amendment 2026-10-12 — The switch controller in the coordinator's agent; gateway carries joined accounts and session kinds; switch read

ADR-052 (accepted by the owner on 2026-10-12, who asked for the controller in `advise` mode) says ADR-029's op table is amended when its pieces are built. The controller is built (`tools/fabric/control/account_switch.py`): the `gateway` read gains the joined setup-token fingerprints and the sessions' transports it needs, the operator read `switch` shows the mode and the move log, and the controller's run in the coordinator's agent is described. Nothing moves an account until the policy's mode is `act`, a later commit after ADR-052 §8's live checks.

### Amendment 2026-10-18 — tools-install runs installer and cargo pins

p2p-network-dev-02's Android build needed rustup and cargo-ndk in its own account, and a session never installs a tool by hand; the registry had no pin for either. python-dev-01's #303 (j132) adds two pin kinds to `tools/fabric/tools_install.py`: an `installer` pin, whose asset is hash-checked and then run once with fixed arguments, never through a shell (rustup-init, which leaves the toolchain to each project's `rust-toolchain.toml`), and a `cargo` pin, built with `--locked` and an exact version on a pinned toolchain, which cargo checks against the crates.io index and Cargo.lock; nothing in the fabric hashes the crate, and the row says so. A crate build takes minutes on a loaded account, so the account's bound goes from 300 s to 1200 s and `fabric-ctl`'s wait from 330 s to 1230 s. Decided by the records' holder on python-dev-01's OBSERVATION `01a150eb-e6cf-7e22-ae73-0a62ac85305c`.

### Amendment 2026-10-19 — tools-install runs rustup-target pins

§2 table, the `tools-install` row. InterWeave's Android build needs the
aarch64-linux-android std of the pinned toolchain on each Rust account,
and no pin could declare it: p2p-network-dev-02 added it by hand
(devex-tooling's OBSERVATION 01a1538e). A `rustup-target` pin names a
toolchain and a target, each matched by pattern, never a shell word; it
is added through the rustup the `installer` kind linked, and proved by
`rustup target list --installed --toolchain <toolchain>`. Built by
python-dev-01 (#317); the op's budget needed no change.

### Amendment 2026-10-25 — The InterWeave programs are installed and read through the control plane

python-dev-01's #375 (j168, 2026-10-25) added the `interweave-install`
action and the `interweave` read, the install path ADR-064 rule 4 asks
for, with rule 14's restart and control-plane check after it; #380 made
the action take the host lease `interweave-download`, after a fleet
install fanned 28 downloads of the 117 MB archive out at once and every
one hit its 600 s bound. The record had no row, argument rule or budget
for either op; they are added. The ops' names are built from the
carrier package's constant in the code (the project-name lint), and
read as written here. The first fleet install, four accounts at a time,
put InterWeave 0.1.0 on all 30 accounts (`fabric-ctl all interweave`:
30 ok).

### Amendment 2026-10-25 — The InterWeave units are started and stopped through the control plane

python-dev-01's #385 (j172, at the coordinator's request 01a174c8)
added `interweave-start` and `interweave-stop`. The send adapter
already posts through the carrier whenever it runs, so starting an
account's units is the dual run's switch for that account and stopping
them its rollback (ADR-064 rule 11); both are control-plane actions for
the reason rule 14 gives an install. The three InterWeave actions share
one lock per account. The start's budget allows 45 looks for the
carrier's `status`: in the PR's live run a cold carrier took 29 s to
open its socket with 26 roster rows. Asked for by #385's blind review
(F3); the record had none of it.

### Amendment 2026-10-26 — The InterWeave install puts the client unit's program in place

After #385, start refused every account: `install_client.py` ran only
as new-agent's step 7b (tools/fabric/provisioning/worker.py), so the
accounts made before that step had no client unit's program, and no
later change to the program reached any account (2026-10-26, the fleet
on c87c72d0). python-dev-01's #386 (j173) makes `interweave-install` put
it in place as its last step, also on an account already at the pinned
release, and the `interweave` read report it. The §2 rows say so; the
`interweave-start` row also gains what #385's review (F6) left to the
coordinator: the refusal without that program, the start that changes
nothing when both units run, and the restart of a lone running unit.

### Amendment 2026-10-26 — The InterWeave start renders one account at a time and needs the port reservation

The first fleet start (2026-10-26) failed four accounts whose render of
`config.yaml` did not finish in 30 s while thirty ran at once, and one
whose daemon found its roster port taken as an outgoing connection's
source port. python-dev-01's #389 (j174) makes the start render under
the host lease `interweave-render`, one account at a time, and refuse a
host whose `net.ipv4.ip_local_reserved_ports` does not cover the
roster's range (ADR-064 rule 1, the owner's reservation of that day).
The start's budget grows to 1600 s for the render turn.

### Amendment 2026-10-26 — The InterWeave parity evidence is collected through the control plane

ADR-064 rule 11's parity report is computed from each inbox's arrival
log and the carrier's delivery records, which sit in each account's
state directory; the operator had no way to gather them from the
fleet. python-dev-02's #390 (j94) adds `interweave-evidence`: one page
of one section per request, rows from a closed list of keys, never a
body, 64 KiB at most, cut on a whole second so that `next` is a time;
`fabric-ctl` pages every account to completion and files
`<login>/` for `gzcoord-carrier parity --collected`. The op is a read
that only an operator may ask (it is in `sign.py` `ACTION_OPS`): the
logs are the account's own, and a reply is posted on the channel a
relay-token holder can read. The §2 row, rule 3 (arguments), rule 5,
rule 6 and rule 12 (60 s a page, `EVIDENCE_BUDGET_S`) say so.

### Amendment 2026-10-26 — A running InterWeave pair is re-rendered when the roster changed

The first live parity collection (#390, 2026-10-26) showed
p2p-network-dev-02's daemon refusing language-culture-ru as
`UnauthorizedPeer`: ru's roster row (#391) came after the other 29
profiles were rendered, and `interweave-start` left a running pair's
`config.yaml` alone, so no roster change reached a running daemon.
python-dev-01's #394 (j176) has the start, with both units running,
read the render under the render lease and compare it with the file:
identical, nothing is touched (`already_running`); different, the file
is replaced and both units restarted and checked (`rerendered`). One
`fabric-ctl all interweave-start` brings the fleet onto the current
roster, as it will for every new row. The §2 row says so.

### Amendment 2026-10-28 — The records also ride InterWeave, through interweave-human, beside the relay

What changed: rule 18 makes InterWeave a second carrier for the
control records, through the command-line client `interweave-human`,
which agentd runs as one supervised child holding the profile's
`fabric-control` endpoint (listen with input, consume and an endpoint
named, InterWeave #477 in v0.2.0). It is off per account until
`control_carrier` says `dual`; the relay stays the transport of record
until the owner's word on a parity report. §2 says so, §6 narrows the
unauthenticated-sender consequence to the relay copy, §7's second host
now goes by InterWeave instead of a relay URL. While both carriers
run, an account splits a drain or evidence reply once, at the InterWeave
bound, and sends the same parts by both, so either copy reassembles; the
InterWeave copy of a part is kept where both arrive; the row is the
PeerId-authenticated InterWeave copy, and a differing relay
copy is flagged. §8 says rule 18 is not built yet.

Why: the owner, 2026-10-27, confirmed in the coordinator's session and
relayed first by architect-cto (DECISION 01a17bd3): the control plane
rides InterWeave, each control agent driving the InterWeave CLI, so
agents can move to remote hosts. ADR-064 §1 had ruled the CLI out as a
carrier (one lease, no input, a store that keeps what it prints);
InterWeave changed it for this (G1-G4, G6 of the j422 plan), and
architect-cto ruled the two leases in one profile compatible (X2).
The design, its alternatives and the second-host plan are
`docs/proposals/j422-control-plane-on-interweave-cli.md`; the
second-host amendment waits for a named host.

### Amendment 2026-10-30 — fabric-op is the action path with no relay

What changed: rule 19 names `bin/fabric-op` (agent-fabric #418) as the
one way a signed action reaches an account with no relay. The operator
sends it with `fabric-ctl <login> <action-op> … --via hostexec`; the
account decides it with agentd's own `accept()` against the same action
ledger, so a request is run once whichever path carries it, and runs it
through agentd's own `answer()`. Beyond `accept()` it refuses reads, a
`to` holding `*`, and an argv op the signature does not cover, and
journals each run on both ends before it starts. §6 says it is the only
action when the relay is down; §7's second host names it as the SSH
fallback. Rule 19 also records what #418 does not do: the `busy` of
rules 12 and 17 (`upgrade`, `secrets-sync`, `secrets-selftest`) and
`restart`'s exclusions are decided inside the control agent's process,
and `pool.json` is rewritten with no lock (a race inside the control
agent already, ADR-003 rule 2), so a `fabric-op` action is
not excluded against one the control agent is running, and break-glass
stays for an account whose relay is not there. The blind review of
#422 found the first version of the rule naming only `upgrade` and
`secrets-sync`.

Why: the owner chose this path on 2026-10-27 (j422, Q6 "option a for
now"): an account with no relay — a second host before its carrier is
up — was otherwise reachable only by a plain `fabric-host` run, which is
no signed action. The amendment was promised in the request that
commissioned #418 (01a18b39) and asked for by its author, python-dev-04
(REQUEST 01a18b3f). Verified by #418 on the host executor's local
backend; the SSH backend and `--as` another login are not exercised yet.

### Amendment 2026-10-30 — Upgrade, secrets-sync and restart are busy across processes; the pool has a lock

Rule 19 said the `busy` of rules 12 and 17 and `restart`'s exclusions
were held inside the control agent's process, so an action through
`fabric-op` was not refused against one the control agent was running,
and that `pool.json` was rewritten with no lock. agent-fabric #423
makes the first true across processes for `upgrade`, `secrets-sync` and
`restart`: each takes a `flock` on files in the account's state
directory (`busy-marker`, `busy-restart`, `busy-sync`;
`tools/fabric/control/busy.py`), an upgrade holding the marker lock
exclusive and a restart or a `secrets-sync`'s restart phase holding it
shared, and a lock that cannot be opened is a failure that stops
nothing. #423 also puts the pool's read-modify-write under a `flock`
on `pool.json.lock` (ADR-003 rule 2). `secrets-selftest` keeps its
per-process exclusion, so the rule still says break-glass is for an
account whose relay is not there.

Reported by python-dev-04, the author of #423 (REQUEST 01a18bc6), who
also named the gap sentence to change.

### Amendment 2026-10-30 — The InterWeave install and start budgets count the failed unit's diagnosis

Rule 12 gave `interweave-install` 2668 s (its own 1408 s) and
`interweave-start` 1600 s. Since agent-fabric #392 a channel check that
finds a unit not active asks it, once, for its state and its journal's
tail (`DIAGNOSIS_BUDGET_S`, 20 s), and `CHECK_BUDGET_S` (214 s) counts
it: an install runs two checks and a start one, so the code's budgets
are 2708 s (own 1448 s) and 1620 s
(`tools/fabric/control/carrier_install.py`, read back by importing it).
`interweave-stop` (156 s) and `interweave` (100 s) were unchanged.

Found by python-dev-02 as F8 of round 8 of the review of #390.

### Amendment 2026-10-30 — The fleet hold is set through the control plane

ADR-037 rule 13 makes a fleet hold something the job tool enforces, and the control plane is how fabric-coordinator reaches every login with a signed action. `hold` and `unhold` join the action table. Unlike `jobs-add`, they may name `all`: a hold is fleet-wide by purpose, and setting it one login at a time would recreate the gap it closes, an account missed. An account whose control agent does not answer is named, because a hold that has not reached it does not hold it. The ops are built in agent-fabric #431.

### Amendment 2026-10-31 — A tool pinned for some roles is installed only on an account bound to one

The §2 row said `tools-install` skips an account with no working copy of
a project that declares the tool. A declaration may also name `roles`,
and `fabric-tools` checks a tool only on an account bound to one of
them, but `tools_install.py` ignored the field: a role-scoped pin
(impeccable, brand-comms') was placed on every account with a working
copy of its project, then never checked there. The install now skips,
with nothing fetched or written, when every declaration in a working
copy names `roles` and the account's bound role is not among them; an
account with no bound role is skipped the same way. A declaration
without `roles` is for every role, as in the check.

Found in the review of agent-fabric #421 (§2); fixed by fabric-coordinator as job j463.

### Amendment 2026-11-08 — The parity evidence carries the relay-outage drill's shown and acks

ADR-064 rule 11's relay-outage drill (amended 2026-11-08 by #508) is
judged from what the arrival logs cannot show: whether the addressee's
session was shown a message once, and whether the relay's copy was
acknowledged. python-dev-03's #509 (j118) gives `interweave-evidence`
two more sections. `shown` is the lines of the account's
`gzcoord-shown.jsonl` (MESSAGE-ID, the carrier whose copy was shown,
time, pending and flagged when set) without `h`, the ledger's hash of
the text. `acks` is the lines of the new `gzcoord-acks.jsonl` that the
inbox watch writes, one per acknowledgement it made: MESSAGE-ID,
addressee, time, and whether the relay answered, a refused one
included. A line whose MESSAGE-ID is not a UUIDv7 leaves neither: its
id is built from a hash of the text. Paging, the 64 KiB page and the
60 s budget are unchanged. A failure of the two ends only them, so an
account whose daemon predates them still yields the rollback report;
`gzcoord-carrier parity --relay-drill` refuses that account's drill
instead. The §2 row says so, and rule 6 adds that no hash of a text
leaves either.

Reported by python-dev-03 (OBSERVATION 01a1ba62), as F3 of the blind
review of #509; written by fabric-coordinator as job j652.

### Amendment 2026-11-09 — job-state, a fourth public op

A non-operator's `job:<login>/j<n>` blocker could not be read: a peer's board is the `jobs` op, and `jobs` is the operator's (ADR-037 rule 8, amended the same day, found live between devex-tooling and rust-ui-dev-02). python-dev-03 built `job-state` in #527 (its j122, REQUEST 01a1c038-f234). It takes one argument, `job` (`j<n>`) or `request` (a message id), checked by `jobs.py` `check_job_state_args`, and answers that job's id and state, or `absent`.

Rule 4 admitted a public op only when its answer is nothing a relay-token holder could not already get by writing an operator's address on an unsigned read. `job-state` says more than `jobs` does in two ways, so the test now names the second source a token holder already has: the relay's channels, which every token holder reads whole (§2; ADR-033 §6). `presence`, `pool-list` and `pool-claim` passed the narrower test and pass this one.

- **Done from dropped.** `job-state` reads the list with `--all` (`jobs.py` `job_state`), so a closed job reads `done` or `dropped`; `jobs` reads open jobs only, and shows both as the row's absence. A blocker needs the difference: a job that was dropped is not delivered. It passes because the REPLY that closes a request's job, its delivery or its reason for the drop (ADR-037 rule 14), is on the one GZCoord channel. (No longer told apart: the op answers `closed`, A 2026-12-28.)
- **Existence, to anyone.** `absent` is answered before the sender is checked, so refused against `absent` tells any asker whether a job exists. It passes because ids are minted in order, so `jobs` shows an operator's address that every id below its highest is used, and whether a request became a job is in the REPLY that answers it. An id with no job carries nothing to protect. (No longer told: a job not the asker's answers `absent`, A 2026-12-28.)

What is protected is a job's open state, its progress, from anyone but its request's sender: `job-state` answers only the sender of the REQUEST the job was taken from (the job's `source.from`, for a job whose source is a request) and refuses everyone else, the same words for every job. The asker's `from` is unverified on an unsigned read, as for `pool-claim`, so the sender rule limits accidental reads, not forged ones. The rule 4 test is what makes a forged read harmless.

Raised by python-dev-03 in the review of #527 (REQUEST 01a1c0b7), since rules 3 and 4 list the public ops and their arguments by name. The two ways `job-state` says more than `jobs`, and the test's second source, were F7 of python-dev-03's round-3 blind review of #527 (REQUEST 01a1c0cb), written by fabric-coordinator as job j711.

### Amendment 2026-11-13 — The second carrier is read back and the fleet is on dual

Rule 18's carrier was built in #571 (python-dev-02, j141) and left off,
its two-account live read-back named as not yet run. That read-back ran
on 2026-11-13 between `user` as the operator and `python-dev-01` as the
peer (`docs/live-checks/2026-11-13-control-dual-two-accounts.md`): a
ping answered by both carriers, the InterWeave copy kept as the row and
the relay's flagged unauthenticated; and the same ping answered by
InterWeave alone with the relay killed after it accepted the request.
Every account's profile was then re-rendered with `fabric-control`.

§8 now says the carrier is built, its read path read back, and the
fleet is on `dual`; rule 18 itself is unchanged. `runtime/control/config.json`
names `dual` in the same change, so each account takes it with its next
fabric upgrade. The relay stays the transport of record until the
owner's word on a control parity report (§2). Not read back: a second
host, which has no fleet account yet; and, on the one host, anything
but `ping`: no signed action, no reply split into parts, no public op
from a non-operator account.

### Amendment 2026-11-13 — The parity evidence carries the senders' relay backfill logs

ADR-064 rule 11's relay-outage drill gains a fourth property (ADR-064
amendment of the same date): every message the InterWeave carrier alone
held reached the relay's record afterwards. The evidence is the log
python-dev-03's BlueTeam-OU/agent-fabric#573 (j134) writes as the relay
returns, `gzcoord-backfill.jsonl` beside the sender's journal.
python-dev-02's BlueTeam-OU/agent-fabric#590 (j145) adds it to
`interweave-evidence` as a fifth section, `backfills`, built like
`shown` and `acks`: rows key by key from a closed list ({mid, outcome,
at, delay_s, channel}), `outcome` one of `posted`, `present` or
`over-age`, `delay_s` a finite number, `channel` a short string or null;
any other line is skipped and counted, and a MESSAGE-ID that is not a
UUIDv7 left out. Its window is on `at`. A failure of the section ends
only it, as for the drill's other two. `evidence_collect.py` files it as
`<login>/backfills.jsonl` and records in `meta.json` whether it was
collected whole.

§2's row now names five sections and the backfill row's values that
are not strings, its number and nullable channel; the drill's booleans
were stated on main before this, by 979fcf43. Rules 3, 5, 6 and 12 are
unchanged: the op still takes `section`, `since` and `until` and no
other, is signed, carries no body, and pages at 60 s.

### Amendment 2026-11-14 — The backfills section carries the sends the relay took

The fourth property (ADR-064 rule 11) had a gap: a message the relay
accepted when it was sent is never backfilled, so
`gzcoord-backfill.jsonl` has no line for it, and a pair whose relay copy
was the send's own read "none" — a failure the relay's record does not
support. python-dev-04's BlueTeam-OU/agent-fabric#592 (j120) derives
the missing rows from the sender's journal, opened read-only: one row
{mid, outcome `relay-took-send`, at, channel null} per outbound row the
journal holds as accepted on the relay's carrier, `at` the send's time
in the window, with no `delay_s`; only `message_id` and `happened_at`
are read. A line of the log that claims the outcome is skipped and
counted like any other unknown outcome, so a reader tells the two
sources apart by the outcome alone.

Each page's reply says `send_rows`: `ok`, `absent` or `unreadable`, the
state of the journal the rows came from; an unreadable journal yields
no rows and says so, never an empty `ok`. `evidence_collect.py` records
`meta.json`'s `backfill_log.send_rows` as true only when every page said
`ok`: a daemon from before #592 says nothing, and ADR-064 rule 11 then
cannot read a missing row as "the relay never had it". Rules 3, 5, 6
and 12 are unchanged: no new argument, still signed, no body, paged at
60 s.

### Amendment 2026-11-14 — An open fabric-ctl session holds agentd's restart

`fabric-ctl all upgrade fabric` upgrades the operator's own account
too, and its agentd then leaves for new code while the command still
waits for the other accounts' replies. On 2026-11-13 at 21:57 it did
exactly that: the socket closed, and only the relay carried the rest.
With control on InterWeave alone, every reply after that restart would
have been lost (j852, which blocks the InterWeave-only cutover, j814).

python-dev-02's BlueTeam-OU/agent-fabric#594 (j146) makes agentd's
existing restart gate, the leaver that already waits for running
actions, also wait for a session open on its socket: the server
takes a hold when it accepts a request and releases it when the session
ends, or after `HOLD_MAX_S` (600 s) from the hold, so a `fabric-ctl`
left waiting cannot keep the daemon on old code. A session that opens
once a restart is already pending holds nothing, so sessions that
follow one another cannot chain the restart away. The hold is the
socket's, not `fabric-ctl`'s: on every account on `dual`, a presence
or job-queue leg's session holds it too, which is why the pending case
holds nothing. Reordering the
command (the operator's own account upgraded last) was not chosen:
replies that reach a new agentd before `fabric-ctl` reconnects would
have no listener, and a reconnect needs a new socket op.

The live read-back
(docs/live-checks/2026-11-14-agentd-restart-held-by-ctl-session.md)
asked for the restart inside a fleet `status`: the daemon left
18.6–19.6 s after it was asked, 0.13 s before `fabric-ctl` ended, and all 29 peers'
replies reached it by InterWeave in between.

### Amendment 2026-11-14 — The transport mode is a signed action

#584 (W5 of the InterWeave-only cutover,
`docs/proposals/gzcoord-interweave-only-cutover.md`) added the op
`interweave-mode`, which agentd serves and `fabric-ctl` signs, and §2's
table did not name it. The owner decided on 2026-11-13 (the plan's D2
and D10) that each account's mode is moved by a signed action and kept
in the account's state, not in a committed file. The row says what the
op takes, what it writes, and that `fabric-ctl` refuses `carrier-only`
while any placed account is still on `relay-record` or does not report:
one account cannot see the fleet, so that check is the operator's side.
Found by the review of #604's first head.

### Amendment 2026-11-15 — The parity evidence carries each account's watch log

The relay-outage drill asks whether a watch was restarted inside the
outage and whether one gave up after its 15 minutes. Neither the shown
ledger nor the acknowledgement log says: the give-up (exit 5) leaves a
marker the next fetch deletes. python-dev-02's
BlueTeam-OU/agent-fabric#620 (j152) has `gzcoord-inbox --follow` and
`--until-delivery` write `gzcoord-watch.jsonl`, a `start` line and an
`end` line with its reason and exit code, and `interweave-evidence`
takes a sixth section, `watch`, with the lines whose `t` is in the
window. Rows are built from the keys `t`, `event`, `pid`, `reason` and
`code`, the reason from a closed set; a line of another shape is left
out and counted. A failure of this section ends only it, as the
backfills' does; `fabric-ctl` records in `meta.json` whether it was
collected whole, and the report reads an account whose log was not as
not collected, never as no watch ran. A watch the kernel kills writes no
end line, so a start without one is not given a reason.

### Amendment 2026-11-18 — fabric-op admits the signed InterWeave read

With `control_carrier` naming InterWeave alone, the read of an account's
InterWeave state has no relay to fall back on when the carrier is the
thing that is down. python-dev-04's BlueTeam-OU/agent-fabric#656 (j145)
reads it over InterWeave and, for an account that has not answered
within 30 seconds or that the send never reached, through `bin/fabric-op`.
Rule 19 refused every read there; it now admits this one read, signed
and verified by the same `accept()` as an action, under an action's ttl
cap (600 s) with a future `ts` refused. It takes no claim on the replay
floor: a read changes nothing, and replaying it within its ttl shows the
same account state. The admission rule stays one rule, a request signed
by an operator; an unsigned read was proposed and declined, because the
break-glass path is the one used when the normal one is down, and an
exception to its admission there is the one nobody re-reads.

### Amendment 2026-11-22 — Presence and the queue's holder asks also go through the account's own agentd on dual

W12 of the InterWeave-only cutover: before a message leaves, `gzcoord-send`
asks presence (ADR-030), and the job queue asks its holder (`pool-list`,
`pool-claim`, `job-state`); both rode the relay alone, so a relay that was
down stopped a send and every queue read even with InterWeave running.
python-dev-01's BlueTeam-OU/agent-fabric#586 (merged ce5991a7) keeps the
relay post first and, under `control_carrier` `dual`, hands the same
request to the asking account's own agentd over the 0600 socket
`fabric-ctl` already uses. The first reply read answers. One by InterWeave
is attributed to the roster's address for its PeerId and must claim it;
one by the relay is taken on the `from` it claims, as before, and the
relay is polled first, so the answer is no more authenticated than the
relay is: this is availability, not authentication. When the relay post
and the socket's opening both fail, the error names both, keeping the
relay's classification unless the socket may already have taken the
request; a carrier lost later is said on stderr while the other still
carries, and the last one lost fails the ask with the relay's error, or
leaves it unanswered when it is the socket. An account asking
itself, or one with no socket, asks by the relay alone (the socket could
loop a self-ask back, as it does `fabric-ctl`'s own row, but these asks
have not chosen to), except presence in the transport mode `carrier-only`
(#623, #638): there it posts nothing on the relay and asks every expected
address, its own included, through the socket, and fails with no socket.
`waits`, a read of the state stream, stays on the relay. ADR-030 §6, which
said a relay that is down leaves a send's addressee unknown, is amended
the same day. Not yet read back live: a two-account run with the relay
stopped.

### Amendment 2026-11-25 — Each account answers its newest state record

Rule 16's readers took each account's newest `state` record from the
relay's stored history of the state channel. The second carrier stores
none, so the cutover plan (`docs/proposals/gzcoord-interweave-only-cutover.md`
§2.5, row 2) needed the record asked of the account instead.
python-dev-02's BlueTeam-OU/agent-fabric#640 (merged aa6b8a06), on the
contract agreed in REPLY 01a1e82f, has each agentd keep the record it last
posted in its state directory (`state-record.json`, 0600, written
atomically) in every carrier mode, posting none under the second carrier
alone, and answer it to a new op, `state`, with its own address. `fabric-ctl <login|all> state` asks it under any carrier;
`states` (its `--follow` asking again every five seconds), the queue's
`waits`, and the pool holder's state and role reads ask it instead of reading the channel when `control_carrier` names the second
carrier alone, or when `FABRIC_STATE_READ=op` says so, which is said on
stderr and exists to exercise the op while the fleet is on `dual`;
`fabric-ctl` and `fabric-jobs` refuse another value, a control agent
says it and ignores it. Rule 18's sentence that `waits` stays on the relay
under `dual` now names the override. A
silent account, a `null` record or a record not from the account asked
reads as unknown, never as an empty record; under `relay` and `dual`
without the override nothing a reader does changed.

The op is public (rule 4) on the test that rule sets: the record it
answers is the one the account posts on the state channel, which every
relay-token holder reads whole under `relay` and `dual`. It takes no
arguments, so rule 3 is unchanged. `fabric-ctl --verbs` lists it, which
is what the completion reads (#695 holds a case against the real list).

Read back live on 2026-11-23 under `dual` by python-dev-02
(`operator/docs/live-checks/2026-11-23-ctl-state-op-under-dual.md`): one
account and all 30 answered `state`, and `FABRIC_STATE_READ=op ... states`
gave the same 30 states. Not read back: a fleet on the second carrier
alone, and a silent account on the live fleet (the suite's).

### Amendment 2026-11-26 — The owner's word on control parity is given

Rule 18 kept the relay as control's transport of record until the
owner's word on a parity report holding four parts: every request id
and addressee with the carriers of the request and of the reply, p50
and p95 per carrier, each miss with its cause, and an `interweave-stop`
drill mid-window. The interim run of 2026-11-25 showed InterWeave
lagging for the ten minutes after an `upgrade fabric`, and its agentd
logged no relay request. python-dev-04 fixed both in #709 (j163).

The report (`operator/docs/live-checks/2026-11-26-control-parity-rule-18.md`,
j1071) covers 09:10–10:30Z on 2026-11-26 and all 30 accounts' arrival
logs. Outside the drill, 967 pairs came by both carriers with 0 missed,
300 of them in the ten minutes after two upgrades. In the drill
(python-dev-02 and -03 stopped 09:32:01–09:43:51Z), all 174 pairs
were answered, 60 by the relay alone. The owner's word followed, about
11:00Z: "Interweave must become the only transport as soon as you have
completed eventual remaining steps".

§2's second-carrier bullet, rule 18's last bullet and §8 now record
the word and the report. Under `dual` nothing changes: the relay stays
the transport of record, posted and read first, as `carrier_cfg.py`
defines `dual`, and ADR-033 §7 stays true as written. InterWeave
becomes the record when `control_carrier` names it alone. That step is
gate 3 of
`docs/proposals/gzcoord-interweave-only-cutover.md`, because two things
still ride the relay. The state stream's readers, Fleet Deck's dots
among them, read idle with the relay down on 2026-11-26. The four
relay-only ops reach an account by `fabric-op` only, and its SSH
backend is not exercised (rule 19). The drill shows the cost of
switching early: an account whose InterWeave leg is down answers no
read.

### Amendment 2026-11-26 — The InterWeave install and start budgets count the retry before a rollback

ADR-064 rule 14 was amended the same day: an install whose check of two
running units fails now stops and starts them once before it puts the
previous programs back, reads the restored programs' versions again to
say whether the account is carrying, and a start waits up to 75 s for
its own port to leave TIME_WAIT (#715). `fabric-ctl` waits for each
operation's own budget, the constants in
`tools/fabric/control/carrier_install.py`, so the figures here moved
with them: `interweave-install` from 2708 s to 4639 s (its own part
from 1448 s to 3379 s, which now holds a stop's and a start's budget),
and `interweave-start` from 1620 s to 1695 s. The figures were read by
importing the module at the merge of #712 and of #715. The §2 table's
`interweave-install` row names the stop and start.

### Amendment 2026-11-27 — A deaf idle session is restarted from outside

The control agent's `deaf` op (#714, python-dev-03, j188) says from
outside a session that it has no inbox watch while work waits for it,
and the coordinator's deaf alarm sends one INFO per episode. Neither
had a row in §2's table, and nor had `restart`, the action that alarm
names (#714 F7, deferred to fabric-coordinator; j1113). Both rows are
added, and `status` names its `deaf` section.

The owner's word of 2026-11-23 ("Both") was the pressure-reap switch
(ADR-022 rule 13) and a restart from outside, after `fabric-ctl <login>
restart` brought deaf sessions back by hand in about 20 seconds. Rule
20 is that restart. It is gated on idleness, read from the session's
own transcript, because `deaf` alone is not idle: on 2026-11-27 16:58Z
the alarm reported rust-ui-dev-02 deaf while its session was held at a
permission prompt, where a SIGTERM would have discarded the tool call
it was asking about. The ledger is written before the restart, which
keeps a repeated or failed message from becoming a repeated restart.
#718 settled the message repeating every five minutes, and the cap
of two restarts a day bounds a session that comes back deaf. The code
is python-dev-03's j192 (REQUEST 01a21df3), merged as #722 on
2026-11-28.
The Evidence added with this amendment, the 2026-11-27 read-back, is the
state before #722, and its addendum says its "not built" is superseded.
The automatic restart has not been read back live yet.

### Amendment 2026-11-29 — upgrade fabric carries a roster change to running carriers; under InterWeave alone the operator's own runs last

Two bullets join rule 18. Both are built by python-dev-01's #727 (j277,
j278).

The re-render. The two-host read-back of 2026-11-29
(`docs/live-checks/2026-11-29-two-host-read-back-data.md`) admitted
fabric-h2's first roster row, and every develop-qzapp daemon kept its
old config. The coordinator's reached the new peer only after a hand
`gzcoord-carrier render-config --write` and a restart. Before that, a
control send to it was refused as `peer-untrusted`. A row that no
running daemon trusts until someone restarts it by hand is a row that
does not exist for the fleet. So `upgrade fabric`, which every merge is
distributed by, now renders each running pair's config from the new
checkout and restarts the pair only when the render differs.

The operator's own upgrade. Under InterWeave alone, `fabric-ctl all
upgrade fabric` collects every account's reply through the daemon of
the account it runs as. That account's own upgrade restarts that
daemon, for new code or for the re-render above, and the replies still
on the way would be lost. So `fabric-ctl` runs that one account's
upgrade by local hostexec, after the collection. The options weighed,
in fabric-coordinator's REQUEST 01a22637 to python-dev-01:
- Every account by hostexec was rejected: on a second host it puts a
  routine upgrade on SSH, which the owner keeps for break-glass.
- An agentd hold until its own reply leaves was rejected: it does not
  cover the daemon restarting while other accounts' replies still pass
  through it.
- Carrying it anyway was rejected: it would leave a breach of
  `control_link.py`'s rule that an action that takes the channel down
  is never carried by it, switched on silently when `control_carrier`
  flips.
Under the relay and `dual` the relay's copy survives the restart, so
nothing changes there. Not measured: whether every other account's
reply survives its own daemon's restart under InterWeave alone. Gate 3
reads that back before `control_carrier` names InterWeave alone.

### Amendment 2026-12-02 — Gate 3: control rides InterWeave alone

The owner's word of 2026-11-26 ("Interweave must become the only transport as soon as you have completed eventual remaining steps") left two things on the relay for
control, and gate 3 of `docs/proposals/gzcoord-interweave-only-cutover.md`
read both back on 2026-12-02 before the switch.

The state stream's readers. `fabric-ctl all states`, the queue's
`waits` and the pool's holder, and Fleet Deck's board (which reads
`states`) ran with the reading process on InterWeave alone and the
relay's URL on a listener that logged every request: 33 of 33
accounts answered, no request reached the listener, and the dots were
the relay's, but for the two fabric-h2 logins, which the relay cannot
read and the op can. Then the operator's own agentd, python-dev-02's
and python-dev-03's ran with `FABRIC_CONTROL_CARRIER=interweave` from
15:00 to 15:20Z: ping, status, states and jobs answered 33 of 33 with
no relay request, every reply by InterWeave; python-dev-03's
`pool-list` and presence asks were answered through its own socket
(`operator/docs/live-checks/2026-12-02-gate-3-state-readers-off-the-relay.md`).

The four relay-only ops. Through hostexec to `fabric-op` (rule 19),
python-dev-02's script (j192, `operator/docs/live-checks/2026-12-02-gate-3-relay-only-ops-by-hostexec.md`): the read on python-dev-02 and -03 and
on both fabric-h2 logins, the first use of hostexec's SSH backend; the
install, stop and start on python-dev-03; the stop and start on
fabric-probe-h2 over SSH, after which its own agentd answered
`status` by InterWeave again. Every op exit 0.

The owner said on 2026-12-02, in the coordinator's session: "then do
the config.json flip and ADR-029 amendment". `control_carrier` now
names InterWeave alone; rule 18's record bullet and the relay-only ops
bullet, §2 and §8 say so. The read rides the carrier only when both
daemons have the relay off: a `dual` daemon refuses it, and
`fabric-ctl` asks that account by hostexec after its 30 s wait, which
belongs to the rollout window.

Not measured: whether every other account's reply to `upgrade fabric`
survives its own daemon's restart under InterWeave alone (A 2026-11-29).
The first `upgrade fabric` after this switch is that measurement; a
reply lost to it is an account `fabric-ctl` reports as not answered,
whose upgrade has run. The way back is `dual` in the committed file and
an `upgrade fabric`. ADR-033 (§2, §6, §7, §8) is amended the same day.

### Amendment 2026-12-03 — A low disk is said: the `space` section, `disk_low`, the disk alarm

§2 table, §5 rules 16 and 21. `/home` on develop-qzapp filled with
cargo `target/` directories on 2026-10-20 and 2026-11-13, and each
time the first sign was a suite failing with "No space left on
device". The control agent of every account already ran on that host and
already kept a state record that the coordinator reads under any carrier,
so the reading went there rather than into a new op.

`status` gains a `space` section: the filesystem holding the account's
`$HOME`, read with one statvfs, low under 10% of its blocks free to an
unprivileged writer (f_bavail, not the root reserve), the shown
percentage rounded down so that a low disk never reads as 10%, and
`unknown` when it cannot be asked. The `state` record carries the
verdict as `disk_low` and leaves the key out when the disk could not be
asked, so an older control agent and an unreadable disk read alike.
The coordinator's disk alarm (rule 21), the deaf alarm's twin, turns
the records into one INFO per account and episode.

Rejected: a threshold in `runtime/control/config.json`. One value
serves every host today. If a host ever needs another, that is a
config change then.

Built by python-dev-03 as j206 (agent-fabric #761); the units'
install folded onto fabric-coordinator's j841 branch. Read back on
2026-12-03 (`docs/live-checks/2026-12-03-disk-fence-space-and-disk-low.md`): 33 of 33 records carry
`disk_low`, none true. Not measured: a low reading and the alarm's
message, which no host was full enough to give; the timer's
installation, which follows this branch's merge and the coordinator's
bootstrap; and the in-use rule, ADR-010's half of the record. Written by
fabric-coordinator as job j841.


### Amendment 2026-12-04 — One INFO per filesystem and episode of a low disk

The disk alarm of A 2026-12-03 sent one INFO per account and episode;
31 accounts share `/home` on a host, and its filling sent 31 INFOs.
python-dev-02's j204 (#773) groups the state records by host and the
new optional `disk_fs` ("major:minor" of `$HOME`'s `st_dev`), a record
without it by its host alone, and sends one message per group and
episode naming every low account. The code merged first; this amendment
brings the rules (16, 21) to it, at python-dev-02's request. Written by
fabric-coordinator as job j18.


### Amendment 2026-12-04 — An unanswered control agent is said

The deaf alarm read only accounts whose control agent answered; one
that did not kept its ledger entry and said nothing, so a control agent
stopped for 29 hours (2026-11-30, after a `control-stop`) raised no
alarm. python-dev-02's j205 (#773) keeps `deaf-silent.json` and sends
one INFO per episode once an account has been "no answer" for 30
minutes, saying whether its agentd runs. Its first reading,
`sudo -n -u <login> systemctl --user is-active`, cannot run inside the
alarm's unit, which sets `NoNewPrivileges=yes` (measured with
`setpriv --no-new-privs`: sudo refuses); on a host whose hostexec
backend is local that is every account but the coordinator's. The
coordinator kept the flag and chose a read that needs no privilege, the
process table (`pgrep -u <login> -f tools/fabric/control/agentd.py`),
which says a process runs, never a unit state. The code merged first;
this amendment brings rule 20 to it, at python-dev-02's request.
Written by fabric-coordinator as job j27.

### Amendment 2026-12-08 — The InterWeave plugin install is an action, and upgrade fabric runs it

On 2026-12-08 the owner made it the top priority that an agent's Claude Code session receives the control and data plane over InterWeave itself (job j1355). The host allows the session channel through managed settings (ADR-043 rule 1, A 2026-12-08); each account also needs the channel's plugin, which ships inside the pinned InterWeave archive. python-dev-01 built `interweave-plugin-install` (`tools/fabric/control/carrier_plugin.py`), a signed action like `interweave-install`: same pin, same download lease and checks, no arguments, so a request names no url, digest or path. It installs at user scope, since bootstrap keeps a login's user-scope plugin keys as read, and reads the result back before it writes its marker, so a second run answers `current` rather than reinstalling. `upgrade fabric` runs it after the roster step, and a failure fails the upgrade: a fabric whose launcher asks for the channel on an account that cannot install the plugin is a drift said at once, not found at the next session. The budget is the sum of its bounded steps; the blind review of #823 found the first count left out the enable call and two read-backs (F2) and that this record did not yet name the action (F4).

### Amendment 2026-12-08 — A carrier render may take 120 s

The config render's bound, `RENDER_TIMEOUT_S` in
`tools/fabric/control/carrier_install.py`, rises from 30 s to 120 s
(python-dev-02's j218, #824). The render's roster check is CPU work,
and on the shared host it overran 30 s at load 58 (2026-12-03) and at
load 70 (2026-12-06). The bound is sized from a measurement under
load, recorded beside the constant. The budgets that sum it rise by
the same 90 s: `interweave-start` from 1695 s to 1785 s, and
`interweave-install` from 4639 s to 4729 s (its own part from 3379 s
to 3469 s, which holds a start's budget). These were read by importing
the module at #824's head. The re-render budget,
`CARRIER_RERENDER_BUDGET_S`, rises from 1444 s to 1534 s. No rule
quotes it. Written by fabric-coordinator as job j152 and supplied onto
#824, so the rule and the code land together.

### Amendment 2026-12-08 — The plugin action retires the account's copy

ADR-043 (A 2026-12-08) moved InterWeave's session-channel plugin into a root-owned marketplace, which the host's managed settings name, enable and configure. The read-back showed that Claude Code then loads only the managed copy and withdraws a user-scope record itself (`docs/live-checks/2026-12-08-channel-plugin-managed-marketplace.md`). An account no longer installs anything. `interweave-plugin-install` keeps its name and its signing, and changes from installing the plugin to retiring the copy the earlier install left in a directory the login owns.

It removes nothing until the host's managed settings carry the plugin, read as the launcher reads them, because a copy that is the only one loading must stay. Until the operator reinstalls, it answers `refused`. `upgrade fabric`, which runs it on every account, says a refusal in its reply and does not fail on it: otherwise every upgrade between the merge and the reinstall would fail on every account. A `failed` still fails the upgrade. Its budget falls from 2370 s to 240 s, since it fetches and extracts nothing. Built by python-dev-02 (j222) in #832; this amendment was supplied onto that branch by fabric-coordinator (job j1359), so the rule and the code land together.

### Amendment 2026-12-13 — The jobs read names each job's branch and worktree; the worktree read

The fleet views (ADR-046 A 2026-12-13) open a job to its branch, pull request and worktree, which needs two things from an account's control agent.

The `jobs` read drops each job's `branch`, `worktree` and `working_copy`, though ADR-037's job record carries all three. `tools/fabric/control/jobs.py` is a field-for-field port of the Node code (b13782273), and nothing decided to leave them out; the one deliberate omission is the log. They are added as optional reply fields, so an older reader ignores them.

`worktree` is a new operator-only read of one open job's worktree: `clean`, `dirty` with a count of changed paths, or `missing`, and `ahead` and `pushed` from local refs only. It runs no fetch, takes no index lock and writes nothing. It is unsigned like `fabric`, which already says whether the account's clone is dirty. fabric-coordinator's REPLY 01a25199 called it "a signed read", which was wrong: an operator-only read answers the operator's address and nothing else (rule 4), and it carries no body. Its one argument is the job's id, checked as `job-state` checks one. The path comes from the account's own list, never from the request. Both are python-dev's (j143's contract), and both landed on main before this record merged (`tools/fabric/control/worktree.py`, `jobs.py`); rule 12 gives `worktree` its 105 s budget, `worktree.py`'s `BUDGET_S`. Drafted by fabric-coordinator as job j143.


### Amendment 2026-12-15 — The deaf alarm does not restart a session held before its first turn

`deaf` reads a session idle from its transcript: no write for ten minutes,
the last turn ended, no tool call pending. A session that a restart left
at a startup prompt, before its first turn, has the old transcript of the
session it is resuming, which ended its turn, so it reads idle. On
2026-12-10 language-culture-en resumed into its scratchpad and stopped at
Claude Code's folder-trust prompt (ADR-009 A 2026-12-15); the alarm read
it idle and restarted it at 10:15Z and 10:25Z, each time into the same
prompt, until the cap of two in 24 hours stopped it.

A session that is running a turn writes its transcript: a resumed one
answers the launcher's opening prompt, and a fresh one writes its own
transcript under the id the session-start hook records. So a claude
process that started after the transcript's last write, and has not
written it since, has not begun a turn. `deaf` now says such a session's
idleness is `unknown`, naming the claude's start and the transcript's
last write, and the alarm reports it, as it reports a session held at a
permission prompt, for someone to read its pane. Built by python-dev
(j1420's contract); recorded by fabric-coordinator, job j1420.


### Amendment 2026-12-16 — The worktree read says how old its refs are, and runs beside the loop

The `worktree` read counts `ahead` from local refs and never fetches, so
its answer is as old as the working copy's last fetch, which the reply
did not say. It now carries `fetched`: when the ref `ahead` counts from
last moved, read from that ref's own log (the default branch's ref where
the job's branch has none), ISO 8601 UTC to the second. Where that ref
has no log, as in a clone that has not fetched since `git clone`, the
time is the `clone:` entry of origin/HEAD's log; null only where `ahead`
has no ref or neither log gives a time; a log that cannot be read fails
the read. A fetch that moves nothing writes no
log entry, so `fetched` can be older than the last fetch, never newer.

It also runs beside the control agent's read loop, as an action does
(rule 12): up to seven git calls held every other read of the account
behind them. Its 105 s budget is unchanged. Built by python-dev in #896
(j325's contract, `tools/fabric/control/worktree.py`, agentd's
`BESIDE_LOOP_OPS`); recorded by fabric-coordinator, job j1543.


### Amendment 2026-12-19 — A memory reply's parts and the fan-out's sends are retried, in order, within a bound

A fleet-wide `fabric-ctl all memory` (j1501, 2026-12-14) left 6 of 31
accounts short, and two runs from the coordinator (j931, 2026-12-16)
lost 17, then 10, of 33 requests before they left. Both losses were on
the sending side: each part had one send of 10 s, a child idle for 5 s
was killed as wedged with every send it held, and a failed send was
only a journal line, with no relay copy under `carrier-only`.

Rule 18 now says how a memory reply's records and the fan-out's sends
are made. A memory reply's records leave in order from one thread, each
settled before the next. One whose send failed for a transient reason
is handed over again, the same record under the same id, after
`BACKOFF_S` and once the child is ok, until the lesser of 100 s and
what is left of the request's `ttl_s`, and never under one 10 s send, so
a request that expired while it was answered still has its parts tried
once. A failure no wait changes (the channel off, a refused line, a
roster miss, a refused loopback) fails at once. A record unsent at the
bound, and each after it, is journalled with its part n of m and both
ids. Every other reply is tried once. The fan-out hands a failed
request's send over again inside its own budget, the lesser of the
ask's wait and the request's `ttl_s`, and a later never-sent reason
never replaces an earlier uncertain one. No re-ask by `fabric-ctl` was
needed for the sending side.

The bullet before it said a send never outlives its request's `ttl_s`.
That holds for a request's send; a reply's send has its own 10 s, as it
had before #907, and the bullet now says so.

Read back on 2026-12-19 from the coordinator, with 25 of 33 checkouts
holding the merge: run 3 had 30 of 33 accounts answer, one of them
incomplete, and nothing unsent; run 4 had 33 of 33. Each of run 3's
four short accounts journalled its answer as sent in the seconds the
coordinator's own child was killed as wedged. That inbound leg is not
covered here: python-dev holds it open (j336), to end either as the
restarted child keeping its queue or as `fabric-ctl` asking again for
what is missing. The read-back is blueteam-fabric's live check
`2026-12-15-coordinator-fan-in-bucket.md` (j1531). Built by python-dev
in #907 (j329, j334; `tools/fabric/gzcoord/carrier/control_link.py`,
agentd's `PARTS_BOUND_S`); recorded by fabric-coordinator, job j1519.


### Amendment 2026-12-20 — A memory read short of an answer is asked once more

The 2026-12-19 amendment left one leg of rule 18 open: an answer that
reaches the asker while the asker's own child is restarted is lost on
the asker's side, with no trace there, and on 2026-12-19 run 3 lost four
accounts' answers that way. python-dev held it open (j336), to end
either as the restarted child keeping its queue or as `fabric-ctl`
asking again for what is missing. It ended as the second.

After a memory read's wait, `fabric-ctl` asks each account that gave no
answer, or fewer parts than its answer announced, once more: a fresh
request with its own id, over the channel the run is configured for.
Never by hostexec: that path is kept for the read about the channel
itself (ADR-064 rule 14). The second ask waits at most `SECOND_ASK_S`,
30 s, not `--timeout` again, because the scheduled drain kills
`fabric-ctl` at its `--timeout` plus 60 s and then removes the run's
bundles. Only an account the second ask makes whole replaces the first
ask's answer; one it does not keeps what the first ask got. The bundles
are written once, from one ask, and a healed row carries `second_ask`
and has no dual-carrier verdict, since its copies are not in that
merge. Only a memory read is asked again, because it is idempotent.

A run's wait is therefore up to 30 s longer than its `--timeout`; the
drain unit's comment and the `--timeout` help now say so. Carried, not
proven: under `control_carrier` `dual` the second ask's hand-off to the
operator's agentd happens before its 30 s starts and may take up to
about 37 s more, which with a 600 s first wait could pass the drain's
660 s bound. Not yet read back live: no drain has run since the merge,
and the next scheduled one is the read-back. Built by python-dev in
#911 (j336; `tools/fabric/control/ctl.py`, `SECOND_ASK_S`); recorded
by fabric-coordinator, job j1564.


### Amendment 2026-12-20 — The status read says the fleet hold

`fabric-ctl all unhold` once missed an account (2026-12-01: 32 of 33
released, one silent, held until 2026-12-04), and nothing in the control
plane showed the hold afterwards; only the account's own `fabric-status`
did. #792 added a `fleet_hold` section to `status`: `{status: ok, held:
false}`; `held: true` with the hold record's `reason`, `decision`,
`set_by` and `set_at` as written; or `{status: unknown, reason}` when
`hold.json` cannot be read or parsed, which is never read as held nor as
not held. `fabric-ctl` marks a held account in its status line. The §2
table's `status` row now names the section. Built by python-dev in #792
(j293, fabric-h2's request; `tools/fabric/control/fleet_hold.py`),
merged 2026-12-06; the row was review finding F2 there, deferred to this
record; recorded by fabric-coordinator, job j1278.

### Amendment 2026-12-22 — The tokens read gives a per-day series by the account at request time, and when the login worked

The owner (2026-12-21) asked for the fleet's token statistics per login
and per provider account. The `tokens` read summed a login's whole
window, and `fabric-ctl` grouped it under the account signed in at the
time of the read, so a login moved by `fabric-accounts assign` or the
switch controller had its past spend counted on its new account. #925
extends the op with optional fields only, no new op: `days_series`, one
entry per UTC day and account, the account being the one signed in when
the request was made, from a per-login `account_log` the login's own
agentd appends when its identity read sees a change (a fingerprint
label and a time, never a token), and `unknown` for a time the log does
not cover; each day carries cache use (cache_hit, cache writes split
into 5-minute, 1-hour and unsplit, cold requests and their equivalent)
for the direct and broker paths apart; `concurrency`, the UTC hours the
login made a request in and its peak requests in one minute.
`fabric-ctl <login|all> tokens --by day|account` renders them; the
default table is unchanged but for a total line. A field an older
agentd does not send reads `unknown` in the table and in `--json`,
never 0, and each total says "N of M answered". The window is read by
a rescan of the transcripts, no persisted rollup: 0.5 s for 7 days and
3.5 s for 30 on a real account, inside the op's 60 s budget. Built by
python-dev in #925 (j224); recorded by fabric-coordinator, jobs j1607
and j1621.

### Amendment 2026-12-28 — job-state answers only what a token holder already sees; clone is a row with its four statuses

What changed: the `clone` action, built in #420, gains its §2 row, which says what `control/clone.py` does and what bootstrap relies on of it (review F4 of #420; bootstrap.py's "relied on" list names `control/clone.py` since 2f01bbfcb). The row lists the four statuses `clone.py` returns: `cloned`, `present`, `failed`, and `refused` for a bad argument or an id the registry holds no remote for. An id a project was renamed from (`renamed_from`) is read as the project it became, through `workingcopy.canonical_project`, and cloned under the current id, the only one anything emits. Rules 3 and 12 still name neither its one argument nor its budget; that stays open. `job-state` now answers `closed` for a job that is done or dropped, and `absent` to an asker that is not its request's sender, whether the job exists or not (review F8 and F9 of #527, F3 of #957; the owner chose to narrow the answer, 2026-12-28; code by python-dev-03, e56e98ed3).

Why: rule 4 admits a public op only when its answer is nothing a relay-token holder could not already obtain. The 2026-11-09 reasons did not hold. The done-from-dropped reason said the REPLY that closes a request's job is on the channel, but a drop needs only an earlier answer to the request (`needs.py`, `settle.py`) and `done` needs none. The existence reason said `jobs` shows every id below its highest as used, but `jobs` lists open ids only (j10 done, j9 open: `job-state j10` was refused, `j11` `absent`). So the answer was narrowed instead of the test: `closed` tells a blocker what it needs (done and dropped both clear a `job:` blocker, `jobsparts/blockers.py`), and `absent` for every job that is not the asker's tells nothing. `blockers.py` still reads `done` and `dropped` from a peer whose control agent is not upgraded.

### Amendment 2026-12-29 — The tokens read splits its counts at the caller's price tiers

`fabric-ctl tokens --usd` (#935) prices each model's counts at API list
prices from `routing/model-prices.json`, in ctl, so a price change needs
no upgrade of every account. A model priced by prompt size needs its
counts split at the price table's thresholds, which only the op can do
from the transcripts. The op therefore takes a second argument,
`args.tiers`, `{model: [prompt-size thresholds]}`, which ctl sends only
on a `--usd` run; the op only splits and never prices. Rule 3's closed
argument list names it with the bounds `ops/usage.py` `clean_tiers`
holds: at most 64 models, 1 to 8 thresholds each, strictly ascending,
positive and finite. Anything else is dropped, never guessed at, and the
model is answered unsplit, which ctl then reports unpriced. The §2
`tokens` row names what comes back: each day's counts for a model that
was sent thresholds carry `tiers`, one bucket per price tier, ascending,
one more than the thresholds, each request in the tier its whole prompt
(input, cache write and cache read) falls in, a prompt equal to a
threshold in that threshold's tier, with the bucket's requests, input,
output, cache read and the three cache-write counts (`ops/usage.py`
`Series._finish`). Asked by the
review of #935 (findings F3 and F9); built by python-dev in #935 (j226);
recorded by fabric-coordinator, job j1635.
