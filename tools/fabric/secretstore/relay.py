"""tools/fabric/secretstore/relay.py — the parent's relay of sealed handoffs (ADR-076 rule 3), behind
`fabric-secrets store relay` and run on a cycle of the parent's control agent.

CONTRACT
  cycle     For each granter the grant policy names (the agents lineage.json records as this agent's children, or this
            agent itself, whose role the policy lists; roles derived from lineage at the operator's main, never from a
            binding or a store's settings/) the mirror is refreshed by the verified fetch, and every `grants/` record of
            form mint in it, with every `outbox/` path, is one handoff. A handoff is in one of the eight states of
            docs/split/sealed-handoffs.md §"The relay's states", decided from C (the recipient-store commit carrying
            the trailers `Handoff: <id>` and `Handoff-Sender: <sender agent id>`), L (relays/<sender id>/<id>.json in
            this agent's own store) and O (the outbox ciphertext), and the cycle does that row's one thing.
  relay     Row 1 only writes a byte into a recipient's store, and only there are expiry, `closed` and `revoke-failed`
            checked. Checks, each a refusal that leaves the handoff where it is: the ciphertext holds one public-key
            session packet for an encryption key of the recipient's committed key and no symmetric one (listed in an
            empty keyring, so that nothing is ever decrypted here); the recipient is the agent id the record names, whose
            login lineage records as the record's; the recipient's store is encrypted to that committed key; the policy
            lists sender role, recipient role and entry; the name is of client form and not one the store reserves;
            the entry is absent from the recipient's store or its last commit is a parent-signed one L records for the
            same sender. Then C, L and the outbox removal, in that order; a cycle that stops between them is finished
            by the next (rows 3 and 4), never refused.
  never     A byte of a value decrypted, logged or in a report; a grant record or a relay record with a key the reader
            does not know; a relay commit not signed by this agent; an entry another writer wrote replaced.
  report    What the cycle found, handoff by handoff, and every grant record open and past its expiry or marked
            revoke-failed, in the parent's state directory (report_path), which `fabric-secrets status` and the control
            agent's `keys` op read. The report is the cycle's own: a mirror it could not refresh, and a cycle that could not
            start, are said in `problems`, never left to the last report to say."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from . import grant_record, handoff_policy, identities, mirrors
from .core import StoreError, children_dir, git, gpg, own_agent_id, store_dir, write_confined
from .entries import _after_commit, _before_write, _branch, _remote, _require_clean
from .grant import _entry_parts, encryption_keyids, one_session_packet_for
from .keys import _key_file_fingerprint, key_of_store
from .lock import write_lock
from .reserved import RegistryUnreadable, reserved
from .trust import _commit, verify_signed_by, writers

_OUTBOX_RE = re.compile(r"^outbox/([^/]+)/(.+)$")
_GRANT_RE = re.compile(r"^grants/([^/]+)\.json$")
_TRAILER_RE = re.compile(r"^(Handoff|Handoff-Sender): (\S+)$", re.M)
_RELAY_KEYS = {"schema", "sender", "recipient", "entry", "commit", "sha256"}
_SHA_RE = re.compile(r"^[0-9a-f]{64}$")
_COMMIT_RE = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
_LOGIN_AND_ID = {"login", "agent_id"}

RELAYED, FINISHED, WAITING, REFUSED, DONE = "relayed", "finished", "waiting", "refused", "done"


@dataclass(frozen=True)
class Finding:
    """What the cycle did with one handoff: state is one of the five words above; `reason` says why a handoff
    is refused or waits, and is empty otherwise. Names and ids only, never a byte of a value."""
    sender: str
    handoff: str
    entry: str
    state: str
    reason: str = ""


@dataclass
class Report:
    at: str
    findings: list[Finding] = field(default_factory=list)
    open_grants: list[dict] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    def refused(self) -> list[Finding]:
        return [f for f in self.findings if f.state in (REFUSED, WAITING)]

    def as_json(self) -> dict:
        return {"schema": 1, "at": self.at, "findings": [asdict(f) for f in self.findings],
                "open_grants": self.open_grants, "problems": self.problems}


@dataclass(frozen=True)
class RelayRecord:
    sender: identities.Identity
    recipient: identities.Identity
    entry: str
    commit: str
    sha256: str


def _now() -> datetime:
    return datetime.now(timezone.utc)


REPORT_REL = os.path.join(".local", "state", "agent-fabric", "store-relay.json")


def report_path() -> str:
    """Under the account's home, not XDG_STATE_HOME: the control agent's `keys` op reads the same file from the home its
    context names (control/ops/keys.py), and a service's environment need not carry the variable a login shell does."""
    return os.path.join(os.path.expanduser("~"), REPORT_REL)


