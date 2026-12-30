"""tools/fabric/gzcoord/carrier/control_link.py — the control plane's second carrier:
InterWeave, through `interweave-human` on the profile's `fabric-control`
endpoint (agent-fabric ADR-029 rule 18; ADR-064 rule 12). Off unless
runtime/control/config.json `control_carrier` is "dual" or "interweave" (agentd.control_config; control/carrier_cfg.py).
Under "interweave" it is the only carrier, and CARRIER_ACTION_OPS go through hostexec to bin/fabric-op instead; the read of the carrier itself goes by the carrier and, for an account that does not answer, by hostexec.

CONTRACT (ADR-029 rule 18, line for line):
  child      agentd runs ONE supervised long-lived child,
               interweave-human --profile gzcoord listen --json --input
                 --consume --endpoint fabric-control
             from ~/.local/bin (where the pinned release's install.sh puts
             it), and sends through its stdin. Nothing else runs
             interweave-human on that profile, and no admin-changing verb
             is ever driven: the argv above is the only one this module builds.
  framing    a record is `fabric-control/1 ` + its JSON, one text message,
             sent to `<peer>/fabric-control`. Anything arriving without the
             prefix is dropped; the GZCoord carrier refuses the prefix on
             gzcoord (gzcoord/carrier/engine.py).
  authority  a request counts only when its `from` is the address the roster
             maps the message's author PeerId to; a reply reaches fabric-ctl
             only from the PeerId of its own `from`, except this account's own,
             which is answered in-process and is this account's by uid, not by
             PeerId (j245). A PeerId the roster does
             not hold is never admitted. The roster is the only source: the
             rows that verify (ADR-064 rule 2), re-verified when the file moves.
  one seen-set  the request is decided by agentd's own accept(), whichever
             carrier brought it, so a request on both is answered once.
  budgets    a send is `"pending": false`: when its wait runs out the child
             cancels it, so nothing is left in the human store for a later
             run to send. A send is never queued for a later child. Two sends are
             handed over again (Carrier.send_to retry) when the child ended
             under them, did not drain, was restarting, answered nothing or
             was refused as overloaded: a request's send within its own
             budget (a fan-out loses none to a wedged-child kill) and the
             parts of a memory reply (Carrier.reply_in_order) within
             agentd's PARTS_BOUND_S, each after BACKOFF_S and once the child
             is `ok`, the same record under the same id, one part settled
             before the next is handed over. A reply that is one record is
             tried once. A request's send is bounded by the request's ttl_s. The wait is the line's `wait_ms`
             (an int, 0..86400000; the child refuses a line outside it and
             does not send): a reply's SEND_WAIT_S, a request's budget (the
             smaller of the ask's wait_s and the request's ttl_s, less any
             start-up hold), each in ms, and in a fan-out the time that is
             left when that send is handed over, so a late hand-over never
             outlives the deadline. The child answers a send still unaccepted at its wait with
             outbound `cancelled` and a refused cancel with `failed` and the
             ref; both end that send as failed.
  ops        CARRIER_ACTION_OPS (`-install`, `-start`, `-stop`) are never sent
             by this carrier, and one that arrives on it is dropped: they take
             this channel down. The read, `interweave`, is sent by fabric-ctl
             only under the carrier alone and is answered when it arrives;
             under relay and dual it stays among RELAY_ONLY_OPS.
  parts      an account on both splits once, at PART_BYTES, the bound this
             path was measured to carry (see below), and sends those parts by
             both carriers.
  socket     fabric-ctl holds no lease: it hands its sends to the operator's
             own agentd over $XDG_RUNTIME_DIR/agent-fabric/control.sock
             (mode 0600, same uid, SO_PEERCRED checked) and reads back the
             replies agentd routes to it by `in_reply_to`, with the carrier
             and the authenticated sender. One direct send per target; the
             operator's own address is not sent to: its request is looped back
             to agentd's own handler (Carrier._loop_request), and its reply
             comes back to the waiter in-process, with no child and no roster row.

PART_BYTES. Measured 2026-11-12 on two scratch profiles of one host with the
pinned 0.2.0 programs: random base64 texts of 32 768, 49 152 and 60 000 bytes
were accepted and received whole; 66 000 and over got no `outbound`. The
facade refuses what is over 48 KiB after compression (ADR-064 §3), and
base64 of gzip does not compress, so 32 KiB per part keeps a margin for the
record's own fields and the JSON escaping of an evidence page.

WHAT THE CHILD DOES NOT TELL US, said so a reader does not look for it:
the `outbound` event is printed twice per send (same ref, id and status), and
`accepted` is the daemon taking the message, not the peer receiving it: the
reply is the receipt (ADR-029 rule 18's source, docs/proposals/j422 §4.3).
interweave-human is in release.json `reports` and `program_sha256` from
0.3.0 (j422 F1). The install checks its `--version`; agentd checks its
SHA-256 against the current release's before EVERY spawn (Child's `check`,
carrier.pin.verify_program, the reader admit.py shares). A digest that
differs, a file that cannot be read and a pin without the key each refuse the
spawn with their own log line and leave the channel `off`; under dual the relay
still carries control, and the supervisor's restart re-reads both, so a
corrected install recovers without agentd restarting.
"""
from __future__ import annotations

import collections
import contextlib
import math
import os
import select
import socket
import struct
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Iterable

from control import js
from control.carrier_install import CARRIER_NAME, INSTALL_OP, START_OP, STOP_OP
from gzcoord.carrier import framing, pin, roster as roster_mod

PREFIX = framing.CONTROL_PREFIX
ENDPOINT = roster_mod.CONTROL_ENDPOINT
PROFILE = "gzcoord"
# What the arrival log, the logs and agentd's `via` call this carrier: the package's own name for it.
VIA = CARRIER_NAME
PROGRAM_NAME = "interweave-human"
LISTEN_ARGS = ("--profile", PROFILE, "listen", "--json", "--input", "--consume", "--endpoint", ENDPOINT)
PART_BYTES = 32 * 1024
# The actions that take this channel down or change it: never carried by it, whatever control_carrier says. `upgrade fabric` is not one of them
# (a roster change restarts the daemon of each account it reaches, after which that account answers, unmeasured under InterWeave alone);
# only its run on fabric-ctl's own account leaves the carrier, and last, because that daemon carries the replies of the others
# (control/ctl.py `_operator_last`).
CARRIER_ACTION_OPS = frozenset({INSTALL_OP, START_OP, STOP_OP})
# The read (`CARRIER_NAME`) asks about the channel. Under relay and dual it stays on the relay; under the carrier alone fabric-ctl
# sends it by the carrier and asks an account the send never reached, or that did not answer, by hostexec to fabric-op (ADR-064 rule 14), so a daemon with its relay off
# answers it when it arrives (Carrier.refused_ops).
RELAY_ONLY_OPS = CARRIER_ACTION_OPS | {CARRIER_NAME}


def _refusal_why(refused: frozenset[str]) -> str:
    """Where a refused op goes instead, which depends on the mode: with the read among the refused ones the relay carries it;
    without, the carrier is alone and only hostexec reaches the actions."""
    return "goes on the relay only" if CARRIER_NAME in refused else "goes through hostexec, never on the carrier"
INBOUND_MAX = 256          # the daemon's per-client queue (InterWeave ADR-0055 decision 2)
BACKOFF_S = (1, 2, 4, 8, 16, 32, 60)
SEND_WAIT_S = 10.0         # a reply's send; a request's is min(wait_s, ttl_s) less any start-up hold
WAIT_MS_MAX = 86_400_000   # the child's bound on a line's `wait_ms` (InterWeave #847): past it the line is refused, not sent


def wait_ms(wait_s: float) -> int:
    """A send's wait in the child's unit, clamped to what it accepts. The clamp matters: an out-of-bounds or
    non-integer value is refused and NOT sent, so a nan or huge budget must never reach the line as it is."""
    if math.isnan(wait_s) or wait_s <= 0:
        return 0
    if wait_s >= WAIT_MS_MAX / 1000:   # before the multiply: 1e306 * 1000 overflows to inf, which round() cannot take
        return WAIT_MS_MAX
    return max(0, min(WAIT_MS_MAX, round(wait_s * 1000)))
WRITE_WAIT_S = 5.0         # a line the child's pipe cannot take in this long: the child is not reading
WEDGED_AFTER = 3           # consecutive sends that got no outbound at all: the child is not draining
# An ask held by the Server in agentd's start-up window and not served within its budget: nothing was handed to the child.
NOT_READY = "agentd's InterWeave leg was not ready"
OUT_OF_TIME = "the time ran out before this send was handed to the child"
SOCKET_NAME = "control.sock"
EARLY_HOLD_S = 30.0        # how long a reply waits for its fabric-ctl's session to register
EARLY_MAX = 256
READY_WAIT_S = 60.0       # how long agentd holds back taking requests until its InterWeave leg is ready (roster verified, child's session open)
EARLY_PER_ID = 128        # a fleet's replies to one request, parts of a memory reply included


def short_id(rid: str) -> str:
    """A request id as the journal prints it. A UUIDv7's first 8 characters are its clock to within about 65 s, so two requests
    of one minute print the same and a line "answered twice" cannot be told from two requests; the tail is random. A shorter id
    (a test's) is kept whole, and the 8-character prefix a person greps for stays at the front."""
    return rid if len(rid) <= 12 else f"{rid[:8]}…{rid[-4:]}"


