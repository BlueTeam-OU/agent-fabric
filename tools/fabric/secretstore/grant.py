"""tools/fabric/secretstore/grant.py — the seal, the widening and the sweep of ADR-076 (rules 1, 2, 6, 7, 8), the
logic under `fabric-grant`.

CONTRACT
  mint      Everything that can be refused is refused before the provider is called: the granter's role (lineage at the
            operator's main, persona.role_of), the recipient, the entry and the provider under the operator's grant
            policy; an entry the store reserves; the recipient being the granter; a store with no remote, with a
            tracked change, or AHEAD of its remote (so that the seal's commit is the only one unpushed); a minting key
            the granter's store does not hold; an expiry not in the future. Then, in this process and never in argv, a
            file or a stream: the provider mints, the value is sealed with gpg to the recipient's key as committed at
            the operator's main and to no other, the sealed bytes are checked to hold exactly one public-key session
            packet, for an encryption key of that committed key, and no symmetric one, and one commit holding
            outbox/<id>/<entry> and grants/<id>.json is pushed.
  failure   After the mint and before that commit is pushed: the token is revoked; once that is confirmed the seal's
            own commit, and only it, is removed from the local store and the error names the token. A revoke that is
            not confirmed replaces the seal's commit with one holding only the grant record, marked revoke_failed, and
            no ciphertext; the next push carries it, the relay refuses it, and the sweep revokes it. A push that
            failed but reached the remote is a success. Nothing of the value is in any message, error or record.
  widen     The recipient already holds a token this store minted (an open mint record for that recipient and entry);
            the widening record is committed and pushed first, then the provider edits the token. An edit that is not
            confirmed leaves the record open, for the sweep to narrow.
  sweep     Every open record whose expiry has passed, and every one marked revoke_failed whatever its expiry: a mint is
            revoked at the provider, a widening narrowed; a confirmed one is marked closed and its outbox ciphertext
            removed, in one commit per sweep; one not confirmed is left open with its ciphertext. The sweep is never
            refused for the store being ahead of its remote.
  never     A value printed, logged, passed as an argument, written in clear, or held in a message; a token the provider
            returned as anything but bytes is revoked and refused."""
from __future__ import annotations

import os
import re
import tempfile
from collections.abc import Callable
from typing import NoReturn
from dataclasses import dataclass, replace
from datetime import datetime, timezone

from . import grant_record, handoff_policy, identities, providers
from .core import AGENT_ID_RE, CLIENT_RE, NAME_RE, StoreError, git, gpg, mint_agent_id, own_agent_id, store_dir, write_confined
from .entries import _after_commit, _before_write, _branch, _decrypt, _remote, _require_clean
from .keys import key_of_store
from .lock import write_lock
from .reserved import RegistryUnreadable, reserved
from .trust import _commit

_ENTRY_RE = re.compile(r"^client/([^/]+)/([^/]+)\.gpg$")
_PKESK_RE = re.compile(r"^:pubkey enc packet:.*\bkeyid ([0-9A-F]{16})\b", re.M)
_SKESK_RE = re.compile(r"^:symkey enc packet:", re.M)


@dataclass(frozen=True)
class Minted:
    handoff_id: str
    entry: str
    token_id: str
    recipient_login: str
    recipient_agent_id: str
    expires: datetime
    revoke_failed: bool = False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _id(now: datetime) -> str:
    return mint_agent_id(int(now.timestamp() * 1000))


def _entry_parts(entry: str) -> tuple[str, str]:
    m = _ENTRY_RE.fullmatch(entry)
    if not m or not CLIENT_RE.fullmatch(m.group(1)) or not NAME_RE.fullmatch(m.group(2)):
        raise StoreError(f"{entry!r} is not client/<client>/<NAME>.gpg: a fleet name is never handed off")
    return m.group(1), m.group(2)


def _require_own_identity(store: str, who: identities.Identity) -> None:
    if who.agent_id != own_agent_id(store):
        raise StoreError("the store's agent id is not the agent the operator's lineage records for it; nothing done")


