#!/usr/bin/env python3
"""tools/fabric/session_proc.py — which process is a Claude Code session, and the walk up to it.

THE RULE (j836, 2026-11-14). A session's process is the nearest ancestor that is either
  - the harness under the older layout: comm `claude`, whose argv[1] is not `daemon`; or
  - the harness under 2.1.322's bg-pty-host layout: comm a dotted version (`2.1.322`), sitting under
    bg-pty-host < `claude daemon` < ... . The place in the tree is not checked: `daemon` as argv[1]
    removes a candidate in either branch.
  Under a version comm, a readable argv[0] must be the harness itself (2026-12-06 live check, j888): basename `claude` or a
  dotted version (the path of the versioned binary). Every harness process of a `claude --bg` session has comm
  `2.1.322`, so comm alone also takes in bg-pty-host (argv[0] the one string `claude bg-pty-host`), bg-spare
  (`claude bg-spare`) and the harness binary run as a tool (an orphaned `ugrep`): none of them is a session, with one
  exception below.
  Under 2.1.332 a claimed spare IS a session (2026-12-07 read-back, j234: blueteam-fabric docs/live-checks/2026-12-07-claimed-bg-spare-2-1-332.md): the daemon hands the prompt to a spare that
  is already running, and that process keeps comm `<version>` and argv[0] `claude bg-spare` after the claim (its parent
  bg-pty-host and its argv are the spare's too, the same bytes as before the claim). The one thing /proc shows that
  changes is the claim socket named in argv (`--bg-spare <dir>/<id>.claim.sock`): an unclaimed spare listens on it, a
  claimed one has removed it (and moved its cwd from <dir> to the session's). So a spare whose argv names a claim
  socket that is gone, in a directory that is still there, is a session; one whose socket is there, or whose state
  cannot be told (relative path, directory gone, a stat error other than ENOENT), is not: unknown stays no session.
WHY the daemon is excluded. Under the new layout the daemon is an ancestor of every session; its comm follows how it
was exec'd (`claude` in the 2026-11-13 tree, `2.1.322` under `claude --bg`), and its argv[1] `daemon` removes it either
way (cwd the home directory, argv `claude daemon ...`). A walk that stops at the first comm `claude` stops there:
the wrong cwd for a review brief's clone check, the wrong environment for status, and a SIGTERM from `fabric-fresh`
that would end every session of the host's daemon, not the one that asked.

A version comm whose argv is empty or unreadable is NOT a session (j249, fail closed). WHY: a zombie (state Z) keeps its comm
and has no cmdline, so a dead bg-spare read as a running session. Unknown stays no session; every live harness process read
in the j888 and j234 checks showed an argv, and no launcher the fleet runs was found to start a session without one.

What is NOT known and so not decided here: a harness version whose comm is neither `claude` nor a dotted version
(it is not found: None, never a plausible neighbour). A comm `claude` whose cmdline cannot be read counts as a
session, as the walks did before this module (a same-login ancestor's cmdline is readable; the fixtures of the older
suites carry none); only a cmdline that says `daemon` removes it.

`proc` is the /proc root, so a test builds the tree it asks about. Everything is read from /proc; nothing is run,
except two stats: a claimed-spare test (above) stats the claim socket's directory and lstats the path argv names, in the caller's own mount
namespace and independent of `proc`, so a test of that case needs real files."""
from __future__ import annotations

import os
import re

PROC = "/proc"
SESSION_COMM = "claude"
MAX_HOPS = 64
SPARE_TITLE = "claude bg-spare"
SPARE_FLAG = "--bg-spare"
# comm is the kernel's name for the process, at most 15 bytes: a version fits.
VERSION_COMM = re.compile(r"\d+\.\d+\.\d+\Z")
# pgrep -x's pattern for the comm of a possible session (j238): `-x claude` alone never lists a harness whose comm is its
# version, so `fabric-ctl all presence` said "none" for a working session (2026-12-08, 15:15Z). The pattern is only the
# candidate list: not_a_helper() drops the helpers that share a version comm, from argv, and keeps every comm `claude`.
PGREP_COMM = r"claude|[0-9]+\.[0-9]+\.[0-9]+"


def not_a_helper(pid: int, proc: str = PROC) -> bool:
    """False only for a pgrep candidate that is a helper sharing the harness's version comm (bg-pty-host, an unclaimed
    spare) or a version comm whose argv is empty or unreadable (a zombie, j249). Argv is asked of that comm alone: a comm `claude` (the 2026-11-13 tree's `claude daemon` included) and a stat line
    that cannot be read are kept, as the callers counted them before the version comm was listed."""
    parsed = read_stat(pid, proc)
    return parsed is None or not VERSION_COMM.match(parsed[0]) or is_session(pid, parsed[0], proc)