def id_tail(rid: str) -> str:
    """The random end of a long id as a suffix, for a line whose old shape `(<first 8>)` a test and a reader's grep pin: the
    prefix stays where it was and the tail follows the line. Nothing for a short id (a test's)."""
    return "" if len(rid) <= 12 else f" #{rid[-4:]}"


SOCKET_SEND_S = 5.0        # a reply written to fabric-ctl's socket
# How long an open fabric-ctl session may hold agentd's restart back (see Server.hold): long enough for a fleet
# command's replies to come in, short enough that a fabric-ctl left waiting cannot keep the daemon on old code.
HOLD_MAX_S = 600.0
MAX_WAIT_S = 86400        # fabric-ctl's own --timeout is any number of seconds; a day is a bound, not an expectation
MAX_SOCKET_LINE = 1 << 20  # a request line from fabric-ctl; the largest record is far under it
EXIT_WORDS = {3: "no daemon answered for the profile", 4: "another client holds the profile's message store",
              5: "the message store cannot be used"}
# Exit codes after which the channel is `off` rather than merely restarting (j422 §4.1).
OFF_EXITS = (3, 5)


class Refused(Exception):
    """A record this carrier will not take, with the reason a log line gives."""


def say(message: str) -> None:
    sys.stderr.write(f"agentd: {CARRIER_NAME}: {message}\n")
    sys.stderr.flush()


# ── framing ──────────────────────────────────────────────────────────

def frame(record: dict) -> str:
    return PREFIX + js.stringify(record)


def unframe(text: Any) -> dict:
    if not isinstance(text, str) or not text.startswith(PREFIX):
        raise Refused(f"no {PREFIX.strip()} prefix")
    try:
        record = js.json_parse(text[len(PREFIX):])
    except ValueError as e:
        raise Refused(f"not JSON ({js.slice(str(e), 80)})") from e
    if not isinstance(record, dict):
        raise Refused("not a JSON object")
    return record


def socket_path(env: dict[str, str] | None = None) -> str | None:
    """None when there is no runtime directory to keep a 0600 socket in: the caller says so and the relay carries."""
    env = os.environ if env is None else env
    rd = env.get("XDG_RUNTIME_DIR")
    if not rd or not os.path.isabs(rd):
        return None
    return os.path.join(rd, "agent-fabric", SOCKET_NAME)


# ── who sent it: the roster ──────────────────────────────────────────

class Directory:
    """PeerId <-> address, from the roster rows that verify (ADR-064 rule 2). The rows are asked for again
    when `stamp()` changes (verification runs gpg: not per message). A roster that does not verify, or a row
    whose address no host places, maps nothing: nobody is admitted on a guess."""

    def __init__(self, rows: Callable[[], list[dict]], host: str, placed: Callable[[], set[str]],
                 stamp: Callable[[], Any] = lambda: None, log: Callable[[str], None] = say,
                 roster_of: Callable[[], roster_mod.Roster | None] = lambda: None) -> None:
        # `roster_of` is the roster `rows` came from, asked after `rows` so one verification serves both: a row's host
        # is roster.row_host's rule, never a copy of it here (a hostless row is the coordinator's host's, not the reader's).
        self._rows, self._host, self._placed, self._stamp, self._log = rows, host, placed, stamp, log
        self._roster_of = roster_of
        self._lock = threading.Lock()
        self._seen: Any = object()
        self._by_peer: dict[str, str] = {}
        self._by_address: dict[str, str] = {}

    def _load(self) -> None:
        stamp = (self._stamp(), tuple(sorted(self._placed())))
        with self._lock:
            if stamp == self._seen:
                return
            by_peer: dict[str, str] = {}
            try:
                rows = self._rows()
                placed = self._placed()
                ros = self._roster_of() or roster_mod.Roster("", "", (0, 0), tuple(rows))
                for r in rows:
                    address = f"{roster_mod.row_host(r, ros, self._host)}/{r['login']}"
                    if address in placed and isinstance(r.get("peer_id"), str):
                        by_peer[r["peer_id"]] = address
            except Exception as e:  # noqa: BLE001 — whatever stops the roster verifying, the answer is the same: nothing is mapped
                self._log(f"the roster does not verify, admitting nobody: {type(e).__name__}: {e}")
                by_peer = {}
            self._by_peer = by_peer
            self._by_address = {a: p for p, a in by_peer.items()}
            self._seen = stamp

    def warm(self) -> float:
        """Verify the roster now, and say how long it took. Verification runs gpg per row (6 s for this host's 30 rows, and
        tens of seconds with a fleet restarting at once, j163): left to the first send it spent that send's whole budget, and
        the first InterWeave replies after every restart failed with the budget already gone."""
        t0 = time.monotonic()
        self._load()
        return time.monotonic() - t0

    def address_of(self, peer_id: Any) -> str | None:
        self._load()
        return self._by_peer.get(peer_id) if isinstance(peer_id, str) else None

    def peer_of(self, address: Any) -> str | None:
        self._load()
        return self._by_address.get(address) if isinstance(address, str) else None

    def addresses(self) -> list[str]:
        self._load()
        return sorted(self._by_address)


# ── arrivals ─────────────────────────────────────────────────────────

class ArrivalLog:
    """One JSON line per record that arrived, with its carrier and the verdict, for the parity report
    (ADR-029 rule 18: every arrival is logged with its carrier). Owner-only; a line that cannot be
    written is said once and never stops the answer."""

    def __init__(self, path: str, who: str, clock: Callable[[], float] = time.time, log: Callable[[str], None] = say) -> None:
        self.path, self.who, self._clock, self._log = path, who, clock, log
        self._lock = threading.Lock()
        self._said = False

    def add(self, carrier: str, record: Any, verdict: str, sender: str | None = None, to: list[str] | None = None, timeout_s: float | None = None) -> None:
        r = record if isinstance(record, dict) else {}
        line = {"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self._clock())), "who": self.who, "carrier": carrier,
                "kind": r.get("kind") if isinstance(r.get("kind"), str) else None, "id": r.get("id") if isinstance(r.get("id"), str) else None,
                "in_reply_to": r.get("in_reply_to") if isinstance(r.get("in_reply_to"), str) else None,
                "from": sender if sender is not None else (r.get("from") if isinstance(r.get("from"), str) else None),
                "op": r.get("op") if isinstance(r.get("op"), str) else None, "verdict": verdict}
        # A request's addressees, for the parity computation: it needs who was asked to see who never answered. The caller
        # passes the expanded list, because the record's own `to` is the string "*" for a request to everyone.
        if to is not None:
            line["to"] = to
        # How long fabric-ctl waits for this request's answers: what InterWeave alone would have had to deliver within.
        if timeout_s is not None:
            line["timeout_s"] = timeout_s
        part = (r.get("data") or {}).get("part") if isinstance(r.get("data"), dict) else None
        if isinstance(part, dict):
            line["part"] = f"{part.get('slug')}/{part.get('part')}"
        data = (js.stringify(line) + "\n").encode("utf-8")
        with self._lock:
            try:
                os.makedirs(os.path.dirname(self.path), mode=0o700, exist_ok=True)
                fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
                try:
                    os.write(fd, data)
                finally:
                    os.close(fd)
            except OSError as e:
                if not self._said:
                    self._said = True
                    self._log(f"arrival log {self.path} cannot be written ({e}); arrivals are not recorded")


# ── the child ────────────────────────────────────────────────────────

class Send:
    """One send handed to the child: done when the child reports its `outbound` (or refuses the line)."""

    def __init__(self, ref: str) -> None:
        self.ref = ref
        self.started = time.monotonic()
        self._done = threading.Event()
        self.ok = False
        self.why = ""
        # The daemon's problem on the last attempt of a send it is still retrying; says why a send that ran out
        # of time had not been accepted.
        self.last_problem: str | None = None

    def finish(self, ok: bool, why: str = "") -> None:
        if not self._done.is_set():
            self.ok, self.why = ok, why
            self._done.set()

    def wait(self, timeout_s: float) -> tuple[bool, str]:
        # A budget already spent (the hand-over itself ran past it) is said as 0 s: a caller's deadline minus the clock is negative then.
        timeout_s = max(0.0, timeout_s)
        if not self._done.wait(timeout_s):
            why = f"no answer from the child in {timeout_s:g} s"
            if self.last_problem is not None:
                why += f" (the daemon was still retrying: {self.last_problem})"
            return False, why
        return self.ok, self.why


def failed(why: str) -> Send:
    s = Send("-")
    s.finish(False, why)
    return s


CLOSE_WAIT_S = 3.0
# The outbound statuses of a send the daemon is still retrying.
RETRYING = ("sending", "not-confirmed")


