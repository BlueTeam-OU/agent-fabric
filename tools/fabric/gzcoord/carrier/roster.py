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
port, no channels, no connectivity server roles. A fabric-coordinator holder's profile also
takes a daemon-wide direct bucket sized to its peers (ADR-064 rule 2, A 2026-12-15). A row without `host` is at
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

import hashlib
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
# The endpoint the InterWeave Claude Code plugin's bridge claims, so a session receives over the channel (agent-fabric
# ADR-043 rule 1): the plugin's own default for `endpoint`, declared here because pinned 0.4.0 has no `endpoint init`. It
# is never the default_direct_endpoint: a peer-only send must keep landing on the carrier's own.
CLAUDE_ENDPOINT = "claude"
# ADR-064 §5 rule 2 (A 2026-12-15): a fabric-coordinator holder's daemon-wide direct bucket is the sum of its peers'
# per-peer buckets. 120 a minute and a burst of 32 are InterWeave's per-peer defaults at the 0.4.0 pin; 60000 and 2048 are
# the schema maxima of `global_per_minute` and `global_burst` there. A pin move re-measures all four (the amendment's note).
PEER_PER_MINUTE = 120
PEER_BURST = 32
GLOBAL_PER_MINUTE_MAX = 60000
GLOBAL_BURST_MAX = 2048
# The role whose holders get the pair; role_definitions names it, and a file naming another is not read as its holders.
COORDINATOR_ROLE = "fabric-coordinator"
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
GPG_TIMEOUT = 60


class RosterError(Exception):
    """The roster file itself cannot be read; a bad row is a refusal, not this."""


class KeySource(Protocol):
    def lineage(self) -> dict: ...
    def public_key(self, agent_id: str) -> bytes | None: ...


