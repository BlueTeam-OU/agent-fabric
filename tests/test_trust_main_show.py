#!/usr/bin/env python3
"""trust.writers() reads the writers' keys from a git object of the fabric's
origin/main, at the path tools/fabric/roots.py names for it (move-plan §2
item 5): operator/identities/keys/… since step B, the operator's tree being a
directory of the repository. A symlink shim at the
old path would not serve `git show`, which is why the path is asked for."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from secretstore import trust  # noqa: E402
from secretstore.core import StoreError  # noqa: E402
import roots  # noqa: E402
sys.path.insert(0, os.path.join(HERE, "tests"))
from instance_fixtures import git_commit, login_home_at, nested_fabric, split_fabric  # noqa: E402

ID, FPR, KEY = "0192aaaa-0000-7000-8000-000000000001", "A" * 40, b"-----BEGIN PGP PUBLIC KEY BLOCK-----\nkey\n"


def repo(tmp: str, name: str, keys_at: str, env: dict) -> str:
    path = os.path.join(tmp, name)
    keys = os.path.join(path, keys_at)
    os.makedirs(keys)
    with open(os.path.join(keys, "lineage.json"), "w") as f:
        json.dump({ID: {"login": "kid", "fingerprint": FPR}}, f)
    with open(os.path.join(keys, f"{ID}.asc"), "wb") as f:
        f.write(KEY)
    g = ["git", "-C", path, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "k"],
                 ["update-ref", "refs/remotes/origin/main", "HEAD"]):
        subprocess.run(g + args, check=True, env=env, capture_output=True)
    return path


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "AGENT_FABRIC_"))}
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
    saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("AGENT_FABRIC_")}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            # Step B: with no operator exported, the operator is the repository's operator/, so that is where main holds the keys.
            nested = repo(tmp, "nested", "operator/identities/keys", env)
            check("by default (no operator exported) the key is read at operator/identities/keys/",
                  trust.writers(ID, nested) == {FPR: KEY})
            # A repository that is no engine (no tools/fabric/roots.py) and keeps no operator/ is the operator
            # repository itself, as operator_root() names it after step D: its keys are at its root. Keys left at
            # an ENGINE's top level are not read (the split-stale case below), unless its main keeps the pre-move
            # layout (a top-level policies/authority.json), which split-stale does not.
            flat = repo(tmp, "flat", "identities/keys", env)
            check("the operator repository itself (no engine, no operator/) is read at identities/keys/",
                  trust.writers(ID, flat) == {FPR: KEY})

            link = os.path.join(tmp, "nested-link")
            os.symlink(nested, link)
            os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(nested, "operator")
            try:
                check("with the operator a directory of the repository, operator/identities/keys/ is read",
                      trust.writers(ID, nested) == {FPR: KEY})
                check("…and by default (no fabric handed in), with the operator exported as that directory",
                      trust.writers(ID) == {FPR: KEY})
                os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(link, "operator")
                check("…and with the operator exported through a link to the repository",
                      trust.writers(ID) == {FPR: KEY})
                os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(nested, "operator")
            finally:
                del os.environ["AGENT_FABRIC_OPERATOR"]

            # The reason the path is asked for: a link at the old path is no file to git.
            shim = repo(tmp, "shim", "operator/identities/keys", env)
            os.symlink("operator/identities", os.path.join(shim, "identities"))
            g = ["git", "-C", shim, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
            for args in (["add", "-A"], ["commit", "-q", "-m", "shim"], ["update-ref", "refs/remotes/origin/main", "HEAD"]):
                subprocess.run(g + args, check=True, env=env, capture_output=True)
            old = subprocess.run(["git", "-C", shim, "show", "origin/main:identities/keys/lineage.json"], env=env, capture_output=True)
            check("control: through the shim at the old path git finds no key", old.returncode != 0, old.stdout)
            check("…and through the operator path, the default, it is found", trust.writers(ID, shim) == {FPR: KEY})
            os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(shim, "operator")
            try:
                check("…and through the operator path exported it is", trust.writers(ID, shim) == {FPR: KEY})
            finally:
                del os.environ["AGENT_FABRIC_OPERATOR"]

            # After move-plan step D: the engine keeps no operator/, and the keys are the operator repository's,
            # at its root, read from the login's clone or the checkout CI names (roots.operator_git).
            asc = {"identities/keys/lineage.json": json.dumps({ID: {"login": "kid", "fingerprint": FPR}}),
                   f"identities/keys/{ID}.asc": KEY}
            engine, home, clone = split_fabric(os.path.join(tmp, "split"), asc)
            with login_home_at(roots, home):
                try:
                    got = trust.writers(ID, engine)
                except StoreError as e:
                    got = e
                check("split: the engine without operator/ reads the writers from the login's operator clone",
                      got == {FPR: KEY}, got)
            os.environ["AGENT_FABRIC_OPERATOR_GIT"] = clone
            try:
                with login_home_at(roots, os.path.join(tmp, "nowhere")):
                    check("split: …and from the checkout AGENT_FABRIC_OPERATOR_GIT names",
                          trust.writers(ID, engine) == {FPR: KEY})
            finally:
                del os.environ["AGENT_FABRIC_OPERATOR_GIT"]
            with login_home_at(roots, os.path.join(tmp, "nowhere")):
                try:
                    trust.writers(ID, engine)
                    check("split: a login with no operator clone is said, never read from the engine", False)
                except StoreError as e:
                    check("split: a login with no operator clone is said, never read from the engine",
                          "operator repository" in str(e) and "nowhere" in str(e), e)
                    check("split: ...naming the operator repository, not an engine that keeps no operator tree (j1447)",
                          "keeps no operator tree" not in str(e), e)
            # The remedy on the foreign path names the operator repository, never "fetch the fabric" (#870 F3).
            with login_home_at(roots, home):
                try:
                    trust.writers("0192aaaa-0000-7000-8000-000000000002", engine)
                    check("split: an agent not yet on the operator's main names that repository to fetch", False)
                except StoreError as e:
                    check("split: an agent not yet on the operator's main names that repository to fetch",
                          f"fetch the operator repository {clone}" in str(e) and "fetch the fabric" not in str(e), e)
                    check("split: ...and says the operator repository's main, never the fabric's (j1447)",
                          f"not yet on the operator repository's origin/main ({clone})" in str(e)
                          and "the fabric's main" not in str(e), e)
                # A root agent: no parent, which parent_writer says against the operator repository's main.
                try:
                    trust.parent_writer(ID, engine)
                    check("split: no parent is said at the operator repository's main", False)
                except StoreError as e:
                    check("split: no parent is said at the operator repository's main",
                          f"no parent in lineage.json at origin/main in the operator repository {clone}" in str(e), e)
                og = roots.operator_git(engine, "origin/main", {}, home=home)
                check("split: a key outside the writers names the operator repository's main and its remedy",
                      trust._unknown_key(og) == f"signed by a key that is no writer of this store on the operator "
                      f"repository's origin/main ({clone}) (a new or rotated key not yet merged: fetch the operator "
                      f"repository {clone})", trust._unknown_key(og))
            nested = nested_fabric(os.path.join(tmp, "nested-parent"), asc)
            try:
                trust.parent_writer(ID, nested)
                check("before step D no parent is said as it was", False)
            except StoreError as e:
                check("before step D no parent is said as it was",
                      str(e) == f"agent {ID} has no parent in lineage.json at origin/main: nobody may install its addenda", e)
            check("before step D the unknown-key reason is as it was",
                  trust._UNKNOWN_KEY == "signed by a key that is no writer of this store on the fabric's main "
                  "(a new or rotated key not yet merged: fetch the fabric)", trust._UNKNOWN_KEY)
            bad, bad_home, bad_clone = split_fabric(os.path.join(tmp, "split-bad"),
                                                    {"identities/keys/lineage.json": "not json"})
            with login_home_at(roots, bad_home):
                for label, call in (("writers", lambda: trust.writers(ID, bad)), ("on_main", lambda: trust.on_main(ID, bad))):
                    try:
                        call()
                        check(f"split: {label}: a lineage that is not JSON names the operator repository's main", False)
                    except StoreError as e:
                        check(f"split: {label}: a lineage that is not JSON names the operator repository's main",
                              f"at origin/main in the operator repository {bad_clone} is not JSON" in str(e), e)
            # The engine's own tree never stands in: keys committed at the engine's old place are not read.
            stale = os.path.join(tmp, "split-stale")
            git_commit(stale, {"tools/fabric/roots.py": "", **asc})
            with login_home_at(roots, os.path.join(tmp, "nowhere")):
                try:
                    trust.writers(ID, stale)
                    check("split: keys left at the engine's top level are not the operator's", False)
                except StoreError as e:
                    check("split: keys left at the engine's top level are not the operator's", "nowhere" in str(e), e)

            # The production entry (#870 F3): no fabric handed in, so the root is roots.operator_root(), which
            # after step D is <engine>/operator and does not exist. The engine is AGENT_FABRIC_ROOT, as a session's.
            os.environ["AGENT_FABRIC_ROOT"] = engine
            try:
                with login_home_at(roots, home):
                    try:
                        got = trust.writers(ID)
                    except StoreError as e:
                        got = e
                    check("split, production entry: writers(id) reads the login's operator clone", got == {FPR: KEY}, got)
                    other = "0192aaaa-0000-7000-8000-000000000002"
                    try:
                        trust.writers(other)
                        check("split, production entry: an agent not yet on main names the operator repository", False)
                    except StoreError as e:
                        check("split, production entry: an agent not yet on main names the operator repository",
                              f"fetch the operator repository {clone}" in str(e) and "fetch the fabric" not in str(e), e)
                os.environ["AGENT_FABRIC_OPERATOR_GIT"] = clone
                with login_home_at(roots, os.path.join(tmp, "nowhere")):
                    try:
                        got = trust.writers(ID)
                    except StoreError as e:
                        got = e
                    check("split, production entry: …and the checkout AGENT_FABRIC_OPERATOR_GIT names", got == {FPR: KEY}, got)
                # An exported operator that does not exist is said, never answered by the login's clone, which
                # holds the keys here.
                os.environ.pop("AGENT_FABRIC_OPERATOR_GIT")
                os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(tmp, "missing-operator")
                with login_home_at(roots, home):
                    try:
                        got = trust.writers(ID)
                    except StoreError as e:
                        got = e
                    check("split, production entry: an exported operator that does not exist is an error, not the clone",
                          isinstance(got, StoreError) and "missing-operator" in str(got), got)
                # An engine root that names a directory not there is no engine after step D: said, never the
                # login's clone, which holds the keys here (j1447).
                os.environ.pop("AGENT_FABRIC_OPERATOR")
                os.environ["AGENT_FABRIC_ROOT"] = os.path.join(tmp, "gone")
                with login_home_at(roots, home):
                    try:
                        got = trust.writers(ID)
                    except StoreError as e:
                        got = e
                    check("split, production entry: AGENT_FABRIC_ROOT naming a missing directory is an error, not the clone",
                          isinstance(got, StoreError) and "gone" in str(got), got)
            finally:
                for k in ("AGENT_FABRIC_OPERATOR_GIT", "AGENT_FABRIC_OPERATOR"):
                    os.environ.pop(k, None)
                del os.environ["AGENT_FABRIC_ROOT"]

            os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(tmp, "elsewhere")
            try:
                trust.writers(ID, flat)
                check("an operator outside the repository is refused, not guessed", False)
            except StoreError as e:
                check("an operator outside the repository is refused, not guessed", "not under" in str(e), e)
            finally:
                del os.environ["AGENT_FABRIC_OPERATOR"]
    finally:
        os.environ.update(saved)
    print(f"\n{'FAILED' if fails else 'passed'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
