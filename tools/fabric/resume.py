#!/usr/bin/env python3
"""tools/fabric/resume.py — bring this account's last session back, behind
bin/fabric-resume.

    fabric-resume [--print] [-- <launcher args>...]

Run in the account's own shell (after `moveto <account> --resume`, or by a
person), never inside a session. It reads the account's binding (the
session id the session-start hook last recorded), finds that session's
transcript under ~/.claude/projects/, and runs the fabric's launcher with
`--resume <id>` in the newest directory the session ran in (the `cwd` of a
transcript record, the launcher's own reading) that is under ~/projects or in
a git working copy, under no scratch root, and this account's (ADR-009 rule 4,
A 2026-12-15). With no binding session, no transcript or
no directory left, it starts a fresh session in the binding's working copy,
else ~/projects, else home, each only if this account owns it (it never creates ~/projects; the launcher does, when it moves a start there), and says so: a resume that
cannot happen is a fresh start said, never a failure — unless no owned
directory is left to start in (exit 3) (architect-cto's plan for Fleet Deck, 2026-10-07; the upgrade
path's relaunch made first-class).

NEVER A SECOND SESSION (docs/fleet-deck/tab-states.md, "What must hold
whatever the deck does"). It refuses to start any session, resumed or
fresh, while another one could be running on the account:
  - it first takes <state>/resume.lock: flock, exclusive, non-blocking, on
    a descriptor it opens itself and marks inheritable just before it
    execs the launcher, which therefore holds it for its own life — its
    restart wait and every session it relaunches — and never hands it to
    the harness (the launcher's Popen keeps close_fds). The kernel drops it
    when the launcher exits; there is no pid file to go stale. Nothing is
    written into the file: the holder's pid is read from /proc/locks, and
    is the launcher's too, since an exec keeps it. Held: refused, naming
    that pid, or "holder not found" if it let go in the moment between;
  - then the account's own session state, <state>/session-state.json, as
    tools/fabric/control/sessions.py counts it: an entry in a known state
    whose recorded process is alive with its recorded start time, or that
    records no process and entered its state within NO_PROCESS_FRESH_S
    (two heartbeats, 20 min); one older than that is a probe's (a real
    session always has its claude ancestor), which nothing removes, so it
    is not counted, and said, naming it. Any such session,
    not only the binding's: the binding names the last session started,
    and one from another terminal may be older. A file that exists and
    cannot be read is refused too, never read as "no session".
The lock closes the window the check alone leaves: a session enters the
state only once it has started, so two activations seconds apart would
both pass it. A person who runs the launcher by hand bypasses both.

--print says what it would do, one line, and runs nothing; with --print,
its own or one passed to the launcher after --, no lock is taken: the lock
is read from /proc/locks, and a refusal is said as a real run says it.
Exit codes: the launcher's when it runs; 2 inside a session or for a bad
argument; 3 refused (a lock held, a session alive, its state unreadable, no directory
this account owns to start in),
said in one `fabric-resume: refused: …` line on stderr; 1 when the lock
cannot be taken for any other reason.

It chooses resume or fresh, where, and the provider: the one the
agent's declared launch_provider (routing/profiles.json agents.<login>), else the one the
account last launched on (launch-provider.json), unless the arguments name
one; for an account with neither, the profile's launch_provider for its role or the defaults.
The declaration is the reviewed choice and the record only remembers, so moving an account to another provider
is a profile change that the next resume follows, never a record to edit. The launcher's own default is a fixed
provider, not the account's, so a resume without it would come back on another provider's models and bill.
Model, effort and prompt stay the launcher's.
"""
from __future__ import annotations

import datetime as dt
import errno
import fcntl
import glob
import json
import os
import re
import stat
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FABRIC = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(FABRIC, "runtime"))
sys.path.insert(0, HERE)
import roots  # noqa: E402
import identity  # noqa: E402
import install_agent_files  # noqa: E402

# A test points this at a stub; nothing else sets it.
LAUNCHER = os.environ.get("AGENT_FABRIC_RESUME_LAUNCHER") or os.path.join(FABRIC, "runtime", "openrouter", "launch")
# The launcher reads the same tail (launcher/session.py transcript_cwd).
TAIL_BYTES = 1 << 20
# The harness's session id; tools/fabric/control/sessions.py SESSION_ID is the
# same pattern. Anything else in a binding is no session, never a path.
# Matched whole (fullmatch): `$` would take a trailing newline, and a
# session id is a path component (re-review of #132).
SESSION_RE = re.compile(r"[A-Za-z0-9-]{8,64}")


