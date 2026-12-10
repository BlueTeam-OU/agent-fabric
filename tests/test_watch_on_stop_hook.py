#!/usr/bin/env python3
"""runtime/claude-code/hooks/watch-on-stop.py: a Stop with no live inbox
watch under the session's harness is blocked once with the command; a watch
present, a repeat inside the window, stop_hook_active, a session with no
fabric binding holding a role, and any internal error all pass silently."""
from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import socket
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(HERE, "runtime", "claude-code", "hooks", "watch-on-stop.py")
spec = importlib.util.spec_from_file_location("watch_on_stop", HOOK)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

ME = 500
# pid -> (ppid, comm, command line): init, the harness, a shell, this hook.
BASE = {1: (0, "init", "init"), 100: (1, "claude", "claude"), 200: (100, "bash", "bash"), ME: (200, "python3", "hook")}


def table(*extra):
    return {**BASE, **dict(extra)}


class Relay(BaseHTTPRequestHandler):
    seen: list = []

    def do_GET(self):
        Relay.seen.append(self.path)
        self.send_response(self.server.status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *a):
        pass


def closed_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def drip_server(stop: threading.Event) -> tuple[socket.socket, int]:
    """Accepts, then sends a status line one byte at a time and never ends it: every recv succeeds inside a
    per-operation timeout, so only a wall-clock bound ends the probe."""
    lsock = socket.socket()
    lsock.bind(("127.0.0.1", 0))
    lsock.listen(8)

    def serve() -> None:
        lsock.settimeout(0.2)
        while not stop.is_set():
            try:
                conn, _ = lsock.accept()
            except OSError:
                continue
            with conn:
                try:
                    while not stop.is_set():
                        conn.sendall(b"H")
                        stop.wait(0.3)
                except OSError:
                    pass

    threading.Thread(target=serve, daemon=True).start()
    return lsock, lsock.getsockname()[1]


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "agents", "x", "watch-on-stop.json")
        yes, no = (lambda c, s: True), (lambda c, s: False)
        # The lock directory, empty unless a case plants a lock: the login's
        # real one may hold a live watch.
        run_dir = os.path.join(tmp, "run")
        os.makedirs(os.path.join(run_dir, "agent-fabric"))
        lock = os.path.join(run_dir, "agent-fabric", "gzcoord-inbox-x.lock")

        dead = f"http://127.0.0.1:{closed_port()}/"

        def go(payload, procs, now=1000.0, integ=yes, relay_url=dead, carrier_primary=False):
            # carrier_primary is always given: left to the hook it reads the account's own mode, which a test must not.
            return mod.decide({"session_id": "s1", **payload}, procs, now, path, integ, own_pid=ME, run_dir=run_dir,
                              relay_url=relay_url, carrier_primary=carrier_primary)

        def fresh():
            if os.path.exists(path):
                os.remove(path)

        out = go({}, table((300, (200, "python3", "python3 /x/bin/gzcoord-inbox --until-delivery"))))
        check("a watch under the harness: passes", out is None, out)
        out = go({}, table((300, (200, "python3", "gzcoord-inbox --wait"))))
        check("--wait counts as a watch", out is None, out)
        nested = table((301, (200, "sh", "sh -c x")), (302, (301, "python3", "gzcoord-inbox --until-delivery")))
        check("a watch nested below the harness: passes", go({}, nested) is None)
        check("no state written for a pass", not os.path.exists(path))
        other = table((300, (999, "python3", "gzcoord-inbox --until-delivery")), (999, (1, "claude", "claude")))
        out = go({}, other)
        check("a watch under another session's harness: blocked, with the command",
              out and out["decision"] == "block" and "gzcoord-inbox --until-delivery" in out["reason"], out)
        fresh()
        # The reason is the ask (j366: two sessions read "start it" as not
        # asking after a memory-pressure reap) and says the host's memory.
        mi = os.path.join(tmp, "meminfo")
        with open(mi, "w", encoding="ascii") as fh:
            fh.write("MemTotal:       16777216 kB\nMemFree:         1048576 kB\nMemAvailable:    4194304 kB\n")
        out = mod.decide({"session_id": "s1"}, other, 1000.0, path, yes, own_pid=ME, run_dir=run_dir, meminfo=mi)
        check("the reason says it is the ask, after a memory-pressure stop too",
              out and "This is the ask" in out["reason"] and "only when asked" in out["reason"], out)
        check("the reason says the memory available now", out and "4.0 of 16.0 GiB" in out["reason"], out)
        fresh()
        out = mod.decide({"session_id": "s1"}, other, 1000.0, path, yes, own_pid=ME, run_dir=run_dir,
                         meminfo=os.path.join(tmp, "absent"))
        check("unreadable meminfo: still the ask, no memory line",
              out and "This is the ask" in out["reason"] and "Memory available" not in out["reason"], out)
        fresh()
        # The same watch holding the login's one-watch lock, in the lock's
        # own format ("<pid>\n<started>\n"): the login has its watch, and a
        # second would be refused, so no block (review of #242, R2).
        with open(lock, "w", encoding="utf-8") as fh:
            fh.write("300\n2026-10-13T18:00:00Z\n")
        out = go({}, other)
        check("decide: an out-of-tree live watch holding the lock: passes", out is None, out)
        check("…and no state written for it", not os.path.exists(path))
        stale = {k: v for k, v in other.items() if k != 300}
        umask = os.umask(0o022)   # the 0600 check below bites only where the umask would not give it anyway
        try:
            out = go({}, stale)
        finally:
            os.umask(umask)
        check("decide: the lock names a watch that is gone: blocked", out and out["decision"] == "block", out)
        check("…its record is identity.atomic_write's, 0600 under umask 022 (ADR-003 rule 1)",
              os.stat(path).st_mode & 0o777 == 0o600, oct(os.stat(path).st_mode))
        os.remove(lock)
        fresh()
        # A watch that gave up on the relay (exit 5) leaves its time beside the lock, in
        # watchlock.mark_relay_down's format: the hook leaves the session be while it is fresh (j626).
        down = os.path.join(run_dir, "agent-fabric", "gzcoord-inbox-x.relay-down")
        for content, now, want, label in (("900\n", 1000.0, None, "a fresh relay-down marker: passes"),
                                          ("900\n", 900.0 + mod.RELAY_DOWN_S, "block", "a marker past RELAY_DOWN_S: blocks"),
                                          ("2000\n", 1000.0, "block", "a marker in the future: blocks"),
                                          ("garbage\n", 1000.0, "block", "an unreadable marker: blocks")):
            with open(down, "w", encoding="utf-8") as fh:
                fh.write(content)
            out = go({}, table(), now=now)
            check(label, (out or {}).get("decision") == want, out)
            fresh()
        # A fresh marker is probed (j638): any HTTP answer, an error status included, lifts it; a relay that
        # does not answer leaves it silencing, inside the probe's bound. The hook never removes the marker.
        srv = HTTPServer(("127.0.0.1", 0), Relay)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        live = f"http://127.0.0.1:{srv.server_address[1]}/"
        with open(down, "w", encoding="utf-8") as fh:
            fh.write("900\n")
        for status in (200, 401, 404, 500):
            srv.status = status
            fresh()
            out = go({}, table(), relay_url=live)
            check(f"a fresh marker and a relay answering {status}: blocks", (out or {}).get("decision") == "block", out)
        check("…the marker is still there: the watch's relayAnswered is its one clearer", os.path.exists(down))
        fresh()
        t0 = time.monotonic()
        out = go({}, table(), relay_url=dead)
        check("a fresh marker and a closed port: passes", out is None, out)
        check("…inside the probe bound", time.monotonic() - t0 < mod.RELAY_PROBE_S + 1, time.monotonic() - t0)
        # urlopen's timeout is per socket operation: a relay dripping its status line never trips it, so the
        # hook's own wall-clock bound is what returns here (F4 of the review of #520).
        stop = threading.Event()
        lsock, dport = drip_server(stop)
        with open(down, "w", encoding="utf-8") as fh:
            fh.write("900\n")
        fresh()
        t0 = time.monotonic()
        out = go({}, table(), relay_url=f"http://127.0.0.1:{dport}/")
        took = time.monotonic() - t0
        stop.set()
        lsock.close()
        check("a relay dripping its status line: passes", out is None, out)
        check("…within RELAY_PROBE_S wall-clock plus a small margin", took < mod.RELAY_PROBE_S + 0.75, took)
        check("…and not sooner than the bound (the drip, not a refusal, was measured)", took >= mod.RELAY_PROBE_S - 0.1, took)
        # A Stop inside WINDOW_S passes before any probe is made.
        srv.status = 200
        fresh()
        go({}, table(), relay_url=live)
        Relay.seen.clear()
        out = go({}, table(), now=1100.0, relay_url=live)
        check("a Stop inside WINDOW_S: passes, probing nothing", out is None and Relay.seen == [], (out, Relay.seen))
        fresh()
        check("an unusable relay url (none, file:) passes", go({}, table(), relay_url="file:///etc/hostname") is None
              and mod.relay_answers(None) is False)
        Relay.seen.clear()
        fresh()
        os.remove(down)
        out = go({}, table(), relay_url=live)
        check("no marker: blocks", (out or {}).get("decision") == "block", out)
        check("…and no probe was made", Relay.seen == [], Relay.seen)
        with open(down, "w", encoding="utf-8") as fh:
            fh.write("900\n")
        fresh()
        go({}, table(), now=900.0 + mod.RELAY_DOWN_S, relay_url=live)
        check("a marker past RELAY_DOWN_S: asked without a probe", Relay.seen == [], Relay.seen)
        # With the carrier as the primary the marker means the carrier, and the one probe is its socket's `status`: a
        # relay that answers (or none) decides nothing there.
        sock_path = os.path.join(run_dir, "agent-fabric", "gzcoord-carrier.sock")
        asked: list[bytes] = []

        def carrier_on(reply: bytes):
            lsn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            lsn.bind(sock_path)
            lsn.listen(4)

            def serve():
                while True:
                    try:
                        conn, _ = lsn.accept()
                    except OSError:
                        return
                    with conn:
                        asked.append(conn.recv(4096))
                        conn.sendall(reply)
            threading.Thread(target=serve, daemon=True).start()
            return lsn

        def carrier_off(lsn):
            lsn.close()
            os.unlink(sock_path)

        with open(down, "w", encoding="utf-8") as fh:
            fh.write("900\n")
        Relay.seen.clear()
        fresh()
        out = go({}, table(), carrier_primary=True, relay_url=live)
        check("carrier primary, a fresh marker, no carrier socket, the relay answering: passes", out is None, out)
        check("…the relay was not asked: it is a mirror", Relay.seen == [], Relay.seen)
        for reply, want, label in ((b'{"ok":true,"outstanding":[]}\n', "block", "the carrier answers status"),
                                   (b'{"ok":false,"error":"x"}\n', None, "the carrier refuses"),
                                   (b'not json\n', None, "the carrier answers what is not JSON"),
                                   (b'', None, "the carrier closes without an answer")):
            lsn = carrier_on(reply)
            fresh()
            asked.clear()
            out = go({}, table(), carrier_primary=True, relay_url=dead)
            carrier_off(lsn)
            check(f"carrier primary, a fresh marker, {label}: {want or 'passes'}", (out or {}).get("decision") == want, out)
            check("…and what was asked was status", asked == [b'{"op":"status"}\n'], asked)
        fresh()
        out = go({}, table(), now=900.0 + mod.RELAY_DOWN_S, carrier_primary=True)
        check("carrier primary, a marker past RELAY_DOWN_S: asked without a probe", (out or {}).get("decision") == "block", out)
        fresh()
        check("the positive control: relay primary, the same marker, the relay answering: blocks",
              (go({}, table(), relay_url=live) or {}).get("decision") == "block")
        srv.shutdown()
        srv.server_close()
        fresh()
        os.remove(down)
        out = go({}, table((300, (200, "python3", "gzcoord-inbox --follow"))))
        check("--follow counts as a watch, as in session-start", out is None, out)
        out = go({}, table((300, (200, "python3", "gzcoord-inbox --status"))))
        check("a gzcoord-inbox without --until-delivery/--follow/--wait is not a watch: blocked",
              out and out["decision"] == "block", out)
        out = go({}, table(), now=1100.0)
        check("blocked again 100 s later: passes", out is None, out)
        out = go({}, table(), now=1000.0 + mod.WINDOW_S + 1)
        check("blocked again after the window: blocks", out and out["decision"] == "block", out)
        fresh()
        check("stop_hook_active: passes", go({"stop_hook_active": True}, table()) is None)
        check("no integration: passes", go({}, table(), integ=no) is None)
        check("no harness ancestor: passes", go({}, {1: (0, "init", "init"), ME: (1, "python3", "h")}) is None)
        check("no state written for those passes", not os.path.exists(path))

        def run(stdin):
            return subprocess.run([sys.executable, HOOK], input=stdin, capture_output=True, text=True, timeout=30,
                                  env={**os.environ, "AGENT_FABRIC_STATE_DIR": tmp})
        for label, stdin in (("unreadable payload", "not json"), ("a non-object payload", "[1]"), ("empty", "")):
            r = run(stdin)
            check(f"{label}: exit 0, silent", r.returncode == 0 and not r.stdout and not r.stderr,
                  (r.returncode, r.stdout, r.stderr))
        r = run(json.dumps({"session_id": "s", "cwd": tmp}))
        check("a real run outside a fabric binding: exit 0, silent", r.returncode == 0 and not r.stdout,
              (r.stdout, r.stderr))

        # integrated(): a binding with a role is required (config.watch_can_run);
        # the fabric root is a stub tree so only that is tested.
        stub = os.path.join(tmp, "stubroot")
        cfg = os.path.join(stub, "tools", "fabric", "gzcoord", "inbox_parts")
        os.makedirs(cfg)
        os.makedirs(os.path.join(stub, "runtime"))
        for d in (os.path.dirname(cfg), cfg):
            open(os.path.join(d, "__init__.py"), "w").close()
        with open(os.path.join(cfg, "config.py"), "w") as fh:
            fh.write("def integration_config(project):\n    return {'configured': False}\n"
                     "def watch_can_run(role):\n    return bool(role)\n")

        def stub_identity(role: str) -> None:
            # read_binding raises: the verdict must come from the context's own record, never a second raw read of the file
            with open(os.path.join(stub, "runtime", "identity.py"), "w") as fh:
                fh.write("import types\n"
                         "class _Ctx(dict):\n"
                         f"    binding = types.SimpleNamespace(role={role})\n"
                         "def resolve_context(cwd=None, session=None):\n    return _Ctx(agent='a', project='p')\n"
                         "def read_binding(agent=None):\n    raise AssertionError('a raw read of the binding')\n")
        real_root, mod.FABRIC_ROOT = mod.FABRIC_ROOT, stub
        stub_identity("None")
        check("integrated: no fabric binding passes silently", mod.integrated(tmp, "s") is False)
        stub_identity("''")
        check("integrated: a binding without a role passes silently", mod.integrated(tmp, "s") is False)
        stub_identity("'fabric-coordinator'")
        check("integrated: a binding with a role is enough, the relay's integration_config unasked",
              mod.integrated(tmp, "s") is True)
        mod.FABRIC_ROOT = real_root

        # The real identity and the real inbox rule, no stub: a fabric-launched login (a binding with a role) bound to a
        # project that has no relay integration file. The inbox runs for it, so a Stop with no watch is blocked (j927); a
        # binding with no role is not fabric-launched and passes.
        def bind(state: str, role: str | None) -> None:
            os.makedirs(os.path.join(state, "agents", me_login), exist_ok=True)
            with open(os.path.join(state, "agents", me_login, "binding.json"), "w", encoding="utf-8") as fh:
                json.dump({"agent": me_login, "host": socket.gethostname().split(".")[0], "role": role,
                           "project": "no-relay-fixture-project", "updated_at": "x"}, fh)
        # The stub block above left its gzcoord package in sys.modules; the real one must be imported afresh.
        for name in [n for n in sys.modules if n == "gzcoord" or n.startswith("gzcoord.")]:
            del sys.modules[name]
        me_login = subprocess.run(["id", "-un"], capture_output=True, text=True).stdout.strip()
        saved_env = {k: os.environ.get(k) for k in ("AGENT_FABRIC_STATE_DIR", "CLAUDE_BRIDGE_URL", "GZCOORD_CHANNEL")}
        try:
            os.environ.pop("CLAUDE_BRIDGE_URL", None)
            os.environ.pop("GZCOORD_CHANNEL", None)
            os.environ["AGENT_FABRIC_STATE_DIR"] = os.path.join(tmp, "real-state")
            bind(os.environ["AGENT_FABRIC_STATE_DIR"], "python-dev")
            unwatched = table((300, (999, "python3", "gzcoord-inbox --until-delivery")), (999, (1, "claude", "claude")))
            fresh()
            out = mod.decide({"session_id": "s1", "cwd": tmp}, unwatched, 1000.0, path, own_pid=ME, run_dir=run_dir,
                             carrier_primary=False)
            check("no relay integration file, a fabric-launched session, no watch: the stop is blocked",
                  out and out["decision"] == "block", out)
            used = os.path.realpath(sys.modules["gzcoord.inbox_parts.config"].__file__)
            check("…by the real watch_can_run, not the stub's", used.startswith(os.path.realpath(real_root) + os.sep), used)
            fresh()
            bind(os.environ["AGENT_FABRIC_STATE_DIR"], None)
            out = mod.decide({"session_id": "s1", "cwd": tmp}, unwatched, 1000.0, path, own_pid=ME, run_dir=run_dir,
                             carrier_primary=False)
            check("…and the same session with no role bound passes", out is None, out)
        finally:
            for k, v in saved_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
            fresh()

        # gzcoord-inbox's one-watch lock names the holder: a live watch there is this login's
        # watch even outside this session's tree; a stale pid, or a pid that is no watch, is not.
        with tempfile.TemporaryDirectory() as rd:
            os.makedirs(os.path.join(rd, "agent-fabric"))
            lock = os.path.join(rd, "agent-fabric", "gzcoord-inbox-user.lock")
            watch_cmd = "/usr/local/bin/fabric-python -I /home/u/.local/bin/gzcoord-inbox --until-delivery"
            procs = {4242: (1, "fabric-python", watch_cmd), 4343: (1, "sleep", "sleep 100")}
            # The lock's own format: the holder's pid, then when it started.
            for content, want, label in (("4242\n2026-10-13T18:00:00Z\n", True, "a live watch holds the lock"),
                                         ("9999\n2026-10-13T18:00:00Z\n", False, "the lock names a pid that is gone"),
                                         ("4343\n2026-10-13T18:00:00Z\n", False, "the lock names a pid that is no watch"),
                                         ("", False, "an empty lock file")):
                with open(lock, "w", encoding="utf-8") as fh:
                    fh.write(content)
                check(f"lock holder: {label}", mod.lock_holder_is_watch(procs, rd) is want)
            os.remove(lock)
            check("lock holder: no lock file", mod.lock_holder_is_watch(procs, rd) is False)

        # carrier_leads() reads the account's own mode file; the state root is this test's, never the session's.
        saved_state = os.environ.get("AGENT_FABRIC_STATE_DIR")
        os.environ["AGENT_FABRIC_STATE_DIR"] = os.path.join(tmp, "modestate")
        # The stub tree above planted its own gzcoord package: drop it so the hook's lazy import finds the real one.
        for name in [n for n in sys.modules if n == "gzcoord" or n.startswith("gzcoord.")]:
            del sys.modules[name]
        sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
        from gzcoord.transport import mode as tmode
        mode_file = tmode.path()
        check("the mode file is under the test's state root", mode_file.startswith(os.path.join(tmp, "modestate")), mode_file)
        os.makedirs(os.path.dirname(mode_file))
        check("carrier_leads: no mode file is the default, carrier-only (True)", mod.carrier_leads() is True)
        for m, want in ((tmode.RELAY_RECORD, False), (tmode.CARRIER_RECORD, True), (tmode.CARRIER_ONLY, True)):
            tmode.write(m, "test", os.path.dirname(mode_file))
            check(f"carrier_leads: mode {m}", mod.carrier_leads() is want)
        for label, plant in (("not JSON", lambda: open(mode_file, "w").write("{")),
                             ("an unknown mode", lambda: open(mode_file, "w").write('{"mode": "bogus"}')),
                             ("a directory", lambda: (os.remove(mode_file), os.mkdir(mode_file)))):
            tmode.write(tmode.CARRIER_ONLY, "test", os.path.dirname(mode_file))   # positive control: it would lead
            check(f"carrier_leads: control, carrier-only reads True before '{label}'", mod.carrier_leads() is True)
            plant()
            check(f"carrier_leads: an unreadable mode file ({label}) is False", mod.carrier_leads() is False)
            if os.path.isdir(mode_file):
                os.rmdir(mode_file)
        if saved_state is None:
            os.environ.pop("AGENT_FABRIC_STATE_DIR")
        else:
            os.environ["AGENT_FABRIC_STATE_DIR"] = saved_state

        # argv stays a list: an argument that holds a space is one word. A process only MENTIONING a watch in one
        # argument (grep, an editor, claude -p) is no watch, and the real watch beside it still is.
        with tempfile.TemporaryDirectory() as fake:
            def plant(pid, argv):
                os.makedirs(os.path.join(fake, str(pid)))
                with open(os.path.join(fake, str(pid), "stat"), "w") as fh:
                    fh.write(f"{pid} (x) S 1 0 0\n")
                with open(os.path.join(fake, str(pid), "cmdline"), "wb") as fh:
                    fh.write(b"\0".join(a.encode() for a in argv) + b"\0")
            plant(501, ["grep", "-r", "gzcoord-inbox --until-delivery", "."])
            plant(502, ["/home/a b/bin/python3", "/home/a b/bin/gzcoord-inbox", "--until-delivery"])
            table_ = mod.read_procs(fake)
            check("read_procs keeps an argument with a space whole",
                  list(table_[501][2]) == ["grep", "-r", "gzcoord-inbox --until-delivery", "."], table_[501])
            check("a process that only mentions a watch is no watch", mod.is_watch(table_[501][2]) is False)
            check("a watch under a directory with a space is one", mod.is_watch(table_[502][2]) is True)
        # What read_procs returns is what harness_pid reads in production: the real table, not a stub, goes through it.
        with tempfile.TemporaryDirectory() as fake:
            def plant_(pid, ppid, comm, argv):
                os.makedirs(os.path.join(fake, str(pid)))
                with open(os.path.join(fake, str(pid), "stat"), "w") as fh:
                    fh.write(f"{pid} ({comm}) S {ppid} 0 0\n")
                with open(os.path.join(fake, str(pid), "cmdline"), "wb") as fh:
                    fh.write(b"\0".join(a.encode() for a in argv) + b"\0")
            plant_(10, 1, "claude", ["claude"])
            plant_(20, 10, "bash", ["bash", "-c", "x"])
            try:
                got = mod.harness_pid(mod.read_procs(fake), 20)
            except Exception as e:  # noqa: BLE001
                got = e
            check("harness_pid reads read_procs' own table (argv a tuple)", got == 10, got)
            # …and the whole decision from that table: a session with no watch is asked for one (round 3 F10 was a
            # Stop hook that raised here, which main() swallows, and so asked for nothing on any real run).
            empty_run = os.path.join(fake, "run")
            os.makedirs(empty_run)
            try:
                out = mod.decide({"session_id": "s-f10"}, mod.read_procs(fake), 1000.0, os.path.join(fake, "state.json"),
                                 lambda *a: True, own_pid=20, run_dir=empty_run, relay_url=dead, carrier_primary=False)
            except Exception as e:  # noqa: BLE001
                out = e
            check("decide on read_procs' own table: no watch is blocked",
                  isinstance(out, dict) and out.get("decision") == "block", out)

        def boom(*a, **k):
            raise RuntimeError("x")
        orig, mod.read_procs = mod.read_procs, boom
        sys.stdin = io.StringIO(json.dumps({"session_id": "s"}))
        check("an internal error in main(): returns 0", mod.main() == 0)
        mod.read_procs = orig

    print(f"\n{'all passed' if not fails else str(fails) + ' FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
