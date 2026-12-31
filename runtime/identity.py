#!/usr/bin/env python3
"""runtime/identity.py — the one place agent identity is resolved.

    AGENT IDENTITY = the Linux login of the effective user   (`id -un`)

The agent's name comes from the operating-system account Claude Code (or
any other harness) is running under. Nothing else participates: not the
current directory, not the repository or clone name, not the branch, not
the project, not a session id, and not an environment variable. Those are
CONTEXT — attributes bound to the agent at runtime — and this module
resolves them separately so they can never be mistaken for the name.

    identity.py             the agent name
    identity.py --json      the full runtime context (agent + bindings)
    identity.py --cwd DIR   the context as seen from DIR

Runtime state (which role the agent holds, which project and working copy
it is on) lives OUTSIDE the repository, per agent:

    $AGENT_FABRIC_STATE_DIR/agents/<login>/binding.json
    default: ${XDG_STATE_HOME:-~/.local/state}/agent-fabric/agents/<login>/

Every other tool in agent-fabric — the role activator, the launchers, the
harvesters, the GZCoord runtime, the Claude Code hooks — defers to this
module (or to `bin/fabric-whoami`, which execs it). None of them derives
the agent name on its own.

The state layer (ADR-003). Every file under
`agents/<login>/` is written by this module and by nothing else:
`atomic_write` (a temporary beside the target, fsync, os.replace — the old
file stays whole through a crash or a full disk), `agent_lock` (a
flock on `agents/<login>/.lock`, re-entrant only in the thread holding
it; every read-modify-write of per-agent state holds it, across processes
and threads), `append_line` (one line to a per-agent log, O_APPEND 0600
under the log's own flock, rotated to `.1` under `<log>.lock`),
`update_binding` and `append_history` on top of the first two. A binding is per (agent, host): one
written on another machine is refused by `read_binding` the way another
agent's is, so a shared home never carries a role from one host to the
next; only a rebind there reads it, to replace it.
"""
from __future__ import annotations

import collections.abc
import contextlib
import dataclasses
import datetime
import fcntl
import importlib.machinery
import importlib.util
import json
import os
import pwd
import re
import socket
import sys
import threading
import time
import types
from typing import TypedDict

# The repository this module lives in, as roots.engine_root() answers it: never
# the environment (agent-fabric ADR-045 §5 rule 1, A 2026-12-31). Loaded by path
# before roots is importable, so the rule is repeated here, not imported.
FABRIC_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def current_agent(getpwuid=pwd.getpwuid, geteuid=os.geteuid) -> str:
    """The agent's canonical name: the login of the effective user.

    Equivalent to `id -un`. The two parameters exist so a test can pass a
    fake passwd lookup; there is deliberately no environment override.
    """
    return getpwuid(geteuid()).pw_name


def current_host() -> str:
    """Short hostname. Recorded beside the agent, never part of its name."""
    return socket.gethostname().split(".")[0]


def now_iso() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def state_root() -> str:
    override = os.environ.get("AGENT_FABRIC_STATE_DIR")
    if override:
        return os.path.abspath(override)
    xdg = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(xdg, "agent-fabric")


def agent_state_dir(agent: str | None = None) -> str:
    return os.path.join(state_root(), "agents", agent or current_agent())



# The runtime binding, as write_binding stamps it and its writers fill it
# (role.py bind/unbind, the session-start hook, rename_history). The keys a
# writer may leave out live in a total=False subclass: under `from
# __future__ import annotations` TypedDict counts NotRequired[...] as
# required. tests/test_role.py holds a real bind's binding to it.
class _BindingKeys(TypedDict):
    agent: str
    host: str
    updated_at: str


class Binding(_BindingKeys, total=False):
    role: str | None
    project: str | None
    working_copy: str | None
    workspace: str | None
    session: str | None
    installed: list[dict[str, str]]

def binding_path(agent: str | None = None) -> str:
    return os.path.join(agent_state_dir(agent), "binding.json")