def _require_synced(store: str) -> None:
    """The store is fetched, verified and level with its remote: the seal's commit must be the only one unpushed."""
    if not _remote(store):
        raise StoreError("the store has no remote: a handoff is pushed or it is not made; nothing minted")
    _require_clean(store)
    _before_write(store)
    branch = _branch(store)
    ahead = git(store, "rev-list", "--count", f"origin/{branch}..HEAD", check=False)
    if ahead.returncode != 0 or ahead.stdout.decode().strip() != "0":
        raise StoreError("the store is ahead of its remote: push it (fabric-secrets sync) and grant again; nothing minted")


def _minting_reader(store: str, entry: str) -> Callable[[], bytes]:
    path = os.path.join(store, *entry.split("/"))

    def read() -> bytes:
        if not os.path.isfile(path) or os.path.islink(path):
            raise StoreError(f"the store holds no minting key {entry}")
        value = _decrypt(path)
        if value is None:
            raise StoreError(f"the minting key {entry} could not be decrypted")
        return value
    return read


def encryption_keyids(key: bytes) -> set[str]:
    """The key ids of the encryption-capable keys in `key`, as gpg lists them."""
    listing = gpg("--show-keys", "--with-colons", "--keyid-format", "long", stdin=key).stdout.decode()
    ids = set()
    for line in listing.splitlines():
        f = line.split(":")
        if f[0] in ("pub", "sub") and len(f) > 11 and "e" in f[11] and f[1] not in ("r", "e", "i"):
            ids.add(f[4].upper())
    return ids


def _seal(value: bytes, key: bytes) -> bytes:
    """`value` encrypted to `key` alone. The bytes are checked before anyone is told they are sealed: one public-key
    session packet for an encryption key of `key`, no symmetric one, so that the handoff can be read by the recipient
    and by nobody the sender's own gpg.conf adds."""
    wanted = encryption_keyids(key)
    if not wanted:
        raise StoreError("the recipient's committed key has no usable encryption key; nothing sealed")
    with tempfile.TemporaryDirectory(prefix="grant-key-") as tmp:
        os.chmod(tmp, 0o700)
        key_file = os.path.join(tmp, "recipient.asc")
        with open(key_file, "wb") as fh:
            fh.write(key)
        sealed = gpg("--trust-model", "always", "--no-encrypt-to", "--encrypt", "--recipient-file", key_file, stdin=value).stdout
    # list-packets reads the packet headers and, without --list-only, then tries to decrypt: with no secret key for
    # them it exits non-zero after printing every packet, which is what is read here. It never gets the value, only
    # the ciphertext.
    packets = gpg("--list-only", "--list-packets", stdin=sealed, check=False).stdout.decode(errors="replace")
    if not one_session_packet_for(packets, wanted):
        raise StoreError("the sealed bytes are not one session packet for the recipient's committed key; nothing written")
    return sealed


def one_session_packet_for(listing: str, wanted: set[str]) -> bool:
    """`gpg --list-packets` output that shows exactly one public-key session packet, for one of `wanted` (upper-case
    long key ids), and no symmetric-key one (ADR-076 rule 3's ciphertext check, made by the sender as well)."""
    ids = _PKESK_RE.findall(listing)
    return len(ids) == 1 and not _SKESK_RE.search(listing) and ids[0] in wanted


def _commit_files(store: str, files: dict[str, bytes], message: str) -> None:
    for rel, data in files.items():
        git(store, "add", "--", os.path.relpath(write_confined(store, rel, data), store))
    if git(store, "diff", "--cached", "--quiet", check=False).returncode == 0:
        return
    _commit(store, message)


def _pushed(store: str) -> bool:
    """Whether HEAD is on the remote now: what a push that raised left, asked of the remote and not assumed."""
    branch = _branch(store)
    if git(store, "fetch", "-q", "origin", f"+{branch}:refs/remotes/origin/{branch}", check=False).returncode != 0:
        return False
    return git(store, "merge-base", "--is-ancestor", "HEAD", f"origin/{branch}", check=False).returncode == 0


