"""tools/fabric/gzcoord/carrier/engine.py — the carrier of ADR-064: what one
account's long-lived process does between its daemon's data socket and the
adapters. The contract is communication/gzcoord/docs/CARRIER-CONTRACT.md
(the framing is framing.py, the delivery record record.py, the roster
roster.py, the arrival files arrivals.py).

The engine holds no sockets of its own: a `connect` callable gives it an
ipc.Session, so a test drives it with a fake daemon and the process with the
real one. Time is an input (`clock` for the schedule, `iso_now` for lines).

FAILURE CLASSES it keeps apart:
  daemon down / session lost   reconnect (1 s doubling to 30 s), a fresh
                               lease; deliveries stay outstanding
  refusal a retry can mend     the delivery's next attempt is scheduled
  refusal no retry mends       recorded on the delivery as blocked, retried
                               on the long schedule: never given up
  roster lacks the recipient   blocked 'NotInRoster' (a removed login's
                               messages wait for its operator)
  copy that cannot be read     dropped and counted, no receipt: the sender
                               retries and a bad sender stays visible
  journal cannot keep it       no receipt: the sender retries; on this agent's
                               own send (TO = its own address) a refusal that
                               proved nothing was recorded (queued 0)
  doorbell refused or unanswered  counted and dropped, never retried; the
                               delivery it follows is already settled
"""
from __future__ import annotations

import collections
import hashlib
import re
import secrets
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Callable

from .. import gzmsg
from . import CARRIER_NAME, arrivals, framing, ipc, record, roster

# After an Overloaded refusal nothing is sent for this long: the receiving
# daemon's ingress bucket for this peer refills at two a second (InterWeave
# ADR-0055 decision 2), so a retry sooner finds it empty again.
OVERLOAD_PAUSE = 0.5
RECONNECT_FIRST = 1.0
RECONNECT_CAP = 30.0
SEND_TIMEOUT = 30.0
# A doorbell is sent from the loop that also reads events and answers receipts, so a hung one holds every receipt up
# for this long: short, not SEND_TIMEOUT, because nothing is lost when it goes unanswered (ADR-064 rule 15: best effort).
# Kept on the loop rather than a thread of its own so the pause after an Overloaded and the session's lifetime stay the
# one loop's to judge.
DOORBELL_TIMEOUT = 3.0
# Doorbells wait in memory only while sends are paused or the session is down; past this many the oldest is dropped
# and counted. A restart loses those waiting: the journal and the inbox are the delivery of record.
DOORBELL_QUEUE_MAX = 256
# The longest one adapter `wait` holds (adapter.WAIT_MAX is the caller's side of the same number) and how often it looks
# again with no arrival to wake it.
MAX_WAIT = 55.0
WAIT_LOOK_S = 1.0
MID_RE = re.compile(r"[\x21-\x7e]{1,128}")


def log(msg: str) -> None:
    print(f"gzcoord-carrier: {msg}", file=sys.stderr, flush=True)


class NotRecorded(Exception):
    """A send refused before any recipient's delivery record was written (text, id or framing, or the journal that could not keep a message addressed to this agent itself)."""


@dataclass
class Me:
    agent_id: str
    login: str
    address: str            # <host>/<login>
    slug: str | None        # the role, for TO-ROLE; read per message (a relaunch rebinds it)


@dataclass
class Counters:
    unrostered: int = 0
    unreadable: int = 0
    not_journaled: int = 0
    received: int = 0
    receipts_in: int = 0
    receipts_out: int = 0
    reconnects: int = 0
    # The doorbells to a session's claude endpoint (ADR-064 rule 15). `doorbells` is the daemon's acceptance, not a
    # session's read: one accepted before a `claude -p` session's first turn was lost, interactive unmeasured
    # (live check 2026-12-08, item 4).
    doorbells: int = 0
    doorbell_unavailable: int = 0       # RemoteEndpointUnavailable: no session holds it, or no such endpoint
    doorbell_overloaded: int = 0
    doorbell_unanswered: int = 0        # a timeout or a lost session: whether it went is not known
    doorbell_refused: int = 0           # any other code
    doorbell_dropped: int = 0           # past DOORBELL_QUEUE_MAX before it could be sent


