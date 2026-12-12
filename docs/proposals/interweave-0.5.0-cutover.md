# InterWeave 0.4.0 to 0.5.0: the fleet's cutover

**Status 2026-12-12.** A plan for the owner's review, drafted for fabric-coordinator on
architect-cto-01's REQUEST 01a26b07-1d49-73d3-a0ce-cd548d52b5da. It decides nothing: `current` in
`runtime/interweave/release.json` does not move, and no account is touched, before the owner's
words in §11 and the records in §12. v0.5.0 is not tagged, so nothing can be pinned today.

Read against agent-fabric origin/main 25b1e255c and InterWeave origin/main bdb6095d0
(`packaging/claude-plugin/INSTALL.md` and, beside it,
`evidence/2026-12-10-v0.4.0-across-the-stage-22-break.md`; `architecture/contracts/LOCAL-IPC.md`
and `ENDPOINTS.md`; `apps/transportctl/README.md`; `apps/human-cli/README.md`;
`packaging/linux/README.md`) and the draft v0.5.0 notes. A claim about
the code names its file and function. "Own account" marks what was observed on `user` at
develop-qzapp only and still needs the fleet read-back named beside it.

## 1. What the tree says, where it differs from the request

1. **32 placed logins, not 33, and no throwaway is placed.** `runtime/hosts/registry.json`
   places 30 on develop-qzapp and 2 on fabric-h2 (`edge-hosting`, `operator-fabric-h2`);
   `runtime/interweave/roster.json` has the same 32 rows. `fabric-probe-h2` was retired on
   2026-12-05 (ADR-069). `fabric-probe` exists as a login on develop-qzapp with a lineage entry
   and has no placement and no roster row. The rehearsal therefore begins with provisioning
   (§6, D2).