def _head(store: str) -> str:
    return git(store, "rev-parse", "HEAD").stdout.decode().strip()


def mint(entry: str, recipient: str, scope: tuple[str, ...], expires: datetime, reason: str, request: str, *,
         provider: str | None = None, store: str | None = None, fabric: str | None = None,
         clock: Callable[[], datetime] = _now) -> Minted:
    client, name = _entry_parts(entry)
    if not scope or not all(isinstance(s, str) and s for s in scope):
        raise StoreError("a scope is one or more words")
    if not reason.strip() or not AGENT_ID_RE.fullmatch(request):
        raise StoreError("a grant names its reason and the message id (a UUIDv7) of the request it answers")
    now = clock()
    if expires.tzinfo is None or expires.utcoffset() is None or expires <= now:
        raise StoreError("the expiry is not a UTC instant in the future; nothing minted")
    expires = expires.astimezone(timezone.utc).replace(microsecond=0)
    store = store or store_dir()
    with write_lock(store):
        key_of_store(store)
        me = identities.lookup(own_agent_id(store) or "", fabric=fabric)
        _require_own_identity(store, me)
        if me.role is None:
            raise StoreError(f"the role of {me.login} cannot be derived from the operator's lineage; nothing minted")
        to = identities.lookup(recipient, key=True, fabric=fabric)
        if to.agent_id == me.agent_id:
            raise StoreError("the recipient is the granter: a handoff is to another login; nothing minted")
        if to.role is None:
            raise StoreError(f"the role of {to.login} cannot be derived from the operator's lineage; nothing minted")
        policy = handoff_policy.load(fabric)
        grant = policy.authorize(me.role, to.role, entry, provider=provider)
        try:
            why = reserved(name)
        except RegistryUnreadable as e:
            raise StoreError(f"the store's reserved names cannot be read ({e}); nothing minted") from None
        if why:
            raise StoreError(f"{name} is managed by {why}: it is never handed off")
        module = providers.load(grant.provider)
        _require_synced(store)
        read_key = _minting_reader(store, grant.minting_key)
        read_key()  # refused here, before a mint, when the store cannot give the key
        handoff = _id(now)
        before = _head(store)
        with providers.minting(read_key):
            try:
                token_id, value = module.mint(tuple(scope), expires)
            except Exception as e:  # noqa: BLE001 — whatever the provider raised is "not confirmed"; its text is not echoed
                raise StoreError(f"the provider {grant.provider} did not confirm a mint ({type(e).__name__}); "
                                 "a token may exist at the provider: check it by hand; nothing sealed") from None
            record = grant_record.GrantRecord(
                id=handoff, form="mint", login=to.login, agent_id=to.agent_id, entry=entry, provider=grant.provider,
                token_id=token_id if isinstance(token_id, str) else "", scope=tuple(scope), expires=expires,
                reason=reason.strip(), request=request)
            try:
                if not isinstance(value, bytes) or not value or not record.token_id:
                    raise StoreError("the provider returned no token id or no value of bytes")
                sealed = _seal(value, to.key or b"")
                del value
                _commit_files(store, {f"outbox/{handoff}/{entry}": sealed, f"grants/{handoff}.json": grant_record.dump(record)},
                              f"agent {me.login}: grant {handoff} {entry}")
                try:
                    _after_commit(store)
                except StoreError:
                    if not _pushed(store):
                        raise
            except Exception as e:  # noqa: BLE001 — every failure after the mint takes the token back first
                failure = e if isinstance(e, StoreError) else StoreError(f"{type(e).__name__} after the mint")
                _take_back(store, module, record, before, me.login, failure)
        return Minted(handoff, entry, record.token_id, to.login, to.agent_id, expires)


