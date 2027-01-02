#!/usr/bin/env python3
"""tools/fabric/provisioning/ssh_host.py — the sshd of a host reached over ssh,
off Qubes (agent-fabric ADR-048 §5 rules 1-3, 8, A 2026-11-11; fabric-h2 the
first). The Qubes script, runtime/provisioning/platform/qubes/ssh-operator.sh,
is for a loopback sshd whose /etc is fresh at every boot; run there it would
write ListenAddress 127.0.0.1, an AllowUsers without the operator and keys
only from /etc, and cut off the coordinator's hostexec, the only way in. This
one carries both users of the one sshd and refuses to leave it worse than it
found it.

    ssh_host.py provision [--dry-run] --operator-key <deck.pub> --coordinator-key <coord.pub> --from <addr|network>
    ssh_host.py apply [--stage DIR]              (what the staged restore.sh runs)

provision, as root on the host (--dry-run needs no root and changes nothing):
reads this host's registry entry (`ssh`, `operator`, `sshd`; the registry in
the operator clone beside this checkout, AGENT_FABRIC_HOSTS_REGISTRY first) and its placed logins, stages everything under /etc/agent-fabric-ssh/ (/etc persists off
Qubes; ssh_add_login.py reads the same path), then applies it.

  WHAT IS STAGED  the drop-in (ListenAddress and Port from the entry's sshd,
    keys only, AllowUsers = the operator and the placed logins); one keys file
    per placed login, the deck's key forced to the installed enter-ssh with
    restrict,pty, in the shape ssh-operator.sh writes (ssh_add_login.py reads
    it back); the operator's file, the coordinator's key with restrict and
    from="<addr or network>" and NO forced command, because hostexec runs a command line
    (rule 8's one exception). It sits in coordinator_keys/, not authorized_keys/,
    so the one-operator-key check of ssh_add_login.py never meets it. An operator
    that is also a placed login (ADR-048 amendment) has both: apply writes one
    /etc/ssh/authorized_keys/<login> holding the coordinator's line, then the
    deck's, and AllowUsers names it once.
  WHAT APPLY DOES  keeps what /etc/ssh held, writes the staged files, `sshd -t`,
    checks the effective configuration with `sshd -T`, restarts sshd, checks
    that it answers on its address, and puts the kept files back (and sshd
    with them) on any failure: a refused configuration, a failed restart, no
    banner. Host keys are never touched: the registry pins the ones there.
  THE PROOF  provision, past that, waits for a FRESH publickey login of the
    operator from an address inside --from with the coordinator's own key
    (sshd's journal, after the restart), and puts the old configuration back
    if none comes in --proof-timeout seconds. The coordinator's private key is
    not on this host, so the owner runs `ssh -i <that key> -o IdentitiesOnly=yes
    <operator>@<address> true` (or anything hostexec does) from the coordinator's
    host while it waits: an agent-held deck key offered first would match the
    deck line, and the proof would see the wrong fingerprint.

CONTRACT
  stdout  --dry-run: every change, as `would …` lines
  stderr  one line per refusal; progress otherwise
  exit    0 done; 1 refused or rolled back (the old configuration is back);
          2 usage; 3 the rollback itself failed: sshd's state is unknown, read stderr
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import dataclasses
import ipaddress
import json
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable

STAGE = "/etc/agent-fabric-ssh"
ETC = "/etc/ssh"
LIBEXEC = "/usr/local/libexec/agent-fabric"
# The interpreter root runs the staged copy with: the distribution's, never whichever one provisioning ran under
# (a pinned interpreter may sit where an account can write).
SYSTEM_PYTHON = "/usr/bin/python3"
ENTER = "/usr/local/share/moveto/enter"
DROPIN = "50-agent-fabric.conf"
KEY = re.compile(r"(ssh-ed25519|ecdsa-sha2-nistp(256|384|521)|sk-ssh-ed25519@openssh\.com) (AAAA[A-Za-z0-9+/]+=*)")
LOGIN = re.compile(r"[a-z_][a-z0-9_-]{0,31}")
CMD_TIMEOUT_S = 60
# The engine checkout this file is in: its provisioning assets, and the operator clone beside it (provision runs as root).
CHECKOUT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ACCEPTED = re.compile(r"Accepted publickey for (\S+) from (\S+) port \d+ ssh2: \S+ (SHA256:\S+)")


class Refused(Exception):
    pass


class RollbackFailed(Exception):
    pass


@dataclasses.dataclass(frozen=True)
class Tools:
    """Where the commands are, resolved once; a test points them at stand-ins."""
    sshd: str = "/usr/sbin/sshd"
    systemctl: str = "systemctl"
    journalctl: str = "journalctl"
    ssh_keygen: str = "ssh-keygen"
    restorecon: str | None = dataclasses.field(default_factory=lambda: shutil.which("restorecon"))


def run(argv: list[str], *, what: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=CMD_TIMEOUT_S, check=False)
    except subprocess.TimeoutExpired:
        raise Refused(f"{what}: no answer in {CMD_TIMEOUT_S} s") from None
    except OSError as exc:
        raise Refused(f"{what}: {argv[0]}: {exc.strerror}") from exc


def must(argv: list[str], *, what: str) -> str:
    done = run(argv, what=what)
    if done.returncode != 0:
        raise Refused(f"{what} failed (exit {done.returncode}): {(done.stderr or done.stdout).strip()[-400:]}")
    return done.stdout


def put(path: str, text: str, mode: int, *, group: int = 0) -> None:
    """Beside the target and renamed whole, root-owned: a reader never sees half a file."""
    tmp = os.path.join(os.path.dirname(path), f".{os.path.basename(path)}.{os.getpid()}.new")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        if os.geteuid() == 0:
            os.chown(tmp, 0, group)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


_BLOB = re.compile(r"AAAA[A-Za-z0-9+/]+=*")


# sshd's sshkey_type_from_name reads these signature-algorithm names as the RSA key type, so a line may carry either.
_RSA_NAMES = {"rsa-sha2-256": "ssh-rsa", "rsa-sha2-512": "ssh-rsa",
              "rsa-sha2-256-cert-v01@openssh.com": "ssh-rsa-cert-v01@openssh.com",
              "rsa-sha2-512-cert-v01@openssh.com": "ssh-rsa-cert-v01@openssh.com"}


def _blob_type(field: str, blob: str) -> str | None:
    """The key type a blob carries, when `field` names it. A blob opens with its own type as a length-prefixed string
    (RFC 4253 6.6) and sshd's sshkey_read compares that with the type named on the line: an options field such as
    no-pty before a bare blob names none, whatever characters it is made of. The embedded type is the identity, so
    `ssh-rsa X` and `rsa-sha2-512 X`, one key to sshd, compare equal."""
    if not _BLOB.fullmatch(blob):
        return None
    try:
        raw = base64.b64decode(blob + "=" * (-len(blob) % 4), validate=True)
        embedded = raw[4:4 + int.from_bytes(raw[:4], "big")]
        if len(embedded) != int.from_bytes(raw[:4], "big"):
            return None
        embedded_type = embedded.decode("ascii")
    except ValueError:
        return None
    return embedded_type if field in (embedded_type, *(n for n, t in _RSA_NAMES.items() if t == embedded_type)) else None


def key_identity(line: str) -> tuple[str, str] | None:
    """(type, base64 blob) of an authorized_keys line, whatever options precede it or comment follows. Read as sshd
    reads it, not as the provisioning whitelist KEY does, so a key type this tool never writes (ssh-rsa) is still
    compared: fields split on space and tab only, a double-quoted option holds spaces, a backslash escapes only a
    quote, the key is field 0, or field 1 when field 0 is the options, and a line starting with # is no key."""
    if line.lstrip(" \t").startswith("#"):
        return None
    fields: list[str] = []
    cur, quoted, i = "", False, 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and line[i + 1:i + 2] == '"':
            # sshd's sshkey_advance_past_options: a backslash is special only before a quote, and both are skipped.
            cur += line[i:i + 2]
            i += 2
            continue
        i += 1
        if ch == '"':
            quoted = not quoted
        elif ch in " \t" and not quoted:
            if cur:
                fields.append(cur)
            cur = ""
            continue
        cur += ch
    if cur:
        fields.append(cur)
    for i in (0, 1):
        if len(fields) > i + 1 and (key_type := _blob_type(fields[i], fields[i + 1])) is not None:
            return key_type, fields[i + 1]
    return None


