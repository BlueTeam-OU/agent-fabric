# ADR-033 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-30 — Doppler is retired: the store holds what Doppler held

Doppler is removed from the fabric (ADR-038, agent-fabric #69): every
account reads its own store, and the coordinator's templates and
signing key live in the coordinator's store. Rule 6: the relay token comes from the
account's own store.

### Amendment 2026-10-04 — cccc recorded as a refused alternative

The owner refused cccc (github.com/ChesterRa/cccc) as the GZCoord
transport on 2026-09-15. The refusal and its reasons lived only in
gzapp's architect-cto rationale slice
`gzcoord-transport-why-not-cccc`, distilled 2026-09-28, while the
transport is the fabric's subject. architect-cto-01 asked for the
row in its rationale staging pass (message
01a10636-a49d-7faa-8c86-9ebcbc284886); the gzapp slice is deleted at
the next drain. Nothing about the decision changes: §3 gains the
alternative the owner had already refused, with the reasons the slice
gave.

### Amendment 2026-10-13 — a persona marked as AI is not a human-style identity (ADR-056)

Rule 3's reason is an agent "appearing to be" a person. ADR-056 gives
agents personas — a first name, a scientist's surname, an illustrated
avatar — always behind the prefix "AI", so a persona discloses what it
is; rule 3 now says so, and still forbids any identity that passes for a
person. The owner's words, in the coordinator's session: "only we should
keep ai agent clearly identificable as such".

### Amendment 2026-10-28 — A second host is reached over InterWeave, not by the relay

What changed: §7's first two bullets were stale. A second host is
reached over InterWeave (ADR-064 rule 1's next milestone), not by a
relay URL; InterWeave already carries GZCOORD/1 beside the relay on its
host (ADR-064), and ADR-029 rule 18 adds the control records once
its carrier is built.

Why: the same day's ADR-029 and ADR-064 amendments (agent-fabric j422).

### Amendment 2026-11-18 — The data plane's first gate: an account in `carrier-record` has InterWeave as its record, the relay as its mirror

What changed: §2's third bullet said the relay is the transport, and
§7 that it stays the record until the owner's word. For GZCoord
messages the record now moves account by account, under the mode
ADR-064 §7 names: an account in `carrier-record` has InterWeave as its
transport of record (its send's exit status is the carrier's answer,
its watch waits on the carrier, its replay reads the journal) and the
relay as its mirror both ways; an account in `relay-record` is as
before. The amendment does not say the mirror is complete: #650's
review found that `send.py` writes a send to the sent ledger once its
primary took it, whether or not the relay did (a `carrier-record` send
whose mirror failed, any `carrier-only` send, a send under `GZCOORD_TRANSPORT_MODE=carrier-only`),
and the backfill then logs it `present` without posting it. That is a defect in `send.py`, sent to python-dev
(REQUEST 01a1ed4e-82ec), and no account moves to `carrier-record`
before its fix merges (cutover plan §8 item 1). Control stays on
the relay (ADR-029). §8 says the same.

Why: gate 1 of the cutover plan
(`docs/proposals/gzcoord-interweave-only-cutover.md` §4). Its evidence
is filed: #573's real-carrier read-back, the rollback drill
(`docs/live-checks/2026-11-12-interweave-drills.md`), the relay-outage
drill (`docs/live-checks/2026-11-15-relay-outage-drill.md`) and a parity
report with no InterWeave miss over 562 pairs
(`docs/live-checks/2026-11-18-interweave-parity.md`). Rule 7, the human
relay when the relay is down, changes at gate 2, when an account leaves
the relay altogether.

Accepted by the owner, 2026-11-18, in the coordinator's session (gate
1's word). ADR-064 §2, rules 7 and 11 are amended the same day.

### Amendment 2026-11-28 — Gate 2: the relay carries control only

What changed: §2 said an account in `carrier-record` has InterWeave as
its record and one in `relay-record` the relay's; it now names the third
mode, `carrier-only`, in which nothing in the send or inbox path calls
the relay (`transport/__init__.py` `open_transport` builds no relay
transport), and says every account is in it, so the relay carries
control only. An account with no `transport-mode.json` reads
`mode.DEFAULT`, which W15-A (#723) made `carrier-only`, and since W15-A
no mode builds a relay transport in the send or inbox paths.

Rule 5 said the hosting session's start brings the relay up when it is
not answering. `inbox.py` `main` called `start_relay`
(`inbox_parts/relay.py`) only outside `carrier-only`, and W15-A (#723)
deleted it with its module before the hosting account moved, so no session start
brings the relay up; the unit, which `bootstrap.py`
`Bootstrap.relay` enables and starts and which restarts on failure
(`Restart=on-failure`), is what keeps it up. An operator's stop holds: a clean stop is not a
failure, and no session start overrides it.

Rule 7's trigger was "when the relay is down". Under a carrier mode the
relay being down stops no message; what stops a send is the sender's own
carrier not accepting it, which `gzcoord-send` answers with exit 3 (its
contract in `send.py`). An addressee whose carrier is down is not a
trigger: the sender's outbox retries to the receipt, 1 s doubling to
5 min, never given up without its operator (`carrier/record.py`
`backoff`), as drill A showed. The procedure itself is unchanged; §2's
fourth bullet now points to rule 7's trigger.

§6's first bullet said a relay outage leaves no session receiving and
the control plane answering nothing; under `carrier-only` messages do
not depend on it, and under `dual` the control ops also ride InterWeave
(drill B's W12 read-back: presence 30 of 30 with the relay down). The
state stream is still read from the relay (the fleet deck's dots read
idle during drill B), which is gate 3's. §7 and §8 say the same.

Why: gate 2 of the cutover plan
(`docs/proposals/gzcoord-interweave-only-cutover.md` §4, "the relay
carries no GZCoord"). Its evidence: the fleet's `carrier-record` soak,
0 stranded (`docs/live-checks/2026-11-19-carrier-record-soak.md`); the
carrier-outage drill A and the relay-stop drill B, with W12's read-back
(`docs/live-checks/2026-11-26-gate-2-drills.md`, filed on #708), where
five of the six GZCoord functions were exercised; and the sixth on
2026-11-27: the relay stopped from 07:03:59Z to 07:06:03Z with
python-dev-02 and python-dev-03 in `carrier-only`, a DECISION from
python-dev-02 (01a21bd1-d8dd) replayed with carrier `interweave` and
`sender_verified` true, and `fabric-pr arm 716 --dry-run
--authorization` passing the journal, verified-sender, head and
presence-over-control steps, refused only at the role check, as it
should be. That last check's evidence is the coordinator's runtime
state, not in the tree. The switch: python-dev-02 and python-dev-03
in `carrier-only` from 07:03:45Z on 2026-11-27, their soak passed with
0 stranded; every other account but the coordinator's moved between
09:14:43Z and 09:21:02Z that day. W15-B (#719) merged at 21:03Z that
day and W15-A (#723) at 16:59Z on 2026-11-28; the coordinator's
account moved last, at 21:45Z on 2026-11-28, once
accountant-ee-blueteam-ou, registered by #726, read `carrier-only`:
31 accounts, read back 31 of 31 in `carrier-only`, 0 stranded.
Control stays `dual` on the relay until gate 3 (ADR-029 rule 18).

The owner's word, 2026-11-27, in the coordinator's session: "1 do last
check 2 arm when green the 3 do the switch", after the word of
2026-11-26: "Interweave must become the only transport as soon as you
have completed eventual remaining steps".

ADR-064 (§2, rules 8, 11 and 14), ADR-041 rule 7, ADR-030 rule 3 and
ADR-069 §1 are amended the same day.

### Amendment 2026-11-28 — W15: one transport, the mode picks none

What changed: since W15-A (#723, merged 2026-11-28 16:59Z)
`transport/__init__.py` `open_transport` builds the carrier alone in
every mode. §2's third bullet said the record is the account's mode's,
the relay in `relay-record` and a mirror in `carrier-record`; it now
says that was so while the fleet moved, and that the modes name those
stages: InterWeave alone carries GZCoord messages in every mode and
with no mode file, and what still asks the relay is control's (the
presence ask outside `carrier-only`, `control/presence.py`
`ask_presence`, and the job intake) and three readers outside
`carrier-only`: `status.py` `inbox_state`, which reads the relay
channel's cursor when `carrier/position.py` `for_mode` gives no
position, the control status op's `_inbox` (`control/ops`), which
reads the same cursor under the same condition, and the Stop hook, which probes the relay unless
`watch-on-stop.py` `carrier_leads` reads a carrier mode.

Rule 7 on main said "When the relay is down"; gate 2's amendment above
makes the trigger the sender's own transport of record, and this one
names it: the account's own carrier, in every mode. §6's first bullet
on main said that with the relay down "no session receives anything";
it now says every account sends and receives GZCoord messages without
it, in any mode since W15. §8 on main named the relay the record of an
account in `relay-record` and the mirror of one in `carrier-record`; it
now says no mode puts a GZCoord message on the relay.

Rule 5 on main said "The hosting session's start brings it up when it
is not answering"; gate 2's amendment above says why no session start
does now: #723 deleted `start_relay` with `inbox_parts/relay.py`. This
one adds that it holds in every mode, not only in `carrier-only`: no
inbox path starts or probes the relay in any mode.

The way back from InterWeave alone is no mode move alone: it is a
revert of #723, then each account moved with `fabric-ctl <login>
interweave-mode --mode carrier-record`, and no further: from
`carrier-only` the step back stops at `carrier-record` (the plan's §6). Before #723
`open_transport` built the carrier alone in `carrier-only`, the mode
every account's file now holds, so a revert alone puts no message on the
relay; an account with no mode file reads `relay-record`, the default
before #723, once it is reverted. The relay still runs, for control,
until gate 3.

Why: the plan's W15 (`docs/proposals/gzcoord-interweave-only-cutover.md`
§5) merged; gate 2's amendment of the same day still described the
modes as choosing a transport. No new decision: the records follow
what merged, under the owner's word of 2026-11-26, "Interweave must
become the only transport as soon as you have completed eventual
remaining steps".

ADR-064 (§2, rules 7, 9, 11 and 14, §6) is amended the same day.

### Amendment 2026-12-02 — Gate 3: control leaves the relay

ADR-029 was amended the same day: `runtime/control/config.json`
`control_carrier` names InterWeave alone, after gate 3's read-backs.
After gate 2 the relay carried control only; now it carries neither
GZCoord messages nor control, and stays up, by its unit, until the
record that retires it supersedes rules 5 and 6. §2's third bullet
says control rode the relay until gate 3 and drops the job intake from
what still asks the relay, since it runs `fabric-ctl`, which no longer
does; §6's first bullet says what was a single point of failure; §7's
second bullet and §8 follow. Evidence:
`operator/docs/live-checks/2026-12-02-gate-3-state-readers-off-the-relay.md`.

### Amendment 2026-12-19 — the Stop hook reads no mode file and probes no transport

§2 third bullet named `watch-on-stop.py` among the readers of the mode file, probing the relay in `relay-record` or when the mode could not be read; ADR-064 rule 11 named it too, probing the relay or the carrier by the account's mode. #909 removed the relay-down marker and the relay and carrier probes from the hook (ad7562f24), and at its head the hook reads no mode file and opens no socket: a session without a running watch is asked for one like any other. The bodies said what the hook no longer does; the readers are now `fabric-status`'s inbox line alone (§2) and, in ADR-064, the presence ask, the position report and the send's token line. The 2026-11-28 notes stay as written, true of their day (#909 round 1 F4).
