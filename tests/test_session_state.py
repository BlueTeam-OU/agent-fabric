#!/usr/bin/env python3
"""Tests for runtime/claude-code/hooks/session-state.py: which state each
hook event puts a session in, that the file changes only when a state
does, that an ended session leaves it, that nothing is printed and the
exit is 0 whatever the payload, against a scratch state directory."""
from __future__ import annotations

import fcntl
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(HERE, "runtime", "claude-code", "hooks", "session-state.py")
spec = importlib.util.spec_from_file_location("session_state", HOOK)
ss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ss)


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    cases = [
        ({"hook_event_name": "SessionStart"}, "idle"),
        ({"hook_event_name": "UserPromptSubmit"}, "working"),
        ({"hook_event_name": "PreToolUse"}, "working"),
        ({"hook_event_name": "PermissionRequest"}, "blocked"),
        ({"hook_event_name": "Notification", "notification_type": "permission_prompt"}, "blocked"),
        ({"hook_event_name": "Notification", "notification_type": "elicitation_dialog"}, "blocked"),
        ({"hook_event_name": "Notification", "notification_type": "agent_needs_input"}, "blocked"),
        ({"hook_event_name": "Notification", "notification_type": "idle_prompt"}, "idle"),
        ({"hook_event_name": "Notification", "notification_type": "auth_success"}, None),
        ({"hook_event_name": "Stop"}, "idle"),
        ({"hook_event_name": "SessionEnd"}, "gone"),
        ({"hook_event_name": "SubagentStop"}, None),
    ]
    P = (4242, 777)
    got = [(p, ss.state_of(p)) for p, _ in cases]
    check("each event's state", [g for _, g in got] == [w for _, w in cases], got)

    with tempfile.TemporaryDirectory() as tmp:
        def proc(pid: int, comm: str, ppid: int, start: int) -> None:
            os.makedirs(f"{tmp}/proc/{pid}", exist_ok=True)
            # Field 22 is the start time; the comm may hold spaces and parentheses.
            fields = ["S", str(ppid)] + ["0"] * 17 + [str(start)]
            open(f"{tmp}/proc/{pid}/stat", "w").write(f"{pid} ({comm}) " + " ".join(fields) + " 0 0\n")
        proc(1, "systemd", 0, 1)
        proc(50, "claude", 1, 4000)
        proc(60, "sh (x)", 50, 4100)
        proc(70, "python3", 60, 4200)
        proc(80, "bash", 1, 4300)
        proc(4242, "claude", 1, 777)
        proc(5151, "claude", 1, 888)
        PROC = f"{tmp}/proc"
        check("the harness is the nearest claude ancestor, with its start time", ss.harness(f"{tmp}/proc", 70) == (50, 4000),
              ss.harness(f"{tmp}/proc", 70))
        check("no claude ancestor: None", ss.harness(f"{tmp}/proc", 80) is None)
        check("a vanished process: None", ss.harness(f"{tmp}/proc", 99) is None)
        d = os.path.join(tmp, "agents", "x")
        f = os.path.join(d, ss.FILE)
        ev = lambda e, **k: {"session_id": "s1", "hook_event_name": e, **k}  # noqa: E731
        check("a start writes idle", ss.record(ev("SessionStart"), d, 0, P, PROC) is True
              and json.load(open(f))["sessions"]["s1"]["state"] == "idle")
        check("…the file is 0600", os.stat(f).st_mode & 0o777 == 0o600, oct(os.stat(f).st_mode))
        check("a prompt: working", ss.record(ev("UserPromptSubmit"), d, 1, P, PROC) is True
              and json.load(open(f))["sessions"]["s1"] == {"state": "working", "since": "1970-01-01T00:00:01Z", "pid": 4242, "start": 777})
        before = os.stat(f).st_mtime_ns
        check("tool calls while working write nothing", ss.record(ev("PreToolUse"), d, 2, P, PROC) is False
              and os.stat(f).st_mtime_ns == before)
        check("a permission prompt: blocked", ss.record(ev("Notification", notification_type="permission_prompt"), d, 3, P, PROC)
              and json.load(open(f))["sessions"]["s1"]["state"] == "blocked")
        ss.record({"session_id": "s2", "hook_event_name": "SessionStart"}, d, 4, P, PROC)
        check("two sessions kept apart", set(json.load(open(f))["sessions"]) == {"s1", "s2"})
        for sid in ("s1", "s2"):
            open(os.path.join(d, f"git-rules-{sid}.json"), "w").close()
        check("an ended session leaves the file", ss.record(ev("SessionEnd"), d, 5, P, PROC) is True
              and set(json.load(open(f))["sessions"]) == {"s2"})
        check("…and takes its git-rules note with it, not another session's",
              not os.path.exists(os.path.join(d, "git-rules-s1.json")) and os.path.exists(os.path.join(d, "git-rules-s2.json")))
        os.remove(os.path.join(d, "git-rules-s2.json"))
        check("an end for an unknown session writes nothing", ss.record(ev("SessionEnd"), d, 6, P, PROC) is False)
        check("no session id: nothing", ss.record({"hook_event_name": "Stop"}, d, 7, P, PROC) is False)
        with open(f, "w") as fh:
            fh.write("{broken")
        check("an unreadable file starts over", ss.record(ev("SessionStart"), d, 8, P, PROC) is True
              and json.load(open(f))["sessions"] == {"s1": {"state": "idle", "since": "1970-01-01T00:00:08Z", "pid": 4242, "start": 777}})
        check("a resumed session (same id, new process) is rewritten", ss.record(ev("SessionStart"), d, 9, (5151, 888), PROC) is True
              and json.load(open(f))["sessions"]["s1"]["pid"] == 5151)
        proc(6161, "claude", 1, 999)
        ss.record({"session_id": "s3", "hook_event_name": "SessionStart"}, d, 11, (6161, 999), PROC)
        shutil.rmtree(f"{PROC}/6161")
        open(os.path.join(d, "git-rules-s3.json"), "w").close()
        check("a killed session (no SessionEnd) is pruned when another session writes",
              ss.record(ev("UserPromptSubmit"), d, 12, (5151, 888), PROC) is True and "s3" not in json.load(open(f))["sessions"],
              json.load(open(f)))
        check("…and its git-rules note goes with it", not os.path.exists(os.path.join(d, "git-rules-s3.json")))
        # What each exit kind sent, read back on Claude Code 2.1.332 (2026-12-27, docs/live-checks/): /exit says
        # "prompt_input_exit"; a SIGTERM and a closed terminal say "other"; a SIGKILL sends nothing.
        def ends(sid: str, pid: int, reason: object, t: int) -> dict:
            proc(pid, "claude", 1, 4000 + pid)
            ss.record({"session_id": sid, "hook_event_name": "SessionStart"}, d, t, (pid, 4000 + pid), PROC)
            end = {"session_id": sid, "hook_event_name": "SessionEnd", "transcript_path": f"/x/{sid}.jsonl"}
            if reason is not None:
                end["reason"] = reason
            ss.record(end, d, t + 1, (pid, 4000 + pid), PROC)
            return json.load(open(f))["sessions"].get(sid)
        check("/exit (reason prompt_input_exit) removes the entry", ends("e1", 9101, "prompt_input_exit", 30) is None)
        kept = ends("e2", 9102, "other", 32)
        check("a SIGTERM's SessionEnd (reason other) keeps the entry, with the reason and the process it was",
              kept is not None and kept["ended"] == "other" and kept["pid"] == 9102 and kept["start"] == 4000 + 9102, kept)
        shutil.rmtree(f"{PROC}/9102")
        check("…the process then gone, as a SIGKILLed session's is", ss.alive(kept["pid"], kept["start"], PROC) is False)
        for reason in ("clear", "logout", "resume", "bypass_permissions_disabled"):
            check(f"the reason {reason} is the harness or the person ending it: removed", ends(f"e-{reason}", 9103, reason, 34) is None)
        check("a reason the harness has not named yet keeps the entry (a session wrongly kept is resumed once)",
              (ends("e3", 9104, "a-new-reason", 36) or {}).get("ended") == "a-new-reason")
        check("a SessionEnd with no reason removes it, as before", ends("e4", 9105, None, 38) is None)
        check("a reason that is not text removes it", ends("e5", 9106, 7, 40) is None)
        check("a long reason is cut, never stored whole", len((ends("e6", 9107, "x" * 500, 42) or {}).get("ended", "")) == 64)
        ss.record({"session_id": "e7", "hook_event_name": "SessionStart"}, d, 43, (None, None), PROC)
        ss.record({"session_id": "e7", "hook_event_name": "SessionEnd", "reason": "other"}, d, 44, (None, None), PROC)
        check("an unclean SessionEnd of an entry with no pid leaves none (alive() would keep it for ever)",
              "e7" not in json.load(open(f))["sessions"], json.load(open(f)))
        proc(9199, "claude", 1, 4999)
        ss.record({"session_id": "e3", "hook_event_name": "SessionStart"}, d, 44, (9199, 4999), PROC)
        check("a session resumed under its id loses the mark: it is running again",
              "ended" not in json.load(open(f))["sessions"]["e3"])
        since = json.load(open(f))["sessions"]["s1"]["since"]
        proc(7171, "claude", 1, 1)
        ss.record({"session_id": "s5", "hook_event_name": "SessionStart"}, d, 20, (7171, 1), PROC)
        shutil.rmtree(f"{PROC}/7171")
        check("a prune keeps the writer's since when its state is unchanged",
              ss.record(ev("PreToolUse"), d, 21, (5151, 888), PROC) is True
              and "s5" not in json.load(open(f))["sessions"] and json.load(open(f))["sessions"]["s1"]["since"] == since,
              json.load(open(f)))
        proc(6161, "claude", 1, 1000)
        ss.record({"session_id": "s4", "hook_event_name": "SessionStart"}, d, 13, (6161, 1000), PROC)
        os.makedirs(f"{PROC}/6161", exist_ok=True)
        check("…and a reused pid (other start time) is not the session's own",
              ss.alive(6161, 999, PROC) is False and ss.alive(6161, 1000, PROC) is True)
        before = open(f).read()
        shutil.rmtree(f"{PROC}/6161")
        check("a gone event for an unknown session still writes when it prunes",
              ss.record({"session_id": "zz", "hook_event_name": "SessionEnd"}, d, 14, P, PROC) is True
              and "s4" not in json.load(open(f))["sessions"] and open(f).read() != before)
        with open(f + ".lock", "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            t0 = time.monotonic()
            got = ss.record(ev("Stop"), d, 15, (5151, 888), PROC)
            waited = time.monotonic() - t0
        check("a held lock is waited on for about a second, then the event is dropped",
              got is False and 0.9 <= waited < 3, (got, waited))
        check("no temporary file left", sorted(os.listdir(d)) == [ss.FILE, ss.FILE + ".lock"], os.listdir(d))

        # ADR-003 rule 1: the rewrite is identity.atomic_write's, and its lock file is 0600 whatever the umask.
        w = os.path.join(tmp, "agents", "w")
        seen = []
        real = ss.identity().atomic_write
        ss.identity().atomic_write = lambda path, data, mode=None: (seen.append((path, mode)), real(path, data, mode))[1]
        old_umask = os.umask(0o022)
        try:
            ss.record(ev("SessionStart"), w, 0, P, PROC)
        finally:
            os.umask(old_umask)
            ss.identity().atomic_write = real
        check("the file is written by identity.atomic_write, 0600", seen == [(os.path.join(w, ss.FILE), 0o600)], seen)
        check("…its lock file is 0600 under umask 022", os.stat(os.path.join(w, ss.FILE + ".lock")).st_mode & 0o777 == 0o600,
              oct(os.stat(os.path.join(w, ss.FILE + ".lock")).st_mode))
        # The old hooks left the lock 0644 on every account they ran on (review of #451, F4).
        old = os.path.join(tmp, "agents", "old")
        os.makedirs(old)
        with open(os.path.join(old, ss.FILE + ".lock"), "a"):
            pass
        os.chmod(os.path.join(old, ss.FILE + ".lock"), 0o644)
        ss.record(ev("SessionStart"), old, 0, P, PROC)
        check("…a lock file the old hooks left 0644 is made 0600", os.stat(os.path.join(old, ss.FILE + ".lock")).st_mode & 0o777 == 0o600,
              oct(os.stat(os.path.join(old, ss.FILE + ".lock")).st_mode))
        whole = open(os.path.join(w, ss.FILE)).read()
        real_replace = os.replace
        def refuse(*a):
            raise OSError("no space left")
        os.replace = refuse
        try:
            failed = ss.record(ev("UserPromptSubmit"), w, 1, P, PROC)
        except OSError:
            failed = "raised"
        finally:
            os.replace = real_replace
        check("a write that fails leaves the previous file whole and no temporary",
              failed == "raised" and open(os.path.join(w, ss.FILE)).read() == whole
              and sorted(os.listdir(w)) == [ss.FILE, ss.FILE + ".lock"], (failed, os.listdir(w)))

        env = {**os.environ, "AGENT_FABRIC_STATE_DIR": os.path.join(tmp, "cli")}
        for stdin in ('{"session_id":"c1","hook_event_name":"UserPromptSubmit"}', "not json", "[1,2]", ""):
            r = subprocess.run([sys.executable, HOOK], input=stdin, capture_output=True, text=True, env=env, timeout=30)
            check(f"the hook prints nothing and exits 0 on {stdin[:20]!r}", r.returncode == 0 and r.stdout == "" and r.stderr == "",
                  (r.returncode, r.stdout, r.stderr))
        login = os.listdir(os.path.join(tmp, "cli", "agents"))[0]
        written = json.load(open(os.path.join(tmp, "cli", "agents", login, ss.FILE)))
        check("…and the valid payload was kept under the login's state directory", written["sessions"]["c1"]["state"] == "working")

    print("all passed" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