class GitMainKeys:
    """identities/keys/, and policies/authority.json for the coordinator's holders (coordinator_holders, its own
    one-file read), as the fabric's origin/main has it (the same rule as
    secretstore.trust: a checkout with no origin/main is an error, never a
    fallback to the working tree).

    The directory is read once, at one commit of origin/main, on the first question: a
    roster of N rows cost 2N+1 reads, each of them three git processes, and a render
    runs under the step's 30 s bound. One commit also means the lineage and the keys
    always agree with each other, which a main that moved between two reads did not
    guarantee. A fresh instance reads again."""

    def __init__(self, root: str, timeout: float = 30.0) -> None:
        self.root, self.timeout = root, timeout
        self._files: dict[str, bytes] | None = None
        self._authority: dict[str, bytes] | None = None
        # Where the files were read, for a message: this checkout's origin/main, or the operator repository's.
        self._read_from = "on origin/main"

    def _git(self, *a: str, stdin: bytes | None = None, at: roots.OperatorGit | None = None) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(["git", "-C", self.root if at is None else at.git_dir, *a], input=stdin,
                                  capture_output=True, timeout=self.timeout, check=False,
                                  env=None if at is None else at.env())
        except (OSError, subprocess.TimeoutExpired) as e:
            # A RosterError, so a stuck or missing git leaves the carrier carrying
            # nothing (rule 2) and does not end it.
            raise RosterError(f"git could not read the committed keys: {type(e).__name__}") from e

    def _operator(self) -> roots.OperatorGit:
        # The operator repository CI names, or no root to ask after move-plan step D (review of #870, F3).
        try:
            foreign = roots.reads_operator_repository(self.root)
        except ValueError as e:
            raise RosterError(f"cannot read the committed operator files: {e}") from None
        if foreign:
            try:
                return roots.operator_repository()
            except ValueError as e:
                raise RosterError(f"cannot name the operator repository to read from: {e}") from None
        if self._git("rev-parse", "-q", "--verify", "refs/remotes/origin/main").returncode:
            raise RosterError(f"{self.root} has no origin/main to read the keys from: fetch the fabric")
        # `git ls-tree --full-tree` spells the path from the repository's top whatever -C names, and a
        # symlink shim at the old path is no file to it: the operator's prefix under that top, as
        # secretstore.trust asks for it. Where that is, roots.operator_git reads from main's own layout:
        # this checkout's operator/ until move-plan step D, the operator repository after it; an engine's
        # top-level identities/keys/ is never read as the keys, unless main keeps the pre-move layout
        # (a top-level policies/authority.json), where the keys are at that old place.
        top = self._git("rev-parse", "-q", "--show-toplevel")
        if top.returncode or not top.stdout.strip():
            raise RosterError(f"{self.root} is not a git working tree: fetch the fabric")
        try:
            return roots.operator_git(os.fsdecode(top.stdout).strip(), "refs/remotes/origin/main")
        except ValueError as e:
            raise RosterError(f"cannot name the operator files on origin/main of {self.root}: {e}") from None

    def _read_all(self) -> dict[str, bytes]:
        return self._read_at(self._operator(), "identities/keys")

    def coordinator_holders(self) -> frozenset[str]:
        """The logins policies/authority.json lists under role_definitions.holders, as origin/main (or the operator
        repository's main) has it. Unlike the charter guard's reader, which takes a malformed list as no holder
        (its caller refuses a change then), a list this cannot read whole is a RosterError: an unreadable list
        rendered as 'no holders' would drop a coordinator's raised bucket without a word, and one read in part
        could raise it for a login that is no holder."""
        if self._authority is None:
            self._authority = self._read_at(self._operator(), "policies", only="authority.json")
        raw = self._authority.get("authority.json")
        if raw is None:
            raise RosterError(f"policies/authority.json {self._read_from} is missing: no holder can be named")
        try:
            definitions = json.loads(raw).get("role_definitions")
        except (ValueError, AttributeError):
            definitions = None
        holders = definitions.get("holders") if isinstance(definitions, dict) else None
        # A missing, empty or non-string role is the default role, fabric-coordinator, as common.role_of reads it for the guards.
        role = definitions.get("role") if isinstance(definitions, dict) else None
        if not isinstance(role, str):
            role = None
        if (not isinstance(definitions, dict) or role not in (None, "", COORDINATOR_ROLE)
                or not isinstance(holders, list) or not all(isinstance(h, str) and h for h in holders)):
            raise RosterError(f"policies/authority.json {self._read_from} has no readable {COORDINATOR_ROLE} "
                              "role_definitions.holders: no holder can be named")
        return frozenset(holders)

    def _read_at(self, og: roots.OperatorGit, rel: str, only: str | None = None) -> dict[str, bytes]:
        """Every file directly in `rel` as `og` stores it at its ref; only the one named `only`, when given."""
        try:
            # A single file is named by its own move-list entry (policies/authority.json): its directory is no entry.
            directory = og.path(*rel.split("/"), only).rsplit("/", 1)[0] if only else og.path(*rel.split("/"))
        except ValueError as e:
            raise RosterError(f"cannot name {rel} in {og.git_dir}: {e}") from None
        at = og if og.foreign else None
        if at is not None:
            self._read_from = f"at {og.ref} in the operator repository {og.git_dir}"
        if at is not None and self._git("rev-parse", "-q", "--verify", f"{og.ref}^{{commit}}", at=at).returncode:
            # A RosterError, so the carrier carries nothing (rule 2), and says which repository it could not read.
            raise RosterError(f"the operator repository {og.git_dir} has no {og.ref} to read the keys from: "
                              "clone or fetch it")
        listing = self._git("ls-tree", "-z", "--full-tree", og.ref, "--", directory + "/", at=at)
        if listing.returncode:
            return {}
        blobs: dict[str, str] = {}  # file name -> object id
        for entry in listing.stdout.split(b"\0"):
            meta, tab, path = entry.partition(b"\t")
            fields = meta.split()
            # A blob only, as `git show` of a path would have read it; a name with a slash is no direct child.
            if tab and len(fields) == 3 and fields[1] == b"blob":
                name = os.fsdecode(path)
                if name.startswith(directory + "/") and "/" not in name[len(directory) + 1:] \
                        and (only is None or name[len(directory) + 1:] == only):
                    blobs[name[len(directory) + 1:]] = fields[2].decode("ascii")
        if not blobs:
            return {}
        oids = sorted(set(blobs.values()))
        batch = self._git("cat-file", "--batch", stdin="".join(f"{o}\n" for o in oids).encode("ascii"), at=at)
        if batch.returncode:
            raise RosterError("git could not read the committed keys: cat-file failed")
        content: dict[str, bytes] = {}
        data, at = batch.stdout, 0
        for oid in oids:
            end = data.find(b"\n", at)
            header = data[at:end].split() if end >= 0 else []
            if len(header) != 3 or header[0].decode("ascii", "replace") != oid or header[1] != b"blob":
                raise RosterError("git could not read the committed keys: cat-file answered out of order")
            size = int(header[2])
            content[oid] = data[end + 1:end + 1 + size]
            at = end + 1 + size + 1
        return {name: content[oid] for name, oid in blobs.items()}

    def _show(self, name: str) -> bytes | None:
        if self._files is None:
            self._files = self._read_all()
        return self._files.get(name)

    def lineage(self) -> dict:
        raw = self._show("lineage.json")
        try:
            doc = json.loads(raw) if raw is not None else None
        except ValueError:
            doc = None
        if not isinstance(doc, dict):
            raise RosterError(f"identities/keys/lineage.json {self._read_from} is missing or not JSON")
        return doc

    def public_key(self, agent_id: str) -> bytes | None:
        return self._show(f"{agent_id}.asc")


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


