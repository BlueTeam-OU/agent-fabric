#!/usr/bin/env python3
"""bin/fabric-host — the coordinator's door to the hosts the agents live on.

  fabric-host list                                  hosts and placements (the hosts registry, found by tools/fabric/roots.py)
  fabric-host <host> check                          the host answers as the id it is registered under
  fabric-host <host> run [--as <login>] [--tty] -- <cmd>...   one command there (runtime/hostexec/hostexec)
  fabric-host <host> moveto <login> [<clone>]       an interactive shell as that account, in its workspace
  fabric-host <host> rename <login> <old> <new> [--dry-run]   provisioning/rename_working_copy.py, run there
  fabric-host <host> persist                        every placement survives the host's reboot (linger; the record snapshot on Qubes),
                                                    and the host settings the fabric needs are made and kept (reserved ports, ADR-064; the account
                                                    memory quota, ADR-010 rule 15), and the cpu shims are installed (ADR-010 rule 9);
                                                    with no placements the accounts step is skipped (one line says so) and the other two run
  fabric-host <host> drain <login> [harvest flags...] > drain.tar   the account's memory as a bundle (stdout) — the sudo
                                                                   fallback; the drain is fabric-ctl <login> memory (docs/adr/ADR-029-the-control-plane-a-control-agent-per-account.md)
  fabric-host ssh-pin <login>                       how to enter that account: `ssh <address> <port>` when its host's registry entry has a pinned
                                                    sshd, else `sudo` (moveto's default for --via, ADR-048)
  fabric-host placement <login>                     where that account lives, relative to this host: `local`, `remote <host>` (placed on
                                                    another host: entered by ssh only) or `none` (placed nowhere)

Every subcommand is the same operation on every host: the local one is
reached directly (today's sudo and filesystem access, unchanged), any
other over ssh, with the same worker on the far side — the backend
follows the host this runs on, never the caller (a row's ssh null is
local on that host only). What the coordinator keeps
to itself (its own store, the API keys) never goes through here; what is
host-local (accounts, homes, installers, a shell, a rename, a drain)
always does. A path given as @fabric/<rel> is under the fabric checkout
on the TARGET host, wherever its operator keeps it. ADR-010.

Contract (ADR-040 Wave 9; ported from the bash fabric-host, which this keeps):
  registry  roots.hosts_registry(engine=code_root()): AGENT_FABRIC_HOSTS_REGISTRY,
            else the operator's tree, else THIS checkout's — whatever
            AGENT_FABRIC_ROOT (every session exports one) names. An answer
            roots cannot give is a refusal (exit 1), never the checkout's own
            file. It is exported, so hostexec, which keeps its own default,
            reads the same registry when this runs it.
  exit      2 for a usage error, and for persist on a host the registry does not list; 1 for an unresolvable registry or one of the
            wrong shape (hosts, placement), a host that does not answer or answers under another name (check runs hostexec as a
            child and reports any failure of it so, also a registry file it could not read: hostexec's words, exit 1); otherwise the
            command's (run, moveto, rename and drain exec hostexec, whose own refusal of a registry file that cannot be read is
            exit 2; persist runs its steps as children (persist_accounts.py, persist_host_settings.py, install_cpu_shims.py) and
            exits with the worst status; on a host with no placements it skips the accounts step, says so on stderr, and
            exits with the worse of the other two).
"""
from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
HX = os.path.join(ROOT, "runtime", "hostexec", "hostexec")
USAGE_SUBCOMMANDS = "list | check | run | moveto | rename | persist | drain | ssh-pin | placement"
# The bash had no bound on `check`; a host that answers nothing for this long is unreachable. The kernel's own TCP connect
# limit (about two minutes) ends an attempt on a host that is down earlier; this bounds one that connects and then says nothing.
CHECK_TIMEOUT_S = 300
# One persist step on one host: the account step takes the snapshot lock (30 s) and one loginctl (60 s) per login.
PERSIST_TIMEOUT_S = 1800


