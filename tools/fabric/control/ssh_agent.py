"""tools/fabric/control/ssh_agent.py — the `ssh-agent` read op (j248, REQUEST 01a27f78-523a-75c1-a1d7-15b4850d1d18).

WHY. A key loaded into an account's ssh-agent is only as safe as the agent holding it: the same process before and after
the load, a core limit of 0, an environ no other process can read, no drop-in that changes any of it. The operator checks that
from outside the account, and a direct /proc read of another login is refused by policy ("another login's processes are
reached only through the fabric's commands"), so the account's own control agent reads its own agent and says what it saw.

CONTRACT  (an operator's read, unsigned; not in opnames.PUBLIC_OPS; the request carries no argument)
  section() -> {"status": "ok", "unit": {...}, "agent": {...} | None, "keys": {...}}
    unit   {"name": "ssh-agent.service", "load": "loaded"|"not-found"|..., "active": "active"|"inactive"|...,
            "sub": SubState, "fragment": path|None, "drop_ins": [path...], "limit_core": "0"|"infinity"|N|None}
           Paths only: a drop-in's text is never read (it may carry an Environment= value).
           "truncated": {"drop_ins": n} when the list was cut (SIZE, below).
    agent  None unless the unit is active with a MainPID; else
           {"pid", "start_tick": /proc/<pid>/stat field 22, "started": ExecMainStartTimestamp as systemd prints it,
            "cmdline": [argv...] (the socket path an `-a` names is replaced by "<socket>"),
            "cgroup": [lines of /proc/<pid>/cgroup], "core_limit": {"soft", "hard"},
            "environ_owner": {"uid", "user"}: the owner of the /proc/<pid>/environ file. A healthy ssh-agent
            makes itself non-dumpable, so the kernel gives its /proc files to root: root is the protective value,
            and the account's own uid would mean other processes of the account can read the agent's memory,
            "unreadable": [field names that could not be read], "truncated": {field: dropped count} when capped}
           A field that could not be read is null and named in `unreadable`: never a plausible default.
    keys   {"status": "ok", "loaded": [{"bits", "fingerprint", "comment", "type"}], "truncated": {"loaded": n}}   `ssh-add -l` listed them
           {"status": "none"}                 the agent holds no identity (ssh-add exit 1)
           {"status": "absent"}               no agent to ask
           {"status": "unknown", "reason"}    ssh-add could not answer, or printed what is not its list form
  An absent unit or an inactive agent is said (unit.load / unit.active, agent null, keys absent), not an error.
  {"status": "unknown", "reason"} instead of the whole section when systemctl itself cannot answer.

SIZE: the reply is posted as a JSON string inside a JSON message and the relay refuses over 128 KiB, so every list (cmdline,
cgroup, drop_ins, loaded) is capped by count and, last, halved largest-first until the doubly-encoded reply fits
MAX_POSTED_BYTES; each cut is counted in the owning block's `truncated`, and the fabric-ctl table says how many rows it hid.

NEVER: key material (ssh-add -l prints a fingerprint, not a key), the agent's socket handed to the caller (it is used
here, once, by ssh-add, and its path is not in the reply), the environ's content (only its owner), a drop-in's text.

ssh-add is asked only while the unit is active: the unit is socket-activated, so connecting to its socket with no agent
running would START one, and a read op must not change what it reads.
"""
from __future__ import annotations

import json
import os
import pwd
import re
import subprocess
from typing import Any, Callable

import process

UNIT = "ssh-agent.service"
CALL_TIMEOUT_S = 5
_PROPS = ("LoadState", "ActiveState", "SubState", "MainPID", "ExecMainStartTimestamp", "LimitCORE", "FragmentPath", "DropInPaths")
# Bounds on what a request's reply may carry from a process the account runs: an agent's comment is whatever its owner typed.
MAX_KEYS = 200
MAX_TEXT = 300
MAX_ARGS = 64
MAX_CGROUP = 16
MAX_DROP_INS = 64
# The reply is posted as a JSON string inside a JSON message and the relay refuses over 128 KiB: control characters
# grow sevenfold by that double encoding, so the element caps alone do not bound the size. Measured as posted.
MAX_POSTED_BYTES = 100_000

# `ssh-add -l`: "<bits> <fingerprint> <comment> (<TYPE>)"; the comment may hold spaces and parentheses, the type is the last group.
_KEY_LINE = re.compile(r"(\d+) (\S+) (.*) \(([A-Za-z0-9@._-]+)\)", re.ASCII)
_CORE_LIMIT = re.compile(r"Max core file size\s+(\S+)\s+(\S+)(?:\s+\S+)?\s*", re.ASCII)