2. **One profile, three endpoints, in every account.** `tools/fabric/gzcoord/carrier/roster.py`
   `render_config` writes one profile, `gzcoord`, with the entries `gzcoord` (automated-client,
   the default), `fabric-control` (human-client) and `claude` (claude-channel). There is no
   `claude` profile and no `interweave-human` profile. Four programs open it: the daemon
   (`interweave-daemon@gzcoord`), the carrier (`interweave-client@gzcoord`, which runs
   `gzcoord-carrier run`), agentd's supervised child `interweave-human --profile gzcoord listen
   --json --input --consume --endpoint fabric-control` (`carrier/control_link.py` `LISTEN_ARGS`),
   and each session's bridge (managed `pluginConfigs`: `profile` the roster's, `endpoint` `claude`;
   `runtime/claude-code/managed/managed-settings.template.json`).
3. **`adopt` for one endpoint, `init` for two.** Own account:
   `~/.local/state/interweave/profiles/gzcoord/identity-keys/` holds `fabric-control.key` alone,
   and there is no endpoint overlay file. So `fabric-control` is `transportctl endpoint adopt`,
   `gzcoord` and `claude` are `endpoint init`, all three `--profile gzcoord`. `adopt` removes the
   old key file, so that file belongs to the rollback copy.
4. **IPC major 3 is more than `IPC_VERSION`.** A major-3 hello takes the derived id; an alias is
   `InvalidArgument` (LOCAL-IPC.md, Handshake). Touched: `carrier/ipc.py` `IPC_VERSION` and
   `Session.open`, `carrier/main.py` `cmd_run` (claims `r.endpoint`), `carrier/engine.py`
   `send_due` and the receipt send (destination `self.roster.endpoint`), the doorbell
   (`roster.CLAUDE_ENDPOINT`), and `control_link.py` (`f"{peer}/{ENDPOINT}"`, and the
   `local_endpoint` test). Of the fabric's own code only `ipc.py` opens a socket, the data one;
   nothing of it opens the admin socket (ADR-064 rule 5). `engine.py` never compares
   `source_endpoint`.
5. **Which peer ids are needed.** `direct.send` may omit `endpoint` and then reaches the remote
   default (`send-params` 2.0.0), which the render fixes to `gzcoord`. So the data plane needs no
   peer's endpoint id. The doorbell and the control link do: each peer's `claude` and
   `fabric-control` ids. That is what the roster has to carry.
6. **The relay cannot carry messages.** Since W15-A (#723) no transport of the fabric sends
   GZCoord by the relay (`docs/proposals/gzcoord-interweave-only-cutover.md` §1). The relay unit
   is still up, and `control_carrier: "dual"` is still code (`control/carrier_cfg.py`), for
   control only, on develop-qzapp only: fabric-h2 has never reached the relay.
7. **Control over InterWeave goes dark when `current` reaches an account, before any install.**
   agentd checks `interweave-human`'s SHA-256 against `current` before every spawn
   (`control_link.py` `Child`, `carrier/pin.py` `verify_program`), and `upgrade fabric` restarts
   agentd. From that upgrade until the account runs 0.5.0, only hostexec reaches it:
   `interweave-stop`, `-install` and `-start` go there by themselves
   (`control_link.CARRIER_ACTION_OPS`), every other action as `--via hostexec`, one login per
   call (`control/breakglass.py`), and the carrier's own read falls back to it (`control/ctl.py`).
   fabric-h2 is reached by ssh on the LAN.
8. **`interweave-install` cannot cross as it is.** It restarts the units that ran and puts the old
   programs back when the check fails (`control/carrier_install.py`, THE SEQUENCE 7 to 9); a 0.5.0
   daemon on the 0.4.0 file fails that check. The sequence that works is stop, install, mint and
   adopt, render, start.
9. **New code runs at the next `upgrade fabric`, on 0.4.0 daemons.** `control/upgrade.py`
   `upgrade_fabric` calls `rerender_roster` every time and restarts the client when
   `CARRIER_CODE` changed. A renderer that wrote `key:` entries, or a client that said major 3,
   would take the fleet down at its own distribution. Every work item is therefore keyed on the
   release an account has installed, and changes nothing at 0.4.0.
10. **Today's roster reader refuses an unknown row field** (`roster.py` `valid_rows`, "the row has
    other fields"). A roster with endpoint ids merged before the new reader runs everywhere refuses
    every row.
11. **The channel plugin moves per host, not per account.** The marketplace is root-owned and one
    link per host (`tools/fabric/managed_settings.py`, THE LAYOUT); `fabric-managed install`
    reads `current` from the snapshot of a main commit. Once `current` moves on main,
    `fabric-managed check` reads `drifted` on both hosts until root installs, and provisioning
    and `upgrade claude` refuse meanwhile.
12. **A queued message survives the break.** `engine.py` `send_due` marks a refused send
    `blocked` and still schedules its retry; only the operator abandons one (ADR-064 rules 6 to
    10). To be measured in the rehearsal (R3), with the code InterWeave answers (Q5).

## 2. The design

**The window is one stop of messaging, with control by hostexec.** No relay: it carries no
message, does not reach fabric-h2, and bringing `dual` back costs two more distributions around
the window for reads only (D3). The fleet is held (`fabric-ctl all hold`), sessions end their
turn and stay idle, each sender's outbox keeps what it could not deliver, and every account is
taken across in one window, fabric-h2 first.

**Code first, inert.** The carrier, the control link, the renderer and the roster reader learn
both releases and choose by the release the account has installed (the install marker and the
programs' `--version`, as the `interweave` read reports them), never by the pin. At 0.4.0 they
behave as today, byte for byte; that is each item's acceptance.

**Endpoint ids: minted in the account, recorded there, carried by the roster.** Each account
keeps `interweave-endpoints.json` in its fabric state directory: alias to id, written from
`transportctl endpoint init|adopt --json`. The render reads it. A roster row gains an optional
`endpoints` object (`gzcoord`, `fabric-control`, `claude`), signed as `host` is: inside
`canonical_row` when present, so by the coordinator's countersignature; `login_signature` covers
`identity_show`, which does not change, since no PeerId changes (D4). The top-level `endpoint`
stays the default's alias.

**Variant A, keys before the window (preferred; needs Q1 and Q2).** A signed action runs the
0.5.0 `transportctl` from a verified, unpacked archive while 0.4.0 keeps running: it mints
`gzcoord` and `claude` and reads the id `adopt` will give `fabric-control`. The roster with all
96 ids merges and is distributed days before the window. In the window nothing is committed
except the pin, and control and doorbells return with each account's start.

**Variant B, keys in the window (if Q1 or Q2 is no).** Same code without `interweave-prepare`.
Ids exist after each account's start; the data plane returns then. The coordinator collects the
ids by the carrier's read over hostexec, the roster PR is opened, reviewed and armed inside the
window, and control over InterWeave and doorbells return after its distribution (32 calls
`--via hostexec`). About an hour longer, with a review mid-outage.

## 3. Work items

Owners per `policies/authority.json`: python-dev for `tools/`, `tests/`, `bin/` and
`runtime/interweave/` outside the never-list; fabric-coordinator for `roster.json`,
`release.json`, `managed_settings.py`, `docs/`. python-dev merges its own PRs. W1 to W3 only
work together and are one PR; W4, W5, W6 and W10 may each be another login's.

| # | owner | change | acceptance |
|---|---|---|---|
| W1 | python-dev | `carrier/ipc.py`, `main.py`, `engine.py`: major 3 with the id from the endpoint record; data sends omit `endpoint`; the doorbell uses the peer row's `endpoints.claude`, and is not rung without one. First hello on the installed daemon's major; a `close{VersionIncompatible}` naming the other major is followed once (a daemon still on its old binary). | Against 0.4.0 the frames are today's (golden test). `tests/test_gzcoord_carrier_process.py` gains a major-3 daemon from InterWeave `fixtures/ipc-v3`. |
| W2 | python-dev | The endpoint record and its `ensure` step (adopt where `identity-keys/<alias>.key` exists, else init; idempotent on the record), called by `carrier_install.py` `_start` before `_render`; `roster.py` `render_config` writes `{ key: <id>.key, alias: … }` for an installed 0.5.0 and `{ id: … }` for 0.4.0, and refuses when the record lacks an alias. | At 0.4.0 the render equals the file on all 32 accounts (G1). Never both shapes in one file. |
| W3 | python-dev | `control_link.py`: sends to `<peer>/<id>` from the row's `endpoints.fabric-control`; a peer without one is "not sent", said; `local_endpoint` is the own id or alias; the spawn check also refuses while an installed 0.5.0 has no `fabric-control` in the record, so the child never opens the store before the adopt. `tests/fake_interweave_human.py`. | At 0.4.0 the argv and lines are today's. |
| W4 | python-dev | `carrier_install.py` `_install`: an install that crosses the 0.5.0 break, either way, refuses while a unit of the profile runs or a process holds the store's lock; upward it first copies `human/`, `human-store.key`, `identity-keys/` and `config.yaml` to `<state>/interweave-rollback/0.4.0/` (0700) and fails with nothing installed if the copy fails; downward it puts that copy back. Reply `store`: `copied`, `restored`, `none`. The `interweave` read gains `endpoints` and `store_copy`. | Rehearsal R5, R6. |
| W5 | python-dev | Roster reader: optional `endpoints` in `ROW_KEYS`, `canonical_row`, `valid_rows` (grammar, the three aliases, no id twice), `runtime/interweave/roster.schema.json`; `admit.py` `make_row` includes them on 0.5.0; `gzcoord-carrier roster-endpoints <collected.json>` re-countersigns in the coordinator's account. | Every row on main verifies unchanged. Distributed to 32/32 before W8 merges (fact 10). |
| W6 | python-dev | Variant A: `interweave-prepare`, a signed action with no argument. `release.json` gains `next`; the action fetches and verifies `next` as `fetch_and_unpack` does, runs its `transportctl` through W2's `ensure` for `gzcoord` and `claude`, reads `fabric-control`'s id (Q2), replies the ids, installs nothing. | Q1, Q2 answered; R1. |
| W7 | fabric-coordinator | Pin entry: `releases["0.5.0"]` with `program_sha256`, `channel_bridge_sha256`, `minisig`; `next: "0.5.0"`; `current` unchanged. Four-way digest check, unit templates diffed, plugin and marketplace names read. | Needs the tag. `fabric-ctl all interweave`: `pinned` still true. |
| W8 | fabric-coordinator | `roster.json`: `endpoints` on every row, re-countersigned. A: before the window. B: inside it. | `fabric-ctl all ping` 32/32 after its distribution. |
| W9 | fabric-coordinator | The flip: `current: "0.5.0"`, `next` removed, with §12's amendments. Reviewed and green beforehand; armed in the window on the owner's word. | A non-root `managed_settings.py install --sha <its head>` under `AGENT_FABRIC_MANAGED_PREFIX` places the 0.5.0 marketplace. |
| W10 | python-dev | `tests/live_interweave_two_accounts.py`, `tests/live_control_dual.py` and `tests/live_interweave_rehearsal.py` for both releases; `tests/live_interweave_cutover.py`, the window's loop: one login at a time, stop, install, start, judging the reply's status column, never a word of its reason. | Used in §6. |
| W11 | python-dev | After D7: remove the major-2 and `id:` paths and `next`; prune the copies. | The point of no return (§8). |

`tools/fabric/managed_settings.py` needs no change as far as read: the template's `endpoint`
stays the alias `claude`, which the bridge resolves from `config.yaml` (INSTALL.md), and the
marketplace follows `current`. W9's dry install is the check.

## 4. Order and gates

| gate | holds when | read-back |
|---|---|---|
| G1 code is inert | W1 to W5 merged and distributed, in the steps below | Each upgrade row: `upgraded`, `carrier: restarted`, no `roster:` note (the render equals the file). `fabric-ctl all interweave`: 0.4.0, pinned, channel ok. `fabric-ctl all ping`: 32/32 by InterWeave. |
| G2 pin entry | W7 merged and distributed, `current` 0.4.0 | `fabric-ctl all interweave`: pinned on 32/32. |
| G3 rehearsal | §6 passed, record filed | `docs/live-checks/<date>-interweave-0.5.0-rehearsal.md`, with each step's seconds. |
| G4 keys and roster (A) | `interweave-prepare` on 32, W8 merged and distributed | `fabric-ctl all interweave --json`: three ids per account, equal to the roster's. `fabric-ctl all ping`: 32/32 by InterWeave. |
| G5 T-60 min | everything below | `fabric-host develop-qzapp check`, `fabric-host fabric-h2 check`. `fabric-host <host> run -- uptime`: no suite or build, load under 10 (installs failed at 20 and passed at 7). `fabric-ctl all disk`. `fabric-managed check` in force on both hosts. `fabric-pr arm --dry-run` on W9: green, reviewed, waiting for the word. No other distribution open. Owner present for root; architect-cto on call. |

W5 before W8 and W1 to W4 before W9 are hard: either order reversed takes the fleet down
(facts 9, 10). W7 has no such order: today's readers take an unknown top-level key
(`carrier_install.py` `pin_problem` judges `version`, `current` and each release;
`managed_settings.py` `channel_pin` reads `current`'s build), but every release under `releases`
is judged, so the 0.5.0 entry lands whole. Between W9's merge and the window's end no `upgrade
fabric` runs but the plan's.

**The inert code is itself a distribution to 32 working accounts** (fact 9), and a render that
differs is put back only when the restart fails, not when the check after it does
(`carrier_install.py` `_rerender_running`). So W1 to W5 go out in steps: R0 on the two probes
from the branch before it merges (D5); after the merge `fabric-ctl <login> upgrade fabric` to the
probes, then to two working accounts, then `all`.

## 5. Preconditions outside the tree

The v0.5.0 tag and its release run; Q1 to Q8 answered (§10); D1 to D7 (§11).

## 6. Rehearsal, on accounts that can be lost

Accounts: `fabric-probe` on develop-qzapp, given placement and a roster row (already owed), and a
throwaway re-provisioned on fabric-h2 as `fabric-probe-h2` was (`new_agent.py <login> python-dev
--no-claude-account --host fabric-h2`, `docs/live-checks/2026-11-29-two-host-read-back-data.md`).
Both are provisioned on 0.4.0 before W1 to W5 merge, and run R0 from that branch first (§4).
For R1 onwards their checkouts are switched to a pushed branch that is main plus one commit,
`current: "0.5.0"`, so every check in their agentd and `fabric-op` reads the pin the fleet will
(D5). All steps are fabric-coordinator's, through `fabric-ctl <login> …` and `fabric-host <host>
run --as <login>`.

| # | step | passes when |
|---|---|---|
| R0 | Baseline on 0.4.0, on the W1 to W5 branch and again on main after its merge: one INFO each way between the two hosts, a control ping to each. | Receipts both ways; `config.yaml` unchanged by the new renderer. |
| R1 | A: `interweave-prepare` on both, 0.4.0 running. | Ids replied; the 0.4.0 units never restarted; channel ok. |
| R2 | Cross the develop-qzapp probe alone: stop, install, start. | `store: copied`; units active on 0.5.0; `adopt`'s id is R1's. |
| R3 | Across the break: send each way between the 0.5.0 probe and the 0.4.0 probe. | Neither arrives; each stays in its sender's outbox; the code is recorded. |
| R4 | Cross the fabric-h2 probe. | R3's two messages arrive once each. New messages each way, one past 48 KiB. |
| R5 | Control and bridge on 0.5.0: W10's `live_control_dual.py` both ways; the archive's `claude-channel --profile gzcoord --endpoint claude` driven over stdio as InterWeave's evidence drove it; a doorbell from the other probe. | Replies both ways; `endpoint_lease_state` `held`; the doorbell is delivered. |
| R6 | Rollback: branch pin back to 0.4.0, stop, install, start on one probe; then forward again. | `store: restored`; exchange and control with a working 0.4.0 account; the second `adopt` gives the same id. |
| R7 | The straggler: §9's procedure on a probe left behind with a message queued for it. | The message arrives once. |

Not rehearsed: Claude Code loading the 0.5.0 plugin from the managed marketplace, which follows
main's `current` per host (fact 11), and the fleet-wide flip distribution. fabric-h2 goes first
in the window for both (step 5), and Q6 asks InterWeave to run the bridge cases on the tagged
archive.

## 7. The window

Actors: **C** fabric-coordinator's session (`user`), **O** the owner. Auto mode has refused
`--via hostexec` and `fabric-host … run --as` from a session before; where it does, C hands O
`! <W10's script> <phase>` and says which part it could not run. Minutes are estimates: the
0.4.0 rollout's serial stop, install and start over 28 accounts took 18 minutes (2026-11-26); the
plan allows 2.5 minutes an account. G3's record replaces them.