class Inbox:
    """Messages read from the child, bounded at INBOUND_MAX: the reader only enqueues, so a slow handler never
    stops the child's stdout. Full: the OLDEST is dropped with a line (a request is stale after ttl_s anyway)."""

    def __init__(self, handle: Callable[[dict], None], log: Callable[[str], None] = say, limit: int = INBOUND_MAX) -> None:
        self._q: collections.deque = collections.deque()
        self._cv = threading.Condition()
        self._handle, self._log, self._limit = handle, log, limit
        self._stop = False
        self.dropped = 0
        self._thread = threading.Thread(target=self._run, name="control-carrier-inbox", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def put(self, event: dict) -> None:
        with self._cv:
            if self._stop:   # _run no longer handles anything after close: without this line the message would vanish unsaid
                self._log("inbox closed: dropped a message read after close; one that came by InterWeave alone is lost")
                return
            if len(self._q) >= self._limit:
                self._q.popleft()
                self.dropped += 1
                self._log(f"inbound queue full ({self._limit}): dropped the oldest message ({self.dropped} so far)")
            self._q.append(event)
            self._cv.notify()

    def close(self) -> None:
        with self._cv:
            self._stop = True
            dropped = len(self._q)
            self._q.clear()
            self._cv.notify()
        if dropped:
            self._log(f"inbox closed with {dropped} unhandled message(s): dropped; one that came by InterWeave alone is lost")
        # A handler still running when close() returned writes the arrival log (makedirs included) after its
        # owner removed the directory, which re-creates it. Short, because agentd's Leaver calls this holding the
        # lock the handler may be waiting on: the wait must not stretch a leave. Never on the thread itself.
        if self._thread.is_alive() and threading.current_thread() is not self._thread:
            self._thread.join(timeout=CLOSE_WAIT_S)
            if self._thread.is_alive():
                self._log(f"inbox handler still running {CLOSE_WAIT_S:g} s after close")

    def _run(self) -> None:
        while True:
            with self._cv:
                while not self._q and not self._stop:
                    self._cv.wait()
                if self._stop:
                    return
                event = self._q.popleft()
            try:
                self._handle(event)
            except Exception as e:  # noqa: BLE001 — one message that breaks the handler is that message's fault
                self._log(f"a message broke the handler ({type(e).__name__}: {js.slice(str(e), 200)})")


class Child:
    """`interweave-human … listen --json --input --consume --endpoint fabric-control`, supervised: restarted with
    backoff 1, 2, 4 … 60 s however it ends (the exit code only says what the log line and `state` say), its
    stderr read into the log so it never blocks, its stdout read line by line. State is `off` (no daemon, the
    store cannot be used, or the digest check refused the program), `restarting`, or `ok` (a `session ready` was read)."""

    def __init__(self, argv: list[str], env: dict[str, str], on_message: Callable[[dict], None], *,
                 log: Callable[[str], None] = say, popen: Callable[..., Any] = subprocess.Popen,
                 backoff: tuple[float, ...] = BACKOFF_S, wait_stop: Callable[[float], bool] | None = None,
                 check: Callable[[], str | None] | None = None) -> None:
        # `check` runs before every spawn and answers why the program must not run, or None.
        self._check = check
        self.argv, self.env, self._on_message, self._log, self._popen, self._backoff = argv, env, on_message, log, popen, backoff
        self.stopped = threading.Event()
        self._wait = wait_stop or self.stopped.wait
        # A condition, not a poll: a sender that must wait for the child to come back wakes on the `ok` that ends its wait.
        self._state_changed = threading.Condition()
        self._state = "restarting"
        self.restarts = 0
        self._lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._proc: Any = None
        self._pending: dict[str, Send] = {}
        self._n = 0
        self._timeouts = 0
        # When the child last reported any outbound or refusal, for any send: proof it is draining its input.
        self._answered_at = 0.0
        self._thread = threading.Thread(target=self._supervise, name="control-carrier-child", daemon=True)

    @property
    def state(self) -> str:
        return self._state

    @state.setter
    def state(self, value: str) -> None:
        with self._state_changed:
            self._state = value
            self._state_changed.notify_all()

    def wait_ok(self, timeout_s: float) -> bool:
        """True once the child's session is open, False when `timeout_s` passes or the child is stopped first."""
        with self._state_changed:
            self._state_changed.wait_for(lambda: self._state == "ok" or self.stopped.is_set(), max(0.0, timeout_s))
            return self._state == "ok" and not self.stopped.is_set()

    def pause(self, seconds: float) -> bool:
        """A retry's backoff, ended early (True) only by the child being stopped; the supervisor's own wait, so a test's clock reaches both."""
        return bool(self._wait(max(0.0, seconds)))

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self.stopped.set()
        with self._state_changed:
            self._state_changed.notify_all()
        with self._lock:
            proc = self._proc
        if proc is not None:
            self._terminate(proc)
        self._thread.join(timeout=10)

    @staticmethod
    def _terminate(proc: Any) -> None:
        with contextlib.suppress(OSError):
            proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(OSError):
                proc.kill()

    # -- supervision ---------------------------------------------------
    def _supervise(self) -> None:
        failures = 0
        while not self.stopped.is_set():
            ready = False
            # A refusal is no spawn failure: the program is there and a check says it must not run. The next
            # backoff asks again, so a corrected install recovers without agentd restarting.
            try:
                refusal = self._check() if self._check is not None else None
            except Exception as e:   # noqa: BLE001 — an unforeseen failure of the check must not end the supervisor thread unseen
                refusal = f"the digest check failed ({type(e).__name__}: {js.slice(str(e), 200)})"
            proc: Any = None
            if refusal is not None:
                self.state = "off"
                self._log(f"not starting {self.argv[0]}: {refusal}; channel off")
            else:
                try:
                    proc = self._popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env)
                except OSError as e:
                    self.state = "off"
                    self._log(f"cannot start {self.argv[0]} ({e}); channel off")
            if proc is not None:
                os.set_blocking(proc.stdin.fileno(), False)   # a write that cannot finish is bounded, see _write
                with self._lock:
                    self._proc = proc
                threading.Thread(target=self._read_stderr, args=(proc,), name="control-carrier-stderr", daemon=True).start()
                ready = self._read_stdout(proc)
                rc = proc.wait()
                with self._lock:
                    self._proc = None
                for pipe in (proc.stdin, proc.stdout, proc.stderr):
                    with contextlib.suppress(OSError, ValueError, AttributeError):
                        pipe.close()
                self._fail_pending("the child ended")
                if not self.stopped.is_set():
                    self.state = "off" if rc in OFF_EXITS else "restarting"
                    self._log(f"the child exited {rc}" + (f": {EXIT_WORDS[rc]}" if rc in EXIT_WORDS else "")
                              + ("" if rc != 4 else " (it is not killed here)") + "; restarting")
            if self.stopped.is_set():
                return
            failures = 0 if ready else failures + 1
            self.restarts += 1
            if self._wait(self._backoff[min(max(failures - 1, 0), len(self._backoff) - 1)]):
                return

    def _read_stderr(self, proc: Any) -> None:
        for raw in proc.stderr:
            line = raw.decode("utf-8", "replace").strip()
            if line:
                self._log(f"interweave-human: {js.slice(line, 300)}")

    def _read_stdout(self, proc: Any) -> bool:
        ready = False
        for raw in proc.stdout:
            try:
                ev = js.json_parse(raw.decode("utf-8", "replace"))
            except ValueError:
                self._log(f"a line that is not JSON: {js.slice(raw.decode('utf-8', 'replace').strip(), 120)}")
                continue
            if not isinstance(ev, dict):
                continue
            try:
                ready = self._event(ev) or ready
            except Exception as e:  # noqa: BLE001 — one event that breaks a handler must not end the supervisor's reader
                self._log(f"an event broke its handler ({type(e).__name__}: {js.slice(str(e), 200)})")
        return ready

    def _event(self, ev: dict) -> bool:
        """One line of the child's stdout; True when it was `session ready`."""
        kind = ev.get("event")
        if kind == "session":
            if ev.get("session") == "ready":
                self.state = "ok"
                with self._lock:
                    self._timeouts = 0
                return True
            self.state = "restarting"
            self._log(f"session {js.string(ev.get('session'))}")
        elif kind == "message":
            self._on_message(ev)
        elif kind == "outbound":
            self._outbound(ev)
        elif kind == "failed" and isinstance(ev.get("ref"), str):
            # A cancel the daemon refused (the send may yet go): the send ends failed, never dropped to time out.
            self._resolve(ev["ref"], False, f"the child could not cancel it: {js.string(ev.get('reason'))}")
        elif kind == "input-refused":
            self._resolve(ev.get("ref"), False, f"the child refused the line: {js.string(ev.get('reason'))}")
        return False

    # -- sends ---------------------------------------------------------
    def _resolve(self, ref: Any, ok: bool, why: str = "") -> None:
        with self._lock:
            # The answer itself clears the tally: a timeout settled later for an older send must not wipe the
            # timeouts of sends handed over after this answer.
            self._answered_at = time.monotonic()
            self._timeouts = 0
            send = self._pending.pop(ref, None) if isinstance(ref, str) else None
        if send is not None:   # the child prints each outbound twice: the second finds nothing, and is ignored
            send.finish(ok, why)

    def _outbound(self, ev: dict) -> None:
        status, problem = ev.get("status"), ev.get("problem")
        ref = ev.get("ref")
        # InterWeave prints the last attempt's problem on a send it still retries (`sending`, `not-confirmed`;
        # apps/human-cli/src/output.rs `outbound_problem`), so a problem alone never ends a send: a peer
        # restarting (route-unavailable, which InterWeave retries) would fail every send that reaches it. Any
        # other status that carries a problem is unknown to this code and fails at once, as it always did.
        if status in ("accepted", "published"):
            self._resolve(ref, True)
        elif status in RETRYING:
            if problem is None:
                return
            with self._lock:
                # A retry report is an answer: proof the child drains its input, so the wedged tally restarts as in _resolve.
                self._answered_at = time.monotonic()
                self._timeouts = 0
                send = self._pending.get(ref) if isinstance(ref, str) else None
                if send is not None:
                    send.last_problem = js.string(problem)
        elif status in ("cancelled", "needs-attention") or problem is not None:
            if problem is None:
                with self._lock:
                    send = self._pending.get(ref) if isinstance(ref, str) else None
                    problem = send.last_problem if send is not None else None
            # A terminal event may carry no problem (the fake's retried ones do, InterWeave's may not): then the last retried attempt's is the reason.
            why = f"the daemon refused it: {js.string(problem)}" if problem is not None else f"the send ended {status}"
            self._resolve(ref, False, why)

    def _fail_pending(self, why: str) -> None:
        with self._lock:
            pending, self._pending = self._pending, {}
        for s in pending.values():
            s.finish(False, why)

    def send(self, conversation: str, text: str, wait_s: float = SEND_WAIT_S) -> Send:
        """One direct send, never pending: handed to the child now, or failed now when it is not ready. A send is
        never queued here for a later child: a request that waited past its ttl_s would only be refused."""
        with self._lock:
            proc = self._proc
            if self.state != "ok" or proc is None or proc.stdin is None:
                return failed(f"the InterWeave channel is {self.state}")
            self._n += 1
            ref = f"{os.getpid()}-{self._n}"
            send = Send(ref)
            self._pending[ref] = send
        line = js.stringify({"send": {"conversation": conversation, "text": text, "ref": ref, "pending": False,
                              "wait_ms": wait_ms(wait_s)}}) + "\n"
        # Outside `_lock`: the reader resolves outbound events under it, and a write that blocks must not stop it.
        problem = self._write(proc, line.encode("utf-8"))
        if problem:
            with self._lock:
                self._pending.pop(ref, None)
            return failed(problem)
        return send

    def _write(self, proc: Any, data: bytes) -> str | None:
        """The whole line or none of it is a line the child can read: a write the child does not drain within
        WRITE_WAIT_S leaves half a line in its pipe, so the child is ended as wedged (the supervisor restarts it)
        and the send fails; it is never left blocking the callers behind it."""
        with self._write_lock:
            end = time.monotonic() + WRITE_WAIT_S
            view = memoryview(data)
            try:
                fd = proc.stdin.fileno()   # inside the try: the supervisor closes it when the child has ended
                while view:
                    try:
                        view = view[os.write(fd, view):]
                    except BlockingIOError:
                        left = end - time.monotonic()
                        if left <= 0 or not select.select([], [fd], [], left)[1]:
                            self._log(f"the child did not drain its input in {WRITE_WAIT_S:g} s: ended as wedged")
                            self.state = "restarting"   # later sends fail at once, before the supervisor has seen the exit
                            self._terminate(proc)
                            return "the child does not drain its input"
            except (OSError, ValueError) as e:
                return f"the child's input is closed ({e})"
        return None

    def settle(self, send: Send, wait_s: float) -> tuple[bool, str]:
        """Wait for a send's outcome; a child that answers nothing three sends running is wedged and ended (the
        supervisor restarts it), a restart that costs the lease only for a moment."""
        ok, why = send.wait(wait_s)
        # "self": a loopback never touched the child, so it neither counts toward nor resets its wedged tally.
        # An answer clears the tally in _resolve when it arrives; a settle that returns late for an older send
        # must not clear it again over the timeouts of sends handed over after that answer.
        if ok or send.ref in ("-", "self") or send._done.is_set():
            return ok, why
        with self._lock:
            self._pending.pop(send.ref, None)
            # Under a fan-out many sends are in flight at once and slow peers time out together while the child
            # answers others: a timeout counts only when the child answered nothing at all since this send was
            # handed over; otherwise the child is draining (its answer already cleared the tally, see _resolve).
            if self._answered_at < send.started:
                self._timeouts += 1
            wedged, proc = self._timeouts >= WEDGED_AFTER, self._proc
            if wedged and proc is not None:
                self._timeouts = 0   # in the decision's own critical section: two settles never both end the child
        if wedged and proc is not None:
            self._log(f"the child answered nothing for {WEDGED_AFTER} sends: ended as wedged")
            self.state = "restarting"
            self._terminate(proc)
        return False, why