def read_key(path: str) -> str:
    """`<type> <base64>` of a file holding exactly one bare key line: options of its own would put two
    option lists on one key (ssh-operator.sh's rule), and the comment is dropped."""
    try:
        with open(path, encoding="utf-8") as fh:
            lines = [ln for ln in fh.read().split("\n") if ln.strip()]
    except (OSError, UnicodeDecodeError) as exc:
        raise Refused(f"{path}: {getattr(exc, 'strerror', None) or 'not UTF-8'}") from exc
    fields = lines[0].split() if len(lines) == 1 else []
    if len(fields) < 2 or not KEY.fullmatch(f"{fields[0]} {fields[1]}"):
        raise Refused(f"{path} is not one ed25519 or ecdsa public key line, without options")
    return f"{fields[0]} {fields[1]}"


# ---- the plan: what this host's registry entry makes of the staging ----------------------------------------------

@dataclasses.dataclass(frozen=True)
class Plan:
    operator: str
    address: str
    port: int
    logins: list[str]
    dropin: str
    deck_lines: dict[str, str]
    coordinator_line: str
    coordinator_addr: str

    @property
    def allow(self) -> list[str]:
        # Once: an operator that is also placed (ADR-048 amendment, j1216) is in `logins` too.
        return [self.operator, *(n for n in self.logins if n != self.operator)]

    @property
    def etc_keys(self) -> dict[str, str]:
        """The files /etc/ssh/authorized_keys will hold, as apply writes them from the two staged directories."""
        return merge_keys(self.deck_lines, {self.operator: self.coordinator_line})


