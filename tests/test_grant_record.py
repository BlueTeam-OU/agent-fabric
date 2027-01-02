#!/usr/bin/env python3
"""The clear record beside a handoff, grants/<id>.json (agent-fabric ADR-076 rules 2, 6, 7): secretstore/grant_record.py.

Every field is read, and a record the reader does not fully know refuses whole: an unknown key (so a field is never
silently ignored), a key written twice, a missing one, a value of another type, an id that is no UUIDv7, a time that is
not an RFC 3339 instant in UTC. `dump` writes what `parse` reads back, in a fixed order; `expired`/`is_open` are the
sweep's two questions and `revoke_failed` is a flag that only ever reads as true.

Mutations each case fails on: the key set widened (the unknown-key case), the duplicate-key hook dropped (the twice
case), a zone other than UTC converted instead of refused (the offset case), `revoke_failed: false` read as a
flag absent (the false case), `closed` ignored (the closed case), `expired` compared with `<` (the boundary case),
`scope` as a list read as its first element (the list case), the id not checked (the id case), dump's key order or a
dropped optional key (the round-trip cases).

Plain script: ok/FAIL, exit 1."""
from __future__ import annotations

import copy
import json
import os
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
from secretstore import grant_record as gr  # noqa: E402
from secretstore.core import StoreError  # noqa: E402

HID = "0194b000-0000-7000-8000-00000000000a"
AID = "0194a000-0000-7000-8000-000000000002"
BASE = {
    "schema": 1, "form": "mint", "recipient": {"login": "edge-hosting-01", "agent_id": AID},
    "entry": "client/gzapi/EDGE_READ_TOKEN.gpg", "provider": "edge", "token_id": "tok-123", "scope": "zone:read",
    "expires": "2027-02-01T10:00:00Z", "reason": "read the certificate status", "request": "0194c000-0000-7000-8000-000000000001",
}
NOW = datetime(2027, 2, 1, 10, 0, 0, tzinfo=timezone.utc)


def read(mutate=None, record_id: str = HID):
    doc = copy.deepcopy(BASE)
    if mutate:
        mutate(doc)
    return gr.parse(record_id, json.dumps(doc).encode())


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:500]}"))
        fails += not good

    def refuses(label: str, mutate, says: str, record_id: str = HID) -> None:
        try:
            read(mutate, record_id)
        except StoreError as e:
            check(label, says in str(e), e)
        else:
            check(label, False, "read")

    rec = read()
    check("a mint record is read whole", (rec.id, rec.form, rec.login, rec.agent_id, rec.entry, rec.provider, rec.token_id,
                                        rec.scope, rec.expires, rec.reason, rec.request) ==
          (HID, "mint", "edge-hosting-01", AID, BASE["entry"], "edge", "tok-123", ("zone:read",), NOW, BASE["reason"],
           BASE["request"]), rec)
    check("a record is open until it is closed", rec.is_open() and not rec.revoke_failed and rec.closed is None)
    check("a widen record is read", read(lambda d: d.update(form="widen")).form == "widen")
    check("a scope that is a list keeps every part", read(lambda d: d.update(scope=["a:read", "b:write"])).scope == ("a:read", "b:write"))
    closed = read(lambda d: d.update(closed="2027-02-02T00:00:00Z"))
    check("a closed record is not open", not closed.is_open() and closed.closed == datetime(2027, 2, 2, tzinfo=timezone.utc), closed)
    check("revoke_failed true reads as the flag", read(lambda d: d.update(revoke_failed=True)).revoke_failed)
    check("fractional seconds and +00:00 are UTC",
          read(lambda d: d.update(expires="2027-02-01T10:00:00.5+00:00")).expires > NOW)
    check("expiry is `at or after`: the instant itself has passed, a second before it has not",
          rec.expired(NOW) and not rec.expired(NOW - timedelta(seconds=1)))

    refuses("an unknown key refuses the record", lambda d: d.update(note="x"), "'note'")
    refuses("a missing key refuses the record", lambda d: d.pop("token_id"), "'token_id'")
    refuses("a schema other than 1 refuses", lambda d: d.update(schema=2), "schema")
    refuses("a form other than mint or widen refuses", lambda d: d.update(form="relay"), "form")
    refuses("a recipient with another key refuses", lambda d: d["recipient"].update(role="x"), "recipient")
    refuses("a recipient agent id that is no UUIDv7 refuses", lambda d: d["recipient"].update(agent_id="abc"), "agent_id")
    refuses("a recipient login that is no login refuses", lambda d: d["recipient"].update(login="A B"), "login")
    refuses("an entry of the env/ form refuses", lambda d: d.update(entry="env/GH_TOKEN.gpg"), "entry")
    refuses("an entry that climbs refuses", lambda d: d.update(entry="client/../X.gpg"), "entry")
    refuses("a provider that is no module key refuses", lambda d: d.update(provider="../edge"), "provider")
    refuses("an empty token id refuses", lambda d: d.update(token_id=""), "token_id")
    refuses("an empty scope list refuses", lambda d: d.update(scope=[]), "scope")
    refuses("a scope part that is not text refuses", lambda d: d.update(scope=["a", 1]), "scope")
    refuses("an expiry in a local zone is refused, not converted", lambda d: d.update(expires="2027-02-01T12:00:00+02:00"), "UTC")
    refuses("an expiry with no zone refuses", lambda d: d.update(expires="2027-02-01T10:00:00"), "UTC")
    refuses("an expiry that is no date refuses", lambda d: d.update(expires="2027-13-45T10:00:00Z"), "expires")
    refuses("a closed that is no instant refuses", lambda d: d.update(closed="yesterday"), "closed")
    refuses("revoke_failed false refuses: present means true", lambda d: d.update(revoke_failed=False), "revoke_failed")
    refuses("an id that is no UUIDv7 refuses", None, "UUIDv7", record_id="0194b000-0000-4000-8000-00000000000a")
    try:
        gr.parse(HID, b'{"schema": 1, "schema": 1}')
        check("a key written twice refuses", False, "read")
    except StoreError as e:
        check("a key written twice refuses", "twice" in str(e), e)
    try:
        gr.parse(HID, b"[]")
        check("a record that is not an object refuses", False, "read")
    except StoreError as e:
        check("a record that is not an object refuses", "object" in str(e), e)

    check("dump writes what parse reads", gr.parse(HID, gr.dump(rec)) == rec)
    full = read(lambda d: d.update(revoke_failed=True, closed="2027-02-02T00:00:00Z", scope=["a", "b"]))
    check("dump keeps the optional keys and a scope list", gr.parse(HID, gr.dump(full)) == full and full.revoke_failed
          and full.closed is not None)
    check("dump writes a fixed key order", list(json.loads(gr.dump(full))) == [
        "schema", "form", "recipient", "entry", "provider", "token_id", "scope", "expires", "reason", "request",
        "revoke_failed", "closed"])
    try:
        gr.format_instant(datetime(2027, 1, 1))
        check("an instant to write must be in UTC", False, "written")
    except ValueError:
        check("an instant to write must be in UTC", True)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
