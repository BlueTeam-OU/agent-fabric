#!/usr/bin/env python3
"""tools/fabric/gzcoord/carrier/engine.py (ADR-064 rules 5-9) with two or
three engines joined by fake daemons (tests/interweave_fake.py): a send is
done on the recipient's receipt and not on the daemon's acceptance; a loss
the daemon cannot see is resent under the same transport id and journaled
once; TO-ROLE and broadcast are receipted by members that filter them; an
unreadable copy, an unrostered sender and a journal that fails earn no
receipt and no admission; FROM against the roster is a verdict; a lost
session is reopened; a roster that does not verify carries nothing. Plain
script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from gzcoord.carrier import arrivals, engine, framing, ipc, record, roster  # noqa: E402
from gzcoord.inbox_parts.tokens import for_me  # noqa: E402
from interweave_fake import FakeDaemon  # noqa: E402

fails = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"\n{detail}"))
    fails += 0 if ok else 1


def until(cond, seconds: float = 8.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def parse(text: str):
    first, _, rest = text.partition("\n")
    if not first.startswith("[GZCOORD/1] "):
        raise ValueError("not a GZCOORD/1 message")
    meta = {}
    for line in rest.split("\n"):
        if not line.strip():
            break
        k, _, v = line.partition(": ")
        meta[k] = v
    return first[12:], meta


def msg(mid: str, frm: str, *, to: str | None = None, to_role: str | None = None, broadcast=False,
        body: str = "hello", mtype: str = "INFO") -> str:
    addr = f"TO: {to}\n" if to else f"TO-ROLE: {to_role}\n" if to_role else "BROADCAST: true\n" if broadcast else ""
    return f"[GZCOORD/1] {mtype}\nFROM: {frm}\nROLE: r\n{addr}MESSAGE-ID: {mid}\nSUBJECT: s\n\nCONTEXT:\n{body}\n"


def receipts_for(node, mid: str) -> int:
    """How many receipts this node's daemon was asked to send for `mid`."""
    return sum(1 for s in node.daemon.sends if s["payload"]["media_type"] == framing.MEDIA_RECEIPT
               and ipc.unb64u(s["payload"]["bytes"]).decode() == mid)


def gone(node, mid: str, to: str) -> bool:
    """The delivery is done (receipt or abandon), not merely absent."""
    d = node.box.deliveries.get((mid, to))
    return d is not None and d.receipt_at is not None


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


def pid(n: int) -> str:
    return f"12D3KooWFake{n:040d}"[:52]


class Node:
    def __init__(self, root: str, login: str, n: int, slug: str, rows: list[dict], clock: Clock,
                 journal_fail: list | None = None, host: str = "h") -> None:
        self.login, self.slug, self.clock = login, slug, clock
        d = os.path.join(root, login)
        os.makedirs(d)
        self.daemon = FakeDaemon(d, peer=pid(n))
        self.journal_rows: list[tuple[str, str]] = []
        self.journal_senders: dict[str, str] = {}      # message id -> the sender the carrier passed the journal
        self.own_outbound: set[str] = set()   # ids whose outbound row the sender's journal holds: an own-address copy is its echo
        self.already: set[str] = set()        # ids the relay's inbox journaled first: the journal answers "same"
        self.arrivals_when_journaled: dict[str, int] = {}     # how many arrival lines existed when the journal was called
        self.journal_fail = journal_fail if journal_fail is not None else [False]
        iso = lambda: "2026-10-24T12:00:00Z"  # noqa: E731
        self.rows = rows
        self.me = engine.Me(f"agent-{login}", login, f"{host}/{login}", slug)
        self.box = record.Outbox(os.path.join(d, "iw"), iso_now=iso)
        self.ledger_path = os.path.join(d, "gzcoord-shown.jsonl")
        self.spool = arrivals.Spool(os.path.join(d, "iw"), self.ledger_path, iso_now=iso)
        self.log = arrivals.ArrivalLog(os.path.join(d, "arrivals.jsonl"), iso_now=iso)
        self.roster_ok = [True]
        self.carrier = engine.Carrier(
            me_fn=lambda: self.me, roster_fn=self._roster, outbox=self.box, spool=self.spool, arrival_log=self.log,
            connect=lambda: ipc.Session.open(self.daemon.path, endpoint="gzcoord", kind="automated-client"),
            journal=self._journal, parse=parse, for_me=for_me, host=host, clock=clock, iso_now=iso)
        self.thread = threading.Thread(target=self.carrier.run, daemon=True)

    def _roster(self):
        if not self.roster_ok[0]:
            raise roster.RosterError("does not verify")
        if getattr(self, "roster_breaks", False):
            raise OSError("git could not run")
        return roster.Roster("gzcoord", "gzcoord", (47100, 47199), tuple(self.rows), getattr(self, "hosts", None)), self.rows

    def _journal(self, text: str, ts: str, sender: str) -> str:
        if self.journal_fail[0]:
            raise OSError("journal is held")
        _, meta = parse(text)
        self.journal_senders[meta["MESSAGE-ID"]] = sender
        self.arrivals_when_journaled.setdefault(meta["MESSAGE-ID"], len(self.arrivals()))
        if meta["MESSAGE-ID"] in self.already:
            return "same"
        if meta["MESSAGE-ID"] in self.own_outbound and sender == self.me.address:
            return "same"       # episodic.inbound: the echo of the sender's own outbound row settles it and writes no inbound row
        key = (meta["MESSAGE-ID"], text)
        if key in self.journal_rows:
            return "same"
        self.journal_rows.append(key)
        return "written"

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.carrier.stop.set()
        self.thread.join(timeout=10)
        self.daemon.close()
        self.box.close()

    def arrivals(self) -> list[dict]:
        try:
            return [json.loads(l) for l in open(self.log.path)]
        except FileNotFoundError:
            return []


def mkrows(names: list[str]) -> list[dict]:
    return [{"agent_id": f"agent-{n}", "login": n, "peer_id": pid(i), "endpoint": "gzcoord", "port": 47100 + i,
             "identity_show": "", "login_signature": "", "countersignature": ""} for i, n in enumerate(names)]


def journal_roundtrip() -> None:
    """main.journal_inbound against a scratch journal: the row's sender read back
    is the address the carrier passed, not the copy's FROM."""
    import episodic
    from gzcoord.carrier import main as carrier_main
    agent_id = "01a0f782-7e06-7dee-811f-0a860ed93bf3"
    with tempfile.TemporaryDirectory(prefix="gz-ce-") as d:
        path = os.path.join(d, "e.db")
        real = episodic.connect
        episodic.connect = lambda: real(path, agent_id)
        try:
            claimed = msg("J-1", "h/gamma", to="h/beta")
            out = carrier_main.journal_inbound(claimed, "2026-10-28T12:00:00Z", "h/alpha")
            conn = real(path, agent_id)
            try:
                got = conn.execute("SELECT sender FROM episodes WHERE message_id='J-1'").fetchall()
                # positive control: without a verified sender (the relay's path) the claim is the row's
                episodic.inbound(conn, [{"content": msg("J-2", "h/gamma", to="h/beta"), "seq": None, "ts": "2026-10-28T12:00:00Z"}])
                ctl = conn.execute("SELECT sender FROM episodes WHERE message_id='J-2'").fetchall()
            finally:
                conn.close()
        finally:
            episodic.connect = real
    check("journal_inbound writes the row under the verified sender, not the FROM", out == "written" and got == [("h/alpha",)], f"{out} {got}")
    check("... and a record with no sender keeps the FROM (the control that the read-back is live)", ctl == [("h/gamma",)], str(ctl))