def _take_back(store: str, module, record: grant_record.GrantRecord, before: str, login: str, failure: StoreError) -> NoReturn:
    """A failure after a mint: revoke, then drop the seal's commit, or keep a record saying the revoke failed."""
    try:
        if not record.token_id:
            raise StoreError("the provider gave no token id to revoke")
        module.revoke(record.token_id)
    except Exception:  # noqa: BLE001 — not confirmed is not confirmed, whatever the provider raised
        git(store, "reset", "-q", "--hard", before, check=False)
        marked = replace(record, revoke_failed=True)
        _commit_files(store, {f"grants/{record.id}.json": grant_record.dump(marked)},
                      f"agent {login}: grant {record.id} revoke-failed")
        try:
            _after_commit(store)
        except StoreError as e:
            raise StoreError(f"{failure}; the token {record.token_id} was NOT revoked: a record marking it is committed "
                             f"locally and the next push carries it ({e})") from None
        raise StoreError(f"{failure}; the token {record.token_id} was NOT revoked: the record is pushed, marked "
                         "revoke_failed, and the next sweep revokes it") from None
    git(store, "reset", "-q", "--hard", before, check=False)
    raise StoreError(f"{failure}; the token {record.token_id} was revoked and the seal's commit removed") from None


def _open_records(store: str) -> list[grant_record.GrantRecord]:
    """Every record of grants/ in the store, unreadable ones refused: a record the reader cannot read is a record the
    sweep cannot close, and is said rather than skipped."""
    directory = os.path.join(store, "grants")
    out = []
    for fn in sorted(os.listdir(directory)) if os.path.isdir(directory) else []:
        record_id = fn[:-5] if fn.endswith(".json") else ""
        path = os.path.join(directory, fn)
        if not record_id or os.path.islink(path) or not os.path.isfile(path):
            raise StoreError(f"grants/{fn} is not a grant record file; nothing done")
        with open(path, "rb") as fh:
            out.append(grant_record.parse(record_id, fh.read()))
    return out


def widen(entry: str, recipient: str, permissions: tuple[str, ...], expires: datetime, reason: str, request: str, *,
          provider: str | None = None, store: str | None = None, fabric: str | None = None,
          clock: Callable[[], datetime] = _now) -> Minted:
    """Edit in place a token this store minted for `recipient` and `entry`: no value moves (ADR-076 rule 6). The record
    is committed and pushed before the provider is asked."""
    _entry_parts(entry)
    if not permissions or not all(isinstance(p, str) and p for p in permissions):
        raise StoreError("a widening names the permissions it adds")
    if not reason.strip() or not AGENT_ID_RE.fullmatch(request):
        raise StoreError("a grant names its reason and the message id (a UUIDv7) of the request it answers")
    now = clock()
    if expires.tzinfo is None or expires <= now:
        raise StoreError("the expiry is not a UTC instant in the future; nothing widened")
    expires = expires.astimezone(timezone.utc).replace(microsecond=0)
    store = store or store_dir()
    with write_lock(store):
        key_of_store(store)
        me = identities.lookup(own_agent_id(store) or "", fabric=fabric)
        _require_own_identity(store, me)
        to = identities.lookup(recipient, fabric=fabric)
        if me.role is None or to.role is None:
            raise StoreError("a role cannot be derived from the operator's lineage; nothing widened")
        grant = handoff_policy.load(fabric).authorize(me.role, to.role, entry, provider=provider)
        module = providers.load(grant.provider)
        _require_synced(store)
        held = [r for r in _open_records(store) if r.form == "mint" and r.agent_id == to.agent_id and r.entry == entry
                and r.provider == grant.provider and r.is_open() and not r.revoke_failed and not r.expired(now)]
        if not held:
            raise StoreError(f"this store holds no open grant of {entry} to {to.login} at {grant.provider} to widen; nothing done")
        token = held[-1]
        handoff = _id(now)
        record = grant_record.GrantRecord(
            id=handoff, form="widen", login=to.login, agent_id=to.agent_id, entry=entry, provider=grant.provider,
            token_id=token.token_id, scope=tuple(permissions), expires=expires, reason=reason.strip(), request=request)
        read_key = _minting_reader(store, grant.minting_key)
        read_key()
        before = _head(store)
        _commit_files(store, {f"grants/{handoff}.json": grant_record.dump(record)}, f"agent {me.login}: widen {handoff} {entry}")
        try:
            _after_commit(store)
        except StoreError:
            if not _pushed(store):
                git(store, "reset", "-q", "--hard", before, check=False)
                raise
        with providers.minting(read_key):
            try:
                module.widen(token.token_id, tuple(permissions))
            except Exception as e:  # noqa: BLE001
                raise StoreError(f"the provider {grant.provider} did not confirm the widening ({type(e).__name__}): the "
                                 f"record {handoff} stays open and the next sweep narrows it") from None
        return Minted(handoff, entry, token.token_id, to.login, to.agent_id, expires)