def read_report() -> dict | None:
    """The last cycle's report, or None when no cycle has written one here; an unreadable file is a StoreError, never
    a clean report."""
    try:
        with open(report_path(), "rb") as fh:
            doc = json.loads(fh.read())
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        raise StoreError(f"{report_path()} is unreadable ({type(e).__name__}): the relay's report cannot be read") from None
    if not isinstance(doc, dict) or doc.get("schema") != 1:
        raise StoreError(f"{report_path()} is not a relay report of schema 1")
    return doc


def _write_report(rep: Report) -> None:
    path = report_path()
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".store-relay-", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(rep.as_json(), fh, indent=1, sort_keys=True)
            fh.write("\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        if os.path.lexists(tmp):
            os.unlink(tmp)
        raise


# ── the relay record ────────────────────────────────────────────────────

def _identity_of(doc: object, where: str, known: dict[str, identities.Identity]) -> identities.Identity:
    if not isinstance(doc, dict) or set(doc) != _LOGIN_AND_ID:
        raise StoreError(f"relay record: {where} is not exactly {{login, agent_id}}")
    ident = known.get(doc["agent_id"]) if isinstance(doc["agent_id"], str) else None
    if ident is None or ident.login != doc["login"]:
        raise StoreError(f"relay record: {where} names an agent and login lineage.json does not record together")
    return ident


def parse_relay_record(raw: bytes, known: dict[str, identities.Identity]) -> RelayRecord:
    try:
        doc = json.loads(raw)
    except ValueError as e:
        raise StoreError(f"relay record: not JSON: {e}") from None
    if not isinstance(doc, dict) or set(doc) != _RELAY_KEYS:
        raise StoreError("relay record: not exactly the keys schema, sender, recipient, entry, commit, sha256")
    if doc["schema"] != 1 or isinstance(doc["schema"], bool):
        raise StoreError("relay record: schema is not 1")
    if not isinstance(doc["entry"], str) or not isinstance(doc["commit"], str) or not _COMMIT_RE.fullmatch(doc["commit"]) \
            or not isinstance(doc["sha256"], str) or not _SHA_RE.fullmatch(doc["sha256"]):
        raise StoreError("relay record: entry, commit or sha256 is not of the form written")
    return RelayRecord(_identity_of(doc["sender"], "sender", known), _identity_of(doc["recipient"], "recipient", known),
                       doc["entry"], doc["commit"], doc["sha256"])


def dump_relay_record(rec: RelayRecord) -> bytes:
    doc = {"schema": 1, "sender": {"login": rec.sender.login, "agent_id": rec.sender.agent_id},
           "recipient": {"login": rec.recipient.login, "agent_id": rec.recipient.agent_id},
           "entry": rec.entry, "commit": rec.commit, "sha256": rec.sha256}
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


# ── reading a store's commit, never its working tree ────────────────────

def _show(store: str, ref: str, rel: str) -> bytes | None:
    r = git(store, "cat-file", "blob", f"{ref}:{rel}", check=False)
    return r.stdout if r.returncode == 0 else None


def _listing(store: str, ref: str, *prefixes: str) -> list[str]:
    r = git(store, "ls-tree", "-r", "-z", "--name-only", ref, "--", *prefixes, check=False)
    return [p for p in r.stdout.decode("utf-8", "surrogateescape").split("\0") if p] if r.returncode == 0 else []


def _tip(store: str) -> str:
    """The commit on the store's remote, for a store that has one (a mirror always does): what is 'on the recipient's
    remote' is never read from a local commit nobody pushed."""
    if _remote(store):
        return f"refs/remotes/origin/{_branch(store)}"
    return "HEAD"


def _relay_commits(store: str, handoff: str, sender_id: str) -> list[str]:
    """The commits reachable from the store's remote tip whose message trailers are `Handoff: <handoff>` and
    `Handoff-Sender: <sender_id>`, read as trailers and never as prose (the grep only narrows what is parsed)."""
    out = git(store, "log", _tip(store), "--fixed-strings", f"--grep=Handoff: {handoff}", "--format=%H", check=False)
    if out.returncode != 0:
        return []
    hits = []
    for c in out.stdout.decode().split():
        msg = git(store, "log", "-1", "--format=%(trailers:only,unfold)", c).stdout.decode()
        found = dict(_TRAILER_RE.findall(msg))
        if found.get("Handoff") == handoff and found.get("Handoff-Sender") == sender_id:
            hits.append(c)
    return hits


def _touched(store: str, commit: str) -> list[str]:
    return [p for p in git(store, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "-z", commit).stdout
            .decode("utf-8", "surrogateescape").split("\0") if p]


# ── the checks ──────────────────────────────────────────────────────────

class NotAParent(StoreError):
    """The account running the cycle has no child in lineage; the command says so and exits 0, as the control agent's
    timer runs on every account."""


class Refused(Exception):
    """A handoff the cycle does not relay or finish, and why; the handoff is left where it was."""


def _sealed_to(cipher: bytes, key: bytes) -> None:
    wanted = encryption_keyids(key)
    if not wanted:
        raise Refused("the recipient's committed key has no usable encryption key")
    with tempfile.TemporaryDirectory(prefix="relay-packets-") as tmp:
        os.chmod(tmp, 0o700)
        # An empty keyring: a ciphertext sealed to this agent's own key as well must be read as packets, never decrypted.
        # --list-only: without it gpg goes on to try the passphrase of a symmetric packet, which is a decryption attempt.
        listing = gpg("--list-only", "--list-packets", stdin=cipher, homedir=tmp, check=False).stdout.decode(errors="replace")
    if not one_session_packet_for(listing, wanted):
        raise Refused("the ciphertext is not exactly one public-key session packet for the recipient's committed key")


def _check_recipient_store(recipient: identities.Identity, store: str) -> None:
    with tempfile.TemporaryDirectory(prefix="relay-key-") as tmp:
        os.chmod(tmp, 0o700)
        path = os.path.join(tmp, "recipient.asc")
        with open(path, "wb") as fh:
            fh.write(recipient.key or b"")
        committed = _key_file_fingerprint(path)
    if key_of_store(store) != committed:
        raise Refused(f"{recipient.login}'s store is encrypted to another key than the committed one")


def _check_name(entry: str) -> None:
    try:
        _, name = _entry_parts(entry)
    except StoreError as e:
        raise Refused(str(e)) from None
    try:
        who = reserved(name)
    except RegistryUnreadable as e:
        raise Refused(f"cannot tell whether {name} is managed ({e})") from None
    if who:
        raise Refused(f"{name} is managed by {who}, and is no client's name")


@dataclass
class _Cycle:
    me: identities.Identity
    by_id: dict[str, identities.Identity]
    policy: handoff_policy.Policy
    now: datetime
    fabric: str | None
    own: str
    recipients: dict[str, str | Refused] = field(default_factory=dict)

    def mirror_of(self, ident: identities.Identity) -> str:
        return self.own if ident.agent_id == self.me.agent_id else os.path.join(children_dir(), ident.agent_id)

    def refreshed(self, ident: identities.Identity) -> str:
        """A recipient's or sender's store, brought up by the verified fetch once in a cycle; a failure is kept and
        raised each time it is asked, so one broken mirror refuses its own handoffs and no other's."""
        cached = self.recipients.get(ident.agent_id)
        if cached is None:
            try:
                if ident.agent_id != self.me.agent_id and ident.parent != self.me.agent_id:
                    raise Refused(f"{ident.login} is no child of {self.me.login}: its mirror is not this agent's to write")
                if ident.agent_id != self.me.agent_id:
                    _drop_unpushed(self.mirror_of(ident))
                cached = self.own if ident.agent_id == self.me.agent_id else mirrors.refresh_mirror(ident.agent_id)
            except (StoreError, Refused) as e:
                cached = e if isinstance(e, Refused) else Refused(f"the store of {ident.login} could not be refreshed: {e}")
            self.recipients[ident.agent_id] = cached
        if isinstance(cached, Refused):
            raise cached
        return cached

    def parent_keys(self, recipient: identities.Identity) -> dict[str, bytes]:
        """This agent's key among the recipient's writers: the one signer of a relay commit."""
        mine = key_of_store(self.own)
        allowed = writers(recipient.agent_id, self.fabric)
        if mine not in allowed:
            raise Refused(f"this agent's key is not among the writers of {recipient.login}")
        return {mine: allowed[mine]}

    def relay_record(self, sender: identities.Identity, handoff: str) -> RelayRecord | None:
        raw = _show(self.own, "HEAD", f"relays/{sender.agent_id}/{handoff}.json")
        if raw is None:
            return None
        try:
            rec = parse_relay_record(raw, self.by_id)
        except StoreError as e:
            raise Refused(str(e)) from None
        if rec.sender.agent_id != sender.agent_id:
            raise Refused(f"the relay record under {sender.login}'s directory names {rec.sender.login} as the sender")
        return rec


def _recipient_of(cy: _Cycle, rec: grant_record.GrantRecord) -> identities.Identity:
    ident = cy.by_id.get(rec.agent_id)
    if ident is None or ident.login != rec.login:
        raise Refused(f"the grant record names {rec.login} with agent id {rec.agent_id}, which lineage.json does not record together")
    return ident


def _row1_checks(cy: _Cycle, sender: identities.Identity, rec: grant_record.GrantRecord, recipient: identities.Identity,
                 cipher: bytes) -> None:
    """`recipient` carries its committed key (identities.lookup(key=True))."""
    if not cy.policy.present:
        raise Refused("no grant policy: policies/handoff-grants.json is not at the operator's origin/main")
    if rec.revoke_failed:
        raise Refused("the grant record is marked revoke-failed: the sweep revokes the token first")
    if not rec.is_open():
        raise Refused("the grant record is closed")
    if rec.expired(cy.now):
        raise Refused("the grant is past its expiry")
    _check_name(rec.entry)
    if sender.role is None or recipient.role is None:
        raise Refused("lineage derives no role for the sender or the recipient")
    try:
        cy.policy.authorize(sender.role, recipient.role, rec.entry, provider=rec.provider)
    except StoreError as e:
        raise Refused(str(e)) from None
    _sealed_to(cipher, recipient.key or b"")


def _replaceable(cy: _Cycle, store: str, sender: identities.Identity, recipient: identities.Identity, entry: str) -> None:
    """The entry is absent, or its last commit is a parent-signed one a relay record of the same sender names: an entry
    another writer wrote, at any time since, is never replaced."""
    if git(store, "cat-file", "-e", f"HEAD:{entry}", check=False).returncode != 0:
        return
    last = git(store, "log", "-1", "--format=%H", "HEAD", "--", entry).stdout.decode().strip()
    own = [p for p in _listing(cy.own, "HEAD", f"relays/{sender.agent_id}")]
    named = False
    for p in own:
        raw = _show(cy.own, "HEAD", p)
        try:
            r = parse_relay_record(raw or b"", cy.by_id)
        except StoreError:
            continue
        if r.sender.agent_id == sender.agent_id and r.entry == entry and r.commit == last:
            named = True
    if not named:
        raise Refused(f"{entry} is held in the recipient's store, and its last commit is not a relay of this sender's")
    try:
        verify_signed_by(store, last, cy.parent_keys(recipient))
    except StoreError as e:
        raise Refused(str(e)) from None


def _drop_unpushed(mirror: str) -> None:
    """A child's mirror without the commits of its own that its remote never had. A relay killed between its commit and
    its push (the control agent's timeout is a SIGKILL) leaves such a commit in the mirror: the verified fetch's
    fast-forward would take it as the mirror's own state, the replace check would read the unrelayed entry as held, and
    the next writer's push would be refused for good. The mirror is the parent's view of the child's store and no
    record of its own (mirrors.put drops a refused put the same way), and whatever was dropped is found again by the
    state table: C not on the remote is row 1, O still in the sender's store.
    A commit the remote ever had is never dropped, however the remote moved since: a commit is "never had" when no value
    the remote-tracking ref has held (its reflog, which keeps every ancestor of each) reaches it, so a remote rewound
    behind what the mirror took verified (the verified fetch keeps that state) loses the mirror nothing. Without a
    reflog every commit reads as never had, and the oldest of them is the root, which has no parent to go back to:
    nothing is dropped. The lock is the writers', so a commit in flight is
    never dropped."""
    if not os.path.isdir(os.path.join(mirror, ".git")):
        return
    ref = f"refs/remotes/origin/{_branch(mirror)}"
    with write_lock(mirror):
        held = git(mirror, "reflog", "show", "--format=%H", ref, check=False)
        seen = held.stdout.decode().split() if held.returncode == 0 else []
        mine = git(mirror, "rev-list", "--reverse", "--first-parent", "HEAD", "--not", *seen, check=False)
        oldest = mine.stdout.decode().split()[:1] if mine.returncode == 0 else []
        if oldest:
            parent = git(mirror, "rev-parse", "--verify", "-q", f"{oldest[0]}^", check=False)
            if parent.returncode == 0:
                _undo(mirror, parent.stdout.decode().strip())


def _head(store: str) -> str:
    return git(store, "rev-parse", "HEAD").stdout.decode().strip()


def _undo(store: str, before: str) -> None:
    """Back to where the write began: this agent's own commit only. Never to the remote's tip, which for this agent's
    own store would drop an unpushed commit that is not this write's."""
    git(store, "reset", "-q", "--hard", before, check=False)


def _write_recipient(cy: _Cycle, sender: identities.Identity, rec: grant_record.GrantRecord,
                     recipient: identities.Identity, cipher: bytes) -> str:
    """The relay commit C: the bytes unchanged, signed by this agent, its trailers naming the handoff and the sender.
    The replace check is made under the mirror's write lock after the last fetch; the push is refused by the remote
    when anything was written since, and a refused push resets the mirror to its remote."""
    store = cy.mirror_of(recipient)
    with write_lock(store):
        _require_clean(store)
        _before_write(store)
        _check_recipient_store(recipient, store)
        _replaceable(cy, store, sender, recipient, rec.entry)
        before = _head(store)
        git(store, "add", "--", os.path.relpath(write_confined(store, rec.entry, cipher), store))
        _commit(store, f"parent {cy.me.login}: relay {rec.entry} from {sender.login}\n\n"
                       f"Handoff: {rec.id}\nHandoff-Sender: {sender.agent_id}")
        commit = _head(store)
        try:
            _after_commit(store)
        except StoreError:
            _undo(store, before)
            raise
    return commit


def _write_relay_record(cy: _Cycle, handoff: str, rec: RelayRecord) -> None:
    store = cy.own
    with write_lock(store):
        _require_clean(store)
        _before_write(store)
        git(store, "add", "--", os.path.relpath(
            write_confined(store, f"relays/{rec.sender.agent_id}/{handoff}.json", dump_relay_record(rec)), store))
        _commit(store, f"parent {cy.me.login}: relayed {rec.entry} for handoff {handoff}")
        _after_commit(store)


def _remove_outbox(cy: _Cycle, sender: identities.Identity, handoff: str, entry: str) -> None:
    """The outbox ciphertext removed from the sender's mirror. Already gone from the sender's remote (its own sweep
    removed it) is success, not a conflict."""
    store = cy.mirror_of(sender)
    rel = f"outbox/{handoff}/{entry}"
    for attempt in (1, 2):
        with write_lock(store):
            _require_clean(store)
            _before_write(store)
            if git(store, "cat-file", "-e", f"HEAD:{rel}", check=False).returncode != 0:
                return
            before = _head(store)
            git(store, "rm", "-q", "--", rel)
            _commit(store, f"parent {cy.me.login}: handoff {handoff} relayed, its outbox ciphertext removed")
            try:
                _after_commit(store)
                return
            except StoreError:
                _undo(store, before)
                if attempt == 2:
                    raise


def _blob(store: str, commit: str, entry: str) -> bytes:
    raw = _show(store, commit, entry)
    if raw is None:
        raise Refused(f"the relay commit {commit[:12]} holds no {entry}")
    return raw


def _one(cy: _Cycle, sender: identities.Identity, handoff: str, rec: grant_record.GrantRecord,
         outbox_entry: str | None, sender_store: str) -> Finding:
    """One handoff through the state table. Returns what was done; a Refused is the caller's to report."""
    entry = rec.entry
    if outbox_entry is not None and outbox_entry != rec.entry:
        raise Refused(f"the outbox path {outbox_entry} is not the grant record's entry {rec.entry}")
    cipher = _show(sender_store, "HEAD", f"outbox/{handoff}/{entry}") if outbox_entry else None
    recipient = identities.lookup(_recipient_of(cy, rec).agent_id, key=True, fabric=cy.fabric)
    rstore = cy.refreshed(recipient)
    relayed = cy.relay_record(sender, handoff)
    commits = _relay_commits(rstore, handoff, sender.agent_id)
    if len(commits) > 1:
        raise Refused("the handoff id is on more than one relay commit: reused")
    if not commits:
        if relayed is not None:
            raise Refused("a relay record with no relay commit on the recipient's remote")
        if cipher is None:
            if not rec.is_open():
                return Finding(sender.login, handoff, entry, DONE)
            return Finding(sender.login, handoff, entry, WAITING,
                           "no outbox ciphertext and no relay commit: open until the sweep closes the record")
        _row1_checks(cy, sender, rec, recipient, cipher)
        commit = _write_recipient(cy, sender, rec, recipient, cipher)
        _write_relay_record(cy, handoff, RelayRecord(sender, recipient, entry, commit, hashlib.sha256(cipher).hexdigest()))
        _remove_outbox(cy, sender, handoff, entry)
        return Finding(sender.login, handoff, entry, RELAYED)
    commit = commits[0]
    try:
        verify_signed_by(rstore, commit, cy.parent_keys(recipient))
    except StoreError as e:
        raise Refused(str(e)) from None
    if _touched(rstore, commit) != [entry]:
        raise Refused(f"the relay commit {commit[:12]} does not write exactly {entry}")
    written = _blob(rstore, commit, entry)
    sha = hashlib.sha256(written).hexdigest()
    if cipher is not None and written != cipher:
        raise Refused("the handoff id is reused: the relay commit's bytes are not the outbox ciphertext")
    if relayed is not None and (relayed.commit != commit or relayed.sha256 != sha or relayed.entry != entry
                                or relayed.recipient.agent_id != recipient.agent_id):
        raise Refused("the handoff id is reused: its relay record names another commit or other bytes")
    if relayed is None:
        _write_relay_record(cy, handoff, RelayRecord(sender, recipient, entry, commit, sha))
    if cipher is not None:
        _remove_outbox(cy, sender, handoff, entry)
    return Finding(sender.login, handoff, entry, FINISHED if (relayed is None or cipher is not None) else DONE)


def _handoffs(store: str) -> tuple[dict[str, grant_record.GrantRecord | str], dict[str, str], list[grant_record.GrantRecord],
                                   dict[str, list[str]]]:
    """(the mint records by id, an unreadable one's reason instead; the outbox entry by id; every record, for the
    report of what is open; the ids with more than one outbox path, which no row of the table decides)."""
    recs: dict[str, grant_record.GrantRecord | str] = {}
    every: list[grant_record.GrantRecord] = []
    outbox: dict[str, str] = {}
    many: dict[str, list[str]] = {}
    for path in _listing(store, "HEAD", "grants", "outbox"):
        if m := _GRANT_RE.fullmatch(path):
            try:
                rec = grant_record.parse(m.group(1), _show(store, "HEAD", path) or b"")
            except StoreError as e:
                recs[m.group(1)] = str(e)
                continue
            every.append(rec)
            if rec.form == "mint":
                recs[rec.id] = rec
        elif m := _OUTBOX_RE.fullmatch(path):
            if m.group(1) in outbox:
                many.setdefault(m.group(1), [outbox[m.group(1)]]).append(m.group(2))
            outbox[m.group(1)] = m.group(2)
    return recs, outbox, every, many


STALE_AFTER_S = 3600  # twelve periods of the control agent's timer: a cycle killed by its timeout writes nothing


def stale_line(at: str, now: datetime) -> str | None:
    """The line for a report whose cycle ended long ago, or None; a time that cannot be read is said, not passed."""
    try:
        then = datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return f"problem: the report's time {at!r} cannot be read"
    age = (now - then).total_seconds()
    return f"problem: the last relay cycle ended {int(age // 60)} minutes ago; the relay is not running" if age > STALE_AFTER_S else None


def attention(doc: Report | dict) -> list[str]:
    """One line per handoff that is refused or waits, per grant open past its expiry or marked revoke-failed, and per
    problem: what `fabric-secrets status` and `fabric-ctl keys` say until it is gone. The same text for a Report and for
    the JSON it wrote."""
    doc = doc.as_json() if isinstance(doc, Report) else doc
    out = [f"{f['sender']} handoff {f['handoff']} {f['entry']}: {f['state']}" + (f" — {f['reason']}" if f["reason"] else "")
           for f in doc["findings"] if f["state"] in (REFUSED, WAITING)]
    out += [f"{g['sender']} grant {g['id']} {g['entry']} ({g['provider']} token {g['token_id']}): "
            + ("marked revoke-failed" if g["revoke_failed"] else f"past its expiry {g['expires']}") + ", not closed"
            for g in doc["open_grants"]]
    out += [f"problem: {p}" for p in doc["problems"]]
    return out


def lines(rep: Report | dict) -> list[str]:
    """`fabric-secrets store relay`'s output: what needs attention, then what this cycle finished."""
    doc = rep.as_json() if isinstance(rep, Report) else rep
    done = [f"{f['sender']} handoff {f['handoff']} {f['entry']}: {f['state']}" for f in doc["findings"]
            if f["state"] in (RELAYED, FINISHED)]
    return attention(doc) + done or ["no handoff waits"]


def cycle(fabric: str | None = None, clock: Callable[[], datetime] = _now) -> Report:
    """One pass of the relay, and its report written beside the others' state. Raises StoreError only when this
    agent cannot tell who it is or what the operator's lineage says; everything else is a finding. A cycle that
    raises still replaces the report, with the reason as a problem: the report the last good cycle left would read,
    in `fabric-secrets status`, as the state of a relay that has not run since."""
    now = clock()
    try:
        return _cycle(fabric, now)
    except NotAParent:
        raise
    except StoreError as e:
        failed = Report(grant_record.format_instant(now))
        failed.problems.append(f"the relay could not run: {e}")
        try:
            _write_report(failed)
        except (StoreError, OSError):
            pass  # the report's own failure is said by `status` (an unreadable report); the cycle's reason is raised below
        raise


def _cycle(fabric: str | None, now: datetime) -> Report:
    rep = Report(grant_record.format_instant(now))
    own = store_dir()
    me_id = own_agent_id(own)
    agents = identities.agents(fabric)
    by_id = {a.agent_id: a for a in agents}
    if me_id is None or me_id not in by_id:
        raise StoreError("this store's agent id is not one the operator's lineage records; no handoff relayed")
    me = by_id[me_id]
    if not any(a.parent == me.agent_id for a in agents):
        # A granter's own outbox is the sender's to leave for its parent: a cycle here would read it as this agent's to relay.
        raise NotAParent(f"{me.login} is no agent's parent in the operator's lineage: nothing to relay")
    policy = handoff_policy.load(fabric)
    cy = _Cycle(me, by_id, policy, now, fabric, own)
    granter_roles = {g.granter_role for g in policy.grants}
    for sender in sorted(agents, key=lambda a: a.login):
        mine = sender.agent_id == me.agent_id or sender.parent == me.agent_id
        if not mine or (policy.present and sender.role not in granter_roles):
            continue
        if sender.agent_id != me.agent_id and not os.path.isdir(os.path.join(cy.mirror_of(sender), ".git")):
            if policy.present:
                rep.problems.append(f"{sender.login}: no mirror of its store here (store_enroll.py first); its handoffs are not looked at")
            continue
        try:
            store = cy.own if sender.agent_id == me.agent_id else (
                cy.refreshed(sender) if policy.present else cy.mirror_of(sender))
        except Refused as e:
            rep.problems.append(str(e))
            continue
        recs, outbox, every, many = _handoffs(store)
        for rid, r in recs.items():
            if isinstance(r, str):
                rep.findings.append(Finding(sender.login, rid, outbox.get(rid, ""), REFUSED, r))
        for rid in sorted(set(outbox) - set(recs)):
            rep.findings.append(Finding(sender.login, rid, outbox[rid], REFUSED, "no grant record"))
        for rid, r in sorted(recs.items()):
            if isinstance(r, str):
                continue
            if not policy.present:
                rep.findings.append(Finding(sender.login, rid, r.entry, REFUSED,
                                            "no grant policy: policies/handoff-grants.json is not at the operator's origin/main"))
                continue
            if rid in many:
                rep.findings.append(Finding(sender.login, rid, r.entry, REFUSED,
                                            f"more than one outbox path under the handoff id: {', '.join(sorted(many[rid]))}"))
                continue
            try:
                done = _one(cy, sender, rid, r, outbox.get(rid), store)
                if done.state != DONE:
                    rep.findings.append(done)
            except Refused as e:
                rep.findings.append(Finding(sender.login, rid, r.entry, REFUSED, str(e)))
            except StoreError as e:
                rep.findings.append(Finding(sender.login, rid, r.entry, WAITING, f"not finished, the next cycle retries: {e}"))
        for r in every:
            if r.is_open() and (r.revoke_failed or r.expired(now)):
                rep.open_grants.append({"sender": sender.login, "id": r.id, "form": r.form, "entry": r.entry,
                                        "provider": r.provider, "token_id": r.token_id,
                                        "expires": grant_record.format_instant(r.expires), "revoke_failed": r.revoke_failed})
    _write_report(rep)
    return rep