| T+min | who | step | read-back |
|---|---|---|---|
| -1 day | C | INFO to all: the window, "end your turn, push, expect a restart". | |
| -60 | C, O | G5. | as G5 |
| 0 | C | DECISION, then `fabric-ctl all hold --reason "InterWeave 0.5.0" --decision <id>`. | 32 `held`. `fabric-ctl all states`: every session idle (up to 30 min). |
| 30 | O, C | The word; C arms W9. Merge commit F. | `git ls-remote origin refs/heads/main` is F. |
| 35 | C | `fabric-ctl all upgrade fabric`: the last op 0.4.0 carries. | 32 `upgraded` to F. `fabric-ctl all interweave`: 0.4.0, pinned false. Control over InterWeave is now off (fact 7); the deaf alarm will say so once. |
| 40 | O | fabric-h2: fetch the asset as the operator, `sudo fabric-managed install --sha F … --plugin-archive <asset>` (`runtime/hosts/README.md`). | `fabric-managed check`: in force. |
| 45 | C | fabric-h2, each login: `fabric-ctl <login> interweave-stop`, `interweave-install`, `interweave-start`. | Each reply: `stopped`; `installed`, `store: copied`; `started`. |
| 55 | C | develop-qzapp, `user` first: the same three. Then `fabric-ctl edge-hosting ping`, one INFO to `operator-fabric-h2`, and `fabric-ctl edge-hosting harness-restart`. | Ping answered by InterWeave; the receipt returned (both directions, both hosts); the resumed session's bridge holds its lease (its `status` tool, or `transportctl --profile gzcoord endpoints list` as that login). |
| 65 | C, O | **Go or roll back** (§8). | |
| 65 | O | develop-qzapp: the root install, as at 40. | in force |
| 70 | C | The other 29, serial, W10's loop. A refused start for `TIME_WAIT` is retried after the rest. | `fabric-ctl all interweave`: 0.5.0, pinned, channel ok, 32/32. `fabric-ctl all ping`: 32/32 by InterWeave. |
| 145 | C | B only: collect ids, W8, review, the word, 32 upgrades `--via hostexec`; then the pings and edge-hosting's `harness-restart` that A ran at 55 and 70. | as G4 |
| 150 | C | `fabric-ctl all harness-restart`, one at a time. | `restarted` for each idle session; `refused` is expected for an account with no session or a stopped unit; own `skipped`. |
| 180 | C | `fabric-ctl all unhold`; DECISION lifting the hold, "arm your watch again". C relaunches itself last. | 32 `released`. Next day: the operator's `control-arrivals.jsonl` by op and carrier. |