@dataclass(frozen=True)
class Swept:
    closed: tuple[str, ...]
    open: tuple[tuple[str, str], ...]  # (record id, why it is still open)


def sweep(*, store: str | None = None, fabric: str | None = None, clock: Callable[[], datetime] = _now) -> Swept:
    """Close every record that is due: past its expiry, or marked revoke_failed. A mint is revoked at the provider and a
    widening narrowed; only a confirmed one is closed and its ciphertext removed. One that is not confirmed stays open
    with its ciphertext, and is named with the reason. Never refused for the store being ahead of its remote."""
    now = clock()
    store = store or store_dir()
    with write_lock(store):
        key_of_store(store)
        me = identities.lookup(own_agent_id(store) or "", fabric=fabric)
        _require_own_identity(store, me)
        _require_clean(store)
        if _remote(store):
            _before_write(store)
        due = [r for r in _open_records(store) if r.is_open() and (r.revoke_failed or r.expired(now))]
        policy = handoff_policy.load(fabric) if due else None
        closed: list[str] = []
        left: list[tuple[str, str]] = []
        changes: dict[str, bytes] = {}
        for r in due:
            # The grant mint chose: the first of this provider that lists the record's entry for the recipient's role
            # (Policy.authorize, the same call). Two grants of a role at one provider differ in project, and so in the
            # minting key that can revoke what the other's key minted.
            try:
                to = identities.lookup(r.agent_id, fabric=fabric)
                if not me.role or not to.role:
                    raise StoreError(f"the role of {me.login if not me.role else to.login} cannot be derived from the operator's lineage")
                grants = [policy.authorize(me.role, to.role, r.entry, provider=r.provider)] if policy else []
            except StoreError as e:
                left.append((r.id, f"no grant of yours is known to have minted it ({e})"))
                continue
            if not grants:
                left.append((r.id, f"the grant policy lists no grant of yours at {r.provider} for {r.entry}"))
                continue
            try:
                module = providers.load(r.provider)
                with providers.minting(_minting_reader(store, grants[0].minting_key)):
                    if r.form == "mint":
                        module.revoke(r.token_id)
                    else:
                        module.narrow(r.token_id, r.scope)
            except Exception as e:  # noqa: BLE001 — not confirmed, whatever was raised; the text may name a token, never a value
                left.append((r.id, f"{'revoke' if r.form == 'mint' else 'narrowing'} not confirmed ({type(e).__name__})"))
                continue
            changes[f"grants/{r.id}.json"] = grant_record.dump(replace(r, closed=now.replace(microsecond=0)))
            closed.append(r.id)
        if closed:
            for rel, data in changes.items():
                git(store, "add", "--", os.path.relpath(write_confined(store, rel, data), store))
            for rid in closed:
                git(store, "rm", "-r", "-q", "--ignore-unmatch", "--", f"outbox/{rid}")
            _commit(store, f"agent {me.login}: sweep closed {len(closed)} grant(s)")
        if closed or (_remote(store) and git(store, "rev-list", "--count", f"origin/{_branch(store)}..HEAD", check=False).stdout.decode().strip() not in ("", "0")):
            _after_commit(store)
        return Swept(tuple(closed), tuple(left))