class Verifier:
    """Detached-signature checks against committed keys, in one scratch GnuPG home.

    Each distinct key is imported once into a keyring file of its own and a signature is
    checked with gpg against that one file, so "only that key is in the keyring the
    check runs in" holds for every row: a row's signature never verifies against another
    row's key, whatever else was imported before it. `gpg --no-autostart` never
    starts gpg-agent, scdaemon or keyboxd: this check reads public keys only, and a per-row
    agent (and the processes to stop it) was most of what a render cost. A key file that
    also holds secret key packets does not import (gpg then wants the agent): refused as
    "does not import", where it was once imported; a committed secret is no key to trust.
    Even without an agent `gpg --import` makes the socket directory it would use,
    /run/user/<uid>/gnupg/d.<hash of the home>, which nothing else removes: one gpgconf at
    exit takes it away. Use as a context manager: the home is made on the first check and
    removed on exit."""

    def __init__(self) -> None:
        self._tmp: tempfile.TemporaryDirectory | None = None
        self._rings: dict[str, str | None] = {}  # sha256 of the key bytes -> keyring path, None if it did not import
        self._work = 0

    def __enter__(self) -> "Verifier":
        return self

    def __exit__(self, *_: object) -> None:
        if self._tmp is not None:
            # Whenever a home was made, not only after a finished import: a gpg killed at its timeout has made the directory too.
            try:
                subprocess.run(["gpgconf", "--homedir", self._tmp.name, "--remove-socketdir"],
                               capture_output=True, timeout=GPG_TIMEOUT, check=False)
            except (OSError, subprocess.TimeoutExpired):
                pass  # a socket directory left is a leak, not a verdict: the checks are done
            self._tmp.cleanup()
            self._tmp = None

    def _home(self) -> str:
        if self._tmp is None:
            self._tmp = tempfile.TemporaryDirectory(prefix="gz-roster-")
            os.chmod(self._tmp.name, 0o700)
        return self._tmp.name

    def _keyring(self, public_key: bytes) -> str | None:
        """A keyring holding exactly `public_key`, None when it does not import (remembered: the same
        bytes are asked about again for each row that names the key)."""
        digest = hashlib.sha256(public_key).hexdigest()
        if digest not in self._rings:
            home = self._home()
            ring = os.path.join(home, f"{digest}.kbx")
            imp = subprocess.run(["gpg", "--batch", "--no-tty", "--no-autostart", "--homedir", home,
                                  "--no-default-keyring", "--keyring", ring, "--import"],
                                 input=public_key, capture_output=True, timeout=GPG_TIMEOUT, check=False)
            self._rings[digest] = None if imp.returncode else ring
        return self._rings[digest]

    def verify(self, armored_sig: str, data: bytes, public_key: bytes, primary_fpr: str) -> str | None:
        """None when `armored_sig` is a good signature over `data` by a signing
        SUBKEY of `public_key`, whose primary is `primary_fpr`; else the reason."""
        try:
            ring = self._keyring(public_key)
            if ring is None:
                return "the committed public key does not import"
            home = self._home()
            self._work += 1
            sig_path, data_path = (os.path.join(home, f"{self._work}.{ext}") for ext in ("sig", "data"))
            with open(sig_path, "w", encoding="ascii") as fh:
                fh.write(armored_sig)
            with open(data_path, "wb") as fh:
                fh.write(data)
            r = subprocess.run(["gpg", "--batch", "--no-tty", "--no-autostart", "--homedir", home, "--no-default-keyring",
                                "--keyring", ring, "--status-fd=1", "--verify", sig_path, data_path],
                               capture_output=True, timeout=GPG_TIMEOUT, check=False)
        except UnicodeEncodeError:
            return "the signature is not ASCII armor"
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"gpg could not run: {type(e).__name__}"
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


