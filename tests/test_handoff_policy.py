#!/usr/bin/env python3
"""The operator's grant policy reader (agent-fabric ADR-076 rule 8; docs/split/sealed-handoffs.md, "Grant policy"):
secretstore/handoff_policy.py.

The shape the operator's file has is read whole; an absent file is `absent`, never an empty policy and never an
error; a file the reader does not fully know refuses as a whole, naming where (an unknown key at any level, a key
written twice, a client that is not the project's, an env/ name, a provider that is not a module key, a repeat).
`load` reads the operator's origin/main, never a checkout, and an unreadable main is an error, not `absent`.

Mutations each case fails on: the top-level key set widened (the unknown-key cases), `description` refused (the real
shape), a duplicate JSON key taken as the last (the twice case), `schema` compared loosely (the true case), the client
of an entry compared to nothing (the other-client case), CLIENT_RE or NAME_RE dropped from the entry check (the env/ and
lowercase cases), the provider pattern dropped (the provider cases), a repeated granter/provider/project taken as the
first (the repeat case), a recipient's entries looked up across recipients (the lookup case), `absent` returned for an
unreadable main (the main cases), the checkout read in place of origin/main (the checkout case).

Against a scratch operator repository whose origin/main is the operator's main. Plain script: ok/FAIL, exit 1."""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from git_env import scrub_process_env  # noqa: E402
scrub_process_env()
from secretstore import handoff_policy as hp  # noqa: E402
from secretstore.core import StoreError  # noqa: E402
from test_store_path_set import commit, git, operator  # noqa: E402

REGISTRY = {"projects": {"gzapp": {"client": "gzapi"}, "other": {"client": "acme"}, "nowhere": {"client": "ghost"}}}
CLIENTS = {"clients": {"gzapi": {}, "acme": {}}}
MINTER = "client/gzapi/TOKEN_MINTER.gpg"
READ = "client/gzapi/EDGE_READ_TOKEN.gpg"
BASE = {
    "schema": 1,
    "description": "who may grant what",
    "grants": [{"granter_role": "architect-cto", "provider": "edge", "project": "gzapp", "minting_key": MINTER,
                "recipients": [{"role": "edge-hosting", "entries": [READ]},
                               {"role": "reviewer", "entries": ["client/gzapi/OTHER_TOKEN.gpg"]}]}],
}


