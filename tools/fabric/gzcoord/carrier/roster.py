"""tools/fabric/gzcoord/carrier/roster.py — the roster of ADR-064 rules 1-3
and the InterWeave profile rendered from it.

CONTRACT. runtime/interweave/roster.json:
  {"version": 1, "profile": "gzcoord", "endpoint": "gzcoord",
   "port_range": [lo, hi],
   "rows": [{"agent_id", "login", "peer_id", "endpoint", "port",
             "identity_show", "login_signature", "countersignature",
             and optionally "host"}]}
A row is keyed by agent id (ADR-039). `identity_show` is exactly what
`transportctl --profile <p> identity show` printed in the login's account.
It counts only when BOTH hold, judged here and nowhere else:
  - `login_signature`, an armored detached OpenPGP signature over the
    bytes of `identity_show`, made by the signing SUBKEY of the agent's
    key (ADR-038 rule 1) committed at identities/keys/<agent_id>.asc whose
    primary the lineage records for that agent id; and `identity_show` names
    `peer_id`;
  - `countersignature`, the same over the canonical bytes of the whole row
    (canonical_row: agent id, login, PeerId, endpoint, port, and host when the
    row has one) by the signing
    subkey of the coordinator's key, the lineage's root (no parent).
A row that fails either, names a login other than the lineage's for that
id, carries a port outside the range, an endpoint other than the roster's,
a malformed PeerId, or collides with another row on login, PeerId or port
renders nothing: it and the rows it collides with are refused, never
guessed between. The keys are read from the fabric's origin/main
(KeySource), never from a keyring the account happens to hold, so only the
committed keys sign. No secret is in the roster: a transport key is minted
in its own account and never leaves it (rule 3).

render_config() produces the profile's config.yaml for one account: every
OTHER valid row's PeerId allowlisted and nothing else (deny by default),
their addresses as static bootstrap, this profile listening at its row's
port, no channels, no connectivity server roles. A row without `host` is at
127.0.0.1, as before. An account whose row has a host listens on the wildcard
of its host address's family (0.0.0.0 or ::) at its port, not on the address
itself: a daemon bound to a literal address loses network-change detection
(InterWeave ADR-0055 5b) and a same-host fleet would fail to start whenever
the overlay is down. That listener relies on host provisioning: the host's
firewall, or a public forward in front of it, must admit the roster's port
range (from the coordinator's host, or from any source on the owner's word,
ADR-064 rule 1), and nothing here does. Bootstrap per peer: a peer on the SAME host
as the account stays at 127.0.0.1; a peer on another host is at that host's
`interweave_address` in runtime/hosts/registry.json (a literal IP).
ONE rule says which host an agent is on, for this dial and for the engine's
recipients and FROM mapping alike (row_host): the row's `host`, and for a row
without one the coordinator's host (ADR-064 rule 2, A 2026-11-29): the one
registry host with no `ssh` (coordinator_host; zero or several is a
RosterError, never a guess). A roster in which no row names a host reads no
registry, has no coordinator to name, and a hostless row is then on the
dialling agent's own host (`own_host`, passed in by the caller), as before:
every row is on the one host. A row naming the coordinator's host is refused
(valid_rows): there is one spelling of it, no host. An account whose own row
is on another host than its identity address's is refused (check_own_host),
a hostless one included: two answers to "where am I" are never guessed
between. Rendered on a second host, a peer on the coordinator's host stays
allowlisted and gets no bootstrap entry: it has no `interweave_address` and
cannot be dialled from there. A row naming a host the registry lacks, or one
without an address, is refused like any other bad row.
It refuses when the account's own row is not valid: an account whose key
is not in the roster has no profile to render.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Protocol

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))
import roots  # noqa: E402

ROW_KEYS = {"agent_id", "login", "peer_id", "endpoint", "port",
            "identity_show", "login_signature", "countersignature"}
SIGNED_KEYS = ("agent_id", "login", "peer_id", "endpoint", "port")
# `host` is optional so that every row signed before it existed stays valid: canonical_row
# includes it only when the row has it.
HOST_KEY = "host"
# The hosts-registry entry's fields (runtime/hosts/schema): the literal address the other hosts dial, and who that host's
# firewall admits on the roster's port_range. Named here, in the fenced carrier code, for provisioning that must read them.
ADDRESS_KEY = "interweave_address"
ADMIT_KEY = "interweave_admit"
HOST_RE = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?")
ENDPOINT_RE = re.compile(r"[a-z][a-z0-9._-]{0,63}")
PROFILE_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")
AGENT_ID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
LOGIN_RE = re.compile(r"[a-z_][a-z0-9_-]{0,31}")
LOOPBACK = "127.0.0.1"
# The control plane's endpoint on the same profile (ADR-029 rule 18, ADR-064 rule 12): the profile's only human
# endpoint, held by agentd's interweave-human. The profile's default endpoint stays `gzcoord`, so a peer-only send
# never lands a record on it, and `gzcoord` stays automated-only.
CONTROL_ENDPOINT = "fabric-control"
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
GPG_TIMEOUT = 60


class RosterError(Exception):
    """The roster file itself cannot be read; a bad row is a refusal, not this."""


class KeySource(Protocol):
    def lineage(self) -> dict: ...
    def public_key(self, agent_id: str) -> bytes | None: ...


class GitMainKeys:
    """identities/keys/ as the fabric's origin/main has it (the same rule as
    secretstore.trust: a checkout with no origin/main is an error, never a
    fallback to the working tree)."""

    def __init__(self, root: str, timeout: float = 30.0) -> None:
        self.root, self.timeout = root, timeout

    def _show(self, rel: str) -> bytes | None:
        def git(*a: str) -> subprocess.CompletedProcess:
            try:
                return subprocess.run(["git", "-C", self.root, *a], capture_output=True, timeout=self.timeout, check=False)
            except (OSError, subprocess.TimeoutExpired) as e:
                # A RosterError, so a stuck or missing git leaves the carrier carrying
                # nothing (rule 2) and does not end it.
                raise RosterError(f"git could not read the committed keys: {type(e).__name__}") from e
        if git("rev-parse", "-q", "--verify", "refs/remotes/origin/main").returncode:
            raise RosterError(f"{self.root} has no origin/main to read the keys from: fetch the fabric")
        # `git show <rev>:<path>` spells the path from the repository's top whatever -C names, and a
        # symlink shim at the old path is no file to it: the operator's prefix under that top, as
        # secretstore.trust asks for it. The prefix is this code's own (roots), not main's: a main
        # on the other side of the move reads as having no keys, never as keys at another place.
        top = git("rev-parse", "-q", "--show-toplevel")
        if top.returncode or not top.stdout.strip():
            raise RosterError(f"{self.root} is not a git working tree: fetch the fabric")
        try:
            rel = roots.git_path(*rel.split("/"), base=os.fsdecode(top.stdout).strip())
        except ValueError as e:
            raise RosterError(f"cannot name {rel} on origin/main of {self.root}: {e}") from None
        r = git("show", f"refs/remotes/origin/main:{rel}")
        return r.stdout if r.returncode == 0 else None

    def lineage(self) -> dict:
        raw = self._show("identities/keys/lineage.json")
        try:
            doc = json.loads(raw) if raw is not None else None
        except ValueError:
            doc = None
        if not isinstance(doc, dict):
            raise RosterError("identities/keys/lineage.json on origin/main is missing or not JSON")
        return doc

    def public_key(self, agent_id: str) -> bytes | None:
        return self._show(f"identities/keys/{agent_id}.asc")


def peer_id_ok(peer_id: str) -> bool:
    """A libp2p Ed25519 PeerId: an identity multihash over the key's protobuf
    (InterWeave's schema says the pattern alone is not sufficient)."""
    if not re.fullmatch(r"12D3KooW[1-9A-HJ-NP-Za-km-z]{44}", peer_id):
        return False
    n = 0
    for ch in peer_id:
        n = n * 58 + _B58.index(ch)
    raw = n.to_bytes(38, "big") if n.bit_length() <= 38 * 8 else b""
    return len(raw) == 38 and raw[:6] == bytes([0x00, 0x24, 0x08, 0x01, 0x12, 0x20])


def canonical_row(row: dict) -> bytes:
    signed = SIGNED_KEYS + ((HOST_KEY,) if HOST_KEY in row else ())
    return json.dumps({k: row[k] for k in signed}, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("ascii")


def _drop_homedir_agents(home: str) -> None:
    """Stop the agents gpg started for a scratch homedir and remove the socket
    directory gpg made for it under /run/user/<uid>/gnupg/, which nothing else
    removes: one per verification would otherwise pile up for as long as the
    carrier runs."""
    socketdir = subprocess.run(["gpgconf", "--homedir", home, "--list-dirs", "socketdir"], capture_output=True,
                               text=True, timeout=30, check=False).stdout.strip()
    subprocess.run(["gpgconf", "--homedir", home, "--kill", "all"], capture_output=True, timeout=30, check=False)
    if os.path.basename(socketdir).startswith("d."):
        try:
            os.rmdir(socketdir)
        except OSError:
            pass


def verify_detached(armored_sig: str, data: bytes, public_key: bytes, primary_fpr: str) -> str | None:
    """None when `armored_sig` is a good signature over `data` by a signing
    SUBKEY of `public_key`, whose primary is `primary_fpr`; else the reason.
    Only that key is in the keyring the check runs in."""
    with tempfile.TemporaryDirectory(prefix="gz-roster-") as tmp:
        os.chmod(tmp, 0o700)
        base = ["gpg", "--batch", "--no-tty", "--homedir", tmp]
        try:
            imp = subprocess.run(base + ["--import"], input=public_key, capture_output=True,
                                 timeout=GPG_TIMEOUT, check=False)
            if imp.returncode:
                return "the committed public key does not import"
            with open(os.path.join(tmp, "sig.asc"), "w", encoding="ascii") as fh:
                fh.write(armored_sig)
            with open(os.path.join(tmp, "data"), "wb") as fh:
                fh.write(data)
            r = subprocess.run(base + ["--status-fd=1", "--verify", os.path.join(tmp, "sig.asc"),
                                       os.path.join(tmp, "data")],
                               capture_output=True, timeout=GPG_TIMEOUT, check=False)
        except UnicodeEncodeError:
            return "the signature is not ASCII armor"
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"gpg could not run: {type(e).__name__}"
        finally:
            _drop_homedir_agents(tmp)
        status = r.stdout.decode("utf-8", "replace").splitlines()
        valid = [l.split() for l in status if l.startswith("[GNUPG:] VALIDSIG ")]
        bad = [l for l in status if l.split(" ")[1:2] in (["BADSIG"], ["EXPKEYSIG"], ["REVKEYSIG"],
                                                              ["ERRSIG"], ["EXPSIG"])]
        if r.returncode or bad or len(valid) != 1:
            return "the signature does not verify"
        fields = valid[0]
        signer, primary = fields[2], fields[-1]
        if primary.upper() != primary_fpr.upper():
            return "signed by a key that is not the committed agent key"
        if signer.upper() == primary.upper():
            return "signed by the primary, not by a signing subkey"
        return None


@dataclass(frozen=True)
class Refusal:
    agent_id: str
    login: str
    reason: str


@dataclass(frozen=True)
class Roster:
    profile: str
    endpoint: str
    port_range: tuple[int, int]
    rows: tuple[dict, ...]
    # runtime/hosts/registry.json "hosts", read only when a row names a host (with_hosts);
    # None otherwise, so a roster with no host in it never depends on that file. A registry that was read and holds no
    # host is {}, not None: coordinator_host refuses it rather than treat it as "no registry".
    hosts: Mapping[str, object] | None = None


def load_hosts(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            hosts = json.load(fh)["hosts"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise RosterError(f"a roster row names a host and the hosts registry {path} cannot be read ({type(e).__name__})") from e
    if not isinstance(hosts, dict):
        raise RosterError(f"the hosts registry {path} has no hosts object")
    return hosts


def with_hosts(roster: Roster, registry_path: str, *, force: bool = False) -> Roster:
    """The roster with the hosts registry attached iff some row names a host (or force:
    roster-admit, where the row about to be added is the one that names it)."""
    if not force and not any(isinstance(r, dict) and HOST_KEY in r for r in roster.rows):
        return roster
    return replace(roster, hosts=load_hosts(registry_path))


def coordinator_host(roster: Roster) -> str | None:
    """The coordinator's host: the registry's one host with no `ssh` (null), where every
    row without `host` lives. None when no registry was read (no row names a host)."""
    if roster.hosts is None:
        return None
    # A non-object entry is malformed, not "a host with no ssh": counting it would make a typo the coordinator.
    if not all(isinstance(rec, dict) for rec in roster.hosts.values()):
        raise RosterError("the hosts registry has an entry that is not an object")
    # The schema requires `ssh`: a missing key is malformed, never "no ssh".
    if any("ssh" not in rec for rec in roster.hosts.values()):
        raise RosterError("the hosts registry has an entry without an ssh field")
    local = sorted(h for h, rec in roster.hosts.items() if rec["ssh"] is None)
    if len(local) != 1:
        raise RosterError(f"the hosts registry must have exactly one host with no ssh (the coordinator's), found {len(local)}"
                          + (f": {', '.join(local)}" if local else ""))
    return local[0]


def host_address(roster: Roster, host: str) -> tuple[str | None, str]:
    """(multiaddr protocol 'ip4'|'ip6', literal address) of a host, or (None, why).
    A name is refused: it would be resolved, and a dial would follow whatever it resolved to."""
    rec = (roster.hosts or {}).get(host)
    if not isinstance(rec, dict):
        return None, f"host {host!r} is not in the hosts registry"
    addr = rec.get(ADDRESS_KEY)
    if not isinstance(addr, str) or not addr:
        return None, f"host {host!r} has no interweave_address"
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return None, f"host {host!r} interweave_address {addr!r} is not a literal IP address"
    # A scope id ("fe80::1%x...") is free text after the %, would land in config.yaml, and is no multiaddr
    # (the zone is /ip6zone/); an address no peer can be reached at is no address of a host.
    if getattr(ip, "scope_id", None) or ip.is_unspecified or ip.is_multicast or ip.is_reserved or ip == ipaddress.IPv4Address("255.255.255.255") or getattr(ip, "ipv4_mapped", None):
        return None, f"host {host!r} interweave_address {addr!r} is not a unicast address of the host"
    return f"ip{ip.version}", str(ip)


def load(path: str) -> Roster:
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as e:
        raise RosterError(f"{path}: {e}") from e
    try:
        lo, hi = doc["port_range"]
        ok = (type(doc["version"]) is int and doc["version"] == 1 and PROFILE_RE.fullmatch(doc["profile"])
              and ENDPOINT_RE.fullmatch(doc["endpoint"]) and type(lo) is int and type(hi) is int
              and 1024 <= lo <= hi <= 65535 and isinstance(doc["rows"], list)
              and all(isinstance(r, dict) for r in doc["rows"]))
    except (KeyError, TypeError, ValueError):
        ok = False
    if not ok:
        raise RosterError(f"{path} is not a version 1 roster")
    return Roster(doc["profile"], doc["endpoint"], (lo, hi), tuple(doc["rows"]))


def valid_rows(roster: Roster, keys: KeySource) -> tuple[list[dict], list[Refusal]]:
    """The rows that count, and why each other row does not."""
    lineage = keys.lineage()
    roots = [a for a, r in lineage.items() if isinstance(r, dict) and not r.get("parent")]
    refused: dict[int, str] = {}
    coordinator = coordinator_host(roster)

    def refuse(i: int, why: str) -> None:
        refused.setdefault(i, why)

    for i, row in enumerate(roster.rows):
        if (set(row) - {HOST_KEY} != ROW_KEYS or type(row["port"]) is not int or not all(
                isinstance(row[k], str) for k in set(row) - {"port"})):
            refuse(i, "the row has other fields than the roster's, or of other types")
            continue
        if not AGENT_ID_RE.fullmatch(row["agent_id"]) or not LOGIN_RE.fullmatch(row["login"]):
            refuse(i, "agent id or login is malformed")
        elif not roster.port_range[0] <= row["port"] <= roster.port_range[1]:
            refuse(i, "the port is outside the roster's range")
        elif row["endpoint"] != roster.endpoint:
            refuse(i, "the endpoint is not the roster's")
        elif not peer_id_ok(row["peer_id"]):
            refuse(i, "the PeerId is not a libp2p Ed25519 PeerId")
        elif HOST_KEY in row and not HOST_RE.fullmatch(row[HOST_KEY]):
            refuse(i, "the host is not a hosts registry id")
        elif HOST_KEY in row and row[HOST_KEY] == coordinator:
            refuse(i, "the coordinator's host has one spelling, no host: the row must not name it")
        elif HOST_KEY in row and host_address(roster, row[HOST_KEY])[0] is None:
            refuse(i, host_address(roster, row[HOST_KEY])[1])
    # A collision refuses every row in it: which of two rows claiming one
    # port or PeerId is the real one is the coordinator's to say, not ours.
    for field in ("agent_id", "login", "peer_id", "port"):
        seen: dict = {}
        for i, row in enumerate(roster.rows):
            if i in refused or field not in row:
                continue
            seen.setdefault(row[field], []).append(i)
        for idxs in seen.values():
            if len(idxs) > 1:
                for i in idxs:
                    refuse(i, f"another row claims the same {field}")
    if len(roots) != 1:
        raise RosterError("the lineage does not have exactly one root: the coordinator's key is unknown")
    root_id = roots[0]
    for i, row in enumerate(roster.rows):
        if i in refused:
            continue
        rec = lineage.get(row["agent_id"])
        if not isinstance(rec, dict) or rec.get("login") != row["login"]:
            refuse(i, "the lineage has no such agent under that login")
            continue
        if row["peer_id"] not in str(row["identity_show"]).split():
            refuse(i, "identity_show does not print the row's PeerId")
            continue
        agent_key = keys.public_key(row["agent_id"])
        root_key = keys.public_key(root_id)
        if agent_key is None or root_key is None:
            refuse(i, "a committed key is missing")
            continue
        why = verify_detached(str(row["login_signature"]), str(row["identity_show"]).encode("utf-8"),
                              agent_key, str(rec.get("fingerprint", "")))
        if why:
            refuse(i, f"login signature: {why}")
            continue
        why = verify_detached(str(row["countersignature"]), canonical_row(row), root_key,
                              str(lineage[root_id].get("fingerprint", "")))
        if why:
            refuse(i, f"countersignature: {why}")
    good = [dict(r) for i, r in enumerate(roster.rows) if i not in refused]
    bad = [Refusal(str(r.get("agent_id", "")), str(r.get("login", "")), refused[i])
           for i, r in enumerate(roster.rows) if i in refused]
    return good, bad


def row_host(row: dict, roster: Roster, own_host: str) -> str:
    """The host a roster row's agent lives on: the row's own, else the coordinator's
    (rows signed before `host` existed are the coordinator's host's; ADR-064 rule 2),
    else, in a roster that names no host at all, the dialling agent's own."""
    return row[HOST_KEY] if HOST_KEY in row else (coordinator_host(roster) or own_host)


def check_own_host(row: dict, roster: Roster, own_host: str) -> None:
    """Refuse an own row on another host than the identity address's: the engine would
    address messages from one host while the config dials as if on the other. A hostless
    row is on the coordinator's host, so on any other host it must name its own."""
    on = row_host(row, roster, own_host)
    if on != own_host:
        how = f"names host {row[HOST_KEY]!r}" if HOST_KEY in row else f"has no host, so it is on the coordinator's host {on!r}"
        raise RosterError(f"this agent's roster row {how} but its identity address is on {own_host!r}: "
                          f"the row and the address must agree (a row on a second host names it)")


def render_config(roster: Roster, good: list[dict], agent_id: str, *, own_host: str) -> str:
    me = next((r for r in good if r["agent_id"] == agent_id), None)
    if me is None:
        raise RosterError("this agent has no valid row in the roster: nothing to render")
    check_own_host(me, roster, own_host)
    coordinator = coordinator_host(roster)
    others = sorted((r for r in good if r["agent_id"] != agent_id), key=lambda r: r["port"])
    allowed = json.dumps([r["peer_id"] for r in others])
    def where(r: dict, host: str) -> str:
        proto, addr = host_address(roster, host)
        if proto is None:  # valid_rows refused such a row; a caller that hands one in gets a refusal, not 127.0.0.1
            raise RosterError(addr)
        return f"/{proto}/{addr}/tcp/{r['port']}"
    def dial(r: dict) -> str | None:
        on = row_host(r, roster, own_host)
        if on == own_host:
            return f"/ip4/{LOOPBACK}/tcp/{r['port']}"
        if on == coordinator:
            return None  # the coordinator's host has no interweave_address: from here it dials us, never the reverse
        return where(r, on)

    def listen() -> str:
        if HOST_KEY not in me:
            return f"/ip4/{LOOPBACK}/tcp/{me['port']}"
        proto, addr = host_address(roster, me[HOST_KEY])
        if proto is None:
            raise RosterError(addr)
        return f"/{proto}/{'0.0.0.0' if proto == 'ip4' else '::'}/tcp/{me['port']}"
    boot = json.dumps([f"{d}/p2p/{r['peer_id']}" for r in others if (d := dial(r)) is not None])
    return (
        "# Rendered from runtime/interweave/roster.json by agent-fabric; never hand-edited\n"
        "schema_version: 2\n"
        f"profile: {{ name: {roster.profile} }}\n"
        "trust:\n"
        "  policy: static-allowlist\n"
        f"  allowed_peers: {allowed}\n"
        "endpoints:\n"
        f"  default_direct_endpoint: {roster.endpoint}\n"
        "  entries:\n"
        f"    - {{ id: {roster.endpoint}, enabled: true, advertise: false, "
        "allowed_client_kinds: [automated-client] }\n"
        f"    - {{ id: {CONTROL_ENDPOINT}, enabled: true, advertise: false, "
        "allowed_client_kinds: [human-client] }\n"
        "channels: { desired: [] }\n"
        "discovery:\n"
        "  providers:\n"
        "    - type: static-bootstrap\n"
        "      enabled: true\n"
        "      priority: 5\n"
        "      config:\n"
        f"        peers: {boot}\n"
        f"transport: {{ listen: {{ addresses: {json.dumps([listen()])} }} }}\n"
        "observability: { log_level: info }\n"
    )


def write_config(path: str, text: str) -> None:
    """Replace config.yaml atomically, owner-only (mkstemp makes the file 0600):
    the daemon refuses a file another account can change, and a half-written
    one would be read."""
    directory = os.path.dirname(path)
    os.makedirs(directory, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".config.", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
