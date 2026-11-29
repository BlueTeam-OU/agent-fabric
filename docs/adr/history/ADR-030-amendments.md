# ADR-030 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-27 — HELLO and GOODBYE retired

The owner, to the fabric-coordinator session: "i think it's time to
remove hello and goodbye from gzcoord protocol".

Rule 7 said the two types were deprecated: SHOULD NOT be sent, still
accepted by a conforming parser. Since presence replaced them, nothing
sends either: the launcher no longer does, and the one generator,
`gzmsg.mjs hello`, had no caller outside its own tests. They are retired
inside GZCOORD/1 (agent-fabric ADR-032, amended the same day): a parser
rejects a message of either type and names it as retired. This narrows
the accepted set, which GZCOORD/1 allows (ADR-032 rule 4); an earlier
reader still accepts every message a current sender emits. The inbox
keeps acknowledging one from an old session without delivering it. Rule 6 follows the inbox: a replay by seq of a retired type shows its
metadata line only, since the type carries no addressing field. §2, §7,
the Scope, the References and the DIGEST say the types are retired.

### Amendment 2026-11-22 — A relay that is down no longer leaves presence unknown under dual

§6 said presence was only as available as the relay and the control
agents. Since BlueTeam-OU/agent-fabric#586 (merged ce5991a7), under
`control_carrier` `dual`, the presence check also hands its request to the
asking account's own agentd, which carries it over InterWeave, so a relay
that is down no longer makes every addressee unknown; control agents that
are down still do. With `control_carrier` naming InterWeave alone the check
never touched the relay (since e494899a), which the old sentence also
missed; a send's own address is still asked by the relay alone under
`dual`, outside the transport mode `carrier-only` (ADR-029 rule 18). ADR-029 rule 18 (A 2026-11-22) has the mechanism.

### Amendment 2026-11-28 — Gate 2: presence in carrier-only asks no relay

What changed: rule 3 said a relay that refuses the token skips the
presence check. That holds only where the check posts to the relay. In
`carrier-only` `control/presence.py` `ask_presence` posts nothing to
the relay and asks the account's own agentd alone,
over control's second carrier, raising when `control_carrier` names no
second carrier. `send.py` `main` hands the child the account's relay
token for every addressed send and, in `carrier-only`, says nothing of
one it cannot read (since W15-A, #723; #638 had it look for none
there), so the token is not used. `send.py` `asked_presence` reads that failure as
"unavailable" (only a 401 or 403 from the relay is a skip), so the send
stops with exit 4 unless `--force`. With every account in
`carrier-only`, that is the fleet's path. Drill B exercised presence
with the relay stopped: `gzcoord-send`'s check passed for the
coordinator's two REQUESTs, then sent from `carrier-record`, and the
`carrier-only` pair's REPLYs were sent
(`docs/live-checks/2026-11-26-gate-2-drills.md`, W12's read-back).

§6's first bullet said a message to a login with no session waits in
the relay. Under `carrier-only` it waits in the addressee's carrier
spool: the receiving carrier runs without a session, journals, spools
and receipts, and the inbox shows the spool at the next watch.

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

ADR-033, ADR-064, ADR-041 rule 7 and ADR-069 §1 are amended the same
day.