def cross_host() -> None:
    """ADR-064 rule 2 (W10): a roster row's host is the agent's address. alpha is on h, zeta's row names h2."""
    with tempfile.TemporaryDirectory(prefix="gz-eng-h2-") as d:
        clock = Clock()
        rows = mkrows(["alpha", "zeta"])
        rows[0]["host"], rows[1]["host"] = "h", "h2"
        a = Node(d, "alpha", 0, "dev", rows, clock)
        z = Node(d, "zeta", 1, "dev", rows, clock, host="h2")
        nodes = [a, z]
        a.daemon.routes = {pid(0): a.daemon, pid(1): z.daemon}
        z.daemon.routes = dict(a.daemon.routes)
        try:
            for n in nodes:
                n.start()
            until(lambda: all(n.carrier.session is not None for n in nodes))
            res = a.carrier.handle_request({"op": "send", "message_id": "X-1", "text": msg("X-1", "h/alpha", to="h2/zeta")})
            check("a TO on another host is queued to its roster row", res["carried"] == 1 and res["queued"] == 1, str(res))
            check("... and the receipt completes it", until(lambda: not [x for x in a.box.outstanding() if x.mid == "X-1"]))
            res = a.carrier.handle_request({"op": "send", "message_id": "X-2", "text": msg("X-2", "h/alpha", to="h/zeta")})
            check("a TO naming the login on the wrong host is not carried (positive control for the host match)",
                  res["carried"] == 0 and res["queued"] == 0, str(res))
            res = z.carrier.handle_request({"op": "send", "message_id": "X-3", "text": msg("X-3", "h2/zeta", to="h/alpha")})
            check("the reverse direction: zeta's TO h/alpha is carried to alpha's row",
                  res["carried"] == 1 and until(lambda: any(r[0] == "X-3" for r in a.journal_rows)), str(res))
            check("an arrival from a row on another host is ok and journaled under its own host",
                  until(lambda: "X-1" in z.journal_senders) and z.journal_senders["X-1"] == "h/alpha"
                  and a.journal_senders.get("X-3") == "h2/zeta"
                  and [x["verdict"] for x in a.arrivals() if x["mid"] == "X-3"] == ["ok"], str((a.journal_senders, a.arrivals())))
        finally:
            for n in nodes:
                n.stop()


def coordinator_host() -> None:
    """ADR-064 rule 2 (A 2026-11-29): a row without host is on the coordinator's host, the registry's one without ssh.
    alpha's row names none (so alpha is on "coord"), zeta's row names h2; the one rule serves recipients and FROM on both."""
    with tempfile.TemporaryDirectory(prefix="gz-eng-coord-") as d:
        clock = Clock()
        rows = mkrows(["alpha", "zeta"])
        rows[1]["host"] = "h2"
        hosts = {"coord": {"ssh": None}, "h2": {"ssh": "op@h2", "interweave_address": "10.9.0.2"}}
        a = Node(d, "alpha", 0, "dev", rows, clock, host="coord")
        z = Node(d, "zeta", 1, "dev", rows, clock, host="h2")
        nodes = [a, z]
        for n in nodes:
            n.hosts = hosts
            n.carrier.refresh_roster()  # the carrier read the roster at construction, before the registry was attached
        a.daemon.routes = {pid(0): a.daemon, pid(1): z.daemon}
        z.daemon.routes = dict(a.daemon.routes)
        try:
            for n in nodes:
                n.start()
            until(lambda: all(n.carrier.session is not None for n in nodes))
            res = z.carrier.handle_request({"op": "send", "message_id": "C-1", "text": msg("C-1", "h2/zeta", to="coord/alpha")})
            check("on h2, a TO coord/alpha is carried to the hostless row", res["carried"] == 1 and res["queued"] == 1, str(res))
            res = z.carrier.handle_request({"op": "send", "message_id": "C-2", "text": msg("C-2", "h2/zeta", to="h2/alpha")})
            check("... and the hostless row is not on h2 (positive control: h2/alpha carries nothing)",
                  res["carried"] == 0 and res["queued"] == 0, str(res))
            res = a.carrier.handle_request({"op": "send", "message_id": "C-3", "text": msg("C-3", "coord/alpha", to="h2/zeta")})
            check("on the coordinator's host, a TO h2/zeta is carried to the h2 row", res["carried"] == 1 and res["queued"] == 1, str(res))
            res = a.carrier.handle_request({"op": "send", "message_id": "C-4", "text": msg("C-4", "coord/alpha", to="coord/zeta")})
            check("... and the h2 row is not on the coordinator's host", res["carried"] == 0 and res["queued"] == 0, str(res))
            check("FROM: the hostless row's arrival is journaled as coord/alpha on h2, the h2 row's as h2/zeta on coord",
                  until(lambda: "C-1" in a.journal_senders and "C-3" in z.journal_senders)
                  and a.journal_senders["C-1"] == "h2/zeta" and z.journal_senders["C-3"] == "coord/alpha",
                  str((a.journal_senders, z.journal_senders)))
            own = rows[1]
            own.pop("host")
            z.carrier.refresh_roster()
            check("a roster re-signed so that h2's own row names no host carries nothing (rule 3: it would be on the coordinator's host)",
                  z.carrier.rows == [], str(z.carrier.rows))
            own["host"] = "h2"
        finally:
            for n in nodes:
                n.stop()


def uid(n: int) -> str:
    """A MESSAGE-ID in the shape --replay accepts: the doorbell names only such an id."""
    return f"0193a1b2-c3d4-7e5f-8a9b-{n:012x}"


