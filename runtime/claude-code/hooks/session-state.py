#!/usr/bin/env python3
"""runtime/claude-code/hooks/session-state.py — what each of this
account's Claude Code sessions is doing, kept where the account's control
agent reads it (ADR-029 rule 16).

Registered at user scope (user-settings.py) on SessionStart,
UserPromptSubmit, PreToolUse, PermissionRequest, Notification, Stop and
SessionEnd. Reads the hook payload on stdin and keeps, per session id,
one of:

    working   a prompt was submitted, or a tool is about to run
    blocked   the session waits on a person: a permission prompt, an
              input or elicitation dialog; with it `reason`, "permission"
              or "question" (fleet-deck-attention s3)
    idle      the session started, a turn ended, or it sat waiting
    (gone)    the session ended cleanly: its entry is removed

and, per session, `transcript`, the path the payload names (the control
agent reads its modification time, never its content, and the path stays
on the account),
in <state>/session-state.json (the directory runtime/identity.py and
tools/fabric/control/upgrade.py's state dir name), mode 0600, rewritten whole
under a lock and only when a session's state, reason or transcript changes: PreToolUse fires on
every tool call and writes nothing while the session stays working. The
rewrite is identity.atomic_write's, the state layer's one writer (ADR-003
rule 1), and so is the state directory it is under; the lock file
beside it, session-state.json.lock, is a lock and never state (ADR-003 §2).

A session that ended and did not mean to keeps its entry, with `ended`, the SessionEnd reason: Claude Code runs SessionEnd on a
SIGTERM (a shutdown, a kill) and on a closed terminal with reason "other", where /exit says "prompt_input_exit" (read back
2026-12-27). Dropping that entry made a reboot read as a clean exit; kept, its process is gone like a SIGKILLed session's, which
is what tools/fabric/last_session.py reads to tell an interrupted session from a finished one. An entry is kept only for a
reason outside ENDED_CLEAN ("other", or one the harness has not named yet) and only when it names a pid, since a session
wrongly kept is resumed once and `--fresh` is the way out, where one wrongly dropped is lost. An entry with no pid is dropped
whatever the reason: alive() keeps an entry that names no process, so it would never go. That session then reads as a clean
end. A SessionEnd with no reason is dropped, as before.

Beside the state, the session's own process (session_proc's nearest
session) and its start time: a session killed or crashed
never sends SessionEnd, so an entry whose process is gone is dropped —
by the reader when it says the state, and here whenever the file is
written — the start time telling a reused pid from the session's own.

The lock is waited on for LOCK_WAIT_S at most: a holder that is stopped
(not crashed — a crash releases it) would otherwise hold every session's
hook until the harness's timeout kills it and shows an error. A state
that could not be written is lost; the next event says it again.

A hook must never stand in a session's way: any failure is swallowed,
nothing is printed, the exit is 0. It runs nothing and reaches nothing
but that one file, plus the per-session notes other hooks keep beside it (SESSION_FILES), which it removes when a session
ends or is found dead; the control agent decides what leaves the account.
"""
from __future__ import annotations

import fcntl
import importlib.util
import json
import os
import re
import sys
import time

FILE = "session-state.json"
# runtime/identity.py, by this file's place in the tree rather than by
# AGENT_FABRIC_ROOT: the hook that runs is the tree's, and so is its writer.
IDENTITY = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "identity.py")
LOCK_WAIT_S = 1.0
# The SessionEnd reasons that are a person ending the session, or the harness replacing it with another (Claude Code 2.1.332's
# set); every other reason is an interruption and keeps the entry when it names a pid (see above).
ENDED_CLEAN = {"prompt_input_exit", "clear", "logout", "resume", "bypass_permissions_disabled"}
NEEDS_A_PERSON = {"permission_prompt", "worker_permission_prompt", "elicitation_dialog",
                  "elicitation_url_dialog", "agent_needs_input"}


_identity = None


def identity():
    """runtime/identity.py, loaded once and kept: the state directory and
    the writer. Every event pays the load, which is why identity.py imports
    its heavy modules (tempfile) only where it writes."""
    global _identity
    if _identity is None:
        spec = importlib.util.spec_from_file_location("fabric_identity", IDENTITY)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _identity = mod
    return _identity


def state_dir() -> str:
    return identity().agent_state_dir()