# ── the router ───────────────────────────────────────────────────────

class Carrier:
    """Inbound records are judged (prefix, roster, `from`, op) and handed to `on_request` or to the fabric-ctl
    waiting for the reply; outbound ones go to `<peer>/fabric-control`."""

    def __init__(self, *, directory: Directory, child: Child, me: str, on_request: Callable[[dict, str], None],
                 arrivals: ArrivalLog, log: Callable[[str], None] = say, relay_off: bool = False) -> None:
        self.directory, self.child, self.me, self._on_request, self.arrivals, self._log = directory, child, me, on_request, arrivals, log
        # With the relay off (the carrier alone) this account is asked the carrier's own read by the carrier and answers it;
        # under dual it is asked on the relay only, so one that arrives here is dropped as before.
        self.refused_ops = CARRIER_ACTION_OPS if relay_off else RELAY_ONLY_OPS
        self._waiters: dict[str, Callable[[dict, str], None]] = {}
        self._early: dict[str, tuple[list[tuple[dict, str]], float]] = {}   # (record, sender) of replies that came before their waiter
        self._ended: dict[str, None] = {}                       # request ids whose waiter came and went (insertion-ordered, bounded)
        self._lock = threading.Lock()
        self.inbox = Inbox(self.inbound, log)
        child._on_message = self.inbox.put

    def start(self, begin: bool = True) -> None:
        """The child at once; the inbox with it, or later by `begin_inbox` when the caller has to be ready for what it hands on."""
        self.child.start()
        if begin:
            self.inbox.start()

    def begin_inbox(self) -> None:
        self.inbox.start()

    def stop(self) -> None:
        self.child.stop()
        self.inbox.close()

    def wait_ready(self, budget_s: float) -> str:
        """The child's state once it has a session (`ok`) or will not have one (`off`: not installed, refused by the pin),
        or when `budget_s` is spent: `restarting` then."""
        end = time.monotonic() + budget_s
        while self.child.state == "restarting" and time.monotonic() < end:
            time.sleep(0.05)
        return self.child.state

    # -- in ------------------------------------------------------------
    def inbound(self, ev: dict) -> None:
        if ev.get("direction") not in (None, "in"):
            return
        # A row drained from the store at session open names no endpoint; fabric-control is the profile's only
        # human endpoint (the render, R3), so null is ours. Another endpoint's is not.
        if ev.get("local_endpoint") not in (None, ENDPOINT):
            return
        author, text = ev.get("author"), ev.get("text")
        sender = self.directory.address_of(author)
        if sender is None:
            self._log(f"dropped a message from a PeerId the roster does not hold ({js.slice(js.string(author), 60)})")
            return
        try:
            record = unframe(text)
        except Refused as e:
            self._log(f"dropped a message from {sender}: {e}")
            return
        kind, frm = record.get("kind"), record.get("from")
        if frm != sender:
            self.arrivals.add(VIA, record, "forged-from", sender)
            self._log(f"dropped a {js.string(kind)} from {sender} that says it is from {js.slice(js.string(frm), 60)}")
            return
        if isinstance(record.get("op"), str) and record["op"] in self.refused_ops:
            self.arrivals.add(VIA, record, "relay-only-op", sender)
            self._log(f"dropped {record['op']} from {sender}: {_refusal_why(self.refused_ops)}")
            return
        if kind == "request":
            self.arrivals.add(VIA, record, "ok", sender)
            self._on_request(record, sender)
        elif kind == "reply":
            self._route_reply(record, sender)
        else:
            self._log(f"dropped a {js.slice(js.string(kind), 20)} record from {sender}")

    def _route_reply(self, record: dict, sender: str) -> None:
        rid = record.get("in_reply_to")
        dropped: list[dict] = []
        with self._lock:
            waiter = self._waiters.get(rid) if isinstance(rid, str) else None
            # This account's own answer can beat its fabric-ctl's session to `watch`: fabric-ctl posts the relay copy
            # first (the record, never held behind this carrier), agentd answers that copy at once, and the session
            # registers its waiter only when the connection is accepted. Dropped as no-waiter, the account's own row
            # then read "relay only" in dual (j164). The same race holds for every account, not this one alone: the relay
            # copy is posted first, a fast account answers both carriers within the second, and its InterWeave reply
            # can beat the session's `watch` (j160: 19 of 727 no-waiter lines, all inside the first second).
            # Kept for the session that is about to come, never for one that came and went (_ended), and
            # bounded in ids, in age and in records per id: nobody may ever ask for it.
            keep = (waiter is None and isinstance(rid, str) and rid not in self._ended
                    and len(self._early.get(rid, ([], 0.0))[0]) < EARLY_PER_ID)
            if keep:
                now = time.monotonic()
                for k in [k for k, (_r, t) in self._early.items() if now - t > EARLY_HOLD_S]:
                    dropped.extend(self._early.pop(k)[0])
                if rid not in self._early and len(self._early) >= EARLY_MAX:   # a held id's next reply never evicts another id's, nor its own
                    dropped.extend(self._early.pop(next(iter(self._early)))[0])
                self._early.setdefault(rid, ([], now))[0].append((record, sender))
        # A held reply nobody came for ends as the no-waiter it would have been: said, so its cause stays readable.
        for old, old_sender in dropped:
            self.arrivals.add(VIA, old, "no-waiter", old_sender)
        self.arrivals.add(VIA, record, "ok" if waiter else ("held" if keep else "no-waiter"), sender)
        if waiter is not None:
            waiter(record, sender)

    def _loop_request(self, record: dict) -> None:
        """The operator's own row without the relay or the child: the request goes to this process's handler as an
        arrival from this account, and its reply comes back through `reply` to the waiter. The sender is this
        account by construction (Server refuses a record `from` anyone else), so nothing here is a claim to check;
        the handler judges the signature and the replay ledger exactly as for a peer's copy."""
        self.arrivals.add(VIA, record, "ok", self.me)

        def run() -> None:
            try:
                self._on_request(record, self.me)
            except Exception as e:  # noqa: BLE001 — a thread nobody joins: said, never lost silently
                self._log(f"own request {short_id(js.string(record.get('id')))} failed to be handled: {e}")
        threading.Thread(target=run, name="control-carrier-self", daemon=True).start()

    def watch(self, request_id: str, waiter: Callable[[dict, str], None]) -> None:
        with self._lock:
            self._waiters[request_id] = waiter
            held = self._early.pop(request_id, ([], 0.0))[0]
        for record, sender in held:
            self.arrivals.add(VIA, record, "ok", sender)
            waiter(record, sender)

    def unwatch(self, request_id: str) -> None:
        with self._lock:
            self._waiters.pop(request_id, None)
            self._early.pop(request_id, None)
            self._ended[request_id] = None
            while len(self._ended) > EARLY_MAX:
                del self._ended[next(iter(self._ended))]

    # -- out -----------------------------------------------------------
    def start_send(self, address: str, record: dict, wait_s: float = SEND_WAIT_S) -> Send:
        if address == self.me:
            if record.get("kind") != "request" or (isinstance(record.get("op"), str) and record["op"] in self.refused_ops):
                return failed("this account (only a request that may go by InterWeave loops back)")
            self._loop_request(record)
            sent = Send("self")
            sent.finish(True)
            return sent
        peer = self.directory.peer_of(address)
        if peer is None:
            return failed("no roster row")
        return self.child.send(f"{peer}/{ENDPOINT}", frame(record), wait_s)

    def send_to(self, addresses: Iterable[str], record: dict, wait_s: float, *, retry: bool = False,
                attempt_s: float | None = None) -> dict[str, tuple[bool, str]]:
        """One direct send per address, all handed to the child before any is waited on; every hand-over STARTS inside `wait_s`.
        The last may run WRITE_WAIT_S past it: a hand-over is not cut by this budget, because a line cut off half way leaves
        half a line in the child's pipe and Child._write ends the child as wedged for that. A waiter therefore allows the
        budget plus WRITE_WAIT_S (fabric-ctl's wait_sent, Leg.open).
        The deadline counts from the first hand-over: a child that drains its pipe slowly makes each hand-over take
        seconds, and a budget that began after them let a 29-account send run past fabric-ctl's wait for it (j144:
        ctl gave up at its budget + 5 s and the answer went to a closed socket). A send not yet handed over when the
        time is out is not made; it fails, never sent, and the relay carries it. Each hand-over carries the time LEFT as its
        child-side wait, not the whole budget: a send handed over late and held for the whole budget would outlive the deadline
        and the request's ttl_s, which the child would still deliver after agentd had reported it unsent.

        `retry`: a send that failed for a reason a later child may not share (the child ended under it, did not drain its
        input, was restarting, answered nothing, or the daemon refused it as overloaded: a transient reason, never an `off` channel or a refused line) is handed over again, the same
        record under the same id, after BACKOFF_S and once the child is `ok`, until `wait_s` is spent. The wedged-child kill
        (Child._write) fails every send that child held, and one fan-out of 32 asks lost ten to twenty of them to it (j334).
        A copy the first try did deliver arrives twice: every receiver keeps the first of an id (accept()'s seen set, fabric-ctl's
        parts by slug and number). `attempt_s` caps one round's wait, so a reply's part that no daemon answers is tried again
        within the bound rather than holding it whole. Without `retry` a failure is the answer, as it always was."""
        start = time.monotonic()
        final = start + wait_s
        per = wait_s if attempt_s is None else attempt_s
        targets = list(addresses)
        results = self._round(targets, record, min(start + per, final) if retry else final)
        rnd = 0
        while retry:
            again = [a for a, (ok, why) in results.items() if not ok and _transient(why)]
            left = final - time.monotonic()
            if not again or left <= 0:
                break
            if self.child.pause(min(BACKOFF_S[min(rnd, len(BACKOFF_S) - 1)], left)):
                break
            rnd += 1
            if not self.child.wait_ok(final - time.monotonic()):
                break
            for a, r in self._round(again, record, min(time.monotonic() + per, final)).items():
                # A round that ran out of time before it handed anything over says nothing new, and a later "never left"
                # (the channel restarting) must not replace an earlier "the child ended under it", which may have been
                # delivered: fabric-ctl reads never_sent() to say "nothing sent", and a re-run of an action is no retry.
                if r[1] == OUT_OF_TIME or (not r[0] and never_sent(r[1]) and not never_sent(results[a][1])):
                    continue
                results[a] = r
        return results

    def _round(self, addresses: list[str], record: dict, deadline: float) -> dict[str, tuple[bool, str]]:
        started = [(a, self.start_send(a, record, max(0.0, deadline - time.monotonic())) if time.monotonic() < deadline else failed(OUT_OF_TIME)) for a in addresses]
        return {a: self.child.settle(s, deadline - time.monotonic()) for a, s in started}

    def reply(self, request: dict, reply: dict) -> None:
        """The same reply a relay copy was posted for, to the sender's own PeerId (in-process to the waiter when the
        sender is this account). Nothing here raises: the relay
        copy is posted first and is the record."""
        self.reply_in_order(request, [reply], None)

    def reply_in_order(self, request: dict, records: list[dict], bound_s: float | None) -> None:
        """A reply and the parts that follow it, each settled before the next is handed to the child, so a fleet's burst
        meets the child's pipe one send per account and never thirty at once (the 2026-12-14 harvest lost 6 of 31 accounts' parts).
        With `bound_s` a part that fails is handed over again (send_to's retry) until the bound, the same record each time; a
        part still unsent then, and every part after it, is journalled with its number and the reply's id, never dropped
        silently. Without it (one reply) one attempt, as before."""
        op = request.get("op")
        if isinstance(op, str) and op in self.refused_ops:
            return
        to = request.get("from")
        if to == self.me:
            for record in records:
                self._route_reply(record, self.me)   # the requester is this account: no peer to send to
            return
        final = None if bound_s is None else time.monotonic() + bound_s
        for i, record in enumerate(records):
            if not isinstance(to, str):
                ok, why = False, "no sender"
            elif final is None:
                ok, why = self.send_to([to], record, SEND_WAIT_S)[to]
            else:
                ok, why = self.send_to([to], record, max(0.0, final - time.monotonic()), retry=True, attempt_s=SEND_WAIT_S)[to]
            if not ok:
                bound = "" if bound_s is None else f" within {bound_s:g} s"
                for j, lost in enumerate(records[i:]):
                    cause = why if j == 0 else f"{part_label(record)} was not sent"
                    self._log(f"reply {short_id(js.string(lost.get('id')))} ({part_label(lost)}, to request "
                              f"{short_id(js.string(lost.get('in_reply_to')))}) to {js.slice(js.string(to), 60)} not sent{bound}: {cause}")
                return