def doorbell() -> None:
    """ADR-064 rule 15: the sender rings the recipient's claude endpoint once, after the receipt of a direct TO; best
    effort, counted, never retried; a doorbell that reaches gzcoord is no message. beta's claude endpoint is held by a
    session, gamma's by none (RemoteEndpointUnavailable)."""
    with tempfile.TemporaryDirectory(prefix="gz-eng-bell-") as d:
        clock = Clock()
        rows = mkrows(["alpha", "beta", "gamma"])
        a = Node(d, "alpha", 0, "dev", rows, clock)
        b = Node(d, "beta", 1, "dev", rows, clock)
        c = Node(d, "gamma", 2, "ops", rows, clock)
        nodes = [a, b, c]
        full = {pid(0): a.daemon, pid(1): b.daemon, pid(2): c.daemon}
        for n in nodes:
            n.daemon.routes = dict(full)
        b.daemon.held.add(roster.CLAUDE_ENDPOINT)
        bells = lambda mid_: [s for s in a.daemon.other_sends if mid_ in ipc.unb64u(s["payload"]["bytes"]).decode()]  # noqa: E731
        rang = lambda node, mid_: [x for x in node.daemon.endpoint_inbox.get(roster.CLAUDE_ENDPOINT, [])  # noqa: E731
                                   if mid_ in x["data"].decode()]
        send = lambda mid_, text: a.carrier.handle_request({"op": "send", "message_id": mid_, "text": text})  # noqa: E731
        try:
            for n in nodes:
                n.start()
            until(lambda: all(n.carrier.session is not None for n in nodes))

            # -- a direct TO rings once, after its receipt, not on its send ---------------
            m1 = uid(1)
            a.daemon.routes = {}                       # accepted, never delivered: no receipt yet
            send(m1, msg(m1, "h/mallory", to="h/beta", mtype="REQUEST", body="SECRET-BODY"))
            check("doorbell: a direct TO posted and still without its receipt rings nothing (not on the send)",
                  until(lambda: a.box.deliveries[(m1, "beta")].posted) and time.sleep(0.5) is None
                  and not bells(m1) and not gone(a, m1, "beta"), str(a.daemon.other_sends))
            a.daemon.routes = dict(full)
            clock.t += 2.0
            check("doorbell: on the receipt, one doorbell to the recipient's PeerId, endpoint claude, its own media type",
                  until(lambda: gone(a, m1, "beta")) and until(lambda: len(rang(b, m1)) == 1)
                  and [(s["peer"], s["endpoint"], s["payload"]["media_type"]) for s in bells(m1)]
                  == [(pid(1), "claude", framing.MEDIA_DOORBELL)], str(a.daemon.other_sends))
            text = rang(b, m1)[0]["data"].decode() if rang(b, m1) else ""
            check("doorbell: its text is the carrier's: the MESSAGE-ID, the roster's sender address (not the FROM), the type,"
                  " the --replay read; no SUBJECT, no body",
                  text == framing.doorbell(m1, "h/alpha", "REQUEST").data.decode()
                  and "mallory" not in text and "SECRET-BODY" not in text and "SUBJECT" not in text, text)
            # The fake records the send before direct_send returns and the engine counts it: wait, don't read once.
            check("doorbell: an accepted one is counted", until(lambda: a.carrier.counters.doorbells == 1),
                  str(a.carrier.counters))
            check("doorbell: beta's gzcoord carrier never saw it: nothing unreadable, nothing journaled twice",
                  b.carrier.counters.unreadable == 0 and len([r for r in b.journal_rows if r[0] == m1]) == 1)
            # a second receipt for the settled delivery (the recipient answers every repeat copy)
            a.carrier.handle_event(a.carrier.session, {"event_type": "message.direct", "data": {
                "message_id": "a" * 32, "mode": "direct", "source_peer": pid(1), "source_endpoint": "gzcoord",
                "destination_endpoint": "gzcoord", "received_at": 0,
                "payload": {"media_type": framing.MEDIA_RECEIPT, "bytes": ipc.b64u(m1.encode())}}})
            time.sleep(0.5)
            check("doorbell: a receipt again for a delivery already rung rings nothing", len(bells(m1)) == 1, str(bells(m1)))

            # -- what rings nothing ------------------------------------------------------------
            m_role, m_all, m_hello, m_self = uid(2), uid(3), uid(4), uid(5)
            send(m_role, msg(m_role, "h/alpha", to_role="dev"))
            send(m_all, msg(m_all, "h/alpha", broadcast=True))
            send(m_hello, msg(m_hello, "h/alpha", to="h/beta", mtype="HELLO"))
            res = send(m_self, msg(m_self, "h/alpha", to="h/alpha"))
            check("doorbell: TO-ROLE, broadcast and presence reach their receipts (the control for what follows)",
                  until(lambda: all(gone(a, m, t) for m, t in ((m_role, "beta"), (m_role, "gamma"), (m_all, "beta"),
                                                               (m_all, "gamma"), (m_hello, "beta"))))
                  and res["carried"] == 1)
            time.sleep(0.5)
            check("doorbell: none of them rings: not TO-ROLE, not broadcast, not presence, not a send to this agent itself",
                  not any(bells(m) for m in (m_role, m_all, m_hello, m_self)) and not rang(c, m_role),
                  str(a.daemon.other_sends))
            # A TO beside BROADCAST: true is carried to every member (recipients()), so it is a broadcast copy too,
            # though its TO names beta: the validator refuses the pair, the carrier's own rule must still hold.
            m_both = uid(13)
            send(m_both, msg(m_both, "h/alpha", to="h/beta").replace("TO: h/beta\n", "TO: h/beta\nBROADCAST: true\n"))
            check("doorbell: a TO beside BROADCAST: true goes to every member and rings nothing",
                  until(lambda: gone(a, m_both, "beta") and gone(a, m_both, "gamma")) and time.sleep(0.5) is None
                  and not bells(m_both), str(bells(m_both)))

            # -- refusals: counted, dropped, never retried, the delivery settled ----------------
            m_un = uid(6)
            send(m_un, msg(m_un, "h/alpha", to="h/gamma"))
            check("doorbell: RemoteEndpointUnavailable (no session holds gamma's claude) is counted",
                  until(lambda: a.carrier.counters.doorbell_unavailable == 1), str(a.carrier.counters))
            clock.t += 400
            time.sleep(0.6)
            delivered = {(x["mid"], x["to"]): x["state"] for x in record.read_deliveries(os.path.join(d, "alpha", "iw"))}
            check("  ... not retried (ipc.py's retryable class does not apply), and the delivery stays done",
                  len(bells(m_un)) == 1 and delivered.get((m_un, "gamma")) == "done" and gone(a, m_un, "gamma"),
                  f"{bells(m_un)} {delivered.get((m_un, 'gamma'))}")
            m_ref = uid(7)
            a.daemon.other_answers = ["UnauthorizedPeer"]
            send(m_ref, msg(m_ref, "h/alpha", to="h/beta"))
            check("doorbell: any other refusal is counted as refused, sent once, and the delivery done",
                  until(lambda: a.carrier.counters.doorbell_refused == 1) and time.sleep(0.3) is None
                  and len(bells(m_ref)) == 1 and gone(a, m_ref, "beta") and not rang(b, m_ref))

            # Overloaded: counted, dropped, and it pauses sends as a delivery's Overloaded does
            m_ov, m_next = uid(8), uid(9)
            a.daemon.other_answers = ["Overloaded"]
            send(m_ov, msg(m_ov, "h/alpha", to="h/beta"))
            check("doorbell: Overloaded is counted", until(lambda: a.carrier.counters.doorbell_overloaded == 1))
            send(m_next, msg(m_next, "h/alpha", to="h/beta"))
            time.sleep(0.5)
            nxt = a.box.deliveries[(m_next, "beta")].tmids
            check("  ... and pauses sending: the next delivery waits until the pause has passed",
                  not [x for x in a.daemon.sends if x["message_id"] in nxt] and a.carrier.pause_until > clock.t)
            clock.t += engine.OVERLOAD_PAUSE + 0.1
            check("  ... is sent once it has, and rings; the overloaded doorbell itself is never sent again",
                  until(lambda: gone(a, m_next, "beta")) and until(lambda: len(rang(b, m_next)) == 1)
                  and len(bells(m_ov)) == 1 and not rang(b, m_ov) and gone(a, m_ov, "beta"))

            # -- a hung doorbell holds receipts up for DOORBELL_TIMEOUT, never SEND_TIMEOUT --------
            check("doorbell: its bound is its own and short",
                  engine.DOORBELL_TIMEOUT <= 5 and engine.DOORBELL_TIMEOUT < engine.SEND_TIMEOUT)
            bound, engine.DOORBELL_TIMEOUT = engine.DOORBELL_TIMEOUT, 1.0
            try:
                m_hang, m_in = uid(10), uid(11)
                a.daemon.other_answers = ["hang"]
                send(m_hang, msg(m_hang, "h/alpha", to="h/beta"))
                until(lambda: bells(m_hang))
                t0 = time.monotonic()
                b.carrier.handle_request({"op": "send", "message_id": m_in, "text": msg(m_in, "h/beta", to="h/alpha")})
                settled = until(lambda: gone(b, m_in, "alpha"), 6.0)
                waited = time.monotonic() - t0
                check("  ... a message arriving while alpha's doorbell hangs is receipted within the doorbell's bound",
                      settled and waited < engine.DOORBELL_TIMEOUT + 2.0, f"{settled} {waited:.2f}s")
                check("  ... and the hung one is counted unanswered, sent once",
                      until(lambda: a.carrier.counters.doorbell_unanswered == 1) and len(bells(m_hang)) == 1
                      and gone(a, m_hang, "beta"))
            finally:
                engine.DOORBELL_TIMEOUT = bound

            # -- a doorbell that reaches a carrier's gzcoord endpoint is no message --------------
            m_stray = uid(12)
            before, rows_before = b.carrier.counters.unreadable, len(b.journal_rows)
            stray = framing.doorbell(m_stray, "h/alpha", "INFO")
            b.daemon.push(pid(0), "b" * 32, stray.media_type, stray.data)
            check("doorbell: one that reaches gzcoord is counted unreadable: no receipt, no journal row, no arrival line",
                  until(lambda: b.carrier.counters.unreadable == before + 1) and time.sleep(0.3) is None
                  and receipts_for(b, m_stray) == 0 and len(b.journal_rows) == rows_before
                  and not [x for x in b.arrivals() if x["mid"] == m_stray])
            st = a.carrier.handle_request({"op": "status"})["counters"]
            check("doorbell: the status op carries the doorbell counters",
                  {k: st[k] for k in ("doorbells", "doorbell_unavailable", "doorbell_overloaded", "doorbell_unanswered",
                                      "doorbell_refused", "doorbell_dropped")}
                  == {"doorbells": 2, "doorbell_unavailable": 1, "doorbell_overloaded": 1, "doorbell_unanswered": 1,
                      "doorbell_refused": 1, "doorbell_dropped": 0}, str(st))

            # -- several hung doorbells in a row: one hang per loop round, so a receipt still waits one bound ------
            # A single hang cannot tell `return` from `continue` in ring_due: with three, `continue` would hold the
            # receipt for three bounds.
            bound, engine.DOORBELL_TIMEOUT = engine.DOORBELL_TIMEOUT, 2.0
            try:
                hung = [uid(14), uid(15), uid(16)]
                m_in2 = uid(17)
                a.daemon.other_answers = ["hang"] * len(hung)
                for m_h in hung:
                    send(m_h, msg(m_h, "h/alpha", to="h/beta"))
                # All three queued (a doorbell is queued by its receipt) while the first still hangs, else `continue`
                # would find one doorbell and look the same as `return`.
                until(lambda: bells(hung[0]) and all(gone(a, m_h, "beta") for m_h in hung))
                t0 = time.monotonic()
                b.carrier.handle_request({"op": "send", "message_id": m_in2, "text": msg(m_in2, "h/beta", to="h/alpha")})
                settled = until(lambda: gone(b, m_in2, "alpha"), 8.0)
                waited = time.monotonic() - t0
                check("  ... three hung doorbells queued: a message arriving meanwhile is still receipted within one bound",
                      settled and waited < engine.DOORBELL_TIMEOUT + 1.0, f"{settled} {waited:.2f}s")
                check("  ... and each hung one is counted unanswered, sent once",
                      until(lambda: a.carrier.counters.doorbell_unanswered == 1 + len(hung))
                      and all(len(bells(m_h)) == 1 and gone(a, m_h, "beta") for m_h in hung),
                      f"{a.carrier.counters.doorbell_unanswered} {[len(bells(m_h)) for m_h in hung]}")
            finally:
                engine.DOORBELL_TIMEOUT = bound
        finally:
            for n in nodes:
                n.stop()


