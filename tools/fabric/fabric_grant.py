#!/usr/bin/env python3
"""tools/fabric/fabric_grant.py — fabric-grant: hand another login a credential sealed to its key, through the stores
(agent-fabric ADR-076; docs/split/sealed-handoffs.md). Runs AS THE GRANTER. bin/fabric-grant is a forwarder that checks
the pinned Python and execs this.

  fabric-grant mint  --entry client/<client>/<NAME>.gpg --to LOGIN --scope WORD [--scope WORD ...]
                     (--expires RFC3339-UTC | --expires-in <n>(h|d)) --reason TEXT --request MESSAGE-ID [--provider KEY] [--json]
  fabric-grant widen --entry client/<client>/<NAME>.gpg --to LOGIN --permission WORD [--permission WORD ...]
                     (--expires RFC3339-UTC | --expires-in <n>(h|d)) --reason TEXT --request MESSAGE-ID [--provider KEY] [--json]
  fabric-grant sweep [--json]

THE CONTRACT
  mint      Asks the provider for a token, seals its value to LOGIN's committed key in this process and pushes it as
            outbox/<id>/<entry> with grants/<id>.json (secretstore/grant.py says what is refused first and what happens
            on a failure after the mint). The value is never printed, logged, passed as an argument or written in
            clear. stdout: `handoff`, `entry`, `recipient`, `token`, `expires` lines, then the INFO the granter sends to
            the recipient's address (ADR-076 rule 5): it names the handoff, entry, scope, expiry, reason and the request
            it answers, and carries no value and no ciphertext. --json: one object with those fields and `info`.
  widen     Adds permissions to the token this store minted for LOGIN and the entry; no value moves. Prints as mint.
  sweep     Closes every grant that is due: revokes a minted token, narrows a widening, past its expiry or marked
            revoke_failed. stdout: `closed <id>` and `open <id>: <why>` lines. Run it before each new grant.
  exit      0 done (sweep: nothing left open); 1 refused or not confirmed, one line on stderr `fabric-grant: <why>`, no
            traceback; 2 usage (argparse's, on stderr).
  reads     the environment's store (AGENT_FABRIC_SECRET_STORE, else the account's default), the operator's origin/main
            for lineage, keys and policy; never a checkout's copy of them."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from secretstore import grant  # noqa: E402
from secretstore.core import StoreError  # noqa: E402
from secretstore.grant_record import format_instant, instant  # noqa: E402

_IN_RE = re.compile(r"^([1-9][0-9]{0,3})([hd])$")


def _expiry(ns: argparse.Namespace, parser: argparse.ArgumentParser) -> datetime:
    if bool(ns.expires) == bool(ns.expires_in):
        parser.error("name the expiry once: --expires RFC3339-UTC or --expires-in <n>h|d")
    if ns.expires:
        try:
            return instant(ns.expires, "--expires")
        except StoreError as e:
            parser.error(str(e))
    m = _IN_RE.fullmatch(ns.expires_in)
    if not m:
        parser.error("--expires-in is a count and h or d, as 12h or 30d")
    return datetime.now(timezone.utc) + timedelta(**{"hours" if m.group(2) == "h" else "days": int(m.group(1))})


def info_body(minted: grant.Minted, scope: tuple[str, ...], reason: str, request: str, form: str) -> str:
    """The INFO the granter sends `TO` the recipient's address (ADR-076 rule 5): what was granted, never how to read it."""
    common = (f"handoff: {minted.handoff_id}\nentry: {minted.entry}\n")
    tail = f"expires: {format_instant(minted.expires)}\nreason: {reason}\nanswers: {request}\n"
    if form == "mint":
        return (f"A credential was granted to you.\n{common}scope: {' '.join(scope)}\n{tail}"
                "It reaches your store through the parent's relay and your next `fabric-secrets sync`; "
                "no message carries a value.\n")
    return f"A grant to you was widened in place.\n{common}permissions added: {' '.join(scope)}\n{tail}"


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="fabric-grant", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="verb", required=True)
    for verb, many in (("mint", "--scope"), ("widen", "--permission")):
        s = sub.add_parser(verb)
        s.add_argument("--entry", required=True)
        s.add_argument("--to", required=True, metavar="LOGIN")
        s.add_argument(many, action="append", required=True, dest="words", metavar="WORD")
        s.add_argument("--expires")
        s.add_argument("--expires-in", dest="expires_in")
        s.add_argument("--reason", required=True)
        s.add_argument("--request", required=True, metavar="MESSAGE-ID")
        s.add_argument("--provider")
        s.add_argument("--json", action="store_true")
    s = sub.add_parser("sweep")
    s.add_argument("--json", action="store_true")
    return p


def main(argv: list[str]) -> int:
    parser = _parser()
    ns = parser.parse_args(argv)
    try:
        if ns.verb == "sweep":
            res = grant.sweep()
            if ns.json:
                print(json.dumps({"closed": list(res.closed), "open": [{"id": i, "why": w} for i, w in res.open]}))
            else:
                for rid in res.closed:
                    print(f"closed {rid}")
                for rid, why in res.open:
                    print(f"open {rid}: {why}")
            return 1 if res.open else 0
        expires = _expiry(ns, parser)
        words = tuple(ns.words)
        do = grant.mint if ns.verb == "mint" else grant.widen
        kw = {"scope" if ns.verb == "mint" else "permissions": words}
        minted = do(entry=ns.entry, recipient=ns.to, expires=expires, reason=ns.reason, request=ns.request,
                    provider=ns.provider, **kw)
    except StoreError as e:
        print(f"fabric-grant: {e}", file=sys.stderr)
        return 1
    info = info_body(minted, words, ns.reason.strip(), ns.request, ns.verb)
    if ns.json:
        print(json.dumps({"handoff": minted.handoff_id, "entry": minted.entry, "recipient": minted.recipient_login,
                          "token": minted.token_id, "expires": format_instant(minted.expires), "info": info}))
    else:
        print(f"handoff {minted.handoff_id}\nentry {minted.entry}\nrecipient {minted.recipient_login}\n"
              f"token {minted.token_id}\nexpires {format_instant(minted.expires)}\n\n{info}", end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