LOCK_FILE = "resume.lock"
SESSIONS_FILE = "session-state.json"
# The hook's states (runtime/claude-code/hooks/session-state.py); an entry
# in any other is not a session, as sessions.mjs's STATES has it.
STATES = {"working", "blocked", "idle"}
REFUSED = 3
# tools/fabric/control/sessions.py NO_PROCESS_FRESH_MS: two heartbeats.
NO_PROCESS_FRESH_S = 2 * 10 * 60


class Refused(Exception):
    """`fabric-resume: refused: <message>`, exit REFUSED."""


def say(msg: str) -> None:
    print(f"fabric-resume: {msg}", file=sys.stderr)


def projects_dir() -> str:
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    return os.path.join(base, "projects")


def transcript_of(session: str) -> str | None:
    """The session's transcript, wherever its launch directory put it."""
    if not SESSION_RE.fullmatch(session):
        return None
    found = sorted(glob.glob(os.path.join(projects_dir(), "*", f"{session}.jsonl")),
                   key=lambda p: os.stat(p).st_mtime, reverse=True)
    return found[0] if found else None


def cwds_of(transcript: str) -> list[str]:
    """The directories the session ran in, newest first and without repeats: the "cwd" of each record that names
    an absolute path, as the launcher reads them (tools/fabric/launcher/session.py transcript_cwds), so the folder
    printed here is the folder the launch uses. A session that moved folders carries both in its transcript; on
    Claude Code 2.1.332 --resume <id> finds it from any folder (read back 2026-12-15), so the folder to start in is
    ours to choose (folder_counts). The tail only: a long session's first lines are its oldest."""
    try:
        with open(transcript, "rb") as fh:
            size = fh.seek(0, os.SEEK_END)
            fh.seek(max(0, size - TAIL_BYTES))
            lines = fh.read().splitlines()
    except OSError:
        return []
    found: list[str] = []
    for line in reversed(lines):
        try:
            cwd = json.loads(line).get("cwd")
        except (ValueError, AttributeError, RecursionError):
            continue    # a torn first line of the tail, a record that is not an object, or nested past the parser
        if isinstance(cwd, str) and os.path.isabs(cwd) and cwd not in found:
            found.append(cwd)
    return found


def cwd_of(transcript: str) -> str | None:
    """The newest directory the transcript names, None when it names none."""
    return next(iter(cwds_of(transcript)), None)


