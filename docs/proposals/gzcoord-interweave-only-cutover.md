# GZCoord on InterWeave only: the cutover from the dual run

**Status 2026-11-19.** The owner answered D1, D2, D4, D5 and D10 on 2026-11-13, and D6, D7 and
D8 on 2026-11-15, each as recommended (§7). D3's first half is done: #573 merged on 2026-11-13.
W1 is done: #573's real-carrier read-back is the 2026-11-15 drill's record. D9 is answered in part: the two-host read-back of 2026-11-29 passed, data and control, within the limits §7 names. Two records say what was decided: ADR-041 rule 7 (D4, with two conditions of fabric-coordinator's, §7)
and ADR-064 §7 (D1, D2, D5, D10), both amended 2026-11-14. The other records in §4 change when
each gate's word is given. W2 to W14, W17 and W18 are done (§5): W6, W7 and W8 merged as
#613, W7's Stop-hook probe is on #612, W11 and W17's code are #623, W17's records
were amended 2026-11-16, and W2's parity report, gate 1's last item, was filed 2026-11-18.
The owner gave gate 1's word on 2026-11-18; ADR-033 and ADR-064 are amended for it. The same day
the owner shortened D8's soak at both rungs (§7), and #638 merged: `carrier-only` needs no relay
token or relay section, and the one-command mode override is built (§6). On 2026-11-19 the
fleet's one-day `carrier-record` soak, gate 2's first item, was read and filed (§8 item 2).
Gate 2 passed on the owner's word of 2026-11-27: every account is in `carrier-only`, 31 in all, the
coordinator's last at 21:45Z on 2026-11-28, and ADR-033, ADR-064, ADR-041 rule 7, ADR-030 rule 3 and
ADR-069 §1 were amended 2026-11-28 (§4). W15-B (#719) merged on 2026-11-27 and W15-A (#723) on
2026-11-28, both before the coordinator's account moved, and the default mode is `carrier-only`;
control stays on the relay until gate 3.

A plan for the owner's review, drafted for fabric-coordinator. It decides nothing: every step
that changes what carries a message waits for the owner's word and the record named beside it
(§4). The goal is the owner's: the GZCoord data plane runs on InterWeave only, and the central
relay no longer carries, stores or is read for GZCoord messages.

Read against agent-fabric origin/main 08564d8e (2026-11-14), this branch (which adds W4), and
`docs/live-checks/2026-11-09-interweave-parity.md` with its two companion files. The earlier
version of this plan read origin/main 8c3613b1 (2026-11-13) and #573 still open; #573, #581,
#584, #585, #586 and #587 have merged since, and the text below is read against them. The
rows of W9 (#611) and W13 (#609), and every line that named them, were read again against
origin/main 9a9dd0e7 (2026-11-14), after both merged. Every
claim about the code names its file and function; a path with no function is the whole module.

## 1. Where the fleet stands

**Since W15 (2026-11-28).** The bullets below are the fleet as the plan found it, before W15.
Since W15-A (#723) `tools/fabric/gzcoord/transport/__init__.py` `open_transport` builds the
carrier (`CarrierPrimary`) alone in every mode; `transport/relay.py`, `backfill.py` and
`inbox_parts/relay.py` are deleted; the default with no `transport-mode.json` is `carrier-only`;
and a mode picks no transport. Since W15-B (#719) `tools/fabric/github/arm.py` `verify_grant`
refuses a grant row whose carrier is empty or whose `sender_verified` is not true. Every account
is in `carrier-only` (§4, gate 2).

- **Every message went by both carriers, and in `relay-record` the relay was the record.**
  `open_transport` built the mux from the mode (#613, W6): in `relay-record` `RelayTransport` was
  the primary and `CarrierTransport` a mirror; in `carrier-record` `CarrierPrimary` led with the
  relay as a `RelayMirror`; in `carrier-only` the carrier was alone. With the journal off a send
  went to the mode's primary with no mirror, and a receive was refused in both carrier modes
  (#623, ADR-064 rule 8); since W15-A a journal-off send goes by the carrier in every mode.
- **The transport mode existed and picked the mux** (#584 W5, #613 W6) until W15-A.
  `tools/fabric/gzcoord/transport/mode.py` holds `MODES` (`relay-record`, `carrier-record`,
  `carrier-only`) and the default for an account with no `transport-mode.json`, `relay-record`
  until W15-A made it `carrier-only`; it held `Watcher`, which W15-A removed. `open_transport`
  read it, built each mode's own mux (W6 to W8, #613) and carried the mode on it as `.mode`;
  since W15-A it reads no mode. The signed action
  is `interweave-mode` (`tools/fabric/control/transport_mode.py` `MODE_OP`, served by
  `control/ctl.py` and `control/agentd.py`); the `interweave` read carries the mode
  (`control/ops/__init__.py`, `transport_mode.section`) and `ctl.py` `_table_carrier` prints it.
  `fabric-ctl` refuses `carrier-only` while a placed account is not past `relay-record`
  (`_carrier_only_blockers`). A running watch learned of a change through `mode.Watcher`
  (`inbox.py` `main`, every `MODE_POLL_S`, 5 s) until W15-A, since when no watch reads the mode. The word `both` that `fabric-ctl all interweave`
  prints is still the `units` column: the daemon unit and the client unit are both active. What
  changes what is sent remains the carrier's presence (`tools/fabric/gzcoord/carrier/adapter.py`
  `Adapter.present`, "The switch is the carrier itself"). §6 says what each mode must do.
- **The relay's record is kept whole, once §8 item 1's fix merges, and replay no longer needs it**
  (#573, #581).
  `tools/fabric/gzcoord/backfill.py` `tick`, run by `agentd.backfill_tick` on a timer, posts to
  the relay a message the carrier alone delivered, once the relay answers. `gzcoord-inbox
  --replay <message-id>` and `--history` read the account's own journal first
  (`inbox_parts/records.py` `journal_record`, `replay_journal_row`, `history_journal`;
  `inbox.py` `main`), with the relay down or none configured. They read nothing else: a relay
  seq is refused since W15 (j274), and #859 (j315) deleted the uncalled relay half with
  `history_journal_only`. `--json` carries `carrier` and `sender_verified`.
- **The control plane rides both carriers.** `runtime/control/config.json` has
  `"control_carrier": "dual"` for the fleet since 2026-11-13. The second carrier of agent-fabric
  ADR-029 rule 18 (`tools/fabric/gzcoord/carrier/control_link.py`, `tools/fabric/control/agentd.py`
  `main`, the `CARRIER_DUAL` branch) is on beside the relay. Since #656 `agentd.control_config`
  also accepts InterWeave alone (`control/carrier_cfg.py`, three values). Under it the carrier's
  actions (`control_link.CARRIER_ACTION_OPS`: `-install`, `-start`, `-stop`) go through hostexec
  and never on the carrier; its read (`interweave`) rides the carrier, and only an account that
  did not answer is asked through hostexec (ADR-064 rule 14). Under `relay` and `dual`, all four
  (`control_link.RELAY_ONLY_OPS`) stay on the relay.
- **Presence no longer stops at the relay's outage, in code** (#586, W12). `gzcoord-send` asks it
  before every addressed send (`tools/fabric/gzcoord/send.py` `asked_presence`), through
  `tools/fabric/control/presence.py` `ask_presence`. The post to the relay's control channel
  still goes first; under `dual` the request also goes through the account's own agentd to each
  other account (`_open_leg`, `control_link.Leg.open`), and a failed relay post is made up by
  that leg. `queue.ask_holder` does the same. `send.py` `main` still stops without the relay
  token in `relay-record` and `carrier-record` (`if not tok and not carrier_only`); in
  `carrier-only` it looks for none (#638). That a send with the relay stopped passes without `--force`
  is W12's read-back, not yet run.
- **`fabric-history` does not read the relay.** `tools/fabric/history.py` reads the account's
  journal through `episodic.open_readonly`, and the docstring of `backfill.py` no longer lists
  it among the relay's readers (#611). The journal's one relay reader is the import
  (`tools/fabric/episodic_import.py`).
- **What the last parity run lacked** (`docs/live-checks/2026-11-09-interweave-parity.md`): the
  rollback drill was never run; both relay-outage drills read UNSETTLED because the
  acknowledgement log did not exist yet; 13 InterWeave misses after the rollout days and 516
  duplicate InterWeave copies were not traced (traced since:
  `docs/live-checks/2026-11-17-interweave-misses-and-duplicates-traced.md`). The two drills of 2026-11-12 are recorded in
  `docs/live-checks/2026-11-12-interweave-drills.md`: the rollback drill lost nothing, the relay-outage drill holds its three
  properties, and the fourth (the backfill) fails by age, because the backfill shipped the day after.

## 2. Inventory: what depends on the relay today

Columns: where; what it uses the relay for; what replaces it under InterWeave only; whether the
replacement exists on main. "Journal" is the account's `episodic.db` (agent-fabric ADR-041),
"ledger" is `gzcoord-shown.jsonl` (`tools/fabric/gzcoord/carrier/ledger.py`), "spool" is the
carrier's `interweave/inbox.jsonl` (`carrier/arrivals.py` `Spool`), "outbox" is the carrier's
`deliveries.jsonl` (`carrier/record.py` `Outbox`).

### 2.1 Sending

| where | uses the relay for | replacement | exists? |
|---|---|---|---|
| `tools/fabric/gzcoord/send.py` `main` | the post (`tp.send_primary`), whose outcome is the exit status; outside `carrier-only` the token is required before anything is sent (`if not tok and not carrier_only`); in `carrier-only` none is looked for (#638) | the carrier's `send` op: accepted when every roster recipient is in the outbox | the op exists (`carrier/engine.py` `Carrier.send`, `adapter.Adapter.post`); as the exit status it does not: `via_mirrors` changes no status |
| `send.py` `main`, the `send.sent` line and `record_sent` | the relay's `seq` on stdout (`sent seq <n> <TYPE> <id>`) and in `gzcoord-sent.jsonl` | no sequence: the MESSAGE-ID (UUIDv7) names the message | yes (W8, #613): under a carrier primary stdout is `sent <TYPE> <id>`, `en-US.json` `send.carrier-sent` beside the relay's `send.sent`; both are the stdout contract (j891) |
| `send.py` `main`, the `gzcoord-out-final --seq` call; `tools/fabric/episodic.py` `out_final` | the relay's seq as the journal row's provenance | `--carrier interweave`, no seq | yes (`via_mirrors` already writes it) |
| `send.py` `check_addressees`, `asked_presence` | presence, over the relay's control channel, with the relay token in the request | the same op over control's second carrier | in code, under `dual` (#586, W12): `presence.ask_presence` also opens a `control_link` leg through the account's own agentd; the relay post still goes first; outside `carrier-only` the send still needs the token, and in `carrier-only` neither the send nor its presence ask needs one (#638). Not read back with the relay stopped |
| `tools/fabric/gzcoord/transport/relay.py` `RelayTransport.send`, `refresh`, `never_delivered`, `explain` | `POST /api/send`; a refused token re-read; what a failure proves | the carrier transport's own answers to the same four questions | no: `transport/carrier.py` `CarrierTransport` is a mirror and has none of `Primary`'s verbs (`transport/base.py` says a mirror "need not implement them; moving the record to another transport is the day it must") |
| `tools/fabric/gzcoord/intake.py` `queue_for_addressee` | `fabric-ctl <login> jobs-add`, a control action over the relay | the same action over control's carrier | partly: it runs `fabric-ctl`, which uses the second carrier under `dual` (`ctl.py` `_second_carrier`); not read back with the relay stopped |
| `tools/fabric/gzcoord/backfill.py` `tick` and `agentd.backfill_tick` (#573, merged) | reads the relay's newest page and posts carrier-only rows to it | nothing: under InterWeave only it must not run | done (#611, W9): it reads the mode and is a no-op in `carrier-only`, where no relay is made, asked or posted to and nothing is logged; a mode file that cannot be read leaves every row pending |

### 2.2 Receiving and the watch

| where | uses the relay for | replacement | exists? |
|---|---|---|---|
| `tools/fabric/gzcoord/inbox.py` `main` | `transport.start_hosted` at every run: the hosting workspace starts the relay (`inbox_parts/relay.py` `ensure_relay`) | nothing | n/a |
| `inbox.py` `main`, the watch loop | the long poll is the clock of the watch (`tp.fetch_page` → `RelayTransport.receive`, `GET /api/wait`); an unreachable relay ends a quiet `--until-delivery` watch after 15 minutes with exit 5 (`UNTIL_DELIVERY_DOWN_S`, `watchlock.mark_relay_down`), whether or not the carrier is up, and what the carrier brings after that waits in the spool for the next watch | a wait on the carrier | yes (W6, #613): `CarrierPrimary` waits on the adapter socket's `wait` op |
| `inbox_parts/watch.py` `wait_loop`, `acknowledge` | `POST /api/ack` per record, the relay's one cursor per consumer; the journal-hold rule compares relay seqs | the ledger: an arrival is listed by `Spool.unseen` until the ledger holds its final line | yes for carrier arrivals (`transport/dedup.py` `admit`, `CarrierTransport.ack` is a no-op by design) |
| `transport/mux.py` `TransportMux.fetch_page`, `ack`, `_log_ack`, `on_arrival` | the page, the acknowledgement, and the two evidence logs of the relay's copies (`gzcoord-arrivals.jsonl` relay lines, `gzcoord-acks.jsonl`) | carrier arrival lines only; no acknowledgement log | yes (`carrier/engine.py` `Carrier.finish` writes the arrival line) |
| `inbox_parts/records.py` `mark_retransmissions`; `inbox.py` `fetch_recent` | the relay's newest 500 records, to mark a retransmission by its earlier seq | the ledger already refuses a second showing | yes; the relay half deleted in #859 (j315) |
| `inbox.py` `main`, `--wait --keyword`; `records.keyword_hit` | every reader sees every message, so a keyword can fire on a message addressed to someone else | nothing: a `TO` reaches its addressee only, and a copy not addressed here is receipted and dropped (`Carrier.finish`) | given up (§3) |
| `inbox_parts/config.py` `integration_config`, `default_relay` | a project counts as configured only with `relay_url` and `channel` (`projects/<id>/integration/gzcoord/config.json`, 15 files) | "configured" means the account has a valid roster row | the send and the inbox ask it nothing since W15-A (#723); the hooks that ask a session to arm its watch ask `watch_can_run` (j927); it stays for control and the presence child's relay token until W16 |
| `inbox_parts/tokens.py` `token`, `_token`, `synced_token` | `CLAUDE_BRIDGE_AUTH_TOKEN`; the inbox and the sender stop without it outside `carrier-only` (#638), and `fabric-ctl`, so a REQUEST's job intake, stops without it under control's `dual` | no token: the PeerId is the credential | yes (roster) |
| `runtime/claude-code/hooks/watch-on-stop.py` `relay_down`, `relay_answers`, `configured_relay_url`, `decide` | probes the relay before asking a session to re-arm its watch; while the give-up marker stands and the relay is silent it asks for none, so a session stays unwatched through the outage | a probe of the carrier's socket | yes, on #612 (W7's Stop-hook supply): outside `relay-record` the marker is probed at the carrier socket |

### 2.3 Readers of the relay's record

| where | uses the relay for | replacement | exists? |
|---|---|---|---|
| `inbox.py` `main` `--replay`; `inbox_parts/records.py` `replay` | a relay seq, or a MESSAGE-ID the journal does not hold: `primary.newest(500)`, with the relay's `sender` | the journal row by MESSAGE-ID: text, `sender`, `sender_verified`, `carrier` | yes for a MESSAGE-ID (#581, W3): `inbox.py` `main` asks `records.journal_record` first, in every configuration, and `replay_journal_row` prints it (`--json` adds `carrier`, `sender_verified`, `state`); a relay seq is refused since W15 (j274); #859 (j315) deleted the uncalled relay half |
| `inbox.py` `main` `--history`; `records.history` | the relay's newest 500, one line per message addressed here, by seq | the journal's list | yes (#581, W3): `history_journal` where no relay answers or none is configured, `history_journal_only` after the relay's list for what a carrier alone brought; `fabric-history` lists the journal too; the relay half deleted in #859 (j315) |
| `tools/fabric/github/arm.py` `verify_grant` (`--authorization`, `--waiver`) | runs `gzcoord-inbox --replay <ref> --json`. A row a carrier other than the relay brought counts only with `sender_verified` true and that sender equal to `FROM`; a relay-brought row, or one naming no carrier, is refused (W15-B, #719) | the journal row, whose sender the carrier verified by PeerId (agent-fabric ADR-064 rule 9) | yes, on this pull request (W4, #604); ADR-041 rule 7 was amended for it on 2026-11-14 (§4). The relay-brought branch went with W15-B (#719) |
| `tools/fabric/jobsparts/records.py` `fetch_message` (`fabric-jobs add --request`) | the same `--replay --json` | the same journal read | yes: it runs `gzcoord-inbox --replay`, so it takes the journal-first answer (#581) |
| `tools/fabric/episodic_import.py` `Importer`, `main`; `tools/fabric/relay.py` `pages`, `call`; `bootstrap.py` `Bootstrap.journal_import` | backfills a journal from the relay's whole channel | nothing: a carrier keeps no past, and an agent's journal starts at its birth | done in W15: `episodic_import.py`, `Bootstrap.journal_import` and `relay.py`'s listing half (`pages`) are deleted, on this plan's gate-2 pull request, #728 (python-dev-04's supply); `relay.call` stays, for `status.py` `inbox_state`; ADR-041 rule 9 and §8 are amended for it |
| `tools/fabric/relay_catchup.py` `catch_up` | put a new account's relay cursor at the newest message | nothing: a new login receives what is sent after its roster row is admitted | done (#587, W14): `provisioning/store_step.py` `secrets_step` no longer calls it, and `provisioning/carrier_step.py` installs and starts the units (steps 7c to 7e); the module and its tests left the tree with python-dev's supply 1d128b22, folded by fabric-coordinator's j829, and its fence entries with them (lint.py `CONTRIBUTOR_SUPPLY`; python-dev's `excluding` and `supplies` and devex-tooling's `excluding` in policies/authority.json) |
| `tools/fabric/drift.py` `inbox`; `tools/fabric/status.py` `inbox_state`; `tools/fabric/control/ops/__init__.py` `_inbox`; `agentd.py` `main` (`inbox_opts`) | the account's unread count and lag, read from the relay's cursor (`/api/wait` with `timeout_seconds=0`) | the spool's unseen count and the outbox's oldest outstanding and blocked deliveries | in `carrier-only` (#609, W13): `status.inbox_state` and the status op's `_inbox` read them from the carrier (`gzcoord/carrier/position.py`) and never ask the relay; a mode or carrier that cannot be read is `unknown`, not the relay's cursor; `fabric-ctl status` names blocked deliveries. `drift.inbox` itself and the `interweave` read (`ops._carrier`) are unchanged, and the other two modes keep the relay reader. Not read back live with the relay stopped |

### 2.4 Evidence, hosting, backup

| where | uses the relay for | replacement | exists? |
|---|---|---|---|
| `carrier/parity.py` (`relay_outage`, the per-carrier counts); `tools/fabric/control/carrier_evidence.py` (`acks`, `shown`); `evidence_collect.py` | compares the two carriers | a one-carrier health report: stranded deliveries, receipt latency, blocked codes | no |
| `tools/fabric/bootstrap.py` `Bootstrap.relay`, `relay_holder`; `communication/gzcoord/runtime/gzcoord-relay.service` | installs and starts the relay on the hosting account | nothing, once control has left the relay too (§4, gate 3) | n/a |
| `Bootstrap.relay_backup`; `runtime/control/agent-fabric-relay-backup.{service,timer}`; `tools/fabric/secret_relay.py`; `tools/fabric/secretstore/relaycopy.py` `relay_backup` | the 6-hourly copy of the relay's database | the daily state copy, which already carries `episodic.db` and `gzcoord-sent.jsonl` (`secretstore/statecopy.py` `STATE_FILES`, `EPISODIC`), and since W15 the carrier's outbox, `interweave/deliveries.jsonl` and `delivered.jsonl` (this plan's gate-2 pull request, #728); not the spool, whose arrivals the journal holds, or the ledger | done in W15 |
| `tools/fabric/launcher/secrets.py` `HARNESS_EXPANDS`, `SYNCED_SECRETS`; `provisioning/store_step.py` `secrets_step` ("relay credential") | hands the relay token to a session and to a project's `.mcp.json` `claude-bridge` entry | nothing | n/a |
| `tools/fabric/transport-calls.json` | admits `agentd.py`, `ctl.py`, `presence.py` and `drift.py` as relay callers outside the transport | each entry leaves with its fix | n/a |

### 2.5 The control plane on the same relay

Not GZCoord messages, so outside the goal as worded; listed because the relay cannot be retired
while these stand. Under `"control_carrier": "dual"` (`runtime/control/config.json`, the fleet
since 2026-11-13) control already rides InterWeave beside the relay. Since #656 `control_config`
also takes InterWeave alone (`control/carrier_cfg.py`, three values), and since #640 each
account answers its newest state record to the `state` op (ADR-029 rule 16).

| where | uses the relay for | replacement | exists? |
|---|---|---|---|
| `tools/fabric/control/agentd.py` `main` (`call`, `post`, `prime`, the read loop) | reads every request on `fabric:control` by `since_id`, posts every reply | `control_link` on the `fabric-control` endpoint | built, on under `dual` and under InterWeave alone (`agentd.control_config` takes `relay`, `dual` or InterWeave alone, `control/carrier_cfg.py`) |
| `agentd.py` `state_poster`; `control/ctl.py` `states`; `control/queue.py` `read_waits`; `control/pool.py` `state_reader`, `role_from_stream` | the state channel: each account's newest state record, read back from the relay's stored history | a request each agentd answers: the public `state` op (`control/state_record.py`, `control/state_read.py`) | built (#640), asked under InterWeave alone or with `FABRIC_STATE_READ=op`; read back live under `dual` 2026-11-23 (blueteam-fabric's `docs/live-checks/2026-11-23-ctl-state-op-under-dual.md`) |
| `control/ctl.py` `main` | posts the request, pages the replies | `_second_carrier`, through the operator's agentd socket | built, used under `dual` |
| `control/presence.py` `ask_presence`; `control/queue.py` `ask_holder`, `bound_call`, `relay` | public ops asked by any account (`presence`, `pool-list`, `pool-claim`, `job-state`) | the asker's own agentd socket | yes under `dual` (#586, W12): `presence.ask_presence` and `queue.ask_holder` also send through the account's agentd and take a reply from either carrier; `bound_call` and `relay` still post to the relay; the relay-stopped read-back is gate 2's |
| `control_link.Carrier.start_send` and `reply` for the account's own address | the operator's own row of every `fabric-ctl all`: agentd sent no reply to its own account over InterWeave ("not sent: this account (the relay carries it)"), so that row came by relay alone (all of its own replies 2026-11-12 to 11-14, `control-arrivals.jsonl`) | answered in-process: `_loop_request` hands the request to this agentd's handler, `reply` routes the answer to the waiter (W18) | yes, #618 (2026-11-15): since 00:07:08Z the own row also arrives as `interweave`, `ok` (371 replies to 2026-11-16 02:19Z, 18 ops); the relay copy still comes beside it under `dual`; a `RELAY_ONLY_OPS` op still loops nothing, as the row below; the relay-stopped read-back is gate 2's |
| `control_link.RELAY_ONLY_OPS` (`interweave`, `-install`, `-start`, `-stop`) | under `relay` and `dual` the carrier's own ops ride the relay by rule (ADR-064 rule 14) | the actions (`CARRIER_ACTION_OPS`) through `bin/fabric-op` by hostexec (`control/breakglass.py`, ADR-029 rule 19); the read `interweave` by the carrier, by hostexec only for an account the carrier did not answer (#656) | built; verified on the local backend only |

## 3. What the relay gives, and what InterWeave gives or the fleet gives up

| capability | on the relay | on InterWeave only | verdict |
|---|---|---|---|
| store and forward to an addressee with no session | the relay holds the record until that consumer acknowledges | the receiving carrier is a unit that runs without a session: it journals, spools and receipts (`Carrier.finish`), and the inbox shows the spool at the next watch | given |
| store and forward to an addressee whose account is down | the same | the sender's outbox retries to the receipt, 1 s doubling to 5 min, never given up (`carrier/record.py` `backoff`, `Outbox.due`) | given, with a difference: the message waits on the sender's disk, not at a third place; a sender host lost before the receipt loses the delivery but not the text (the journal's outbound row holds it) |
| a send while the sender's own carrier is down | the relay takes it | none: `Adapter.post` answers `absent` or `failed` | done (W8, #613): an absent carrier is exit 3, "not sent", the pending row marked failed |
| a global order and a seq | one sequence per channel; `--replay <seq>`, `--history <seq>`, the delivery title and the job's `source.seq` cite it | none: one direct send per recipient, no order across senders | given up; the MESSAGE-ID's UUIDv7 time and `IN-REPLY-TO` order a thread (`history.py` `thread_ids`) |
| history replay | anyone with the token lists the whole channel | each agent's journal holds what it sent and what was addressed to it; nobody holds the whole | own history given (W3 done, #581); the whole-channel record given up |
| broadcast | one post, every reader | one direct send per roster member and a receipt back (`Carrier.recipients`, ADR-064 rule 6) | given; the roster is the membership, so a login with no valid row receives nothing |
| the sender's own broadcast | the relay shows a sender its own broadcast or TO-ROLE (`gzcoord-shown.jsonl`) | `Carrier.recipients` sends to every member but the sender | given up; nothing reads the sender's own copy as news and no code path depends on it (W2 traced: blueteam-fabric's `docs/live-checks/2026-11-17-interweave-misses-and-duplicates-traced.md`, class A) |
| an arrival while the journal's schema moves | the relay holds the record until the watch, on new code, acknowledges | `Carrier.finish` refuses to receipt while the journal will not keep the copy (`not_journaled`), and the sender retries every 5 min: on 2026-10-30 the schema 3 move held every account's arrivals 84 min, until each carrier restarted (W2 traced: blueteam-fabric's `docs/live-checks/2026-11-17-interweave-misses-and-duplicates-traced.md`, the 516 copies) | open: with no relay copy nothing tells anyone; the carrier unit restarts in the same step as a schema move, or `fabric-status` names `not_journaled` |
| TO-ROLE fan-out | read by whoever holds the role when its watch reads | sent to every member; each carrier keeps it only if its account holds the role at arrival (`carrier/main.py` `make_me`, read per message) | given, with a difference: a login that binds the role after the arrival never sees it; tested on both routes (W11, #623), and a record the relay serves again is judged again |
| alerts on others' traffic (`--wait --keyword`) | every reader passes every message | a message not addressed here never reaches the inbox | given up |
| an authenticated sender | none: `sender` is a claim (agent-fabric ADR-033 §6) | the PeerId, mapped by the roster; a mismatch is shown flagged (ADR-064 rule 9) | gained |
| presence | a control op on the relay | unchanged by the data plane; control's dual run is on, and `presence.ask_presence` and `queue.ask_holder` also ask through the account's own agentd (#586, W12) | in code the relay's outage no longer stops an addressed send; not yet read back with the relay stopped (gate 2) |
| the human relay (ADR-033 rule 7) | a person carries text between terminals when the relay is down | the same procedure, used when a carrier cannot deliver; it never used the relay | given; rule 7's trigger is reworded |
| journal-off break-glass (ADR-041 rule 10) | the relay alone in `relay-record` (ADR-064 rule 8); `carrier/main.py` `cmd_run` refuses to start | a send goes through `CarrierPrimary` with its bypass line, the outbox keeping the text; a receive is refused (#623) | done (D7, W17): code #623, ADR-064 rule 8 and ADR-041 rule 10 amended 2026-11-16 |
| reach to a second host | none: the relay binds loopback | the profile's listener. The carrier no longer assumes one host (#585, W10): `Carrier.recipients` carries a `TO` to the roster row whose host matches, and `Carrier.finish` judges and journals a sender as `<row's host>/<login>`, both through `Carrier.row_host` | done in code; the two-host read-back with a throwaway login passed 2026-11-29, data and control (`docs/live-checks/2026-11-29-two-host-read-back-data.md`, `-control.md`), and for an account on fabric-h2 InterWeave is the only route from its first day |
| one place to back up | one database, copied every 6 h | 30 state directories, copied daily | changed: the copy takes the outbox since W15 (this plan's gate-2 pull request, #728) |

Two new single points come with the move, and belong in the operator's inventory (ADR-069 §1):
the roster and the coordinator's countersigning key (a roster that does not verify leaves a
carrier "with NO recipient and admitting no inbound", `Carrier.refresh_roster`, on every account
that pulls it), and the pinned InterWeave release (`runtime/interweave/release.json`).

## 4. The gates, in order

The owner's word is asked three times, each on evidence filed in `docs/live-checks/` and each
landing as records only fabric-coordinator writes. Nothing in the grammar changes, so ADR-032 is
not amended; what the carrier observes of ordering and loss is the evidence its §7 waits for.

**Gate 1: InterWeave becomes the transport of record** (ADR-064 rule 11 as it read before
2026-11-18). Given by the owner on 2026-11-18. Evidence:

1. #573 merged (done, 2026-11-13), and its missing read-back done: a message through the real
   carrier to a second account, shown once, then found on the relay after its return. Filed:
   the 2026-11-15 drill's twelve carrier-only pairs, one traced by hand
   (`docs/live-checks/2026-11-15-relay-outage-drill.md`, "#573's real-carrier read-back"),
   with python-dev-03's single-sender probe beside it
   (`docs/live-checks/2026-11-17-backfill-real-carrier-readback.md`).
2. The rollback drill: `fabric-ctl <login> interweave-stop` on two accounts in the
   middle of a window with traffic, then `interweave-start`; `gzcoord-carrier parity --drill`
   reads `nothing_lost`. Run on 2026-11-12 on all 30 accounts for 30 minutes: nothing lost
   (`docs/live-checks/2026-11-12-interweave-drills.md`).
3. A relay-outage drill whose acknowledgements are logged, judged by
   `gzcoord-carrier parity --relay-drill` as passing, not UNSETTLED. It must include a watch
   restart inside the outage (the 2026-11-09 report says that property was not exercised) and
   last past 15 minutes, so the watch's give-up (§2.2) is seen. The 2026-11-12 drill's record:
   the three properties hold, and the fourth fails by age. The collected logs do not show the
   watch restart or the give-up. Re-run on 2026-11-15 with the backfill deployed: passing,
   all four properties hold; the give-up is seen on every account and restarts on 28 of 30
   (`docs/live-checks/2026-11-15-relay-outage-drill.md`).
4. A fresh parity report over a window after 2026-11-09 in which every InterWeave miss has a
   cause other than "the sender recorded no InterWeave delivery", or that cause is itself
   traced; and the duplicate copies explained. Under InterWeave only a miss is a lost message.
   Filed 2026-11-18: 562 pairs from 2026-11-15T10:00Z to 2026-11-18T00:00Z, InterWeave missed
   none, no duplicate copy (`docs/live-checks/2026-11-18-interweave-parity.md`).
5. A `TO-ROLE` recipient: held (100 pairs in the 2026-11-09 report, 7 in the 2026-11-18 one).

Records: an amendment of ADR-033 (§2 third bullet, §8: the relay is the mirror) and of ADR-064
(rule 11: the record moves account by account under a mode; rule 7: which carrier's acceptance
sets the journal row; §2 "Dual run"). ADR-041 rule 7 was amended on 2026-11-14, on this pull
request, with W4: `fabric-pr arm` may read a grant from the arming login's journal (D4), and
ADR-064 §7 then names the path. ADR-029 §2 gained the mode's action op, `interweave-mode`,
on the same pull request (A 2026-11-14), since #584 had built it.

**Gate 2: the relay carries no GZCoord.** Passed: the owner's word of 2026-11-27 ("1 do last
check 2 arm when green the 3 do the switch"), after the word of 2026-11-26 ("Interweave must become
the only transport as soon as you have completed eventual remaining steps"), on the evidence below. Filed: the fleet's
`carrier-record` soak, 0 stranded (`docs/live-checks/2026-11-19-carrier-record-soak.md`); drill A,
drill B and W12's read-back (`docs/live-checks/2026-11-26-gate-2-drills.md`, on #708), where the
pair's relay stop ran an hour at night and five of the six functions were exercised. The sixth,
`fabric-pr arm --authorization`, was run on 2026-11-27 with the relay stopped from 07:03:59Z to
07:06:03Z and python-dev-02 and python-dev-03 in `carrier-only`: python-dev-02's DECISION
`01a21bd1-d8dd` replayed with carrier `interweave` and `sender_verified` true, and `fabric-pr arm
716 --dry-run --authorization` passed the journal, verified-sender, head and presence-over-control
steps and refused only at the role check, as it must while fabric-coordinator has one holder. That
check's evidence is the coordinator's runtime state, not in the tree. The switch: the pair in
`carrier-only` from 2026-11-27T07:03:45Z, soak passed with 0 stranded; every other account but the
coordinator's from 09:14:43Z to 09:21:02Z that day; W15-B (#719) merged at 21:03Z that day and W15-A
(#723), which made the committed default (`mode.DEFAULT`) `carrier-only`, at 16:59Z on 2026-11-28;
the coordinator's account last, at 21:45Z on 2026-11-28, once accountant-ee-blueteam-ou, registered by
#726, read `carrier-only`: 31 accounts, read back 31 of 31 in `carrier-only`, 0 stranded. Control stays `dual` on the relay until
gate 3. The records were amended 2026-11-28 (below). What was asked: every account in `carrier-record` for the
agreed soak (D8) with no stranded delivery; a carrier-outage drill (one account's units stopped
for 30 minutes: senders' outboxes hold, everything arrives once on its return, shown once, judged by `gzcoord-carrier parity --carrier-drill` (#620)); two
accounts in `carrier-only` through a relay stop of a working hour with every GZCoord function
exercised (send, watch, replay, `fabric-pr arm --authorization`, `fabric-jobs add --request`,
a REQUEST's job intake); and W12's read-back if the owner takes D1's recommendation. Since #638
(merged 2026-11-18) a `carrier-only` send, its presence ask and the inbox need neither a relay
token nor a relay section; the job intake still does, since it runs `fabric-ctl <login> jobs-add`
and `ctl.py` asks the token under control's `dual`. Records:
ADR-033 amended again (the relay carries control only; rule 7's trigger; rule 5's "the hosting
session's start brings it up"), ADR-064 (rules 8, 11 and 14, whose "the relay carries for it
alone" goes; the dual run ends), ADR-041 rule 7 (its relay-row half ended with W15-B, #719, which removed `verify_grant`'s relay branch), ADR-030 rule 3's wording, and ADR-069 §1
(the "messages between sessions" row is rewritten and the two new rows of §3 added: ADR-034
rule 1 wants that in the same pull request).

**Gate 3: the relay is retired.** The control parity report ADR-029 rule 18 asks for was filed
(blueteam-fabric's `docs/live-checks/2026-11-26-control-parity-rule-18.md`, j1071) and the owner's word
given on it on 2026-11-26 ("Interweave must become the only transport as soon as you have
completed eventual remaining steps"): ADR-029 was amended that day to record it, with
`control_carrier` still `dual` and the relay still the record. What remains is the state stream's
replacement (Fleet Deck's dots read idle with the relay down) and the four relay-only ops read
back over `fabric-op`'s SSH backend; then `control_carrier` names InterWeave alone. Records: a
further amendment of ADR-029 (rule 18, §2, §8) for that switch, and a new record that
retires the relay and supersedes ADR-033's deployment rules (5 and 6) and ADR-034 §7's first
step; ADR-069 loses the relay rows. This plan sizes it only as far as §5's W16.
Both read-backs were made on 2026-12-02, and `control_carrier` names InterWeave alone since
(ADR-029 A 2026-12-02, blueteam-fabric's `docs/live-checks/2026-12-02-gate-3-state-readers-off-the-relay.md`,
j1106): the relay's retirement (W16) is what is left of gate 3.

**#573's place.** It is needed for the window and moot after it. While the relay is the record
(today) and while it is the mirror (`carrier-record`), the backfill keeps the relay complete, so
a relay-only reader misses nothing and a step back loses nothing: once §8 item 1's fix merges,
since until then a send already on the sent ledger is never backfilled. W3 has landed, so no reader
that holds the MESSAGE-ID needs the relay's copy, and the backfill's only remaining use is the
rollback target. In `carrier-only` it must be off, since it is a writer to the relay; since
W9 (#611) it reads the mode and is a no-op there. Both have merged.

## 5. The work, in sequence

Surfaces: **PD** is python-dev's `paths` in `policies/authority.json` (its own branch and pull
request); **PD-supply** is its `supplies` (a `for/` branch fabric-coordinator folds); **DX** is
devex-tooling's `tools/fabric/github/`; **FC** is fabric-coordinator: `tools/fabric/lint.py`
`CONTRIBUTOR_NEVER` (`docs/adr/`, `communication/gzcoord/protocol/`,
`tools/fabric/transport-calls.json`, `runtime/interweave/roster.json`, most of
`runtime/claude-code/`) and whatever no contributor's path reaches (`communication/gzcoord/docs/`,
`skills/`, `i18n/`, `projects/*/integration/gzcoord/`, `docs/live-checks/`). Size: S under about
150 changed lines with tests, M up to about 500, L beyond.

| id | piece | surface | accepted when | size | needs |
|---|---|---|---|---|---|
| W1 | Land #573; do its real-carrier read-back; file the 2026-11-12 drill | PD (python-dev-03); FC for the record | the PR's suite; the read-back's three facts (shown once, on the relay after return, a `gzcoord-backfill.jsonl` line) in a live check | **Done.** #573 merged (2026-11-13); the drill's record filed (#612); the read-back filed from the 2026-11-15 drill (j879) | - |
| W2 | **Done, 2026-11-18.** The two drills (filed: gate 1 items 2 and 3) and the fresh parity report (item 4, `docs/live-checks/2026-11-18-interweave-parity.md`); the misses and duplicates traced (`docs/live-checks/2026-11-17-interweave-misses-and-duplicates-traced.md`) | FC runs and files; PD reads `carrier/engine.py` `send_due` and `Adapter.post` for the causes | the report's "what it lacks" section is empty; each miss has a cause a reviewer can find in the computed file | S, mostly operations | W1 |
| W3 | **Done, #581.** Journal-first `--replay` and `--history`: a MESSAGE-ID is answered from the journal in every mode; `--json` gains `carrier` and `sender_verified`; a relay seq is still answered from the relay while one is configured | PD (`inbox.py` `main`, `inbox_parts/records.py`; reads through `episodic.open_readonly`, so no supply-tier file changes) | a test with the relay refusing every connection: a row journaled by the carrier alone replays with exit 0, one not addressed exits 2; `jobsparts/records.py` `fetch_message` adds the job | M | - |
| W4 | **Done, on this PR, #604.** `verify_grant`: a journal row a carrier other than the relay brought counts only with `sender_verified` true and that sender equal to `FROM`; a relay-brought row was judged as the relay's record always was, until W15-B (#719) removed that branch (ADR-041 rule 7 amended 2026-11-28) | DX (`tools/fabric/github/arm.py`); FC for ADR-041 rule 7 (amended 2026-11-14) | `tests/test_arm_cli.py`: a grant the carrier alone delivered arms with the relay down; an unverified sender on such a row is refused | S | W3, D4 |
| W5 | **Done, #584** (the mode is read, set and shown; the transports that honour it are W6 to W8). The transport mode: `relay-record` (the default until W15-A), `carrier-record`, `carrier-only`; read by `open_transport` until W15-A (#723), since when it picks no transport; set by a signed action and shown by the `interweave` read and `_table_carrier` (§6) | PD (`gzcoord/transport/`, `control/`); FC supplies ADR-029's op row (done on #604) | default unchanged with no state file (until W15-A made it `carrier-only`); `fabric-ctl all interweave` prints each account's mode; a running watch takes a changed mode within a minute; `carrier-only` is refused while any placed account reports `relay-record` | M | D2, D10 |
| W6 | **Done, #613.** The carrier as a `Primary`: `CarrierTransport.receive` waits (a `wait` op on the adapter socket), `newest` reads the journal, `explain` and `never_delivered` answer for the carrier; `TransportMux` takes the relay as a mirror both ways | PD (`gzcoord/transport/`, `carrier/server.py`, `carrier/engine.py` `handle_request`); FC for `CARRIER-CONTRACT.md` §6 | `tests/test_gzcoord_transport.py`: in `carrier-record` a relay that refuses every call changes neither the exit status nor what is shown; an idle watch arm makes a bounded number of adapter calls; a message is shown once whichever copy lands first, and the relay's copy is acknowledged | L | W5 |
| W7 | **Done, #613** (the Stop hook's carrier probe is on #612). The watch under a carrier primary: no relay-down exit while the carrier answers; exit 5 and its marker mean the carrier; the Stop hook probes the carrier | PD (`inbox.py`, `inbox_parts/watchlock.py`); PD-supply (`runtime/claude-code/hooks/watch-on-stop.py`) | a relay stopped for 30 minutes ends no watch on a `carrier-record` account; a stopped carrier ends it with a line naming `fabric-ctl <login> interweave` | M | W6 |
| W8 | **Done, #613.** `gzcoord-send` under a carrier primary: exit 0 only when the carrier accepted; no seq on stdout; a carrier that is absent is exit 3, "not sent", the pending row marked failed; a `TO` no roster row carries is said | PD (`send.py`); FC for the stdout contract, `i18n/en-US.json` and the skills; each locale's holder for its dictionary | `tests/test_gzcoord_carrier_send.py` covers the four outcomes of `Adapter.post`; `tests/test_gzcoord_i18n.py` passes in every locale; W7's and W8's carrier lines are the dictionary's (`watch.carrier-*`, `transport.carrier-*`, `send.carrier-*`, j891), their translations each locale holder's | M | W6 |
| W9 | **Done, #611; the backfill deleted with W15-A, #723.** The backfill read the mode: on in `relay-record` and `carrier-record`, a no-op in `carrier-only` | PD (`gzcoord/backfill.py`, deleted) | a test per mode; no relay call in `carrier-only` | S | W1, W5 |
| W10 | **Done, #585**; the two-host read-back with a throwaway login passed 2026-11-29, data and control (`docs/live-checks/2026-11-29-two-host-read-back-data.md`, `-control.md`). Addresses across hosts: `Carrier.recipients` and `Carrier.finish` use the roster row's host | PD (`carrier/engine.py`) | `tests/test_gzcoord_carrier_engine.py`: a `TO` on another host is queued to its row; an arrival from it is `ok` and journaled under its own host; then one message each way with the throwaway login of ADR-069 rule 2 | S to M | - |
| W11 | TO-ROLE at arrival: a test of a role bound after the message arrived, and the behaviour the owner chose (D6: decided at arrival; the presence check refuses a role with no running holder unless forced). Done (#623), both routes; a record the relay serves again is judged again | PD, done | the test states the chosen behaviour | S | - |
| W17 | Journal-off under a carrier primary (D7): a `GZCOORD_JOURNAL=off` send in `carrier-record` or `carrier-only` goes through the carrier with its bypass line, the outbox keeping the text; a journal-off receive in either carrier mode is refused; the human relay is the break-glass. **Done**: code #623 (`open_transport`), ADR-064 rule 8 and ADR-041 rule 10 amended 2026-11-16 | PD (`transport/__init__.py`, `send.py`), FC (the two records) | a test per mode: the send's route and its bypass line; a journal-off receive refused in both | S | - |
| W18 | **Done, #618** (j871, found in the 2026-11-14 live check `docs/live-checks/2026-11-14-agentd-restart-held-by-ctl-session.md`). The operator's own row without the relay: a request `fabric-ctl` addresses to its own account loops back in-process to agentd's handler and its reply to the waiter, never through the child; `fabric-ctl` hands the own address to the socket with the others | PD (`gzcoord/carrier/control_link.py`, `control/ctl.py`, `control/presence.py`, `control/queue.py`) | the suite's loopback cases; live, the operator's `control-arrivals.jsonl` shows its own replies as `interweave`, `ok` from 2026-11-15T00:07:08Z, where it showed none before | S | - |
| W12 | **Done, #586** (the relay-stopped read-back is gate 2's). Presence and the other public ops off the relay's outage: control's dual run switched on (`runtime/control/config.json`), and `presence.ask_presence` and `queue.ask_holder` handed to the account's own agentd socket | PD (`control/presence.py`, `control/queue.py`, `control_link.Server`); FC for the switch and ADR-029 | with the relay stopped, an addressed send from one staged account to another is checked and sent without `--force` | M to L | D1 |
| W13 | **Done, #609** (in `carrier-only`, `status.inbox_state` and the status op's `_inbox` read `gzcoord/carrier/position.py`; `drift.inbox` and the `interweave` read are unchanged; the live read-back with the relay stopped is not run). Read position and health without the relay's cursor: `drift.inbox`, `status.inbox_state` and the `interweave` read show the spool's unseen count and the outbox's oldest outstanding and blocked deliveries | PD | `fabric-status` on a `carrier-only` account prints them with the relay stopped; a lagging relay cursor is no longer reported for it | M | W5 |
| W14 | **Done, #587** (`store_step.py` no longer calls `relay_catchup.py`; the live read-back is not run: python-dev-03's j158 on the scratch login fabric-probe, waiting on the owner's root run of its relay cut). A new login without the relay: the roster row, the install and the start become provisioning steps, and `relay_catchup.py` leaves them. `Bootstrap.journal_import` stays until W15: it is best effort and never fails a bootstrap, so a dead relay costs one `!` line (decided 2026-11-17, j849) | PD (`provisioning/store_step.py`, `new_agent.py`); PD-supply (`bootstrap.py`, `relay_catchup.py`); FC countersigns rows | a scratch login provisioned on a host with the relay stopped sends and receives | M | - |
| W15 | **Partly done.** Merged: W15-B (#719, 2026-11-27): `verify_grant`'s relay-row branch is gone, and a grant row whose carrier is empty or whose `sender_verified` is not true is refused. W15-A (#723, 2026-11-28): `RelayTransport` (`transport/relay.py`), the backfill (`backfill.py`) and the inbox's relay half (`inbox_parts/relay.py`) deleted, with the relay acknowledgement; `open_transport` builds the carrier alone in every mode and the default mode is `carrier-only`; the inbox reads no relay section, and the send one only for the presence child's relay token; `parity.py` is the one-carrier health report; a failed send's journal row names the carrier that failed (`send.py`, `--carrier`); `grep` finds no `/api/` call under `tools/fabric/gzcoord/`. Merged with this plan's gate-2 records (#728): the state copy takes the outbox, and `Bootstrap.journal_import` and `episodic_import.py` are deleted. ADR-041 rule 9 and §8 are amended for the import's deletion (2026-11-28). The hooks that ask a session to arm its watch (`session-start.py`, `watch-on-stop.py`) ask `inbox_parts/config.py` `watch_can_run`, not `integration_config`, so a project with no relay section is told to arm and a stop with no watch is blocked there too (j927). Not done: `transport-calls.json` still lists `drift.py`; the integration files keep their relay section, which `integration_config` still reads for control and for the presence child's relay token; the skills and manuals not read again for W15; a suite with no relay fixture in the GZCoord tests not checked. What was asked: `RelayTransport` out of the send and inbox paths, `integration_config` no longer asking for a relay in any mode, the backfill, the acknowledgement log and the relay half of `parity.py` deleted, a one-carrier health report in its place, the state copy taking the outbox, `Bootstrap.journal_import` and `episodic_import.py` deleted with an amendment of ADR-041 rule 9, `transport-calls.json` losing `drift.py`, `verify_grant`'s relay-row branch (`RELAY_CARRIER`) gone, and a failed send's journal row naming the transport that failed | PD, PD-supply (`relay.py`, `episodic_import.py`, `bootstrap.py`), DX (`tools/fabric/github/arm.py`), FC (the 15 integration files, the skills, the manuals, `transport-calls.json`) | `grep` finds no `/api/` call under `tools/fabric/gzcoord/`; `tests/test_arm_cli.py` refuses a grant row whose carrier is the relay; `tools/fabric/transport_calls.py` is clean with the shorter policy; the suite is green with no relay fixture in the GZCoord tests | L | gate 2 |
| W16 | The relay retired (gate 3): control on InterWeave alone, the state stream replaced, the relay unit, its token, its backup timer and `secret_relay.py` removed | PD, FC | sized when gate 3 is asked for | L | gate 3 |

W1 to W14, W17 and W18 are done; gate 1's evidence is filed (items 1 to 4), and so is gate 2's.
The `send.py` fix of §8 item 1 merged (#651), gates 1 and 2 passed, and W15 followed gate 2: what
of it merged and what is not done is its row. W16 follows gate 3. The staged switches of §6 were
operations, not code: fabric-coordinator's, on the owner's word.

## 6. The switch, staged, and its way back

**Three modes, per account.** `relay-record` was the start. In `carrier-record` the carrier was the
primary (its answer is the exit status, the watch waits on it, replay reads the journal) and the
relay a mirror both ways. In `carrier-only` no GZCoord message goes to or comes from the relay.
Since W15-A (#723) that holds in every mode: the modes name the stages below and pick no transport;
the presence ask before an addressed send, control's, still asks the relay outside `carrier-only`.

**Where the mode lives.** Recommended (D10): the account's state directory, written by a signed
control action as `interweave-start` and `interweave-stop` are today, read back by the
`interweave` op, with an environment override for one command that says so on stderr every
time. The default with no state file is a constant (`mode.DEFAULT`), which W15-A (#723) changed
last, to `carrier-only`, before the coordinator's account moved; `open_transport` no longer reads it. W5 built the state file, the signed action
`interweave-mode` and the read. #638 (merged 2026-11-18) built the override:
`GZCOORD_TRANSPORT_MODE` (`transport/mode.py`, `effective`) names the mode for one command, says
so on stderr, wins over the state file (a damaged one too), and is refused when it names no mode
(exit 2 for a send, 7 for the inbox). Send, inbox, replay, the watch and the presence child honoured
it; the signed action, the fleet's reads and the backfill reported the account's file. Since W15-A
the presence child honours it, an addressed send validating it for that child (exit 2), and the
inbox, the replay and the watch read no mode.

**A mode moves only over a carrier started since #613.** A carrier daemon older than #613
(merged 2026-11-14) answers the watch's `wait` op with "unknown op", and a `carrier-record`
watch counts that as the carrier down; nothing gates `interweave-mode` on the daemon's version,
and `interweave-start` restarts nothing whose config is unchanged. Since afe65a56 (2026-11-18)
`fabric-ctl all upgrade fabric` restarts an account's carrier client whenever the range it moves
touches the carrier's code (`upgrade.py` `restart_carrier`); j891's merge does, so its
distribution leaves no client older than #613 on an account the upgrade reports `restarted`.
An account it reports otherwise is not moved (found by python-dev-04 on #613, j891).

**The order is forced by one fact:** a sender in `relay-record` whose carrier is down posts to
the relay alone and exits 0 (`Adapter.post` answers `absent` or `failed`, and `send.py`
`via_mirrors` changes no status). A receiver in `carrier-only` would never see that message. So:

1. Gate 1. Two accounts to `carrier-record`; recommended python-dev-02 and python-dev-03, the
   pair of ADR-064 rule 13. Any sender still reaches them by either carrier.
2. Every account to `carrier-record`, the coordinator's last. From here no send succeeds
   without the carrier, and the relay stays complete through the mirror and the backfill (once §8
   item 1's fix merges; no account moves before it).
3. Gate 2. Two accounts to `carrier-only`, then every account, then the default. As it ran: the
   pair on 2026-11-27, every other account but the coordinator's the same morning, the default
   with W15-A (#723) at 16:59Z on 2026-11-28, and the coordinator's account last, at 21:45Z.

**The way back** from InterWeave alone is, since W15-A, a revert of #723 and then the action below
on each account, `fabric-ctl <login> interweave-mode --mode carrier-record`, never further (the step back from `carrier-only` stops there, below): no
mode builds a relay transport since #723, and before it `open_transport` built the carrier alone in
`carrier-only`, the mode every account's file holds, so a revert alone moves no message to the
relay. An account with no mode file reads `relay-record`, the default before #723, once it is
reverted. The relay, which still runs for control until gate 3, is what the two steps return to.
Before W15-A the way back was the same action with the earlier
mode, one account or all. It took effect
at the next send; a running watch built its transport once (`inbox.py` `main`), so W5's
`mode.Watcher` ended the arm within `MODE_POLL_S` (5 s) of a changed mode. What kept that way
back safe, before W15-A; the last bullet still holds:

- In `carrier-record` the relay has every message (mirror plus backfill), so a step back to
  `relay-record` loses nothing. This holds once the `send.py` fix of §8 item 1 merges: until
  then a send whose relay mirror failed is never backfilled.
- The ledger is not rotated while any account can still read the relay
  (`communication/gzcoord/docs/CARRIER-CONTRACT.md` §6). An account that returns from
  `carrier-only` meets its old relay backlog; `dedup.admit` marks what was shown as `quiet`
  and acknowledges it, so nothing is shown twice.
- From `carrier-only` the step back is to `carrier-record`, not further: the relay's record has
  a hole for that period, and by then no reader uses it (W3). The hole is partly refilled, late:
  in `carrier-only` the backfill leaves the journal's rows as they are and logs nothing (W9), so
  back in `carrier-record` every outbound row the carrier alone took in that period is a
  candidate again, once §8 item 1's fix merges (until then the sent ledger already holds each such
  row and the backfill logs it `present` unposted). A row younger than `backfill.MAX_AGE_S` (12 h) is posted to the relay hours
  after its thread, and an older one is logged `over-age` and not posted. Nothing is shown twice
  (`dedup.admit`: each addressee's ledger already holds the message), but a relay reader sees those rows as
  arriving at the step back.
- If the control plane cannot reach an account, the same signed request goes through
  `fabric-ctl <login> … --via hostexec` to `bin/fabric-op`, for a step back to `carrier-record`
  or `relay-record` only: `fabric-ctl` refuses `carrier-only` over `--via`, because the fleet's
  modes it checks first are read over the relay. The one-command override (`GZCOORD_TRANSPORT_MODE`,
  #638) moves one command, not the account: it is a probe, not a way back.
- The relay, its token and its 6-hourly copy stay as they are until gate 3.

Before W15-A, the step back was due at once on: a delivery outstanding past an agreed age in any outbox, a `blocked` code
other than `NotInRoster`, a roster that fails to verify on any account, or an account the
`interweave` read reports off the channel.

## 7. Decisions only the owner can make

- **D1. How far "InterWeave only" goes now.** Recommended: the data plane first (gates 1 and
  2), with W12 inside gate 2 so that a relay outage no longer stops an addressed send; the
  relay's retirement as gate 3, later. Without W12 the relay carries no message and is still a
  single point of failure for sending one.
- **D2. The intermediate rung.** Recommended: keep `carrier-record` as a stage of its own. It
  is the switch ADR-064 rule 11 describes, it is reversible without loss, and it is what makes
  `carrier-only` safe (§6). (2026-11-18: lossless once §8 item 1's fix merges, #650's review.)
- **D3. #573.** Recommended: merge it now, keep it through `carrier-record`, switch it off at
  `carrier-only` (W9). The owner's choice of 2026-11-12, backfill rather than readers of the
  InterWeave copy, holds for the window; under InterWeave only the readers must read the
  journal anyway (W3), so both are built.
- **D4. A grant read from the journal.** `fabric-pr arm` would read AUTHORIZES and WAIVES from
  the arming login's own journal. Recommended: yes, amending ADR-041 rule 7 to say that a
  message addressed to this login, with a sender its carrier verified, is the message and not
  a history result. It is stronger than today's check, where the relay's sender is a claim.
- **D5. What is given up.** The global seq (`--replay <seq>`, `sent seq`), keyword alerts on
  others' traffic, and a whole-channel record anyone with the token can list. Recommended:
  give up all three; keep the relay's last database copy on Proton Drive, encrypted, for a
  period the owner names, then delete it.
- **D6. A TO-ROLE that arrives before its holder binds.** Accepted, owner 2026-11-15 (W11). Recommended: accept that it is
  decided at arrival, since the presence check already refuses a role with no running holder
  unless forced; the alternative is each carrier keeping every role-addressed message for a
  later binding.
- **D7. Journal-off.** Accepted, owner 2026-11-15 (W17). Recommended: a `GZCOORD_JOURNAL=off` send goes through the carrier with
  its bypass line, since the outbox keeps the text; there is no journal-off receiving, and the
  human relay is the break-glass for an account whose journal cannot be written.
- **D8. The soak and the first accounts.** Accepted, owner 2026-11-15 (gates 1 and 2), as
  recommended: three working days on two accounts and seven days on the fleet at each rung,
  python-dev-02 and python-dev-03 first, the coordinator's account last. **Shortened by the
  owner on 2026-11-18, at both rungs** (`carrier-record` and `carrier-only`): two hours on
  python-dev-02 and python-dev-03, then every account for one day, the coordinator's account
  last. The order and the first two accounts are unchanged.
- **D9. The second host.** Recommended: W10 before gate 2, and the two-host check before any
  agent moves (ADR-064 rule 1, ADR-069 rule 2). One question in it is architect-cto's, not the
  owner's: fabric-h2 cannot open a connection to develop-qzapp
  (`docs/live-checks/2026-11-11-fabric-h2-registered.md`), so whether a login there can send at
  all depends on what InterWeave does over a connection the other side opened. Answered on
  2026-11-29: it can, both ways, over the connection develop-qzapp opened (§7).
- **D10. Where the mode lives.** Recommended: signed action and account state (§6), not a
  committed file: it moves one account in seconds and needs no pull request per stage. The
  cost is that the fleet's modes are read from the accounts, not from git.

**The owner's answers, 2026-11-13**, given in the coordinator's session, each as
recommended:

- D1: the data plane first, through gates 1 and 2. W12 sits inside gate 2. Retiring the relay,
  the control plane included, is a later gate 3.
- D2 and D10: three rungs, `relay-record`, then `carrier-record`, then `carrier-only`. A signed
  action moves each account, and the account's state keeps its mode. python-dev-02 and
  python-dev-03 go first, the coordinator's account last.
- D4: `fabric-pr arm` may read AUTHORIZES and WAIVES from the arming login's own journal, but
  only for a row addressed to that login whose sender the carrier verified. That is the owner's
  answer as given. Two things are fabric-coordinator's, not the owner's: the verified sender
  must be the message's `FROM`, as arm already required of the relay's sender (in W4's row from
  2026-11-13); and a row the relay brought is judged as before, its sender a claim, so that
  accounts still in `relay-record` can arm (made explicit on 2026-11-14, when W4 was folded). That second half ended with W15-B (#719), after gate 2's evidence and before the coordinator's account moved (§4, W15).
  ADR-041 rule 7 is amended on this pull request, with W4.
- D5: give up all three. The owner has not yet named the retention period for the relay's
  last database copy.
- D9, in part: fabric-h2 gets a public InterWeave address and port, which the owner accepted on
  2026-11-14 (#597). A login there sends without dialling out: the 2026-11-29 two-host read-back
  carried messages both ways and fabric-ctl's control over the connection develop-qzapp opened, and
  fabric-h2 dials nobody (`docs/live-checks/2026-11-29-two-host-read-back-data.md`, `-control.md`).
  Its limits: on fabric-h2 only a throwaway login (`fabric-probe-h2`) was read, and on
  develop-qzapp only the coordinator's; an action signed by fabric-h2's own operator key, ordered
  from fabric-h2, was not read; and the route of two `gateway` answers in the log was not traced.

## 8. What happens first

W1 to W14, W17 and W18 are done: #573 is merged and its real-carrier read-back is the 2026-11-15
drill's record, both drills are filed, and so is the 2026-11-18 parity report. What is left,
in this order (gate 1's word was given on 2026-11-18, on items 1 to 4 of §4):

1. **The `send.py` fix** #650's review found: in every mode `send.py` puts a send on the sent ledger once its
   primary took it, whether or not the relay did (`record_sent` after `send_primary`), and the
   backfill logs a ledger row `present` without posting it. So a `carrier-record` send whose relay
   mirror failed, a `carrier-only` send, and a send under `GZCOORD_TRANSPORT_MODE=carrier-only`
   each leave a hole in the relay's record, and the way back in §6 is not lossless
   (REQUEST 01a1ed4e-82ec to python-dev). Done: #651 merged on 2026-11-18, and since then the
   ledger keeps an `id` only for a send the relay answered 2xx.
2. **The gates**, each on the owner's word and the records in §4; W15 after gate 2 (merged as
   #719 and #723; its row says what is not done), W16 after gate 3. D8's soak follows gate 1's word, not before it: the word moves python-dev-02 and
   python-dev-03 to `carrier-record` (§6 step 1) and they soak two hours; then every account
   moves, the coordinator's last, and the fleet soaks one day, which is gate 2's first item.
   Gate 2's word repeats both at `carrier-only`: two hours on the pair, then one day on every
   account, the coordinator's last (D8 as the owner shortened it on 2026-11-18).
   Every account was in `carrier-record` by 2026-11-18T13:17Z. The day's soak is read in
   blueteam-fabric's `docs/live-checks/2026-11-19-carrier-record-soak.md`:
   nothing stranded or blocked. In one send the carrier did not accept and the relay mirror took a
   copy (exit 3, by design). That kind of failure leaves no durable line, so a `carrier-only` soak
   could not count it. A line for the primary's failure, which parity reads, was to come before
   that rung (python-dev, REPLY 01a1f431-e266); it came with #673 (merged 2026-11-21, f73f9611):
   `send.py` writes the `primary` row and parity names a send the carrier did not accept.