def parse_from(text: str) -> ipaddress.IPv4Network | ipaddress.IPv6Network:
    """--from as sshd's from= reads it: an address or a CIDR network. strict, so 10.10.10.3/24 (host bits set) is
    refused, not silently widened to 10.10.10.0/24: the owner meant one of the two and only they know which."""
    if "%" in text:
        # A zoned single address is what the tool always accepted and wrote; kept, matched by its text (zoned_from).
        # A zoned network is refused by ip_address here: Python's `in` would ignore the zone.
        return ipaddress.ip_network(str(ipaddress.ip_address(text)).split("%")[0], strict=True)
    return ipaddress.ip_network(text, strict=True)


def zoned_from(text: str) -> str | None:
    """The canonical text of a zoned single address, which the proof compares as text (the zone is part of what
    sshd logs and of what from= was written as); None for everything else."""
    return str(ipaddress.ip_address(text)) if "%" in text and "/" not in text else None


def from_label(net: ipaddress.IPv4Network | ipaddress.IPv6Network) -> str:
    """One host is written as its bare address, so a caller that passed an address gets the bytes it always got."""
    return str(net.network_address) if net.num_addresses == 1 else str(net)


def plan(registry: dict, host: str, *, deck_key: str, coordinator_key: str, coordinator_addr: str, libexec: str = LIBEXEC) -> Plan:
    entry = (registry.get("hosts") or {}).get(host)
    if not isinstance(entry, dict):
        raise Refused(f"the registry has no host {host}")
    ssh, sshd, op = entry.get("ssh"), entry.get("sshd"), entry.get("operator")
    if not isinstance(ssh, str) or "@" not in ssh:
        raise Refused(f"{host} has no `ssh` in the registry: it is not a host reached over ssh; ssh-operator.sh is the loopback one")
    if not isinstance(sshd, dict) or not isinstance(sshd.get("address"), str) or not isinstance(sshd.get("port"), int):
        raise Refused(f"{host} pins no sshd {{address, port}} in the registry")
    user = ssh.split("@", 1)[0]
    if not LOGIN.fullmatch(user) or user != op:
        raise Refused(f"{host}: ssh is {ssh!r} but operator is {op!r}; the registry must say one operator")
    try:
        listen = ipaddress.ip_address(sshd["address"])
        coord = parse_from(coordinator_addr)
    except ValueError as exc:
        raise Refused(f"not an address or network: {exc}") from exc
    if listen.is_loopback or listen.is_unspecified:
        raise Refused(f"{host}: sshd.address {listen} is loopback or any: this one listens on the registry's address, and the coordinator reaches it there")
    # Every /0 starts at the unspecified address, so this is also the refusal of a network that is any address.
    if coord.network_address.is_unspecified:
        raise Refused("--from must name the coordinator's address or network, not 'any'")
    label = zoned_from(coordinator_addr) or from_label(coord)
    placed = sorted(k for k, v in (registry.get("placement") or {}).items() if v == host)
    if not placed:
        raise Refused(f"the registry places no login on {host}: ssh_add_login.py would have no staged key to read")
    for name in placed:
        if not LOGIN.fullmatch(name):
            raise Refused(f"{name!r} placed on {host} is not a plain login")
    # user may be placed too: one keys file then holds both lines (merge_keys), AllowUsers names it once.
    allow = [user, *(n for n in placed if n != user)]
    if deck_key == coordinator_key or (di := key_identity(deck_key)) is not None and di == key_identity(coordinator_key):
        # With both lines in one file the unforced, from= line comes first: the deck's connection from the
        # coordinator's address would match it and get a plain shell instead of enter-ssh.
        raise Refused("the deck's key and the coordinator's are the same key")
    # Port is written although 22 is the default: the pin names it, and a drop-in that left it out would let a
    # distribution's own Port line decide what the pin means. No PerSourcePenaltyExemptList beyond loopback
    # (rule 1): the coordinator's address gets sshd's penalties, as any remote.
    dropin = "\n".join([
        "# agent-fabric ADR-048, written by ssh_host.py; edit there, not here.",
        f"ListenAddress {listen}", f"Port {sshd['port']}",
        "PubkeyAuthentication yes", "AuthenticationMethods publickey", "PasswordAuthentication no",
        "KbdInteractiveAuthentication no", "GSSAPIAuthentication no", "PermitRootLogin no", "DisableForwarding yes",
        "AllowTcpForwarding no", "AllowStreamLocalForwarding no", "AllowAgentForwarding no", "X11Forwarding no",
        "PermitTunnel no", "GatewayPorts no", "PermitUserEnvironment no", "PermitUserRC no",
        "AuthorizedKeysFile /etc/ssh/authorized_keys/%u", f"AllowUsers {' '.join(allow)}",
        "PerSourcePenaltyExemptList 127.0.0.1,::1", "MaxStartups 100",
        # A deck link whose path died leaves its sshd half (and the harness terminal it holds) attached until TCP
        # times out; probing every 15 s, dropping after 3 misses, frees it in under a minute.
        "ClientAliveInterval 15", "ClientAliveCountMax 3", ""])
    return Plan(user, str(listen), sshd["port"], placed, dropin,
                {n: f'command="{libexec}/enter-ssh",restrict,pty {deck_key}\n' for n in placed},
                f'from="{label}",restrict {coordinator_key}\n', label)


