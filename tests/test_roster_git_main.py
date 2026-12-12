#!/usr/bin/env python3
"""The carrier's roster reads the committed keys (GitMainKeys) from a git object of the fabric's origin/main at the
path tools/fabric/roots.py names for them: operator/identities/keys/... since step B. A symlink shim at the old
path is no file to `git show`, which is why the path is asked for. Same fixtures as test_trust_main_show.py."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from gzcoord.carrier import roster as R  # noqa: E402
import roots  # noqa: E402
sys.path.insert(0, os.path.join(HERE, "tests"))
from instance_fixtures import login_home_at, split_fabric  # noqa: E402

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
            nested = repo(tmp, "nested", "operator/identities/keys", env)
            keys = R.GitMainKeys(nested)
            check("the lineage is read at operator/identities/keys/ on origin/main", keys.lineage().get(ID, {}).get("fingerprint") == FPR)
            check("...and so is an agent's public key", keys.public_key(ID) == KEY)
            check("...an agent with no key file has none", keys.public_key("0192aaaa-0000-7000-8000-00000000ffff") is None)
            # The carrier's callers hand it the operator's directory, a subdirectory of the repository.
            sub = R.GitMainKeys(os.path.join(nested, "operator"))
            check("a root that is the operator directory inside the repository reads the same keys", sub.public_key(ID) == KEY)

            # A repository that is no engine (no tools/fabric/roots.py) and keeps no operator/ is the operator
            # repository itself, as operator_root() names it after step D: its keys are at its root.
            flat = repo(tmp, "flat", "identities/keys", env)
            check("the operator repository itself (no engine, no operator/) is read at identities/keys/",
                  R.GitMainKeys(flat).lineage().get(ID, {}).get("fingerprint") == FPR)
            check("...and so is its key file", R.GitMainKeys(flat).public_key(ID) == KEY)

            shim = repo(tmp, "shim", "operator/identities/keys", env)
            os.symlink("operator/identities", os.path.join(shim, "identities"))
            g = ["git", "-C", shim, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
            for args in (["add", "-A"], ["commit", "-q", "-m", "shim"], ["update-ref", "refs/remotes/origin/main", "HEAD"]):
                subprocess.run(g + args, check=True, env=env, capture_output=True)
            old = subprocess.run(["git", "-C", shim, "show", "origin/main:identities/keys/lineage.json"], env=env, capture_output=True)
            check("control: through the shim at the old path git finds no key", old.returncode != 0, old.stdout)
            check("...and the roster, asking for the stored path, finds it", R.GitMainKeys(shim).public_key(ID) == KEY)

            os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(tmp, "elsewhere")
            try:
                R.GitMainKeys(flat).lineage()
                check("an operator outside the repository is a RosterError, not a guess", False)
            except R.RosterError as e:
                check("an operator outside the repository is a RosterError, not a guess", "not under" in str(e), e)
            finally:
                del os.environ["AGENT_FABRIC_OPERATOR"]

            # One pass: a roster of many rows reads the lineage and every key with a fixed number of git processes.
            many = repo(tmp, "many", "operator/identities/keys", env)
            ids = [f"0192bbbb-0000-7000-8000-{n:012d}" for n in range(12)]
            keydir = os.path.join(many, "operator", "identities", "keys")
            for n, i in enumerate(ids):
                with open(os.path.join(keydir, f"{i}.asc"), "wb") as f:
                    f.write(KEY + str(n).encode())
            os.makedirs(os.path.join(keydir, "dir.asc"))  # a tree, not a key file
            with open(os.path.join(keydir, "dir.asc", "x"), "w") as f:
                f.write("x")
            g = ["git", "-C", many, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
            for args in (["add", "-A"], ["commit", "-q", "-m", "more"], ["update-ref", "refs/remotes/origin/main", "HEAD"]):
                subprocess.run(g + args, check=True, env=env, capture_output=True)
            shim_dir = os.path.join(tmp, "git-count")
            os.makedirs(shim_dir)
            log = os.path.join(shim_dir, "calls")
            real_git = shutil.which("git")
            with open(os.path.join(shim_dir, "git"), "w") as f:
                f.write(f'#!/bin/sh\necho git >> "{log}"\nexec {real_git} "$@"\n')
            os.chmod(os.path.join(shim_dir, "git"), 0o755)
            open(log, "w").close()
            saved_path = os.environ["PATH"]
            os.environ["PATH"] = shim_dir + os.pathsep + saved_path
            try:
                bulk = R.GitMainKeys(many)
                got = [bulk.public_key(i) for i in ids] + [bulk.public_key(ids[0]), bulk.public_key(ID)]
                lineage_ok = bulk.lineage() == {ID: {"login": "kid", "fingerprint": FPR}}
                calls = len(open(log).read().split())
                subprocess.run(["git", "--version"], capture_output=True, check=True)
                control = len(open(log).read().split()) == calls + 1
                # The commit is fixed at the first question: main moving later changes nothing in this instance.
                subprocess.run(g + ["commit", "-q", "--allow-empty", "-m", "moved"], check=True, env=env, capture_output=True)
                os.remove(os.path.join(keydir, f"{ids[0]}.asc"))
                subprocess.run(g + ["add", "-A"], check=True, env=env, capture_output=True)
                subprocess.run(g + ["commit", "-q", "-m", "gone"], check=True, env=env, capture_output=True)
                subprocess.run(g + ["update-ref", "refs/remotes/origin/main", "HEAD"], check=True, env=env, capture_output=True)
                still = bulk.public_key(ids[0]) == KEY + b"0"
                fresh = R.GitMainKeys(many).public_key(ids[0])
            finally:
                os.environ["PATH"] = saved_path
            check("every key and the lineage of a 12-key main read right", got[:12] == [KEY + str(n).encode() for n in range(12)]
                  and got[12] == KEY + b"0" and got[13] == KEY and lineage_ok)
            # Five: origin/main, the toplevel, roots.operator_git's one probe of main's layout, ls-tree, cat-file.
            check("the whole directory costs five git processes, not three per file", calls == 5 and control, calls)
            check("a tree named like a key file reads as no key", R.GitMainKeys(many).public_key("dir") is None)
            check("one instance reads one commit; a fresh one reads the new main", still and fresh is None, (still, fresh))

            # After move-plan step D: the engine keeps no operator/, and the committed keys are the operator
            # repository's, at its root (roots.operator_git): the login's clone, or the checkout CI names.
            asc = {"identities/keys/lineage.json": json.dumps({ID: {"login": "kid", "fingerprint": FPR}}),
                   f"identities/keys/{ID}.asc": KEY}
            engine, home, clone = split_fabric(os.path.join(tmp, "split"), asc)
            with login_home_at(roots, home):
                try:
                    got = R.GitMainKeys(engine).public_key(ID)
                except R.RosterError as e:
                    got = e
                check("split: the engine without operator/ reads the keys from the login's operator clone", got == KEY, got)
            os.environ["AGENT_FABRIC_OPERATOR_GIT"] = clone
            try:
                with login_home_at(roots, os.path.join(tmp, "nowhere")):
                    check("split: ...and from the checkout AGENT_FABRIC_OPERATOR_GIT names",
                          R.GitMainKeys(engine).lineage().get(ID, {}).get("fingerprint") == FPR)
            finally:
                del os.environ["AGENT_FABRIC_OPERATOR_GIT"]
            with login_home_at(roots, os.path.join(tmp, "nowhere")):
                try:
                    R.GitMainKeys(engine).lineage()
                    check("split: a login with no operator clone is a RosterError naming it, never the engine's tree", False)
                except R.RosterError as e:
                    check("split: a login with no operator clone is a RosterError naming it, never the engine's tree",
                          "nowhere" in str(e), e)
                    check("split: ...naming the operator repository, not an engine that keeps no operator tree (j1447)",
                          "the operator repository" in str(e) and "keeps no operator tree" not in str(e), e)
            bad, bad_home, bad_clone = split_fabric(os.path.join(tmp, "split-bad"),
                                                    {"identities/keys/lineage.json": "not json"})
            with login_home_at(roots, bad_home):
                try:
                    R.GitMainKeys(bad).lineage()
                    check("split: a lineage that is not JSON names the operator repository's main, not origin/main of "
                          "the fabric", False)
                except R.RosterError as e:
                    check("split: a lineage that is not JSON names the operator repository's main, not origin/main of "
                          "the fabric", f"at origin/main in the operator repository {bad_clone}" in str(e), e)

            # The production entry (#870 F3): carrier/main.py hands GitMainKeys paths.operator_root(), which after
            # step D is <engine>/operator and does not exist. The engine is AGENT_FABRIC_ROOT, as a session's.
            os.environ["AGENT_FABRIC_ROOT"] = engine
            try:
                with login_home_at(roots, home):
                    try:
                        got = R.GitMainKeys(roots.operator_root()).public_key(ID)
                    except R.RosterError as e:
                        got = e
                    check("split, production entry: GitMainKeys(operator_root()) reads the login's operator clone",
                          got == KEY, got)
                os.environ["AGENT_FABRIC_OPERATOR_GIT"] = clone
                with login_home_at(roots, os.path.join(tmp, "nowhere")):
                    try:
                        got = R.GitMainKeys(roots.operator_root()).lineage().get(ID, {}).get("fingerprint")
                    except R.RosterError as e:
                        got = e
                    check("split, production entry: …and the checkout AGENT_FABRIC_OPERATOR_GIT names", got == FPR, got)
                # An exported operator that does not exist is said, never answered by the login's clone, which
                # holds the keys here.
                os.environ.pop("AGENT_FABRIC_OPERATOR_GIT")
                os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(tmp, "missing-operator")
                with login_home_at(roots, home):
                    try:
                        got = R.GitMainKeys(roots.operator_root()).public_key(ID)
                    except R.RosterError as e:
                        got = e
                    check("split, production entry: an exported operator that does not exist is an error, not the clone",
                          isinstance(got, R.RosterError) and "missing-operator" in str(got), got)
                # An engine root that names a directory not there is no engine after step D: said, never the
                # login's clone, which holds the keys here (j1447).
                os.environ.pop("AGENT_FABRIC_OPERATOR")
                os.environ["AGENT_FABRIC_ROOT"] = os.path.join(tmp, "gone")
                with login_home_at(roots, home):
                    try:
                        got = R.GitMainKeys(roots.operator_root()).public_key(ID)
                    except R.RosterError as e:
                        got = e
                    check("split, production entry: AGENT_FABRIC_ROOT naming a missing directory is an error, not the clone",
                          isinstance(got, R.RosterError) and "gone" in str(got), got)
            finally:
                for k in ("AGENT_FABRIC_OPERATOR_GIT", "AGENT_FABRIC_OPERATOR"):
                    os.environ.pop(k, None)
                del os.environ["AGENT_FABRIC_ROOT"]

            plain = os.path.join(tmp, "plain")
            os.makedirs(plain)
            try:
                R.GitMainKeys(plain).lineage()
                check("a directory that is no git working tree is a RosterError", False)
            except R.RosterError as e:
                check("a directory that is no git working tree is a RosterError", True, e)
    finally:
        os.environ.update(saved)
    print(f"\n{'FAILED' if fails else 'passed'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
