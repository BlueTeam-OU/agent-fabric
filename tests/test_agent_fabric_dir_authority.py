#!/usr/bin/env python3
"""Tests for tools/fabric/guards/agent_fabric_dir_authority.py's internals;
the behaviour is tests/test_policy_dir_authority_entry.py's, run
against the shim (ADR-040 §5 rule 5)."""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from guards import agent_fabric_dir_authority as da  # noqa: E402
from guards import common  # noqa: E402
from guards import contributors  # noqa: E402
from guards.contributors import authority_git_path as authority_path  # noqa: E402
import roots  # noqa: E402
from instance_fixtures import login_home_at, own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()

# Nothing of the runner's or the session's own: CI sets GITHUB_HEAD_REF and
# GITHUB_BASE_REF on a pull request, a launched session sets
# AGENT_FABRIC_ROOT, and a suite run from inside a git hook inherits
# GIT_DIR, GIT_INDEX_FILE and GIT_WORK_TREE, which would point the guard's
# git at the outer repository; inherited, any of them decides a case for
# its own reasons.
CLEAN = {k: v for k, v in os.environ.items()
         if not k.startswith(("GITHUB_", "AGENT_FABRIC_"))
         and k not in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")}
# The guards' git calls take the process's own environment, not a dict
# this test hands them: the repository-pointing ones leave it too.
for _k in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY"):
    os.environ.pop(_k, None)
GIT_ENV = {**CLEAN, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}


def sh(cwd: str, *args: str, env: dict[str, str] | None = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, env=env or GIT_ENV, check=True, capture_output=True,
                          text=True, timeout=60).stdout


def trailers(message: str) -> str:
    return subprocess.run(["git", "interpret-trailers", "--parse"], input=message, env=GIT_ENV, text=True,
                          capture_output=True, timeout=60).stdout


def main() -> int:
    fails = 0

    def check(label: str, good: bool) -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        fails += not good

    print("the locale pattern is the hooks' pattern")
    with open(os.path.join(HERE, "tools", "fabric", "guards", "commit_hooks.py")) as f:
        hook = f.read()
    check("the hook's regex is in the module, verbatim", da.LOCALE_PATH.pattern in hook)

    print("locale_carve_out_role")
    L = "identities/roles/language-culture/locale/ge/"
    check("one locale", da.locale_carve_out_role([L + "a.md", L + "b.md"]) == ("language-culture", "ge"))
    check("no path", da.locale_carve_out_role([]) is None)
    check("a role's locale at the operator's tree", da.locale_carve_out_role(["operator/" + L + "a.md"]) == ("language-culture", "ge"))
    check("the shared prompt pieces did not move", da.locale_carve_out_role(["operator/identities/prompt/locale/ge/a.md"]) is None)
    check("two suffixes", da.locale_carve_out_role([L + "a.md", L.replace("/ge/", "/ru/") + "a.md"]) is None)
    check("two roles", da.locale_carve_out_role([L + "a.md", "identities/roles/x/locale/ge/a.md"]) is None)
    check("deeper than the locale directory", da.locale_carve_out_role([L + "d/a.md"]) is None)
    check("one foreign path spoils it", da.locale_carve_out_role([L + "a.md", "README.md"]) is None)
    check("a prefix of the path does not match", da.locale_carve_out_role(["x/" + L + "a.md"]) is None)
    P = "identities/prompt/locale/ge/"
    check("the shared prompt pieces' translations are language-culture's",
          da.locale_carve_out_role([P + "team.md"]) == ("language-culture", "ge"))
    check("…together with its own locale of the same suffix", da.locale_carve_out_role([P + "team.md", L + "a.md"])
          == ("language-culture", "ge"))
    check("…but not with another role's locale", da.locale_carve_out_role([P + "team.md", "identities/roles/x/locale/ge/a.md"]) is None)
    check("…nor another suffix", da.locale_carve_out_role([P + "team.md", P.replace("/ge/", "/ru/") + "team.md"]) is None)
    check("…nor the English pieces themselves", da.locale_carve_out_role(["identities/prompt/team.md"]) is None)

    print("declared_role reads the trailer as awk -F': *' did")
    def role(msg: str) -> str:
        return da.declared_role(msg, trailers(msg))
    check("the trailer", role("s\n\nFabric-Role: fabric-coordinator\n") == "fabric-coordinator")
    check("any case", role("s\n\nfabric-ROLE: r\n") == "r")
    check("no space after the colon", role("s\n\nFabric-Role:r\n") == "r")
    check("the last one wins", role("s\n\nFabric-Role: a\nFabric-Role: b\n") == "b")
    check("none", role("s\n\nbody\n") == "")
    check("a value with a colon stops at it", role("s\n\nFabric-Role: a:b\n") == "a")
    check("a trailing space is part of the value", da.declared_role("", "Fabric-Role: r \n") == "r ")
    check("another key is not the role", role("s\n\nNot-Fabric-Role: r\n") == "")
    check("a role in the body is not a trailer", role("s\n\nFabric-Role: r\n\nmore\n") == "")

    print("owner_role_of")
    tmp = tempfile.mkdtemp(prefix="dir-authority-")
    try:
        top = os.path.join(tmp, "proj")
        sib = os.path.join(tmp, "agent-fabric")
        os.makedirs(roots.policies_dir(environ={}, root=os.path.join(top, "operator")))
        os.makedirs(roots.policies_dir(environ={}, root=os.path.join(sib, "operator")))
        op = lambda d: {"AGENT_FABRIC_OPERATOR": os.path.join(d, "operator")}
        check("the default", da.owner_role_of(top, op(top), "main") == "fabric-coordinator")
        with open(roots.policy("authority.json", environ={}, root=os.path.join(sib, "operator")), "w") as f:
            json.dump({"role_definitions": {"role": "sibling"}}, f)
        check("an exported operator's file", da.owner_role_of(top, op(sib), "main") == "sibling")
        elsewhere = os.path.join(tmp, "elsewhere")
        os.makedirs(roots.policies_dir(environ={}, root=os.path.join(elsewhere, "operator")))
        with open(roots.policy("authority.json", environ={}, root=os.path.join(elsewhere, "operator")), "w") as f:
            json.dump({"role_definitions": {"role": "named"}}, f)
        # Unexported, with the login's home holding no clone: the sibling's operator/ and AGENT_FABRIC_ROOT's both name
        # a role, and neither is the operator since move-plan step D, so the owner is the default.
        no_clone = os.path.join(tmp, "home-without-a-clone")
        os.makedirs(no_clone)
        with login_home_at(roots, no_clone):
            o = io.StringIO()
            with redirect_stdout(o):
                owner = da.owner_role_of(top, {}, "main")
            check("a sibling checkout's operator/ beside the project is not looked in", owner == common.DEFAULT_ROLE)
            # Mutation: the isdir branch in owner_role_of removed; the default is then taken without a word.
            check("no clone: the default owner is said, the clone named (j1489)",
                  f"no operator clone at {roots.operator_clone(no_clone)} (ADR-045)" in o.getvalue())
            o = io.StringIO()
            os.makedirs(roots.operator_clone(no_clone))
            with redirect_stdout(o):
                da.owner_role_of(top, {}, "main")
            os.rmdir(roots.operator_clone(no_clone))
            check("the control: a clone without the file keeps the default unsaid", o.getvalue() == "")
            check("$AGENT_FABRIC_ROOT naming a tree whose operator/ names a role does not select it",
                  da.owner_role_of(top, {"AGENT_FABRIC_ROOT": elsewhere}, "main") == common.DEFAULT_ROLE)

        print("in agent-fabric itself the owner is the base's, never the branch's")
        fab = os.path.join(tmp, "fab")
        fab_authority = authority_path(fab, {})   # unexported: operator/policies/authority.json
        os.makedirs(os.path.dirname(os.path.join(fab, fab_authority)))
        sh(fab, "init", "-q", "-b", "main")
        sh(fab, "commit", "-q", "--allow-empty", "-m", "before the file")
        sh(fab, "tag", "before")
        with open(os.path.join(fab, fab_authority), "w") as f:
            json.dump({"role_definitions": {"role": "base-owner"}}, f)
        sh(fab, "add", "-A")
        sh(fab, "commit", "-q", "-m", "base")
        sh(fab, "checkout", "-q", "-b", "h/intruder/feat/x")
        with open(os.path.join(fab, fab_authority), "w") as f:
            json.dump({"role_definitions": {"role": "intruder"}}, f)
        sh(fab, "commit", "-qam", "name myself the owner")
        check("the branch's edit names nobody", da.owner_role_of(fab, {}, "main") == "base-owner")
        check("a base without the file: the default", da.owner_role_of(fab, {}, "before") == "fabric-coordinator")

        print("a branch that deletes the file keeps agent-fabric's scope (review of #72)")
        sh(fab, "rm", "-q", fab_authority)
        with open(os.path.join(fab, "other.txt"), "w") as f:
            f.write("x\n")
        sh(fab, "add", "-A")
        sh(fab, "commit", "-qm", "delete the file, then change something else with no trailer")
        check("still agent-fabric itself", da.is_fabric_itself(fab, "main"))
        scope, commits = da.commits_to_examine(fab, "main")
        check("every commit is examined", scope == "agent-fabric itself" and len(commits) == 2)
        check("a base and a tree without the file: a managed project", not da.is_fabric_itself(fab, "before"))

        print("an operator nested in the repository is read at its prefix (move-plan §2 precondition 5)")
        nest = os.path.join(tmp, "nest")
        os.makedirs(os.path.join(nest, "operator", "policies"))
        sh(nest, "init", "-q", "-b", "main")
        with open(os.path.join(nest, "operator", "policies", "authority.json"), "w") as f:
            json.dump({"role_definitions": {"role": "nested-owner"}}, f)
        sh(nest, "add", "-A")
        sh(nest, "commit", "-q", "-m", "base, the operator under operator/")
        sh(nest, "rm", "-q", "operator/policies/authority.json")
        sh(nest, "commit", "-qm", "the branch deletes it")
        nested = {"AGENT_FABRIC_OPERATOR": os.path.join(nest, "operator")}
        check("the path main stores", authority_path(nest, nested) == "operator/policies/authority.json")
        check("agent-fabric itself, from the base's nested file", da.is_fabric_itself(nest, "main~1", nested))
        check("the owner is the nested file's", da.owner_role_of(nest, nested, "main~1") == "nested-owner")
        check("the base's authority is the nested file", "nested-owner" in da.base_authority(nest, "main~1", nested))
        check("unexported, the operator/ fallback finds the same file", da.is_fabric_itself(nest, "main~1", {}))
        old = os.path.join(tmp, "old-layout")
        os.makedirs(os.path.join(old, "policies"))
        sh(old, "init", "-q", "-b", "main")
        with open(os.path.join(old, "policies", "authority.json"), "w") as f:
            json.dump({"role_definitions": {"role": "old-owner"}}, f)
        sh(old, "add", "-A")
        sh(old, "commit", "-q", "-m", "base, the old layout")
        check("unexported, a file only at the toplevel path: not the fabric", not da.is_fabric_itself(old, "main", {}))
        check("an operator outside the repository: the checkout's own operator path",
              authority_path(nest, {"AGENT_FABRIC_OPERATOR": tmp}) == "operator/policies/authority.json")

        print("the run, end to end in a scratch managed project")
        rr = os.path.join(tmp, "p")
        os.mkdir(rr)
        sh(rr, "init", "-q", "-b", "main")
        sh(rr, "commit", "-q", "--allow-empty", "-m", "base")
        sh(rr, "checkout", "-q", "-b", "work")

        def commit(path: str, msg: str, author: str | None = None) -> None:
            full = os.path.join(rr, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "a") as f:
                f.write("x\n")
            sh(rr, "add", "-A")
            env = dict(GIT_ENV)
            if author:
                env["GIT_AUTHOR_NAME"] = author
            sh(rr, "commit", "-q", "-m", msg, env=env)

        def run(env: dict[str, str] | None = None) -> tuple[int, str, str]:
            out, er = io.StringIO(), io.StringIO()
            cwd = os.getcwd()
            os.chdir(rr)
            try:
                with redirect_stdout(out), redirect_stderr(er):
                    # A fabric with no authority.json: the default role, not
                    # whatever a sibling checkout beside the scratch says.
                    rc = da.run({**GIT_ENV, "AGENT_FABRIC_ROOT": os.path.join(tmp, "no-fabric"), **(env or {})})
            finally:
                os.chdir(cwd)
            return rc, out.getvalue(), er.getvalue()

        rc, o, _ = run()
        check("nothing under .agent-fabric/", rc == 0 and "no commit changes .agent-fabric/" in o)
        commit("src/a.py", "code")
        rc, o, _ = run()
        check("a commit outside .agent-fabric/ is not examined in a project", rc == 0)
        commit(".agent-fabric/memory/x.md", "slice")
        rc, _, e = run()
        check("an undeclared change is refused", rc == 1 and "[Fabric-Role: none]" in e)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")
        commit(".agent-fabric/memory/x.md", "slice\n\nFabric-Role: fabric-coordinator")
        rc, o, _ = run()
        check("a declared change passes", rc == 0 and "1 commit(s)" in o)
        commit(".agent-fabric/memory/y.md", "slice\n\nFabric-Role: backend-dev")
        rc, _, e = run()
        check("another role is refused", rc == 1 and "[Fabric-Role: backend-dev]" in e)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")

        commit(".agent-fabric/a.md", "tr\n\nFabric-Role: backend-dev")
        rc, _, _ = run()
        check("a role's own declaration is no carve-out outside a locale", rc == 1)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")

        commit(".agent-fabric/w.md", "bump", author="dependabot[bot]")
        rc, _, _ = run()
        check("dependabot outside .github/workflows/ is refused", rc == 1)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")

        print("a clean fold is no change of its own; its parents are judged")
        sh(rr, "checkout", "-q", "-b", "side", "main")
        commit(".agent-fabric/s.md", "side\n\nFabric-Role: fabric-coordinator")
        sh(rr, "checkout", "-q", "work")
        sh(rr, "merge", "-q", "--no-ff", "-m", "merge without trailer", "side")
        rc, o, _ = run()
        check("only the declared side commit counts", rc == 0 and "2 commit(s)" in o)

        print("a merge is judged on what it changes itself (2026-10-04)")
        # A hand edit carried in a merge used to pass unseen, merges being
        # skipped whole; now only the clean three-way fold is exempt.
        sh(rr, "checkout", "-q", "-b", "side2", "main")
        commit(".agent-fabric/t.md", "side2\n\nFabric-Role: fabric-coordinator")
        sh(rr, "checkout", "-q", "work")
        sh(rr, "merge", "-q", "--no-ff", "--no-commit", "side2")
        with open(os.path.join(rr, ".agent-fabric/s.md"), "a") as fh:
            fh.write("by hand\n")
        sh(rr, "add", "-A")
        sh(rr, "commit", "-q", "-m", "merge plus a hand edit, no trailer")
        rc, _, e = run()
        check("a merge carrying a hand edit under .agent-fabric/ is refused", rc == 1 and "merge plus a hand edit" in e)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")
        # side3 grows from side, so it MOVES the s.md work already holds
        # (commit() appends a line); keeping work's copy drops that move.
        sh(rr, "checkout", "-q", "-b", "side3", "side")
        commit(".agent-fabric/s.md", "side3 moves s\n\nFabric-Role: fabric-coordinator")
        sh(rr, "checkout", "-q", "work")
        sh(rr, "merge", "-q", "--no-ff", "--no-commit", "side3")
        sh(rr, "checkout", "HEAD", "--", ".agent-fabric/s.md")
        sh(rr, "commit", "-q", "-m", "merge keeping ours, no trailer")
        rc, _, e = run()
        check("a merge that keeps one side's guarded file where the other moved it is refused",
              rc == 1 and "merge keeping ours" in e)
        sh(rr, "commit", "-q", "--amend", "-m", "merge keeping ours\n\nFabric-Role: fabric-coordinator")
        rc, _, _ = run()
        check("…and passes when the coordinator declares it", rc == 0)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")
        # merge-tree takes two parents, so an octopus has no clean merge to
        # compare with; judged against its first parent alone, an `-s ours`
        # octopus would be no change at all (the review of #96).
        sh(rr, "checkout", "-q", "-b", "side4", "side")
        commit(".agent-fabric/s.md", "side4 moves s\n\nFabric-Role: fabric-coordinator")
        sh(rr, "checkout", "-q", "-b", "side5", "main")
        commit(".agent-fabric/u.md", "side5\n\nFabric-Role: fabric-coordinator")
        sh(rr, "checkout", "-q", "work")
        sh(rr, "merge", "-q", "--no-ff", "-s", "ours", "-m", "octopus keeping ours, no trailer", "side4", "side5")
        rc, _, e = run()
        check("an `-s ours` octopus is judged against every parent, and refused",
              rc == 1 and "octopus keeping ours" in e)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")
        sh(rr, "merge", "-q", "--no-ff", "-m", "clean fold of side2, no trailer", "side2")
        rc, o, _ = run()
        check("a clean fold where both sides moved .agent-fabric/ is no change of its own", rc == 0)

        print("failing to list is a refusal, never a pass")
        rc, _, e = run({"AGENT_FABRIC_CHARTER_BASE": "nope", "GITHUB_BASE_REF": ""})
        check("an unresolvable caller base falls through to main", rc == 0)
        sh(rr, "branch", "-m", "main", "trunk")
        rc, o, _ = run()
        check("no base is not enforced, exit 0", rc == 0 and "NOT ENFORCED" in o)
        sh(rr, "branch", "-m", "trunk", "main")
        r = subprocess.run([sys.executable, "-c",
                            "import sys; sys.path.insert(0, sys.argv[1]);"
                            "from guards import common\n"
                            "def body():\n    raise common.Refused('x')\n"
                            "sys.exit(common.run_main('n', body))", os.path.join(HERE, "tools", "fabric")],
                           capture_output=True, text=True, timeout=60)
        rc = r.returncode if r.stderr == "n: x\n" else -1
        check("a Refused is exit 2", rc == 2)
        r = subprocess.run([sys.executable, "-c",
                            "import sys; sys.path.insert(0, sys.argv[1]);"
                            "from guards import common\n"
                            "def body():\n    raise common.OperatorRefused('x')\n"
                            "sys.exit(common.run_main('n', body))", os.path.join(HERE, "tools", "fabric")],
                           capture_output=True, text=True, timeout=60)
        rc = r.returncode if r.stderr == "n: x\n" else -1
        check("an OperatorRefused is exit 4, said the same way", rc == 4)
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            try:
                da.commits_to_examine(rr, "no-such-ref")
                refused = False
            except common.Refused:
                refused = True
        check("a rev-list that fails is refused", refused)

        print("agent-fabric itself examines every commit")
        rr = os.path.join(tmp, "self")
        os.mkdir(rr)
        sh(rr, "init", "-q", "-b", "main")
        commit(authority_path(rr, {}), "base")
        sh(rr, "checkout", "-q", "-b", "work")
        commit("policies/notes.md", "auth\n\nFabric-Role: fabric-coordinator")
        commit("src/b.py", "code")
        rc, _, e = run()
        check("an undeclared commit anywhere is refused in agent-fabric itself", rc == 1 and "agent-fabric itself" in e)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")
        commit("identities/roles/backend-dev/locale/ge/team.md", "tr\n\nFabric-Role: backend-dev")
        rc, o, _ = run()
        check("the locale carve-out, in agent-fabric itself", rc == 0 and "locale carve-out" in o)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")
        commit("identities/roles/backend-dev/locale/ge/a.md", "tr\n\nFabric-Role: language-culture")
        rc, _, _ = run()
        check("another role's locale declaration is no carve-out", rc == 1)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")
        commit(".github/workflows/ci.yml", "bump", author="dependabot[bot]")
        rc, o, _ = run()
        check("dependabot's workflows-only commit is carved out", rc == 0 and "action-pin carve-out" in o)
        commit(".github/workflows/ci.yml", "bump", author="dependabot[bot]")
        commit("src/c.py", "bump", author="dependabot[bot]")
        rc, _, _ = run()
        check("dependabot touching code is refused", rc == 1)
        sh(rr, "reset", "-q", "--hard", "HEAD~2")

        commit(".github/workflows/ci.yml", "bump", author="someone-else")
        rc, _, _ = run()
        check("a workflows-only commit by another author is refused", rc == 1)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")

        # Mutation: agent_fabric_dir_authority.py:340 drop `and touched` (all([]) is true, so an empty Dependabot commit passes)
        sh(rr, "commit", "-q", "--allow-empty", "-m", "bump", env={**GIT_ENV, "GIT_AUTHOR_NAME": "dependabot[bot]"})
        rc, _, e = run()
        check("an empty Dependabot commit changes no workflow and is refused", rc == 1 and " bump  [Fabric-Role: none]" in e)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")

        # In agent-fabric itself every path is guarded: a clean fold of a
        # side branch is no change of its own and needs no trailer; the
        # commits it brings are judged on their own.
        sh(rr, "checkout", "-q", "-b", "side", "main")
        commit("policies/notes.md", "side\n\nFabric-Role: fabric-coordinator")
        sh(rr, "checkout", "-q", "work")
        commit("policies/other.md", "own\n\nFabric-Role: fabric-coordinator")
        sh(rr, "merge", "-q", "--no-ff", "-m", "merge without trailer", "side")
        rc, o, _ = run()
        check("a clean fold is no change of its own in agent-fabric itself", rc == 0 and "4 commit(s)" in o)

        print("in agent-fabric itself, a merge's own change is judged like a commit (review of #96)")
        sh(rr, "checkout", "-q", "-b", "side4", "main")
        commit("src/s4.py", "side4\n\nFabric-Role: fabric-coordinator")
        sh(rr, "checkout", "-q", "work")
        sh(rr, "merge", "-q", "--no-ff", "--no-commit", "side4")
        with open(os.path.join(rr, "policies/other.md"), "a") as fh:
            fh.write("by hand\n")
        sh(rr, "add", "-A")
        sh(rr, "commit", "-q", "-m", "fold plus a hand edit, no trailer")
        rc, _, e = run()
        check("a merge carrying an undeclared hand edit is refused in agent-fabric itself",
              rc == 1 and "fold plus a hand edit" in e)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")
        # A move out of a guarded path into a locale, made in the merge and
        # declared as the locale's role: with renames detected only the
        # destination showed, and the locale carve-out admitted it.
        sh(rr, "merge", "-q", "--no-ff", "--no-commit", "side4")
        os.makedirs(os.path.join(rr, "identities/roles/x/locale/it"), exist_ok=True)
        sh(rr, "mv", "policies/other.md", "identities/roles/x/locale/it/b.md")
        sh(rr, "commit", "-q", "-m", "fold that moves a policy into a locale\n\nFabric-Role: x")
        rc, _, e = run()
        check("a merge that moves a guarded file into a locale is not the locale carve-out",
              rc == 1 and "moves a policy into a locale" in e)
        sh(rr, "reset", "-q", "--hard", "HEAD~1")

        # Mutation: agent_fabric_dir_authority.py:239 `r.returncode in (0, 1)` -> `in (0,)` (a conflicted merge is then
        # judged against every parent, so the side's clean policies/p.md counts as the merge's own change)
        def write(path: str, text: str) -> None:
            os.makedirs(os.path.dirname(os.path.join(rr, path)), exist_ok=True)
            with open(os.path.join(rr, path), "w") as fh:
                fh.write(text)
        loc = "identities/roles/x/locale/it/c.md"
        coordinator = "\n\nFabric-Role: fabric-coordinator"
        write(loc, "base\n")
        sh(rr, "add", "-A")
        sh(rr, "commit", "-q", "-m", "locale base" + coordinator)
        sh(rr, "checkout", "-q", "-b", "conflict-side", "work")
        write(loc, "side\n")
        write("policies/p.md", "p\n")
        sh(rr, "add", "-A")
        sh(rr, "commit", "-q", "-m", "side edits both" + coordinator)
        sh(rr, "checkout", "-q", "work")
        write(loc, "work\n")
        sh(rr, "add", "-A")
        sh(rr, "commit", "-q", "-m", "work edits the locale" + coordinator)
        merge = subprocess.run(["git", "merge", "--no-ff", "--no-commit", "conflict-side"], cwd=rr, env=GIT_ENV,
                               capture_output=True, text=True, timeout=60)
        write(loc, "resolved\n")
        sh(rr, "add", "-A")
        sh(rr, "commit", "-q", "-m", "resolve the locale conflict\n\nFabric-Role: x")
        rc, o, _ = run()
        check("a merge conflicting only in a locale file is judged on that file alone: the locale carve-out",
              merge.returncode != 0 and rc == 0 and "locale carve-out" in o)

        print("after move-plan step D the engine keeps no authority.json: the operator's main is read, or it refuses")
        # The operator repository as an account and CI hold it: a bare remote, and a clone whose origin/main is it.
        opbare, opsrc, opclone = (os.path.join(tmp, n) for n in ("op.git", "op-src", "op-clone"))
        sh(tmp, "init", "-q", "--bare", "-b", "main", opbare)
        os.makedirs(os.path.join(opsrc, "policies"))
        sh(opsrc, "init", "-q", "-b", "main")
        with open(os.path.join(opsrc, "policies", "authority.json"), "w") as f:
            json.dump({"role_definitions": {"role": "op-owner"}}, f)
        sh(opsrc, "add", "-A")
        sh(opsrc, "commit", "-q", "-m", "the operator's authority")
        sh(opsrc, "push", "-q", opbare, "main")
        sh(tmp, "clone", "-q", opbare, opclone)
        # The engine: its own code and no operator tree, on either side.
        rr = os.path.join(tmp, "engine")
        os.mkdir(rr)
        sh(rr, "init", "-q", "-b", "main")
        commit(contributors.ENGINE_MARKER, "base: the engine's code, no operator tree")
        sh(rr, "checkout", "-q", "-b", "work")
        op = {"AGENT_FABRIC_OPERATOR_GIT": opclone}

        def guard(env: dict[str, str]) -> tuple[int, str, str]:
            # A refusal is an exception in da.run; run_main makes it common.refusal_status's exit (its own test is
            # above), and cannot run on a StringIO, which has no reconfigure.
            out, er = io.StringIO(), io.StringIO()
            cwd = os.getcwd()
            os.chdir(rr)
            try:
                with redirect_stdout(out), redirect_stderr(er):
                    try:
                        rc = da.run({**GIT_ENV, "AGENT_FABRIC_ROOT": os.path.join(tmp, "no-fabric"), **env})
                    except common.Refused as refusal:
                        common.err(f"{da.NAME}: {refusal}")
                        rc = common.refusal_status(refusal)
            finally:
                os.chdir(cwd)
            return rc, out.getvalue(), er.getvalue()

        check("the engine's code alone makes it agent-fabric itself", da.is_fabric_itself(rr, "main", {}))
        check("the owner is the operator main's", da.owner_role_of(rr, op, "main") == "op-owner")
        check("the base's authority is the operator main's", "op-owner" in da.base_authority(rr, "main", op))
        commit("src/a.py", "code, no trailer")
        rc, _, e = guard(op)
        check("an undeclared commit is refused, scope agent-fabric itself",
              rc == 1 and "agent-fabric itself" in e and "Fabric-Role: op-owner" in e)
        sh(rr, "commit", "-q", "--amend", "-m", "code\n\nFabric-Role: op-owner")
        rc, o, e = guard(op)
        check("a commit declaring the operator's owner passes", rc == 0 and "agent-fabric itself" in o)
        rc, o, _ = guard({"AGENT_FABRIC_OPERATOR_GIT": opbare, "AGENT_FABRIC_OPERATOR_REF": "main"})
        check("AGENT_FABRIC_OPERATOR_REF names the ref, here a bare repository's main", rc == 0)

        print("…a branch moves neither the scope nor the read")
        commit(authority_path(rr, {}), "add an operator tree naming myself\n\nFabric-Role: intruder")
        with open(os.path.join(rr, authority_path(rr, {})), "w") as f:
            json.dump({"role_definitions": {"role": "intruder"}}, f)
        sh(rr, "commit", "-qam", "name myself the owner\n\nFabric-Role: intruder")
        check("an operator tree the branch adds is not read", da.owner_role_of(rr, op, "main") == "op-owner")
        rc, _, e = guard(op)
        check("…and its commits are judged by the operator's owner", rc == 1 and "[Fabric-Role: intruder]" in e)
        sh(rr, "reset", "-q", "--hard", "HEAD~2")
        sh(rr, "rm", "-q", contributors.ENGINE_MARKER)
        sh(rr, "commit", "-qm", "delete the engine's code\n\nFabric-Role: op-owner")
        commit("src/b.py", "then code with no trailer")
        check("a branch that deletes the engine's code keeps the scope", da.is_fabric_itself(rr, "main", {}))
        rc, _, e = guard(op)
        check("…and its undeclared commit is refused", rc == 1 and "then code with no trailer" in e)
        sh(rr, "reset", "-q", "--hard", "HEAD~2")

        print("…and an operator repository that cannot answer is a refusal, exit 4, never a pass")
        os.makedirs(os.path.join(tmp, "op-empty-dir"))
        os.makedirs(os.path.join(opclone, "sub"))   # inside a repository that could answer, were git let walk up
        sh(tmp, "init", "-q", "-b", "main", os.path.join(tmp, "op-no-commit"))
        for label, env in (("a missing repository", {"AGENT_FABRIC_OPERATOR_GIT": os.path.join(tmp, "op-nowhere")}),
                           ("a directory that is no repository", {"AGENT_FABRIC_OPERATOR_GIT": os.path.join(tmp, "op-empty-dir")}),
                           ("a directory inside a repository, which is not that repository",
                            {"AGENT_FABRIC_OPERATOR_GIT": os.path.join(opclone, "sub")}),
                           ("an empty repository", {"AGENT_FABRIC_OPERATOR_GIT": os.path.join(tmp, "op-no-commit")}),
                           ("a ref it does not have", {**op, "AGENT_FABRIC_OPERATOR_REF": "no-such-ref"})):
            rc, o, e = guard(env)
            check(label, rc == common.OPERATOR_UNREADABLE and "refuses rather than narrow" in e and "operator repository" in e
                  and not o)
        print("…an exported operator nested in the engine, holding no authority.json, refuses or keeps the whole scope,"
              " never narrows (move-plan §2 precondition 6, #575 review §3)")
        nowhere = os.path.join(tmp, "op-nowhere")
        absent = {"AGENT_FABRIC_OPERATOR": os.path.join(rr, "conf"), "AGENT_FABRIC_OPERATOR_GIT": nowhere}
        check("a nested operator the base lacks: still agent-fabric itself", da.is_fabric_itself(rr, "main", absent))
        rc, o, e = guard(absent)
        check("…and its authority is the operator repository's, refused when it cannot answer",
              rc == common.OPERATOR_UNREADABLE and "refuses rather than narrow" in e and not o)
        bare = os.path.join(tmp, "engine-conf")
        os.makedirs(os.path.join(bare, "conf"))
        os.makedirs(os.path.join(bare, os.path.dirname(contributors.ENGINE_MARKER)))
        for path in (contributors.ENGINE_MARKER, "conf/README"):
            with open(os.path.join(bare, path), "w") as f:
                f.write("x\n")
        sh(bare, "init", "-q", "-b", "main")
        sh(bare, "add", "-A")
        sh(bare, "commit", "-q", "-m", "base: the engine, a nested operator tree without authority.json")
        sh(bare, "commit", "-q", "--allow-empty", "-m", "an undeclared commit")
        present = {"AGENT_FABRIC_OPERATOR": os.path.join(bare, "conf"), "AGENT_FABRIC_OPERATOR_GIT": nowhere}
        scope, commits = da.commits_to_examine(bare, "main~1", present)
        check("a nested operator the base has, without the file: the whole repository is examined",
              scope == "agent-fabric itself" and len(commits) == 1)
        check("…judged by the default owner, not by no one", da.owner_role_of(bare, present, "main~1") == common.DEFAULT_ROLE)
        r = subprocess.run([sys.executable, os.path.join(HERE, "tools", "fabric", "guards", "agent_fabric_dir_authority.py")],
                           cwd=rr, env={**GIT_ENV, "AGENT_FABRIC_CHARTER_BASE": "main",
                                        "AGENT_FABRIC_OPERATOR_GIT": os.path.join(tmp, "op-nowhere")},
                           capture_output=True, text=True, timeout=60)
        check("…exit 4 from the entry, the refusal under the guard's name",
              r.returncode == 4 and r.stderr.startswith(f"{da.NAME}: cannot read") and "Traceback" not in r.stderr)
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            try:
                da.owner_role_of(rr, {"AGENT_FABRIC_OPERATOR_GIT": os.path.join(tmp, "op-nowhere")}, "main")
                refused = False
            except common.Refused:
                refused = True
        check("owner_role_of refuses rather than name the default", refused)
        try:
            da.base_authority(rr, "main", {"AGENT_FABRIC_OPERATOR_GIT": os.path.join(tmp, "op-nowhere")})
            refused = False
        except common.Refused:
            refused = True
        check("base_authority refuses rather than answer no contributors", refused)
        # Any other read that cannot run is exit 2: a run whose gate is elsewhere sets aside the operator's 4 alone.
        real_read = contributors.fabric_authority

        def base_unreadable(*_args: object, **_kw: object) -> None:
            raise contributors.AuthorityUnreadable("cannot ask git whether main has policies/authority.json (stand-in)")

        contributors.fabric_authority = base_unreadable
        try:
            rc, o, e = guard(op)
        finally:
            contributors.fabric_authority = real_read
        check("an authority read at the base that cannot run is exit 2, not the operator's status",
              rc == 2 and "stand-in" in e and not o)

        print("…unexported, the account's own clone, its home from the password database and never $HOME")
        check("the clone's place", roots.operator_clone("/h") == "/h/projects/blueteam-fabric")
        fake_home = os.path.join(tmp, "account")
        os.makedirs(os.path.join(fake_home, "projects"))
        sh(tmp, "clone", "-q", opbare, roots.operator_clone(fake_home))
        real_pwd, real_home = contributors.pwd, os.environ.get("HOME")
        contributors.pwd = types.SimpleNamespace(getpwuid=lambda uid: types.SimpleNamespace(pw_dir=fake_home))
        os.environ["HOME"] = os.path.join(tmp, "op-nowhere")
        try:
            check("the login's home is read", da.owner_role_of(rr, {}, "main") == "op-owner")
            contributors.pwd = types.SimpleNamespace(getpwuid=lambda uid: types.SimpleNamespace(pw_dir=os.path.join(tmp, "op-nowhere")))
            os.environ["HOME"] = fake_home
            rc, _, e = guard({})
            check("$HOME naming a clone is not", rc == common.OPERATOR_UNREADABLE and "refuses rather than narrow" in e)
        finally:
            contributors.pwd = real_pwd
            if real_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = real_home

        print("…a git hook's GIT_DIR does not point the operator's read at the repository being judged")
        # A hook runs the guard with GIT_DIR (and GIT_WORK_TREE) naming the engine; were they passed to the operator's
        # git, `git -C <operator>` would answer from the engine, which has no origin/main (contributors._REPO_POINTING).
        pointing = {"GIT_DIR": os.path.join(rr, ".git"), "GIT_WORK_TREE": rr}
        saved = {k: os.environ.get(k) for k in pointing}
        os.environ.update(pointing)
        try:
            try:
                read = contributors.fabric_authority(rr, "main", op)
                said = f"{read.source}: {read.text}"
            except contributors.AuthorityUnreadable as e:
                said = f"refused: {e}"
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        check("GIT_DIR in the environment: the read is still the operator's", "op-owner" in said and opclone in said)

        print("…and a managed project's branch that adds the engine's code keeps the project's scope")
        rr = os.path.join(tmp, "project")
        os.mkdir(rr)
        sh(rr, "init", "-q", "-b", "main")
        commit("README.md", "base: a managed project")
        sh(rr, "checkout", "-q", "-b", "work")
        commit(contributors.ENGINE_MARKER, "add the engine's marker")
        commit("src/c.py", "then code with no trailer")
        nowhere = {"AGENT_FABRIC_OPERATOR_GIT": os.path.join(tmp, "op-nowhere")}
        check("the base decides: not agent-fabric itself", not da.is_fabric_itself(rr, "main", nowhere))
        rc, o, e = guard(nowhere)
        check("…exit 0, a commit outside .agent-fabric/ not examined, no operator read",
              rc == 0 and "no commit changes .agent-fabric/" in o and not e)

        print("a contributor commit from before ADR-045 step B is read through the base's link (j1287)")
        rr = os.path.join(tmp, "moved")
        os.mkdir(rr)
        sh(rr, "init", "-q", "-b", "main")
        coord = "\n\nFabric-Role: fabric-coordinator"
        commit(contributors.ENGINE_MARKER, "base: the engine" + coord)
        commit("docs/legal/a.md", "the old layout" + coord)
        pre = sh(rr, "rev-parse", "HEAD").strip()
        # Step B on main: the tree moves into operator/, a link stays at each old path, and one link leaves the
        # repository (never read through).
        os.makedirs(os.path.join(rr, "operator", "docs"))
        sh(rr, "mv", "docs/legal", "operator/docs/legal")
        os.symlink("../operator/docs/legal", os.path.join(rr, "docs", "legal"))
        os.symlink("../../elsewhere", os.path.join(rr, "docs", "out"))
        os.makedirs(os.path.join(rr, "operator", "policies"))
        with open(os.path.join(rr, "operator", "policies", "authority.json"), "w") as f:
            json.dump({"role_definitions": {"role": "fabric-coordinator", "holders": ["user"]},
                       "contributors": [{"role": "legal-expert",
                                         "paths": ["operator/docs/legal/", "operator/policies/x.json"]},
                                        {"role": "python-dev", "paths": ["tools/"]}]}, f)
        with open(os.path.join(rr, "operator", "policies", "x.json"), "w") as f:
            f.write("{}\n")
        os.makedirs(os.path.join(rr, "policies"))
        os.symlink("../operator/policies/x.json", os.path.join(rr, "policies", "x.json"))
        sh(rr, "add", "-A")
        sh(rr, "commit", "-q", "-m", "step B" + coord)
        links = da.base_links(rr, "main")
        check("the base's links, each named from its own directory; one leaving the repository is left out",
              links == {"docs/legal": "operator/docs/legal", "policies/x.json": "operator/policies/x.json"})
        sh(rr, "checkout", "-q", "-b", "work", pre)
        commit("docs/legal/a.md", "legal edit before the move\n\nFabric-Role: legal-expert")
        # Mutation: through_base_links returning `touched` unchanged -> refused, as main's guard refused j775's folds
        rc, o, e = guard({})
        check("…admitted within the entry, and the line says so", rc == 0 and "read through the base's links" in o)
        sh(rr, "commit", "-q", "--amend", "-m", "legal edit before the move\n\nFabric-Role: python-dev")
        rc, _, e = guard({})
        check("…the same commit from a role whose entry lacks the target is refused",
              rc == 1 and "[Fabric-Role: python-dev]" in e)
        sh(rr, "checkout", "-q", "-B", "work", "main")
        sh(rr, "rm", "-q", "docs/legal")
        commit("docs/legal/b.md", "replace the link with a directory\n\nFabric-Role: legal-expert")
        # Mutation: dropping the parents' link test -> docs/legal/b.md reads as operator/docs/legal/b.md, admitted
        rc, _, e = guard({})
        check("a commit that replaces the base's link is judged as written, and refused",
              rc == 1 and "replace the link" in e)
        sh(rr, "commit", "-q", "--amend", "-m", "replace the link" + coord)
        commit("docs/legal/c.md", "then write into what replaced it\n\nFabric-Role: legal-expert")
        # Mutation: dropping the commit's own-tree test -> the second commit, whose parent holds a directory there,
        # reads as operator/docs/legal/c.md and is admitted
        rc, _, e = guard({})
        check("…and a contributor writing into what the owner put there is refused too",
              rc == 1 and "then write into what replaced it" in e and "replace the link" not in e)
        sh(rr, "checkout", "-q", "-B", "work", "main")
        sh(rr, "rm", "-q", "policies/x.json", "operator/policies/x.json")
        commit("policies/x.json", "a file link replaced, its target gone\n\nFabric-Role: legal-expert")
        # Mutation: dropping the parents' link test -> nothing is left at the target, policies/x.json reads as the
        # entry's operator/policies/x.json, and the replaced link is admitted
        rc, _, e = guard({})
        check("a file link replaced while its target is deleted is judged as written, and refused",
              rc == 1 and "a file link replaced" in e)
        sh(rr, "checkout", "-q", "-B", "work", "main")
        os.symlink("../operator/docs/legal", os.path.join(rr, "docs", "mine"))
        sh(rr, "add", "-A")
        sh(rr, "commit", "-q", "-m", "a link of the branch's own" + coord)
        check("a link the branch adds is not read", "docs/mine" not in da.base_links(rr, "main")
              and "docs/mine" in da.base_links(rr, "HEAD"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("outside a repository it is exit 2")
    tmp = tempfile.mkdtemp(prefix="dir-authority-")
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "tools", "fabric", "guards", "agent_fabric_dir_authority.py")],
                           cwd=tmp, env={**GIT_ENV, "GIT_CEILING_DIRECTORIES": os.path.dirname(tmp)},
                           capture_output=True, text=True, timeout=60)
        check("exit 2 and one line", r.returncode == 2 and r.stderr.strip() == "check_agent_fabric_dir_authority: not inside a git repository")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n{'all passed' if not fails else str(fails) + ' FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