# ---- apply: staging -> /etc/ssh, with the old files kept ----------------------------------------------------------

def _line_keys(text: str) -> set[tuple[str, str]]:
    return {k for ln in text.split("\n") if (k := key_identity(ln)) is not None}


def merge_keys(deck: dict[str, str], coord: dict[str, str]) -> dict[str, str]:
    """One keys file per login. The two staged directories stay apart (ssh_add_login.py's one-operator-key check reads
    only authorized_keys/, and must never meet the coordinator's line); a login in both, an operator that is also
    placed, gets the coordinator's line then the deck's, each ending in a newline so two lines never join into one."""
    for n, text in (*deck.items(), *coord.items()):
        if not text.endswith("\n"):
            raise Refused(f"the staged keys file for {n} does not end in a newline")
    for n in deck.keys() & coord.keys():
        if _line_keys(deck[n]) & _line_keys(coord[n]):
            raise Refused(f"the staged deck line and coordinator line for {n} hold the same key")
    return {n: coord.get(n, "") + deck.get(n, "") for n in sorted({*deck, *coord})}


def _entries(directory: str) -> dict[str, str]:
    """Dotfiles skipped as every reader of these directories skips them (a killed run's temporary file)."""
    out: dict[str, str] = {}
    try:
        names = sorted(os.listdir(directory))
    except FileNotFoundError:
        return out
    for n in names:
        if n.startswith("."):
            continue
        path = os.path.join(directory, n)
        try:
            with open(path, encoding="utf-8") as fh:
                out[n] = fh.read()
        except UnicodeDecodeError:
            raise Refused(f"{path} is not UTF-8") from None
    return out


@dataclasses.dataclass
class Kept:
    dropin: str | None
    keys: dict[str, str] | None     # None: the directory was absent


def keep(etc: str) -> Kept:
    path = os.path.join(etc, "sshd_config.d", DROPIN)
    try:
        with open(path, encoding="utf-8") as fh:
            dropin = fh.read()
    except FileNotFoundError:
        dropin = None
    keys = os.path.join(etc, "authorized_keys")
    return Kept(dropin, _entries(keys) if os.path.isdir(keys) else None)


def write_etc(etc: str, dropin: str, keys: dict[str, str]) -> None:
    os.makedirs(os.path.join(etc, "sshd_config.d"), mode=0o755, exist_ok=True)
    # Keys first: a crash between the two leaves a key no AllowUsers entry reaches, which sshd refuses.
    sync_keys(os.path.join(etc, "authorized_keys"), keys)
    put(os.path.join(etc, "sshd_config.d", DROPIN), dropin, 0o600)


def sync_keys(kd: str, keys: dict[str, str]) -> None:
    """The directory is exactly `keys`: a file of a login no longer placed goes too."""
    os.makedirs(kd, mode=0o755, exist_ok=True)
    for n, text in keys.items():
        put(os.path.join(kd, n), text, 0o644)
    for n in os.listdir(kd):
        if n not in keys and not n.startswith("."):
            os.unlink(os.path.join(kd, n))


def put_back(etc: str, kept: Kept) -> None:
    dd = os.path.join(etc, "sshd_config.d", DROPIN)
    if kept.dropin is None:
        if os.path.lexists(dd):
            os.unlink(dd)
    else:
        put(dd, kept.dropin, 0o600)
    kd = os.path.join(etc, "authorized_keys")
    if kept.keys is None:
        if os.path.isdir(kd):
            shutil.rmtree(kd)
    else:
        sync_keys(kd, kept.keys)


def effective(tools: Tools, plan_allow: list[str], address: str, port: int) -> None:
    """What sshd would run with, not what the drop-in says: an earlier file's setting wins, and a drop-in that
    sshd -t accepts can still be overridden."""
    out = must([tools.sshd, "-T"], what="sshd -T")
    got: dict[str, list[str]] = {}
    for ln in out.splitlines():
        k, _, v = ln.partition(" ")
        got.setdefault(k, []).append(v)
    want = {"passwordauthentication": ["no"], "authorizedkeysfile": ["/etc/ssh/authorized_keys/%u"],
            "permitrootlogin": ["no"], "pubkeyauthentication": ["yes"], "kbdinteractiveauthentication": ["no"],
            "authenticationmethods": ["publickey"], "disableforwarding": ["yes"],
            # Not security, but the drop-in's reason for them (a dead path frees the pane) fails silently if overridden.
            "clientaliveinterval": ["15"], "clientalivecountmax": ["3"]}
    for k, v in want.items():
        if got.get(k) != v:
            raise Refused(f"sshd would run with {k} {got.get(k)}, not {v[0]}: an earlier sshd_config file wins over the drop-in")
    if sorted(got.get("allowusers", [])) != sorted(plan_allow):
        raise Refused(f"sshd would run with AllowUsers {got.get('allowusers')}, not {' '.join(plan_allow)}")
    # Exactly ours: sshd ADDS a ListenAddress or Port of another file to ours, so membership would let a wildcard through.
    listen = f"[{address}]:{port}" if ":" in address else f"{address}:{port}"
    if got.get("listenaddress") != [listen]:
        raise Refused(f"sshd would listen on {got.get('listenaddress')}, not only {listen}")


