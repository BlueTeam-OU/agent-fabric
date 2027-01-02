"""tools/fabric/secretstore/identities.py — who a login or agent id is, as the operator's origin/main says (ADR-076 rule 3).

CONTRACT
  source    identities/keys/lineage.json, identities/roles/catalog.json and policies/authority.json, and for a key
            identities/keys/<agent id>.asc, each read at the operator's origin/main (trust.operator_files); the three
            files come from the one commit main names, the key from the main of a moment later (a key file is
            never rewritten under its id, ADR-038). Never a binding, a store's settings/ or a checkout: what an agent writes itself
            decides nothing here.
  role      persona.role_of(login, the catalog's ids, the fabric-coordinator holders authority.json lists): the same
            derivation `persona` makes, so the grant command, the relay and the roster name one role for one login.
  refusal   a login or agent id lineage.json does not record, a lineage or catalog that is not the shape read, and a file
            main lacks: a StoreError saying so. A role that derives to nothing is None, not a default.
  key       the armored key bytes as committed; what they are (one primary key, its certification) is keys.py's check,
            not this module's."""
from __future__ import annotations

import json
from dataclasses import dataclass

import persona

from . import trust
from .core import AGENT_ID_RE, StoreError

LINEAGE = "identities/keys/lineage.json"
CATALOG = "identities/roles/catalog.json"
AUTHORITY = "policies/authority.json"


@dataclass(frozen=True)
class Identity:
    agent_id: str
    login: str
    parent: str | None
    role: str | None
    key: bytes | None = None


def _json(raw: bytes | None, rel: str) -> object:
    try:
        return json.loads(raw or b"")
    except ValueError as e:
        raise StoreError(f"{rel} at the operator's main is not JSON: {e}") from None


def _holders(authority: object) -> set[str]:
    definitions = authority.get("role_definitions") if isinstance(authority, dict) else None
    out: set[str] = set()
    for d in [definitions] if isinstance(definitions, dict) else (definitions or []):
        if isinstance(d, dict) and d.get("role") == "fabric-coordinator":
            out |= {h for h in (d.get("holders") or []) if isinstance(h, str)}
    return out


def _read(fabric: str | None) -> tuple[list[tuple[str, dict]], list[str], set[str]]:
    rels = (LINEAGE, CATALOG, AUTHORITY)
    files = trust.operator_files(*rels, required=rels, fabric=fabric)
    lineage = _json(files[LINEAGE], LINEAGE)
    catalog = _json(files[CATALOG], CATALOG)
    roles = catalog.get("roles") if isinstance(catalog, dict) else None
    if not isinstance(lineage, dict) or not isinstance(roles, list):
        raise StoreError(f"{LINEAGE} or {CATALOG} at the operator's main is not the shape read")
    agents = [(aid, rec) for aid, rec in lineage.items() if isinstance(rec, dict) and AGENT_ID_RE.fullmatch(aid)]
    return (agents, [r["id"] for r in roles if isinstance(r, dict) and isinstance(r.get("id"), str)],
            _holders(_json(files[AUTHORITY], AUTHORITY)))


def _identity(aid: str, rec: dict, role_ids: list[str], holders: set[str]) -> Identity:
    login = rec.get("login")
    if not isinstance(login, str) or not login:
        raise StoreError(f"{LINEAGE} records no login for {aid}")
    parent = rec.get("parent")
    return Identity(aid, login, parent if isinstance(parent, str) else None, persona.role_of(login, role_ids, holders))


def agents(fabric: str | None = None) -> list[Identity]:
    """Every agent lineage.json records, each with the role `lookup` derives, from one reading of the three files.
    An agent whose record has no login is left out, not guessed at: `lookup` refuses it by name."""
    recs, role_ids, holders = _read(fabric)
    return [_identity(aid, rec, role_ids, holders) for aid, rec in recs
            if isinstance(rec.get("login"), str) and rec.get("login")]


def lookup(who: str, *, key: bool = False, fabric: str | None = None) -> Identity:
    """The agent `who` names, a login or an agent id; `key` also reads its committed key."""
    recs, role_ids, holders = _read(fabric)
    found = [(aid, rec) for aid, rec in recs if who in (aid, rec.get("login"))]
    if len(found) != 1:
        raise StoreError(f"{who!r} is {'no agent' if not found else 'more than one agent'} {LINEAGE} at the operator's main records")
    aid, rec = found[0]
    ident = _identity(aid, rec, role_ids, holders)
    material = None
    if key:
        rel = f"identities/keys/{aid}.asc"
        material = trust.operator_files(rel, required=(rel,), fabric=fabric)[rel]
    return Identity(ident.agent_id, ident.login, ident.parent, ident.role, material)