LOGIN_NAME = re.compile(r"[a-z_][a-z0-9_-]*")   # propertyNames of the registry's placement (projects/schemas)


class Refused(Exception):
    def __init__(self, message: str, status: int = 2) -> None:
        super().__init__(message)
        self.status = status


# The fleet's pinned interpreter on the target host (runtime/python.json); the
# provisioning entries run on it, never on whatever python3 the host has.
FABRIC_PYTHON = "/usr/local/bin/fabric-python"


def usage_lines() -> str:
    """The synopsis block alone: what `fabric-host` prints for -h and for a
    missing argument."""
    lines = (__doc__ or "").split("\n")
    return "\n".join(lines[:lines.index("", 2)]) + "\n"


def resolve_registry() -> str:
    sys.path.insert(0, HERE)
    try:
        import roots
        path = roots.hosts_registry(engine=roots.code_root())
    except Exception as e:  # noqa: BLE001 — any failure of the resolver is one refusal, never a fallback
        raise Refused(f"cannot resolve the hosts registry (tools/fabric/roots.py failed: {e.__class__.__name__}: {e})", 1) from None
    if not path:
        raise Refused("cannot resolve the hosts registry (tools/fabric/roots.py gave no path)", 1)
    return path


def load_registry(path: str, *, leave_unreadable_to_hostexec: bool = False) -> dict:
    """The registry, its shape checked. With leave_unreadable_to_hostexec a file that cannot be read or parsed gives {} instead of a
    refusal: the subcommands that exec hostexec keep its words and its exit 2 for that (and for its own --help and argv errors, which
    it only reaches after reading the file); only a registry it would read leniently, of the wrong shape, is refused here."""
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as e:
        if leave_unreadable_to_hostexec:
            return {}
        raise Refused(f"the hosts registry {path} is unreadable ({e.__class__.__name__})", 1) from None
    if not isinstance(doc, dict):
        raise Refused(f"the hosts registry {path} is not an object", 1)
    # The shape every subcommand reads is checked once, here: a wrong type is one line and exit 1, never a traceback and never
    # an empty answer (an absent key is the contract's own default, a present key of the wrong type is a broken registry).
    # `in`, not `.get() is not None`: a present null is a wrong type, and the schema allows neither key to be null.
    if "hosts" in doc and not (isinstance(doc["hosts"], dict) and all(isinstance(h, dict) for h in doc["hosts"].values())):
        raise Refused(f"the hosts registry {path}: 'hosts' must map each host id to an object", 1)
    if "placement" in doc and not (isinstance(doc["placement"], dict) and all(isinstance(p, str) for p in doc["placement"].values())):
        raise Refused(f"the hosts registry {path}: 'placement' must map each login to a host id", 1)
    return doc


def list_text(reg: dict, here: str) -> str:
    """`here` is this machine's host id: the backend hostexec takes follows where it runs (a row's ssh null is local on that host only)."""
    hosts = reg.get("hosts") or {}
    placement = reg.get("placement") or {}
    out = []
    for hid, h in sorted(hosts.items()):
        where = "this host (direct)" if hid == here else f"ssh {h['ssh']}" if h.get("ssh") is not None else "no ssh route from here"
        for key in ("platform", "operator"):
            if not isinstance(h.get(key), str):
                raise Refused(f"the hosts registry: host {hid} has no '{key}' (a string)", 1)
        out.append(f"{hid:20} {h['platform']:14} operator {h['operator']:12} {where}")
        placed = sorted(login for login, p in placement.items() if p == hid)
        out.append("                     accounts: " + (", ".join(placed) or "(none placed)"))
    unplaced = sorted(login for login, p in placement.items() if p not in hosts)
    if unplaced:
        out.append("placed on an unknown host: " + ", ".join(unplaced))
    return "".join(line + "\n" for line in out)