def banner(address: str, port: int, *, tries: int = 10, sleep: Callable[[float], None] = time.sleep) -> None:
    """sshd answers on its address: the restart returns before the listener is up on a slow host."""
    last = "no connection"
    for _ in range(tries):
        try:
            with socket.create_connection((address, port), timeout=5) as s:
                first = s.recv(64)
            if first.startswith(b"SSH-"):
                return
            last = f"answered {first[:20]!r}"
        except OSError as exc:
            last = str(exc)
        sleep(1)
    raise Refused(f"sshd does not answer on {address}:{port} ({last})")


def restart(tools: Tools) -> None:
    must([tools.systemctl, "enable", "sshd.service"], what="systemctl enable sshd")
    must([tools.systemctl, "restart", "sshd.service"], what="systemctl restart sshd")


def apply(stage: str, etc: str, tools: Tools, *, libexec: str = LIBEXEC,
          proof: Callable[[float], None] | None = None, sleep: Callable[[float], None] = time.sleep) -> None:
    drop_path = os.path.join(stage, DROPIN)
    try:
        with open(drop_path, encoding="utf-8") as fh:
            dropin = fh.read()
    except OSError as exc:
        raise Refused(f"nothing staged in {stage} ({exc.strerror}); run ssh_host.py provision") from exc
    m = [ln.split() for ln in dropin.splitlines() if ln.startswith("AllowUsers ")]
    a = [ln.split()[1] for ln in dropin.splitlines() if ln.startswith("ListenAddress ")]
    p = [ln.split()[1] for ln in dropin.splitlines() if ln.startswith("Port ")]
    if len(m) != 1 or len(a) != 1 or len(p) != 1 or not p[0].isdigit():
        raise Refused(f"{drop_path} does not hold exactly one AllowUsers, ListenAddress and Port line")
    keys = _entries(os.path.join(stage, "authorized_keys"))
    coord = _entries(os.path.join(stage, "coordinator_keys"))
    merged = merge_keys(keys, coord)
    allowed = m[0][1:]
    if sorted(allowed) != sorted({*keys, *coord}):
        raise Refused(f"AllowUsers names {' '.join(allowed)} but the staged keys files are for {' '.join(sorted({*keys, *coord}))}")
    # enter-ssh and its conf: put back whenever the installed copy differs, as the Qubes restore does.
    os.makedirs(libexec, mode=0o755, exist_ok=True)
    for name, mode in (("enter-ssh", 0o755), ("enter-ssh.conf", 0o644)):
        src = os.path.join(stage, name)
        if os.path.isfile(src):
            with open(src, encoding="utf-8") as fh:
                text = fh.read()
            put(os.path.join(libexec, name), text, mode)

    kept = keep(etc)
    touched = [os.path.join(etc, "authorized_keys"), os.path.join(etc, "sshd_config.d", DROPIN)]
    restarted = False
    try:
        write_etc(etc, dropin, merged)
        if tools.restorecon:
            must([tools.restorecon, "-R", *touched], what="restorecon")
        must([tools.sshd, "-t"], what="sshd -t")
        effective(tools, allowed, a[0], int(p[0]))
        restarted = True
        restart(tools)
        # Taken after the restart returns: a login the OLD sshd accepted (the coordinator's, with its key in the
        # operator's own ~/.ssh) has the same user, address and fingerprint and would pass for the proof.
        restarted_at = time.time()
        banner(a[0], int(p[0]), sleep=sleep)
        if proof is not None:
            proof(restarted_at)
    except BaseException as exc:    # an interrupt or a signal during the proof wait too: unproved is not kept
        failures = run_held(lambda: rollback(etc, kept, touched, tools, restarted))    # first: no gap before the hold
        err = exc if isinstance(exc, Refused) else Refused(
            f"{exc.filename or ''}: {exc.strerror}" if isinstance(exc, OSError) else "interrupted")
        if failures:
            raise RollbackFailed(f"{err}; and putting the old configuration back failed: {'; '.join(failures)}") from exc
        if not isinstance(exc, (Refused, OSError)):
            raise
        raise Refused(f"{err}; the old configuration is back{' and sshd restarted on it' if restarted else ''}") from exc