def _within(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def scratch_roots(home: str) -> list[str]:
    """The same reading as tools/fabric/launcher/session.py scratch_roots, which says why (a test compares them)."""
    projects = os.path.realpath(os.path.join(home, "projects"))
    uid_dir = f"claude-{os.geteuid()}"
    claude_code, tmpdir = os.environ.get("CLAUDE_CODE_TMPDIR"), os.environ.get("TMPDIR")
    candidates = [os.path.join(home, "agent-fabric-tmp"), claude_code, tmpdir,
                  os.path.join(claude_code, uid_dir) if claude_code else None, os.path.join(tmpdir or "/tmp", uid_dir)]
    roots: list[str] = []
    for candidate in candidates:
        if not candidate or not os.path.isabs(candidate):
            continue
        root = os.path.realpath(candidate)
        if root in (os.path.realpath(home), os.sep) or _within(projects, root):
            continue
        if root not in roots:
            roots.append(root)
    return roots


def folder_counts(path: str, home: str) -> tuple[bool, str]:
    """(counts, scratch), as tools/fabric/launcher/session.py folder_counts: a folder counts when it is under
    ~/projects or inside a git working copy and under no scratch root; `scratch` names the root it was refused under."""
    real = os.path.realpath(path)
    for root in scratch_roots(home):
        if _within(real, root):
            return False, root
    if _within(real, os.path.realpath(os.path.join(home, "projects"))):
        return True, ""
    probe = real
    while True:
        if os.path.lexists(os.path.join(probe, ".git")):
            return True, ""
        parent = os.path.dirname(probe)
        if parent == probe:
            return False, ""
        probe = parent


def own_dir(path: str) -> bool:
    """A directory this account owns: the resumed session loads its
    CLAUDE.md and settings, so one another login made (a recreated /tmp
    path) is no place to resume in."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    return stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid()


# tests/run.py run_environment sets it on every run (CI, opt-out and no-lease included); a suite started by hand is
# not covered, and no production launch sets it. AGENT_FABRIC_TEST_JOBS is no marker: only a run holding a cpu slot sets it.
SUITE_MARKER = "AGENT_FABRIC_SUITE_RUN"


def profile_provider(login: str, role: str | None, agent_only: bool = False) -> str | None:
    """routing/profiles.json's launch_provider, nearest layer first: the
    agent's, the role's, the defaults'; agent_only stops at the agent's.
    Unreadable, or not the shape the schema gives it (a hand-edited or
    unmerged checkout runs this without the lint), is none."""
    # A test points this at a fixture; nothing else sets it.
    path = os.environ.get("AGENT_FABRIC_RESUME_PROFILES")
    if not path:
        if os.environ.get(SUITE_MARKER):
            # A suite that forgot the fixture would read the live agent layer, so its result would depend on
            # which login runs it (j438, j523): under a suite there is no profile instead.
            return None
        path = roots.routing_profiles()
    try:
        with open(path, encoding="utf-8") as fh:
            prof = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(prof, dict):
        return None
    agents, roles = prof.get("agents"), prof.get("roles")
    layers = [agents.get(login) if isinstance(agents, dict) else None]
    if not agent_only:
        layers += [roles.get(role or "") if isinstance(roles, dict) else None, prof.get("defaults")]
    for layer in layers:
        p = layer.get("launch_provider") if isinstance(layer, dict) else None
        # "gateway" is a transport over the anthropic column (launcher/gateway.py), not one of
        # install_agent_files' columns, so it is admitted here by name.
        if p in (*install_agent_files.PROVIDERS, "gateway"):
            return p
    return None


def last_launch_transport(record: str | None = None) -> str:
    """"gateway" when the account's last launch went through the gateway
    (launch-provider.json's `transport`, written by the launcher beside the
    provider); "" otherwise, unreadable included."""
    record = record or os.path.join(install_agent_files.fabric_writes.state_dir(), install_agent_files.LAUNCH_RECORD)
    try:
        with open(record, encoding="utf-8") as fh:
            transport = json.load(fh).get("transport")
    except (OSError, ValueError, AttributeError):
        return ""
    return transport if transport == "gateway" else ""


def through_gateway(p: str | None) -> str | None:
    """A session that ran through the gateway comes back through it: the
    provider names the column, the record's transport is how it was reached,
    so an anthropic column over a gateway record is "gateway"."""
    return "gateway" if p == "anthropic" and last_launch_transport() == "gateway" else p


def declared_provider(agent: str) -> str | None:
    """The agent layer's own launch_provider, the declared and reviewed
    choice, with the record's gateway transport applied: a declaration of
    anthropic names the column and must not drop an account off the gateway
    it reaches that column by."""
    return through_gateway(profile_provider(agent, None, agent_only=True))


def with_declared_provider(args: list[str]) -> list[str]:
    """`args` with the agent layer's declared provider in place of the
    --provider they carry (or put in front when they carry none and the
    launcher's default is another): a relaunch after a restart replays the
    original arguments, whose provider would otherwise outlive a profile
    that has since moved the account. No declaration leaves them as given."""
    p = declared_provider(identity.current_agent())
    if not p:
        return list(args)
    out, replaced, i = [], False, 0
    while i < len(args):
        a = args[i]
        if a == "--provider" and i + 1 < len(args):
            out += ["--provider", p]
            replaced, i = True, i + 2
        elif a.startswith("--provider="):
            out.append(f"--provider={p}")
            replaced, i = True, i + 1
        else:
            out.append(a)
            i += 1
    # The launcher's own default, which a declaration of it need not restate.
    return out if replaced or p == "openrouter" else ["--provider", p, *out]


def provider_args(extra: list[str], binding: identity.BindingRecord | None = None) -> list[str]:
    """The caller's --provider wins; then the agent's own launch_provider in
    the profile, the declared and reviewed choice (a record that outranked it
    would pin an account to wherever it first launched, and moving it would
    mean editing runtime state); then the account's last launch, which only
    remembers; then the role's and the defaults' launch_provider, for an
    account that never launched (a new agent's first activation). None of
    them: the launcher's default."""
    if any(a == "--provider" or a.startswith("--provider=") for a in extra):
        return []
    agent = identity.current_agent()
    p = declared_provider(agent) or through_gateway(install_agent_files.last_launch_provider())
    if not p:
        b = binding if binding is not None else identity.binding_record(agent)
        p = profile_provider(agent, b.role)
    return ["--provider", p] if p else []


def as_int(v: object) -> object:
    """JSON's numbers as sessions.mjs reads them: 12.0 is an integer."""
    return int(v) if isinstance(v, float) and v.is_integer() else v


def records_process(pid: object) -> bool:
    pid = as_int(pid)
    return isinstance(pid, int) and not isinstance(pid, bool)


def fresh_without_process(since: object, now: float) -> bool:
    """sessions.mjs's freshWithoutProcess(): within NO_PROCESS_FRESH_S of
    `since`; a since that is not a time is not."""
    try:
        t = dt.datetime.fromisoformat(since).timestamp() if isinstance(since, str) else None
    except ValueError:
        t = None
    return t is not None and now - t <= NO_PROCESS_FRESH_S


def alive(pid: object, start: object, proc: str = "/proc") -> bool:
    """sessions.mjs's alive() for an entry that records a process: alive
    while /proc has it with the recorded start time (field 22), which tells
    a reused pid apart."""
    pid, start = as_int(pid), as_int(start)
    try:
        with open(f"{proc}/{pid}/stat", encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
    except OSError:
        return False
    fields = raw[raw.rfind(")") + 2:].split(" ")
    if not isinstance(start, int) or isinstance(start, bool):
        return True
    return len(fields) > 19 and fields[19] == str(start)


def live_sessions(state: str, proc: str = "/proc", now: float | None = None) -> list[str]:
    """The ids of the account's live sessions, sorted; Refused when the
    file is there and cannot be read: unknown is never "none"."""
    now = time.time() if now is None else now
    path = os.path.join(state, SESSIONS_FILE)
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as exc:
        raise Refused(f"cannot tell whether a session is alive: {path} cannot be read ({exc})") from None
    sessions = doc.get("sessions") if isinstance(doc, dict) else None
    if not isinstance(sessions, dict):
        # The hook writes {"sessions": {…}} and nothing else: another shape
        # is unknown, never "no session".
        raise Refused(f"cannot tell whether a session is alive: {path} is not the session-state hook's shape")
    live = []
    for sid, e in sorted(sessions.items()):
        if not isinstance(e, dict) or e.get("state") not in STATES:
            continue
        if records_process(e.get("pid")):
            if alive(e.get("pid"), e.get("start"), proc):
                live.append(sid)
        elif fresh_without_process(e.get("since"), now):
            live.append(sid)
        else:
            say(f"session {sid} records no process and its state is older than {NO_PROCESS_FRESH_S // 60} min; "
                "not counted")
    return live


def holder(path: str) -> str:
    """The pid(s) /proc/locks shows holding the lock, never a pid read from the file: a lock file is never written
    to (ADR-003 rule 1), and the kernel's table is true when the holder has locked and not yet done anything else."""
    try:
        holding = sorted(lock_holders(path))
    except Refused:
        holding = []
    if not holding:
        return "holder not found"
    return f"pid {holding[0]}" if len(holding) == 1 else "pids " + ", ".join(map(str, holding))


def held_message(path: str) -> str:
    return (f"another activation holds {path} ({holder(path)}): its launcher runs a session, or waits to "
            "relaunch one")


def lock_held(path: str, locks: str = "/proc/locks") -> bool:
    """Whether any process holds a flock on path, read from /proc/locks
    without taking one: --print must never stand in a real activation's
    way, as a probe lock taken and dropped would for that instant."""
    return bool(lock_holders(path, locks))


def lock_holders(path: str, locks: str = "/proc/locks") -> set[int]:
    """The pids /proc/locks names as holding a flock on path."""
    try:
        st = os.stat(path)
        with open(locks, encoding="ascii", errors="replace") as fh:
            rows = fh.read().splitlines()
    except FileNotFoundError:
        return set()
    except OSError as exc:
        raise Refused(f"cannot tell whether {path} is held: {exc}") from None
    pids = set()
    for row in rows:
        f = row.split()
        # "1: FLOCK  ADVISORY  WRITE 1234 fd:01:5678 0 EOF"; a waiter's row
        # is "1: -> FLOCK …", and a waiter holds nothing.
        if len(f) < 6 or f[1] != "FLOCK":
            continue
        try:
            maj, mnr, ino = f[5].split(":")
            dev, pid = os.makedev(int(maj, 16), int(mnr, 16)), int(f[4])
            if int(ino) != st.st_ino:
                continue
        except ValueError:
            continue
        # The kernel names the superblock's device, which a btrfs
        # subvolume's stat does not report: then the holder's own
        # descriptors say whether it is this file (the holder is this
        # account, so they are readable).
        if dev == st.st_dev or holds_open(pid, st):
            pids.add(pid)
    return pids


def holds_open(pid: int, st: os.stat_result) -> bool:
    try:
        fds = os.listdir(f"/proc/{pid}/fd")
    except OSError:
        return False
    for fd in fds:
        try:
            other = os.stat(f"/proc/{pid}/fd/{fd}")
        except OSError:
            continue
        if (other.st_dev, other.st_ino) == (st.st_dev, st.st_ino):
            return True
    return False


def take_lock(state: str) -> int:
    """The open, locked descriptor (close-on-exec until main execs);
    Refused when another holds it, OSError when it cannot be had. Nothing is written into the file."""
    path = os.path.join(state, LOCK_FILE)
    fd = os.open(os.path.join(state, LOCK_FILE), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        os.close(fd)
        if exc.errno in (errno.EWOULDBLOCK, errno.EAGAIN):
            raise Refused(held_message(path)) from None
        raise
    return fd


def refuse_live(state: str) -> None:
    live = live_sessions(state)
    if live:
        raise Refused(f"session {', '.join(live)} is alive on this account ({os.path.join(state, SESSIONS_FILE)}); "
                      "not starting another")


def plan() -> tuple[list[str], str, str]:
    """(launcher argv suffix, directory, the line that says it)."""
    binding = identity.binding_record(identity.current_agent())
    session = binding.session if binding.session and SESSION_RE.fullmatch(binding.session) else ""
    transcript = transcript_of(session)
    home = os.path.expanduser("~")
    passed: list[str] = []      # what was said of each folder passed over, newest first (as launcher/session.py launch_folder)
    cwds = cwds_of(transcript) if transcript else []
    newest = cwds[0] if cwds else None
    for cwd in cwds:
        counts, scratch = folder_counts(cwd, home)
        if counts and own_dir(cwd):
            note = "".join(f", {p}" for p in passed)
            return ["--resume", session], cwd, f"resuming session {session} in {cwd}" + (f" ({note[2:]})" if note else "")
        if scratch:
            passed.append(f"the scratch folder {cwd} skipped")
        elif not counts and os.path.isdir(cwd):
            passed.append(f"{cwd} is neither under ~/projects nor in a git working copy")
        elif cwd == newest:     # gone or not ours: of the newest only, as before the scratch rule
            passed.append(f"{cwd} is gone or not this account's")
    why = ("no session recorded" if not session else
           f"no transcript of session {session}" if not transcript else
           f"session {session}'s folders: {'; '.join(passed)}" if any(not p.endswith("is gone or not this account's") for p in passed) else
           f"session {session}'s directory is gone, or not this account's")
    # The same ownership predicate as the resume branch: the binding's working
    # copy can be the very directory own_dir() just rejected, and a fresh
    # launch there loads its CLAUDE.md and settings all the same.
    # ~/projects sits before home even when the binding names a working copy: one since removed (a worktree) would
    # otherwise drop the session into home, where the harness stops on its workspace-trust prompt (j1201, 2026-12-01).
    candidates = [d for d in (binding.working_copy, os.path.expanduser("~/projects"), home) if d]
    start = next((d for d in candidates if own_dir(d)), None)
    if start is None:
        raise Refused(f"{why}; none of {', '.join(candidates)} is a directory this "
                      "account owns, so there is nowhere to start")
    return [], start, f"{why}; starting fresh in {start}"


def main(argv: list[str]) -> int:
    if os.environ.get("CLAUDECODE"):
        say("run it in the account's shell, not inside a session (it starts one)")
        return 2
    show = False
    extra: list[str] = []
    args = list(argv)
    while args:
        a = args.pop(0)
        if a == "--print":
            show = True
        elif a == "--":
            extra = args
            break
        elif a in ("-h", "--help"):
            print(__doc__.strip())
            return 0
        else:
            say(f"unexpected argument: {a}")
            return 2
    state = identity.agent_state_dir()
    lock_path = os.path.join(state, LOCK_FILE)
    # The launcher's own --print starts nothing either.
    dry = show or "--print" in extra
    try:
        if dry:
            if lock_held(lock_path):
                raise Refused(held_message(lock_path))
            fd = None
        else:
            os.makedirs(state, mode=0o700, exist_ok=True)
            fd = take_lock(state)
        refuse_live(state)
    except Refused as exc:
        say(f"refused: {exc}")
        return REFUSED
    except OSError as exc:
        say(f"cannot take {lock_path}: {exc.strerror or exc}")
        return 1
    try:
        suffix, cwd, line = plan()
    except Refused as exc:
        say(f"refused: {exc}")
        return REFUSED
    argv = [LAUNCHER, *provider_args(extra), *extra, *suffix]
    if show:
        print(f"{line}: {' '.join(argv[1:]) or '(no arguments)'}")
        return 0
    say(line)
    os.chdir(cwd)
    if fd is not None:
        # Python opens every descriptor close-on-exec (PEP 446): without
        # this the lock would be dropped at the exec, silently.
        os.set_inheritable(fd, True)
    os.execv(LAUNCHER, argv)
    return 0  # not reached


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
