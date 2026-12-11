#!/usr/bin/env python3
"""runtime/claude-code/hooks/watch-on-stop.py — a session that is about to
go idle without a GZCoord inbox watch is sent back once to arm it.

Messages wake a session only through its watch (`gzcoord-inbox
--until-delivery`, a background shell the session runs itself, gzcoord-receive
§1). Two ways it went missing, both seen on 2026-10-11: a restarted session
ended its first turn without starting one, and the harness reaped an idle
session's background shells under memory pressure. session-start.py says
"arm it" only at the start; this is the same decision at the moment the
session would fall silent. Registered at user scope on Stop
(runtime/claude-code/user-settings.py).

A watch is "of this session" when a process whose command line is
gzcoord-inbox with --until-delivery, --follow or --wait (inbox-watch.py) descends from the session's
harness: session_proc's nearest session above this hook (the one rule,
tools/fabric/session_proc.py). The process table is read from /proc and passed in as `procs`, so a
test supplies its own.

A watch outside the session's tree counts too when it holds gzcoord-inbox's
one-watch lock ($XDG_RUNTIME_DIR/agent-fabric/gzcoord-inbox-*.lock, whose
first line is the holder's pid): gzcoord-inbox runs one watch per login and
refuses a second, so asking this session for one would only loop. A lock
naming a pid that is gone, or that is no watch, counts for nothing. The
lock directory is passed in as `run_dir`, so a test supplies its own.

A watch that gave up on an unreachable relay (the relay-era exit 5, after 15 minutes;
a carrier primary retries to its deadline and never gives up, j266)
left the time beside its lock (gzcoord-inbox-*.relay-down, watchlock.py). That
marker was written by the relay-era watch and is no longer written; one an older
watch left is still read, as follows.
While that is younger than RELAY_DOWN_S the hook probes the relay once
(relay_answers, j638): a relay that answers at all, an error status included,
no longer justifies the silence and the hook goes on to ask; one that does not
answer within RELAY_PROBE_S wall-clock seconds, DNS and every address
included, leaves the hook passing (j626, the 2026-11-05 relay-down drill). A
session that runs the watch again on the turn the exit wakes it (ADR-022 rule 2)
has a watch by its Stop and passes before the marker is read; so the marker
only keeps the hook from reminding a session that did not, for up to
RELAY_DOWN_S while the relay is silent; watch-nudge.py reads the same marker with
no probe. Dropping both checks is j1122. The
hook never removes the marker: the next fetch the relay answers does; one that
outlives RELAY_DOWN_S is asked again without a probe. Where the account's transport mode makes the carrier the primary (carrier-record, carrier-only:
the relay is then a mirror whose silence ends no watch) the marker means the carrier, and the one probe is the
carrier's own socket, asked its `status` (carrier_answers): an answer lifts the silence, none leaves it, a socket
that is not there is none. A mode that cannot be read is the relay's probe, as before the modes existed. A session that was asked
less than WINDOW_S ago passes before any probe is made.

It passes, printing nothing, when: stop_hook_active; no harness ancestor; the
session has no fabric binding holding a role (config.watch_can_run: only a
fabric-launched login is reminded), or the context has no agent or project; or it blocked
this session less than WINDOW_S ago. The last guard is the loop breaker: a
session that just started the watch, or could not, is not asked again. Any
internal error passes: a guard never stands in a session's way.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

FABRIC_ROOT = os.environ.get("AGENT_FABRIC_ROOT") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))
WINDOW_S = 300
STATE_FILE = "watch-on-stop.json"
KEEP_S = 86400
RELAY_DOWN_S = 3600
RELAY_PROBE_S = 2
COMMAND = "gzcoord-inbox --until-delivery"
REASON = ("No GZCoord inbox watch is running for this session, so no message can wake it. Before you finish, start it "
          "in the background: Bash(command: '" + COMMAND + "', run_in_background: true, timeout: 7200000, "
          "description: 'gzcoord inbox wait'), then end your turn. Never a Monitor, never a second watch.")
# On 2026-10-23 the harness stopped 18 sessions' watches under memory pressure
# saying to restart them "only when asked"; two read REASON as not asking and
# stayed deaf about 10 h (j366). So the reason says it is the ask, and what
# memory the host has now, so a session can see the pressure has passed.
ASKED = (" This is the ask: re-arming the watch is the standing rule, also after the harness stopped it under memory "
         "pressure and said to restart only when asked.")


def mem_line(meminfo: str = "/proc/meminfo") -> str:
    """" Memory available now: A of T GiB." from /proc/meminfo, or "" when it cannot be read."""
    try:
        vals = {}
        with open(meminfo, encoding="ascii") as fh:
            for line in fh:
                key, _, rest = line.partition(":")
                if key in ("MemTotal", "MemAvailable"):
                    vals[key] = int(rest.split()[0]) / 1048576
        return f" Memory available now: {vals['MemAvailable']:.1f} of {vals['MemTotal']:.1f} GiB."
    except (OSError, ValueError, KeyError, IndexError):
        return ""


def read_procs(proc: str = "/proc") -> dict[int, tuple[int, str, tuple[str, ...]]]:
    """pid -> (ppid, comm, argv) for every process /proc shows."""
    out: dict[int, tuple[int, str, tuple[str, ...]]] = {}
    for d in os.listdir(proc):
        if not d.isdigit():
            continue
        try:
            with open(f"{proc}/{d}/stat", encoding="utf-8", errors="replace") as fh:
                raw = fh.read()
            with open(f"{proc}/{d}/cmdline", "rb") as fh:
                # argv stays split on its NULs: joined by spaces, an argument holding one is told from two no more
                cmd = tuple(a.decode("utf-8", "replace") for a in fh.read().split(b"\0") if a)
        except OSError:
            continue
        out[int(d)] = (int(raw[raw.rindex(")") + 2:].split()[1]), raw[raw.index("(") + 1:raw.rindex(")")], cmd)
    return out


def session_proc():
    """tools/fabric/session_proc.py, loaded by path: the one rule for which process is a session (j836)."""
    spec = importlib.util.spec_from_file_location("fabric_session_proc", os.path.join(FABRIC_ROOT, "tools", "fabric", "session_proc.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def harness_pid(procs: dict, pid: int) -> int | None:
    # read_procs keeps argv as a tuple; a table built by hand (the tests' stubs) may still hold a printed command line.
    table = {p: (e[0], e[1], e[2].split() if isinstance(e[2], str) else list(e[2])) for p, e in procs.items()}
    return session_proc().nearest_session_in(table, pid)


_inbox_watch = None


def is_watch(cmd) -> bool:
    # One predicate with session-start.py, loaded by path (inbox-watch.py), and loaded once: has_watch asks
    # it of every process (about 1,500 on a busy host), and a load each cost ~0.35 s of the PostToolUse nudge's read.
    global _inbox_watch
    if _inbox_watch is None:
        spec = importlib.util.spec_from_file_location(
            "fabric_inbox_watch", os.path.join(os.path.dirname(os.path.abspath(__file__)), "inbox-watch.py"))
        _inbox_watch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_inbox_watch)
    return _inbox_watch.is_watch(cmd)


def has_watch(procs: dict, session: int, run_dir: str | None = None) -> bool:
    for pid, (_, _, cmd) in procs.items():
        if not is_watch(cmd):
            continue
        a = pid
        for _ in range(64):
            a = procs.get(a, (0, "", ""))[0]
            if a == session:
                return True
            if a <= 1:
                break
    return lock_holder_is_watch(procs, run_dir)


def lock_holder_is_watch(procs: dict, run_dir: str | None = None) -> bool:
    """gzcoord-inbox lets one watch run per login and names its pid in a lock file
    ($XDG_RUNTIME_DIR/agent-fabric/gzcoord-inbox-*.lock). A live watch named there is this
    login's watch even when another session or a hand start owns it: asking for a second
    would only be refused ("do not run it again") and loop."""
    run_dir = run_dir or os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    for path in glob.glob(os.path.join(run_dir, "agent-fabric", "gzcoord-inbox-*.lock")):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                first = fh.read(64).split()
            pid = int(first[0]) if first else 0
        except (OSError, ValueError):
            continue
        entry = procs.get(pid)
        if entry and is_watch(entry[2]):
            return True
    return False


def relay_down(now: float, run_dir: str | None = None) -> bool:
    """A watch of this login gave up on the relay less than RELAY_DOWN_S ago. A marker that cannot be read, or
    whose time is in the future, is no marker: the hook then asks as it always did, the safe side."""
    run_dir = run_dir or os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    for path in glob.glob(os.path.join(run_dir, "agent-fabric", "gzcoord-inbox-*.relay-down")):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                if 0 <= now - float(fh.read(64).strip()) < RELAY_DOWN_S:
                    return True
        except (OSError, ValueError):
            continue
    return False


def relay_answers(url: str | None) -> bool:
    """One request to the relay; True for any HTTP response, an error status included. The relay's own
    address is called directly: a proxy answering for it would say nothing about the relay. urlopen's timeout
    is per socket operation, so DNS, each address tried and a status line dripped byte by byte add up; the
    wall clock is bounded here instead, by a daemon thread joined for RELAY_PROBE_S. No answer in time is
    "did not answer", and the thread is left to die with the hook."""
    if not url or urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        return False
    answered: list[bool] = []

    def probe() -> None:
        try:
            urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=RELAY_PROBE_S).close()
            answered.append(True)
        except urllib.error.HTTPError:
            answered.append(True)
        except Exception:  # noqa: BLE001 - refused, timed out, DNS, TLS, a bad URL: the relay did not answer
            pass

    t = threading.Thread(target=probe, daemon=True)
    t.start()
    t.join(RELAY_PROBE_S)
    return bool(answered)


def carrier_answers(run_dir: str | None = None) -> bool:
    """One `status` request to the carrier's adapter socket ($XDG_RUNTIME_DIR/agent-fabric/gzcoord-carrier.sock,
    CARRIER-CONTRACT.md §6), bounded by RELAY_PROBE_S wall-clock seconds like the relay's probe; True for an
    `ok` answer. No socket, a refusal, a reply that is not JSON and no answer in time are all "did not answer"."""
    run_dir = run_dir or os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    path = os.path.join(run_dir, "agent-fabric", "gzcoord-carrier.sock")
    answered: list[bool] = []

    def probe() -> None:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(RELAY_PROBE_S)
                s.connect(path)
                s.sendall(b'{"op":"status"}\n')
                buf = b""
                while b"\n" not in buf:
                    chunk = s.recv(65536)
                    if not chunk:
                        break
                    buf += chunk
            if json.loads(buf.split(b"\n", 1)[0]).get("ok") is True:
                answered.append(True)
        except Exception:  # noqa: BLE001 - no socket, refused, torn, not JSON, timed out: the carrier did not answer
            pass

    t = threading.Thread(target=probe, daemon=True)
    t.start()
    t.join(RELAY_PROBE_S)
    return bool(answered)


def carrier_leads() -> bool:
    """The account's transport mode has the carrier as the primary (gzcoord/transport/mode.py). Anything that keeps the mode
    from being read is False: the relay's probe is the answer that existed before the modes."""
    sys.path.insert(0, os.path.join(FABRIC_ROOT, "tools", "fabric"))
    try:
        from gzcoord.transport import mode
        return mode.read(None)["mode"] != mode.RELAY_RECORD
    except (Exception, SystemExit):  # noqa: BLE001 - an unreadable mode is no reason to block or to pass
        return False