**Variant B differs before T+145.** No peer's ids are in the roster, so nothing rides the
control link: `ping`, `states` and `presence` do not answer, and `harness-restart`, which reads
them, cannot run; `fabric-op` admits actions and the carrier's read only. At 55 and 70 the
read-backs are then `fabric-ctl all interweave` alone (it falls back to hostexec), and the
decision at 65 rests on the receipt of C's INFO to a fabric-h2 login and on the bridge driven
over stdio as in R5, through `fabric-host fabric-h2 run --as edge-hosting`.

## 8. Rollback, and the point of no return

What a rollback restores, per account: the 0.4.0 programs (the installer, from the pin), the
human store, `human-store.key`, `identity-keys/fabric-control.key` and `config.yaml` (W4's copy).
`endpoint-keys/` stays and is unused by 0.4.0 (Q7). The fabric's own record, journal and
outboxes are not InterWeave's and are untouched. The store's one-way migration discards pending
outbound and unread proposals; the fleet has none by construction (`pending: false`,
`--consume`), and an unread control request is past its 30 s ttl.

| reached | way back |
|---|---|
| Before T+30 | Nothing changed. Unhold. |
| F merged, no install | Revert F by PR on the owner's word; 32 times `fabric-ctl <login> upgrade fabric --via hostexec`; root reinstall on a host already moved. About 40 min, estimated. |
| Some accounts on 0.5.0 (the decision at T+65) | The revert as above, then per crossed account stop, install (`store: restored`), start; root reinstall on both hosts; harness-restart. Mixed versions exchange nothing, so the whole fleet returns, never a part. |
| After the unhold | The same, as a second window of the same length. It loses nothing of the fabric's record. No account is provisioned or moved to another host before D7: such an account has no copy, and on a rollback would start 0.4.0 on a fresh store and a fresh `fabric-control` key, as a new account did. |
| **After D7** | **None.** The copies are pruned and W11 removes the code that speaks to 0.4.0. D7 is asked no sooner than seven days after the window. |

Roll back at T+65 when, on fabric-h2 or on `user`: a daemon does not start on the rendered file,
`store` is not `copied`, the control ping is not answered by InterWeave, the INFO's receipt does
not return, or a resumed session's bridge does not take its lease. One account failing for a
cause of its own (a port, a missing key) is a straggler, not a rollback.

## 9. Sessions, and an account that missed the window

- **Who restarts what.** A bridge refused at start is never retried and a running 0.4.0 bridge
  never takes a lease from a 0.5.0 daemon (INSTALL.md), so every session is started anew after
  its account's start. C restarts every harness-unit session with `fabric-ctl all
  harness-restart` (idle sessions only, resumed by the one-shot marker,
  `control/harness_restart.py`), fabric-h2's included. C relaunches its own session last. A
  session outside a harness unit is relaunched by the person at its terminal.
- **An account that missed it** shows 0.4.0, `pinned` false, in `fabric-ctl all interweave`. Its
  peers' outboxes hold its messages. Any time later, by C: `fabric-ctl <login> upgrade fabric
  --via hostexec` when its checkout is behind F; `interweave-stop`, `interweave-install`,
  `interweave-start`; `fabric-ctl <login> interweave`; `harness-restart`; `unhold --via hostexec`
  if still held. If its row has no `endpoints` (it missed `interweave-prepare`, or variant B),
  its ids go through W5's `roster-endpoints`, a roster PR and one `fabric-ctl all upgrade
  fabric`; until then it sends and receives messages, with no doorbell and control by hostexec
  only. A peer's `config.yaml` holds PeerIds alone, so no peer is re-rendered for it.
- **A new account after the window** mints its three endpoints in `roster-row` (W5).

## 10. Open questions for InterWeave (architect-cto)

- **Q1.** Is `transportctl endpoint init --profile gzcoord --alias <label>` of the 0.5.0
  archive, run from an unpacked tree while the account's 0.4.0 daemon and clients run on that
  profile, supported and without effect on them? Beside a `config.yaml` that does not load, does
  a second run under the same alias mint a second key?
- **Q2.** Can the id `endpoint adopt` will derive from `identity-keys/fabric-control.key` be
  printed without adopting: a dry run, or `adopt` on a copy of the state directory under
  another `XDG_STATE_HOME`, giving the same id?
- **Q3.** If Q2 is no: may `fabric-control` be minted with `endpoint init` instead, the old key
  file left in place, and does `interweave-human` 0.5.0 then run on the migrated store?
- **Q4.** `interweave-human` 0.5.0: does `listen --json --input --consume --endpoint
  fabric-control` lease `config.yaml`'s only human endpoint by its alias? How does an `--input`
  line name a remote endpoint (`<peer>/<EndpointId>`)? Do `local_endpoint` and the author fields
  print the id? When does the store migrate: at the first open, with no daemon running?
- **Q5.** What code does `direct.send` answer on each side of a 0.4.0 and 0.5.0 pair, and does a
  retry under the same `message_id` after the peer's upgrade arrive once?
- **Q6.** Will the bridge cases be run on the tagged archive before the fabric pins it: the
  alias `claude` on a profile that holds two other endpoints, and B3's unrun end? Are the
  plugin's name, marketplace, options and bridge path unchanged?
- **Q7.** Does 0.4.0 ignore an `endpoint-keys/` directory, and 0.5.0 a restored
  `identity-keys/`? Does 0.5.0 change anything else one-way under the profile's state
  (`profile-format.json`, an overlay) that a rollback copy must hold?
- **Q8.** Is the entry `{ key: <id>.key, alias: gzcoord, enabled: true, advertise: false,
  allowed_client_kinds: [automated-client] }` complete under `schema_version: 2`, and do three
  endpoints with no authored sets all inherit the static allowlist as before?

## 11. Decisions for the owner

- **D1.** The window: one stop of messaging of about three hours for all 32 logins, and its date.
- **D2.** The rehearsal accounts: `fabric-probe` on develop-qzapp gets placement and a roster
  row and may be lost; a throwaway is provisioned again on fabric-h2 and retired after.
- **D3.** Control in the window by hostexec, with `control_carrier` left on InterWeave alone.
  The alternative is `dual` before and after, for develop-qzapp only. Recommended: hostexec.
- **D4.** Endpoint ids in a roster row are covered by the coordinator's countersignature, as
  `endpoint`, `port` and `host` are, with no new login signature.
- **D5.** The two rehearsal accounts run, agentd included, from a pushed branch that is not main.
- **D6.** The arming words: W7, W8 and W9 are each one commit, under the arming minimum, as a
  revert would be. On the day: W9's word, the two root installs, and go or roll back at T+65.
  fabric-h2 goes first.
- **D7.** The point of no return: pruning the copies and merging W11, on a word given no sooner
  than seven days after the window.

## 12. Records to amend (fabric-coordinator writes, the owner accepts)

ADR-064: rule 2 (the row's `endpoints`), rules 5, 12 and 15 (endpoints by key, ids on the wire),
rule 14 (the install's copy, `interweave-prepare`). ADR-029: the new op and its budget. ADR-069:
the rehearsal accounts and the pinned release's row. `runtime/interweave/README.md`.