class StopFlag:
    """The carrier's stop, safe to set from a signal handler. threading.Event takes its condition lock in set() and in wait();
    a handler running on the main thread while that thread is inside wait() (the reconnect backoff) re-takes the non-reentrant
    lock and hangs the carrier on stop (j168). Here set() is one attribute store and wait() polls it in short slices, so no
    lock is shared between the handler and the thread it interrupts."""

    SLICE = 0.1

    def __init__(self, sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic) -> None:
        self._flag = False
        self._sleep = sleep
        self._clock = clock

    def set(self) -> None:
        self._flag = True

    def is_set(self) -> bool:
        return self._flag

    def wait(self, timeout: float | None = None) -> bool:
        end = None if timeout is None else self._clock() + timeout
        while not self._flag:
            left = self.SLICE if end is None else min(self.SLICE, end - self._clock())
            if left <= 0:
                break
            self._sleep(left)
        return self._flag


@dataclass
class Carrier:
    me_fn: Callable[[], Me]
    roster_fn: Callable[[], tuple[roster.Roster, list[dict]]]
    outbox: record.Outbox
    spool: arrivals.Spool
    arrival_log: arrivals.ArrivalLog
    connect: Callable[[], ipc.Session]
    journal: Callable[[str, str, str], str]     # (text, iso ts, verified sender) -> "written" | "same" | raises
    parse: Callable[[str], tuple[str | None, dict]]
    for_me: Callable[[dict, dict], bool]
    host: str
    clock: Callable[[], float] = time.monotonic
    iso_now: Callable[[], str] = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    stop: StopFlag = field(default_factory=StopFlag)
    wake: threading.Event = field(default_factory=threading.Event)
    counters: Counters = field(default_factory=Counters)
    # The last arrival the journal refused: {"mid", "at", "error"}. A refusal is never receipted, so the sender retries it for as
    # long as it lasts; the count alone says that it happened, not why, and the log line is gone with the unit's journal of the day.
    last_not_journaled: dict | None = None
    # Anything that changes when the roster file does; polled, and the roster
    # re-verified when it moves (verification runs gpg: not per message).
    roster_stamp: Callable[[], object] = lambda: None

    def __post_init__(self) -> None:
        self.lock = threading.RLock()
        self.reasm = framing.Reassembler()
        self.session: ipc.Session | None = None
        self._encoded: dict[tuple[str, str], list[framing.Payload]] = {}
        self.pause_until = 0.0
        # (peer_id, recipient login, MESSAGE-ID, payload), in receipt order.
        self._doorbells: collections.deque = collections.deque()
        # Set when an arrival is kept for the inbox, so a `wait` call returns at once instead of at its next look.
        self.arrival = threading.Event()
        self._stamp = self.roster_stamp()
        self.refresh_roster()

    # -- roster ----------------------------------------------------------
    def refresh_roster(self) -> None:
        """A roster that does not verify, or in which this agent has no valid
        row, leaves the carrier running with NO recipient and admitting no
        inbound, never with the last good roster (ADR-064 rule 2)."""
        try:
            r, good = self.roster_fn()
            own = next((row for row in good if row["agent_id"] == self.me_fn().agent_id), None)
            if own is None:
                raise roster.RosterError("this agent has no valid row in the roster")
            # a roster re-signed after start can disagree with the identity address; startup checks it once, this is every later swap
            roster.check_own_host(own, r, self.host)
        except Exception as e:  # noqa: BLE001 — whatever stops the roster verifying, the answer is the same: nothing is carried
            log(f"the roster does not verify, carrying nothing: {type(e).__name__}: {e}")
            r = getattr(self, "roster", None)
            good = []
        with self.lock:
            self.roster, self.rows = r, good
            self.by_peer = {row["peer_id"]: row for row in good}
            self.by_login = {row["login"]: row for row in good}

    # -- the adapters' calls ---------------------------------------------
    def row_host(self, row: dict) -> str:
        """The one rule of roster.row_host, which render_config's dial uses too."""
        return roster.row_host(row, self.roster, self.host)

    def recipients(self, meta: dict) -> list[str]:
        """Logins of the roster members a message goes to (rule 6)."""
        me = self.me_fn()
        with self.lock:
            others = [row for row in sorted(self.rows, key=lambda r: r["port"])
                      if row["agent_id"] != me.agent_id]
            if "TO" in meta and meta.get("BROADCAST") != "true":
                host, _, login = meta["TO"].partition("/")
                return [row["login"] for row in others if row["login"] == login and self.row_host(row) == host]
            return [row["login"] for row in others]

    def addressed_to_self(self, meta: dict) -> bool:
        """A direct TO naming this agent's own address, while it holds a verified row (a roster that does not verify carries
        nothing, itself included)."""
        me = self.me_fn()
        with self.lock:
            has_row = any(row["agent_id"] == me.agent_id for row in self.rows)
        return has_row and meta.get("BROADCAST") != "true" and meta.get("TO") == me.address

    def send(self, mid: str, text: str) -> dict:
        """Raises NotRecorded for every refusal that comes before the first delivery record is written (for a send to this agent itself: before its journal kept it): the adapter says
        `queued: 0` for it, and a sender that reads that may mark its pending row failed."""
        try:
            if text.startswith(framing.CONTROL_PREFIX):
                raise framing.FramingError("a fabric-control/1 body is a control record: it rides fabric-control, never gzcoord")
            mtype, meta = self.parse(text)
            if meta.get("MESSAGE-ID") != mid:
                raise ValueError("MESSAGE-ID is not the message's own")
            payloads = framing.encode(mid, text)
        except (framing.FramingError, ValueError) as e:
            raise NotRecorded(str(e)) from e
        to = self.recipients(meta)
        if mtype not in gzmsg.RETIRED_TYPES and self.addressed_to_self(meta):
            # WHY here and not on the wire: the roster never lists this agent as its own recipient (a peer does not dial
            # itself), so a TO naming the sender carried 0 and was refused, and a sender whose only transport is this carrier
            # (deaf_alarm's INFO from the coordinator's own login) re-sent forever. The arrival is kept as any other is; the
            # message is the same GZCOORD/1 text; `queued` says it is durable (journal and spool), `posted` is 0 because the daemon was never asked.
            me = self.me_fn()
            verdict = "ok" if meta.get("FROM") == me.address else "mismatch"
            if not self.keep_arrival(text, meta, mid, me.address, verdict):
                raise NotRecorded("the journal could not keep the message addressed to this agent")
            return {"carried": 1, "queued": 1, "posted": 0}
        problem = None
        with self.lock:
            queued = 0
            for login in to:
                try:
                    d = self.outbox.queue(mid, login, text, len(payloads), framing.encoding_of(payloads))
                except (record.RecordError, OSError) as e:
                    # The records already written stay: they are durable and will be sent.
                    problem = f"{login}: {e}"
                    break
                if not d.receipt_at:         # a settled delivery is never sent again: nothing to cache
                    self._encoded[d.key] = payloads
                queued += 1
            posted = sum(1 for login in to if self.outbox.deliveries.get((mid, login)) is not None
                         and self.outbox.deliveries[(mid, login)].posted)
        self.wake.set()
        out = {"carried": len(to), "queued": queued, "posted": posted}
        if problem:
            out["problem"] = problem
        return out

    def abandon(self, mid: str, recipient: str, by: str) -> bool:
        with self.lock:
            self._encoded.pop((mid, recipient), None)
            return self.outbox.abandon(mid, recipient, by)

    def status(self) -> dict:
        with self.lock:
            now = self.clock()
            pending = self.outbox.outstanding()
            out = [{"mid": d.mid, "to": d.to, "posted": d.posted, "blocked": d.blocked,
                    "attempts": d.attempts, "queued_at": d.queued_at} for d in pending]
            per: dict[str, dict] = {}
            for d in pending:
                p = per.setdefault(d.to, {"outstanding": 0, "blocked": {}, "awaiting_receipt": 0, "oldest": d.queued_at})
                p["outstanding"] += 1
                if d.blocked:
                    p["blocked"][d.blocked] = p["blocked"].get(d.blocked, 0) + 1
                if d.posted:
                    p["awaiting_receipt"] += 1
                p["oldest"] = min(p["oldest"], d.queued_at)
            return {"outstanding": out, "recipients": per, "counters": self.counters.__dict__.copy(),
                    "not_journaled_last": None if self.last_not_journaled is None else dict(self.last_not_journaled),
                    "connected": bool(self.session and self.session.alive), "now": now}

    def handle_request(self, req: dict) -> dict:
        """The adapter channel's ops (CARRIER-CONTRACT.md §6)."""
        op = req["op"]
        if op == "send":
            mid, text = req["message_id"], req["text"]
            if not isinstance(mid, str) or not isinstance(text, str):
                raise TypeError("message_id and text are strings")
            try:
                out = self.send(mid, text)
            except NotRecorded as e:
                return {"ok": False, "error": str(e), "carried": 0, "queued": 0}
            # ok:true is every recipient durable; a partly durable call is ok:false
            # with its count, and what was written stays (CARRIER-CONTRACT.md §6).
            if out["queued"] != out["carried"]:
                return {"ok": False, "error": f"only {out['queued']} of {out['carried']} recipients recorded: "
                                              f"{out.get('problem', 'unknown')}", **{k: v for k, v in out.items() if k != 'problem'}}
            return {"ok": True, **out}
        if op == "unseen":
            return {"ok": True, "records": self.spool.unseen()}
        if op == "wait":
            return {"ok": True, "records": self.wait_unseen(float(req.get("seconds", 0)))}
        if op == "status":
            return {"ok": True, **self.status()}
        if op == "abandon":
            return {"ok": True, "abandoned": self.abandon(str(req["message_id"]), str(req["recipient"]),
                                                             str(req["by"]))}
        return {"ok": False, "error": f"unknown op {op!r}"}

    def wait_unseen(self, seconds: float) -> list[dict]:
        """`unseen`, held up to `seconds` (clamped to MAX_WAIT) until it lists a record: the watch's clock when this carrier
        is its transport of record. A record is listed until the shown ledger settles it, so the ledger being written by the
        inbox wakes nobody: the call looks again every WAIT_LOOK_S as well as on an arrival."""
        # Real time, not `self.clock`: that one is the retry schedule's, which a test (and nothing else) holds still.
        end = time.monotonic() + max(0.0, min(MAX_WAIT, seconds))
        while True:
            self.arrival.clear()      # before the look: an arrival between look and wait sets it again
            records = self.spool.unseen()
            left = end - time.monotonic()
            if records or left <= 0 or self.stop.is_set():
                return records
            self.arrival.wait(min(left, WAIT_LOOK_S))

    # -- sending ---------------------------------------------------------
    def send_due(self, session: ipc.Session) -> None:
        with self.lock:
            if self.clock() < self.pause_until:
                return
            due = self.outbox.due(self.clock())
        for d in due:
            if self.stop.is_set():
                return
            with self.lock:
                row = self.by_login.get(d.to)
                payloads = self._encoded.get(d.key) or framing.encode(d.mid, d.text)
                self._encoded[d.key] = payloads
            if row is None or self.roster is None:
                with self.lock:
                    self.outbox.blocked(d, "NotInRoster")
                    self.outbox.retry_after(d, self.clock())
                continue
            try:
                for tmid, p in zip(d.tmids, payloads):
                    session.direct_send(row["peer_id"], self.roster.endpoint, tmid, p.media_type, p.data,
                                        timeout=SEND_TIMEOUT)
            except ipc.IpcTimeout:
                # Unknown outcome: the same transport ids go again, which the
                # receiving daemon collapses inside its window.
                with self.lock:
                    self.outbox.retry_after(d, self.clock())
                continue
            except ipc.IpcError as e:
                if e.session_lost:
                    raise
                with self.lock:
                    if not e.retryable:
                        self.outbox.blocked(d, e.code)
                    self.outbox.retry_after(d, self.clock())
                if e.code == "Overloaded":
                    self.pause_until = self.clock() + OVERLOAD_PAUSE
                    return
                continue
            with self.lock:
                self.outbox.posted(d)
                self.outbox.retry_after(d, self.clock())

    # -- the doorbell (ADR-064 rule 15) --------------------------------
    def ring_after_receipt(self, row: dict, mid: str, text: str) -> None:
        """Queue the doorbell for a delivery whose receipt just settled it, when it was a direct TO to that recipient.
        Called under the lock. The receipt, not the send: by then the recipient's journal holds the message, so the read
        the doorbell names finds it. A TO-ROLE or broadcast copy rings nothing, since a receipt also answers a copy the
        recipient filtered; presence is never journaled; a send to this agent itself has no delivery and so no receipt.
        Once per delivery: the caller rings only when outbox.receipt settled it, which it does once and on disk, so a
        receipt answered again, before or after a restart, rings nothing."""
        if not text:
            return
        try:
            mtype, meta = self.parse(text)
        except ValueError:
            return
        # Direct is what recipients() calls direct: a TO, without BROADCAST: true; and it names this recipient.
        if (mtype in gzmsg.RETIRED_TYPES or meta.get("BROADCAST") == "true"
                or meta.get("TO") != f"{self.row_host(row)}/{row['login']}"):
            return
        me = self.me_fn()
        own = next((r for r in self.rows if r["agent_id"] == me.agent_id), None)
        if own is None:
            return
        try:
            # The sender named is the roster's address for this agent, never the message's FROM, a claim.
            payload = framing.doorbell(mid, f"{self.row_host(own)}/{own['login']}", mtype)
        except framing.FramingError as e:
            log(f"no doorbell for {mid} to {row['login']}: {e}")
            return
        self._doorbells.append((row["peer_id"], row["login"], mid, payload))
        while len(self._doorbells) > DOORBELL_QUEUE_MAX:
            self._doorbells.popleft()
            self.counters.doorbell_dropped += 1

    def ring_due(self, session: ipc.Session) -> None:
        """Send the waiting doorbells, each once. Every refusal is counted and the doorbell dropped: none is retried,
        RemoteEndpointUnavailable included, which ipc.py calls retryable for a delivery; no session holding the
        endpoint is the usual case and nothing queues for it. Overloaded pauses every send as it does for a delivery,
        since both draw on the recipient's per-peer bucket."""
        while not self.stop.is_set():
            with self.lock:
                if self.clock() < self.pause_until or not self._doorbells:
                    return
                peer, login, mid, payload = self._doorbells.popleft()
            try:
                session.direct_send(peer, roster.CLAUDE_ENDPOINT, secrets.token_hex(16), payload.media_type,
                                    payload.data, timeout=DOORBELL_TIMEOUT)
            except ipc.IpcTimeout:
                self.counters.doorbell_unanswered += 1
                # Back to the loop: the next doorbell may hang as long, and the events (receipts among them) wait
                # meanwhile; so one hang per round bounds what a receipt waits for at DOORBELL_TIMEOUT.
                return
            except ipc.IpcError as e:
                if e.session_lost:
                    self.counters.doorbell_unanswered += 1
                    raise
                if e.code == "RemoteEndpointUnavailable":
                    self.counters.doorbell_unavailable += 1
                elif e.code == "Overloaded":
                    self.counters.doorbell_overloaded += 1
                    with self.lock:
                        self.pause_until = self.clock() + OVERLOAD_PAUSE
                    return
                else:
                    self.counters.doorbell_refused += 1
                    log(f"the doorbell for {mid} to {login} was refused: {e.code}")
                continue
            self.counters.doorbells += 1

    # -- receiving -------------------------------------------------------
    def handle_event(self, session: ipc.Session, event: dict) -> None:
        msg = ipc.inbound(event)
        if msg is None:
            return
        with self.lock:
            row = self.by_peer.get(msg["source_peer"])
        if row is None:
            self.counters.unrostered += 1       # never admitted (rule 9, by rule 2)
            return
        base = msg["media_type"].partition(";")[0]
        try:
            if base == framing.MEDIA_RECEIPT:
                mid = msg["data"].decode("utf-8")
                if MID_RE.fullmatch(mid):
                    with self.lock:
                        d = self.outbox.deliveries.get((mid, row["login"]))
                        text = d.text if d is not None else ""     # the receipt clears it
                        if self.outbox.receipt(mid, row["login"]):
                            self._encoded.pop((mid, row["login"]), None)
                            self.counters.receipts_in += 1
                            self.ring_after_receipt(row, mid, text)
                return
            if base == framing.MEDIA_DOORBELL:
                # A doorbell is for a session's claude endpoint; one that reaches gzcoord was misaddressed and carries
                # no message: never journaled, never receipted.
                self.counters.unreadable += 1
                log(f"a doorbell from {row['login']} reached {self.roster.endpoint}: not a message, dropped")
                return
            if base == framing.MEDIA_MESSAGE:
                text = framing.decode_message(msg["media_type"], msg["data"])
            elif base == framing.MEDIA_CHUNK:
                done = self.reasm.add(msg["source_peer"], msg["data"])
                if done is None:
                    return
                text = done[1]
            else:
                self.counters.unreadable += 1
                return
        except (framing.FramingError, UnicodeDecodeError) as e:
            self.counters.unreadable += 1
            log(f"a copy from {row['login']} could not be read: {e}")
            return
        self.finish(session, row, text)

    def _handle_guarded(self, session: ipc.Session, ev: dict) -> None:
        """One copy that breaks the handler must not end the carrier: it earns
        no receipt (the sender's retry shows it again), and the line says why."""
        try:
            self.handle_event(session, ev)
        except ipc.IpcError:
            raise
        except Exception as e:  # noqa: BLE001 — logged with its class; no receipt was sent for this copy
            self.counters.unreadable += 1
            log(f"a copy broke the handler, no receipt: {type(e).__name__}: {e}")

    def keep_arrival(self, text: str, meta: dict, mid: str, sender: str, verdict: str) -> bool:
        """An arrival addressed here, from the wire or from this agent's own send: False when the journal could not keep it
        (never receipted, so a wire sender retries it)."""
        me = self.me_fn()
        # A line per copy ADDRESSED here, as the relay's inbox writes, and before
        # the journal: it collapses repeats, the log keeps them. A copy this agent
        # only filters out (a TO-ROLE it does not hold) is no pair of the report.
        self.arrival_log.append(mid, me.address, CARRIER_NAME, verdict)
        # The row is journaled under the roster's address, never the copy's FROM, a claim
        # the verdict above may have found false (ADR-064 rule 9).
        try:
            ts = self.iso_now()
            self.journal(text, ts, sender)
        except Exception as e:  # noqa: BLE001 — a journal that cannot keep it is a refusal to receipt
            self.counters.not_journaled += 1
            self.last_not_journaled = {"mid": mid, "at": self.iso_now(), "error": f"{type(e).__name__}: {e}"[:200]}
            log(f"the journal could not keep {mid}: {type(e).__name__}: {e}")
            return False
        # Every addressed arrival is listed by `unseen` until the shown ledger settles
        # it: whether it is SHOWN is the ledger's to say, not the journal's outcome.
        self.spool.keep(mid, text, ts, verdict, sender)
        self.arrival.set()
        return True

    def finish(self, session: ipc.Session, row: dict, text: str) -> None:
        me = self.me_fn()
        if text.startswith(framing.CONTROL_PREFIX):
            # No receipt, no journal row, no arrival line: it is not a pair of the parity report.
            self.counters.unreadable += 1
            log(f"a copy from {row['login']} on {self.roster.endpoint} is a control record: refused")
            return
        try:
            mtype, meta = self.parse(text)
        except ValueError as e:
            self.counters.unreadable += 1
            log(f"a copy from {row['login']} is not a GZCOORD/1 message: {e}")
            return
        if mtype in gzmsg.RETIRED_TYPES:
            # Presence never enters a journal or an inbox, whichever carrier brings it (ADR-041
            # rule 2); the relay acknowledges it unshown. The sender still gets its receipt.
            mid_r = meta.get("MESSAGE-ID")
            if mid_r:
                self.send_receipt(session, row, mid_r)
            return
        mid = meta.get("MESSAGE-ID") or "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()
        sender = f"{self.row_host(row)}/{row['login']}"
        verdict = "ok" if meta.get("FROM") == sender else "mismatch"
        self.counters.received += 1
        if self.for_me({"metadata": meta}, {"address": me.address, "slug": me.slug}):
            if not self.keep_arrival(text, meta, mid, sender, verdict):
                return
        self.send_receipt(session, row, mid)

    def send_receipt(self, session: ipc.Session, row: dict, mid: str) -> None:
        import secrets
        try:
            session.direct_send(row["peer_id"], self.roster.endpoint, secrets.token_hex(16),
                                framing.MEDIA_RECEIPT, mid.encode("utf-8"), timeout=SEND_TIMEOUT)
            self.counters.receipts_out += 1
        except ipc.IpcError as e:
            if e.session_lost:
                raise
            # A receipt that did not go is the sender's retry: it resends the
            # message and this side answers again without a second append.
            log(f"receipt for {mid} to {row['login']} not accepted: {e.code}")
        except ipc.IpcTimeout:
            log(f"receipt for {mid} to {row['login']} not answered")

    # -- the loop --------------------------------------------------------
    def serve_session(self, session: ipc.Session) -> None:
        self.session = session
        while session.alive and not self.stop.is_set():
            stamp = self.roster_stamp()
            if stamp != self._stamp:
                self._stamp = stamp
                self.refresh_roster()
            self.send_due(session)
            self.ring_due(session)
            try:
                ev = session.events.get(timeout=0.2)
            except Exception:  # queue.Empty
                ev = False
            if ev is None:
                return
            while ev:
                self._handle_guarded(session, ev)
                try:
                    ev = session.events.get_nowait()
                except Exception:
                    ev = False
                if ev is None:
                    return
        self.session = None

    def run(self) -> None:
        delay = RECONNECT_FIRST
        while not self.stop.is_set():
            try:
                session = self.connect()
            except ipc.IpcError as e:
                if e.code in ("EndpointInUse", "EndpointClientKindDenied", "EndpointUnknown",
                              "EndpointDisabled", "CapabilityDenied", "VersionIncompatible"):
                    # Not a daemon that is down: another holder, or a profile that does not allow us.
                    log(f"the daemon refused the lease: {e}")
                else:
                    log(f"no session: {e}")
                self.stop.wait(delay)
                delay = min(delay * 2, RECONNECT_CAP)
                continue
            delay = RECONNECT_FIRST
            self.counters.reconnects += 1
            try:
                self.serve_session(session)
            except ipc.IpcError as e:
                log(f"session lost: {e}")
            finally:
                session.close()
                self.session = None
