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
import socket
import subprocess
import sys
import tempfile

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

        def go(payload, procs, now=1000.0, integ=yes):
            return mod.decide({"session_id": "s1", **payload}, procs, now, path, integ, own_pid=ME, run_dir=run_dir)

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
        # The relay-down marker an older watch left beside the lock is read by nobody: with no watch, a fresh marker
        # (and a stale, future-dated and unreadable one) no more silences the hook than none does (j1122).
        down = os.path.join(run_dir, "agent-fabric", "gzcoord-inbox-x.relay-down")
        for content in ("900\n", "2000\n", "garbage\n"):
            with open(down, "w", encoding="utf-8") as fh:
                fh.write(content)
            out = go({}, table(), now=1000.0)
            check(f"a relay-down marker {content.strip()!r}, no watch, a silent relay: blocks",
                  (out or {}).get("decision") == "block", out)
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
            out = mod.decide({"session_id": "s1", "cwd": tmp}, unwatched, 1000.0, path, own_pid=ME, run_dir=run_dir)
            check("no relay integration file, a fabric-launched session, no watch: the stop is blocked",
                  out and out["decision"] == "block", out)
            used = os.path.realpath(sys.modules["gzcoord.inbox_parts.config"].__file__)
            check("…by the real watch_can_run, not the stub's", used.startswith(os.path.realpath(real_root) + os.sep), used)
            fresh()
            bind(os.environ["AGENT_FABRIC_STATE_DIR"], None)
            out = mod.decide({"session_id": "s1", "cwd": tmp}, unwatched, 1000.0, path, own_pid=ME, run_dir=run_dir)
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
                                 lambda *a: True, own_pid=20, run_dir=empty_run)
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
