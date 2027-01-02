"""tools/fabric/secretstore/grant_record.py — the clear JSON record beside a handoff, grants/<id>.json in the
sender's store (ADR-076 rules 2, 6, 7; docs/split/sealed-handoffs.md, "Terms").

CONTRACT
  shape     {"schema": 1, "form": "mint"|"widen", "recipient": {"login", "agent_id"}, "entry", "provider", "token_id",
            "scope", "expires", "reason", "request"} and, optionally, "revoke_failed": true and "closed": <time>.
            A key the reader does not know refuses the record, so a field is never silently ignored; so does a key
            written twice, a required key missing, or a value of another type.
  values    `entry` is client/<client>/<NAME>.gpg; `provider` is a module key ([a-z][a-z0-9_]*); `agent_id` a UUIDv7
            and `login` LOGIN_RE; `token_id`, `reason` and `request` non-empty text; `scope` non-empty text or a
            non-empty list of non-empty text; `expires` and `closed` RFC 3339 instants in UTC (a `Z` or `+00:00`
            suffix) as the sweep compares them. `revoke_failed`, where present, is true.
  id        the record's file name is its handoff id, a UUIDv7; `parse` takes the id beside the bytes and checks it.
  never     a value, a key or a ciphertext: the record is clear and is read by the relay and the sweep, which must not
            be able to hold a secret by reading it."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .core import AGENT_ID_RE, CLIENT_RE, LOGIN_RE, NAME_RE, PROVIDER_RE, StoreError

_ENTRY_RE = re.compile(r"^client/([^/]+)/([^/]+)\.gpg$")
_KEYS = {"schema", "form", "recipient", "entry", "provider", "token_id", "scope", "expires", "reason", "request"}
_OPTIONAL = {"revoke_failed", "closed"}
FORMS = ("mint", "widen")


@dataclass(frozen=True)
class GrantRecord:
    id: str
    form: str
    login: str
    agent_id: str
    entry: str
    provider: str
    token_id: str
    scope: tuple[str, ...]
    expires: datetime
    reason: str
    request: str
    revoke_failed: bool = False
    closed: datetime | None = None

    def is_open(self) -> bool:
        return self.closed is None

    def expired(self, now: datetime) -> bool:
        return self.expires <= now


def instant(text: object, where: str) -> datetime:
    """An RFC 3339 instant in UTC; StoreError otherwise. A zone other than UTC is refused rather than converted: the
    sweep compares what the record says with a clock, and a record that names a local time says it ambiguously."""
    if not isinstance(text, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)", text):
        raise StoreError(f"grant record: {where} is not an RFC 3339 instant in UTC")
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        raise StoreError(f"grant record: {where} is not a date and time") from None


def format_instant(when: datetime) -> str:
    if when.tzinfo is None or when.utcoffset() != timedelta(0):
        raise ValueError("an instant to write is in UTC")
    return when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _no_duplicates(pairs: list[tuple[str, object]]) -> dict:
    out: dict = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"the key {k!r} is written twice")
        out[k] = v
    return out


def _text(value: object, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise StoreError(f"grant record: {where} is not text")
    return value


def parse(record_id: str, raw: bytes) -> GrantRecord:
    """The record `raw` holds, as the file `grants/<record_id>.json`. StoreError naming the field for anything the
    contract refuses."""
    if not AGENT_ID_RE.fullmatch(record_id):
        raise StoreError(f"grant record {record_id!r}: the handoff id is not a UUIDv7")
    try:
        doc = json.loads(raw, object_pairs_hook=_no_duplicates)
    except ValueError as e:
        raise StoreError(f"grant record {record_id}: not JSON: {e}") from None
    if not isinstance(doc, dict):
        raise StoreError(f"grant record {record_id}: not an object")
    extra = sorted(set(doc) - _KEYS - _OPTIONAL)
    missing = sorted(_KEYS - set(doc))
    if extra:
        raise StoreError(f"grant record {record_id}: the key {extra[0]!r} is one the reader does not know")
    if missing:
        raise StoreError(f"grant record {record_id}: lacks {missing[0]!r}")
    if doc["schema"] != 1 or isinstance(doc["schema"], bool):
        raise StoreError(f"grant record {record_id}: schema is not 1")
    if doc["form"] not in FORMS:
        raise StoreError(f"grant record {record_id}: form is not one of {', '.join(FORMS)}")
    who = doc["recipient"]
    if not isinstance(who, dict) or set(who) != {"login", "agent_id"}:
        raise StoreError(f"grant record {record_id}: recipient is not exactly {{login, agent_id}}")
    if not isinstance(who["login"], str) or not LOGIN_RE.fullmatch(who["login"]):
        raise StoreError(f"grant record {record_id}: recipient.login is not a login")
    if not isinstance(who["agent_id"], str) or not AGENT_ID_RE.fullmatch(who["agent_id"]):
        raise StoreError(f"grant record {record_id}: recipient.agent_id is not a UUIDv7")
    m = _ENTRY_RE.fullmatch(doc["entry"]) if isinstance(doc["entry"], str) else None
    if not m or not CLIENT_RE.fullmatch(m.group(1)) or not NAME_RE.fullmatch(m.group(2)):
        raise StoreError(f"grant record {record_id}: entry is not client/<client>/<NAME>.gpg")
    if not isinstance(doc["provider"], str) or not PROVIDER_RE.fullmatch(doc["provider"]):
        raise StoreError(f"grant record {record_id}: provider is not a module key")
    scope = doc["scope"]
    parts = [scope] if isinstance(scope, str) else scope
    if not isinstance(parts, list) or not parts or not all(isinstance(p, str) and p for p in parts):
        raise StoreError(f"grant record {record_id}: scope is not text or a non-empty list of text")
    if "revoke_failed" in doc and doc["revoke_failed"] is not True:
        raise StoreError(f"grant record {record_id}: revoke_failed, where present, is true")
    return GrantRecord(
        id=record_id, form=doc["form"], login=who["login"], agent_id=who["agent_id"], entry=doc["entry"],
        provider=doc["provider"], token_id=_text(doc["token_id"], "token_id"), scope=tuple(parts),
        expires=instant(doc["expires"], "expires"), reason=_text(doc["reason"], "reason"),
        request=_text(doc["request"], "request"), revoke_failed="revoke_failed" in doc,
        closed=instant(doc["closed"], "closed") if "closed" in doc else None)


def dump(rec: GrantRecord) -> bytes:
    """The record's bytes, keys in a fixed order, so two writers of one record write one file."""
    doc: dict[str, object] = {
        "schema": 1, "form": rec.form, "recipient": {"login": rec.login, "agent_id": rec.agent_id},
        "entry": rec.entry, "provider": rec.provider, "token_id": rec.token_id,
        "scope": list(rec.scope) if len(rec.scope) > 1 else rec.scope[0], "expires": format_instant(rec.expires),
        "reason": rec.reason, "request": rec.request}
    if rec.revoke_failed:
        doc["revoke_failed"] = True
    if rec.closed is not None:
        doc["closed"] = format_instant(rec.closed)
    return (json.dumps(doc, indent=2) + "\n").encode()