# ---------------------------------------------------------------------------
# The state layer's two primitives. Every file under the agent's state
# directory — and every file a fabric tool rewrites in an account's home
# (transcripts, ~/.claude.json, history) — goes through these, so a crash,
# a full disk or a kill leaves the previous file whole, and two processes
# never interleave a read-modify-write (review, 2026-09-16: the rename tool
# rewrote JSON in place and bypassed write_binding; nothing serialized the
# binding, the history or the model profile).

def atomic_write(path: str, data: "bytes | str", mode: int | None = None, *, replace: bool = True) -> None:
    """Write `data` to `path` all-or-nothing: a temporary file beside it,
    flushed and fsynced, then os.replace — the reader sees the old file
    or the new one, never a torn one. The temporary is removed on any
    failure. `mode` sets the permission bits (0o600 for a private file);
    otherwise the existing file's bits are kept, and a new file is 0600,
    mkstemp's mode, whatever the umask.
    With replace=False the temporary is linked into place instead, and a
    file already at `path` is left alone and raises FileExistsError: a
    writer that must never overwrite (provisioning beside an account's
    own launch record) checks and writes in one step, not two."""
    # Imported here, not at the top: tempfile (with shutil and random) is
    # most of this module's import, and the hooks that load it on every
    # tool call (session-state.py) mostly write nothing.
    import tempfile
    directory = os.path.dirname(os.path.abspath(path)) or "."
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=directory)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data.encode("utf-8") if isinstance(data, str) else data)
            fh.flush()
            os.fsync(fh.fileno())
        if mode is not None:
            os.chmod(tmp, mode)
        elif os.path.exists(path):
            os.chmod(tmp, os.stat(path).st_mode & 0o7777)
        if replace:
            os.replace(tmp, path)
        else:
            os.link(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


class _AgentHold:
    """One agent's lock as this process holds it. `lock` is the thread
    fence; `owner`, `depth`, `fd` and `shared` are written only by the
    thread holding `lock`, so a thread comparing `owner` to its own ident
    is never told yes by another thread's hold."""
    __slots__ = ("lock", "owner", "depth", "fd", "shared", "forked")

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.owner: int | None = None
        self.depth = 0
        self.fd: int | None = None
        self.shared = False
        self.forked = False


# Owned by a thread, not only keyed by agent (audit F03, 2026-11-01): keyed
# by agent alone, a second thread of agentd or fabric-op took the first
# one's hold for its own and ran its read-modify-write unserialized, and
# the first one's exit unlocked the flock under it. _HOLDS_GUARD only makes
# the per-agent entry once; it is never held across a flock wait.
_HOLDS_GUARD = threading.Lock()
_HOLDS: dict[str, _AgentHold] = {}


def _forget_holds_in_child() -> None:
    # A forked child is another process and must take the flock itself.
    # What it inherited is the parent's view: a hold "owned" by the forking
    # thread (same ident in the child, so it would skip the flock), or a
    # thread lock another parent thread held that nobody in the child will
    # ever release. The inherited descriptors share the parent's open file
    # description, so the child must not LOCK_UN them (that would unlock
    # the parent); closing them is safe, since a flock lives until its last
    # descriptor goes and the parent still has its own.
    # A child forked inside a held block still runs that block's exit; the
    # hold is marked so the exit leaves the closed descriptor's number alone,
    # which by then may be a file the child opened since.
    global _HOLDS_GUARD, _HOLDS
    for hold in _HOLDS.values():
        if hold.fd is not None:
            with contextlib.suppress(OSError):
                os.close(hold.fd)
        hold.forked = True
    _HOLDS_GUARD = threading.Lock()
    _HOLDS = {}


# Every execution of this file registers one of these and the hook keeps that execution's globals for
# the life of the process: load this file once per version, never per call (j244; gzcoord/paths.py
# load_by_path).
os.register_at_fork(after_in_child=_forget_holds_in_child)


@contextlib.contextmanager
def agent_lock(agent: str | None = None, *, shared: bool = False):
    """Serialize the mutations of one agent's runtime state — the binding,
    the role history, the model profile, a role activation — across
    processes and across the threads of one: an exclusive flock on
    agents/<login>/.lock, held for the block, behind a per-agent thread
    lock. Re-entrant within the thread that holds it (an activation
    appends history under the lock it already holds): flock conflicts
    with itself across two descriptors, so the lock is taken once and
    nested uses count. Another thread waits for the holder's outermost
    exit. A reader that wants a consistent snapshot may take it `shared`;
    an exclusive request nested in a shared hold is refused, because the
    flock cannot be upgraded without letting go of it in between."""
    agent = agent or current_agent()
    with _HOLDS_GUARD:
        hold = _HOLDS.setdefault(agent, _AgentHold())
    me = threading.get_ident()
    if hold.owner == me:
        if hold.shared and not shared:
            raise RuntimeError(f"identity: an exclusive agent_lock({agent!r}) inside a shared one; take it exclusive at the outermost level")
        hold.depth += 1
        try:
            yield
        finally:
            hold.depth -= 1
        return
    hold.lock.acquire()
    try:
        directory = agent_state_dir(agent)
        os.makedirs(directory, exist_ok=True)
        fd = os.open(os.path.join(directory, ".lock"), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
        except BaseException:
            os.close(fd)
            raise
        hold.owner, hold.depth, hold.fd, hold.shared = me, 1, fd, shared
        try:
            yield
        finally:
            hold.owner, hold.depth, hold.fd = None, 0, None
            if not hold.forked:
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                finally:
                    os.close(fd)
    finally:
        # Last, after the flock and its descriptor: the next thread in
        # opens its own and finds nothing of this hold left.
        hold.lock.release()


def read_binding(agent: str | None = None, *, other_host: bool = False) -> Binding | dict:
    """The agent's runtime binding, or {} when none has been written.

    A binding that names a different agent than the directory it sits in
    is refused rather than trusted: the directory is keyed by the login,
    and a record disagreeing with it is a copied file, not a binding. So is
    one written on another host: the login is the identity, but the state
    is a runtime instance on one machine — a home directory shared or
    synced between hosts would otherwise let two instances of one login
    write over each other's binding (review, 2026-09-16). A move between
    hosts is a rebind there.

    `other_host=True` is that rebind's own read (tools/fabric/role.py, under
    the agent lock): it returns another host's binding so the rebind can
    replace it, knowing what it installed. Advising a rebind that then
    refused the same binding left a moved login no way back (external
    review F10). Nothing else trusts such a record.
    """
    agent = agent or current_agent()
    path = binding_path(agent)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return {}
    except ValueError as exc:
        raise SystemExit(f"identity: {path} is not valid JSON ({exc})")
    if not isinstance(data, dict):
        raise SystemExit(f"identity: {path} is not a JSON object")
    if data.get("agent") not in (None, agent):
        raise SystemExit(f"identity: {path} names agent {data.get('agent')!r}, "
                         f"but this is {agent!r}'s state directory")
    host = current_host()
    if data.get("host") not in (None, host) and not other_host:
        raise SystemExit(f"identity: {path} was written on host {data.get('host')!r}, but this is {host!r}: "
                         "the state directory is shared between hosts. Bind here (fabric-role bind <role>) "
                         "rather than trust another machine's binding.")
    return data


def write_binding(binding: dict, agent: str | None = None) -> str:
    """Write the agent's binding atomically. `agent` and `host` are stamped
    from the OS, never taken from the caller's dictionary. Callers that
    read first and write back go through update_binding, which holds the
    agent lock across both."""
    agent = agent or current_agent()
    record = dict(binding)
    record["agent"] = agent
    record["host"] = current_host()
    record["updated_at"] = now_iso()
    path = binding_path(agent)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    atomic_write(path, json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return path


def update_binding(mutate, agent: str | None = None) -> dict:
    """Read-modify-write under the agent lock: `mutate(binding)` returns
    the new record (or edits it in place and returns None). Two processes
    updating at once — a session-start hook and a rebind, two hooks of
    two sessions of one login — serialize here instead of the last writer
    silently winning."""
    agent = agent or current_agent()
    with agent_lock(agent):
        binding = read_binding(agent)
        new = mutate(binding)
        if new is None:
            new = binding
        write_binding(new, agent)
        return new


def append_history(record: dict, agent: str | None = None) -> str:
    """One JSON line appended to agents/<login>/role-history.jsonl, under
    the agent lock so two writers never interleave a line."""
    agent = agent or current_agent()
    path = os.path.join(agent_state_dir(agent), "role-history.jsonl")
    with agent_lock(agent):
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    return path


def append_line(path: str, line: str, *, max_bytes: int | None = None, wait: float | None = None) -> None:
    """One line appended to a per-agent log: O_APPEND, created 0600, the
    whole line written under an exclusive flock on the log itself, so
    parallel writers (subagents stopping at once, a hook beside a review)
    never interleave and a line longer than a pipe buffer stays whole.
    The flock is on the log, not agent_lock: a log written from a hook
    must not wait behind a binding's read-modify-write.

    With `max_bytes`, a log past it moves to `<path>.1` first, under
    `<path>.lock`: two writers seeing the same size would otherwise both
    rename, and the second would put a one-line file over the generation
    the first just kept. A writer that opened the log just before the
    rename appends to `.1`, which keeps the line.

    `wait` bounds each lock: None waits as long as the holder holds; a
    number of seconds raises TimeoutError (an OSError) past it, for a
    writer a stalled holder must not hang (a review that has posted)."""
    data = (line if line.endswith("\n") else line + "\n").encode("utf-8")
    os.makedirs(os.path.dirname(os.path.abspath(path)), mode=0o700, exist_ok=True)
    if max_bytes is not None:
        _rotate(path, max_bytes, wait)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_CLOEXEC, 0o600)
    try:
        _flock(fd, path, wait)
        while data:   # a short write (a full disk, a signal) is finished before another writer starts
            data = data[os.write(fd, data):]
    finally:
        os.close(fd)


def open_log_fd(path: str) -> int:
    """A descriptor on a per-agent log for a child to write its stderr to: O_APPEND 0600, created if absent.
    The child writes, not the caller, so there is no line to hand append_line; the descriptor is the one
    primitive rule 1 admits for it. The caller closes it."""
    return os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)


def _flock(fd: int, path: str, wait: float | None) -> None:
    if wait is None:
        fcntl.flock(fd, fcntl.LOCK_EX)
        return
    deadline = time.monotonic() + wait
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if time.monotonic() >= deadline:
                raise TimeoutError(f"{path} is locked by another writer") from None
            time.sleep(0.05)


def _rotate(path: str, max_bytes: int, wait: float | None) -> None:
    try:
        if os.path.getsize(path) <= max_bytes:
            return
    except FileNotFoundError:
        return
    fd = os.open(path + ".lock", os.O_WRONLY | os.O_CREAT | os.O_CLOEXEC, 0o600)
    try:
        # The mode above binds only a new file: a lock an older build left 0644 is narrowed here.
        os.fchmod(fd, 0o600)
        _flock(fd, path + ".lock", wait)
        try:
            if os.path.getsize(path) > max_bytes:
                os.replace(path, path + ".1")
        except FileNotFoundError:
            pass
    finally:
        os.close(fd)


def jobs_path(agent: str | None = None) -> str:
    return os.path.join(agent_state_dir(agent), "jobs.json")


def read_jobs(agent: str | None = None) -> dict:
    """The agent's job list (agent-fabric ADR-037): {"agent", "host",
    "seq", "jobs": [...]}, or an empty list when none has been written.
    Refused like a binding when it names another agent or was written on
    another host: the list is one runtime instance's, never a copy's."""
    agent = agent or current_agent()
    path = jobs_path(agent)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return {"agent": agent, "host": current_host(), "seq": 0, "jobs": []}
    except ValueError as exc:
        raise SystemExit(f"identity: {path} is not valid JSON ({exc})")
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise SystemExit(f"identity: {path} is not a job list")
    if data.get("agent") not in (None, agent):
        raise SystemExit(f"identity: {path} names agent {data.get('agent')!r}, but this is {agent!r}'s state directory")
    if data.get("host") not in (None, current_host()):
        raise SystemExit(f"identity: {path} was written on host {data.get('host')!r}, but this is "
                         f"{current_host()!r}: the state directory is shared between hosts")
    data.setdefault("seq", 0)
    return data


def update_jobs(mutate, agent: str | None = None) -> dict:
    """Read-modify-write of the job list under the agent lock, as
    update_binding: two sessions of one login, or the control agent adding
    the owner's job, serialize here. `mutate(doc)` edits the document in
    place or returns a new one; agent and host are stamped from the OS."""
    agent = agent or current_agent()
    with agent_lock(agent):
        doc = read_jobs(agent)
        new = mutate(doc)
        if new is None:
            new = doc
        new["agent"], new["host"], new["updated_at"] = agent, current_host(), now_iso()
        path = jobs_path(agent)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        atomic_write(path, json.dumps(new, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        return new


# The fleet hold (agent-fabric ADR-037 rule 13): present means held. Only
# the control agent's `hold`/`unhold` actions write it; the job tool, the
# status and the session-start hook read it. Its absence is the normal
# state, so a reader never creates it.
HOLD_REASON_MAX = 200
HOLD_DECISION = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.ASCII)


def hold_path(agent: str | None = None) -> str:
    return os.path.join(agent_state_dir(agent), "hold.json")


def read_hold(agent: str | None = None) -> dict | None:
    """The hold, {"agent", "host", "reason", "decision", "set_by", "set_at"},
    or None when the login is not held. A file that cannot be read as a
    hold is refused, never read as no hold: somebody wrote it to stop job
    starts, and a corrupt one must not be what lets them through."""
    agent = agent or current_agent()
    path = hold_path(agent)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return None
    except ValueError as exc:
        raise SystemExit(f"identity: {path} is not valid JSON ({exc}); the login counts as held until it is fixed or unhold removes it")
    if not isinstance(data, dict) or not isinstance(data.get("reason"), str):
        raise SystemExit(f"identity: {path} is not a hold; the login counts as held until unhold removes it")
    if data.get("agent") not in (None, agent):
        raise SystemExit(f"identity: {path} names agent {data.get('agent')!r}, but this is {agent!r}'s state directory")
    return data


def set_hold(reason: str, set_by: str, decision: str | None = None, agent: str | None = None) -> dict:
    """Write the hold, replacing one already set (a second `hold` restates
    the reason). `reason` is one line of at most HOLD_REASON_MAX
    characters; `decision`, when given, is a GZCoord MESSAGE-ID."""
    agent = agent or current_agent()
    if not isinstance(reason, str) or not reason.strip() or "\n" in reason or "\r" in reason or len(reason) > HOLD_REASON_MAX:
        raise ValueError(f"a hold's reason is one non-empty line of at most {HOLD_REASON_MAX} characters")
    if decision is not None and not HOLD_DECISION.fullmatch(decision):
        raise ValueError("a hold's decision is a MESSAGE-ID (a lowercase UUID)")
    with agent_lock(agent):
        # Stamped under the lock: of two holds racing, the one left standing
        # is the one with the later set_at.
        record = {"agent": agent, "host": current_host(), "reason": reason.strip(),
                  "decision": decision, "set_by": set_by, "set_at": now_iso()}
        path = hold_path(agent)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        atomic_write(path, json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return record


def clear_hold(agent: str | None = None) -> bool:
    """Lift the hold: True when one was removed, False when none was set."""
    agent = agent or current_agent()
    with agent_lock(agent):
        try:
            os.unlink(hold_path(agent))
        except FileNotFoundError:
            return False
    return True


# Plans the coordinator keeps (agent-fabric ADR-047): one file per plan in
# the agent's own state, written only here, under the agent lock.
PLAN_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}", re.ASCII)


def plans_dir(agent: str | None = None) -> str:
    return os.path.join(agent_state_dir(agent), "plans")


def plan_path(plan_id: str, agent: str | None = None) -> str:
    """agents/<login>/plans/<id>.json. The id is a slug: it names a file."""
    if not isinstance(plan_id, str) or not PLAN_ID.fullmatch(plan_id):
        raise SystemExit(f"identity: {plan_id!r} is not a plan id (lowercase letters, digits and dashes, at most 63)")
    return os.path.join(plans_dir(agent), plan_id + ".json")


def read_plan(plan_id: str, agent: str | None = None) -> dict | None:
    """The plan, or None when none has that id."""
    path = plan_path(plan_id, agent)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return None
    except ValueError as exc:
        raise SystemExit(f"identity: {path} is not valid JSON ({exc})")
    if not isinstance(data, dict) or not isinstance(data.get("steps"), list):
        raise SystemExit(f"identity: {path} is not a plan")
    return data


def list_plans(agent: str | None = None) -> list[dict]:
    """Every plan of the agent, by id."""
    try:
        names = sorted(n[:-5] for n in os.listdir(plans_dir(agent)) if n.endswith(".json"))
    except FileNotFoundError:
        return []
    return [p for p in (read_plan(n, agent) for n in names if PLAN_ID.fullmatch(n)) if p is not None]


def update_plan(plan_id: str, mutate, agent: str | None = None) -> dict:
    """Read-modify-write of one plan under the agent lock, as update_jobs.
    `mutate(doc)` gets the plan, or None when there is none yet, and edits it
    in place or returns the plan to keep; a SystemExit it raises leaves the
    file as it was. Nothing to keep (no plan, and mutate returned none) is
    refused, never written: a file holding null would read as no plan.
    The directory and the file are private (0700, 0600), as the state is."""
    agent = agent or current_agent()
    with agent_lock(agent):
        doc = read_plan(plan_id, agent)
        new = mutate(doc)
        if new is None:
            new = doc
        if not isinstance(new, dict):
            raise SystemExit(f"identity: plan {plan_id!r}: nothing to write (no plan, and none was made)")
        path = plan_path(plan_id, agent)
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        atomic_write(path, json.dumps(new, ensure_ascii=False, indent=2, sort_keys=True) + "\n", mode=0o600)
        return new


def launch_role_drift(binding: dict, environ: dict | None = None) -> str | None:
    """A session was launched with one role in its system prompt
    (AGENT_FABRIC_LAUNCH_ROLE, stamped by runtime/openrouter/launch); the
    binding may have been changed under it since, from a login shell.
    The two must not disagree silently: this is the one sentence both
    bin/fabric-status and the session-start hook print when they do.
    None when there is no stamp (not a fabric launch) or no drift."""
    env = os.environ if environ is None else environ
    launched = env.get("AGENT_FABRIC_LAUNCH_ROLE")
    if not launched:
        return None
    current = binding.get("role")
    if launched == current:
        return None
    return (f"launched as {launched}, binding now {current or '(none)'} — this session's prompt "
            f"still holds {launched}; relaunch to hold {current or 'no role'}")


_WORKINGCOPY_LOCK = threading.Lock()
_WORKINGCOPY: list = [None, None]


def _workingcopy():
    """tools/fabric/workingcopy.py, loaded by path so this file works from
    any cwd and any sys.path."""
    file = os.path.join(FABRIC_ROOT, "tools", "fabric", "workingcopy.py")
    st = os.stat(file)
    version = (file, st.st_mtime_ns, st.st_size, st.st_ino, st.st_ctime_ns)
    # Cached: a daemon asks on every request and executing the file each
    # time is a load saved per request. The version keys it, so a
    # rewritten file is read on the next call.
    with _WORKINGCOPY_LOCK:
        if _WORKINGCOPY[0] != version:
            loader = importlib.machinery.SourceFileLoader("fabric_workingcopy", file)
            if _WORKINGCOPY[0] is not None:
                # A reload, so a long-lived process: compiled from the source, never
                # from a __pycache__ entry (importlib trusts a .pyc whose mtime in
                # whole seconds and size match, which cp -p and rsync -a keep). The
                # first load of a process keeps the .pyc: compiling costs a
                # short-lived tool tens of ms (#852, j244).
                def from_source(fullname):
                    code = compile(loader.get_data(file), file, "exec", dont_inherit=True)
                    # The entry left beside the source would be trusted by the next process's
                    # first load, a restarted agentd's for its whole life (#852 F3).
                    try:
                        os.unlink(importlib.util.cache_from_source(file))
                    except OSError:
                        pass
                    return code
                loader.get_code = from_source
            spec = importlib.util.spec_from_file_location("fabric_workingcopy", file, loader=loader)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            _WORKINGCOPY[:] = [version, module]
        return _WORKINGCOPY[1]


def _frozen(cls):
    """dataclass(frozen=True) for a module that tools load by path, which nothing registers in sys.modules: with
    `from __future__ import annotations` dataclasses reads each string annotation through sys.modules[cls.__module__]
    and fails on the missing entry (3.14). The stand-in lives for this one call."""
    # One lock per process, kept in dataclasses' own namespace: tools load this file by path, each load has its own
    # globals, and two loads in two threads (agentd's identity and tokens sections) would otherwise see each other's
    # stand-in present, install none, and lose it under the dataclass call when the first deletes it.
    with vars(dataclasses).setdefault("_fabric_identity_standin_lock", threading.RLock()):
        name = cls.__module__
        standin = name not in sys.modules
        if standin:
            sys.modules[name] = types.ModuleType(name)
        try:
            return dataclasses.dataclass(frozen=True)(cls)
        finally:
            if standin:
                del sys.modules[name]


@_frozen
class AgentIdentity:
    """Who the agent is: the login, the host it runs on, the GZCoord address composed once from both
    (SPEC §3.1), so a message written by hand takes it as printed rather than rebuilt from two fields."""
    agent: str
    host: str
    address: str


@_frozen
class ProjectContext:
    """The project and working copy the agent is on. `source` says where `project` came from ("working-copy",
    "binding" or None); the working copy is a path and an id, never a name."""
    project: str | None
    source: str | None
    working_copy: str | None
    working_copy_id: str | None
    remote: str | None


@_frozen
class BindingRecord:
    """What the agent's binding file records, as written and not resolved: `file` is where it sits (a path,
    existing or not); `project` and `working_copy` are the binding's own, which differ from ProjectContext's when
    `cwd` sits in another checkout. Empty and non-string values read as None; `present` says a file is there,
    which an empty record does not (a missing binding and a `{}` one both read all None)."""
    file: str
    present: bool
    role: str | None
    project: str | None
    working_copy: str | None
    session: str | None = None   # as recorded and unchecked: a reader that resumes it validates its shape (sessions.py)
    updated_at: str | None = None   # as recorded and unchecked: fabric-status prints it


@_frozen
class AgentContext(collections.abc.Mapping):
    """What resolve_context answers, and with binding_record() the only place a binding's content is read into.
    tools/fabric/context_reads.py refuses a module that names binding.json or builds its path; a path handed on as a
    value (whoami()["binding"]) is beyond a syntax checker, so that rule is held by review too. Built by resolve_context alone.

    As a Mapping it reads as the flat dict `--json` prints and callers took before this type existed
    (as_dict()), so none of them changed shape; `binding` carries what that dict never held."""
    identity: AgentIdentity
    project: ProjectContext
    role: str | None
    session: str | None
    cwd: str
    fabric_root: str
    state_dir: str
    binding: BindingRecord

    def as_dict(self) -> dict:
        i, p = self.identity, self.project
        return {
            "agent": i.agent, "host": i.host, "address": i.address, "role": self.role,
            "project": p.project, "project_source": p.source,
            "working_copy": p.working_copy, "working_copy_id": p.working_copy_id, "remote": p.remote,
            "session": self.session, "cwd": self.cwd, "fabric_root": self.fabric_root, "state_dir": self.state_dir,
        }

    def __getitem__(self, key: str):
        return self.as_dict()[key]

    def __iter__(self):
        return iter(self.as_dict())

    def __len__(self) -> int:
        return len(self.as_dict())


def _text(value) -> str | None:
    return value if isinstance(value, str) and value else None


def binding_record(agent: str | None = None, *, rebind: bool = False) -> BindingRecord:
    """The agent's binding alone, without resolving the checkout cwd sits in: a reader that wants only its own role,
    project and working copy must not lose them to an unregistered marker or a broken registry in an unrelated
    checkout (#511 F15). What resolve_context's `.binding` holds, read the same way; another host's record reads empty.
    Raises what read_binding raises (an unreadable or foreign binding), which the caller decides on."""
    agent = agent or current_agent()
    binding = read_binding(agent, other_host=rebind)
    if binding.get("host") not in (None, current_host()):
        binding = {}
    return _record(agent, binding)


def _record(agent: str, binding: dict) -> BindingRecord:
    # The one builder binding_record and resolve_context share, so their `.binding` cannot drift apart.
    path = binding_path(agent)
    return BindingRecord(file=path, present=os.path.lexists(path), role=_text(binding.get("role")),
                         project=_text(binding.get("project")), working_copy=_text(binding.get("working_copy")),
                         session=_text(binding.get("session")), updated_at=_text(binding.get("updated_at")))


def _current_project(workingcopy, project):
    # A binding written before a rename (`renamed_from`) names the old id; the context is the project it became. The
    # record itself (`.binding`) stays the file as written. An id the registry does not hold, or a registry that cannot
    # be read, keeps the id as bound: a broken registry must not lose the binding's project (binding_record, #511 F15).
    # AttributeError: a registry whose `projects` is no mapping; TypeError: a bound project that is no string.
    try:
        return workingcopy.canonical_project(project, workingcopy.load_registry()) or project
    except (OSError, ValueError, AttributeError, TypeError):
        return project


def current_project(project: str | None) -> str | None:
    """`project` as the registry names it now (an old id from `renamed_from` resolves), else as given. For the readers of a
    binding record, which stays the file as written: what they stamp or report is the current id (ADR-002 §5 rule 10)."""
    return _current_project(_workingcopy(), project) if project else project


def resolve_context(cwd: str | None = None, session: str | None = None,
                    agent: str | None = None, rebind: bool = False) -> AgentContext:
    """The agent plus everything bound to it right now.

    `project` comes from the working copy `cwd` sits in when that copy is a
    registered project; otherwise from the agent's binding (the project the
    role was activated for). `project_source` says which. The working copy
    is reported as a path and as its basename — the basename is a label
    for humans and logs, never an identity. With `rebind`, another host's
    binding is not refused but counts as none: a bind or unbind is about
    to replace it, and its project and role are that host's, not ours.
    """
    agent = agent or current_agent()
    cwd = os.path.abspath(cwd or os.getcwd())
    workingcopy = _workingcopy()
    wc = workingcopy.resolve(cwd)
    binding = read_binding(agent, other_host=rebind)
    if binding.get("host") not in (None, current_host()):
        binding = {}
    if wc.get("project"):
        project, source = wc["project"], "working-copy"
    elif binding.get("project"):
        project, source = _current_project(workingcopy, binding["project"]), "binding"
    else:
        project, source = None, None
    host = current_host()
    return AgentContext(
        identity=AgentIdentity(agent=agent, host=host, address=f"{host}/{agent}"),
        project=ProjectContext(project=project, source=source, working_copy=wc.get("path"),
                               working_copy_id=wc.get("id"), remote=wc.get("remote")),
        role=binding.get("role"),
        session=session or os.environ.get("CLAUDE_SESSION_ID"),
        cwd=cwd,
        fabric_root=FABRIC_ROOT,
        state_dir=agent_state_dir(agent),
        binding=_record(agent, binding),
    )


def main(argv: list[str] | None = None) -> int:
    import argparse   # the command line only; importers never need it
    ap = argparse.ArgumentParser(description="Resolve the current agent identity and its runtime context.")
    ap.add_argument("--json", action="store_true", help="print the full context as JSON")
    ap.add_argument("--host", action="store_true", help="print the host label only")
    ap.add_argument("--role", action="store_true",
                    help="print the role this agent's binding holds (empty when none) — the binding alone, no working-copy resolution")
    ap.add_argument("--cwd", default=None, help="resolve working copy and project as seen from this directory")
    ap.add_argument("--session", default=None, help="session identifier to record in the context")
    args = ap.parse_args(argv)
    if args.host:
        print(current_host())
        return 0
    if args.role:
        print(binding_record().role or "")
        return 0
    if args.json:
        print(json.dumps(resolve_context(args.cwd, args.session).as_dict(), ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    print(current_agent())
    return 0


if __name__ == "__main__":
    sys.exit(main())