Run = Callable[..., subprocess.CompletedProcess]


def _run(argv: list[str], *, env: dict, timeout: float = CALL_TIMEOUT_S) -> subprocess.CompletedProcess:
    # run_bounded ends the whole tree on a timeout: a hung ssh-add is not left behind.
    return process.run_bounded(argv, timeout=timeout, label="ssh-agent", stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               encoding="utf-8", errors="replace", cwd="/", env=env, stdin=subprocess.DEVNULL)


def _env(*, home: str | None, extra: dict | None = None) -> dict:
    # Not the session's: only what systemctl needs to find this account's user manager, and a fixed locale so the
    # output is the form parsed below. The agent's own socket is never inherited from the daemon's environment.
    keep = {k: os.environ[k] for k in ("PATH", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS") if k in os.environ}
    return {**keep, "HOME": home or os.path.expanduser("~"), "LC_ALL": "C", **(extra or {})}


def _clip(s: str) -> str:
    return s if len(s) <= MAX_TEXT else s[:MAX_TEXT] + "…"


def _show(run: Run, home: str | None) -> dict[str, str]:
    argv = ["systemctl", "--user", "show", UNIT, *(f"--property={p}" for p in _PROPS)]
    r = run(argv, env=_env(home=home))
    if r.returncode != 0:
        lines = [ln for ln in (r.stderr or "").strip().splitlines() if ln.strip()]
        raise _Unknown(f"systemctl --user show exited {r.returncode}" + (f": {_clip(lines[-1])}" if lines else ""))
    props = dict(ln.split("=", 1) for ln in (r.stdout or "").splitlines() if "=" in ln)
    # DropInPaths too: a systemd that does not know it prints nothing, which must not read as "no drop-ins".
    missing = [k for k in ("LoadState", "ActiveState", "DropInPaths") if k not in props]
    if missing:
        raise _Unknown(f"systemctl --user show answered without {' and '.join(missing)}")
    return props


class _Unknown(Exception):
    pass


def _unit(props: dict[str, str]) -> dict:
    # `show` prints a property it has no value for as an empty string; that is "none", not a value.
    drop_ins = [_clip(p) for p in props["DropInPaths"].split(" ") if p]
    out = {"name": UNIT, "load": props["LoadState"], "active": props["ActiveState"], "sub": props.get("SubState") or None,
           "fragment": _clip(props["FragmentPath"]) if props.get("FragmentPath") else None, "drop_ins": drop_ins[:MAX_DROP_INS],
           "limit_core": props.get("LimitCORE") or None}
    if len(drop_ins) > MAX_DROP_INS:
        out["truncated"] = {"drop_ins": len(drop_ins) - MAX_DROP_INS}
    return out


def _start_tick(stat_text: str) -> int:
    # comm (field 2) is parenthesised and may hold spaces and parentheses: the fields after it start after the LAST ')'.
    rest = stat_text[stat_text.rindex(")") + 1:].split()
    return int(rest[22 - 3])   # field 22 is the 20th after pid and comm: rest[0] is field 3


def _core_limit(text: str) -> dict:
    for ln in text.splitlines():
        m = _CORE_LIMIT.fullmatch(ln)
        if m:
            return {"soft": m.group(1), "hard": m.group(2)}
    raise ValueError("no `Max core file size` line")


def _agent(pid: int, props: dict[str, str], proc: str) -> dict:
    base = os.path.join(proc, str(pid))
    out: dict[str, Any] = {"pid": pid, "start_tick": None, "started": props.get("ExecMainStartTimestamp") or None, "cmdline": None,
                           "cgroup": None, "core_limit": None, "environ_owner": None}
    unreadable: list[str] = []

    def read(field: str, fn: Callable[[], Any]) -> None:
        try:
            out[field] = fn()
        except (OSError, ValueError, IndexError):
            unreadable.append(field)   # the process may have exited between the pid and now: said, never defaulted

    def text(name: str) -> str:
        with open(os.path.join(base, name), encoding="utf-8", errors="replace") as fh:
            return fh.read()

    def environ_owner() -> dict:
        uid = os.stat(os.path.join(base, "environ")).st_uid
        try:
            user = pwd.getpwuid(uid).pw_name
        except KeyError:
            user = None
        return {"uid": uid, "user": user}

    read("start_tick", lambda: _start_tick(text("stat")))
    # Whole, here: _socket needs the real `-a` path; section() redacts it before the reply leaves.
    read("cmdline", lambda: text("cmdline").rstrip("\0").split("\0"))
    read("cgroup", lambda: [_clip(ln) for ln in text("cgroup").splitlines()])
    read("core_limit", lambda: _core_limit(text("limits")))
    read("environ_owner", environ_owner)
    if out["started"] is None:
        unreadable.append("started")
    out["unreadable"] = unreadable
    if isinstance(out["cgroup"], list) and len(out["cgroup"]) > MAX_CGROUP:
        out["truncated"] = {"cgroup": len(out["cgroup"]) - MAX_CGROUP}
        out["cgroup"] = out["cgroup"][:MAX_CGROUP]
    return out


# ssh-agent's getopt string is "cDdksE:a:O:P:t:": a cluster such as `-Da /path` or `-Da/path` is valid, and the options
# that take a value take the rest of the word, else the next word.
_VALUE_OPTS = "EaOPt"


def _socket_words(argv: list) -> list[tuple[int, int]]:
    """Where the command line names the agent's socket, as (word index, offset in that word): the socket text is
    argv[index][offset:]. One parse for _socket (which path to ask) and _redact (what to hide), so they cannot disagree."""
    found, i = [], 1   # word 0 is the program
    while i < len(argv):
        w = argv[i]
        if w == "--" or not w.startswith("-") or w == "-":
            break   # getopt stops at the first word that is no option
        for j in range(1, len(w)):
            if w[j] in _VALUE_OPTS:
                if j + 1 < len(w):
                    value_at = (i, j + 1)
                elif i + 1 < len(argv):
                    value_at, i = (i + 1, 0), i + 1
                else:
                    break
                if w[j] == "a":
                    found.append(value_at)
                break
        i += 1
    return found


def _redact(argv: list, sock: str | None) -> tuple[list, int]:
    """The command line as the reply carries it: the socket path (as _socket_words finds it, or anywhere in a word) is the
    one capability-bearing name on it and is never handed to the caller. Every word is clipped; capped at MAX_ARGS; returns the dropped count."""
    hidden = dict(_socket_words(argv))
    out = []
    for i, a in enumerate(argv):
        if i in hidden:
            a = a[:hidden[i]] + "<socket>"
        elif sock and sock in a:
            a = a.replace(sock, "<socket>")
        out.append(_clip(a))   # after the replacement: the clip can then never keep a part of the path
    return out[:MAX_ARGS], max(0, len(out) - MAX_ARGS)


def _socket(agent: dict, runtime_dir: str | None) -> str | None:
    """Where this unit's agent listens: the `-a <path>` its command line names, else the socket unit's own
    $XDG_RUNTIME_DIR/ssh-agent.socket (ssh-agent.socket's ListenStream, which hands `ssh-agent -D` its descriptor)."""
    argv = agent.get("cmdline") or []
    for i, off in reversed(_socket_words(argv)):   # getopt keeps the last -a
        if os.path.isabs(argv[i][off:]):
            return argv[i][off:]
    return os.path.join(runtime_dir, "ssh-agent.socket") if runtime_dir else None


def _keys(run: Run, home: str | None, sock: str | None) -> dict:
    if sock is None:
        return {"status": "unknown", "reason": "no socket to ask: no -a in the agent's command line and no XDG_RUNTIME_DIR"}
    try:
        r = run(["ssh-add", "-l"], env=_env(home=home, extra={"SSH_AUTH_SOCK": sock}))
    except subprocess.TimeoutExpired:
        return {"status": "unknown", "reason": f"ssh-add -l gave no answer within {CALL_TIMEOUT_S} s"}
    except OSError as e:
        return {"status": "unknown", "reason": f"ssh-add could not be run ({e.strerror or e})"}
    if r.returncode == 1:
        return {"status": "none"}   # "The agent has no identities."
    if r.returncode != 0:
        return {"status": "unknown", "reason": f"ssh-add -l exited {r.returncode}"}   # 2: no connection; its stderr names the socket, so it is not echoed
    loaded = []
    lines = [ln for ln in (r.stdout or "").splitlines() if ln]
    for ln in lines[:MAX_KEYS]:
        m = _KEY_LINE.fullmatch(ln)
        if not m:
            # A line not in the list form could be anything the agent or ssh-add printed: it is not echoed.
            return {"status": "unknown", "reason": "ssh-add -l printed a line that is not `<bits> <fingerprint> <comment> (<type>)`"}
        loaded.append({"bits": int(m.group(1)), "fingerprint": m.group(2), "comment": _clip(m.group(3)), "type": m.group(4)})
    if not loaded:
        return {"status": "unknown", "reason": "ssh-add -l exited 0 and listed nothing"}
    out: dict[str, Any] = {"status": "ok", "loaded": loaded}
    if len(lines) > MAX_KEYS:
        out["truncated"] = {"loaded": len(lines) - MAX_KEYS}
    return out


def section(home: str | None = None, run: Run = _run, proc: str = "/proc", runtime_dir: str | None = None) -> dict:
    # Every return path is fitted, the inactive-unit ones too: their drop-in names are the account's text as well.
    return _fit(_section(home, run, proc, runtime_dir))


def _section(home: str | None, run: Run, proc: str, runtime_dir: str | None) -> dict:
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR") if runtime_dir is None else runtime_dir
    try:
        props = _show(run, home)
    except subprocess.TimeoutExpired:
        return {"status": "unknown", "reason": f"the user manager gave no answer within {CALL_TIMEOUT_S} s"}
    except OSError as e:
        return {"status": "unknown", "reason": f"systemctl could not be run ({e.strerror or e})"}
    except _Unknown as e:
        return {"status": "unknown", "reason": str(e)}
    unit = _unit(props)
    out: dict[str, Any] = {"status": "ok", "unit": unit, "agent": None, "keys": {"status": "absent"}}
    if unit["active"] != "active":
        return out
    try:
        pid = int(props.get("MainPID", ""))
    except ValueError:
        return {**out, "keys": {"status": "unknown", "reason": "the unit is active and systemctl gave no MainPID"}}
    if pid <= 0:
        return {**out, "keys": {"status": "unknown", "reason": "the unit is active and has no MainPID"}}
    agent = _agent(pid, props, proc)
    out["agent"] = agent
    sock = _socket(agent, runtime_dir)
    if agent["start_tick"] is None:
        # The process was gone (or unreadable) when read: connecting to the socket of a socket-activated unit would start
        # a new agent and report ITS keys under a pid that no longer exists.
        out["keys"] = {"status": "unknown", "reason": "the agent's /proc entry could not be read (it may have exited during the read); ssh-add was not asked"}
    else:
        out["keys"] = _keys(run, home, sock)
        # An agent that exited after the read above and was replaced (or started by the connection itself) is not the one
        # whose pid and start tick the reply names.
        if out["keys"]["status"] in ("ok", "none") and _tick_now(pid, proc) != agent["start_tick"]:
            out["keys"] = {"status": "unknown", "reason": "the agent's start tick changed while ssh-add was asked: not the process this reply names"}
    if isinstance(agent["cmdline"], list):
        agent["cmdline"], dropped = _redact(agent["cmdline"], sock)
        if dropped:
            agent["truncated"] = {**agent.get("truncated", {}), "cmdline": dropped}
    return out


def _posted(section: dict) -> int:
    return len(json.dumps(json.dumps(section)))


def _fit(section: dict) -> dict:
    """Drop list tails, largest list first, until the reply as posted fits MAX_POSTED_BYTES; each drop is counted in
    `truncated` (shown by the table), never silent."""
    if "unit" not in section:
        return section   # the section that could not be read: a reason and nothing to cut

    def lists() -> list[tuple[list, dict, str]]:
        found = []
        for holder, key in ((section.get("agent"), "cmdline"), (section.get("agent"), "cgroup"), (section["unit"], "drop_ins"), (section.get("keys"), "loaded")):
            if isinstance(holder, dict) and isinstance(holder.get(key), list) and holder[key]:
                found.append((holder[key], holder, key))
        return found
    while _posted(section) > MAX_POSTED_BYTES:
        candidates = lists()
        if not candidates:
            break   # nothing left to drop: what remains is systemd's and the kernel's own short text, not the account's
        items, holder, key = max(candidates, key=lambda c: len(json.dumps(c[0])))
        keep = len(items) // 2
        holder["truncated"] = {**holder.get("truncated", {}), key: holder.get("truncated", {}).get(key, 0) + len(items) - keep}
        holder[key] = items[:keep]
    return section


def _tick_now(pid: int, proc: str) -> int | None:
    try:
        with open(os.path.join(proc, str(pid), "stat"), encoding="utf-8", errors="replace") as fh:
            return _start_tick(fh.read())
    except (OSError, ValueError, IndexError):
        return None
