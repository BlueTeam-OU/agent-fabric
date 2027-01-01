#!/usr/bin/env python3
"""The store's path set, the security boundary of agent-fabric ADR-076 (§5 rule 2) and ADR-038 rule 10: what
trust._tree_reason lets into a verified store beyond the layout it always held.

Admitted: client/<client>/<NAME>.gpg and outbox/<uuid>/client/<client>/<NAME>.gpg for a client projects/clients.json
lists at the operator's main, grants/<uuid>.json, and relays/<uuid>/<uuid>.json only in the store of an agent
lineage.json records as a parent. Everything else stays refused, the whole tree with it, as before.

Against a scratch operator repository whose origin/main stands for the operator's main, and scratch stores; no gpg,
no signature (the path judgment is the tree's, not the commits'). Plain script: ok/FAIL, exit 1."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from git_env import scrub_process_env  # noqa: E402
scrub_process_env()
from secretstore import trust  # noqa: E402
from secretstore.core import StoreError  # noqa: E402
from secretstore.reserved import reserved  # noqa: E402

PARENT = "0194a000-0000-7000-8000-000000000001"
KID = "0194a000-0000-7000-8000-000000000002"
H1, H2 = "0194b000-0000-7000-8000-00000000000a", "0194b000-0000-7000-8000-00000000000b"
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(repo: str, *a: str) -> str:
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                          env=GIT_ENV, check=True, capture_output=True).stdout.decode().strip()


def commit(repo: str, files: dict[str, str | None], msg: str = "c", executable: bool = False) -> str:
    for rel, content in files.items():
        path = os.path.join(repo, rel)
        if content is None:
            git(repo, "rm", "-q", "--", rel)
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if content.startswith("->"):
            os.symlink(content[2:], path)
        else:
            with open(path, "w") as fh:
                fh.write(content)
        git(repo, "add", "--", rel)
        if executable:
            git(repo, "update-index", "--chmod=+x", "--", rel)
    git(repo, "commit", "-q", "--allow-empty", "-m", msg)
    return git(repo, "rev-parse", "HEAD")


def operator(tmp: str, name: str, files: dict[str, str]) -> str:
    """A repository with no engine in it: the operator repository itself, as trust.writers reads it, its main
    standing at origin/main."""
    path = os.path.join(tmp, name)
    os.makedirs(path)
    git(path, "init", "-q", "-b", "main")
    commit(path, files, "operator")
    git(path, "update-ref", "refs/remotes/origin/main", "HEAD")
    return path


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:500]}"))
        fails += not good

    lineage = json.dumps({PARENT: {"login": "root"}, KID: {"login": "kid", "parent": PARENT}})
    clients = json.dumps({"version": 1, "clients": {"acme": {}, "other": {}}})

    with tempfile.TemporaryDirectory(prefix="store-path-set.") as tmp:
        fabric = operator(tmp, "operator", {"identities/keys/lineage.json": lineage, "projects/clients.json": clients})
        bare = operator(tmp, "bare", {"identities/keys/lineage.json": lineage})   # no clients.json
        nolin = operator(tmp, "nolin", {"projects/clients.json": clients})         # no lineage.json

        def store(name: str) -> tuple[str, str]:
            path = os.path.join(tmp, name)
            os.makedirs(path)
            git(path, "init", "-q", "-b", "main")
            return path, commit(path, {".gpg-id": "F\n", ".agent-id": f"{KID}\n", "env/OK.gpg": "x"}, "base")

        def reason(files: dict[str, str | None], agent: str | None = KID, fab: str | None = None, **kw) -> str | None:
            """_tree_reason of a store that took `files` after its base; the store's own commit each time."""
            repo, base = store(f"s{reason.n}")
            reason.n += 1
            tip = commit(repo, files, **kw)
            return trust._tree_reason(repo, base, tip, agent_id=agent, fabric=fab or fabric)
        reason.n = 0

        def refused_by_facts(files: dict[str, str | None], agent: str | None = KID, fab: str | None = None) -> str:
            try:
                reason(files, agent, fab)
            except StoreError as e:
                return str(e)
            return ""

        ok_client = f"client/acme/NAME.gpg"
        ok_outbox = f"outbox/{H1}/client/acme/NAME.gpg"
        ok_grant = f"grants/{H1}.json"
        ok_relay = f"relays/{KID}/{H1}.json"

        print("path set: what is admitted")
        for label, path in (("a client entry of a listed client", ok_client), ("a sealed outbox entry", ok_outbox),
                            ("a grant record", ok_grant)):
            check(f"{label} is admitted in a child's store", reason({path: "x"}) is None, reason({path: "x"}))
        check("…the two beside each other, as one handoff writes them",
              reason({ok_outbox: "x", ok_grant: "{}"}) is None)
        check("a relay record is admitted in the store of an agent lineage.json records as a parent",
              reason({ok_relay: "{}"}, agent=PARENT) is None, reason({ok_relay: "{}"}, agent=PARENT))

        print("path set: what is refused, the whole tree with it")
        why = reason({ok_relay: "{}"}, agent=KID) or ""
        check("a relay record in a store whose agent is no parent: refused, naming the path and the parent rule",
              ok_relay in why and "no parent" in why, why)
        why = reason({ok_relay: "{}", ok_client: "x"}, agent=KID) or ""
        check("…and a good path beside it does not carry it", "no parent" in why, why)
        for label, path in (
                ("an outbox entry of the env/ form", f"outbox/{H1}/env/NAME.gpg"),
                ("an outbox entry with no form", f"outbox/{H1}/NAME.gpg"),
                ("an outbox entry of a client that is none", f"outbox/{H1}/client/nobody/NAME.gpg"),
                ("a client entry of a client that is none", "client/nobody/NAME.gpg"),
                ("a client entry of an upper-case client", "client/ACME/NAME.gpg"),
                ("a client entry with a lower-case name", "client/acme/name.gpg"),
                ("a client entry with another suffix", "client/acme/NAME.gpg.bak"),
                ("a client entry one level too deep", "client/acme/x/NAME.gpg"),
                ("a client entry with no client", "client/NAME.gpg"),
                ("an outbox path with an id that is no UUIDv7", "outbox/not-a-uuid/client/acme/NAME.gpg"),
                ("an outbox path with a UUID of version 4", f"outbox/{H1.replace('-7000', '-4000')}/client/acme/NAME.gpg"),
                ("a grant record with another suffix", f"grants/{H1}.txt"),
                ("a grant record one level too deep", f"grants/{H1}/x.json"),
                ("a grants path with no id", "grants/x.json"),
                ("a relay record with a sender that is no id", f"relays/kid/{H1}.json"),
                ("a relay record with no sender directory", f"relays/{H1}.json"),
                ("a path beside the layout", "stray.txt"),
                ("an env/ entry with a lower-case name", "env/lower.gpg"),
                ("an env/ entry one level too deep", "env/A/B.gpg"),
                ("a clients/ directory (the plural is the synced file's, never the store's)", "clients/acme.env")):
            agent = PARENT if path.startswith("relays/") else KID
            why = reason({path: "x"}, agent=agent) or ""
            said = "no key of projects/clients.json" if "nobody" in path else "no path of a store"
            check(f"{label}: refused", f"{path!r}" in why and said in why, (path, why))

        print("path set: the modes and the old layout stand")
        why = reason({ok_client: "x"}, executable=True) or ""
        check("an executable client entry: refused as a mode", "mode 100755" in why, why)
        why = reason({ok_grant: "->/etc/passwd"}) or ""
        check("a link where a grant record should be: refused as a mode", "mode 120000" in why, why)
        check("control: the layout a store always held is admitted",
              reason({"env/A.gpg": "x", f"state/{'a' * 8}-{'b' * 4}-{'c' * 4}-{'d' * 4}-{'e' * 12}.meta": "x",
                      "settings/a/b.json": "{}"}) is None)

        print("path set: deletions are judged by the path alone")
        repo, base = store("del")
        held = commit(repo, {"client/gone/NAME.gpg": "x"}, "held before the client left the list")
        gone = commit(repo, {"client/gone/NAME.gpg": None}, "removed")
        check("control: the same entry added, while its client is no listed one, is refused",
              trust._tree_reason(repo, base, held, agent_id=KID, fabric=fabric) is not None)
        check("removing an entry of a client no longer listed is admitted: it must stay removable",
              trust._tree_reason(repo, held, gone, agent_id=KID, fabric=fabric) is None,
              trust._tree_reason(repo, held, gone, agent_id=KID, fabric=fabric))
        relay_gone = commit(repo, {ok_relay: "{}"}, "a relay record where no parent's store holds one, taken before")
        removed = commit(repo, {ok_relay: None}, "removed")
        check("…and so is removing a relay record from a store that is no parent's",
              trust._tree_reason(repo, relay_gone, removed, agent_id=KID, fabric=fabric) is None)

        print("path set: what cannot be known is said, never a refusal of the path")
        why = refused_by_facts({ok_client: "x"}, fab=bare)
        check("a client path with no projects/clients.json at the operator's main: StoreError naming it, nothing applied",
              "projects/clients.json" in why and "nothing applied" in why, why)
        why = refused_by_facts({ok_relay: "{}"}, agent=PARENT, fab=nolin)
        check("a relay path with no lineage.json: StoreError naming it", "lineage.json" in why, why)
        repo, base = store("noid")
        os.remove(os.path.join(repo, ".agent-id"))
        git(repo, "rm", "-q", "--cached", ".agent-id")
        git(repo, "commit", "-q", "-m", "no id")
        tip = commit(repo, {ok_relay: "{}"})
        try:
            trust._tree_reason(repo, base, tip, fabric=fabric)
            why = ""
        except StoreError as e:
            why = str(e)
        check("a relay path in a store that names no agent: StoreError, not a guess", "names no agent" in why, why)
        check("a store of the old layout reads neither file: a fabric that has neither still judges it",
              reason({"env/B.gpg": "x"}, fab=os.path.join(tmp, "no-such-fabric")) is None)
        repo, base = store("mixed")
        bad = commit(repo, {ok_client: "x", "stray.txt": "x"})
        try:
            trust.require_tree(repo, bad, agent_id=KID, fabric=bare)
            why = ""
        except StoreError as e:
            why = str(e)
        check("a good client path before a path outside the set, its fact unreadable: the outside path is the refusal, recorded",
              "stray.txt" in why and "no path of a store" in why and (trust.refusal(repo) or {}).get("commit") == bad, why)
        repo, base = store("mixed2")
        bad = commit(repo, {ok_client: "x", ok_relay: "{}"})
        try:
            trust.require_tree(repo, bad, agent_id=KID, fabric=bare)
            why = ""
        except StoreError as e:
            why = str(e)
        check("a relay path in a store that is no parent's, beside a client path whose fact cannot be read: the relay "
              "refusal is the answer, recorded",
              "no parent" in why and (trust.refusal(repo) or {}).get("commit") == bad, why)
        check("the agent id is the store's own .agent-id when none is handed in",
              reason({ok_relay: "{}"}, agent=None) is not None)

        check("reserved() names the four tree prefixes, for a judge of a path",
              all(reserved(p) for p in (ok_client, ok_outbox, ok_grant, ok_relay)))

        print("path set: a store refuses the whole tree, records it, and applies nothing")
        repo, base = store("req")
        bad = commit(repo, {ok_client: "x", "client/nobody/NAME.gpg": "x"})
        try:
            trust.require_tree(repo, bad, agent_id=KID, fabric=fabric)
            why = ""
        except StoreError as e:
            why = str(e)
        check("require_tree: refused, naming the path, nothing applied",
              "client/nobody/NAME.gpg" in why and "nothing applied" in why, why)
        check("…and recorded as a refusal (ADR-042 rule 5), under the full commit id",
              (trust.refusal(repo) or {}).get("commit") == bad, trust.refusal(repo))

    print(f"\n{'FAILED' if fails else 'all passed'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
