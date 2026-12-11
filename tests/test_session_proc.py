#!/usr/bin/env python3
"""tools/fabric/session_proc.py: the one rule for finding a session's claude process (j836), against a fake /proc of
each layout the harness has had, and the walks that use it (status, gzcoord's session part, fabric-fresh's, and the
hooks session-start, session-state and watch-on-stop).

The old walk is kept below as `old_walk`, the rule every site had until j836, so each new-layout case also shows what
it returned there: a case that the old walk passes is no evidence the rule changed.
Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "tools", "fabric")
sys.path.insert(0, TOOLS)
import session_proc  # noqa: E402
import status  # noqa: E402
from gzcoord.inbox_parts import session as inbox_session  # noqa: E402

FAILS = 0


def check(name: str, ok: bool) -> None:
    global FAILS
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        FAILS += 1


def build(root: str, tree: dict) -> str:
    """tree: pid -> (comm, ppid, argv[, environ]); written as /proc/<pid>/{stat,cmdline,environ}."""
    for pid, spec in tree.items():
        comm, ppid, argv = spec[:3]
        d = os.path.join(root, str(pid))
        os.makedirs(d)
        with open(os.path.join(d, "stat"), "w", encoding="utf-8") as fh:
            fh.write(f"{pid} ({comm}) S {ppid} " + " ".join(["0"] * 17) + " 100 0 0\n")
        if argv is not None:
            with open(os.path.join(d, "cmdline"), "wb") as fh:
                fh.write(b"\0".join(a.encode() for a in argv) + b"\0")
        with open(os.path.join(d, "environ"), "wb") as fh:
            fh.write(spec[3] if len(spec) > 3 else b"")
    return root


def old_walk(start: int, proc: str) -> int | None:
    """What status.py, fresh.py, review_brief and the guard did: the nearest ancestor whose comm is `claude`."""
    pid = start
    for _ in range(64):
        st = session_proc.read_stat(pid, proc)
        if st is None or pid <= 1:
            return None
        if st[0] == "claude":
            return pid
        pid = st[1]
    return None


# The daemon's spare directory (/tmp/cc-daemon-<uid>/<hash>/spare) with one unclaimed spare's claim socket standing in
# it, as read on 2026-12-07 under 2.1.332 (j234); a claimed spare names a claim socket the daemon's directory no longer
# holds. Real files, because the rule asks the filesystem.
SPARE_DIR = tempfile.mkdtemp(prefix="spare-")
UNCLAIMED_SOCK = os.path.join(SPARE_DIR, "d3243b52.claim.sock")
CLAIMED_SOCK = os.path.join(SPARE_DIR, "02e86fcc.claim.sock")
open(UNCLAIMED_SOCK, "w").close()  # a regular file: the rule only lstats the path, and a bound socket fails on a long TMPDIR
OLD = {1: ("systemd", 0, ["systemd"]),
       30: ("claude", 1, ["claude", "--model", "x"], b"CLAUDE_CODE_OAUTH_TOKEN=old\0"),
       40: ("bash", 30, ["bash"]), 50: ("fabric-python", 40, ["fabric-python"])}
# Claude Code 2.1.322 as measured on 2026-12-06 (operator/docs/live-checks/2026-12-06-bg-pty-host-process-tree.md):
# every harness process has comm `2.1.322`; bg-pty-host's argv[0] is the one string `claude bg-pty-host`.
VBIN = "/home/u/.local/share/claude/versions/2.1.322"
NEW = {1: ("systemd", 0, ["systemd"]),
       100: ("2.1.322", 1, [VBIN, "daemon", "run", "--origin", "transient"], b"CLAUDE_CODE_OAUTH_TOKEN=daemon\0"),
       90: ("2.1.322", 100, ["claude bg-pty-host", "--bg-pty-host", "/tmp/s.sock", "200", "50", "--", VBIN]),
       80: ("2.1.322", 90, [VBIN, "--session-id", "abc"], b"CLAUDE_CODE_OAUTH_TOKEN=session\0"),
       85: ("2.1.322", 100, ["claude bg-spare", "--bg-spare", UNCLAIMED_SOCK]),
       86: ("2.1.322", 1, ["ugrep", "-G", "--ignore-files"]),
       70: ("bash", 80, ["bash"]), 60: ("fabric-python", 70, ["fabric-python"])}
# The 2026-11-13 tree (j800): the daemon was comm `claude`, bg-pty-host and the session as above.
# 2.1.332, a spare claimed by `claude --bg` (read live, j234): bg-pty-host 95 hosts spare 96, which keeps comm
# `2.1.332` and argv `claude bg-spare --bg-spare <claim sock>` after the claim; the tool shell hangs off it.
CLAIMED = {1: ("systemd", 0, ["systemd"]),
           100: ("2.1.332", 1, [VBIN, "daemon", "run", "--origin", "transient"]),
           95: ("2.1.332", 100, ["claude bg-pty-host", "--bg-pty-host", "/s/02e86fcc.pty.sock", "200", "50", "--", VBIN,
                                 "--bg-spare", CLAIMED_SOCK]),
           96: ("2.1.332", 95, ["claude bg-spare", "--bg-spare", CLAIMED_SOCK]),
           97: ("2.1.332", 100, ["claude bg-pty-host", "--bg-pty-host", "/s/d3243b52.pty.sock", "200", "50", "--", VBIN,
                                 "--bg-spare", UNCLAIMED_SOCK]),
           98: ("2.1.332", 97, ["claude bg-spare", "--bg-spare", UNCLAIMED_SOCK]),
           70: ("bash", 96, ["bash"]), 60: ("fabric-python", 70, ["fabric-python"])}
J800 = {1: ("systemd", 0, ["systemd"]),
        100: ("claude", 1, ["claude", "daemon"]),
        90: ("claude", 100, ["claude bg-pty-host", "--bg-pty-host", "/tmp/s.sock"]),
        80: ("2.1.322", 90, ["2.1.322", "--session-id", "abc"]),
        60: ("bash", 80, ["bash"])}


HOOKS = os.path.join(os.path.dirname(HERE), "runtime", "claude-code", "hooks")


def hook(name: str):
    spec = importlib.util.spec_from_file_location("hook_" + name.replace("-", "_"), os.path.join(HOOKS, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def table_of(tree: dict) -> dict:
    """The process table watch-on-stop reads: pid -> (ppid, comm, argv as read_procs keeps it, a tuple)."""
    return {pid: (spec[1], spec[0], tuple(spec[2])) for pid, spec in tree.items()}


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="session-proc-")
    try:
        old = build(os.path.join(tmp, "old"), OLD)
        new = build(os.path.join(tmp, "new"), NEW)

        print("the rule")
        check("old layout: the nearest claude is the session", session_proc.nearest_session(50, old) == 30)
        check("new layout: the session is the version-named process, not the daemon above it",
              session_proc.nearest_session(60, new) == 80)
        check("…and the old walk stops at bg-pty-host of the 2026-11-13 tree (positive control: the case can fail)",
              old_walk(60, build(os.path.join(tmp, "j800-old"), J800)) == 90)
        check("new layout: a walk that starts at the session counts it", session_proc.nearest_session(80, new) == 80)
        check("new layout: a walk that starts above the session finds none (the daemon is no session)",
              session_proc.nearest_session(90, new) is None and session_proc.nearest_session(100, new) is None)
        check("the daemon's `daemon` argument is what excludes it, not its place",
              session_proc.is_session(100, "claude", new) is False
              and session_proc.is_session(30, "claude", old) is True)
        check("a claude whose cmdline cannot be read stays a session (the older fixtures carry none)",
              session_proc.is_session(30, "claude", build(os.path.join(tmp, "nocmd"), {30: ("claude", 1, None)})) is True)
        check("an empty-argv claude is a session too", session_proc.is_session(30, "claude", build(os.path.join(tmp, "empty"), {30: ("claude", 1, [])})) is True)
        # j249: a version comm with no readable argv is no session (a zombie bg-spare keeps its comm, loses its cmdline).
        vroot = build(os.path.join(tmp, "vempty"), {31: ("2.1.332", 1, []), 32: ("2.1.332", 1, None), 33: ("2.1.332", 1, ["claude"])})
        check("an empty-argv version comm is no session", session_proc.is_session(31, "2.1.332", vroot) is False)
        check("an unreadable-argv version comm is no session", session_proc.is_session(32, "2.1.332", vroot) is False)
        check("positive control: a version comm with argv claude is a session", session_proc.is_session(33, "2.1.332", vroot) is True)
        zroot = build(os.path.join(tmp, "zombie"), {34: ("2.1.332", 1, [])})
        with open(os.path.join(zroot, "34", "stat"), "w", encoding="utf-8") as fh:
            fh.write("34 (2.1.332) Z 1 " + " ".join(["0"] * 17) + " 100 0 0\n")
        check("a zombie version comm is no session", session_proc.nearest_session(34, zroot) is None
              and session_proc.not_a_helper(34, zroot) is False)
        check("nearest_session_in: empty-argv version comm is no session", session_proc.nearest_session_in({34: (1, "2.1.332", [])}, 34) is None)
        check("only a dotted three-part version is a version comm",
              all(session_proc.is_session(1, c, build(os.path.join(tmp, f"v{c}"), {1: (c, 0, [c])})) for c in ("2.1.322", "10.0.1"))
              and not any(session_proc.is_session(1, c, build(os.path.join(tmp, f"n{i}"), {1: (c, 0, [c])}))
                          for i, c in enumerate(("2.1", "2.1.322-beta", "v2.1.322", "2.1.x", "claude2", "bash", ""))))
        check("a versioned comm whose argv says daemon is no session either",
              session_proc.is_session(1, "2.1.322", build(os.path.join(tmp, "vd"), {1: ("2.1.322", 0, ["2.1.322", "daemon"])})) is False)
        check("a named fake comm is matched exactly, and the version rule is off for it",
              session_proc.nearest_session(50, old, "bash") == 40 and session_proc.nearest_session(60, new, "claude-fake") is None
              and session_proc.nearest_session(60, new, "2.1.322") == 80)
        check("a process /proc does not show, or a loop, is None, never a neighbour",
              session_proc.nearest_session(999, new) is None
              and session_proc.nearest_session(5, build(os.path.join(tmp, "loop"), {5: ("a", 6, ["a"]), 6: ("b", 5, ["b"])})) is None)
        check("a comm with spaces and parentheses is read whole",
              session_proc.read_stat(7, build(os.path.join(tmp, "odd"), {7: ("a b) (c", 3, ["x"])})) == ("a b) (c", 3))

        print("the measured tree (j888)")
        check("the session is found from its tool shell", session_proc.nearest_session(60, new) == 80)
        check("bg-pty-host, bg-spare and an orphaned ugrep are no session (matches/is_session)",
              not any(session_proc.is_session(p, "2.1.322", new) for p in (90, 85, 86)))
        check("…nor is a walk that starts at one of them",
              all(session_proc.nearest_session(p, new) is None for p in (90, 85, 86)))
        check("…nor the same in a table read once (nearest_session_in)",
              session_proc.nearest_session_in({p: (v[1], v[0], v[2]) for p, v in NEW.items()}, 85) is None
              and session_proc.nearest_session_in({p: (v[1], v[0], v[2]) for p, v in NEW.items()}, 60) == 80)
        check("the harness named by its path or by `claude` is a session, a title that merely starts with it is not",
              session_proc.matches("2.1.322", [VBIN]) and session_proc.matches("2.1.322", ["claude", "--session-id", "s"])
              and session_proc.matches("claude", ["claude"])
              and session_proc.matches("claude", ["/usr/bin/claude", "x"])
              and not session_proc.matches("2.1.322", ["claude bg-pty-host"]) and not session_proc.matches("2.1.322", ["ugrep"]))
        j800 = build(os.path.join(tmp, "j800"), J800)
        check("the 2026-11-13 tree (daemon comm claude): the session, and none from the daemon",
              session_proc.nearest_session(60, j800) == 80 and session_proc.nearest_session(100, j800) is None)
        check("a comm `claude` is not narrowed by argv[0] (unmeasured: its bg-pty-host stays as before this change)",
              session_proc.nearest_session(90, j800) == 90 and session_proc.matches("claude", ["/bin/bash", "x"]))

        print("a claimed bg-spare under 2.1.332 (j234)")
        claimed = build(os.path.join(tmp, "claimed"), CLAIMED)
        check("the claimed spare is the session of a walk from its tool shell (and the old walk finds nothing)",
              session_proc.nearest_session(60, claimed) == 96 and old_walk(60, claimed) is None)
        check("…and from itself, by is_session, matches and the table read once",
              session_proc.nearest_session(96, claimed) == 96 and session_proc.is_session(96, "2.1.332", claimed)
              and session_proc.nearest_session_in({p: (v[1], v[0], v[2]) for p, v in CLAIMED.items()}, 60) == 96)
        check("the unclaimed spare beside it stays no session, and so does its bg-pty-host",
              session_proc.nearest_session(98, claimed) is None and session_proc.nearest_session(97, claimed) is None)
        check("the claimed spare's bg-pty-host is no session (its argv[0] is the host's title), nor the daemon",
              session_proc.nearest_session(95, claimed) is None and session_proc.nearest_session(100, claimed) is None)
        check("an unclaimed spare is one whose claim socket exists, whatever file it is",
              not session_proc.matches("2.1.332", ["claude bg-spare", "--bg-spare", UNCLAIMED_SOCK])
              and not session_proc.matches("2.1.332", ["claude bg-spare", "--bg-spare", SPARE_DIR]))
        lossy = os.path.join(SPARE_DIR, "\ufffd.claim.sock")  # what read_argv makes of a name with a byte that is no UTF-8
        check("a claim-socket name decoded with replacement characters is unknown, not a claim",
              not session_proc.matches("2.1.332", ["claude bg-spare", "--bg-spare", lossy]))
        check("a claim socket named in a directory that is gone is unknown, not a claim",
              not session_proc.matches("2.1.332", ["claude bg-spare", "--bg-spare", os.path.join(tmp, "swept", "x.claim.sock")]))
        regular = os.path.join(tmp, "regular")
        open(regular, "w").close()
        check("a stat that fails for another reason than ENOENT is unknown, not a claim",
              not session_proc.matches("2.1.332", ["claude bg-spare", "--bg-spare", os.path.join(regular, "x.claim.sock")]))
        check("a spare whose argv does not name an absolute claim socket after --bg-spare is no session",
              not any(session_proc.matches("2.1.332", a) for a in (
                  ["claude bg-spare"], ["claude bg-spare", "--bg-spare"], ["claude bg-spare", "--bg-spare", "x.claim.sock"],
                  ["claude bg-spare", "--bg-spare", "./x.claim.sock"],
                  ["claude bg-spare", "--other", CLAIMED_SOCK], ["claude bg-spare", CLAIMED_SOCK])))
        check("a claimed spare under a named fake comm is not matched (the version rule is off there)",
              session_proc.nearest_session(60, claimed, "claude-fake") is None)

        print("fresh.session_pid")
        import fresh  # noqa: PLC0415 — only this case needs the module
        check("old layout", fresh.session_pid("claude", old, 50) == 30)
        check("new layout: the session, not the daemon", fresh.session_pid("claude", new, 60) == 80)
        check("a named fake comm", fresh.session_pid("bash", old, 50) == 40)

        print("status.harness_environ")
        check("old layout: the claude's environment", status.harness_environ(50, old) == {"CLAUDE_CODE_OAUTH_TOKEN": "old"})
        check("new layout: the session's environment, not the daemon's",
              status.harness_environ(60, new) == {"CLAUDE_CODE_OAUTH_TOKEN": "session"})
        check("no session above: None", status.harness_environ(90, new) is None)

        print("gzcoord inbox_parts/session.nearest_claude")
        check("old layout", getattr(inbox_session.nearest_claude(50, old), "pid", None) == 30)
        check("new layout: the session", getattr(inbox_session.nearest_claude(60, new), "pid", None) == 80)
        check("new layout: nothing above the daemon but init is no session", inbox_session.nearest_claude(90, new) is None)

        print("the three hooks (j143)")
        sstate = hook("session-state")
        check("session-state.harness, old layout: pid and start time", sstate.harness(old, 50) == (30, 100))
        check("session-state.harness, new layout: the session, not the daemon", sstate.harness(new, 60) == (80, 100))
        check("session-state.harness: nothing above the daemon is None", sstate.harness(new, 90) is None)
        check("watch-on-stop.harness_pid, old layout", hook("watch-on-stop").harness_pid(table_of(OLD), 50) == 30)
        check("watch-on-stop.harness_pid, new layout: the session, not the daemon",
              hook("watch-on-stop").harness_pid(table_of(NEW), 60) == 80)
        check("watch-on-stop.harness_pid: nothing above the daemon is None", hook("watch-on-stop").harness_pid(table_of(NEW), 90) is None)
        check("the table walk and the /proc walk agree on every start in both layouts",
              all(session_proc.nearest_session_in({p: (v[1], v[0], v[2]) for p, v in tree.items()}, start)
                  == session_proc.nearest_session(start, root)
                  for tree, root in ((OLD, old), (NEW, new), (CLAIMED, claimed)) for start in tree))
        # watch_running asks for the watch after finding the session: no session is None, a session with none above is False.
        sstart = hook("session-start")
        check("session-start.watch_running, new layout: a session with no watch is False", sstart.watch_running(new, 60) is False)
        check("session-start.watch_running, new layout: no session above is None", sstart.watch_running(new, 90) is None)
        watched = build(os.path.join(tmp, "watched"), {**NEW, 65: ("python3", 70, ["python3", "gzcoord-inbox", "--until-delivery"])})
        check("session-start.watch_running, new layout: a watch under the session is True", sstart.watch_running(watched, 60) is True)
        under_daemon = build(os.path.join(tmp, "daemonwatch"), {**NEW, 65: ("python3", 90, ["python3", "gzcoord-inbox", "--until-delivery"])})
        check("session-start.watch_running: a watch under the daemon only is not the session's (the old rule said True)",
              sstart.watch_running(under_daemon, 60) is False)
    finally:
        shutil.rmtree(SPARE_DIR, ignore_errors=True)
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{FAILS} failed" if FAILS else "all ok")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
