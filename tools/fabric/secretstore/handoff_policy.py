"""tools/fabric/secretstore/handoff_policy.py — the operator's grant policy, read as ADR-076 rule 8 and
docs/split/sealed-handoffs.md ("Grant policy") say.

CONTRACT
  file      policies/handoff-grants.json in the operator repository, read at its origin/main the way the store's writers
            are (trust._main_source), never from a checkout. The file is absent at main: the policy is `absent`, no
            granter exists, and a caller refuses with `no grant policy`. A file that cannot be read, or main itself: a
            StoreError saying so, never "absent".
  shape     {"schema": 1, "description": str (optional, read by nothing), "grants": [grant, ...]}; a grant is exactly
            {"granter_role", "provider", "project", "minting_key", "recipients": [{"role", "entries": [entry, ...]}, ...]}.
            Any other key, at either level, refuses the whole file; so does a key written twice.
  values    roles match ROLE_RE; `provider` is a module key, [a-z][a-z0-9_]* (it is read as a file name, never a path);
            `project` is a project projects/registry.json declares and whose `client` projects/clients.json lists;
            `minting_key` and every entry are client/<client>/<NAME>.gpg with <client> that project's client and <NAME>
            matching NAME_RE, so a fleet (env/) name is never one of them; an entry list is not empty and holds no
            name twice; no two grants share a granter role, provider and project; no recipient role is listed twice in
            one grant. The reader refuses the whole file on any one of these, naming where.
  lookup    grant(granter_role, provider, project) is the one grant; `recipient_entries` the entries a role may receive
            under it. Nothing else is inferred: a role, provider or entry the file does not list is not allowed."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from . import trust
from .core import CLIENT_RE, NAME_RE, PROVIDER_RE, StoreError
from .roles import ROLE_RE

POLICY_PATH = "policies/handoff-grants.json"
_ENTRY_RE = re.compile(r"^client/([^/]+)/([^/]+)\.gpg$")
_TOP = {"schema", "description", "grants"}
_GRANT = {"granter_role", "provider", "project", "minting_key", "recipients"}
_RECIPIENT = {"role", "entries"}


@dataclass(frozen=True)
class Recipient:
    role: str
    entries: tuple[str, ...]


@dataclass(frozen=True)
class Grant:
    granter_role: str
    provider: str
    project: str
    client: str
    minting_key: str
    recipients: tuple[Recipient, ...]

    def recipient_entries(self, role: str) -> tuple[str, ...]:
        for r in self.recipients:
            if r.role == role:
                return r.entries
        return ()


@dataclass(frozen=True)
class Policy:
    """`present` is False for an absent file, which is not an empty one: both allow nothing, but the relay names the
    first `no grant policy`."""
    present: bool
    grants: tuple[Grant, ...] = ()

    def grant(self, granter_role: str, provider: str, project: str) -> Grant | None:
        for g in self.grants:
            if (g.granter_role, g.provider, g.project) == (granter_role, provider, project):
                return g
        return None

    def authorize(self, granter_role: str, recipient_role: str, entry: str, *, provider: str | None = None) -> Grant:
        """The grant that lets `granter_role` hand `entry` to `recipient_role`, or a StoreError naming the first thing
        the policy does not allow: the same refusals the relay makes, taken early by the grant command (ADR-076 rule
        8), so that nothing is minted for a handoff the relay would refuse. `provider`, where given, narrows the grant
        to that provider's."""
        if not self.present:
            raise StoreError("no grant policy: policies/handoff-grants.json is not at the operator's origin/main")
        mine = [g for g in self.grants_of(granter_role) if provider is None or g.provider == provider]
        if not mine:
            raise StoreError(f"the grant policy lists no grant for the role {granter_role!r}"
                             + (f" at the provider {provider!r}" if provider else ""))
        recipients = [g for g in mine if g.recipient_entries(recipient_role)]
        if not recipients:
            raise StoreError(f"the grant policy does not let the role {granter_role!r} grant to the role {recipient_role!r}")
        for g in recipients:
            if entry in g.recipient_entries(recipient_role):
                return g
        raise StoreError(f"the grant policy does not let the role {granter_role!r} grant {entry} to the role {recipient_role!r}")

    def grants_of(self, granter_role: str) -> tuple[Grant, ...]:
        return tuple(g for g in self.grants if g.granter_role == granter_role)


def _no_duplicates(pairs: list[tuple[str, object]]) -> dict:
    out: dict = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"the key {k!r} is written twice")
        out[k] = v
    return out


def _strings(doc: object, keys: set[str], where: str) -> dict:
    if not isinstance(doc, dict):
        raise StoreError(f"{POLICY_PATH}: {where} is not an object")
    extra = sorted(set(doc) - keys)
    missing = sorted(k for k in keys - {"description"} if k not in doc)
    if extra:
        raise StoreError(f"{POLICY_PATH}: {where} has the key {extra[0]!r} the reader does not know")
    if missing:
        raise StoreError(f"{POLICY_PATH}: {where} lacks {missing[0]!r}")
    return doc


