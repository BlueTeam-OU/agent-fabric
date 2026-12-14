# InterWeave 0.4.0 to 0.5.0: the fleet's cutover

**Status 2026-12-14.** A plan for the owner's review, drafted for fabric-coordinator on
architect-cto-01's REQUEST 01a26b07-1d49-73d3-a0ce-cd548d52b5da. It decides nothing: `current` in
`runtime/interweave/release.json` does not move, and no account is touched, before the owner's
words in §11 and the records in §12. v0.5.0 is tagged and its release published (2026-12-13
06:19Z), and W7 is written (j1301, verified four ways on 2026-12-14; not merged). InterWeave's side answered §10's eight questions (architect-cto-01,
REPLY 01a26b6a-00b4-7fa1-ac5a-2c7557c889c6, read from the code at bdb6095d0 and tag v0.4.0, not
run) and ran the bridge cases on the published archive (INFO 01a26e25-6384-7073-a138-e15c5c6e1f4e;
the evidence is on InterWeave's main since #901 merged at 513332bca on 2026-12-13, INFO
01a2718f-1b6a-727b-a053-772052524803). Variant A stays the recommendation (D8); what the answers
changed is folded into §1 to §9.

Read against agent-fabric origin/main 25b1e255c (the carrier and control-link code is unchanged
at f42ece4b9) and InterWeave origin/main bdb6095d0
(`packaging/claude-plugin/INSTALL.md` and, beside it,
`evidence/2026-12-10-v0.4.0-across-the-stage-22-break.md`; `architecture/contracts/LOCAL-IPC.md`
and `ENDPOINTS.md`; `apps/transportctl/README.md`; `apps/human-cli/README.md`;
`packaging/linux/README.md`) and the draft v0.5.0 notes. A claim about
the code names its file and function. "Own account" marks what was observed on `user` at
develop-qzapp only and still needs the fleet read-back named beside it.

## 1. What the tree says, where it differs from the request

1. **32 placed logins, not 33, and no throwaway is placed.** blueteam-fabric's `runtime/hosts/registry.json`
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
   old key file, so that file belongs to the rollback copy, and `adopt` never runs on an
   account's real state before the window: a 0.4.0 human client that finds the file gone mints
   a new key under the label at its next start (v0.4.0 `crates/human/app-core/src/profile.rs`).
   `init` takes no lock, opens no socket and never writes `config.yaml`; a second complete run
   under the same alias mints a second key with another id (Q1).
4. **IPC major 3 is more than `IPC_VERSION`.** A major-3 hello takes the derived id; an alias is
   `InvalidArgument` (LOCAL-IPC.md, Handshake). Touched: `carrier/ipc.py` `IPC_VERSION` and
   `Session.open`, `carrier/main.py` `cmd_run` (claims `r.endpoint`), `carrier/engine.py`
   `send_due` and the receipt send (destination `self.roster.endpoint`), the doorbell
   (`roster.CLAUDE_ENDPOINT`), and `control_link.py` (`f"{peer}/{ENDPOINT}"`, and the
   `local_endpoint` test). Of the fabric's own code only `ipc.py` opens a socket, the data one;
   nothing of it opens the admin socket (ADR-064 rule 5). `engine.py` never compares
   `source_endpoint`. A 0.5.0 daemon answers a major-2 hello `close{VersionIncompatible,
   supported: [3.0]}`, a 0.4.0 daemon a major-3 hello with `[2.13]` (Q5).
5. **Which peer ids are needed.** `direct.send` may omit `endpoint` and then reaches the remote
   default (`send-params` 2.0.0; 3.0.0 at v0.5.0, the member still optional), which the render fixes to `gzcoord`. So the data plane needs no
   peer's endpoint id. The doorbell and the control link do: each peer's `claude` and
   `fabric-control` ids. That is what the roster has to carry. `interweave-human` 0.5.0 names a
   remote on an `--input` line as `<peer>/<EndpointId>` and answers a label there
   `input-refused`; on output `local_endpoint`, `route_label` and `conversation` carry derived
   ids and no alias is printed anywhere, so a compare against `"fabric-control"` never matches
   (Q4, `apps/human-cli/src/cli.rs`).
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
    10). Across the break `direct.send` answers `ProtocolUnsupported` on both sides, on a
    connection that stays open; the receiver sees no frame and logs nothing, and the transport
    neither retries nor backs off. A retry under the same `message_id` after the peer's upgrade
    arrives once: dedup is the receiver's alone, and the first attempt never reached it (Q5,
    pinned in InterWeave only against a raw 2.0.0 peer). R3 and R4 are the first run against a
    real 0.4.0.