def ssh_pin(reg: dict, login: str) -> str:
    """`ssh <address> <port>` when the host the login is placed on has a pinned sshd (ADR-048 §5 rule 5: `sshd`,
    never `ssh`, which is the coordinator's destination and means something else), else `sudo`: the registry
    saying nothing, a login placed nowhere or a host with no keys is the contract's own default, not a guess."""
    host = (reg.get("placement") or {}).get(login)
    entry = (reg.get("hosts") or {}).get(host) if isinstance(host, str) else None
    sshd = entry.get("sshd") if isinstance(entry, dict) else None
    if (isinstance(sshd, dict) and isinstance(sshd.get("address"), str) and sshd["address"]
            and isinstance(sshd.get("port"), int) and not isinstance(sshd["port"], bool)
            and isinstance(sshd.get("host_keys"), list) and sshd["host_keys"]):
        return f"ssh {sshd['address']} {sshd['port']}"
    return "sudo"


def placement_of(reg: dict, login: str, here: str) -> str:
    """`local`, `remote <host>` or `none`. A placement that is not a host name is `none`, as in ssh_pin: the registry
    saying nothing about a login is not a guess at another host. A host the registry does not list is still remote:
    it is not `here`, and its missing sshd entry is for the caller to refuse."""
    host = (reg.get("placement") or {}).get(login)
    # A login the schema would not admit is no placement: moveto puts the name in an ssh destination, where a
    # leading `-` is an option. The registry is not validated here, so the pattern is held at the reader too.
    if not isinstance(host, str) or not host or not LOGIN_NAME.fullmatch(login):
        return "none"
    return "local" if host == here else f"remote {host}"


def run_hostexec(argv: list[str]) -> int:
    """Replace this process by hostexec; the registry it reads is exported."""
    import hostworker
    return hostworker.exec_or_say([HX, *argv], who="fabric-host")


def run_hostexec_step(argv: list[str]) -> int:
    """hostexec as a child, for a subcommand that runs more than one: its exit status, a signal's as the shell's 128+n; a step that
    outlives PERSIST_TIMEOUT_S is given up on and counts as failed: only the
    child is killed, and the step under sudo or ssh may still be running there."""
    import subprocess
    try:
        status = subprocess.run([HX, *argv], stdin=subprocess.DEVNULL, timeout=PERSIST_TIMEOUT_S).returncode
    except FileNotFoundError:
        print(f"fabric-host: {HX}: command not found", file=sys.stderr)
        return 127
    except OSError as e:
        print(f"fabric-host: {HX}: {e.strerror or e}", file=sys.stderr)
        return 126
    except subprocess.TimeoutExpired:
        print(f"fabric-host: {argv[-1] if argv else 'hostexec'}: no answer after {PERSIST_TIMEOUT_S} s, stopped waiting (it may still be running on the host)", file=sys.stderr)
        return 1
    return 128 - status if status < 0 else status