def part_label(record: dict) -> str:
    """Which record of a memory reply this is, for a journal line: the first, or part n of m of a bundle."""
    data = record.get("data")
    part = data.get("part") if isinstance(data, dict) else None
    if isinstance(part, dict):
        return f"part {js.string(part.get('part'))} of {js.string(part.get('parts'))} of {js.slice(js.string(part.get('slug')), 60)}"
    return "the first record"


_TRANSIENT = ("the child ended", "the child does not drain", "the child's input is closed", "no answer from the child")
_OFF = "the InterWeave channel is off"


def _transient(why: str) -> bool:
    """A failure a later child may not share. An allow-list: an `off` channel, a refused line, a roster miss or a refused
    loopback fails at once, so fabric-ctl's `sent-all` is never held for a budget by a failure no wait changes. "The channel is
    <state>" is every state but `off` (Child.send names `ok` too, in the supervisor's window after the process ended and before
    it says `restarting`), and "input is closed" is the pipe of a child that just ended. The daemon's own refusal is retried only
    as Overloaded, which the human client prints as `busy` (ADR-064's 2026-12-14 harvest): the one the receiver's rate bounds clear."""
    if why.startswith("the daemon refused it:"):
        return "busy" in why.lower() or "overloaded" in why.lower()
    if why.startswith("the InterWeave channel is "):
        return not why.startswith(_OFF)
    return why.startswith(_TRANSIENT)


# ── fabric-ctl's socket ──────────────────────────────────────────────

def _peer_uid(conn: socket.socket) -> int:
    creds = conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    return struct.unpack("3i", creds)[1]