@contextlib.contextmanager
def signals_held():
    """A second Ctrl-C, TERM or HUP while the old configuration is being put back would stop it partway and leave
    sshd on the new one while main says "put back". Dropped once the rollback is done: its outcome is what the operator hears."""
    held = {signal.SIGINT, signal.SIGTERM, signal.SIGHUP}
    old = signal.pthread_sigmask(signal.SIG_BLOCK, held)
    try:
        yield
    finally:
        # Taken off the process while still blocked: lifting the mask would run a Python handler for each one held,
        # and the second would raise after run_held has returned. Dropped, they never reach a handler.
        while signal.sigtimedwait(held, 0) is not None:
            pass
        signal.pthread_sigmask(signal.SIG_SETMASK, old)


def run_held(fn: Callable[[], object]):
    """fn under signals_held, its outcome decided before a held signal can be delivered: CPython runs the pending
    handler inside pthread_sigmask when the mask is lifted, and a KeyboardInterrupt raised there would replace
    the rollback's own result (a RollbackFailed above all) with "interrupted". signals_held drops what was held:
    the rollback is what the operator needs to hear about."""
    outcome: tuple[str, object] | None = None
    try:
        with signals_held():
            try:
                outcome = ("ok", fn())
            except Exception as exc:
                outcome = ("err", exc)
    except KeyboardInterrupt:
        pass
    if outcome is None:
        raise RollbackFailed("interrupted before the rollback finished")
    if outcome[0] == "err":
        raise outcome[1]    # type: ignore[misc]
    return outcome[1]


def rollback(etc: str, kept: Kept, touched: list[str], tools: Tools, restarted: bool) -> list[str]:
    """Every step is tried whatever the one before it did: sshd runs the new configuration in memory once restarted,
    and what it reads must be put back AND it must be told, so a failed restorecon never skips the restart."""
    failures: list[str] = []

    def step(fn: Callable[[], object]) -> None:
        try:
            fn()
        except (Refused, OSError) as exc:
            failures.append(str(exc))
    step(lambda: put_back(etc, kept))
    # restorecon fails on a path that is gone, and a first install's rollback removes both of these.
    here = [t for t in touched if os.path.lexists(t)]
    if tools.restorecon and here:
        step(lambda: must([tools.restorecon, "-R", *here], what="restorecon"))
    step(lambda: must([tools.sshd, "-t"], what="sshd -t on the restored configuration"))
    if restarted:
        step(lambda: restart(tools))
    return failures


# ---- the proof: a fresh login by the coordinator's key ------------------------------------------------------------

def fingerprint(tools: Tools, pubkey_path: str) -> str:
    out = must([tools.ssh_keygen, "-lf", pubkey_path], what="ssh-keygen -lf").split()
    if len(out) < 2 or not out[1].startswith("SHA256:"):
        raise Refused(f"ssh-keygen -lf {pubkey_path} printed no SHA256 fingerprint")
    return out[1]


def journal_proof(tools: Tools, *, operator: str, coord_addr: str, fp: str, timeout_s: float,
                  clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep,
                  journal: Callable[[float], str] | None = None) -> Callable[[float], None]:
    def read(t: float) -> str:
        return must([tools.journalctl, "-u", "sshd.service", f"--since=@{t:.3f}", "-o", "cat", "--no-pager"], what="journalctl")
    get = journal or read
    net = parse_from(coord_addr)

    exact = zoned_from(coord_addr)

    def from_inside(source: str) -> bool:
        if exact is not None:
            return source == exact
        if "%" in source:
            return False      # ip_address would accept a zone and `in` would ignore it: a zone is never matched by range
        try:
            return ipaddress.ip_address(source) in net
        except ValueError:
            return False      # not an address (a hostname): never the coordinator's

    def wait(since: float) -> None:
        print(f"ssh_host: now, from the coordinator's host: ssh -i <the coordinator's key> -o IdentitiesOnly=yes {operator}@<this host> true — waiting up to {int(timeout_s)} s "
              f"for a fresh login of {operator} from {coord_addr} with key {fp}", file=sys.stderr)
        end = clock() + timeout_s
        while True:
            for ln in get(since).splitlines():
                m = ACCEPTED.search(ln)
                if m and (m.group(1), m.group(3)) == (operator, fp) and from_inside(m.group(2)):
                    return
            if clock() >= end:
                raise Refused(f"no fresh login of {operator} from {coord_addr} with {fp} within {int(timeout_s)} s")
            sleep(2)
    return wait


# ---- provision ----------------------------------------------------------------------------------------------------

@dataclasses.dataclass
class StagingBefore:
    dirs_existed: dict[str, bool]
    files: dict[str, tuple[str, int] | None]     # None: the file was absent