def policy(mutate=None):
    doc = copy.deepcopy(BASE)
    if mutate:
        mutate(doc)
    return hp.parse(json.dumps(doc).encode(), REGISTRY, CLIENTS)


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:500]}"))
        fails += not good

    def refuses(label: str, mutate, says: str) -> None:
        try:
            policy(mutate)
        except StoreError as e:
            check(label, says in str(e), e)
        else:
            check(label, False, "read")

    def grant0(doc):
        return doc["grants"][0]

    p = policy()
    g = p.grant("architect-cto", "edge", "gzapp")
    check("the real shape, description included, is read", p.present and g is not None and g.client == "gzapi"
          and g.minting_key == MINTER, p)
    check("the entries one recipient role may receive are its own", g is not None
          and g.recipient_entries("edge-hosting") == (READ,) and g.recipient_entries("reviewer") != (READ,), g)
    check("a role, provider or project the file does not list has no grant",
          p.grant("coordinator", "edge", "gzapp") is None and p.grant("architect-cto", "other", "gzapp") is None
          and p.grant("architect-cto", "edge", "other") is None)
    check("a recipient role the grant does not list may receive nothing",
          g is not None and g.recipient_entries("nobody") == ())
    no_description = policy(lambda d: d.pop("description"))
    check("description is optional", no_description.present and len(no_description.grants) == 1)
    check("an absent file is no granter, and is not an empty policy",
          not hp.parse(None, REGISTRY, CLIENTS).present and not hp.parse(None, REGISTRY, CLIENTS).grants)
    empty = policy(lambda d: d.update(grants=[]))
    check("a present file with no grant is present and grants nothing", empty.present and not empty.grants)

    def denies(label: str, says: str, *args, **kw) -> None:
        try:
            p.authorize(*args, **kw)
        except StoreError as e:
            check(label, says in str(e), e)
        else:
            check(label, False, "authorized")

    check("a granter, recipient role and listed entry are authorized",
          p.authorize("architect-cto", "edge-hosting", READ) is g and p.authorize("architect-cto", "edge-hosting", READ, provider="edge") is g)
    denies("a granter role the policy does not list is refused", "no grant for the role 'coordinator'", "coordinator", "edge-hosting", READ)
    denies("a provider the granter has no grant at is refused", "provider 'other'", "architect-cto", "edge-hosting", READ, provider="other")
    denies("a recipient role not listed is refused", "to the role 'nobody'", "architect-cto", "nobody", READ)
    denies("an entry listed for another recipient is refused", "grant client/gzapi/OTHER_TOKEN.gpg to the role 'edge-hosting'",
           "architect-cto", "edge-hosting", "client/gzapi/OTHER_TOKEN.gpg")
    denies("the minting key is not an entry anyone may receive", f"grant {MINTER}", "architect-cto", "edge-hosting", MINTER)
    try:
        hp.Policy(present=False).authorize("architect-cto", "edge-hosting", READ)
        check("an absent policy refuses as `no grant policy`", False, "authorized")
    except StoreError as e:
        check("an absent policy refuses as `no grant policy`", "no grant policy" in str(e), e)

    refuses("an unknown top-level key refuses the file", lambda d: d.update(note="x"), "'note'")
    refuses("an unknown grant key refuses the file", lambda d: grant0(d).update(extra=1), "'extra'")
    refuses("an unknown recipient key refuses the file", lambda d: grant0(d)["recipients"][0].update(extra=1), "'extra'")
    refuses("a missing key refuses the file", lambda d: grant0(d).pop("provider"), "'provider'")
    refuses("a schema other than 1 refuses", lambda d: d.update(schema=2), "schema")
    refuses("schema true is not 1", lambda d: d.update(schema=True), "schema")
    refuses("a description that is not a string refuses", lambda d: d.update(description=7), "description")
    refuses("grants that is not a list refuses", lambda d: d.update(grants={}), "grants")
    refuses("a grant that is not an object refuses", lambda d: d.update(grants=["x"]), "grants[0]")
    refuses("a granter role that is no role refuses", lambda d: grant0(d).update(granter_role="Architect"), "granter_role")
    for bad in ("Edge", "edge/x", "../edge", "edge.x", "1edge", "edge-x", ""):
        refuses(f"the provider {bad!r} is no module key", lambda d, b=bad: grant0(d).update(provider=b), "provider")
    refuses("a project the registry does not declare refuses", lambda d: grant0(d).update(project="missing"), "project")
    refuses("a project whose client clients.json does not list refuses", lambda d: grant0(d).update(project="nowhere"),
            "project")
    refuses("a minting key of another client refuses", lambda d: grant0(d).update(minting_key="client/acme/K.gpg"),
            "project's client")
    refuses("an entry of another client refuses", lambda d: grant0(d)["recipients"][0].update(entries=["client/acme/K.gpg"]),
            "project's client")
    refuses("an env/ entry refuses: a fleet name is never one", lambda d: grant0(d)["recipients"][0].update(entries=["env/GH_TOKEN.gpg"]),
            "client/<client>/<NAME>.gpg")
    refuses("an entry whose name is not NAME_RE refuses",
            lambda d: grant0(d)["recipients"][0].update(entries=["client/gzapi/lower.gpg"]), "client/<client>/<NAME>.gpg")
    refuses("an entry that climbs refuses", lambda d: grant0(d)["recipients"][0].update(entries=["client/../X.gpg"]),
            "client/<client>/<NAME>.gpg")
    refuses("an entry named twice refuses", lambda d: grant0(d)["recipients"][0].update(entries=[READ, READ]), "twice")
    refuses("an empty entry list refuses", lambda d: grant0(d)["recipients"][0].update(entries=[]), "entries")
    refuses("no recipient refuses", lambda d: grant0(d).update(recipients=[]), "recipients")
    refuses("a recipient role listed twice refuses",
            lambda d: grant0(d)["recipients"].append({"role": "edge-hosting", "entries": [MINTER.replace("TOKEN_MINTER", "A")]}),
            "twice")
    refuses("a repeat of granter, provider and project refuses",
            lambda d: d["grants"].append(copy.deepcopy(grant0(d))), "repeats")
    try:
        hp.parse(b'{"schema": 1, "grants": [], "grants": []}', REGISTRY, CLIENTS)
        check("a key written twice refuses the file", False, "read")
    except StoreError as e:
        check("a key written twice refuses the file", "twice" in str(e), e)
    try:
        hp.parse(b"{", REGISTRY, CLIENTS)
        check("a file that is not JSON refuses", False, "read")
    except StoreError as e:
        check("a file that is not JSON refuses", "not JSON" in str(e), e)
    try:
        hp.parse(json.dumps(BASE).encode(), {}, CLIENTS)
        check("a registry with no projects cannot judge the file", False, "read")
    except StoreError as e:
        check("a registry with no projects cannot judge the file", "cannot be judged" in str(e), e)

    with tempfile.TemporaryDirectory() as tmp:
        files = {"projects/registry.json": json.dumps(REGISTRY), "projects/clients.json": json.dumps(CLIENTS)}
        op = operator(tmp, "with", {**files, hp.POLICY_PATH: json.dumps(BASE)})
        loaded = hp.load(fabric=op)
        check("load reads the policy at the operator's main", loaded.present and loaded.grant("architect-cto", "edge", "gzapp"), loaded)

        ab = operator(tmp, "without", files)
        check("a main with no policy file is absent", not hp.load(fabric=ab).present)

        # The checkout holds a policy main does not: main is the operator's word.
        commit(ab, {hp.POLICY_PATH: json.dumps(BASE)}, "checkout only")
        check("a policy only in the checkout is not read", not hp.load(fabric=ab).present)

        git(op, "update-ref", "-d", "refs/remotes/origin/main")
        try:
            hp.load(fabric=op)
            check("a checkout with no origin/main is an error, not `absent`", False, "read")
        except StoreError as e:
            check("a checkout with no origin/main is an error, not `absent`", "origin/main" in str(e), e)

        nor = operator(tmp, "noreg", {hp.POLICY_PATH: json.dumps(BASE), "projects/clients.json": json.dumps(CLIENTS)})
        try:
            hp.load(fabric=nor)
            check("a main with a policy and no registry cannot judge it", False, "read")
        except StoreError as e:
            check("a main with a policy and no registry cannot judge it", "projects/registry.json" in str(e), e)

        bad = operator(tmp, "badjson", {hp.POLICY_PATH: json.dumps(BASE), "projects/clients.json": "{", "projects/registry.json": "{}"})
        try:
            hp.load(fabric=bad)
            check("a clients.json that is not JSON is an error", False, "read")
        except StoreError as e:
            check("a clients.json that is not JSON is an error", "not JSON" in str(e), e)

    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