def read_stat(pid: int, proc: str = PROC) -> tuple[str, int] | None:
    """(comm, ppid) from /proc/<pid>/stat, or None when the process is not there or the line is not one."""
    try:
        with open(f"{proc}/{pid}/stat", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError:
        return None
    # The name sits in parentheses and may hold spaces and parentheses: the last `)` ends it.
    left, sep, right = text.rpartition(")")
    fields = right.split()
    if not sep or len(fields) < 2 or not fields[1].isdigit():
        return None
    return left.partition("(")[2], int(fields[1])


def read_argv(pid: int, proc: str = PROC) -> list[str] | None:
    try:
        with open(f"{proc}/{pid}/cmdline", "rb") as fh:
            raw = fh.read()
    except OSError:
        return None
    return [a.decode("utf-8", "replace") for a in raw.split(b"\0") if a]


def claimed_spare(argv: list[str]) -> bool:
    """A `claude bg-spare` process that has been claimed: the claim socket its argv names is gone, its directory is not.
    The directory test keeps a swept /tmp (or a daemon that removed the whole spare directory) from reading as a claim."""
    if argv[1:2] != [SPARE_FLAG] or len(argv) < 3 or not os.path.isabs(argv[2]):
        return False
    # read_argv decodes with errors=replace: a name that held other bytes would stat as missing, an unclaimed spare as a claim.
    if "\ufffd" in argv[2]:
        return False
    try:
        os.stat(os.path.dirname(argv[2]))
    except OSError:
        return False
    try:
        os.lstat(argv[2])
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


def matches(comm: str, argv: list[str] | None, session_comm: str = SESSION_COMM) -> bool:
    """The rule on what a caller already holds: a process's comm and argv (None: unreadable). `session_comm` is the
    name looked for: the suites (fabric-fresh's AGENT_FABRIC_FRESH_COMM) look for a fake name, which is matched
    exactly and nothing else is."""
    if session_comm != SESSION_COMM:
        return comm == session_comm
    if comm != SESSION_COMM and not VERSION_COMM.match(comm):
        return False
    if comm == SESSION_COMM and not argv:
        return True
    # A version comm with no readable argv is no session (j249): a zombie (state Z) keeps its comm and loses its cmdline, so a
    # dead bg-spare read as a running session. Unknown stays no session; a live harness shows its argv (j888).
    if not argv:
        return False
    if argv[1:2] == ["daemon"]:
        return False
    if comm == SESSION_COMM:
        # Not measured for argv[0]: the older layout's launchers, and the suites' fake `claude` scripts (argv[0] bash).
        return True
    if argv[0] == SPARE_TITLE:
        return claimed_spare(argv)
    # argv[0] is one string: a process title such as `claude bg-pty-host` has a basename that is no name of the harness.
    name = argv[0].rsplit("/", 1)[-1]
    return name == SESSION_COMM or bool(VERSION_COMM.match(name))

def is_session(pid: int, comm: str, proc: str = PROC, session_comm: str = SESSION_COMM) -> bool:
    """Is process `pid`, whose comm is `comm`, a harness session? Reads argv from `proc` only when the comm could match."""
    if session_comm != SESSION_COMM or (comm != SESSION_COMM and not VERSION_COMM.match(comm)):
        return matches(comm, None, session_comm)
    return matches(comm, read_argv(pid, proc), session_comm)


def nearest_session(start: int, proc: str = PROC, session_comm: str = SESSION_COMM) -> int | None:
    """The nearest session at `start` or above it, or None: no such ancestor, or /proc shows a break in the chain.
    `start` itself counts, so a caller that wants its ancestors passes its parent."""
    pid = start
    for _ in range(MAX_HOPS):
        if pid <= 1:
            return None
        stat = read_stat(pid, proc)
        if stat is None:
            return None
        if is_session(pid, stat[0], proc, session_comm):
            return pid
        pid = stat[1]
    return None


def nearest_session_in(table: dict[int, tuple[int, str, list[str] | None]], start: int) -> int | None:
    """nearest_session over a process table a caller has already read: pid -> (ppid, comm, argv). Same rule, same
    hop limit; a pid the table lacks is a break in the chain."""
    pid = start
    for _ in range(MAX_HOPS):
        if pid <= 1:
            return None
        entry = table.get(pid)
        if entry is None:
            return None
        if matches(entry[1], entry[2]):
            return pid
        pid = entry[0]
    return None