def doorbell_queue_and_restart() -> None:
    """The doorbell queue's bound keeps the newest, and a restart on the same state directory never rings a delivery
    twice: the receipt is on disk before the ring is queued, so only the doorbells still waiting are lost."""
    with tempfile.TemporaryDirectory(prefix="gz-eng-bellq-") as d:
        clock = Clock()
        rows = mkrows(["alpha", "beta"])
        a = Node(d, "alpha", 0, "dev", rows, clock)
        b = Node(d, "beta", 1, "dev", rows, clock)
        full = {pid(0): a.daemon, pid(1): b.daemon}
        for n in (a, b):
            n.daemon.routes = dict(full)
        b.daemon.held.add(roster.CLAUDE_ENDPOINT)
        rang = lambda mid_: [x for x in b.daemon.endpoint_inbox.get(roster.CLAUDE_ENDPOINT, [])  # noqa: E731
                             if mid_ in x["data"].decode()]
        receipt = lambda node, mid_: node.carrier.handle_event(node.carrier.session, {  # noqa: E731
            "event_type": "message.direct", "data": {
                "message_id": uuid.uuid4().hex, "mode": "direct", "source_peer": pid(1), "source_endpoint": "gzcoord",
                "destination_endpoint": "gzcoord", "received_at": 0,
                "payload": {"media_type": framing.MEDIA_RECEIPT, "bytes": ipc.b64u(mid_.encode())}}})
        bound, engine.DOORBELL_QUEUE_MAX = engine.DOORBELL_QUEUE_MAX, 2
        try:
            for n in (a, b):
                n.start()
            until(lambda: all(n.carrier.session is not None for n in (a, b)))
            ids = [uid(20), uid(21), uid(22)]
            a.daemon.routes = {}                       # accepted, never delivered: the receipts below are the test's
            for m in ids:
                a.carrier.handle_request({"op": "send", "message_id": m, "text": msg(m, "h/alpha", to="h/beta")})
            until(lambda: all(a.box.deliveries[(m, "beta")].posted for m in ids))
            a.carrier.pause_until = clock.t + 1000.0   # the doorbells wait in the queue
            for m in ids:
                receipt(a, m)
            queued = [x[2] for x in a.carrier._doorbells]
            check("doorbell queue: past its bound the oldest is dropped, counted, and the two newest wait",
                  a.carrier.counters.doorbell_dropped == 1 and queued == ids[1:], f"{queued} {a.carrier.counters}")
            a.daemon.routes = dict(full)
            a.carrier.pause_until = 0.0
            check("  ... and only those two ring, oldest first",
                  until(lambda: len(rang(ids[1])) == 1 and len(rang(ids[2])) == 1) and not rang(ids[0]))

            # -- a restart on the same state directory ------------------------------------------
            a.carrier.stop.set()
            a.thread.join(timeout=10)
            a.box.close()
            a.box = record.Outbox(os.path.join(d, "alpha", "iw"), iso_now=lambda: "2026-10-24T12:00:00Z")
            a.carrier = engine.Carrier(
                me_fn=lambda: a.me, roster_fn=a._roster, outbox=a.box, spool=a.spool, arrival_log=a.log,
                connect=lambda: ipc.Session.open(a.daemon.path, endpoint="gzcoord", kind="automated-client"),
                journal=a._journal, parse=parse, for_me=for_me, host="h", clock=clock, iso_now=lambda: "2026-10-24T12:00:00Z")
            a.thread = threading.Thread(target=a.carrier.run, daemon=True)
            a.thread.start()
            until(lambda: a.carrier.session is not None)
            sent_before = len(a.daemon.other_sends)
            for m in ids:
                receipt(a, m)
            time.sleep(0.5)
            check("doorbell: after a restart a receipt again for a settled delivery rings nothing",
                  len(a.daemon.other_sends) == sent_before and not a.carrier._doorbells
                  and a.carrier.counters.doorbells == 0, f"{sent_before} {len(a.daemon.other_sends)}")
        finally:
            engine.DOORBELL_QUEUE_MAX = bound
            for n in (a, b):
                n.stop()


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="gz-eng-") as d:
        clock = Clock()
        rows = mkrows(["alpha", "beta", "gamma"])
        a = Node(d, "alpha", 0, "dev", rows, clock)
        b = Node(d, "beta", 1, "dev", rows, clock)
        c = Node(d, "gamma", 2, "ops", rows, clock)
        nodes = [a, b, c]
        full = {pid(0): a.daemon, pid(1): b.daemon, pid(2): c.daemon}
        for n in nodes:
            n.daemon.routes = dict(full)
        try:
            for n in nodes:
                n.start()
            check("every engine holds its lease with the carrier's hello",
                  until(lambda: all(n.carrier.session is not None for n in nodes))
                  and all(n.daemon.hellos[0]["endpoint"] == {"id": "gzcoord"} for n in nodes))

            # -- a direct send: done on the receipt ------------------------
            m1 = msg("M-1", "h/alpha", to="h/beta")
            res = a.carrier.handle_request({"op": "send", "message_id": "M-1", "text": m1})
            check("send answers with the recipients carried and durably queued",
                  res["ok"] and res["carried"] == 1 and res["queued"] == 1, str(res))
            check("beta journals it once and alpha's delivery ends on beta's receipt",
                  until(lambda: gone(a, "M-1", "beta")) and len(b.journal_rows) == 1,
                  f"{a.carrier.status()} {b.carrier.status()} {b.journal_rows}")
            check("the arrival is logged with the verdict ok, before the journal",
                  [(x["mid"], x["carrier"], x["verdict"], x["addressee"]) for x in b.arrivals()]
                  == [("M-1", "interweave", "ok", "h/beta")])
            check("the arrival line was already written when the journal was called (rule 11: before it collapses the copy)",
                  b.arrivals_when_journaled.get("M-1") == 1, str(b.arrivals_when_journaled))
            check("the arrival is offered to the inbox", [r["message_id"] for r in b.carrier.handle_request({"op": "unseen"})["records"]] == ["M-1"])
            sent = a.daemon.sends[0]
            check("the transport message_id is 32 hex and the endpoint the roster's",
                  len(sent["message_id"]) == 32 and sent["endpoint"] == "gzcoord" and sent["peer"] == pid(1))

            # -- a send to the sender's own address (j203) ------------------
            ms = msg("M-SELF", "h/alpha", to="h/alpha")
            a.own_outbound.add("M-SELF")
            sends_before = len(a.daemon.sends)
            res = a.carrier.handle_request({"op": "send", "message_id": "M-SELF", "text": ms})
            check("a TO naming the sender is carried 1, queued 1, with nothing outstanding and nothing on the wire",
                  res == {"ok": True, "carried": 1, "queued": 1, "posted": 0}
                  and not any(k[0] == "M-SELF" for k in a.box.deliveries)
                  and len(a.daemon.sends) == sends_before, str(res))
            check("it is journaled under the sender's own address, logged ok, and offered to the sender's inbox",
                  a.journal_senders.get("M-SELF") == "h/alpha"
                  and [(x["mid"], x["verdict"]) for x in a.arrivals() if x["mid"] == "M-SELF"] == [("M-SELF", "ok")]
                  and [r["message_id"] for r in a.carrier.handle_request({"op": "unseen"})["records"]] == ["M-SELF"])
            a.carrier.handle_request({"op": "send", "message_id": "M-SELF", "text": ms})
            check("the same file sent again is one record offered and no second journal row (SPEC 7.2)",
                  not [k for k in a.journal_rows if k[0] == "M-SELF"]     # the journal answered "same": the outbound row's echo
                  and len(a.carrier.handle_request({"op": "unseen"})["records"]) == 1)
            c.journal_fail[0] = True
            res = c.carrier.handle_request({"op": "send", "message_id": "M-SELF2", "text": msg("M-SELF2", "h/gamma", to="h/gamma")})
            c.journal_fail[0] = False
            check("a journal that cannot keep a self-addressed message is a refusal proved unsent, never carried",
                  not res["ok"] and res["queued"] == 0 and res["carried"] == 0, str(res))
            res = a.carrier.handle_request({"op": "send", "message_id": "M-NOONE", "text": msg("M-NOONE", "h/alpha", to="h/nobody")})
            check("a TO naming a login no roster row carries still carries 0", res["ok"] and res["carried"] == 0, str(res))
            res = a.carrier.handle_request({"op": "send", "message_id": "M-SELF3", "text": msg("M-SELF3", "h/mallory", to="h/alpha")})
            check("the sender the journal is given is this agent's roster address, never the copy's FROM, which the verdict calls a mismatch",
                  res["carried"] == 1 and a.journal_senders.get("M-SELF3") == "h/alpha"
                  and [x["verdict"] for x in a.arrivals() if x["mid"] == "M-SELF3"] == ["mismatch"])

            # -- AcceptedV2 is not delivery -------------------------------
            a.daemon.routes = {}                                  # accepted, never delivered
            m2 = msg("M-2", "h/alpha", to="h/beta")
            a.carrier.handle_request({"op": "send", "message_id": "M-2", "text": m2})
            check("accepted by the daemon is posted, and still outstanding without a receipt",
                  until(lambda: a.box.deliveries[("M-2", "beta")].posted) and not gone(a, "M-2", "beta"))
            first_id = a.box.deliveries[("M-2", "beta")].tmids[0]
            n_sends = len(a.daemon.sends)
            clock.t += 0.5
            time.sleep(0.5)
            check("it is not resent before its backoff", len(a.daemon.sends) == n_sends)
            a.daemon.routes = dict(full)                          # the loss ends
            clock.t += 2.0
            check("after the backoff it is resent under the SAME transport id and ends on the receipt",
                  until(lambda: gone(a, "M-2", "beta"))
                  and {s["message_id"] for s in a.daemon.sends[n_sends - 1:]} == {first_id})
            check("beta journaled it once", len([r for r in b.journal_rows if r[0] == "M-2"]) == 1)

            # -- a settled delivery holds no payload (audit F08) ------------
            check("a receipt evicts the delivery's encoded payload",
                  until(lambda: ("M-2", "beta") not in a.carrier._encoded), str(list(a.carrier._encoded)))
            again = a.carrier.handle_request({"op": "send", "message_id": "M-2", "text": m2})
            check("the same settled message asked again is accepted but its payload is not cached again",
                  again["ok"] and ("M-2", "beta") not in a.carrier._encoded, str(again))

            # -- a copy that arrives twice: two arrival lines, one row, a receipt each time
            # The receipts for THIS message before and after, not the carrier's running total: how many resends of
            # earlier messages b answered by now depends on how the loop was scheduled.
            receipts_before = receipts_for(b, "M-2")
            b.carrier.handle_event(b.carrier.session, {"event_type": "message.direct", "data": {
                "message_id": "f" * 32, "mode": "direct", "source_peer": pid(0), "source_endpoint": "gzcoord",
                "destination_endpoint": "gzcoord", "received_at": 0,
                "payload": {"media_type": framing.MEDIA_MESSAGE, "bytes": ipc.b64u(m2.encode())}}})
            lines = [x for x in b.arrivals() if x["mid"] == "M-2"]
            check("a repeat is another arrival line, the journal still one row, and a receipt again",
                  len(lines) >= 2 and len([r for r in b.journal_rows if r[0] == "M-2"]) == 1
                  and receipts_for(b, "M-2") == receipts_before + 1,
                  f"lines {len(lines)}, receipts {receipts_before} -> {receipts_for(b, 'M-2')}")

            # -- TO-ROLE and broadcast ------------------------------------
            m3 = msg("M-3", "h/alpha", to_role="dev")
            a.carrier.handle_request({"op": "send", "message_id": "M-3", "text": m3})
            check("a TO-ROLE message goes to every other member, none to the sender",
                  {x.to for x in a.box.deliveries.values() if x.mid == "M-3"} == {"beta", "gamma"})
            check("the member holding the role journals it, the member that does not only receipts",
                  until(lambda: any(r[0] == "M-3" for r in b.journal_rows))
                  and not any(r[0] == "M-3" for r in c.journal_rows)
                  and until(lambda: not [x for x in a.box.outstanding() if x.mid == "M-3"]))
            check("the filtering member logs no arrival line (it is no addressee of the pair), yet receipted",
                  not any(x["mid"] == "M-3" for x in c.arrivals()) and receipts_for(c, "M-3") == 1)

            # D6 (owner, 2026-11-15): a TO-ROLE message is decided at arrival. gamma held "ops" when M-3 came; it binds
            # "dev" afterwards (make_me reads the role per message, and a relaunch rebinds it) and still never sees M-3.
            c.me = engine.Me(c.me.agent_id, c.me.login, c.me.address, "dev")
            check("D6: a role bound after a TO-ROLE message arrived does not get it: not listed, not journaled",
                  not any(r["message_id"] == "M-3" for r in c.spool.unseen())
                  and not any(r[0] == "M-3" for r in c.journal_rows),
                  f"unseen {[r['message_id'] for r in c.spool.unseen()]}, journal {c.journal_rows}")
            m3b = msg("M-3b", "h/alpha", to_role="dev")
            a.carrier.handle_request({"op": "send", "message_id": "M-3b", "text": m3b})
            check("D6 positive control: the same member, now holding the role, gets the next TO-ROLE message",
                  until(lambda: any(r[0] == "M-3b" for r in c.journal_rows))
                  and any(r["message_id"] == "M-3b" for r in c.spool.unseen()))
            # Back to the fixture's role and an empty spool: the waits below count gamma's arrivals.
            c.me = engine.Me(c.me.agent_id, c.me.login, c.me.address, "ops")
            c.spool.records = [r for r in c.spool.records if r["mid"] != "M-3b"]

            # -- verdict ---------------------------------------------------
            b.carrier.handle_event(b.carrier.session, {"event_type": "message.direct", "data": {
                "message_id": "e" * 32, "mode": "direct", "source_peer": pid(0), "source_endpoint": "gzcoord",
                "destination_endpoint": "gzcoord", "received_at": 0,
                "payload": {"media_type": framing.MEDIA_MESSAGE,
                            "bytes": ipc.b64u(msg("M-4", "h/gamma", to="h/beta").encode())}}})
            v = [x for x in b.arrivals() if x["mid"] == "M-4"]
            check("a FROM that is not the sender's roster address is a mismatch verdict",
                  v and v[0]["verdict"] == "mismatch" and any(r["verdict"] == "mismatch" for r in b.spool.unseen()))

            check("a mismatch copy (FROM h/gamma, sent by alpha's peer) reaches the journal under the roster's address",
                  b.journal_senders.get("M-4") == "h/alpha", str(b.journal_senders))
            check("a copy whose FROM is the roster's is journaled under it too (positive control)",
                  b.journal_senders.get("M-1") == "h/alpha", str(b.journal_senders))

            # the relay's copy was journaled first (the usual order): the journal says "same"
            b.already.update({"M-RS1", "M-RS2"})
            for mid_, frm_ in (("M-RS1", "h/gamma"), ("M-RS2", "h/alpha")):
                b.carrier.handle_event(b.carrier.session, {"event_type": "message.direct", "data": {
                    "message_id": mid_.encode().hex()[:32].ljust(32, "0"), "mode": "direct", "source_peer": pid(0),
                    "source_endpoint": "gzcoord", "destination_endpoint": "gzcoord", "received_at": 0,
                    "payload": {"media_type": framing.MEDIA_MESSAGE,
                                "bytes": ipc.b64u(msg(mid_, frm_, to="h/beta").encode())}}})
            kept = {r["message_id"]: r["verdict"] for r in b.spool.unseen()}
            check("every addressed arrival is listed whatever the journal answered: whether it is shown is the ledger's to say",
                  kept.get("M-RS1") == "mismatch" and kept.get("M-RS2") == "ok", str(kept))

            # -- a refusal before any record is written says queued 0 (the sender may then mark its row failed) ------
            refused = a.carrier.handle_request({"op": "send", "message_id": "M-9", "text": msg("M-OTHER", "h/alpha", to="h/beta")})
            check("a send whose text carries another MESSAGE-ID is refused with queued 0 and carried 0",
                  refused["ok"] is False and refused["queued"] == 0 and refused["carried"] == 0, str(refused))
            big = msg("M-10", "h/alpha", to="h/beta").replace("\n\n", "\n\n" + "".join(chr(0x4e00 + (i * 7919) % 20000) for i in range(900000)) + "\n", 1)
            toolong = a.carrier.handle_request({"op": "send", "message_id": "M-10", "text": big})
            check("a message that needs more chunks than the carrier sends is refused with queued 0",
                  toolong["ok"] is False and toolong.get("queued") == 0 and "chunks" in toolong["error"], str(toolong)[:200])
            check("... and nothing was written for either", not any(x.mid in ("M-9", "M-10") for x in a.box.deliveries.values()))

            # -- the adapter's `wait`: the watch's clock when this carrier is the record --------------------
            t0 = time.monotonic()
            idle = c.carrier.handle_request({"op": "wait", "seconds": 0.6})
            check("a wait with nothing addressed here lasts its bound and lists nothing (the positive control of the next)",
                  idle == {"ok": True, "records": []} and 0.5 <= time.monotonic() - t0 < 5, f"{idle} {time.monotonic() - t0}")
            woken: dict = {}
            look, engine.WAIT_LOOK_S = engine.WAIT_LOOK_S, 25.0     # only the arrival may wake it: no look comes in time
            waiter = threading.Thread(target=lambda: woken.update(t=time.monotonic(),
                                                                  out=c.carrier.handle_request({"op": "wait", "seconds": 30})),
                                      daemon=True)
            started = time.monotonic()
            waiter.start()
            time.sleep(0.3)
            a.carrier.handle_request({"op": "send", "message_id": "M-W", "text": msg("M-W", "h/alpha", to="h/gamma")})
            waiter.join(timeout=10)
            engine.WAIT_LOOK_S = look
            check("a wait held open returns at the arrival, with its record, not at its bound",
                  not waiter.is_alive() and woken.get("t", 1e9) - started < 8
                  and [r["message_id"] for r in woken["out"]["records"]] == ["M-W"], str(woken))

            n_rows = len(b.journal_rows)
            b.carrier.handle_event(b.carrier.session, {"event_type": "message.direct", "data": {
                "message_id": "d" * 32, "mode": "direct", "source_peer": pid(9), "source_endpoint": "gzcoord",
                "destination_endpoint": "gzcoord", "received_at": 0,
                "payload": {"media_type": framing.MEDIA_MESSAGE,
                            "bytes": ipc.b64u(msg("M-5", "h/alpha", to="h/beta").encode())}}})
            check("a PeerId absent from the roster is never admitted: counted, no row, no arrival line",
                  b.carrier.counters.unrostered == 1 and len(b.journal_rows) == n_rows
                  and not [x for x in b.arrivals() if x["mid"] == "M-5"])

            # -- a journal that fails -> no receipt -----------------------
            b.journal_fail[0] = True
            a.carrier.handle_request({"op": "send", "message_id": "M-6", "text": msg("M-6", "h/alpha", to="h/beta")})
            until(lambda: b.carrier.counters.not_journaled >= 1)
            time.sleep(0.6)       # a receipt sent in error would be on the wire by now
            check("a journal that cannot keep the message earns no receipt: none is sent, the delivery stays outstanding",
                  receipts_for(b, "M-6") == 0 and not gone(a, "M-6", "beta"), str(receipts_for(b, "M-6")))
            st = b.carrier.handle_request({"op": "status"})
            last = st.get("not_journaled_last") or {}
            check("the status op names the refusal: the count, and the last arrival's MESSAGE-ID, time and error (fabric-status prints it)",
                  st["counters"]["not_journaled"] >= 1 and last.get("mid") == "M-6" and "journal" in last.get("error", "")
                  and set(last) == {"mid", "at", "error"} and last["at"].endswith("Z"), str(st))
            check("  positive control: the carrier that refused nothing says null, not an empty object",
                  a.carrier.handle_request({"op": "status"})["not_journaled_last"] is None)
            b.journal_fail[0] = False
            clock.t += 400
            check("after the journal recovers the retry is journaled and receipted",
                  until(lambda: gone(a, "M-6", "beta"))
                  and len([r for r in b.journal_rows if r[0] == "M-6"]) == 1)

            # -- big message ------------------------------------------------
            import hashlib
            big = "".join(hashlib.sha256(str(i).encode()).hexdigest() for i in range(3200))   # ~200 KB, incompressible-ish
            a.carrier.handle_request({"op": "send", "message_id": "M-7", "text": msg("M-7", "h/alpha", to="h/beta", body=big)})
            check("a message past the ceiling is chunked, reassembled, journaled once and receipted",
                  until(lambda: gone(a, "M-7", "beta"))
                  and len([r for r in b.journal_rows if r[0] == "M-7"]) == 1
                  and any(s["payload"]["media_type"] == framing.MEDIA_CHUNK for s in a.daemon.sends)
                  and all(len(ipc.unb64u(s["payload"]["bytes"])) <= framing.CEILING for s in a.daemon.sends))

            # -- refusals ---------------------------------------------------
            a.daemon.send_answers = ["Overloaded"]
            with a.carrier.lock:      # both queued before the engine looks: one round holds both
                a.carrier.handle_request({"op": "send", "message_id": "M-8", "text": msg("M-8", "h/alpha", to="h/beta")})
                a.carrier.handle_request({"op": "send", "message_id": "M-8b", "text": msg("M-8b", "h/alpha", to="h/beta")})
            check("a retryable refusal is retried and then delivered",
                  until(lambda: a.box.deliveries.get(("M-8", "beta")) is not None and a.box.deliveries[("M-8", "beta")].attempts >= 1))
            time.sleep(0.5)
            second = a.box.deliveries[("M-8b", "beta")].tmids
            check("an Overloaded refusal pauses sending: the next recipient waits until the pause has passed",
                  not [x for x in a.daemon.sends if x["message_id"] in second])
            clock.t += engine.OVERLOAD_PAUSE + 0.1
            check("  and is sent once it has", until(lambda: [x for x in a.daemon.sends if x["message_id"] in second]))
            clock.t += 500
            check("  ... both reach their receipt", until(lambda: gone(a, "M-8", "beta") and gone(a, "M-8b", "beta")))
            # A remote peer in its shutdown grace answers BackendUnavailable on an open
            # connection: nothing of this session is lost (InterWeave TRANSPORT.md, Error model).
            reconnects = a.carrier.counters.reconnects
            session_before = a.carrier.session
            a.daemon.send_answers = ["BackendUnavailable"]
            a.carrier.handle_request({"op": "send", "message_id": "M-8c", "text": msg("M-8c", "h/alpha", to="h/beta")})
            d8c = a.box.deliveries[("M-8c", "beta")]
            check("a send answered BackendUnavailable is retried, not blocked",
                  until(lambda: d8c.attempts >= 1) and d8c.blocked is None)
            clock.t += 500
            check("  and delivered later, on the same session: no re-open, no lease dropped",
                  until(lambda: gone(a, "M-8c", "beta")) and a.carrier.counters.reconnects == reconnects
                  and a.carrier.session is session_before and a.carrier.session.alive)
            a.daemon.send_answers = ["UnauthorizedPeer"]
            a.carrier.handle_request({"op": "send", "message_id": "M-9", "text": msg("M-9", "h/alpha", to="h/beta")})
            d9 = a.box.deliveries[("M-9", "beta")]
            check("a refusal no retry mends is recorded as blocked and the delivery stays outstanding",
                  until(lambda: d9.blocked == "UnauthorizedPeer") and d9 in a.box.outstanding())
            check("the operator can end it, and it is recorded who",
                  a.carrier.handle_request({"op": "abandon", "message_id": "M-9", "recipient": "beta", "by": "user"})["abandoned"]
                  and gone(a, "M-9", "beta"))

            # -- a copy that breaks the handler does not end the carrier --------
            real_parse = b.carrier.parse

            def boom_parse(text):
                if "BOOM" in text:
                    raise RuntimeError("a copy that breaks the handler")
                return real_parse(text)
            b.carrier.parse = boom_parse
            before = b.carrier.counters.unreadable
            ev = {"event_type": "message.direct", "data": {
                "message_id": "c" * 32, "mode": "direct", "source_peer": pid(0), "source_endpoint": "gzcoord",
                "destination_endpoint": "gzcoord", "received_at": 0,
                "payload": {"media_type": framing.MEDIA_MESSAGE,
                            "bytes": ipc.b64u(msg("M-BOOM", "h/alpha", to="h/beta", body="BOOM").encode())}}}
            b.carrier._handle_guarded(b.carrier.session, ev)
            b.carrier.parse = real_parse
            check("a copy that breaks the handler is logged and counted, earns no receipt, and the carrier goes on",
                  b.carrier.counters.unreadable == before + 1 and receipts_for(b, "M-BOOM") == 0)

            # -- a control record never rides gzcoord (ADR-064 rule 12), whatever the parser would make of it
            lenient = lambda text: ("INFO", {"MESSAGE-ID": "M-CTL", "FROM": "h/alpha", "TO": "h/beta"})  # noqa: E731 — accepts any body
            real_parse = b.carrier.parse
            b.carrier.parse = lenient
            before = b.carrier.counters.unreadable
            ctl_text = framing.CONTROL_PREFIX + json.dumps({"v": 1, "kind": "request", "id": "x", "op": "ping"})
            ev = {"event_type": "message.direct", "data": {
                "message_id": "d" * 32, "mode": "direct", "source_peer": pid(0), "source_endpoint": "gzcoord",
                "destination_endpoint": "gzcoord", "received_at": 0,
                "payload": {"media_type": framing.MEDIA_MESSAGE, "bytes": ipc.b64u(ctl_text.encode())}}}
            b.carrier._handle_guarded(b.carrier.session, ev)
            check("a fabric-control/1 body arriving on gzcoord is refused: counted, no receipt, no journal row, no arrival line",
                  b.carrier.counters.unreadable == before + 1 and receipts_for(b, "M-CTL") == 0
                  and not [r for r in b.journal_rows if r[0] == "M-CTL"] and not [r for r in b.arrivals() if r["mid"] == "M-CTL"])
            ev["data"]["payload"]["bytes"] = ipc.b64u(msg("M-CTL", "h/alpha", to="h/beta").encode())
            ev["data"]["message_id"] = "e" * 32
            b.carrier._handle_guarded(b.carrier.session, ev)
            check("  positive control: the same lenient parser admits a GZCoord body, so the refusal above is the prefix rule's",
                  receipts_for(b, "M-CTL") == 1 and [r for r in b.journal_rows if r[0] == "M-CTL"])
            b.carrier.parse = real_parse
            refused = b.carrier.handle_request({"op": "send", "message_id": "M-CTL2", "text": ctl_text})
            check("the carrier will not send a control record either: ok:false, nothing queued",
                  refused["ok"] is False and "fabric-control" in refused["error"] and ("M-CTL2", "alpha") not in b.box.deliveries)

            # -- a call that records only some recipients is not ok:true (the records written stay)
            real_queue = a.box.queue
            n_calls = [0]

            def flaky(*args, **kw):
                n_calls[0] += 1
                if n_calls[0] == 2:
                    raise OSError("disk full")
                return real_queue(*args, **kw)
            a.box.queue = flaky
            res = a.carrier.handle_request({"op": "send", "message_id": "M-PART", "text": msg("M-PART", "h/alpha", broadcast=True)})
            a.box.queue = real_queue
            check("a send that records only some of its recipients is ok:false with the count, and keeps what it wrote",
                  res["ok"] is False and res["carried"] == 2 and res["queued"] == 1 and "disk full" in res["error"]
                  and ("M-PART", "beta") in a.box.deliveries, str(res))
            res = a.carrier.handle_request({"op": "send", "message_id": "M-PART", "text": msg("M-PART", "h/alpha", broadcast=True)})
            check("the same send again completes the rest, without a second record for the first",
                  res["ok"] is True and res["queued"] == 2, str(res))

            # -- presence over the carrier is receipted and nothing else; status has the contract's counts
            hello = msg("M-HELLO", "h/alpha", to="h/beta").replace("[GZCOORD/1] INFO", "[GZCOORD/1] HELLO")
            b.carrier.handle_event(b.carrier.session, {"event_type": "message.direct", "data": {
                "message_id": "b" * 32, "mode": "direct", "source_peer": pid(0), "source_endpoint": "gzcoord",
                "destination_endpoint": "gzcoord", "received_at": 0,
                "payload": {"media_type": framing.MEDIA_MESSAGE, "bytes": ipc.b64u(hello.encode())}}})
            check("a retired HELLO over the carrier is not journaled, logged or listed, yet receipted",
                  # Its own row, not the row count: a resend of an earlier message may land on b meanwhile.
                  not any(r[0] == "M-HELLO" for r in b.journal_rows) and not any(x["mid"] == "M-HELLO" for x in b.arrivals())
                  and "M-HELLO" not in {r["message_id"] for r in b.spool.unseen()} and receipts_for(b, "M-HELLO") == 1)
            # status counts, on deliveries made here so that no retry or receipt can change them
            from gzcoord.carrier import record as _rec
            _fake = [_rec.Delivery("S1", "zeta", [], "t", "2026-10-24T10:00:00Z"),
                     _rec.Delivery("S2", "zeta", [], "t", "2026-10-24T09:00:00Z"),
                     _rec.Delivery("S3", "zeta", [], "t", "2026-10-24T11:00:00Z"),
                     _rec.Delivery("S4", "eta", [], "t", "2026-10-24T08:00:00Z")]
            _fake[0].posted = _fake[1].posted = True
            _fake[2].blocked = "UnauthorizedPeer"
            real_out = a.box.outstanding
            with a.carrier.lock:      # the send loop takes this lock to look at what is due: it never sees the fakes
                a.box.outstanding = lambda: _fake
                st = a.carrier.status()["recipients"]
                a.box.outstanding = real_out
            check("status counts per recipient: outstanding 3, two awaiting a receipt, one blocked by its code, the earliest queued",
                  st["zeta"] == {"outstanding": 3, "blocked": {"UnauthorizedPeer": 1}, "awaiting_receipt": 2,
                                 "oldest": "2026-10-24T09:00:00Z"}, str(st))
            check("... and another recipient's counts are its own", st["eta"]["outstanding"] == 1 and st["eta"]["awaiting_receipt"] == 0
                  and st["eta"]["oldest"] == "2026-10-24T08:00:00Z")

            # -- an address that is not on the roster ------------------------
            res = a.carrier.handle_request({"op": "send", "message_id": "M-10", "text": msg("M-10", "h/alpha", to="elsewhere/delta")})
            check("an address with no roster row is not carried (relay alone)", res["carried"] == 0 and res["queued"] == 0)
            res = a.carrier.handle_request({"op": "send", "message_id": "M-11", "text": msg("M-11", "h/alpha", to="h/alpha")})
            # j203 (the owner's decision, 2026-12-02): the old line pinned carried == 0, which refused deaf_alarm's own-login INFO.
            # What it stood for stays pinned: M-11 is delivered locally, never queued, never sent to the peer itself.
            check("a message to itself is delivered locally and not sent to itself",
                  res["carried"] == 1 and ("M-11", "alpha") not in a.box.deliveries)

            # -- the lost session -------------------------------------------
            before = len(a.daemon.hellos)
            a.daemon.drop_connections()
            check("a dropped session is reopened with a fresh hello", until(lambda: len(a.daemon.hellos) > before, 15))
            a.carrier.handle_request({"op": "send", "message_id": "M-12", "text": msg("M-12", "h/alpha", to="h/beta")})
            check("and sending continues on it", until(lambda: gone(a, "M-12", "beta"), 15))

            # -- unseen and the shown ledger (the carrier reads it, the inbox writes it) --------
            def ledger_put(mid_: str, via_: str, flagged_: bool = False) -> None:
                from gzcoord.carrier import ledger as Lg
                h = Lg.Ledger(b.ledger_path, iso_now=lambda: "2026-10-24T12:00:00Z").exclusive()
                h.pending(mid_, via_, flagged_)
                h.finish()
            listed = lambda: {r["message_id"]: r["verdict"] for r in b.carrier.handle_request({"op": "unseen"})["records"]}  # noqa: E731
            check("unseen lists a journaled arrival on every call until the ledger settles it",
                  "M-1" in listed() and "M-1" in listed() and "M-4" in listed())
            ledger_put("M-1", "relay")
            check("an ok copy is settled by any final line", "M-1" not in listed() and "M-4" in listed())
            ledger_put("M-4", "relay")
            check("a mismatch copy the relay's final line settled is still listed: it is owed its flagged re-show",
                  listed().get("M-4") == "mismatch")
            ledger_put("M-4", "interweave", True)
            check("... and is settled once the flagged copy's final line is there", "M-4" not in listed())

            # -- a roster that does not verify -------------------------------
            a.roster_breaks = True
            a.carrier.refresh_roster()
            res = a.carrier.handle_request({"op": "send", "message_id": "M-12b", "text": msg("M-12b", "h/alpha", to="h/beta")})
            check("whatever stops the roster verifying (a git that cannot run) leaves it carrying nothing, not ending the carrier",
                  res["carried"] == 0)
            a.roster_breaks = False
            own_row = next(r for r in a.rows if r["login"] == "alpha")
            send = lambda mid_: a.carrier.handle_request({"op": "send", "message_id": mid_, "text": msg(mid_, "h/alpha", to="h/beta")})["carried"]  # noqa: E731
            own_row["host"] = "zz"
            a.carrier.refresh_roster()
            check("a roster swapped for one whose own row names another host than the identity address carries nothing", send("M-12c") == 0)
            own_row["host"] = "h"
            a.carrier.refresh_roster()
            check("positive control: the same row naming the identity address's host carries again", send("M-12d") == 1)
            a.roster_ok[0] = False
            a.carrier.refresh_roster()
            res = a.carrier.handle_request({"op": "send", "message_id": "M-13", "text": msg("M-13", "h/alpha", to="h/beta")})
            check("a roster that fails to verify leaves the carrier with no recipient, not the last good one",
                  res["carried"] == 0)
            res = a.carrier.handle_request({"op": "send", "message_id": "M-13s", "text": msg("M-13s", "h/alpha", to="h/alpha")})
            check("...and a send to its own address carries nothing either: no arrival line, nothing offered to the inbox",
                  res["carried"] == 0 and not [x for x in a.arrivals() if x["mid"] == "M-13s"]
                  and "M-13s" not in [r["message_id"] for r in a.carrier.handle_request({"op": "unseen"})["records"]])
        finally:
            for n in nodes:
                n.stop()
    cross_host()
    coordinator_host()
    doorbell()
    doorbell_queue_and_restart()
    journal_roundtrip()
    print(f"\ntest_gzcoord_carrier_engine: {'OK' if not fails else f'FAILED — {fails} check(s)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