def snapshot_staging(dirs: list[str], files: dict[str, tuple[str, int]]) -> StagingBefore:
    """The staging as it was: every file provision may write or remove, and which directories it may create."""
    paths = set(files)
    for d in dirs[1:]:
        if os.path.isdir(d):
            paths.update(os.path.join(d, n) for n in os.listdir(d) if not n.startswith("."))
    kept: dict[str, tuple[str, int] | None] = {}
    for path in paths:
        try:
            with open(path, encoding="utf-8") as fh:
                kept[path] = (fh.read(), os.stat(path).st_mode & 0o777)
        except FileNotFoundError:
            kept[path] = None
        except UnicodeDecodeError:
            raise Refused(f"{path} is not UTF-8") from None
    return StagingBefore({d: os.path.isdir(d) for d in dirs}, kept)


def restore_staging(before: StagingBefore) -> None:
    try:
        for path, entry in before.files.items():
            if entry is None:
                if os.path.lexists(path):
                    os.unlink(path)
            else:
                put(path, entry[0], entry[1])
        # A directory provision made is removed again, deepest first; one that gained a file of its own stays.
        for d in sorted((d for d, existed in before.dirs_existed.items() if not existed), key=len, reverse=True):
            if os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)
    except OSError as exc:
        raise RollbackFailed(f"putting the previous staging back failed: {exc.filename}: {exc.strerror}") from exc


def provision(args: argparse.Namespace, tools: Tools, registry: dict, host: str, *, say: Callable[[str], None] = print,
              stage: str = STAGE, etc: str = ETC, libexec: str = LIBEXEC, enter: str = ENTER,
              checkout: str | None = None, proof_factory: Callable[..., Callable[[float], None]] = journal_proof,
              sleep: Callable[[float], None] = time.sleep) -> int:
    checkout = checkout or CHECKOUT
    deck = read_key(args.operator_key)
    coord = read_key(args.coordinator_key)
    pl = plan(registry, host, deck_key=deck, coordinator_key=coord, coordinator_addr=args.coordinator_from, libexec=libexec)
    problems = []
    if not os.access(enter, os.X_OK):
        problems.append(f"no {enter}; install moveto first (runtime/provisioning/moveto/install.sh)")
    if not os.access(SYSTEM_PYTHON, os.X_OK):
        problems.append(f"no {SYSTEM_PYTHON}: the staged restore.sh runs it")
    enter_ssh = os.path.join(checkout, "runtime", "provisioning", "moveto", "enter-ssh")
    this = os.path.abspath(__file__)
    files: dict[str, tuple[str, int]] = {
        os.path.join(stage, DROPIN): (pl.dropin, 0o600),
        os.path.join(stage, "enter-ssh.conf"): (enter + "\n", 0o644),
        os.path.join(stage, "restore.sh"): (
            f"#!/bin/sh\nexec {SYSTEM_PYTHON} -I {shlex.quote(os.path.join(stage, 'ssh_host.py'))} "
            f"apply --stage {shlex.quote(stage)}\n", 0o755)}
    for n, line in pl.deck_lines.items():
        files[os.path.join(stage, "authorized_keys", n)] = (line, 0o644)
    files[os.path.join(stage, "coordinator_keys", pl.operator)] = (pl.coordinator_line, 0o644)
    sources: dict[str, str] = {}
    for src, dst in ((enter_ssh, "enter-ssh"), (this, "ssh_host.py")):
        sources[os.path.join(stage, dst)] = src
        try:
            with open(src, encoding="utf-8") as fh:
                files[os.path.join(stage, dst)] = (fh.read(), 0o755)
        except OSError as exc:
            problems.append(f"{src}: {exc.strerror}")
    # What the owner will see change in /etc/ssh, said before anything is written.
    if args.dry_run:
        for path, (text, mode) in files.items():
            say(f"would write {path} ({oct(mode)[2:].zfill(4)}):")
            if path.endswith(("/enter-ssh", "/ssh_host.py")):
                say(f"    (a copy of {sources[path]})")
                continue
            for ln in text.splitlines():
                say(f"    {ln}")
        # The order the dry run always had: the placed logins, then the operator.
        for n in dict.fromkeys((*pl.logins, pl.operator)):
            text = pl.etc_keys[n]
            both = n == pl.operator and n in pl.deck_lines
            say(f"would install {os.path.join(etc, 'authorized_keys', n)} (0644) from the staging"
                + (", two lines, the coordinator's then the deck's:" if both else ""))
            if both:
                for ln in text.splitlines():
                    say(f"    {ln}")
        say(f"would install {os.path.join(etc, 'sshd_config.d', DROPIN)} (0600) from the staging; sshd listens on {pl.address}:{pl.port}, "
            f"AllowUsers {' '.join(pl.allow)}")
        for n in ("enter-ssh", "enter-ssh.conf"):
            say(f"would install {os.path.join(libexec, n)} from the staging")
        planned = set(pl.etc_keys)
        try:
            say("would remove from the staging: " + (", ".join(
                sorted(os.path.join(d, n) for d, ok in ((os.path.join(stage, "authorized_keys"), set(pl.logins)),
                                                         (os.path.join(stage, "coordinator_keys"), {pl.operator}))
                       for n in _entries(d) if n not in ok)) or "nothing"))
        except OSError:
            say(f"would remove from the staging: (not readable by this account)")
        try:
            state = keep(etc)
            say("would remove from " + os.path.join(etc, "authorized_keys") + ": "
                + (", ".join(sorted(n for n in (state.keys or {}) if n not in planned)) or "nothing"))
            say("currently: " + ("a drop-in of ours is installed" if state.dropin is not None else "no drop-in of ours")
                + "; authorized_keys directory " + ("holds " + ", ".join(sorted(state.keys)) if state.keys else "absent or empty"))
        except PermissionError:
            say(f"currently: {etc} is not readable by this account; a real run keeps what it holds and puts it back on a failed proof")
        say(f"would run: {tools.sshd} -t; {tools.sshd} -T (checks the effective settings); systemctl enable and restart sshd.service; "
            f"a connection to {pl.address}:{pl.port} for the banner")
        say(f"would wait up to {args.proof_timeout} s for a fresh login of {pl.operator} from {pl.coordinator_addr} (the coordinator's address or network) with the coordinator's key; "
            "else the previous drop-in and keys directory are put back and sshd restarted")
        say(f"after it, {pl.operator}'s own ~/.ssh/authorized_keys is no longer read (AuthorizedKeysFile is /etc/ssh/authorized_keys/%u) and passwords stop working")
        for p in problems:
            say(f"a real run would refuse: {p}")
        return 1 if problems else 0
    if os.geteuid() != 0:
        raise Refused("run as root (sudo); --dry-run needs none")
    if problems:
        raise Refused(problems[0])
    dirs = [stage, os.path.join(stage, "authorized_keys"), os.path.join(stage, "coordinator_keys")]
    before = snapshot_staging(dirs, files)
    try:
        for d in dirs:
            os.makedirs(d, mode=0o755 if d != stage else 0o700, exist_ok=True)
        for path, (text, mode) in files.items():
            put(path, text, mode)
        # A login no longer placed loses its staged file, as in the Qubes staging.
        for d, keep_names in ((dirs[1], set(pl.logins)), (dirs[2], {pl.operator})):
            for n in os.listdir(d):
                if n not in keep_names and not n.startswith("."):
                    os.unlink(os.path.join(d, n))
        fp = fingerprint(tools, args.coordinator_key)
        proof = proof_factory(tools, operator=pl.operator, coord_addr=pl.coordinator_addr, fp=fp, timeout_s=args.proof_timeout, sleep=sleep)
        apply(stage, etc, tools, libexec=libexec, proof=proof, sleep=sleep)
    except BaseException:
        # A rejected configuration must not wait in the staging: restore.sh, run by the next ssh_add_login.py,
        # would apply it with no proof at all.
        run_held(lambda: restore_staging(before))
        raise
    say("ssh_host: done. Pin, if it has changed, runtime/hosts/registry.json hosts."
        f"{host}.sshd: the host keys were not touched.")
    return 0