class Server:
    """The operator's agentd end of fabric-ctl's sends. One connection is one request: a line
    {"v":1,"op":"send","to":[addresses],"record":{request},"wait_s":N}; the answer is a line {"event":"sent",
    "to":a,"ok":b,"why":s} per target, {"event":"sent-all"}, then {"event":"reply","carrier":"interweave",
    "from":sender,"record":{...}} for each verified reply to that request until `wait_s` (then {"event":"end"}
    and the close) or until the client closes. The socket is the account's own, mode 0600, in a 0700 directory, and a peer of another uid is
    closed unread; nothing here signs or decides: the record is the operator's, signed as fabric-ctl built it.

    `hold` is agentd's way to keep its restart back while a session is open: called when a request is accepted,
    it returns the release. A fleet `upgrade fabric` moves the operator's own agentd's code while the same command
    is still collecting the other accounts' replies; the restart closes this socket, and every reply after it
    would be lost on InterWeave alone (j146). The hold ends when the session does, or after HOLD_MAX_S from the
    hold; it returns None when it held nothing (a restart was already asked for)."""

    def __init__(self, path: str, carrier: Carrier, me: str, log: Callable[[str], None] = say,
                 hold: Callable[[], Callable[[], None] | None] | None = None,
                 refused_ops: frozenset[str] = RELAY_ONLY_OPS, ready: threading.Event | None = None) -> None:
        self.path, self.carrier, self.me, self._log = path, carrier, me, log
        # Set by the caller once the InterWeave leg is ready (or its wait is spent). The socket is bound before that, because a
        # refused connect is a failure the ask cannot tell from "no agentd" and no caller retries it (j202); an ask that arrives
        # earlier is held here, inside its own wait. None: a leg that is always ready (the tests' own nodes).
        self._ready = ready
        # Defaults to the larger set: a Server built without the Carrier's own choice refuses more, never less.
        self._refused_ops = refused_ops
        self._hold = hold
        self._sock: socket.socket | None = None
        self._stop = threading.Event()

    def start(self) -> None:
        directory = os.path.dirname(self.path)
        os.makedirs(directory, mode=0o700, exist_ok=True)
        os.chmod(directory, 0o700)
        if len(os.fsencode(self.path)) >= 104:
            raise OSError(f"{self.path} is too long for a socket path")
        with contextlib.suppress(FileNotFoundError):
            probe = socket.socket(socket.AF_UNIX)
            try:
                probe.settimeout(1)
                probe.connect(self.path)
            except OSError:
                os.unlink(self.path)   # nobody answers there: a stale socket of a dead daemon
            else:
                raise OSError(f"{self.path} is held by a running agentd")
            finally:
                probe.close()
        s = socket.socket(socket.AF_UNIX)
        # No os.umask() around the bind (j202): the umask is the whole process's, and the socket is now bound while the child is
        # being spawned, so a child started in that window inherited 0o177 and made its own directories without the x bit. The
        # directory above is 0700 and nobody else can reach the path before the chmod below.
        s.bind(self.path)
        os.chmod(self.path, 0o600)
        s.listen(8)
        self._sock = s
        self._accept_thread = threading.Thread(target=self._accept, name="control-carrier-socket", daemon=True)
        self._accept_thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._sock is not None:
            # close() alone does not wake an accept() already blocked in the kernel on this socket; the accept thread would
            # outlive the server and could take a connection meant for a later socket that reuses the descriptor number.
            try:
                with contextlib.suppress(OSError):
                    self._sock.shutdown(socket.SHUT_RDWR)
                # Joined before the close: a thread between reading the descriptor number and entering accept() would otherwise
                # accept on a socket that took the number after the close.
                thread = getattr(self, "_accept_thread", None)
                if thread is not None and thread is not threading.current_thread():
                    thread.join(timeout=5)
                if thread is None or not thread.is_alive():
                    with contextlib.suppress(OSError):
                        self._sock.close()
                else:
                    self._log(f"the accept thread did not end for {self.path}; its socket is left open")
            finally:
                with contextlib.suppress(OSError):
                    os.unlink(self.path)
            return
        with contextlib.suppress(OSError):
            os.unlink(self.path)

    def _accept(self) -> None:
        assert self._sock is not None
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(conn,), name="control-carrier-ctl", daemon=True).start()

    def _serve(self, conn: socket.socket) -> None:
        with contextlib.closing(conn):
            try:
                if _peer_uid(conn) != os.getuid():
                    self._log("closed a connection from another user")
                    return
                request = self._read_request(conn)
            except (OSError, Refused) as e:
                self._log(f"ctl request refused: {e}")
                with contextlib.suppress(OSError):
                    conn.sendall((js.stringify({"event": "refused", "why": str(e)}) + "\n").encode())
                return
            self._run(conn, request)

    def _read_request(self, conn: socket.socket) -> dict:
        conn.settimeout(5)
        buf = b""
        while b"\n" not in buf:
            chunk = conn.recv(65536)
            if not chunk:
                raise Refused("closed before a request")
            buf += chunk
            if len(buf) > MAX_SOCKET_LINE:
                raise Refused("request line too long")
        try:
            req = js.json_parse(buf.split(b"\n", 1)[0].decode("utf-8", "replace"))
        except ValueError as e:
            raise Refused("not JSON") from e
        if not isinstance(req, dict) or req.get("op") != "send" or not isinstance(req.get("record"), dict):
            raise Refused("not a send")
        to = req.get("to")
        if not isinstance(to, list) or not all(isinstance(a, str) for a in to):
            raise Refused("`to` is a list of addresses")
        wait = req.get("wait_s")
        if isinstance(wait, bool) or not isinstance(wait, (int, float)) or not 0 < wait <= MAX_WAIT_S:
            raise Refused("`wait_s` is a number of seconds")
        rec = req["record"]
        if rec.get("kind") != "request" or not isinstance(rec.get("id"), str) or not rec["id"]:
            raise Refused("the record is not a request with an id")
        if isinstance(rec.get("op"), str) and rec["op"] in self._refused_ops:
            raise Refused(f"{rec['op']} {_refusal_why(self._refused_ops)}")
        return req

    def _run(self, conn: socket.socket, req: dict) -> None:
        rec, rid, lock = req["record"], req["record"]["id"], threading.Lock()
        opened = time.monotonic()
        # None while the session is up; "ended" once this thread has finished with it (its socket is closed next, and
        # a write on it would be EBADF, which is no sign of a ctl that is not reading); "dropped" once a line said so.
        state: list[str | None] = [None]

        def age() -> str:
            return f"{time.monotonic() - opened:.1f}s after it opened"

        def put(obj: dict) -> None:
            # Called on the inbox thread: a fabric-ctl that stopped reading must not stop every other message, so a
            # write that cannot finish in SOCKET_SEND_S drops this connection and its waiter instead.
            with lock:
                if state[0] == "dropped":
                    return   # one line per session: the first failure says which event and when
                if state[0] == "ended":
                    state[0] = "dropped"
                    self._log(f"fabric-ctl's session for {short_id(rid)} had ended: a {obj.get('event')} that came after it is dropped, {age()}")
                    return
                try:
                    conn.sendall((js.stringify(obj) + "\n").encode("utf-8"))
                except OSError as e:
                    # A closed peer is fabric-ctl having ended; only a write that timed out is a ctl that is still
                    # there and not reading. Whether a closed ctl had its rows is not known from here (j144).
                    state[0] = "dropped"
                    if isinstance(e, (BrokenPipeError, ConnectionResetError)):
                        self._log(f"fabric-ctl's session for {short_id(rid)} had ended ({e.strerror}): a {obj.get('event')} dropped, {age()}")
                    else:
                        self._log(f"fabric-ctl's connection for {short_id(rid)} is not reading ({e}): a {obj.get('event')} dropped, {age()}")
                    self.carrier.unwatch(rid)
                    with contextlib.suppress(OSError):
                        conn.shutdown(socket.SHUT_RDWR)

        if rec.get("from") != self.me:
            put({"event": "refused", "why": f"the record is from {js.string(rec.get('from'))}, this agentd is {self.me}'s"})
            return
        self.carrier.watch(rid, lambda record, sender: put({"event": "reply", "carrier": VIA, "from": sender, "record": record}))
        release: Callable[[], None] | None = None
        timer: threading.Timer | None = None
        try:
            # Inside the try: a hold taken and then a failed timer start must still be released by the finally.
            release = self._hold() if self._hold is not None else None
            if release is None:
                if self._hold is not None:
                    self._log(f"fabric-ctl's session for {short_id(rid)} opened with a restart pending: it holds nothing, the daemon leaves under it")
            else:
                held = release
                # A timer, not a check in the read loop below: a silent child makes send_to take its whole budget, and
                # the cap counts from the hold. release() is idempotent, so the timer and the finally never both act.
                def cap() -> None:
                    self._log(f"fabric-ctl's session for {short_id(rid)} has held the restart for {HOLD_MAX_S:.0f}s: released")
                    held()
                timer = threading.Timer(HOLD_MAX_S, cap)
                timer.daemon = True
                timer.start()
            wait_s = float(req["wait_s"])
            # A request's send never outlives its own ttl_s (rule 18): the budget of the sends is the smaller.
            ttl = rec.get("ttl_s")
            budget = min(wait_s, float(ttl)) if isinstance(ttl, (int, float)) and not isinstance(ttl, bool) and ttl > 0 else wait_s
            targets = list(dict.fromkeys(req["to"]))
            if self._ready is not None:
                held_from = time.monotonic()
                while not self._ready.is_set() and not self._stop.is_set() and time.monotonic() - held_from < budget:
                    self._ready.wait(min(0.2, budget - (time.monotonic() - held_from)))
                if not self._ready.is_set():
                    # Unsent for certain: the budget went on the wait, so nothing was handed to the child and the relay carries it.
                    why = f"{NOT_READY} within the ask's {budget:g} s"
                    for address in targets:
                        put({"event": "sent", "to": address, "ok": False, "why": why})
                    put({"event": "sent-all"})
                    put({"event": "end"})
                    return
                # Only the send budget loses the held time: the reply window stays the ask's whole wait_s, which fabric-ctl's own
                # --timeout counts from after the hand-off (a window cut by the hold dropped late replies as no-waiter).
                budget -= time.monotonic() - held_from
            for address, (ok, why) in self.carrier.send_to(targets, rec, budget, retry=True).items():
                put({"event": "sent", "to": address, "ok": ok, "why": why})
            put({"event": "sent-all"})
            end = time.monotonic() + wait_s
            conn.settimeout(SOCKET_SEND_S)   # bounds put(); the loop below reads only what select says is there
            gone = False
            while not self._stop.is_set() and (left := end - time.monotonic()) > 0:
                try:
                    readable, _, _ = select.select([conn], [], [], min(left, 0.5))
                    if readable and not conn.recv(4096):
                        gone = True   # fabric-ctl is done
                        break
                except (OSError, ValueError):
                    gone = True       # the connection was reset or dropped by put()
                    break
            if not gone and not self._stop.is_set():
                # This window starts when sent-all is written; fabric-ctl's --timeout starts (t0) only after its hand-off
                # has read sent-all, so this window can close first: said, so a close at its end is not read as an agentd
                # that went away (j249).
                put({"event": "end"})
        finally:
            if timer is not None:
                timer.cancel()
            self.carrier.unwatch(rid)
            with lock:
                if state[0] is None:
                    state[0] = "ended"
            if release is not None:
                release()