13. **`endpoint-overlay.json` is one-way too.** `init --alias` rewrites it onto the id when it
    holds `enabled.<alias>` or `default: <alias>`, and a 0.4.0 daemon refuses the rewritten file
    at its next start; a 0.5.0 daemon rewrites it when its start normalises anything, and writes
    an endpoint's own inbound and outbound sets into it on `admin.trust.seed`, which a human
    client's trust read or act asks. After a seed `fabric-control` no longer follows the static
    allowlist, so a peer added to the roster later is not admitted there. Own account: no such
    file. Nothing of the fabric seeds today (Q1, Q7, Q8).
14. **The human store migrates at the first verb that opens it, and loses its conversations.**
    Schema 13 to 18, in one transaction, daemon or not; it needs `config.yaml` to load in the new
    shape and rebinds every row to the first human identity's id as the config names it, reading
    no key file. So the order is adopt, render, spawn. It discards pending outbound, unread card
    proposals and every direct conversation whose remote is not bound by a contact route holding
    a key; the fleet holds no cards, so that is every direct conversation in the store, unread
    and kept rows alike (Q4, `crates/human/store/src/schema.rs`).
15. **One unconverted entry stops the whole account, the bridge included.** InterWeave's run on
    the published archive (#901, `packaging/claude-plugin/evidence/2026-12-13-v0.5.0-bridge-three-endpoints-and-b3.md`): with three `key:` entries the bridge's `--endpoint claude`
    holds its lease by alias; with one entry left in the `id:` form the 0.5.0 daemon exits 1
    naming it, and the bridge is refused (`endpoint_alias`), does not retry and does not name the
    entry. A 0.5.0 bridge started with the `claude` id against a 0.4.0 daemon retries to a 30 s
    ceiling and takes its lease after the swap without a restart, but never re-reads the file, so
    it shows no alias until restarted. Not run there: Claude Code itself, the units, `install.sh`, the 0.4.0
    bridge, two peers. The same record says `endpoint init` over a `config.yaml` still in the
    `id:` form prints a note on stderr that the alias was not checked against the file, and
    writes the key all the same: W6 sees that line on every account, and it is not a failure.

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

**Variant A, keys before the window (recommended, D8: Q1 yes on a condition, Q2 yes by a copy).** A
signed action runs the 0.5.0 `transportctl` from a verified, unpacked archive while 0.4.0 keeps
running. It first refuses where `endpoint-overlay.json` exists (fact 13); then it mints `gzcoord`
and `claude`, and reads the id `adopt` will give `fabric-control` by running `adopt` on a
throwaway copy of the key under another `XDG_STATE_HOME` (owner-only modes, owned by the running
uid, removed after): the id derives from the key file alone (Q2). The real `adopt` runs only in
the window, after the install (fact 3). The roster with all 96 ids merges and is distributed
days before the window. In the window nothing is committed except the pin, and control and
doorbells return with each account's start.

**Variant B, keys in the window (the fallback, if R1 or R2 fails).** Same code without
`interweave-prepare`.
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
| W1 | python-dev | `carrier/ipc.py`, `main.py`, `engine.py`: major 3 with the id from the endpoint record; data sends omit `endpoint`; on an installed 0.5.0 the doorbell uses the peer row's `endpoints.claude`, and is not rung without one (on 0.4.0 it rings as today). First hello on the installed daemon's major; a `close{VersionIncompatible}` naming the other major is followed once (a daemon still on its old binary). | Against 0.4.0 the frames are today's (golden test). `tests/test_gzcoord_carrier_process.py` gains a major-3 daemon from InterWeave `fixtures/ipc-v3`. |
| W2 | python-dev | The endpoint record (alias to id; for `fabric-control` an id `interweave-prepare` predicted) and its `ensure` step, which decides from the key files on disk, never from the record alone (a key in `endpoint-keys/` the record does not name, left by a crash between init and the record write, is reported and never used): `endpoint-keys/<id>.key` present, nothing to do; else `identity-keys/<alias>.key` present, `adopt`, only on an installed 0.5.0 (on 0.4.0 refused, said), refused when its id differs from the recorded one (the roster already carries it); else, with no id recorded, `init`, the record written from its `--json` line before anything can call init again, since a second complete init mints a second key; an id recorded with neither file is refused, said. Called by `carrier_install.py` `_start` before `_render` only for an installed 0.5.0 (on 0.4.0 `_start` calls no `transportctl endpoint`), and by W6 with the archive's `transportctl` while 0.4.0 runs; the render refuses a `key:` entry whose file is absent (fact 15); `roster.py` `render_config` writes `{ key: <id>.key, alias: … }` for an installed 0.5.0 and `{ id: … }` for 0.4.0, and refuses when the record lacks an alias. | At 0.4.0 the render equals the file on all 32 accounts (G1), and `interweave-start` on 0.4.0 runs no `transportctl endpoint` (test). Never both shapes in one file. |
| W3 | python-dev | `control_link.py`: on an installed 0.5.0, sends to `<peer>/<id>` from the row's `endpoints.fabric-control`, and a peer without one is "not sent", said (on 0.4.0, `<peer>/fabric-control` as today); on 0.5.0 `local_endpoint` is compared with the own id from the record, never the alias (fact 5); the spawn check also refuses, on an installed 0.5.0, while the record names no `fabric-control` id, while `endpoint-keys/<id>.key` for it is absent (adopted, not merely recorded), or while `config.yaml` does not yet carry its `key:` entry, so the child never opens the store before the adopt and the render (fact 14); and, on an installed 0.4.0, while `identity-keys/fabric-control.key` is absent and the record holds an adopted id, so a rollback's 0.4.0 child never mints a new key before W4's restore. The `send` line carries no `"endpoint"` member today; one added must equal the leased id (Q4). `tests/fake_interweave_human.py`. | At 0.4.0 the argv and lines are today's. |
| W4 | python-dev | `carrier_install.py` `_install`: an install that crosses the 0.5.0 break, either way, refuses while a unit of the profile runs or a process holds the store's lock; upward it first copies `human/`, `human-store.key`, `identity-keys/`, `config.yaml` and `endpoint-overlay.json` (or records that there was none) to `<state>/interweave-rollback/0.4.0/` (0700) and fails with nothing installed if the copy fails; downward it puts that copy back, and removes an overlay that was not there, before `install.sh` places a 0.4.0 program, so agentd's next spawn finds the restored key. Reply `store`: `copied`, `restored`, `none`. The `interweave` read gains `endpoints` and `store_copy`. | Rehearsal R2, R6. |
| W5 | python-dev | Roster reader: optional `endpoints` in `ROW_KEYS`, `canonical_row`, `valid_rows` (grammar, the three aliases, no id twice), `runtime/interweave/roster.schema.json`; `admit.py` `make_row` includes them on 0.5.0; `gzcoord-carrier roster-endpoints <collected.json>` re-countersigns in the coordinator's account. | Every row on main verifies unchanged. Distributed to 32/32 before W8 merges (fact 10). |
| W6 | python-dev | Variant A: `interweave-prepare`, a signed action with no argument, reading `release.json`'s `next` (W7 writes it); the action refuses where `endpoint-overlay.json` exists, fetches and verifies `next` as `fetch_and_unpack` does, runs its `transportctl` through W2's `ensure` for `gzcoord` and `claude`, reads `fabric-control`'s id by `adopt` on a throwaway copy and never on the real state (§2), replies the ids, installs nothing. | R1; R2 reads that the real `adopt` gives R1's id. |
| W7 | fabric-coordinator | Pin entry: `releases["0.5.0"]` with `program_sha256`, `channel_bridge_sha256`, `minisig`; `next: "0.5.0"`; `current` unchanged. Four-way digest check, unit templates diffed, plugin and marketplace names read (unchanged since v0.4.0 by Q6). | The tag exists. `fabric-ctl all interweave`: `pinned` still true. |
| W8 | fabric-coordinator | `roster.json`: `endpoints` on every row, re-countersigned. A: before the window. B: inside it. | `fabric-ctl all ping` 32/32 after its distribution. |
| W9 | fabric-coordinator | The flip: `current: "0.5.0"`, `next` removed, with §12's amendments. Reviewed and green beforehand; armed in the window on the owner's word. | InterWeave's bridge evidence (#901) on its main. A non-root `managed_settings.py install --sha <its head>` (and `--operator-sha <operator main>` after step D) under `AGENT_FABRIC_MANAGED_PREFIX` places the 0.5.0 marketplace. |
| W10 | python-dev | `tests/live_interweave_two_accounts.py`, `tests/live_control_dual.py` and `tests/live_interweave_rehearsal.py` for both releases; `tests/live_interweave_cutover.py`, the window's loop: one login at a time, stop, install, start, judging the reply's status column, never a word of its reason. | Used in §6. |
| W11 | python-dev | After D7: remove the major-2 and `id:` paths and the reading of `next`; an op that prunes `interweave-rollback/`, run by fabric-coordinator on 32. | `fabric-ctl all interweave --json`: `store_copy` absent on 32/32. The point of no return (§8). |

`tools/fabric/managed_settings.py` needs no change as far as read: the template's `endpoint`
stays the alias `claude`, which the bridge resolves from `config.yaml` (INSTALL.md), and the
marketplace follows `current`. W9's dry install is the check.

## 4. Order and gates

| gate | holds when | read-back |
|---|---|---|
| G1 code is inert | W1 to W5 merged and distributed, in the steps below | Each upgrade row: `upgraded`, `carrier: restarted`, no `roster:` note (the render equals the file). `fabric-ctl all interweave`: 0.4.0, pinned, channel ok. `fabric-ctl all ping`: 32/32 by InterWeave. |
| G2 pin entry | W7 merged and distributed, `current` 0.4.0 | `fabric-ctl all interweave`: pinned on 32/32. |
| G3 rehearsal | §6 passed, record filed | `docs/live-checks/<date>-interweave-0.5.0-rehearsal.md`, with each step's seconds. |
| G4 keys and roster (A) | `interweave-prepare` on 32 (none refused for an overlay), W8 merged and distributed | `fabric-ctl all interweave --json`: three ids per account, equal to the roster's. `fabric-ctl all ping`: 32/32 by InterWeave. |
| G5 T-60 min | everything below | `fabric-host develop-qzapp check`, `fabric-host fabric-h2 check`. `fabric-host <host> run -- uptime`: no suite or build, load under 10 (installs failed at 20 and passed at 7). `fabric-ctl all disk`. `fabric-managed check` in force on both hosts. `fabric-pr arm --dry-run` on W9: green, reviewed, waiting for the word. No other distribution open. `engine-ref` in force or not, and if in force at the merge commit the window will move it from. Owner present for root; architect-cto on call. |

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
probes, then to two working accounts, then `all`. `upgrade fabric` refuses a checkout that is not
on `main` (`control/upgrade.py`), so a probe is switched back to main (`fabric-host <host> run
--as <probe> -- git -C <its checkout> switch main`) before every upgrade that reaches it. While
the probes are placed, `all` is 34 and the read-backs say 32 working plus 2 probes; D2 unplaces
them after G3, so the window's counts are 32.

## 5. Preconditions outside the tree

The v0.5.0 tag and its release: done, 2026-12-13. Q1 to Q8: answered from code (§10).
InterWeave's bridge evidence on its main before W9: done, #901 merged at 513332bca (2026-12-13). D1 to D8 (§11).

**Step D's engine pin.** Once blueteam-fabric's `engine-ref` is in force (move plan,
precondition 3), `upgrade fabric` moves an account only as far as that pin
(`control/upgrade.py`, `operator_checkout.engine_plan`). While it is in force, every distribution
of this plan (W1 to W5 at G1, W7 at G2, W8 at G4, W9 at T+35, and every rollback row's revert)
moves `engine-ref` to the merge commit first, and its read-back includes the pin. Who commits
`engine-ref`, and on whose word, is still open in ADR-045; once it is settled, D6 names that
commit's word for T+35 and the revert, and "nothing is committed except the pin" (§2) means
`release.json` and, where in force, `engine-ref`. Whether it is
in force is read before G1's first distribution and again at G5. Separately, once step D has
removed `operator/` from the engine, `fabric-managed install` needs `--operator-sha`
(`managed_settings.py` `install`, the split layout); W9's dry install, the root installs at T+40
and T+65 and a rollback's reinstall then name the operator commit.

## 6. Rehearsal, on accounts that can be lost

Accounts: `fabric-probe` on develop-qzapp, given placement and a roster row for the rehearsal, and a
throwaway re-provisioned on fabric-h2 as `fabric-probe-h2` was (`new_agent.py <login> python-dev
--no-claude-account --host fabric-h2`, `docs/live-checks/2026-11-29-two-host-read-back-data.md`).
Both are provisioned on 0.4.0 before W1 to W5 merge, and run R0 from that branch first (§4).
R1 runs on main, which carries W7's `next`. From R2 onwards their checkouts are switched to a pushed branch that is main plus one commit,
`current: "0.5.0"`, so every check in their agentd and `fabric-op` reads the pin the fleet will
(D5). All steps are fabric-coordinator's, through `fabric-ctl <login> …` and `fabric-host <host>
run --as <login>`.

| # | step | passes when |
|---|---|---|
| R0 | Baseline on 0.4.0, on the W1 to W5 branch and again on main after its merge: one INFO each way between the two hosts, a control ping to each. | Receipts both ways; `config.yaml` unchanged by the new renderer. |
| R1 | A: `interweave-prepare` on both, 0.4.0 running; then once more on one. | Ids replied; the second run replies the same ids and mints no key (`endpoint-keys/` unchanged); `identity-keys/fabric-control.key` still in place; the 0.4.0 units never restarted; channel ok and pinned (main still pins 0.4.0). |
| R2 | Switch both probes to the branch (agentd refuses the 0.4.0 `interweave-human` from here, so control reaches them by hostexec until each crosses; fact 7); cross the develop-qzapp probe alone: stop, install, start. | `store: copied`; units active on 0.5.0; `adopt`'s id is R1's; the human store at schema 18. |
| R3 | Across the break: send each way between the 0.5.0 probe and the 0.4.0 probe. | Neither arrives; each stays in its sender's outbox; the code is `ProtocolUnsupported` (fact 12). |
| R4 | Cross the fabric-h2 probe. | R3's two messages arrive once each. New messages each way, one past 48 KiB. |
| R5 | Control and bridge on 0.5.0: W10's `live_control_dual.py` both ways; the archive's `claude-channel --profile gzcoord --endpoint claude` driven over stdio as InterWeave's evidence drove it; a doorbell from the other probe. | Replies both ways; `endpoint_lease_state` `held`; the doorbell is delivered; no `endpoint-overlay.json` after the control exchange (fact 13). |
| R6 | Rollback: branch pin back to 0.4.0, stop, install, start on one probe; then forward again. | `store: restored`; `identity-keys/fabric-control.key` equals the copy's (digest), so no key was minted; exchange and control with a working 0.4.0 account. Forward again: `ensure` finds the adopted `endpoint-keys/<id>.key` and runs no second `adopt`; the id is unchanged. Were one run, it checks that the new file holds the same key, mints nothing and removes the old file (architect-cto-01, REPLY 01a26fb8-6d7e-72ef-b548-e31f20b1651e, from `apps/transportctl/src/endpoint.rs` `adopt` at v0.5.0); the restored `identity-keys/fabric-control.key` is inert under 0.5.0 with three key entries. |
| R7 | The straggler: §9's procedure on a probe left behind with a message queued for it. | The message arrives once. |

Not rehearsed: Claude Code loading the 0.5.0 plugin from the managed marketplace, which follows
main's `current` per host (fact 11), and the fleet-wide flip distribution. fabric-h2 goes first
in the window for both (step 5); InterWeave ran the bridge cases on the published archive
(fact 15).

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
| 40 | O | fabric-h2: fetch the asset as the operator, `sudo fabric-managed install --sha F … --plugin-archive <asset>` (`runtime/hosts/README.md`), and `--operator-sha` after step D (§5). | `fabric-managed check`: in force. |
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
human store, `human-store.key`, `identity-keys/fabric-control.key`, `config.yaml` and
`endpoint-overlay.json` or its absence (W4's copy). `endpoint-keys/` stays and is unused by 0.4.0
(Q7); `profile-format.json` is 3 in both releases and the other overlays are unchanged between
the tags. The fabric's own record, journal and outboxes are not InterWeave's and are untouched.
The store's one-way migration (fact 14) discards every direct conversation the control link's
store holds, unread and kept rows alike, with pending outbound and unread proposals. Nothing of
the fabric reads them back: control requests are consumed (`--consume`) and answered within their
30 s ttl, and what control did is in the operator's `control-arrivals.jsonl`, not in the store.
A rollback brings the copied 0.4.0 store back whole.

| reached | way back |
|---|---|
| Before T+30 | Nothing changed. Unhold. |
| F merged, no install | Revert F by PR on the owner's word; `engine-ref` back to the revert where in force (§5); 32 times `fabric-ctl <login> upgrade fabric --via hostexec`; root reinstall on a host already moved. About 40 min, estimated. |
| Some accounts on 0.5.0 (the decision at T+65) | The revert as above, then per crossed account stop, install (`store: restored`), start; root reinstall on both hosts; harness-restart. Mixed versions exchange nothing, so the whole fleet returns, never a part. |
| After the unhold | The same, as a second window of the same length. It loses nothing of the fabric's record. No account is provisioned or moved to another host before D7: such an account has no copy, and on a rollback would start 0.4.0 on a fresh store and a fresh `fabric-control` key, as a new account did. |
| **After D7** | **None.** The copies are pruned and W11 removes the code that speaks to 0.4.0. D7 is asked no sooner than seven days after the window. |

Roll back at T+65 when, on fabric-h2 or on `user`: a daemon does not start on the rendered file,
`store` is not `copied`, the control ping is not answered by InterWeave, the INFO's receipt does
not return, or a resumed session's bridge does not take its lease. One account failing for a
cause of its own (a port, a missing key) is a straggler, not a rollback.

## 9. Sessions, and an account that missed the window

- **Who restarts what.** A bridge refused at start is never retried, a running 0.4.0 bridge
  never takes a lease from a 0.5.0 daemon (INSTALL.md; not run on the archive), and a 0.5.0
  bridge that outlives the swap takes its lease but never re-reads the file (fact 15), so every
  session is started anew after its account's start. C restarts every harness-unit session with `fabric-ctl all
  harness-restart` (idle sessions only, resumed by the one-shot marker,
  `control/harness_restart.py`), fabric-h2's included. C relaunches its own session last. A
  session outside a harness unit is relaunched by the person at its terminal.
- **Bridges run across versions in the window, on purpose.** The marketplace is one per host
  and follows `current` (fact 11), and accounts cross one at a time. Forward: from a host's root
  install until each of its accounts crosses (fabric-h2 T+40 to T+45, develop-qzapp T+65 to each
  of its other 29), a session started there would load the 0.5.0 bridge against a 0.4.0 daemon.
  Reverse: every crossed account's idle, held session keeps its 0.4.0 bridge against a 0.5.0
  daemon until its restart (edge-hosting at T+55, the rest at T+150, `user` at T+180). Both are
  bounded by the hold: every session is idle, and none on an uncrossed account is started; the
  only start before T+150 is edge-hosting's, on a crossed host. C's own session needs no channel
  meanwhile; control and messages go by hostexec and the carrier.
- **An account that missed it** shows 0.4.0, `pinned` false, in `fabric-ctl all interweave`. Its
  peers' outboxes hold its messages. Any time later, by C: `fabric-ctl <login> upgrade fabric
  --via hostexec` when its checkout is behind F; `interweave-stop`, `interweave-install`,
  `interweave-start`; `fabric-ctl <login> interweave`; `harness-restart`; `unhold --via hostexec`
  if still held. If its row has no `endpoints` (it missed `interweave-prepare`, or variant B),
  its ids go through W5's `roster-endpoints`, a roster PR and one `fabric-ctl all upgrade
  fabric`; until then it sends and receives messages, with no doorbell and control by hostexec
  only. A peer's `config.yaml` holds PeerIds alone, so no peer is re-rendered for it.
- **A new account after the window** mints its three endpoints in `roster-row` (W5).

## 10. Questions to InterWeave, answered

Asked in QUESTION 01a26b2d-4845-7116-8b51-1aa27c061a35; answered by architect-cto-01 in REPLY
01a26b6a-00b4-7fa1-ac5a-2c7557c889c6 from the code at bdb6095d0 and tag v0.4.0, nothing run. The
rehearsal is the measurement of each.

| # | question | answer, and where the plan took it |
|---|---|---|
| Q1 | 0.5.0 `endpoint init` beside a running 0.4.0; a second run | Supported and without effect while no `endpoint-overlay.json` holds the alias; a second complete run mints a second key. Fact 3, fact 13, W2, W6, R1. |
| Q2 | `fabric-control`'s id without adopting | No dry run; `adopt` on a copy gives the same id; never `adopt` on the real state before the window. §2, W6, R2. |
| Q3 | `init` for `fabric-control` instead | Not needed: a new key is another identity (InterWeave ADR-0067); keep `adopt`. |
| Q4 | `interweave-human` 0.5.0: lease, `--input`, output, migration | Leases by alias; remote `<peer>/<EndpointId>`, a label refused; ids printed, no alias; the store migrates at the first verb and loses every direct conversation. Facts 5, 14, W3, §8. |
| Q5 | `direct.send` across the break; a retry | `ProtocolUnsupported` both sides; the retry arrives once. Facts 4, 12, W1, R3, R4. |
| Q6 | The bridge on the tagged archive; plugin names | Run on the published archive (InterWeave #901); names, options and bridge path unchanged since v0.4.0. Fact 15, W7, W9. |
| Q7 | What else is one-way under the state | `endpoint-overlay.json`; `profile-format.json` stays 3. Fact 13, W4, §8. |
| Q8 | The `key:` entry under schema 2; allowlist inheritance | Complete; all three inherit the allowlist unless a human client's trust call seeds `fabric-control`. Fact 13, R5. |

## 11. Decisions for the owner

- **D1.** The window: one stop of messaging of about three hours for all 32 logins, and its date.
- **D2.** The rehearsal accounts: `fabric-probe` on develop-qzapp gets placement and a roster
  row and may be lost; a throwaway is provisioned again on fabric-h2. After G3 both lose their
  placement and roster row (the throwaway is retired; `fabric-probe`'s units are stopped, its checkout switched to
  main and its rollback copy removed, and its login stays, unplaced as today), so G4 and the window count 32. No other `all` distribution runs during §6.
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
- **D8.** Variant A or B. A runs `interweave-prepare` on all 32 accounts days before the window:
  it mints the `gzcoord` and `claude` keys under each profile's real state
  (`endpoint-keys/`, unread by 0.4.0) and adopts nothing there. B mints nothing before the window
  and takes about an hour longer, with a review mid-outage. Recommended: A.

## 12. Records to amend (fabric-coordinator writes, the owner accepts)

ADR-064: rule 2 (the row's `endpoints`), rules 5, 12 and 15 (endpoints by key, ids on the wire),
rule 14 (the install's copy, `interweave-prepare`). ADR-029: the two new ops (`interweave-prepare`, W11's prune) and their budgets. ADR-069:
the rehearsal accounts and the pinned release's row. `runtime/interweave/README.md`.