def main(argv: list[str]) -> int:
    if not argv:
        sys.stdout.write(usage_lines())
        return 2
    if argv[0] in ("-h", "--help"):
        sys.stdout.write(usage_lines())
        return 0
    sys.path.insert(0, HERE)
    try:
        registry = resolve_registry()
        os.environ["AGENT_FABRIC_HOSTS_REGISTRY"] = registry
        # list, ssh-pin and persist use the registry, so an unreadable one is their refusal (exit 1). The subcommands that exec hostexec
        # (check, run, moveto, rename, drain) only have its shape checked, below each one's own usage checks: hostexec reads the same
        # file more leniently, and a registry of the wrong shape is refused in one line; an unreadable file and hostexec's own argv
        # and --help handling stay hostexec's, as before.
        if argv[0] == "list":
            sys.path.insert(0, os.path.join(ROOT, "runtime"))
            import identity
            sys.stdout.write(list_text(load_registry(registry), identity.current_host()))
            return 0
        if argv[0] == "ssh-pin":
            if len(argv) != 2:
                raise Refused("ssh-pin needs the login, and only that")
            print(ssh_pin(load_registry(registry), argv[1]))
            return 0
        if argv[0] == "placement":
            if len(argv) != 2:
                raise Refused("placement needs the login, and only that")
            sys.path.insert(0, os.path.join(ROOT, "runtime"))
            import identity
            print(placement_of(load_registry(registry), argv[1], identity.current_host()))
            return 0
        host, rest = argv[0], argv[1:]
        if not rest:
            sys.stdout.write(usage_lines())
            return 2
        sub, rest = rest[0], rest[1:]
        if sub == "check":
            load_registry(registry, leave_unreadable_to_hostexec=True)
            return check(host, registry)
        if sub == "run":
            load_registry(registry, leave_unreadable_to_hostexec=True)
            return run_hostexec([host, *rest])
        if sub == "moveto":
            if not rest:
                raise Refused("moveto needs the login")
            load_registry(registry, leave_unreadable_to_hostexec=True)
            return run_hostexec([host, "--tty", "--", "moveto", rest[0], *rest[1:]])
        if sub == "rename":
            if len(rest) < 3:
                raise Refused("rename needs <login> <old> <new>")
            load_registry(registry, leave_unreadable_to_hostexec=True)
            return run_hostexec([host, "--", FABRIC_PYTHON, "-I", "@fabric/tools/fabric/provisioning/rename_working_copy.py", *rest])
        if sub == "persist":
            reg = load_registry(registry)
            placement = reg.get("placement") or {}
            if host not in (reg.get("hosts") or {}):
                raise Refused(f"unknown host {host}: not in the hosts registry")
            logins = [login for login, p in placement.items() if p == host]
            # Every step runs whenever the accounts step has logins to work on: the accounts failing is no reason to leave the host's
            # settings unmade, nor the reverse. The settings step takes no login and is the one a host needs before its first
            # account (its firewall must open first), so a host with no placements still runs it. The cpu shims (A 2026-10-28) are
            # copied from this same tree and read the same host-load.json, so one root command places them with the quota that
            # is read from it; they have no account to wait for either.
            steps = (("persist_host_settings.py",), ("install_cpu_shims.py",))
            if logins:
                steps = (("persist_accounts.py", *logins), *steps)
            else:
                print(f"fabric-host: no placements on {host}: persist_accounts.py skipped, persist_host_settings.py and install_cpu_shims.py run", file=sys.stderr)
            return max([run_hostexec_step([host, "--", "sudo", "-n", FABRIC_PYTHON, "-I", f"@fabric/tools/fabric/provisioning/{script}", *args])
                        for script, *args in steps])
        if sub == "drain":
            if not rest:
                raise Refused("drain needs the login")
            if os.isatty(1):
                raise Refused("drain writes a tar to stdout; redirect it (> drain.tar) or pipe it to assemble.py --bundle -")
            load_registry(registry, leave_unreadable_to_hostexec=True)
            return run_hostexec([host, "--as", rest[0], "--", "python3", "@fabric/tools/fabric/harvest_memory.py", "--bundle", "-", *rest[1:]])
        raise Refused(f"unknown subcommand {sub} ({USAGE_SUBCOMMANDS})")
    except Refused as e:
        print(f"fabric-host: {e}", file=sys.stderr)
        return e.status


def check(host: str, registry: str) -> int:
    import subprocess
    try:
        r = subprocess.run([HX, host, "--", "hostname", "-s"], capture_output=False, stdout=subprocess.PIPE, text=True,
                           stdin=subprocess.DEVNULL, timeout=CHECK_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired):
        r = None
    if r is None or r.returncode != 0:
        raise Refused(f"{host}: unreachable, or the worker did not run (see above)", 1)
    reported = r.stdout.rstrip("\n")
    if reported == host:
        print(f"host {host}: answers as {host}")
        return 0
    raise Refused(f"{host} answers as '{reported}': the registry id is the host's short hostname, and this one is not; "
                  f"fix {registry} or the host's name before placing an account there", 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