class SessionRefused(RuntimeError):
    """The agentd read the request and refused it: it sent nothing."""


class Session:
    """fabric-ctl's end: connect, hand over the request, read the sends' outcomes, then take replies as they
    come. Any failure to reach the operator's agentd is a RuntimeError the caller says in one line; the relay
    has the request already, so it is "relay only", never a failed command."""

    def __init__(self, path: str, record: dict, to: list[str], wait_s: float, *, connect_s: float = 5.0) -> None:
        self._buf = b""
        self.sent: dict[str, tuple[bool, str]] = {}
        self.ended = False   # agentd said its window is over: the close that follows is expected, no replies come after it
        self._conn = socket.socket(socket.AF_UNIX)
        try:
            self._conn.settimeout(connect_s)
            self._conn.connect(path)
            self._conn.sendall((js.stringify({"v": 1, "op": "send", "to": to, "record": record, "wait_s": wait_s}) + "\n").encode("utf-8"))
        except OSError as e:
            self._conn.close()
            raise RuntimeError(f"the operator's agentd does not answer on {path} ({e})") from e

    def _lines(self, timeout_s: float) -> list[dict]:
        """Whole lines available within the time; [] on none. A closed connection is a RuntimeError."""
        out: list[dict] = []
        end = time.monotonic() + timeout_s
        while True:
            while b"\n" in self._buf:
                raw, self._buf = self._buf.split(b"\n", 1)
                try:
                    ev = js.json_parse(raw.decode("utf-8", "replace"))
                except ValueError:
                    continue
                if isinstance(ev, dict):
                    if ev.get("event") == "end":
                        self.ended = True
                    out.append(ev)
            if out or self.ended:
                return out
            readable, _, _ = select.select([self._conn], [], [], max(0.0, end - time.monotonic()))
            if not readable:
                return out
            try:
                chunk = self._conn.recv(262144)
            except OSError as e:   # a daemon killed with the request unread resets the socket: the same fact as a close
                raise RuntimeError(f"the operator's agentd dropped the connection ({e.strerror})") from e
            if not chunk:
                raise RuntimeError("the operator's agentd closed the connection")
            self._buf += chunk

    def wait_sent(self, timeout_s: float) -> list[dict]:
        """Read until `sent-all` (or `refused`), returning any reply that came with them."""
        replies: list[dict] = []
        end = time.monotonic() + timeout_s
        while time.monotonic() < end:
            done = False
            for ev in self._lines(end - time.monotonic()):
                if ev.get("event") == "sent" and isinstance(ev.get("to"), str):
                    self.sent[ev["to"]] = (ev.get("ok") is True, js.string(ev.get("why")))
                elif ev.get("event") == "sent-all":
                    # Not a return: _lines has already taken every whole line of the chunk off the buffer, and this
                    # account's own reply (answered in-process, j245) can sit in the same chunk behind `sent-all`.
                    done = True
                elif ev.get("event") == "refused":
                    raise SessionRefused(f"the operator's agentd refused the sends: {js.string(ev.get('why'))}")
                elif ev.get("event") == "reply":
                    replies.append(ev)
            if done:
                return replies
        raise RuntimeError("the operator's agentd did not finish the sends in time")

    def poll(self, timeout_s: float) -> list[dict]:
        return [ev for ev in self._lines(timeout_s) if ev.get("event") == "reply"]

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._conn.close()


_NEVER_SENT = (OUT_OF_TIME, NOT_READY, "this account", "no roster row", "the InterWeave channel is", "the child's input is closed", "the child does not drain")


def never_sent(why: str) -> bool:
    """Whether a send's failure reason says it certainly never reached the child; any other (a settle that timed out wrote
    its line) leaves it unknown."""
    return why.startswith(_NEVER_SENT)


class Down(Exception):
    """Neither carrier took a request: the relay's failure and why the other carrier was not there to carry it.
    It keeps what the relay's own error said about the post (`status`, `connection_refused`, `sent`), so a caller
    that classifies a failed post — certainly nothing left, or unknown — classifies it as before; when the socket
    may have been handed the request, `handed` is true and those are cleared, because then nothing is certain."""

    worded = True   # its message already says both failures; a caller does not re-word it from the relay's alone

    def __init__(self, message: str, relay_error: BaseException | None = None, handed: bool = False, unsent: bool = False) -> None:
        # `unsent`: no relay was asked and the socket was not handed the request, so nothing can have left (the carrier alone).
        super().__init__(message)
        self.status = None if handed else getattr(relay_error, "status", None)
        self.connection_refused = False if handed else (unsent or getattr(relay_error, "connection_refused", False))
        self.timed_out = getattr(relay_error, "timed_out", False)
        if getattr(relay_error, "sent", False) is True:
            self.sent = True


class LegFailed(RuntimeError):
    """The InterWeave leg of a request could not be had; `handed` says whether the request may have left anyway."""

    def __init__(self, message: str, handed: bool = False) -> None:
        super().__init__(message)
        self.handed = handed


class Leg:
    """The InterWeave half of one request this process asks of its account's own agentd (the 0600 socket above):
    the presence check and the job queue's holder, which a relay that is down must not stop (ADR-029 rule 18).
    The relay post stays the record and goes first; this is the second way the same request travels, and a
    reply on either answers it. What comes back is the roster-authenticated sender with the record, so a reply
    is attributed to the PeerId's address, never to the `from` it claims."""

    def __init__(self, session: Session, rid: str, early: list[dict] | None = None) -> None:
        # `early`: replies that came with the sends' outcomes, before anyone polled.
        self._session, self._rid, self.lost, self._early = session, rid, False, list(early or [])

    @classmethod
    def open(cls, record: dict, to: list[str], wait_s: float, *, env: dict[str, str] | None = None) -> "Leg":
        path = socket_path(env)
        if path is None:
            raise LegFailed("XDG_RUNTIME_DIR is not set, so there is no socket to this account's agentd")
        session = None
        try:
            session = Session(path, record, to, wait_s)
            early = session.wait_sent(wait_s + WRITE_WAIT_S + 2)
        except RuntimeError as e:
            # A session that was made had the request handed to it: whether it left is unknown. One that was not
            # made (the socket absent, refused) sent nothing.
            if session is not None:
                session.close()
            # Session's words are fabric-ctl's, run by the operator; here it is this account's own agentd.
            raise LegFailed(str(e).replace("the operator's agentd", "this account's agentd"),
                            handed=session is not None and not isinstance(e, SessionRefused)) from e
        lost = sorted(a for a, (ok, _why) in session.sent.items() if not ok)
        if len(lost) == len(session.sent):
            session.close()
            # Only a send that never reached the child is certainly unsent; a settle that timed out wrote its line,
            # and the child may still deliver it.
            certain = all(never_sent(session.sent[a][1]) for a in lost)
            raise LegFailed(f"not sent to {', '.join(f'{a} ({session.sent[a][1]})' for a in lost)}", handed=not certain)
        return cls(session, record["id"], early)

    @property
    def failed_sends(self) -> dict[str, str]:
        """{address: why} of the addresses the request did not reach: Leg.open raises only when none was reached, so a caller
        that waits for every address would otherwise wait out its whole window for one it never asked."""
        return {a: why for a, (ok, why) in self._session.sent.items() if not ok}

    def replies(self, timeout_s: float) -> list[tuple[str, dict]]:
        """(sender, record) for each reply to this request that arrived within the time. A connection that
        closed ends the leg (`lost`): nothing more will come by it."""
        events, self._early = self._early, []
        if not events and not self.lost:
            try:
                events = self._session.poll(timeout_s)
            except RuntimeError:
                self.lost = True
        return [(ev["from"], ev["record"]) for ev in events
                if isinstance(ev.get("from"), str) and isinstance(ev.get("record"), dict) and ev["record"].get("in_reply_to") == self._rid]

    def close(self) -> None:
        self._session.close()


# ── agentd's side ────────────────────────────────────────────────────