_identity = None


def load_identity():
    spec = importlib.util.spec_from_file_location("fabric_identity", os.path.join(FABRIC_ROOT, "runtime", "identity.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def identity():
    """runtime/identity.py, loaded once: the state directory and the
    state layer's one writer (ADR-003 rule 1)."""
    global _identity
    if _identity is None:
        _identity = load_identity()
    return _identity


def state_path() -> str:
    return os.path.join(identity().agent_state_dir(), STATE_FILE)


def recently_blocked(path: str, session: str, now: float) -> bool:
    try:
        with open(path, encoding="utf-8") as fh:
            return now - float(json.load(fh)[session]) < WINDOW_S
    except (OSError, ValueError, KeyError, TypeError):
        return False


def remember(path: str, session: str, now: float) -> None:
    try:
        with open(path, encoding="utf-8") as fh:
            seen = json.load(fh)
        seen = {k: v for k, v in seen.items() if now - float(v) < KEEP_S}
    except (OSError, ValueError, TypeError, AttributeError):
        seen = {}
    seen[session] = now
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    identity().atomic_write(path, json.dumps(seen), 0o600)


def launched_project(cwd: str | None, session: str | None) -> str | None:
    """The project of this session when it is fabric-launched (a binding with a role), else None. An import that fails
    answers None: unlike session-start.py, where the line may stay, a block here must be certain."""
    sys.path.insert(0, os.path.join(FABRIC_ROOT, "tools", "fabric"))
    try:
        ident = load_identity()
        ctx = ident.resolve_context(cwd=cwd or os.getcwd(), session=session)
        if not ctx.get("agent") or not ctx.get("project"):
            return None
        # A login with no fabric binding (or one without a role) was not
        # launched by the fabric: resolve_context fills agent and project
        # for any registered working copy, so the binding is the evidence.
        from gzcoord.inbox_parts.config import watch_can_run
        return ctx["project"] if watch_can_run(ctx.binding.role) else None
    except (Exception, SystemExit):  # noqa: BLE001 - identity refuses with SystemExit
        return None


def integrated(cwd: str | None, session: str | None) -> bool:
    return launched_project(cwd, session) is not None


def configured_relay_url(cwd: str | None, session: str | None) -> str | None:
    """The project's relay, for the probe outside the carrier-primary modes; None where it names none (the probe then
    says "did not answer", which passes the stop: a relay nobody names is not one to block on)."""
    project = launched_project(cwd, session)
    if project is None:
        return None
    sys.path.insert(0, os.path.join(FABRIC_ROOT, "tools", "fabric"))
    try:
        from gzcoord.inbox_parts.config import integration_config
        cfg = integration_config(project)
    except (Exception, SystemExit):  # noqa: BLE001
        return None
    url = cfg.get("relay_url") if cfg["configured"] else None
    return url if isinstance(url, str) else None


def decide(payload: dict, procs: dict, now: float, path: str, is_integrated=integrated,
           own_pid: int | None = None, run_dir: str | None = None, meminfo: str = "/proc/meminfo",
           relay_url: str | None = None, carrier_primary: bool | None = None) -> dict | None:
    if payload.get("stop_hook_active"):
        return None
    session_id = payload.get("session_id")
    if not isinstance(session_id, str) or not session_id:
        return None
    session = harness_pid(procs, own_pid or os.getpid())
    if session is None or has_watch(procs, session, run_dir):
        return None
    # Cheapest guard first: a Stop inside WINDOW_S passes without paying for the relay probe.
    if recently_blocked(path, session_id, now):
        return None
    # relay_url and carrier_primary are passed in by tests; otherwise the project's own relay and the account's mode,
    # looked up only when a marker stands.
    if relay_down(now, run_dir):
        if (carrier_leads() if carrier_primary is None else carrier_primary):
            if not carrier_answers(run_dir):
                return None
        elif not relay_answers(relay_url or configured_relay_url(payload.get("cwd"), session_id)):
            return None
    if not is_integrated(payload.get("cwd"), session_id):
        return None
    remember(path, session_id, now)
    return {"decision": "block", "reason": REASON + ASKED + mem_line(meminfo)}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if isinstance(payload, dict):
            out = decide(payload, read_procs(), time.time(), state_path())
            if out:
                print(json.dumps(out))
    except (Exception, SystemExit):  # noqa: BLE001 - a guard never stands in a session's way
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
