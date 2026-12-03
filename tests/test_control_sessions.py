#!/usr/bin/env python3
"""Tests for tools/fabric/control/sessions.py, the port of runtime/control/sessions.mjs.

sessions.test.mjs's cases are ported case for case, but one: it read an
unreadable state file as no sessions, and j5 (the owner, 2026-10-09)
makes that unknown here, said on the wire as "unreadable" since the Node
was deleted (j68); python-dev-02's j5 cases stand in for it. Its
"agentd posts on the state channel" case is agentd's and moves with that
port. Date.parse is held to Node's on the same strings.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import socket
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import sessions as cs  # noqa: E402


def fake_proc(d, pid, start, comm="claude", ppid=1):
    os.makedirs(os.path.join(d, str(pid)), exist_ok=True)
    # Field 22 is the start time; a comm may hold spaces and parentheses.
    fields = ["S", str(ppid), *["0"] * 17, str(start), "0", "0"]
    with open(os.path.join(d, str(pid), "stat"), "w") as fh:
        fh.write(f"{pid} ({comm}) {' '.join(fields)}\n")


def ms(text):
    return cs.date_parse(text)


AGENT = "sess-test"


def main() -> int:
    """identity reads the binding, from the state root this sets for the run."""
    saved = os.environ.get("AGENT_FABRIC_STATE_DIR")
    state = tempfile.mkdtemp(prefix="sessions-state-")
    os.environ["AGENT_FABRIC_STATE_DIR"] = os.path.join(state, "state")
    try:
        return run()
    finally:
        if saved is None:
            os.environ.pop("AGENT_FABRIC_STATE_DIR")
        else:
            os.environ["AGENT_FABRIC_STATE_DIR"] = saved
        shutil.rmtree(state, ignore_errors=True)


def run() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    with tempfile.TemporaryDirectory() as d:
        proc = os.path.join(d, "proc")
        fake_proc(proc, 100, 5000)
        fake_proc(proc, 200, 6000, "cla (u) de")
        file = os.path.join(d, "session-state.json")

        def write(sessions):
            with open(file, "w") as fh:
                json.dump({"sessions": sessions}, fh)

        def raw(text):
            with open(file, "w") as fh:
                fh.write(text)

        print("sessions.test.mjs: alive")
        check("a process is alive while it is the one recorded", cs.alive(100, 5000, proc) is True)
        check("a reused pid is not the session", cs.alive(100, 5001, proc) is False)
        check("a comm with a parenthesis", cs.alive(200, 6000, proc) is True)
        check("a gone process", cs.alive(300, 1, proc) is False)
        now = ms("2026-10-08T12:00:00Z")
        check("no process recorded, fresh: kept", cs.alive(None, None, proc, since="2026-10-08T11:45:00Z", now_ms=now) is True)
        edge = now - cs.NO_PROCESS_FRESH_MS
        import datetime
        iso = lambda t: datetime.datetime.fromtimestamp(t / 1000, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        check("...to the edge of two heartbeats", cs.alive(None, None, proc, since=iso(edge), now_ms=now) is True)
        check("older than two heartbeats: not believed", cs.alive(None, None, proc, since=iso(edge - 1000), now_ms=now) is False)
        check("a since that is not a time: not believed", cs.alive(None, None, proc, since="never", now_ms=now) is False)
        check("a pid of 100.0 is the integer 100, as JSON.parse reads it", cs.alive(100.0, 5000.0, proc) is True)

        print("sessions.test.mjs: no process, stale")
        write({"probe": {"state": "idle", "since": "2026-10-08T11:00:00Z", "pid": None, "start": None},
               "young": {"state": "idle", "since": "2026-10-08T11:59:00Z"}})
        stale = []
        check("an entry with no process is left out once stale",
              cs.read_sessions(file, proc=proc, now_ms=now, on_stale=stale.append) == [{"session": "young", "state": "idle", "since": "2026-10-08T11:59:00Z"}])
        check("...naming it", stale == ["probe"])
        logs, t = [], [now]
        w = cs.StateWatcher(address="h/x", post=lambda r: None, file=file, proc=proc, now=lambda: t[0], heartbeat_ms=1, log=logs.append)
        w.tick()
        t[0] += 5
        w.tick()
        check("...and the watcher says so once", [m for m in logs if "probe" in m] ==
              ["agentd: session probe records no process and its state is older than 20 min; left out"], logs)

        print("sessions.test.mjs: readSessions")
        os.remove(file)
        check("no file: none", cs.read_sessions(file, proc=proc) == [])
        write({"b": {"state": "working", "since": "t1", "pid": 100, "start": 5000},
               "a": {"state": "blocked", "since": "t2", "pid": 200, "start": 6000},
               "dead": {"state": "idle", "since": "t3", "pid": 300, "start": 1},
               "reused": {"state": "idle", "since": "t4", "pid": 100, "start": 4999},
               "odd": {"state": "sleeping", "since": "t5", "pid": 100, "start": 5000}})
        check("live sessions in a known state, sorted, without the process",
              cs.read_sessions(file, proc=proc) == [{"session": "a", "state": "blocked", "since": "t2"},
                                                    {"session": "b", "state": "working", "since": "t1"}])

        print("j5: a file that is there but cannot be read is unknown")
        for text in ("{broken", "[]", "null", "7", "{}", '{"sessions": []}', '{"sessions": null}', '{"sessions": "x"}', "NaN"):
            raw(text)
            check(f"{text!r}: unknown", cs.read_sessions(file, proc=proc) is None)
        raw('{"sessions": {}}')
        check('{"sessions": {}}: none', cs.read_sessions(file, proc=proc) == [])
        with open(file, "wb") as fh:
            fh.write(b'{"sessions": {"a": {"state": "idle", "since": "x\xff"}}}')
        check("bytes that are not UTF-8: unknown, as Node's fatal decode reads them", cs.read_sessions(file, proc=proc) is None)
        with open(file, "wb") as fh:
            fh.write(b'\xef\xbb\xbf{"sessions": {}}')
        check("a leading BOM: unknown, as Node's decode keeping it reads it", cs.read_sessions(file, proc=proc) is None)
        bad_jobs = os.path.join(d, "jobs-bad.json")
        with open(bad_jobs, "wb") as fh:
            fh.write(b'{"jobs": [{"state": "blocked", "title": "\xff"}]}')
        check("a job list that is not UTF-8: unknown", cs.waits_on(bad_jobs) is None)
        os.remove(file)
        os.mkdir(file)
        check("a directory where the file should be (a read error, not absent): unknown", cs.read_sessions(file, proc=proc) is None)
        os.rmdir(file)

        print("j68 (fabric-coordinator REPLY 01a11ec9-b9e8, after #170): an unreadable file is said as `unreadable`")
        write({})
        posts, logs, t = [], [], [0.0]
        w = cs.StateWatcher(address="h/x", post=posts.append, file=file, proc=proc, now=lambda: t[0], heartbeat_ms=60_000, log=logs.append)
        check("a readable file is posted", w.tick() is True and posts[-1]["sessions"] == [])
        raw("{broken")
        t[0] += 2000
        check("the file broken: `unreadable` is posted, never a wrong none", w.tick() is True and len(posts) == 2 and posts[-1]["sessions"] == "unreadable")
        t[0] += 2000
        check("a tick 2 s later posts nothing", w.tick() is False and len(posts) == 2)
        t[0] += 60_000
        check("the heartbeat says it again", w.tick() is True and len(posts) == 3 and posts[-1]["sessions"] == "unreadable")
        raw('{"sessions": {}}')
        t[0] += 2000
        check("readable again: posted at once", w.tick() is True and posts[-1]["sessions"] == [])
        check("the log holds exactly two lines, down and back",
              logs == [f"{file} cannot be read; its sessions said as unreadable", f"{file} is readable again"], logs)
        raw("{broken")
        t[0] += 1000
        check("broken again: said at once", w.tick() is True and posts[-1]["sessions"] == "unreadable")
        raw('{"sessions": {}}')
        t[0] += 2000
        check("readable 3 s later: posted at once", w.tick() is True and posts[-1]["sessions"] == [])
        raw("{broken")
        posts2 = []
        w2 = cs.StateWatcher(address="h/x", post=posts2.append, file=file, proc=proc, now=lambda: 0.0, log=lambda m: None)
        check("a watcher that starts on a broken file says `unreadable` at once", w2.tick() is True and posts2[-1]["sessions"] == "unreadable")

        print("what a readable file may hold (review of 0306aa27)")
        raw('{"sessions": {"big": {"state": "idle", "since": "2026-10-08T11:59:00Z", "pid": 1' + "0" * 400 + '}}}')
        posts3 = []
        w3 = cs.StateWatcher(address="h/x", post=posts3.append, file=file, proc=proc, now=lambda: now, log=lambda m: None)
        check("a pid past the largest double is no integer, as Number.isInteger says; the record is posted",
              w3.tick() is True and posts3[-1]["sessions"] == [{"session": "big", "state": "idle", "since": "2026-10-08T11:59:00Z"}], posts3)
        posts4 = []
        w4 = cs.StateWatcher(address="h/x", post=posts4.append, file=file, proc=proc, now=lambda: 1760000000999.9996, log=lambda m: None)
        w4.tick()
        check("ts is the instant's whole milliseconds, never a second ahead", posts4[-1]["ts"] == "2025-10-09T08:53:20.999Z", posts4[-1:])

        print("sessions.test.mjs: when the watcher posts")
        binding = os.path.join(os.environ["AGENT_FABRIC_STATE_DIR"], "agents", AGENT, "binding.json")
        os.makedirs(os.path.dirname(binding))
        with open(binding, "w") as fh:
            json.dump({"role": "backend-dev", "project": "gzapp", "session": "s", "working_copy": "/home/x/projects/private-wc", "pid": 31337}, fh)
        os.remove(file)
        posts, t = [], [1_000_000.0]
        w = cs.StateWatcher(address="h/x", post=posts.append, file=file, agent=AGENT, proc=proc, now=lambda: t[0],
                            heartbeat_ms=60_000, log=lambda m: None, disk_low=lambda: None)      # not this host's disk (j206)
        check("the first tick says what there is", w.tick() is True)
        check("...a State, the binding's role and project",
              posts[0] == {"v": 1, "kind": "state", "from": "h/x", "ts": "1970-01-01T00:16:40.000Z", "sessions": [], "role": "backend-dev",
                           "project": "gzapp"}, posts[0])
        t[0] += 2000
        check("nothing changed: nothing posted", w.tick() is False)
        write({"s": {"state": "working", "since": "x", "pid": 100, "start": 5000}})
        t[0] += 2000
        check("a new session", w.tick() is True and posts[1]["sessions"] == [{"session": "s", "state": "working", "since": "x"}])
        import shutil
        shutil.rmtree(os.path.join(proc, "100"))
        t[0] += 2000
        check("its process died: said, with no SessionEnd", w.tick() is True and posts[2]["sessions"] == [])
        with open(binding, "w") as fh:
            json.dump({"role": "web-dev", "project": "gzapp"}, fh)
        t[0] += 2000
        check("a rebind is a change", w.tick() is True)
        t[0] += 59_000
        check("...then nothing", w.tick() is False)
        t[0] += 2000
        check("the heartbeat re-says it", w.tick() is True and len(posts) == 5)
        said = json.dumps(posts)
        check("no path, no binding field but role and project, no process id or start time",
              not any(x in said for x in ("private-wc", "31337", '"pid"', '"start"', "5000")))
        fake_proc(proc, 100, 5000)

        print("sessions.test.mjs: a failed post, a post in flight")
        logs, posts, fail = [], [], [2]

        def flaky(r):
            if fail[0] > 0:
                fail[0] -= 1
                raise OSError("relay down")
            posts.append(r)
        w = cs.StateWatcher(address="h/x", post=flaky, file=file, proc=proc, log=logs.append)
        check("a failed post is retried", w.tick() is False and w.tick() is False and w.tick() is True and len(posts) == 1)
        check("...and said once: one line down, one back", len(logs) == 2, logs)
        calls = []

        def reentrant(r):
            calls.append(r)
            check("a tick while a post is in flight does nothing", w2.tick() is False)
        w2 = cs.StateWatcher(address="h/x", post=reentrant, file=file, proc=proc, log=lambda m: None)
        check("...and the first completes", w2.tick() is True and len(calls) == 1)

        print("sessions.test.mjs: waits_on")
        jobs = os.path.join(d, "jobs.json")
        A, B = "01a11a18-4728-7d8b-afd9-0edb2d30a59c", "01a11a19-0bea-70c7-b667-1e1e5a74dbe1"
        check("no list: none", cs.waits_on(jobs) == [])
        with open(jobs, "w") as fh:
            fh.write("{broken")
        check("unreadable: unknown, never none", cs.waits_on(jobs) is None)
        with open(jobs, "w") as fh:
            fh.write('{"jobs": 3}')
        check("not a job list: unknown", cs.waits_on(jobs) is None)
        with open(jobs, "w") as fh:
            json.dump({"jobs": [{"id": "j1", "state": "blocked", "title": "secret title", "waits_on": B},
                                {"id": "j2", "state": "blocked", "title": "x", "waits_on": A},
                                {"id": "j3", "state": "queued", "title": "x", "waits_on": "01a11a20-0000-7000-8000-000000000000"},
                                {"id": "j4", "state": "blocked", "title": "x", "waits_on": "not an id; rm -rf"},
                                {"id": "j5", "state": "blocked", "title": "x", "blocked_on": "a reply"},
                                {"id": "j6", "state": "blocked", "title": "x", "waits_on": A},
                                {"id": "j7", "state": "blocked", "title": "x", "waits_on": A + "\n"}]}, fh)
        check("blocked, well-formed, de-duplicated, sorted (a trailing newline is no id)", cs.waits_on(jobs) == [A, B], cs.waits_on(jobs))
        posts, t = [], [0.0]
        w = cs.StateWatcher(address="h/x", post=posts.append, file=file, jobs=jobs, proc=proc, now=lambda: t[0], heartbeat_ms=60_000, log=lambda m: None)
        w.tick()
        check("the record carries them", posts[-1]["waits_on"] == [A, B])
        check("no title, no job id", "secret title" not in json.dumps(posts) and '"j1"' not in json.dumps(posts))
        with open(jobs, "w") as fh:
            json.dump({"jobs": [{"id": "j1", "state": "active", "title": "x", "waits_on": B}]}, fh)
        t[0] = 1
        check("a job unblocked is a change; waiting on nothing, the key is absent", w.tick() is True and "waits_on" not in posts[-1])
        with open(jobs, "w") as fh:
            json.dump({"jobs": [{"id": "j1", "state": "blocked", "title": "x", "waits_on": A}]}, fh)
        posts, logs, t = [], [], [0.0]
        w = cs.StateWatcher(address="h/x", post=posts.append, file=file, jobs=jobs, proc=proc, now=lambda: t[0], heartbeat_ms=60_000, log=logs.append)
        w.tick()
        with open(jobs, "w") as fh:
            fh.write("{broken")
        t[0] = 61_000
        w.tick()
        t[0] = 122_000
        w.tick()
        check("an unreadable job list keeps the waits_on last said", [p.get("waits_on") for p in posts] == [[A], [A], [A]])
        check("...and is logged once", len([m for m in logs if "cannot be read" in m]) == 1, logs)
        os.remove(jobs)
        t[0] = 123_000
        check("no list at all waits on nothing", w.tick() is True and "waits_on" not in posts[-1])

        print("sessions.test.mjs: the record")
        check("a role and project it does not have are left out",
              cs.state_record("h/x", {"sessions": [], "role": None, "project": None}, "t") == {"v": 1, "kind": "state", "from": "h/x", "ts": "t", "sessions": []})
        cfg = os.path.join(d, "claude")
        sid = "0f0e0d0c-1111-4222-8333-444455556666"
        with open(binding, "w") as fh:
            json.dump({"role": "python-dev", "project": "agent-fabric", "session": sid, "working_copy": "/home/x/projects/private-wc"}, fh)
        write({})
        posts, t = [], [0.0]
        w = cs.StateWatcher(address="h/x", post=posts.append, file=file, agent=AGENT, proc=proc, now=lambda: t[0],
                            heartbeat_ms=60_000, log=lambda m: None, config_dir=cfg)
        w.tick()
        check("the last session's id", posts[-1].get("last_session") == sid)
        check("...not resumable without a transcript", posts[-1].get("resumable") is False)
        os.makedirs(os.path.join(cfg, "projects", "-home-x-projects"))
        with open(os.path.join(cfg, "projects", "-home-x-projects", f"{sid}.jsonl"), "w") as fh:
            fh.write("{}\n")
        t[0] = 1
        w.tick()
        check("the transcript appeared: resumable, posted as a change", posts[-1].get("resumable") is True)
        check("no path leaves the account", "private-wc" not in json.dumps(posts) and "-home-x-projects" not in json.dumps(posts))
        os.makedirs(os.path.join(cfg, "etc"))
        with open(os.path.join(cfg, "etc", "x.jsonl"), "w") as fh:
            fh.write("{}\n")
        check("an id that is not one is never looked up", cs.transcript_exists("../../etc/x", cfg) is False)
        for bad in ("../../etc/x", "abc\u001b]0;t\u0007def", 42):
            with open(binding, "w") as fh:
                json.dump({"role": "python-dev", "project": "agent-fabric", "session": bad}, fh)
            t[0] += 1
            w.tick()
            check(f"a binding session {bad!r} is no session", "last_session" not in posts[-1] and "resumable" not in posts[-1])
        with open(binding, "wb") as fh:
            fh.write(b'{"role": "python-dev\xff", "project": "agent-fabric"}')
        t[0] += 1
        w.tick()
        check("a binding that is not UTF-8 binds nothing, as Node's fatal decode reads it",
              "role" not in posts[-1] and "project" not in posts[-1], posts[-1])
        for why, rec in (("another login's", {"agent": "someone-else", "role": "python-dev", "project": "agent-fabric"}),
                         ("another host's", {"host": "not-this-host", "role": "python-dev", "project": "agent-fabric"})):
            with open(binding, "w") as fh:
                json.dump(rec, fh)
            t[0] += 1
            w.tick()
            check(f"{why} binding binds nothing", "role" not in posts[-1] and "project" not in posts[-1] and "last_session" not in posts[-1], posts[-1])
        with open(binding, "w") as fh:
            json.dump({"host": socket.gethostname().split(".")[0], "agent": AGENT, "role": "python-dev", "project": "agent-fabric"}, fh)
        t[0] += 1
        w.tick()
        check("...and this host's, this login's own, binds (the positive control)", posts[-1].get("role") == "python-dev", posts[-1])
        check("no last session: neither field",
              cs.state_record("h/x", {"sessions": [], "role": None, "project": None, "last_session": None}, "t")
              == {"v": 1, "kind": "state", "from": "h/x", "ts": "t", "sessions": []})

    print("Date.parse, as Node reads it")
    cases = ["2026-10-08T12:00:00Z", "2026-10-08T12:00:00.123Z", "2026-10-08", "2026-02-29", "2026-10-08t12:00:00z", "-000001-01-01T00:00:00Z",
             "2026-10-08T12:00:00+02:00", "2026-10-08T24:00:00Z", "2026-13-01", "never", "", "2026-10-08T12:00",
             "+275760-09-13T00:00:00.000Z", "+275760-09-13T00:00:00.001Z", "+275761-01-01", "-271821-04-20T00:00:00Z", "-271821-04-19T23:59:59Z",
             "+275760-09-13T00:00"]
    r = subprocess.run(["node", "-e", "const c=JSON.parse(require('fs').readFileSync(0,'utf8'));"
                        "process.stdout.write(JSON.stringify(c.map(s=>{const t=Date.parse(s);return Number.isNaN(t)?'NaN':t;})))"],
                       input=json.dumps(cases), capture_output=True, text=True, timeout=60, env={**os.environ, "TZ": "Europe/Rome"})
    node = json.loads(r.stdout) if r.returncode == 0 else r.stderr
    saved = os.environ.get("TZ")
    os.environ["TZ"] = "Europe/Rome"
    import time as _t
    _t.tzset()
    mine = ["NaN" if math.isnan(cs.date_parse(c)) else cs.date_parse(c) for c in cases]
    if saved is None:
        os.environ.pop("TZ")
    else:
        os.environ["TZ"] = saved
    _t.tzset()
    check("date_parse is Date.parse on ISO strings and near-misses, TimeClip's bounds included (Europe/Rome)", mine == node,
          [x for x in zip(cases, node, mine) if x[1] != x[2]])
    check("a date in Arabic-Indic digits is not a time here", math.isnan(cs.date_parse("\u0662\u0660\u0662\u0666-10-08")))

    print("j83: ssh_client")
    with tempfile.TemporaryDirectory() as d:
        proc, state = os.path.join(d, "proc"), os.path.join(d, "state")
        os.makedirs(os.path.join(state, "ssh-clients"))
        # 500 (enter-ssh) -> 600 -> 700 (claude); 800 -> 900 has no record anywhere; 1000 -> 1100 has a garbage one.
        for pid, start, ppid in ((500, 1, 1), (600, 2, 500), (700, 3, 600), (800, 4, 1), (900, 5, 800), (1000, 6, 1), (1100, 7, 1000)):
            fake_proc(proc, pid, start, ppid=ppid)

        def record(pid, text):
            with open(os.path.join(state, "ssh-clients", str(pid)), "w") as fh:
                fh.write(text)
        record(500, "192.0.2.7 51234 22\n")
        record(1000, "not a client line\n")
        sfile = os.path.join(state, "session-state.json")
        with open(sfile, "w") as fh:
            json.dump({"sessions": {s: {"state": "idle", "since": "t", "pid": p, "start": st}
                                    for s, p, st in (("two-below", 700, 3), ("none", 900, 5), ("garbage", 1100, 7))}}, fh)
        rows = {r["session"]: r for r in cs.read_sessions(sfile, proc=proc)}
        check("two ancestors below a recorded pid: carries ssh_client", rows["two-below"].get("ssh_client") == {"addr": "192.0.2.7", "port": 51234}, rows["two-below"])
        check("no record: no ssh_client", "ssh_client" not in rows["none"], rows["none"])
        check("a garbage record: no ssh_client", "ssh_client" not in rows["garbage"], rows["garbage"])
        check("the recorded pid itself counts", cs.ssh_client(500, state, proc) == {"addr": "192.0.2.7", "port": 51234})
        record(500, "2001:db8::1 99999 22\n")
        check("a port out of range does not parse", cs.ssh_client(700, state, proc) is None)
        record(500, "192.0.2.7 51234 22\n")
        fake_proc(proc, 600, 2, ppid=700)      # a parent loop: the walk ends, it does not spin
        fake_proc(proc, 700, 3, ppid=600)
        fake_proc(proc, 600, 2, ppid=500)
        fake_proc(proc, 700, 3, ppid=600)
        record(600, "garbage\n")
        check("a garbage record on the nearer ancestor ends the walk: the farther valid one is not used", cs.ssh_client(700, state, proc) is None)
        os.remove(os.path.join(state, "ssh-clients", "600"))
        fake_proc(proc, 600, 2, ppid=700)
        check("a parent cycle ends the walk with none", cs.ssh_client(700, state, proc) is None)

    print("FleetDeck part 2: a session in the harness unit")
    # The deck's attach mode reads an agent's row from this stream alone (no process under its pane is the harness), so the
    # stream must keep posting for a session whose ancestry has no ssh at all: the unit's tree is
    # systemd -> server -> the pane's shell -> enter -> the launcher -> claude, with no enter-ssh and no ssh-clients record.
    with tempfile.TemporaryDirectory() as d:
        proc, state = os.path.join(d, "proc"), os.path.join(d, "state")
        os.makedirs(state)    # no ssh-clients directory at all: enter-ssh never ran on this account
        for pid, start, ppid in ((10, 1, 1), (11, 2, 10), (12, 3, 11), (13, 4, 12), (14, 5, 13)):
            fake_proc(proc, pid, start, ppid=ppid)
        fake_proc(proc, 14, 5, comm="claude", ppid=13)
        sfile = os.path.join(state, "session-state.json")

        def say(sessions):
            with open(sfile, "w") as fh:
                json.dump({"sessions": sessions}, fh)
        say({"unit-1": {"state": "working", "since": "2026-10-30T10:00:00.000Z", "pid": 14, "start": 5}})
        rows = cs.read_sessions(sfile, proc=proc)
        check("the session in the unit is read, alive, with no ssh_client", rows is not None and [r["session"] for r in rows] == ["unit-1"]
              and "ssh_client" not in rows[0], rows)
        t, posts = [1_000_000.0], []
        w = cs.StateWatcher(address="h/acct", post=posts.append, file=sfile, proc=proc, now=lambda: t[0], heartbeat_ms=60_000, log=lambda m: None)
        check("the first tick posts a state record naming the session", w.tick() is True and len(posts) == 1
              and posts[0]["kind"] == "state" and posts[0]["from"] == "h/acct" and [x["session"] for x in posts[0]["sessions"]] == ["unit-1"], posts)
        check("an unchanged state is not re-posted before the heartbeat", w.tick() is False and len(posts) == 1)
        t[0] += 60_001
        check("…and is posted again at the heartbeat, so a deck that attaches later still reads a fresh row", w.tick() is True and len(posts) == 2, posts)
        say({"unit-1": {"state": "idle", "since": "2026-10-30T10:05:00.000Z", "pid": 14, "start": 5}})
        check("a change in the unit's session is posted at once", w.tick() is True and posts[-1]["sessions"][0]["state"] == "idle", posts[-1])
        check("positive control: the same tree under an enter-ssh record carries ssh_client, so its absence above is the ancestry's",
              (os.makedirs(os.path.join(state, "ssh-clients")), open(os.path.join(state, "ssh-clients", "11"), "w").write("192.0.2.7 51234 22\n"))[1] > 0
              and cs.ssh_client(14, state, proc) == {"addr": "192.0.2.7", "port": 51234})

    print(f"\n{'FAILED' if fails else 'all passed'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
