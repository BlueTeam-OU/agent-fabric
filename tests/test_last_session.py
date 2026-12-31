#!/usr/bin/env python3
"""tools/fabric/last_session.py: whether the account's last session was interrupted, read from the binding's session and the session-state
hook's file as a scratch state directory holds them (ADR-009 §5 rule 4, A 2026-12-27, j1680). Loaded by path, as the launcher
loads it, so what the launcher sees is what is tested."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("fabric_last_session", os.path.join(HERE, "tools", "fabric", "last_session.py"))
ls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ls)

SID = "0f0e0d0c-1111-4222-8333-444455556666"
GONE_PID = 2 ** 22 + 1   # above pid_max (2**22 at most): no process can hold it


def start_of(pid: int) -> int:
    raw = open(f"/proc/{pid}/stat").read()
    return int(raw[raw.rindex(")") + 2:].split()[19])


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += 0 if good else 1

    with tempfile.TemporaryDirectory() as state:
        def put(name: str, doc: object) -> None:
            with open(os.path.join(state, name), "w") as fh:
                fh.write(doc if isinstance(doc, str) else json.dumps(doc))

        def drop(name: str) -> None:
            try:
                os.remove(os.path.join(state, name))
            except FileNotFoundError:
                pass

        def sessions(entry: object, sid: str = SID) -> None:
            put("session-state.json", {"sessions": {sid: entry}})

        dead = {"state": "idle", "since": "x", "pid": GONE_PID, "start": 1}

        sessions(dead)
        r = ls.read(SID, state)
        check("an entry whose process is gone: interrupted, the session named", r.interrupted and r.session == SID, r)
        check("…and the line says what was read", "ended without a clean exit" in r.why and "sent no SessionEnd" in r.why, r.why)
        sessions({**dead, "ended": "other"})
        r = ls.read(SID, state)
        check("…with the SessionEnd reason the hook kept, said", r.interrupted and "its SessionEnd said 'other'" in r.why, r)

        put("session-state.json", {"sessions": {}})
        r = ls.read(SID, state)
        check("no entry: a clean exit, not interrupted, and not unknown", not r.interrupted and not r.unknown and r.session == SID and "ended cleanly" in r.why, r)
        put("session-state.json", {"sessions": {"aaaabbbb-1111-4222-8333-444455556666": dead}})
        check("…an entry of another session is not the last session's", not ls.read(SID, state).interrupted)
        drop("session-state.json")
        r = ls.read(SID, state)
        check("no session-state file at all: not interrupted", not r.interrupted and r.session == SID, r)

        sleeper = subprocess.Popen(["sleep", "300"])
        try:
            sessions({**dead, "pid": sleeper.pid, "start": start_of(sleeper.pid)})
            r = ls.read(SID, state)
            check("the process alive with its start time (positive control): running, not interrupted",
                  not r.interrupted and "still running" in r.why, r)
            sessions({**dead, "pid": sleeper.pid, "start": start_of(sleeper.pid) + 1})
            check("…the pid alive with another start time is a reused pid: gone, interrupted", ls.read(SID, state).interrupted)
            sessions({**dead, "pid": float(sleeper.pid), "start": float(start_of(sleeper.pid))})
            check("…a pid written as 12.0 is the integer (sessions.mjs)", not ls.read(SID, state).interrupted)
        finally:
            sleeper.kill()
            sleeper.wait()

        for label, entry in (("no process", {"state": "idle", "since": "x"}), ("a null pid", {**dead, "pid": None}),
                             ("a boolean pid", {**dead, "pid": True}), ("not an object", "idle")):
            sessions(entry)
            r = ls.read(SID, state)
            check(f"an entry with {label}: unknown, never interrupted", not r.interrupted and r.unknown and "unknown" in r.why, r)

        for label, body in (("not JSON", "{nope"), ("an array", "[]"), ("sessions an array", '{"sessions": []}'), ("empty", "")):
            put("session-state.json", body)
            r = ls.read(SID, state)
            check(f"a session-state file that is {label}: unknown, never interrupted", not r.interrupted and r.unknown and "unknown" in r.why, r)

        sessions(dead)
        put("restart.json", {"requested_at": "2020-01-01T00:00:00Z", "fresh": True})
        r = ls.read(SID, state)
        check("fabric-fresh's marker beside a dead entry: the job ended on purpose, not interrupted",
              not r.interrupted and "fabric-fresh" in r.why, r)
        put("restart.json", {"requested_at": "2020-01-01T00:00:00Z", "status": "done", "piece": "the session"})
        check("…an upgrade's marker is no such thing: interrupted", ls.read(SID, state).interrupted)
        put("restart.json", "{nope")
        check("…an unreadable marker is no marker: interrupted", ls.read(SID, state).interrupted)
        drop("restart.json")

        kept = {"requested_at": "2026-12-09T20:15:00Z", "fresh": True, "job": "j397", "session": SID}
        check("no marker: no kept fresh start", ls.kept_fresh(SID, state) is None)
        sessions(dead)
        put("restart.json", {**kept, "session": "aaaabbbb-1111-4222-8333-444455556666"})
        check("a kept marker for another session is not fabric-fresh ending this one: still interrupted (round 3, F6)",
              ls.read(SID, state).interrupted)
        put("restart.json", kept)
        check("a fresh marker naming the session is a kept fresh start", ls.kept_fresh(SID, state) == kept)
        r = ls.read(SID, state)
        check("…and read() agrees: that session is not interrupted", not r.interrupted)
        for label, doc in (("another session's", {**kept, "session": "aaaabbbb-1111-4222-8333-444455556666"}),
                           ("one naming no session (fabric-fresh's own)", {k: v for k, v in kept.items() if k != "session"}),
                           ("one that is not fresh", {**kept, "fresh": False}), ("fresh as a string", {**kept, "fresh": "true"}),
                           ("an array", [kept]), ("unreadable", "{nope")):
            put("restart.json", doc)
            check(f"positive control: {label} marker is no kept fresh start", ls.kept_fresh(SID, state) is None)
        put("restart.json", kept)
        for bound in (None, "", "../../etc/passwd", SID + "\n", 5):
            check(f"a binding of {bound!r} has no kept start", ls.kept_fresh(bound, state) is None)
        drop("restart.json")
        check("fresh_fields drops ':' from the job, collapses the note's whitespace and cuts it at 300",
              ls.fresh_fields({"job": "j1:", "note": " a \n b " + "x" * 400}) == ("j1", ("a b " + "x" * 400)[:300]))
        for job, note, want in (("j1", "ok", True), ("", "", True), ("--help", "", False), ("j1\x00", "", False), ("j1", "a\x00b", False),
                                ("j1", "a\u009bb", False), ("j1", "a\x7fb", False), ("j1", "a\ud800b", False), ("j", "", False), ("j1\u00b2", "", False)):
            check(f"fresh_text_ok({job!r}, {note!r}) is {want}", ls.fresh_text_ok(job, note) is want)

        for label, bound in (("no session", None), ("an empty session", ""), ("a session that is a path", "../../etc/passwd"),
                             ("a session with a trailing newline", SID + "\n"), ("a number", 5), ("a too short id", "abc")):
            sessions(dead)
            r = ls.read(bound, state)
            check(f"{label}: no session to resume, never interrupted", r.session == "" and not r.interrupted, r)

    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