def _text(value: object, where: str, pattern: re.Pattern[str] | None = None) -> str:
    if not isinstance(value, str) or not value or (pattern is not None and not pattern.fullmatch(value)):
        raise StoreError(f"{POLICY_PATH}: {where} is not a valid {'value' if pattern is None else 'name'}")
    return value


def _entry(value: object, client: str, where: str) -> str:
    text = _text(value, where)
    m = _ENTRY_RE.fullmatch(text)
    if not m or not CLIENT_RE.fullmatch(m.group(1)) or not NAME_RE.fullmatch(m.group(2)):
        raise StoreError(f"{POLICY_PATH}: {where} is not client/<client>/<NAME>.gpg")
    if m.group(1) != client:
        raise StoreError(f"{POLICY_PATH}: {where} is of client {m.group(1)!r}, and its project's client is {client!r}")
    return text


def parse(raw: bytes | None, registry: object, clients: object) -> Policy:
    """The policy `raw` holds (None: the file is absent at main), judged against the registry and clients.json as
    parsed. StoreError, naming where, for anything the contract above refuses."""
    if raw is None:
        return Policy(present=False)
    try:
        doc = json.loads(raw, object_pairs_hook=_no_duplicates)
    except ValueError as e:
        raise StoreError(f"{POLICY_PATH} is not JSON: {e}") from None
    doc = _strings(doc, _TOP, "the file")
    if doc["schema"] != 1 or isinstance(doc["schema"], bool):
        raise StoreError(f"{POLICY_PATH}: schema is not 1")
    if "description" in doc and not isinstance(doc["description"], str):
        raise StoreError(f"{POLICY_PATH}: description is not a string")
    if not isinstance(doc["grants"], list):
        raise StoreError(f"{POLICY_PATH}: grants is not a list")
    projects = registry.get("projects") if isinstance(registry, dict) else None
    listed = clients.get("clients") if isinstance(clients, dict) else None
    if not isinstance(projects, dict) or not isinstance(listed, dict):
        raise StoreError(f"{POLICY_PATH} cannot be judged: projects/registry.json or projects/clients.json has no "
                         "`projects` or `clients` object")
    grants: list[Grant] = []
    for i, raw_grant in enumerate(doc["grants"]):
        at = f"grants[{i}]"
        g = _strings(raw_grant, _GRANT, at)
        role = _text(g["granter_role"], f"{at}.granter_role", ROLE_RE)
        provider = _text(g["provider"], f"{at}.provider", PROVIDER_RE)
        project = _text(g["project"], f"{at}.project")
        declared = projects.get(project)
        client = declared.get("client") if isinstance(declared, dict) else None
        if not isinstance(client, str) or client not in listed:
            raise StoreError(f"{POLICY_PATH}: {at}.project {project!r} is not a project registry.json declares "
                             "for a client clients.json lists")
        minting = _entry(g["minting_key"], client, f"{at}.minting_key")
        if not isinstance(g["recipients"], list) or not g["recipients"]:
            raise StoreError(f"{POLICY_PATH}: {at}.recipients is not a non-empty list")
        recipients: list[Recipient] = []
        for j, raw_r in enumerate(g["recipients"]):
            rat = f"{at}.recipients[{j}]"
            r = _strings(raw_r, _RECIPIENT, rat)
            rrole = _text(r["role"], f"{rat}.role", ROLE_RE)
            if not isinstance(r["entries"], list) or not r["entries"]:
                raise StoreError(f"{POLICY_PATH}: {rat}.entries is not a non-empty list")
            entries = tuple(_entry(e, client, f"{rat}.entries[{k}]") for k, e in enumerate(r["entries"]))
            if len(set(entries)) != len(entries):
                raise StoreError(f"{POLICY_PATH}: {rat}.entries names an entry twice")
            if any(x.role == rrole for x in recipients):
                raise StoreError(f"{POLICY_PATH}: {at} lists the recipient role {rrole!r} twice")
            recipients.append(Recipient(rrole, entries))
        if any((x.granter_role, x.provider, x.project) == (role, provider, project) for x in grants):
            raise StoreError(f"{POLICY_PATH}: {at} repeats the granter role, provider and project of an earlier grant")
        grants.append(Grant(role, provider, project, client, minting, tuple(recipients)))
    return Policy(present=True, grants=tuple(grants))


def load(fabric: str | None = None) -> Policy:
    """The policy at the operator's origin/main. Main unreadable, or the registry or clients.json missing there, is a
    StoreError: the answer `absent` is only for a main that has no policy file."""
    files = trust.operator_files(POLICY_PATH, "projects/registry.json", "projects/clients.json",
                                 required=("projects/registry.json", "projects/clients.json"), fabric=fabric)
    raw = files[POLICY_PATH]
    if raw is None:
        return Policy(present=False)
    try:
        registry = json.loads(files["projects/registry.json"] or b"")
        clients = json.loads(files["projects/clients.json"] or b"")
    except ValueError as e:
        raise StoreError(f"projects/registry.json or projects/clients.json at the operator's main is not JSON: {e}") from None
    return parse(raw, registry, clients)
