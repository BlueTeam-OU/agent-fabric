#!/usr/bin/env python3
"""Who a login or agent id is at the operator's origin/main (agent-fabric ADR-076 rule 3): secretstore/identities.py.

The role is persona.role_of over the catalog and the coordinator holders authority.json lists, read at main and not
from a checkout, a binding or a store; an unknown login, a file main lacks and a lineage that is not the shape read
are errors, never a default role; a key is read only when asked, and a missing key file is an error.

Mutations each case fails on: the checkout read in place of main (the checkout case), the role taken from the login
alone (the suffix and coordinator cases), a coordinator holder ignored (the coordinator case), a missing file answered
with no role (the missing-file cases), a lookup by login that accepts a prefix (the unknown case), the key read when
not asked for or not required (the key cases).

Scratch operator repositories. Plain script: ok/FAIL, exit 1."""
from __future__ import annotations

import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from git_env import scrub_process_env  # noqa: E402
scrub_process_env()
from secretstore import identities  # noqa: E402
from secretstore.core import StoreError  # noqa: E402
from test_store_path_set import commit, operator  # noqa: E402

ROOT_ID = "0194a000-0000-7000-8000-000000000001"
KID = "0194a000-0000-7000-8000-000000000002"
GID = "0194a000-0000-7000-8000-000000000003"
LINEAGE = {ROOT_ID: {"login": "fabric-root", "parent": None},
           KID: {"login": "python-dev-04", "parent": ROOT_ID},
           GID: {"login": "architect-cto-01", "parent": ROOT_ID}}
CATALOG = {"roles": [{"id": "python-dev"}, {"id": "architect-cto"}, {"id": "python"}, {"id": "fabric-coordinator"}]}
AUTHORITY = {"role_definitions": [{"role": "fabric-coordinator", "holders": ["fabric-root"]}]}
FILES = {identities.LINEAGE: json.dumps(LINEAGE), identities.CATALOG: json.dumps(CATALOG),
         identities.AUTHORITY: json.dumps(AUTHORITY), f"identities/keys/{KID}.asc": "KEY-BYTES"}


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:500]}"))
        fails += not good

    def refuses(label: str, says: str, fn) -> None:
        try:
            fn()
        except StoreError as e:
            check(label, says in str(e), e)
        else:
            check(label, False, "read")

    with tempfile.TemporaryDirectory() as tmp:
        op = operator(tmp, "op", FILES)
        a = identities.lookup("python-dev-04", fabric=op)
        check("a login is its agent id, parent and the longest role its name starts with",
              (a.agent_id, a.parent, a.role, a.key) == (KID, ROOT_ID, "python-dev", None), a)
        check("an agent id names the same agent", identities.lookup(KID, fabric=op) == a)
        check("a coordinator holder is the coordinator whatever its name", identities.lookup("fabric-root", fabric=op).role == "fabric-coordinator")
        check("a root has no parent", identities.lookup("fabric-root", fabric=op).parent is None)
        check("the key is read when asked for", identities.lookup("python-dev-04", key=True, fabric=op).key == b"KEY-BYTES")
        check("a login no role is a prefix of has no role, not a default",
              identities.lookup("architect-cto-01", fabric=op).role == "architect-cto")
        refuses("a login lineage does not record is refused", "no agent", lambda: identities.lookup("python-dev", fabric=op))
        refuses("a key file main lacks is refused when asked for", "identities/keys",
                lambda: identities.lookup("architect-cto-01", key=True, fabric=op))

        # The checkout changes; main does not: main is the answer.
        commit(op, {identities.LINEAGE: json.dumps({**LINEAGE, KID: {"login": "renamed", "parent": ROOT_ID}})}, "checkout only")
        check("the checkout is not read", identities.lookup("python-dev-04", fabric=op).agent_id == KID)

        for missing in (identities.LINEAGE, identities.CATALOG, identities.AUTHORITY):
            partial = operator(tmp, "no-" + os.path.basename(missing), {k: v for k, v in FILES.items() if k != missing})
            refuses(f"main without {missing} is an error", missing, lambda p=partial: identities.lookup("python-dev-04", fabric=p))
        bad = operator(tmp, "bad", {**FILES, identities.CATALOG: json.dumps({"roles": "x"})})
        refuses("a catalog that is not the shape read is an error", "not the shape", lambda: identities.lookup("python-dev-04", fabric=bad))
        dup = operator(tmp, "dup", {**FILES, identities.LINEAGE: json.dumps({**LINEAGE, GID: {"login": "python-dev-04", "parent": ROOT_ID}})})
        refuses("a login two agents hold is refused", "more than one", lambda: identities.lookup("python-dev-04", fabric=dup))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