def main(argv: list[str], environ: dict[str, str] | None = None) -> int:
    env = os.environ if environ is None else environ
    ap = argparse.ArgumentParser(prog="ssh_host.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("provision")
    pr.add_argument("--dry-run", action="store_true")
    pr.add_argument("-o", "--operator-key", required=True)
    pr.add_argument("-c", "--coordinator-key", required=True)
    pr.add_argument("--from", dest="coordinator_from", required=True)
    pr.add_argument("--proof-timeout", type=int, default=300)
    ap2 = sub.add_parser("apply")
    ap2.add_argument("--stage", default=env.get("AGENT_FABRIC_SSH_STAGE") or STAGE)
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    tools = Tools()

    def interrupted(signum: int, frame: object) -> None:
        raise KeyboardInterrupt

    # A dropped terminal or a TERM during the proof wait must take the rollback path as Ctrl-C does.
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupted)
    try:
        if args.cmd == "apply":
            apply(args.stage, ETC, tools, libexec=env.get("AGENT_FABRIC_SSH_LIBEXEC") or LIBEXEC)
            print(f"ssh_host: sshd configured from {args.stage} and restarted", file=sys.stderr)
            return 0
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import roots  # noqa: PLC0415  (only provision reads the registry; the staged copy has no checkout)
        try:
            # The clone beside this checkout, never root's own home (roots.checkout_operator): provision runs as root.
            with open(roots.hosts_registry(root=roots.checkout_operator(CHECKOUT, env), environ=env), encoding="utf-8") as fh:
                registry = json.load(fh)
        except (OSError, ValueError) as exc:
            raise Refused(f"the hosts registry could not be read: {exc}") from exc
        host = env.get("AGENT_FABRIC_SSH_HOST") or socket.gethostname().split(".")[0]
        return provision(args, tools, registry, host)
    except Refused as exc:
        print(f"ssh_host: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("ssh_host: interrupted; whatever was applied has been put back", file=sys.stderr)
        return 1
    except RollbackFailed as exc:
        print(f"ssh_host: ROLLBACK FAILED, sshd's state is unknown: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"ssh_host: {exc.filename or ''}: {exc.strerror}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