def open_lock(directory: str, name: str = FILE):
    """The lock file beside `name` in `directory`, 0600 and never truncated, written or removed:
    what makes it a lock and not state (ADR-003 §2). The mode is set on
    every open, not only at creation: an account the old hooks ran on has
    the file already, made 0644 by `open(…, "a")` under umask 022."""
    fd = os.open(os.path.join(directory, name + ".lock"), os.O_WRONLY | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    os.fchmod(fd, 0o600)
    return os.fdopen(fd, "w")


def session_proc():
    """tools/fabric/session_proc.py, loaded by path: the one rule for which process is a session (j836)."""
    spec = importlib.util.spec_from_file_location("fabric_session_proc", os.path.join(os.path.dirname(os.path.dirname(IDENTITY)), "tools", "fabric", "session_proc.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def harness(proc: str = "/proc", pid: int | None = None) -> tuple[int, int] | None:
    """session_proc's nearest session, as (pid, start time in clock
    ticks since boot, /proc/<pid>/stat field 22); None outside a harness."""
    p = session_proc().nearest_session(pid or os.getpid(), proc)
    if p is None:
        return None
    try:
        with open(f"{proc}/{p}/stat", encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
        return p, int(raw[raw.rindex(")") + 2:].split()[19])
    except (OSError, ValueError, IndexError):
        return None


def alive(pid: object, start: object, proc: str = "/proc") -> bool:
    """Whether an entry's process is still its session's; an entry that
    names none is kept, since nothing says it is gone."""
    if not isinstance(pid, int):
        return True
    try:
        with open(f"{proc}/{pid}/stat", encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
    except OSError:
        return False
    return not isinstance(start, int) or int(raw[raw.rindex(")") + 2:].split()[19]) == start


def lock(fh, wait: float = LOCK_WAIT_S) -> bool:
    deadline = time.monotonic() + wait
    while True:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.02)


def state_of(payload: dict) -> str | None:
    """The state an event puts a session in; None when it says nothing."""
    event = payload.get("hook_event_name")
    if event in ("UserPromptSubmit", "PreToolUse"):
        return "working"
    if event == "PermissionRequest":
        return "blocked"
    if event == "Notification":
        kind = payload.get("notification_type")
        if kind in NEEDS_A_PERSON:
            return "blocked"
        return "idle" if kind == "idle_prompt" else None
    if event in ("SessionStart", "Stop"):
        return "idle"
    if event == "SessionEnd":
        return "gone"
    return None


def reason_of(payload: dict) -> str | None:
    """Why a blocked session waits on a person: "permission" for a permission prompt (the PermissionRequest
    event, or a Notification of that type), "question" for an input or elicitation dialog; None when the
    event is not one that blocks, or the notification type says nothing the deck can tell apart."""
    event = payload.get("hook_event_name")
    if event == "PermissionRequest":
        return "permission"
    kind = payload.get("notification_type")
    if event != "Notification" or kind not in NEEDS_A_PERSON:
        return None
    return "permission" if kind in ("permission_prompt", "worker_permission_prompt") else "question"


# Per-session notes other hooks keep beside the state (tools/fabric/git_rules.py's record_given): a session that ends,
# or is found dead here, leaves none behind. The name is spelled by its writer; the id is checked, being a path part.
SESSION_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
SESSION_FILES = ("git-rules-{}.json",)


def forget(directory: str, sid: str) -> None:
    if not SESSION_ID.fullmatch(sid):
        return
    for name in SESSION_FILES:
        try:
            os.remove(os.path.join(directory, name.format(sid)))
        except OSError:
            pass


def record(payload: dict, directory: str | None = None, now: float | None = None,
           process: tuple[int, int] | None = None, proc: str = "/proc") -> bool:
    """True when the file changed. `process` is the session's harness
    (pid, start); looked up when not given."""
    sid = payload.get("session_id")
    state = state_of(payload)
    reason = reason_of(payload) if state == "blocked" else None
    transcript = payload.get("transcript_path")
    transcript = transcript if isinstance(transcript, str) and os.path.isabs(transcript) else None
    if not isinstance(sid, str) or not sid or state is None:
        return False
    directory = directory or state_dir()
    os.makedirs(directory, mode=0o700, exist_ok=True)
    path = os.path.join(directory, FILE)
    with open_lock(directory) as held:
        if not lock(held):
            return False
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
            sessions = doc.get("sessions") if isinstance(doc, dict) and isinstance(doc.get("sessions"), dict) else {}
        except (OSError, ValueError):
            sessions = {}
        before = set(sessions)
        sessions = {k: v for k, v in sessions.items()
                    if k == sid or (isinstance(v, dict) and alive(v.get("pid"), v.get("start"), proc))}
        pruned = len(sessions) != len(before)
        for dead in before - set(sessions):
            forget(directory, dead)
        current = sessions.get(sid) if isinstance(sessions.get(sid), dict) else {}
        if state == "gone":
            forget(directory, sid)
            if sid not in sessions and not pruned:
                return False
            ended = payload.get("reason")
            # Kept only for a process the deck can later find dead (alive() reads pid, start): an entry
            # with no pid would stay "alive" for ever, since alive() keeps what names no process.
            if (sid in sessions and isinstance(ended, str) and ended and ended not in ENDED_CLEAN
                    and isinstance(current.get("pid"), int)):
                sessions[sid] = {**current, "ended": ended[:64]}
            else:
                sessions.pop(sid, None)
        else:
            # A resumed session keeps its id under a new process: the
            # process is part of what changes, or its entry would point
            # at the old one and be dropped as dead.
            pid, start = process if process is not None else (harness() or (None, None))
            # `since` is when the session entered its state: a write made
            # only to prune another entry keeps it (review of #105).
            same = (current.get("state"), current.get("pid"), current.get("start")) == (state, pid, start)
            # A payload without a transcript path does not erase the one an earlier event gave.
            transcript = transcript or current.get("transcript")
            if same and (current.get("reason"), current.get("transcript")) == (reason, transcript):
                if not pruned:
                    return False
            else:
                # A new reason or transcript alone is not a new state: `since` stays.
                since = current["since"] if same and "since" in current else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
                sessions[sid] = {"state": state, "since": since, "pid": pid, "start": start}
                if reason:
                    sessions[sid]["reason"] = reason
                if transcript:
                    sessions[sid]["transcript"] = transcript
        identity().atomic_write(path, json.dumps({"sessions": sessions}, sort_keys=True), mode=0o600)
        return True


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        if isinstance(payload, dict):
            record(payload)
    except Exception:  # noqa: BLE001 — a hook never stands in a session's way
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