def child_env(env: dict[str, str] | None = None) -> dict[str, str]:
    """Only what interweave-human reads to find the profile and its daemon: never the session's tokens or proxy."""
    env = os.environ if env is None else env
    keep = ("PATH", "HOME", "LANG", "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME")
    return {k: env[k] for k in keep if k in env}


def program_path(env: dict[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    return os.path.join(env.get("HOME") or os.path.expanduser("~"), ".local", "bin", PROGRAM_NAME)


def release_path(env: dict[str, str] | None = None) -> str:
    """The pin of the checkout agentd runs from (read afresh at each spawn, so an upgrade's new pin counts)."""
    env = os.environ if env is None else env
    from gzcoord import paths
    return env.get("GZCOORD_CARRIER_RELEASE") or os.path.join(paths.CHECKOUT, "runtime", "interweave", "release.json")


def program_check(env: dict[str, str] | None = None) -> Callable[[], str | None]:
    """Child's `check`: the installed interweave-human must be the current release's, read at each call."""
    return lambda: pin.verify_program(program_path(env), release_path(env), PROGRAM_NAME)


class Running:
    """What agentd holds while it carries on InterWeave: the router, fabric-ctl's socket, and the way out."""

    def __init__(self, carrier: Carrier, server: Server | None, ready: threading.Event | None = None) -> None:
        self.carrier, self.server = carrier, server
        self.ready = ready or threading.Event()

    def reply(self, request: dict, reply: dict) -> None:
        self.carrier.reply(request, reply)

    def reply_in_order(self, request: dict, records: list[dict], bound_s: float | None) -> None:
        self.carrier.reply_in_order(request, records, bound_s)

    def begin(self) -> None:
        self.carrier.begin_inbox()
        # Held asks are released only now: the caller holds this Running (agentd stores it before begin), so the reply to a held own-account ask finds its second carrier.
        self.ready.set()

    def stop(self) -> None:
        if self.server is not None:
            self.server.stop()
        self.carrier.stop()


def default_directory(host: str, placed: Callable[[], set[str]], log: Callable[[str], None] = say) -> Directory:
    from gzcoord.carrier import main as carrier_main

    verified: list[roster_mod.Roster] = []

    def rows() -> list[dict]:
        ros, good = carrier_main.verified_roster()
        verified[:] = [ros]
        return good

    def stamp() -> tuple:
        out = []
        for path in (carrier_main.roster_path(), carrier_main.hosts_registry_path()):
            try:
                st = os.stat(path)
                out.append((st.st_mtime_ns, st.st_size))
            except OSError:
                out.append(None)
        return tuple(out)
    return Directory(rows, host, placed, stamp, log, lambda: verified[0] if verified else None)


def start_for_agentd(*, me: str, on_request: Callable[[dict, str], None], placed: Callable[[], set[str]],
                     env: dict[str, str] | None = None, log: Callable[[str], None] = say,
                     directory: Directory | None = None, argv: list[str] | None = None,
                     hold: Callable[[], Callable[[], None] | None] | None = None, relay_off: bool = False,
                     ready_wait_s: float = 0.0, begin: bool = True,
                     on_started: Callable[[Callable[[], None]], None] | None = None) -> Running:
    """Start the child, the router and fabric-ctl's socket. Nothing here can stop agentd answering on the relay:
    a program that is not installed, a roster that does not verify and a socket that cannot be bound are each
    said and the account is on the relay alone until they are mended. With `relay_off` (control_carrier names the
    second carrier alone) there is no relay to fall back to: fabric-ctl cannot send, and what the child does without the socket is its own.

    The leg is READY before this returns, within `ready_wait_s` (j163): the roster is verified (the child starts meanwhile) and the child
    has its session, and only then is the caller free to take requests. fabric-ctl's socket is bound at once and an ask that arrives meanwhile is held by the Server until then, within its own wait (j202: a refused connect after a restart was a 15 s failure with no retry anywhere). Before, agentd answered requests
    within a second of its restart while the first send still verified the roster inside its own 10 s budget: after every `upgrade fabric`,
    the InterWeave replies of its first minute came late (5-91 s) or never, and a fabric-ctl that connected meanwhile lost its session.
    A leg not ready in time is said and the relay carries; the supervisor and the socket go on regardless. With `begin` False the
    messages the child has read wait in the inbox until `Running.begin()`: agentd must hold its Running before a request is handled,
    or the reply to a request that came by InterWeave has no second carrier to go by."""
    env = os.environ if env is None else env
    from control.upgrade import state_dir
    host = me.partition("/")[0]
    carrier = Carrier(directory=directory or default_directory(host, placed, log),
                      child=Child(argv or [program_path(env), *LISTEN_ARGS], child_env(env), lambda ev: None, log=log,
                                  # An injected argv is a test's fake program, which no release pins.
                                  check=program_check(env) if argv is None else None),
                      me=me, on_request=on_request, arrivals=ArrivalLog(os.path.join(state_dir(), "control-arrivals.jsonl"), "agentd", log=log), log=log,
                      relay_off=relay_off)
    carrier.start(begin)
    if on_started is not None:
        # The child holds the profile's lease: whoever leaves during the wait below must still stop it.
        on_started(carrier.stop)
    server: Server | None = None
    path = socket_path(env)
    ready = threading.Event()
    if path is None:
        log("XDG_RUNTIME_DIR is not set: fabric-ctl has no socket to hand its sends to, and "
            + ("fabric-ctl cannot send to this account's agentd" if relay_off else "sends by the relay alone"))
    else:
        # Bound before the leg is ready (j202): a fabric-ctl that connects in the window is held by the Server until `ready`, inside its own wait.
        server = Server(path, carrier, me, log, hold, carrier.refused_ops, ready)
        try:
            server.start()
        except OSError as e:
            log(f"fabric-ctl's socket cannot be served ({e}); " + ("fabric-ctl cannot send to this account's agentd" if relay_off else "fabric-ctl sends by the relay alone"))
            server = None
    try:
        if ready_wait_s > 0:
            t0 = time.monotonic()
            checked: list[float] = []
            # On a thread so the bound holds: the check runs git and gpg, each with a timeout of its own, and a slow one must not hold the relay loop past it.
            warm = threading.Thread(target=lambda: checked.append(carrier.directory.warm()), name="control-carrier-roster", daemon=True)
            warm.start()
            warm.join(ready_wait_s)
            state = carrier.wait_ready(ready_wait_s - (time.monotonic() - t0))
            roster = f"roster verified in {checked[0]:.1f} s" if checked else "roster not verified"
            log(f"InterWeave leg: {roster}, child {state} after {time.monotonic() - t0:.1f} s"
                + ("" if checked and state != "restarting" else f"; not ready in {ready_wait_s:g} s, the relay carries until it is"))
    finally:
        if begin:
            ready.set()   # with begin False, Running.begin() releases the held asks once the caller holds the Running
    return Running(carrier, server, ready)


# ── fabric-ctl's merge of the two carriers' copies ───────────────────

class Merge:
    """The copies of each reply and each reply part that arrived by each carrier, and the one that counts: the
    InterWeave copy wherever both arrive (its sender is authenticated by PeerId; the relay's `from` is a claim,
    ADR-033 §6), the relay's otherwise. A relay copy that differs from the InterWeave one is flagged, never shown
    as the account's answer. A copy is compared as it arrived, before fabric-ctl adds its own fields."""

    def __init__(self) -> None:
        self._replies: dict[str, dict[str, tuple[dict, str]]] = {}
        self._parts: dict[tuple[str, str], dict[str, tuple[Any, str]]] = {}

    @staticmethod
    def _pick(copies: dict[str, tuple]) -> tuple:
        return copies["interweave"] if "interweave" in copies else copies["relay"]

    def add_reply(self, carrier: str, sender: str, record: dict) -> dict:
        """Keep the first copy per carrier; returns the record that counts now."""
        self._replies.setdefault(sender, {}).setdefault(carrier, (record, js.stringify(record)))
        return self._pick(self._replies[sender])[0]

    def add_part(self, carrier: str, sender: str, key: str, part: Any) -> Any:
        self._parts.setdefault((sender, key), {}).setdefault(carrier, (part, js.stringify(part)))
        return self._pick(self._parts[(sender, key)])[0]

    def has_reply(self, sender: str) -> bool:
        return sender in self._replies

    def carriers_of(self, sender: str) -> set[str]:
        return set(self._replies.get(sender, {}))

    def verdict(self, sender: str) -> dict:
        """The row's carrier fields for an account that answered: which copy counts, whether the relay's agreed."""
        copies = self._replies.get(sender, {})
        pieces = [c for (s, _k), c in self._parts.items() if s == sender]
        if "interweave" not in copies:
            return {"carrier": "relay only"}
        relay_copy = "missing" if "relay" not in copies else (
            "same" if copies["relay"][1] == copies["interweave"][1] else "differs")
        for c in pieces:
            if "relay" in c and "interweave" in c and c["relay"][1] != c["interweave"][1]:
                relay_copy = "differs"
        out = {"carrier": VIA, "relay_copy": relay_copy}
        if relay_copy == "differs":
            out["relay_differs"] = True
        return out

    def waiting_for_other(self, senders: Iterable[str], interweave_expected: set[str]) -> bool:
        """An answered account still has a copy to come: its InterWeave copy (the send went out) or its relay copy."""
        for s in senders:
            have = self.carriers_of(s)
            if (s in interweave_expected and "interweave" not in have) or "relay" not in have:
                return True
        return False