def verify_detached(armored_sig: str, data: bytes, public_key: bytes, primary_fpr: str) -> str | None:
    """One check in a home of its own; a caller with several rows holds a Verifier."""
    with Verifier() as v:
        return v.verify(armored_sig, data, public_key, primary_fpr)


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
    with Verifier() as verifier:
        _check_signatures(roster, keys, lineage, root_id, refused, refuse, verifier)
    good = [dict(r) for i, r in enumerate(roster.rows) if i not in refused]
    bad = [Refusal(str(r.get("agent_id", "")), str(r.get("login", "")), refused[i])
           for i, r in enumerate(roster.rows) if i in refused]
    return good, bad


def _check_signatures(roster: Roster, keys: KeySource, lineage: dict, root_id: str, refused: dict[int, str],
                      refuse, verifier: Verifier) -> None:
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
        why = verifier.verify(str(row["login_signature"]), str(row["identity_show"]).encode("utf-8"),
                              agent_key, str(rec.get("fingerprint", "")))
        if why:
            refuse(i, f"login signature: {why}")
            continue
        why = verifier.verify(str(row["countersignature"]), canonical_row(row), root_key,
                              str(lineage[root_id].get("fingerprint", "")))
        if why:
            refuse(i, f"countersignature: {why}")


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


def render_config(roster: Roster, good: list[dict], agent_id: str, *, own_host: str,
                  coordinator_holders: frozenset[str] = frozenset()) -> str:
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
    # Only the two global keys: pinned 0.4.0 exits 1 on any other `direct` key off its default and on a misspelt one.
    direct = ""
    # No peer, no bucket to size: 0 is below the schema's minimum for all this code knows, and defaults serve an empty fan-in.
    if me["login"] in coordinator_holders and others:
        per_minute = min(GLOBAL_PER_MINUTE_MAX, PEER_PER_MINUTE * len(others))
        burst = min(GLOBAL_BURST_MAX, PEER_BURST * len(others))
        direct = f", direct: {{ inbound_rate_limit: {{ global_per_minute: {per_minute}, global_burst: {burst} }} }}"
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
        f"    - {{ id: {CLAUDE_ENDPOINT}, enabled: true, advertise: false, "
        "allowed_client_kinds: [claude-channel] }\n"
        "channels: { desired: [] }\n"
        "discovery:\n"
        "  providers:\n"
        "    - type: static-bootstrap\n"
        "      enabled: true\n"
        "      priority: 5\n"
        "      config:\n"
        f"        peers: {boot}\n"
        f"transport: {{ listen: {{ addresses: {json.dumps([listen()])} }}{direct} }}\n"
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
