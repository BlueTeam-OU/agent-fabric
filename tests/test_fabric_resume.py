#!/usr/bin/env python3
"""bin/fabric-resume (tools/fabric/resume.py) in a scratch account: the
binding's session resumed in the directory its transcript names; a fresh
start said, in the working copy, when there is no session, no transcript
or no directory; refused inside a session; the launcher run with the
account's last provider (unless the caller names one), the caller's own
arguments, then --resume <id> (or nothing). Never a second session: any
live session in the account's session state refuses a resume and a fresh
start alike, a dead or reused pid does not, nor an entry with no process
older than 20 min; resume.lock held by another
process refuses, naming its pid, and the launcher it execs holds it;
--print takes none."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHIM = os.path.join(HERE, "bin", "fabric-resume")
SID = "0f0e0d0c-1111-4222-8333-444455556666"


def start_of(pid: int) -> int:
    raw = open(f"/proc/{pid}/stat").read()
    return int(raw[raw.rindex(")") + 2:].split()[19])


def never_second(check, run, bind, transcript, bdir: str, tmp: str, env: dict, session_dir: str) -> None:
    """The refusal and the lock (docs/fleet-deck/tab-states.md)."""
    states = os.path.join(bdir, "session-state.json")
    lock = os.path.join(bdir, "resume.lock")
    other = "aaaabbbb-1111-4222-8333-444455556666"

    def sessions(doc) -> None:
        with open(states, "w") as f:
            f.write(doc if isinstance(doc, str) else json.dumps({"sessions": doc}))

    os.makedirs(os.path.join(session_dir, ".git"), exist_ok=True)   # a git copy: the only kind a resume starts in outside ~/projects
    bind(SID)
    transcript(session_dir)
    sleeper = subprocess.Popen(["sleep", "300"])
    try:
        sessions({other: {"state": "working", "since": "x", "pid": sleeper.pid, "start": start_of(sleeper.pid)}})
        r = run()
        check("a live session that is not the binding's: a resume refused, exit 3, naming it",
              r.returncode == 3 and f"refused: session {other} is alive" in r.stderr, (r.returncode, r.stderr))
        bind(None)
        r = run()
        check("…and a fresh start refused alike", r.returncode == 3 and other in r.stderr, (r.returncode, r.stderr))
        r = run("--print")
        check("…said the same under --print", r.returncode == 3 and other in r.stderr and not r.stdout,
              (r.returncode, r.stdout, r.stderr))
        bind(SID)
        sessions({other: {"state": "idle", "since": "x", "pid": sleeper.pid, "start": start_of(sleeper.pid) + 1}})
        r = run("--print")
        check("a pid alive with another start time is a reused pid: no session", r.returncode == 0, r.stderr)
        def ago(minutes: int) -> str:
            return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - minutes * 60))
        sessions({other: {"state": "idle", "since": ago(5), "pid": None, "start": None}})
        r = run("--print")
        check("an entry that records no process, within 20 min of its since: counted", r.returncode == 3
              and other in r.stderr, (r.returncode, r.stderr))
        sessions({other: {"state": "idle", "since": ago(25)}})
        r = run("--print")
        check("…older than that: not counted, and said, naming it", r.returncode == 0
              and f"session {other} records no process and its state is older than 20 min; not counted" in r.stderr,
              (r.returncode, r.stderr))
        sessions({other: {"state": "idle", "since": "x"}})
        check("…a since that is not a time: not counted", run("--print").returncode == 0)
        sessions({other: {"state": "gone-ish", "since": "x", "pid": sleeper.pid, "start": start_of(sleeper.pid)}})
        check("an entry in no known state is no session", run("--print").returncode == 0)
        for shape in ("[]", "{}", '{"sessions": []}'):
            sessions(shape)
            r = run("--print")
            check(f"a session state of another shape ({shape}) refuses, never reads as none",
                  r.returncode == 3 and "not the session-state hook's shape" in r.stderr, (r.returncode, r.stderr))
        sessions("{torn")
        r = run("--print")
        check("a session state that cannot be read refuses: unknown is never none",
              r.returncode == 3 and "cannot be read" in r.stderr, (r.returncode, r.stderr))
    finally:
        sleeper.kill()
        sleeper.wait()
    sessions({other: {"state": "working", "since": "x", "pid": sleeper.pid, "start": 1}})
    r = run("--print")
    check("a dead pid record does not count", r.returncode == 0 and "--resume" in r.stdout, (r.returncode, r.stderr))
    os.remove(states)

    # A child holds the lock as a running launcher would.
    holder = subprocess.Popen([sys.executable, "-c", (
        "import fcntl,os,sys\n"
        "fd=os.open(sys.argv[1],os.O_RDWR|os.O_CREAT,0o600); fcntl.flock(fd,fcntl.LOCK_EX)\n"
        "print('held',flush=True); sys.stdin.read()"), lock],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        holder.stdout.readline()
        r = run()
        check("a held lock refuses, exit 3, naming the holder's pid",
              r.returncode == 3 and f"(pid {holder.pid})" in r.stderr, (r.returncode, r.stderr))
        r = run("--print")
        check("…said the same under --print, which takes none", r.returncode == 3 and f"pid {holder.pid}" in r.stderr,
              (r.returncode, r.stderr))
        r = run("--", "--print")
        check("…and under the launcher's own --print", r.returncode == 3, (r.returncode, r.stderr))
    finally:
        holder.stdin.close()
        holder.wait()
    # An older build wrote the last holder's pid into the file, its process gone:
    # the holder is named from /proc/locks, never from the file.
    gone = subprocess.Popen(["true"])
    gone.wait()
    with open(lock, "w") as f:
        f.write(f"{gone.pid}\n")
    holder = subprocess.Popen([sys.executable, "-c", (
        "import fcntl,os,sys\n"
        "fd=os.open(sys.argv[1],os.O_RDWR); fcntl.flock(fd,fcntl.LOCK_EX)\n"
        "print('held',flush=True); sys.stdin.read()"), lock],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        holder.stdout.readline()
        r = run()
        check("a pid left in the lock file is not believed: the holder is the one /proc/locks shows",
              r.returncode == 3 and f"(pid {holder.pid})" in r.stderr and str(gone.pid) not in r.stderr, r.stderr)
    finally:
        holder.stdin.close()
        holder.wait()

    # The launcher it execs: is the descriptor open there, and locked?
    seen = os.path.join(tmp, "lock-seen")
    stub = os.path.join(tmp, "launch-lock")
    with open(stub, "w") as f:
        f.write(f"#!{sys.executable}\n" + (
            "import fcntl,json,os,sys\n"
            "lock=sys.argv[0] and os.environ['LOCK']\n"
            "fds=[int(d) for d in os.listdir('/proc/self/fd') if os.path.realpath(f'/proc/self/fd/{d}')==lock]\n"
            "locked,written=False,None\n"
            "if os.path.exists(lock):\n"
            "    probe=os.open(lock,os.O_RDONLY); written=open(lock).read().strip()\n"
            "    try:\n        fcntl.flock(probe,fcntl.LOCK_EX|fcntl.LOCK_NB)\n"
            "    except BlockingIOError:\n        locked=True\n"
            "json.dump({'fds':fds,'locked':locked,'pid':os.getpid(),'written':written,"
            "'args':sys.argv[1:]},open(os.environ['SEEN'],'w'))\n"))
    os.chmod(stub, 0o755)
    os.remove(lock)
    r = run(AGENT_FABRIC_RESUME_LAUNCHER=stub, LOCK=os.path.realpath(lock), SEEN=seen)
    got = json.load(open(seen)) if os.path.exists(seen) else {}
    check("the exec'd launcher has the lock open and held, nothing written into it",
          r.returncode == 0 and len(got.get("fds", [])) == 1 and got.get("locked") is True
          and got.get("written") == "", (r.returncode, r.stderr, got))
    check("…and the lock goes with it", run("--print").returncode == 0)
    os.remove(seen)
    os.remove(lock)
    r = run("--", "--print", AGENT_FABRIC_RESUME_LAUNCHER=stub, LOCK=os.path.realpath(lock), SEEN=seen)
    got = json.load(open(seen)) if os.path.exists(seen) else {}
    check("--print passed to the launcher: no lock taken", r.returncode == 0 and "--print" in got.get("args", [])
          and not got.get("fds") and not os.path.exists(lock), (r.returncode, r.stderr, got))
    r = run("--print")
    check("--print: no lock taken", r.returncode == 0 and not os.path.exists(lock), (r.returncode, r.stderr))
    if os.path.exists(seen):
        os.remove(seen)


def bound(role: str | None):
    import identity
    return identity.BindingRecord(file="", present=role is not None, role=role, project=None, working_copy=None)


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    with tempfile.TemporaryDirectory(prefix="test_fabric_resume.") as tmp:
        state, cfg, wc, ran = (os.path.join(tmp, n) for n in ("state", "claude", "wc", "launched"))
        # A folder a resume may start in is under ~/projects or in a git copy (ADR-009 rule 4, A 2026-12-15): the fixtures' are
        # git copies, and HOME and TMPDIR are the test's own, since a run from a session's scratch would otherwise place every fixture
        # under the session's TMPDIR, which no resume starts in.
        os.makedirs(os.path.join(wc, ".git"))
        agent = subprocess.run(["id", "-un"], capture_output=True, text=True, check=True).stdout.strip()
        host = subprocess.run(["hostname", "-s"], capture_output=True, text=True, check=True).stdout.strip()
        bdir = os.path.join(state, "agents", agent)
        os.makedirs(bdir)

        def bind(session: str | None, working_copy: str = wc) -> None:
            with open(os.path.join(bdir, "binding.json"), "w") as f:
                json.dump({"agent": agent, "host": host, "updated_at": "x", "role": "python-dev",
                           "working_copy": working_copy, "session": session}, f)

        def transcript(cwd: str) -> None:
            d = os.path.join(cfg, "projects", "-slug")
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, f"{SID}.jsonl"), "w") as f:
                f.write(json.dumps({"type": "summary"}) + "\n" + json.dumps({"type": "user", "cwd": cwd}) + "\n")

        stub = os.path.join(tmp, "launch")
        with open(stub, "w") as f:
            f.write(f'#!/bin/sh\nprintf "%s|%s\\n" "$PWD" "$*" > "{ran}"\n')
        os.chmod(stub, 0o755)
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CONFIG_DIR")
               and not k.startswith(("AGENT_FABRIC_", "GITHUB_"))}
        # The live routing/profiles.json names a launch_provider for some
        # logins: the subprocess runs read a fixture with none, so the result
        # never depends on which login runs the suite (review of the branch).
        noprof = os.path.join(tmp, "profiles-none.json")
        with open(noprof, "w") as f:
            json.dump({"version": 1, "defaults": {}}, f)
        env.update(AGENT_FABRIC_STATE_DIR=state, CLAUDE_CONFIG_DIR=cfg, AGENT_FABRIC_RESUME_LAUNCHER=stub,
                   AGENT_FABRIC_PYTHON=sys.executable, AGENT_FABRIC_RESUME_PROFILES=noprof,
                   HOME=tmp, TMPDIR=os.path.join(tmp, "scratch"))

        def run(*args: str, **extra: str) -> subprocess.CompletedProcess:
            return subprocess.run(["bash", SHIM, *args], env={**env, **extra}, capture_output=True, text=True,
                                  timeout=60)

        bind(SID)
        session_dir = os.path.join(tmp, "launched-from")
        os.makedirs(os.path.join(session_dir, ".git"))
        transcript(session_dir)
        r = run("--print")
        check("a session with its transcript: resumed where it ran", r.returncode == 0
              and r.stdout.strip() == f"resuming session {SID} in {session_dir}: --resume {SID}", r.stdout + r.stderr)
        marker = os.path.join(bdir, "restart.json")

        def keep(doc: dict | None) -> None:
            if doc is None:
                if os.path.exists(marker):
                    os.remove(marker)
                return
            with open(marker, "w") as f:
                json.dump(doc, f)
        kept = {"requested_at": "2026-12-09T20:15:00Z", "piece": "a fresh session", "status": "done", "fresh": True,
                "job": "j397", "note": "PR merged", "session": SID}
        keep(kept)
        r = run("--print")
        check("a fresh start kept for the bound session: started fresh for the job, never --resume, and said",
              r.returncode == 0 and "--resume" not in r.stdout and f"starting job j397 fresh in {wc}, not resuming it" in r.stdout
              and r.stdout.startswith(f"session {SID} finished its job"), r.stdout + r.stderr)
        r = run()
        launched = open(ran).read()
        check("…the launcher it execs, in that directory, gets neither --resume nor --fresh (it reads the marker)",
              r.returncode == 0 and launched.startswith(f"{wc}|") and "--resume" not in launched and "--fresh" not in launched,
              launched + r.stderr)
        for label, doc in (("another session's", {**kept, "session": "aaaabbbb-1111-4222-8333-444455556666"}),
                           ("fabric-fresh's own, naming no session", {k: v for k, v in kept.items() if k != "session"}),
                           ("one that is not fresh", {**kept, "fresh": False}),
                           ("one that says fresh as a string", {**kept, "fresh": "true"})):
            keep(doc)
            r = run("--print")
            check(f"positive control: {label} marker is today's behaviour, the session resumed",
                  r.returncode == 0 and f"--resume {SID}" in r.stdout and "finished its job" not in r.stdout, r.stdout + r.stderr)
        for label, doc in (("a job that is not a job id", {**kept, "job": "--help"}), ("an escape byte in the job", {**kept, "job": "j1\x1b[2J"}),
                           ("a C1 byte in the note", {**kept, "note": "x\u009b"})):
            keep(doc)
            r = run("--print")
            check(f"{label}: started fresh, not resumed, the marker's text never printed",
                  r.returncode == 0 and "--resume" not in r.stdout and "starting a fresh session fresh" in r.stdout
                  and "--help" not in r.stdout and "\x1b" not in r.stdout, r.stdout + r.stderr)
        keep({**kept, "job": "j397:", "note": "a\nb"})
        r = run("--print")
        check("a job and note the launcher normalises (':' dropped, whitespace collapsed) are announced as it will pass them on",
              r.returncode == 0 and "starting job j397 fresh" in r.stdout, r.stdout + r.stderr)
        keep(None)
        r = run("--print")
        check("…and with no marker, today's behaviour", r.returncode == 0 and f"--resume {SID}" in r.stdout, r.stdout + r.stderr)
        withprof = os.path.join(tmp, "profiles-role.json")
        with open(withprof, "w") as f:
            json.dump({"version": 1, "defaults": {}, "roles": {"python-dev": {"launch_provider": "openrouter"}}}, f)
        r = run("--print", AGENT_FABRIC_RESUME_PROFILES=withprof)
        check("no launch on record: the profile's launch_provider for the binding's role",
              r.stdout.strip().endswith(f": --provider openrouter --resume {SID}"), r.stdout + r.stderr)
        with open(os.path.join(bdir, "launch-provider.json"), "w") as f:
            json.dump({"provider": "anthropic"}, f)
        run()
        line = open(ran).read().strip() if os.path.exists(ran) else ""
        check("…on the provider the account last launched on, not the launcher's default",
              line == f"{session_dir}|--provider anthropic --resume {SID}", line)
        r = run("--", "--provider=openrouter")
        line = open(ran).read().strip() if os.path.exists(ran) else ""
        check("…unless the caller names one", line == f"{session_dir}|--provider=openrouter --resume {SID}", line)
        r = run("--", "--provider", "anthropic")
        line = open(ran).read().strip() if os.path.exists(ran) else ""
        check("…the launcher runs there, the caller's arguments first, then --resume <id>",
              r.returncode == 0 and line == f"{session_dir}|--provider anthropic --resume {SID}", line or r.stderr)

        shutil.rmtree(session_dir)
        r = run("--print")
        check("its directory gone: a fresh start in the working copy, said",
              f"directory is gone, or not this account's; starting fresh in {wc}" in r.stdout, r.stdout)
        os.remove(os.path.join(cfg, "projects", "-slug", f"{SID}.jsonl"))
        r = run("--print")
        check("no transcript: a fresh start, said", f"no transcript of session {SID}" in r.stdout, r.stdout)
        os.remove(ran)
        r = run()
        line = open(ran).read().strip() if os.path.exists(ran) else ""
        check("…and the launcher runs with no --resume, in the working copy", line == f"{wc}|--provider anthropic", line)
        bind(None)
        check("no session recorded: a fresh start, said", "no session recorded" in run("--print").stdout)
        # Planted where an unchecked id would reach: projects/-slug/../../etc/x.jsonl.
        os.makedirs(os.path.join(cfg, "etc"))
        with open(os.path.join(cfg, "etc", "x.jsonl"), "w") as f:
            f.write(json.dumps({"type": "user", "cwd": wc}) + "\n")
        for bad in ("../../etc/x", "abc\x1b]0;t\x07def", 42):
            bind(bad)  # type: ignore[arg-type]
            r = run("--print")
            check(f"a binding session {bad!r} is no session, never a path", "no session recorded" in r.stdout
                  and "--resume" not in r.stdout, r.stdout)
        never_second(check, run, bind, transcript, bdir, tmp, env, os.path.join(tmp, "launched-from"))
        r = run("--print", CLAUDECODE="1")
        check("inside a session: refused, exit 2", r.returncode == 2 and "not inside a session" in r.stderr, r.stderr)
        r = run("--bogus")
        check("an unknown argument: exit 2", r.returncode == 2, r.stderr)

        # A first launch (no launch-provider.json): the profile's
        # launch_provider, the agent's layer before the role's before the
        # defaults'; an unknown value or an unreadable file is none.
        sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
        import resume

        # own_dir: a directory another uid owns is no place to resume in.
        # Another owner cannot be made without root, so the uid this
        # process claims is moved instead.
        check("own_dir: a directory this account owns", resume.own_dir(tmp))
        with mock.patch.object(resume.os, "getuid", lambda: os.stat(tmp).st_uid + 1):
            check("…not one another uid owns", not resume.own_dir(tmp))
        check("…not a file", not resume.own_dir(os.path.join(bdir, "binding.json")))
        check("…not a path that is gone", not resume.own_dir(os.path.join(tmp, "gone")))

        # The fallback applies the same predicate: with the transcript's
        # directory and the working copy both rejected, and home too, nothing
        # is planned (positive control: the same binding plans when owned).
        bind(SID)
        transcript(wc)
        saved = {k: os.environ.get(k) for k in ("HOME", "AGENT_FABRIC_STATE_DIR", "CLAUDE_CONFIG_DIR", "TMPDIR", "CLAUDE_CODE_TMPDIR")}
        os.environ.update(HOME=tmp, AGENT_FABRIC_STATE_DIR=state, CLAUDE_CONFIG_DIR=cfg, TMPDIR=os.path.join(tmp, "scratch"))
        os.environ.pop("CLAUDE_CODE_TMPDIR", None)
        try:
            check("control: owned working copy plans a resume there",
                  resume.plan()[0] == ["--resume", SID] and resume.plan()[1] == wc)
            # The working copy not ours but home is: the fresh start goes to home, said.
            real_own = resume.own_dir
            with mock.patch.object(resume, "own_dir", lambda d: d != wc and real_own(d)):
                bind(None)
                suffix, start, said = resume.plan()
            check("working copy rejected, home accepted: a fresh start in home, said",
                  suffix == [] and start == tmp and f"starting fresh in {tmp}" in said, (suffix, start, said))
            # The binding's working copy is gone (a removed worktree): ~/projects, when owned, is the fresh start, before home.
            gone_wc = os.path.join(tmp, "removed-worktree")
            bind(None, working_copy=gone_wc)
            check("working copy gone, no ~/projects: a fresh start in home, said",
                  resume.plan()[:2] == ([], tmp), resume.plan())
            os.mkdir(os.path.join(tmp, "projects"))
            suffix, start, said = resume.plan()
            check("working copy gone, ~/projects owned: a fresh start in ~/projects, not home, said",
                  suffix == [] and start == os.path.join(tmp, "projects") and f"starting fresh in {start}" in said, (suffix, start, said))
            # A binding that names no working copy: ~/projects, then home, as before.
            bind(None, working_copy=None)
            check("no working copy named, ~/projects owned: a fresh start in ~/projects",
                  resume.plan()[:2] == ([], os.path.join(tmp, "projects")), resume.plan())
            os.rmdir(os.path.join(tmp, "projects"))
            bind(SID)
            with mock.patch.object(resume.os, "getuid", lambda: os.stat(tmp).st_uid + 1):
                try:
                    resume.plan()
                    refused = ""
                except resume.Refused as exc:
                    refused = str(exc)
            check("transcript dir, working copy and home all not ours: refused, no fresh launch there",
                  "nowhere to start" in refused, refused)
            # Whole items: home is a prefix of the other two paths, so a substring test
            # would pass with home missing from the list.
            listed = refused.partition("none of ")[2].partition(" is a directory")[0].split(", ")
            check("…and names every directory it tried, each as a whole item",
                  listed == [wc, os.path.join(tmp, "projects"), tmp], listed)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

        root = os.path.join(tmp, "fabric")
        os.makedirs(os.path.join(root, "routing"))

        def profiles(doc) -> None:
            with open(os.path.join(root, "routing", "profiles.json"), "w") as f:
                f.write(doc if isinstance(doc, str) else json.dumps(doc))
        real = os.environ.get("AGENT_FABRIC_OPERATOR")
        os.environ["AGENT_FABRIC_OPERATOR"] = root
        # Under a suite the live path reads nothing (resume.SUITE_MARKER): the fixture is named.
        real_profiles = os.environ.get("AGENT_FABRIC_RESUME_PROFILES")
        os.environ["AGENT_FABRIC_RESUME_PROFILES"] = os.path.join(root, "routing", "profiles.json")
        try:
            profiles({"defaults": {"launch_provider": "openrouter"}, "roles": {"python-dev": {"launch_provider": "anthropic"}},
                      "agents": {"pd-x": {"launch_provider": "openrouter"}}})
            check("the agent's layer first", resume.profile_provider("pd-x", "python-dev") == "openrouter")
            check("…then the role's", resume.profile_provider("pd-y", "python-dev") == "anthropic")
            check("…then the defaults'", resume.profile_provider("pd-y", "web-dev") == "openrouter")
            last, who = resume.install_agent_files.last_launch_provider, resume.identity.current_agent
            transport = resume.last_launch_transport   # else the running account's own launch-provider.json answers
            try:
                resume.last_launch_transport = lambda: ""
                resume.identity.current_agent = lambda: "pd-x"
                resume.install_agent_files.last_launch_provider = lambda: None
                check("a first launch takes the profile's provider",
                      resume.provider_args([], bound("python-dev")) == ["--provider", "openrouter"])
                resume.install_agent_files.last_launch_provider = lambda: "anthropic"
                check("…the agent's own layer outranks a recorded launch (the declared choice, not the memory)",
                      resume.provider_args([], bound("python-dev")) == ["--provider", "openrouter"])
                resume.identity.current_agent = lambda: "pd-y"
                resume.install_agent_files.last_launch_provider = lambda: "openrouter"
                check("…an agent with no layer of its own keeps its record over the role's",
                      resume.provider_args([], bound("python-dev")) == ["--provider", "openrouter"])
                resume.install_agent_files.last_launch_provider = lambda: "anthropic"
                check("…and over the defaults'", resume.provider_args([], bound("web-dev")) == ["--provider", "anthropic"])
                resume.install_agent_files.last_launch_provider = lambda: None
                check("…with no record, the role's", resume.provider_args([], bound("python-dev")) == ["--provider", "anthropic"])
                resume.identity.current_agent = lambda: "pd-x"
                check("…and the caller's --provider over both", resume.provider_args(["--provider", "x"], bound(None)) == [])
                # A declaration of anthropic names the column; the record's transport is how it is reached.
                profiles({"agents": {"pd-x": {"launch_provider": "anthropic"}}})
                resume.install_agent_files.last_launch_provider = lambda: "anthropic"
                resume.last_launch_transport = lambda: "gateway"
                check("anthropic declared, anthropic over the gateway on record: gateway",
                      resume.provider_args([], bound(None)) == ["--provider", "gateway"])
                resume.last_launch_transport = lambda: ""
                check("…plain anthropic on record: anthropic", resume.provider_args([], bound(None)) == ["--provider", "anthropic"])
                profiles({"agents": {"pd-x": {"launch_provider": "openrouter"}}})
                resume.last_launch_transport = lambda: "gateway"
                check("…a declaration of openrouter is not turned into the gateway",
                      resume.provider_args([], bound(None)) == ["--provider", "openrouter"])
                # The restart path: the original arguments, the declaration in place of their provider.
                resume.last_launch_transport = lambda: ""
                profiles({"agents": {"pd-x": {"launch_provider": "anthropic"}}})
                w = resume.with_declared_provider
                check("restart: the declared provider replaces the original's",
                      w(["--provider", "openrouter", "-p", "x"]) == ["--provider", "anthropic", "-p", "x"])
                check("restart: …spelled with =", w(["--provider=openrouter", "-p"]) == ["--provider=anthropic", "-p"])
                check("restart: …the same provider is left as it is", w(["--provider", "anthropic"]) == ["--provider", "anthropic"])
                check("restart: …none given, the launcher's default openrouter is not it, so it is put in front",
                      w(["-p", "x"]) == ["--provider", "anthropic", "-p", "x"])
                resume.last_launch_transport = lambda: "gateway"
                check("restart: …declared anthropic over a gateway record: gateway",
                      w(["--provider", "anthropic"]) == ["--provider", "gateway"])
                profiles({"agents": {"pd-x": {"launch_provider": "openrouter"}}})
                check("restart: …declared openrouter, none given, is the default already", w(["-p"]) == ["-p"])
                profiles({"roles": {"python-dev": {"launch_provider": "anthropic"}}})
                check("restart: no agent-layer declaration keeps the original's provider (a role's does not count)",
                      w(["--provider", "openrouter", "-p"]) == ["--provider", "openrouter", "-p"])
            finally:
                resume.install_agent_files.last_launch_provider, resume.identity.current_agent = last, who
                resume.last_launch_transport = transport
            profiles({"defaults": {}, "agents": {"pd-x": {"launch_provider": "moon"}}})
            check("an unknown provider is none", resume.profile_provider("pd-x", None) is None)
            profiles("not json")
            check("an unreadable file is none", resume.profile_provider("pd-x", None) is None)
            for wrong in ([], {"agents": ["pd-x"]}, {"roles": "python-dev", "defaults": 3}):
                profiles(wrong)
                check(f"a file of the wrong shape is none, never a traceback ({json.dumps(wrong)})",
                      resume.profile_provider("pd-x", "python-dev") is None)
        finally:
            if real_profiles is None:
                os.environ.pop("AGENT_FABRIC_RESUME_PROFILES", None)
            else:
                os.environ["AGENT_FABRIC_RESUME_PROFILES"] = real_profiles
            if real is None:
                os.environ.pop("AGENT_FABRIC_OPERATOR", None)
            else:
                os.environ["AGENT_FABRIC_OPERATOR"] = real
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "fabric"))
    import resume as resume_mod
    # A transcript planted under the very name a `$` match lets through, so
    # only matching the id whole keeps it from being found.
    with tempfile.TemporaryDirectory(prefix="test_fabric_resume.nl.") as cfgdir:
        os.makedirs(os.path.join(cfgdir, "projects", "wc"))
        with open(os.path.join(cfgdir, "projects", "wc", "abcdefgh\n.jsonl"), "w") as fh:
            fh.write("{}\n")
        with open(os.path.join(cfgdir, "projects", "wc", "abcdefgh.jsonl"), "w") as fh:
            fh.write("{}\n")
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": cfgdir}):
            check("a session id with a trailing newline is no session id, its planted transcript never found",
                  resume_mod.transcript_of("abcdefgh\n") is None and resume_mod.transcript_of("abcdefgh") is not None)
    # F4 of #746: a session that moved folders has two cwd records; fabric-resume prints the folder the launcher uses.
    import launch
    with tempfile.TemporaryDirectory(prefix="test_fabric_resume.cwd.") as tmp:
        cfgdir = os.path.join(tmp, "cfg")
        first, last = os.path.join(tmp, "first"), os.path.join(tmp, "last")
        os.makedirs(os.path.join(cfgdir, "projects", "wc"))
        path = os.path.join(cfgdir, "projects", "wc", "abcdefgh.jsonl")
        with open(path, "w") as fh:
            fh.write(json.dumps({"cwd": first}) + "\n" + json.dumps({"type": "x"}) + "\n" + json.dumps({"cwd": last}) + "\n"
                     + json.dumps({"cwd": "relative"}) + "\n[1]\n")
        check("the transcript's latest absolute cwd is the folder, not its first",
              resume_mod.cwd_of(path) == last, resume_mod.cwd_of(path))
        check("resume.py and the launcher name the same folder for the same transcript",
              resume_mod.cwd_of(path) == launch.transcript_cwd(tmp, "abcdefgh", cfgdir) == last)
        # A long session's oldest record is outside the tail both read.
        with open(path, "w") as fh:
            fh.write(json.dumps({"cwd": first}) + "\n" + json.dumps({"pad": "x" * (1 << 20)}) + "\n")
        check("a transcript whose only cwd is beyond the tail is unknown to both, never the old folder",
              resume_mod.cwd_of(path) is None and launch.transcript_cwd(tmp, "abcdefgh", cfgdir) is None)

    # j1420: a resume never starts in a scratchpad (ADR-009 rule 4, A 2026-12-15): the newest folder the transcript names that
    # counts (under ~/projects or in a git copy, under no scratch root), else the binding's working copy, else ~/projects.
    with tempfile.TemporaryDirectory(prefix="test_fabric_resume.scratch.") as tmp:
        tmp = os.path.realpath(tmp)
        home, state, cfgdir = (os.path.join(tmp, n) for n in ("home", "state", "cfg"))
        projects = os.path.join(home, "projects")
        in_projects = os.path.join(projects, "copy")
        gitcopy = os.path.join(tmp, "elsewhere", "copy")
        gitdeeper = os.path.join(gitcopy, "sub", "dir")
        plain = os.path.join(tmp, "plain")     # outside ~/projects, in no git copy
        scratch = {"launcher": os.path.join(home, "agent-fabric-tmp", "claude-1", "sp"), "TMPDIR": os.path.join(tmp, "tmpdir", "sp"),
                   "CLAUDE_CODE_TMPDIR": os.path.join(tmp, "cct", "sp"), "claude-uid": os.path.join(tmp, "tmpdir", f"claude-{os.geteuid()}", "x", "sp")}
        for d in (in_projects, gitdeeper, plain, *scratch.values()):
            os.makedirs(d)
        os.mkdir(os.path.join(gitcopy, ".git"))
        agent = subprocess.run(["id", "-un"], capture_output=True, text=True, check=True).stdout.strip()
        host = subprocess.run(["hostname", "-s"], capture_output=True, text=True, check=True).stdout.strip()
        os.makedirs(os.path.join(state, "agents", agent))
        wc_dir = os.path.join(tmp, "wc")
        os.makedirs(wc_dir)

        def plan_for(cwds: list[str], **env: str) -> tuple[list[str], str, str]:
            with open(os.path.join(state, "agents", agent, "binding.json"), "w") as f:
                json.dump({"agent": agent, "host": host, "updated_at": "x", "role": "python-dev", "working_copy": wc_dir, "session": SID}, f)
            os.makedirs(os.path.join(cfgdir, "projects", "-s"), exist_ok=True)
            with open(os.path.join(cfgdir, "projects", "-s", f"{SID}.jsonl"), "w") as f:
                f.write("".join(json.dumps({"type": "user", "cwd": c}) + "\n" for c in cwds))
            base = {"HOME": home, "AGENT_FABRIC_STATE_DIR": state, "CLAUDE_CONFIG_DIR": cfgdir, "TMPDIR": os.path.join(tmp, "tmpdir"),
                    "CLAUDE_CODE_TMPDIR": os.path.join(tmp, "cct")}
            with mock.patch.dict(os.environ, {**base, **env}):
                return resume_mod.plan()

        for label, sp in scratch.items():
            suffix, start, said = plan_for([in_projects, sp])
            check(f"a transcript whose last folder is under the {label} scratch root resumes in the newest folder that counts",
                  suffix == ["--resume", SID] and start == in_projects and f"scratch folder {sp} skipped" in said, (suffix, start, said))
            suffix, start, said = plan_for([sp, sp])
            check(f"…all of it scratch ({label}): the session resumed from the binding's working copy, naming the scratch folder",
                  suffix == ["--resume", SID] and start == wc_dir and sp in said, (suffix, start, said))
        os.rmdir(wc_dir)
        suffix, start, said = plan_for([scratch["TMPDIR"]])
        check("…and with no working copy left, resumed from ~/projects", suffix == ["--resume", SID] and start == projects, (suffix, start, said))
        os.makedirs(wc_dir)
        check("a git copy outside ~/projects counts, at its root and below it",
              plan_for([gitdeeper])[1] == gitdeeper and plan_for([gitcopy])[1] == gitcopy)
        suffix, start, said = plan_for([plain])
        check("a folder outside ~/projects and in no git copy does not count: resumed from the working copy, said",
              suffix == ["--resume", SID] and start == wc_dir and f"{plain}, is neither" in said, (suffix, start, said))
        suffix, start, said = plan_for([os.path.join(tmp, "gone-folder")])
        check("positive control: a folder that is gone starts fresh in the working copy, as before, and says --fresh so that the "
              "launcher does not resume the session it has just said it leaves (PR 950 F1)",
              suffix == ["--fresh"] and start == wc_dir and "gone, or not this account's" in said, (suffix, start, said))
        gone_a, gone_b = os.path.join(projects, "gone-a"), os.path.join(projects, "gone-b")
        suffix, start, said = plan_for([gitcopy, gone_b, gone_a])
        check("two gone folders before the one picked are both named, not only the newest",
              start == gitcopy and f"{gone_a}, is gone or not this account's" in said and f"{gone_b}, is gone or not this account's" in said, (suffix, start, said))
        shutil.rmtree(wc_dir)
        shutil.rmtree(projects)
        try:
            plan_for([plain])
            refused = ""
        except resume_mod.Refused as exc:
            refused = str(exc)
        check("a folder the rule refused, with neither the working copy nor ~/projects ours: refused, never $HOME", "nowhere to resume" in refused, refused)
        os.makedirs(wc_dir)
        os.makedirs(in_projects)
        suffix, start, said = plan_for([gitdeeper, in_projects, plain])
        check("…positive control: the newest of several that count is taken", start == in_projects, (suffix, start, said))
        check("TMPDIR=$HOME does not reject ~/projects", plan_for([in_projects], TMPDIR=home, CLAUDE_CODE_TMPDIR=home)[1] == in_projects)
        check("a scratch root above ~/projects is no scratch root either", plan_for([in_projects], TMPDIR=tmp)[1] == in_projects)
        cwd0 = os.getcwd()
        os.chdir(projects)      # a relative root resolves against the cwd: TMPDIR=copy would otherwise make ~/projects/copy scratch
        try:
            check("a relative TMPDIR is no scratch root", plan_for([in_projects], TMPDIR="copy", CLAUDE_CODE_TMPDIR="copy")[1] == in_projects)
        finally:
            os.chdir(cwd0)
        suffix, start, said = plan_for([plain])
        check("a folder that is neither in ~/projects nor in a git copy is said so, not said gone",
              f"{plain}, is neither under ~/projects nor in a git working copy" in said, said)
        # fabric-resume and the launcher decide from one module; the same transcript must give the same folder in both, the
        # all-refused case included (a plan() that starts fresh would not resume there).
        bindfile = os.path.join(state, "agents", agent, "binding.json")
        with mock.patch.dict(os.environ, {"TMPDIR": os.path.join(tmp, "tmpdir"), "CLAUDE_CODE_TMPDIR": os.path.join(tmp, "cct")}):
            for cwds in ([in_projects, scratch["TMPDIR"]], [plain, gitdeeper], [scratch["launcher"]], [plain, scratch["launcher"]]):
                suffix, start, said = plan_for(cwds)
                with mock.patch.dict(os.environ, {"HOME": home}):
                    folder, _why = launch.launch_folder(home, home, ["--resume", SID], bindfile, cfgdir)
                check(f"fabric-resume and the launcher start the same transcript {[os.path.basename(c) for c in cwds]} in the same folder, resumed",
                      suffix == ["--resume", SID] and start == folder, (suffix, start, folder))
            import branches
            import resume_folder
            check("branches.py's claude-<uid> caches are among the scratch roots",
                  set(branches.claude_tmp_roots()) <= set(resume_folder.scratch_roots(home)), branches.claude_tmp_roots())
    print(f"\n{'all passed' if not fails else str(fails) + ' FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
