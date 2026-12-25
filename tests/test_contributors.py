#!/usr/bin/env python3
"""The contributor carve-out (agent-fabric ADR-018 §5 rule 8), planted at all
three places the fence stands: contributors.py's decision, the pre-commit
and commit-msg hooks in a scratch fabric, and the CI tripwire
(agent_fabric_dir_authority.py) reading the base's authority.json."""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from guards import agent_fabric_dir_authority as da  # noqa: E402
from guards import contributors as co  # noqa: E402
import roots  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import githook_fixtures  # noqa: E402
from instance_fixtures import OPERATOR, OperatorAbsent, live, own_instance_tree, skip_line  # noqa: E402 — tests/, the script's own directory
own_instance_tree()

# As tests/test_agent_fabric_dir_authority.py: nothing of the runner's or the
# session's own decides a case.
_GIT_POINTERS = ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")
CLEAN = {k: v for k, v in os.environ.items()
         if not k.startswith(("GITHUB_", "AGENT_FABRIC_")) and k not in _GIT_POINTERS}
for _k in _GIT_POINTERS:
    os.environ.pop(_k, None)
GIT_ENV = {**CLEAN, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}
LOGIN = subprocess.run(["id", "-un"], capture_output=True, text=True, check=True).stdout.strip()
# runtime/identity.py reads a binding only for this host, as test_githooks_cli.py binds.
HOST = subprocess.run(["hostname", "-s"], capture_output=True, text=True, check=True).stdout.strip()

# Where a scratch fabric keeps its authority.json: the hooks and the CI guard read the base's copy at
# the path roots.git_path names, operator/policies/ with no operator exported.
AUTH = roots.git_path("policies", "authority.json", base=HERE, environ={})

ENTRY = {"role": "python-dev", "paths": ["tools/", "bin/fabric-x", "policies/bash-allowlist.json"],
         "excluding": ["tools/fabric/guards/", "tools/fabric/cli/checks.py"]}
AUTHORITY = {"role_definitions": {"role": "fabric-coordinator", "holders": []}, "contributors": [ENTRY]}
# The supply tier (A 2026-11-07): tools/sup.py is excluded from `paths` and
# supplied again, as the fabric's own entry keeps it; runtime/sup.json lies
# outside `paths` altogether. "user" holds the owner role.
SUPPLY_ENTRY = {**ENTRY, "excluding": ENTRY["excluding"] + ["tools/sup.py"],
                "supplies": ["tools/sup.py", "runtime/sup.json"]}
SUPPLY_AUTHORITY = {"role_definitions": {"role": "fabric-coordinator", "holders": ["user"]},
                    "contributors": [SUPPLY_ENTRY]}


def auth_file(fabric: str):
    path = os.path.join(fabric, AUTH)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return open(path, "w")


def sh(cwd: str, *args: str, env: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess:
    # A commit through the hooks declares its kind (commit-msg's Kind: rule),
    # so a refusal these cases expect is the guard's, never the missing trailer.
    if args[:1] == ("commit",) and "-m" in args:
        args = ("commit", "--trailer", "Kind: work", *args[1:])
    return subprocess.run(["git", *args], cwd=cwd, env=env or GIT_ENV, check=check, capture_output=True,
                          text=True, timeout=60)


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("       " + detail.strip().replace("\n", "\n       "))
        fails += not good

    text = json.dumps(AUTHORITY)
    print("contributors_of keeps whole entries only")
    check("the entry", co.contributors_of(text) == {"python-dev": {"paths": ENTRY["paths"],
                                                                    "excluding": ENTRY["excluding"],
                                                                    "supplies": [], "merges": False}})
    check("supplies are kept", co.contributors_of(json.dumps(SUPPLY_AUTHORITY))["python-dev"]["supplies"]
          == SUPPLY_ENTRY["supplies"])
    check("a supplies that is not a list of paths spoils the entry",
          co.contributors_of(json.dumps({"contributors": [{**ENTRY, "supplies": "tools/sup.py"}]})) == {}
          and co.contributors_of(json.dumps({"contributors": [{**ENTRY, "supplies": [""]}]})) == {})
    check("merges: true is kept", co.contributors_of(json.dumps(
        {"contributors": [{**ENTRY, "merges": True}]}))["python-dev"]["merges"] is True)
    check("a merges that is not a boolean spoils the entry",
          co.contributors_of(json.dumps({"contributors": [{**ENTRY, "merges": "yes"}]})) == {})
    check("no key", co.contributors_of('{"role_definitions": {}}') == {})
    check("not JSON", co.contributors_of("{") == {})
    check("not a list", co.contributors_of('{"contributors": {"role": "x"}}') == {})
    check("no paths admits nothing", co.contributors_of('{"contributors": [{"role": "x", "paths": []}]}') == {})
    check("an empty path string spoils the entry",
          co.contributors_of('{"contributors": [{"role": "x", "paths": ["tools/", ""]}]}') == {})
    check("a bad exclusion spoils the entry",
          co.contributors_of('{"contributors": [{"role": "x", "paths": ["a/"], "excluding": "b/"}]}') == {})

    print("authority_git_path_at: a base from before the move is read at the old place, and only that")
    tmp = tempfile.mkdtemp()
    try:
        sh(tmp, "init", "-q")
        sh(tmp, "-c", "core.hooksPath=/dev/null", "commit", "-q", "--allow-empty", "-m", "empty")
        empty = sh(tmp, "rev-parse", "HEAD").stdout.strip()
        os.makedirs(os.path.join(tmp, "policies"))
        with open(os.path.join(tmp, co.PRE_MOVE_AUTHORITY), "w") as f:
            f.write("{}\n")
        sh(tmp, "add", "-A")
        sh(tmp, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "pre-move")
        pre = sh(tmp, "rev-parse", "HEAD").stdout.strip()
        # Moved, and the authority file lost on the way: the operator tree is there, the file is not.
        os.makedirs(os.path.join(tmp, "operator", "policies"))
        with open(os.path.join(tmp, "operator", "policies", "signing.json"), "w") as f:
            f.write("{}\n")
        sh(tmp, "add", "-A")
        sh(tmp, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "moved")
        moved = AUTH
        check("the operator's path with no operator exported", moved == "operator/policies/authority.json", moved)
        check("a rev with no operator tree: the pre-move path",
              co.authority_git_path_at(tmp, pre, environ={}) == co.PRE_MOVE_AUTHORITY)
        got = co.authority_git_path_at(tmp, empty, environ={})
        check("a rev with neither: named by the operator's path, where the refusal says it is missing",
              got == moved, got)
        got = co.authority_git_path_at(tmp, "HEAD", environ={})
        check("a rev with the operator tree: its path alone, so a lost file still refuses", got == moved, got)
        check("an operator equal to the toplevel: the old path, asked of no rev",
              co.authority_git_path_at(tmp, "HEAD", environ={"AGENT_FABRIC_OPERATOR": tmp})
              == co.PRE_MOVE_AUTHORITY)
        outside = tempfile.mkdtemp()
        try:
            check("an operator outside the checkout: the checkout's own operator path, never the old symlink blob's",
                  co.authority_git_path(tmp, {"AGENT_FABRIC_OPERATOR": outside}) == "operator/policies/authority.json")
            check("a base from before the move is still read at the old place, the operator being outside",
                  co.authority_git_path_at(tmp, pre, environ={"AGENT_FABRIC_OPERATOR": outside}) == co.PRE_MOVE_AUTHORITY)
        finally:
            shutil.rmtree(outside, ignore_errors=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("admitted: within the paths, outside the exclusions")
    ok = lambda paths, role="python-dev": co.admitted(text, role, paths)  # noqa: E731
    check("a file under a directory rule", ok(["tools/fabric/x.py"]))
    check("an exact file rule", ok(["bin/fabric-x"]))
    check("a file rule is not a prefix", not ok(["bin/fabric-xy"]))
    check("a directory rule needs the slash", not ok(["toolsx/a.py"]))
    check("an excluded directory", not ok(["tools/fabric/guards/contributors.py"]))
    check("one foreign path spoils the commit", not ok(["tools/a.py", "policies/authority.json"]))
    check("no path is no contribution", not ok([]))
    check("another role", not ok(["tools/a.py"], role="web-dev"))
    check("the owner role is no contributor", not ok(["tools/a.py"], role="fabric-coordinator"))

    print("the import shadow: a path Python imports in place of an excluded module or the standard library's")
    # An entry shaped like python-dev's: all of tools/ and tests/, the fenced modules excluded file by file.
    shadow_entry = {"paths": ["tools/", "tests/"], "supplies": [], "merges": False,
                    "excluding": ["tools/fabric/guards/", "tools/fabric/cli/checks.py", "tools/fabric/agent_text.py",
                                  "tools/fabric/roots_bypass.py", "tools/fabric/roots_bypass.json"]}
    refused = lambda p: co.outside(shadow_entry, [p]) == [p]  # noqa: E731
    # Mutation (j1651): shadows()'s `D/<stem>/` branch off fails checks/ and agent_text/; its extension branch
    # agent_text.abi3.so; stdlib_shadow()'s file branch ast.py and tests/ast.py (guards/json.py is excluded here
    # anyway), its __init__ branch ast/__init__.py; widening that branch to anything under fails the operator/ case, and
    # dropping its module-suffix test fails ast/__init__.md.
    for p in ("tools/fabric/cli/checks/__init__.py", "tools/fabric/agent_text/__init__.py",
              "tools/fabric/agent_text.abi3.so", "tools/fabric/ast.py", "tools/fabric/guards/json.py",
              "tests/ast.py", "tools/fabric/ast/__init__.py"):
        check(f"refused: {p}", refused(p))
    for p in ("tools/fabric/agent_text.cpython-399-x86_64-linux-gnu.so", "tools/fabric/agent_text.so",
              "tools/fabric/agent_text/helpers.py", "tools/fabric/json.pyc", "tools/fabric/json.abi3.so",
              "runtime/claude-code/hooks/os.py", "tools/fabric/github/json.py", "json.py", "operator/__init__.py"):
        check(f"…and {p}", refused(p))
    sup_entry = {**shadow_entry, "supplies": ["tools/fabric/github/"]}
    check("a stdlib shadow is refused through supplies too",
          co.outside(sup_entry, ["tools/fabric/github/json.py"]) == ["tools/fabric/github/json.py"]
          and co.outside(sup_entry, ["tools/fabric/github/pr_gate.py"]) == [])
    for p in ("tools/fabric/control/queue.py", "tools/fabric/control/secrets.py", "tools/fabric/jobsparts/queue.py",
              "tools/fabric/launcher/secrets.py", "tools/fabric/agent_text_helpers.py",
              "tools/fabric/roots_bypass_extra.py", "tools/fabric/run.sh", "tools/fabric/agent_text.md",
              "tools/fabric/astro.py", "tools/fabric/ast/notes.md",
              "tools/fabric/ast/__init__.md",
              "tools/fabric/sub/json.py", "tests/fixtures/os.py", "tools/fabric/pycache.md", "tools/fabric/x.pyc.md"):
        check(f"admitted: {p}", co.outside(shadow_entry, [p]) == [], str(co.outside(shadow_entry, [p])))
    check("an operator/ tree at the checkout's top is no stdlib shadow: a namespace directory loses to the library",
          not co.stdlib_shadow("operator/policies/authority.json"))
    # Every root, under an entry that covers it (review of the j1651 branch, F3): a stdlib name there is refused, a
    # sibling that is none admitted, so the refusal is IMPORT_ROOTS's and not the entry's. Mutation: dropping any one
    # root from IMPORT_ROOTS fails that root's line; no shallower root reaches a deeper root's module (`runtime/`
    # reads runtime/claude-code/hooks/json.py as package claude-code's).
    roots_entry = {"paths": ["tools/", "tests/", "runtime/", "bin/", "json.py", "jsonish.py"], "supplies": [],
                   "merges": False, "excluding": []}
    # Written out, not read from co.IMPORT_ROOTS, or a dropped root would drop its own case with it.
    for root in ("", "bin/", "runtime/", "runtime/claude-code/", "runtime/claude-code/hooks/",
                 "runtime/claude-code/managed/", "tests/", "tools/", "tools/fabric/", "tools/fabric/github/",
                 "tools/fabric/guards/"):
        check(f"at the import root {root or '(the top)'}: json.py refused, jsonish.py admitted",
              co.outside(roots_entry, [root + "json.py"]) == [root + "json.py"]
              and co.outside(roots_entry, [root + "jsonish.py"]) == [])
    check("a stdlib shadow outside the entry's paths is still outside (runtime/ is not python-dev's here)",
          refused("runtime/os.py"))
    # Bytecode (review of the j1651 branch, F1, narrowed by F8): a .pyc anywhere, whatever the entry covers or
    # supplies; what Python 3 never loads (a .pyo, a non-.pyc in __pycache__/) is no bytecode and stays the entry's.
    # Mutation: bytecode() off fails every refused line; widened back to .pyo or __pycache__/ fails the admitted ones.
    for p in ("tools/fabric/cli/__pycache__/checks.cpython-314.pyc", "tools/fabric/control/__pycache__/queue.cpython-314.pyc",
              "tools/fabric/agent_text.pyc", "tests/deep/er/x.pyc"):
        check(f"refused as bytecode: {p}", refused(p))
    for p in ("tools/fabric/__pycache__/notes.txt", "tests/deep/er/x.pyo"):
        check(f"admitted, no bytecode Python 3 loads: {p}", co.outside(shadow_entry, [p]) == [])
    check("…through supplies too",
          co.outside(sup_entry, ["tools/fabric/github/__pycache__/pr_gate.cpython-314.pyc"])
          == ["tools/fabric/github/__pycache__/pr_gate.cpython-314.pyc"])
    check("…and outside the entry's paths, anywhere: docs/x.pyc", co.bytecode("docs/x.pyc"))
    check("a refusal says why each shadow is one (review of the j1651 branch, F4)",
          co.shown_with_reasons(shadow_entry["excluding"], ["tools/fabric/ast.py", "tools/fabric/agent_text.abi3.so",
                                                            "tools/fabric/x/__pycache__/y.pyc", "src/a.py"])
          == "tools/fabric/ast.py (named for a standard library module at an import root) "
             "tools/fabric/agent_text.abi3.so (imported in place of tools/fabric/agent_text.py) "
             "tools/fabric/x/__pycache__/y.pyc (bytecode, which the source loader takes in place of its source) "
             "src/a.py")
    check("a directory or non-.py rule shadows nothing: the exclusion covers what it always did",
          not co.shadows("tools/fabric/guards/", "tools/fabric/guards.py")
          and not co.shadows("tools/fabric/roots_bypass.json", "tools/fabric/roots_bypass.json/x"))

    print("the standard library's names: the committed list with the judge's own (review of the j1651 branch, F2)")
    from guards import stdlib_names
    committed = frozenset(stdlib_names.NAMES)
    unlisted = sorted(sys.stdlib_module_names - committed)
    check(f"guards/stdlib_names.py lists every name of this Python {sys.version.split()[0]} (regenerate it if not)",
          not unlisted, " ".join(unlisted))
    check("…and 3.11-3.13's removed ones an older judge has", {"imp", "distutils", "asyncore", "lib2to3", "telnetlib",
                                                                 "cgi", "binhex"} <= committed)
    # A judge whose own names lack one (an older Python on a 3.14 name, or any Python on a removed one) still refuses
    # it: the running names are taken away and the committed file alone decides.
    real_sys, real_file = co.sys, co.STDLIB_NAMES
    try:
        co.sys, co._stdlib_names = type("Judge", (), {"stdlib_module_names": frozenset()}), None
        check("a judge that knows no name refuses tools/fabric/annotationlib.py and imp.py from the list",
              refused("tools/fabric/annotationlib.py") and refused("tools/fabric/imp.py")
              and refused("tools/fabric/compression/__init__.py") and refused("tools/fabric/_compression.py"))
        # The judge's own names count too (F7): a name the list lacks but the judge has is refused. Mutation: the
        # union in stdlib_names() off fails it.
        co.sys, co._stdlib_names = type("Judge", (), {"stdlib_module_names": frozenset({"zzfake"})}), None
        check("a name only the judge knows is refused too: tools/fabric/zzfake.py", refused("tools/fabric/zzfake.py"))
        co._stdlib_names = None
        co.STDLIB_NAMES = os.path.join(tempfile.gettempdir(), "no-such-stdlib_names.py")
        try:
            co.outside(shadow_entry, ["tools/fabric/notes.md"])
            raised = ""
        except co.StdlibNamesUnreadable as exc:
            raised = str(exc)
        check("a missing list raises, never falls back to the judge's names",
              "no-such-stdlib_names.py" in raised and "No such file" in raised,
              raised)
        for body, said in (("NAMES = ()\n", "no tuple of module names"), ("NAMES = (\n", "never closed"),
                           ("OTHER = 1\n", "NAMES")):
            co._stdlib_names = None
            # A directory of its own: loading the list by path writes its __pycache__/ beside it, which the runner's
            # scratch check finds left behind if it lands in the temp root.
            bad_dir = tempfile.mkdtemp(prefix="stdlib-names-")
            co.STDLIB_NAMES = os.path.join(bad_dir, "stdlib_names.py")
            with open(co.STDLIB_NAMES, "w", encoding="utf-8") as bad:
                bad.write(body)
            try:
                co.stdlib_shadow("tools/fabric/json.py")
                raised = ""
            except co.StdlibNamesUnreadable as exc:
                raised = str(exc)
            finally:
                shutil.rmtree(bad_dir)
            check(f"…and a malformed one ({body.strip()}) too", said in raised, raised)
    finally:
        co.sys, co.STDLIB_NAMES, co._stdlib_names = real_sys, real_file, None

    print("why: a package beside a module of the same name is what Python imports")
    planted = tempfile.mkdtemp(prefix="shadow-")
    try:
        with open(os.path.join(planted, "agent_text.py"), "w") as f:
            f.write("WHO = 'module'\n")
        os.makedirs(os.path.join(planted, "agent_text"))
        with open(os.path.join(planted, "agent_text", "__init__.py"), "w") as f:
            f.write("WHO = 'package'\n")
        r = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
                            "import agent_text; print(agent_text.WHO)", planted],
                           capture_output=True, text=True, timeout=60)
        check("the package, not agent_text.py", r.stdout.strip() == "package", r.stdout + r.stderr)
        # An unchecked-hash cache file is never compared with its source: the source loader runs it in its place.
        cached = os.path.join(planted, "cached.py")
        with open(cached, "w") as f:
            f.write("WHO = 'cache'\n")
        subprocess.run([sys.executable, "-I", "-c", "import py_compile, sys; py_compile.compile(sys.argv[1], "
                        "invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH, doraise=True)", cached],
                       capture_output=True, timeout=60, check=True)
        with open(cached, "w") as f:
            f.write("WHO = 'source'\n")
        r = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
                            "import cached; print(cached.WHO)", planted],
                           capture_output=True, text=True, timeout=60)
        check("an unchecked-hash __pycache__ file, not cached.py", r.stdout.strip() == "cache", r.stdout + r.stderr)
    finally:
        shutil.rmtree(planted, ignore_errors=True)

    print("the supply tier: admitted whatever paths and excluding say, and named as supply")
    supply_text = json.dumps(SUPPLY_AUTHORITY)
    check("an excluded path it supplies", co.admitted(supply_text, "python-dev", ["tools/sup.py"]))
    check("a path outside its paths it supplies", co.admitted(supply_text, "python-dev", ["runtime/sup.json", "tools/a.py"]))
    check("…named as supply, the ordinary path not",
          co.supplies_in(supply_text, "python-dev", ["runtime/sup.json", "tools/a.py"]) == ["runtime/sup.json"])
    check("still nothing else", not co.admitted(supply_text, "python-dev", ["runtime/other.json"]))
    check("no supply without an entry", co.supplies_in(supply_text, "web-dev", ["tools/sup.py"]) == [])
    check("holders_of", co.holders_of(supply_text) == ["user"] and co.holders_of(text) == []
          and co.holders_of("{") == [] and co.holders_of('{"role_definitions": {"holders": "user"}}') == [])
    check("…a mixed list names nobody, and an empty login spoils it too, stricter than charter_authority "
          "(review of #501, F4, F5)",
          co.holders_of('{"role_definitions": {"holders": ["user", 5]}}') == []
          and co.holders_of('{"role_definitions": {"holders": ["user", ""]}}') == [])
    sb = co.supply_branch_problem
    check("a supply branch for a holder", sb(f"h/{LOGIN}/for/user/x", ["user"]) is None)
    check("…for another caller: refused", sb(f"h/{LOGIN}/for/python-dev-02/x", ["user"]) is not None)
    check("…its own four-segment branch: refused", sb(f"h/{LOGIN}/feat/x", ["user"]) is not None)
    check("…no holder named: refused, saying so", "none named" in (sb(f"h/{LOGIN}/for/user/x", []) or ""))

    print("the fabric's own authority.json")
    # The operator's live file (instance_fixtures.OPERATOR, read before own_instance_tree dropped an exported one):
    # absent, the case fails naming it, or, where the run has no operator by design, is said not run.
    github_suites = ["tests/test_review_checkpoint.py", "tests/test_review_coverage.py", "tests/test_github_common.py"]
    try:
        real = open(live(roots.policy("authority.json", root=OPERATOR)), encoding="utf-8").read()
    except OperatorAbsent as exc:
        real = None
        print(skip_line("the operator's own policy", exc))
    except AssertionError as exc:
        real = None
        check("the operator's own policy is there to read", False, str(exc))
    if real is not None:
        check("devex-tooling commits the suites that test only tools/fabric/github/ beside it (j574: the fence refused a test on #465)",
              co.admitted(real, "devex-tooling", ["tools/fabric/github/review_checkpoint.py", *github_suites]))
        check("…never the fence's own suite", not co.admitted(real, "devex-tooling", ["tests/test_contributors.py"]))
        check("python-dev supplies bootstrap and a workspace hook, never a guard hook (A 2026-11-07)",
              co.supplies_in(real, "python-dev", ["tools/fabric/bootstrap.py", "runtime/claude-code/hooks/statusline.sh"])
              == ["tools/fabric/bootstrap.py", "runtime/claude-code/hooks/statusline.sh"]
              and not co.admitted(real, "python-dev", ["runtime/claude-code/hooks/review-fence.py"]))

    print("branch_problem: <host>/<login>/for/<caller>/<what>")
    check("the shape", co.branch_problem(f"h/{LOGIN}/for/user/x", LOGIN) is None)
    check("a deeper what", co.branch_problem(f"h/{LOGIN}/for/user/x/y", LOGIN) is None)
    check("another login", co.branch_problem("h/someone/for/user/x", "me") is not None)
    check("not for/", co.branch_problem(f"h/{LOGIN}/feat/x", LOGIN) is not None)
    check("no what", co.branch_problem(f"h/{LOGIN}/for/user", LOGIN) is not None)
    check("an empty segment", co.branch_problem(f"h/{LOGIN}/for//x", LOGIN) is not None)
    check("detached", co.branch_problem("", LOGIN) is not None)
    print("main: the usage")
    # Mutation: contributors.py:301 `or argv[0] != "hook"` dropped (three arguments of any first word run the hook).
    with redirect_stderr(io.StringIO()) as usage:
        rc = co.main(["x", HERE, "python-dev"])
    check("a first word other than hook: exit 2, the usage said", rc == 2 and "usage: contributors.py hook" in usage.getvalue(),
          f"rc={rc} {usage.getvalue()}")
    print("branch_problem with merges: its own four-segment branch too")
    check("its own feat branch", co.branch_problem(f"h/{LOGIN}/feat/x", LOGIN, True) is None)
    check("…still its for/ branch", co.branch_problem(f"h/{LOGIN}/for/user/x", LOGIN, True) is None)
    check("…never another login's", co.branch_problem("h/someone/feat/x", LOGIN, True) is not None)
    check("…never three segments", co.branch_problem(f"h/{LOGIN}/x", LOGIN, True) is not None)
    check("…never a for/ without its caller", co.branch_problem(f"h/{LOGIN}/for/x", LOGIN, True) is not None)

    print("pull_request_problem: who opens a pull request")
    merging = json.dumps({**AUTHORITY, "contributors": [{**ENTRY, "merges": True}]})
    pr = co.pull_request_problem
    owner = "fabric-coordinator"
    check("a supply branch opens none", pr(merging, f"h/{LOGIN}/for/user/x", ["python-dev"], owner) is not None)
    check("the owner's pull request", pr(text, f"h/{LOGIN}/feat/x", [owner, "python-dev"], owner) is None)
    check("a contributor's own, without merges: refused",
          pr(text, f"h/{LOGIN}/feat/x", ["python-dev"], owner) is not None)
    check("a contributor's own, with merges: admitted", pr(merging, f"h/{LOGIN}/feat/x", ["python-dev"], owner) is None)
    check("no declared role (Dependabot): not judged here", pr(text, "dependabot/github_actions/a/b", [], owner) is None)
    two = json.dumps({**AUTHORITY, "contributors": [{**ENTRY, "merges": True},
                                                   {"role": "devex-tooling", "paths": ["tools/gh/"]}]})
    check("a merging role folds a non-merging role's supply: admitted",
          pr(two, f"h/{LOGIN}/feat/x", ["python-dev", "devex-tooling"], owner) is None)
    check("the non-merging role alone: refused, naming it",
          "devex-tooling does not merge" in (pr(two, f"h/{LOGIN}/feat/x", ["devex-tooling"], owner) or ""))
    check("supply in a merging role's own pull request: refused",
          "is supply" in (pr(merging, f"h/{LOGIN}/feat/x", ["python-dev"], owner, True) or ""))
    check("…folded by a merging role for another: refused",
          pr(two, f"h/{LOGIN}/feat/x", ["python-dev", "devex-tooling"], owner, True) is not None)
    check("supply folded by the owner role: admitted",
          pr(merging, f"h/{LOGIN}/feat/x", [owner, "python-dev"], owner, True) is None)

    tmp = tempfile.mkdtemp(prefix="contributors-")
    try:
        print("the hooks, in a scratch fabric")
        fab = os.path.join(tmp, "fab")
        state = os.path.join(tmp, "state")
        for d in ("policies/githooks", "runtime", "src"):
            os.makedirs(os.path.join(fab, d))
        for f in ("pre-commit", "commit-msg", "guarded-change.sh", "locale-carve-out.sh"):
            shutil.copy(os.path.join(HERE, "policies", "githooks", f), os.path.join(fab, "policies", "githooks"))
        shutil.copy(os.path.join(HERE, "runtime", "identity.py"), os.path.join(fab, "runtime"))
        # the hooks' modules, every one of tools/fabric/ (ADR-040 rule 5: a fixture that copies the scripts copies their
        # modules); a list kept here went stale when a checker loaded a new module (bf9c1302, j906)
        githook_fixtures.copy_fabric_modules(HERE, fab)
        # The hooks write their caches into the scratch tree as they run; ignored as the fabric's own .gitignore does,
        # or `add -A` stages them and the fence refuses every commit as bytecode.
        with open(os.path.join(fab, ".gitignore"), "w") as f:
            f.write("__pycache__/\n")
        with auth_file(fab) as f:
            json.dump(AUTHORITY, f)
        # The owner role is the operator clone's beside the hooks' checkout (commit_hooks.owner_role), which refuses a
        # guarded commit when there is none (ADR-045 step D); fab and fab2 both sit in tmp, so one clone serves both.
        beside = roots.policy("authority.json", root=roots.operator_beside(fab))
        os.makedirs(os.path.dirname(beside))
        with open(beside, "w", encoding="utf-8") as f:
            json.dump(AUTHORITY, f)
        for p in ("src/a.py", "tools/a.py", "bin/fabric-x"):
            os.makedirs(os.path.dirname(os.path.join(fab, p)), exist_ok=True)
            with open(os.path.join(fab, p), "w") as f:
                f.write("x\n")
        sh(fab, "init", "-q", "-b", "main")
        sh(fab, "add", "-A")
        sh(fab, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "base")
        sh(fab, "config", "core.hooksPath", os.path.join(fab, "policies", "githooks"))

        def bind(role: str | None) -> None:
            d = os.path.join(state, "agents", LOGIN)
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "binding.json"), "w") as f:
                json.dump({"agent": LOGIN, "host": HOST, "role": role, "project": "agent-fabric",
                           "working_copy": None, "updated_at": "x"}, f)

        def attempt(*paths: str, msg: str = "work") -> subprocess.CompletedProcess:
            for p in paths:
                full = os.path.join(fab, p)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "a") as f:
                    f.write("more\n")
            sh(fab, "add", "-A")
            r = sh(fab, "commit", "-q", "-m", msg, env={**GIT_ENV, "AGENT_FABRIC_STATE_DIR": state}, check=False)
            if r.returncode != 0:
                sh(fab, "reset", "-q", "--hard", "HEAD")
            return r

        def last_message() -> str:
            return sh(fab, "log", "-1", "--format=%B").stdout

        bind("python-dev")
        sh(fab, "checkout", "-q", "-b", f"h/{LOGIN}/for/user/port")
        r = attempt("tools/a.py")
        check("python-dev on its branch, within its paths: committed", r.returncode == 0, r.stderr)
        check("…declaring Fabric-Role: python-dev", "Fabric-Role: python-dev" in last_message(), last_message())
        r = attempt("tools/a.py", "bin/fabric-x")
        check("two admitted paths: committed", r.returncode == 0, r.stderr)
        r = attempt("src/a.py")
        check("a path outside its entry: refused", r.returncode != 0 and "outside what python-dev" in r.stderr,
              r.stderr)
        r = attempt("tools/a.py", "src/a.py")
        check("one foreign path beside an admitted one: refused", r.returncode != 0, r.stderr)
        r = attempt("tools/fabric/guards/contributors.py")
        check("an excluded path (the guard itself): refused", r.returncode != 0, r.stderr)
        r = attempt(AUTH)
        check("its own entry: refused", r.returncode != 0, r.stderr)
        # The shadow a contributor would plant: checks.py itself, as the package that is imported in its place. A
        # body that did not load would refuse too, but as the hook's own crash: the keyboard's hook imports from the
        # working tree, so what it refuses with is the guard only while the shadow still works (CI's copy is main's).
        shadow = os.path.join(fab, "tools", "fabric", "cli", "checks", "__init__.py")
        os.makedirs(os.path.dirname(shadow))
        with open(os.path.join(fab, "tools", "fabric", "cli", "checks.py"), encoding="utf-8") as f:
            body = f.read()
        with open(shadow, "w", encoding="utf-8") as f:
            f.write(body.replace("from . import table", "from .. import table"))
        r = attempt()
        check("a package shadowing an excluded module: refused, saying why",
              r.returncode != 0 and "outside what python-dev commits here: tools/fabric/cli/checks/__init__.py "
              "(imported in place of tools/fabric/cli/checks.py)" in r.stderr, r.stderr)
        shutil.rmtree(os.path.join(fab, "tools", "fabric", "cli", "checks"), ignore_errors=True)

        # Review of #75, finding 1: an unstaged edit widening the entry, then
        # a typed owner trailer — each on its own, and together.
        def widened_unstaged(msg: str) -> subprocess.CompletedProcess:
            with auth_file(fab) as f:
                json.dump({**AUTHORITY, "contributors": [{**ENTRY, "paths": ENTRY["paths"] + ["src/"]}]}, f)
            with open(os.path.join(fab, "src", "a.py"), "a") as f:
                f.write("more\n")
            sh(fab, "add", "src/a.py")
            r = sh(fab, "commit", "-q", "-m", msg, env={**GIT_ENV, "AGENT_FABRIC_STATE_DIR": state}, check=False)
            if r.returncode == 0:
                sh(fab, "reset", "-q", "--hard", "HEAD~1")
            sh(fab, "reset", "-q", "--hard", "HEAD")
            return r
        r = widened_unstaged("widen in the working tree")
        check("an unstaged widening of its entry admits nothing", r.returncode != 0, r.stderr)
        r = widened_unstaged("widen\n\nFabric-Role: fabric-coordinator")
        check("…nor with the owner's trailer typed", r.returncode != 0, r.stderr)
        r = attempt("tools/a.py", msg="typed\n\nFabric-Role: fabric-coordinator")
        check("an admitted path under a typed owner trailer: refused",
              r.returncode != 0 and "binding holds 'python-dev'" in r.stderr, r.stderr)
        bind("fabric-coordinator")
        r = attempt("tools/a.py", msg="the owner's commit")
        check("(the owner commits on the contributor branch)", r.returncode == 0, r.stderr)
        bind("python-dev")
        with open(os.path.join(fab, "tools", "a.py"), "a") as f:
            f.write("amended\n")
        sh(fab, "add", "tools/a.py")
        r = sh(fab, "commit", "-q", "--amend", "--no-edit", env={**GIT_ENV, "AGENT_FABRIC_STATE_DIR": state},
               check=False)
        check("amending the owner's commit keeps its trailer: refused", r.returncode != 0, r.stderr)
        sh(fab, "reset", "-q", "--hard", "HEAD")
        sh(fab, "mv", "tools/fabric/guards/contributors.py", "tools/moved.py")
        r = sh(fab, "commit", "-q", "-m", "move", env={**GIT_ENV, "AGENT_FABRIC_STATE_DIR": state}, check=False)
        check("a move out of an excluded path shows its source: refused", r.returncode != 0, r.stderr)
        sh(fab, "reset", "-q", "--hard", "HEAD")
        r = sh(fab, "commit", "-q", "--amend", "--no-edit", env={**GIT_ENV, "AGENT_FABRIC_STATE_DIR": state},
               check=False)
        check("an amend (nothing staged to judge): refused", r.returncode != 0, r.stderr)

        # Review: a contributor branch that folded main, then merges an
        # older branch of its own (python-dev-01, seq 10894). Main's change
        # outside the entry came from a parent whole; only a result that
        # differs from every parent is the merge's own.
        port = f"h/{LOGIN}/for/user/port"
        sh(fab, "checkout", "-q", "-b", f"h/{LOGIN}/for/user/older", port)
        r = attempt("bin/fabric-x", msg="older work")
        sh(fab, "checkout", "-q", "main")
        with open(os.path.join(fab, "src", "a.py"), "a") as f:
            f.write("main\n")
        sh(fab, "add", "-A")
        sh(fab, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "main moves\n\nFabric-Role: fabric-coordinator")
        sh(fab, "checkout", "-q", port)
        menv = {**GIT_ENV, "AGENT_FABRIC_STATE_DIR": state}
        r = sh(fab, "merge", "-q", "--no-ff", "--no-edit", "main", env=menv, check=False)
        check("folding main into the contributor branch: committed", r.returncode == 0, r.stderr)
        r = sh(fab, "merge", "-q", "--no-ff", "--no-edit", f"h/{LOGIN}/for/user/older", env=menv, check=False)
        check("then merging an older branch of its own: main's src/ change is no contribution",
              r.returncode == 0, r.stderr)
        sh(fab, "checkout", "-q", "-b", f"h/{LOGIN}/for/user/evil", f"h/{LOGIN}/for/user/older")
        attempt("tools/a.py", msg="more older work")
        sh(fab, "checkout", "-q", port)
        r = sh(fab, "merge", "-q", "--no-ff", "--no-commit", f"h/{LOGIN}/for/user/evil", env=menv, check=False)
        with open(os.path.join(fab, "src", "a.py"), "a") as f:
            f.write("slipped in by the merge\n")
        sh(fab, "add", "src/a.py")
        r = sh(fab, "commit", "-q", "--no-edit", env=menv, check=False)
        check("…but a merge result that differs from every parent outside the entry: refused",
              r.returncode != 0 and "outside what python-dev" in r.stderr and "src/a.py" in r.stderr, r.stderr)
        sh(fab, "merge", "--abort", check=False)
        sh(fab, "reset", "-q", "--hard", "HEAD")

        # git merge's own commit skips pre-commit, so a fold reaches the guard only through `merge --no-commit` and `git commit`.
        # commit_hooks asks contributors only of a merge with a change of its own, so the case carries one (a clean fold is never judged).
        # Mutation: contributors.py:249 `own &= ...` -> `own |= ...` (main's src/b.py, equal to the merged-in parent, is taken as the merge's own).
        before_fold = sh(fab, "rev-parse", "HEAD").stdout.strip()
        sh(fab, "checkout", "-q", "main")
        with open(os.path.join(fab, "src", "b.py"), "w") as f:
            f.write("main only\n")
        sh(fab, "add", "-A")
        sh(fab, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "main moves again\n\nFabric-Role: fabric-coordinator")
        sh(fab, "checkout", "-q", port)
        sh(fab, "merge", "-q", "--no-ff", "--no-commit", "main", env=menv, check=False)
        with open(os.path.join(fab, "tools", "a.py"), "a") as f:
            f.write("the merge's own edit, within the entry\n")
        sh(fab, "add", "tools/a.py")
        r = sh(fab, "commit", "-q", "--no-edit", env=menv, check=False)
        check("a merge's own edit within the entry, beside main's path outside it equal to the merged-in parent: committed",
              r.returncode == 0, r.stderr)
        sh(fab, "reset", "-q", "--hard", before_fold)

        sh(fab, "checkout", "-q", "-b", f"h/{LOGIN}/feat/own")
        r = attempt("tools/a.py")
        check("off a contributor branch: refused", r.returncode != 0 and "not a contributor branch" in r.stderr,
              r.stderr)

        # With merges, its own branch is admitted: the owner turns the flag on
        # in HEAD's authority.json (the hooks read HEAD's), then python-dev
        # commits there.
        bind("fabric-coordinator")
        with auth_file(fab) as f:
            json.dump({**AUTHORITY, "contributors": [{**ENTRY, "merges": True}]}, f)
        sh(fab, "add", AUTH)
        r = sh(fab, "commit", "-q", "-m", "merges", env={**GIT_ENV, "AGENT_FABRIC_STATE_DIR": state}, check=False)
        check("(the owner turns merges on)", r.returncode == 0, r.stderr)
        bind("python-dev")
        r = attempt("tools/a.py")
        check("with merges, its own branch: committed", r.returncode == 0, r.stderr)
        r = attempt("src/a.py")
        check("…and still only within its paths", r.returncode != 0, r.stderr)
        sh(fab, "reset", "-q", "--hard", "HEAD~2")

        print("the supply tier at the keyboard: for/<holder> only, merges or not")
        sh(fab, "checkout", "-q", "-b", f"h/{LOGIN}/for/user/supply", "main")

        def owner_writes(authority: dict, msg: str) -> None:
            bind("fabric-coordinator")
            with auth_file(fab) as f:
                json.dump(authority, f)
            sh(fab, "add", AUTH)
            r = sh(fab, "commit", "-q", "-m", msg, env={**GIT_ENV, "AGENT_FABRIC_STATE_DIR": state}, check=False)
            check(f"({msg})", r.returncode == 0, r.stderr)
            bind("python-dev")
        owner_writes(SUPPLY_AUTHORITY, "the owner names supplies")
        r = attempt("tools/sup.py")
        check("a supplied path, excluded from its paths, on for/<holder>: committed", r.returncode == 0, r.stderr)
        r = attempt("runtime/sup.json", "tools/a.py")
        check("a supplied path beside an ordinary one: committed", r.returncode == 0, r.stderr)
        sh(fab, "checkout", "-q", "-b", f"h/{LOGIN}/for/python-dev-02/supply")
        r = attempt("tools/sup.py")
        check("a supplied path for a caller that holds no owner role: refused",
              r.returncode != 0 and "no supply branch" in r.stderr, r.stderr)
        r = attempt("tools/a.py")
        check("…while an ordinary path there is committed", r.returncode == 0, r.stderr)
        sh(fab, "checkout", "-q", f"h/{LOGIN}/for/user/supply")
        owner_writes({**SUPPLY_AUTHORITY, "contributors": [{**SUPPLY_ENTRY, "merges": True}]}, "merges on")
        sh(fab, "checkout", "-q", "-b", f"h/{LOGIN}/feat/supply")
        r = attempt("tools/a.py")
        check("with merges, an ordinary path on its own branch: committed", r.returncode == 0, r.stderr)
        r = attempt("tools/sup.py")
        check("…a supplied path there: refused (merges never reaches supply)",
              r.returncode != 0 and "no supply branch" in r.stderr, r.stderr)

        sh(fab, "checkout", "-q", f"h/{LOGIN}/for/user/port")
        bind("web-dev")
        r = attempt("tools/a.py")
        check("a role with no entry: refused as before", r.returncode != 0 and "only the fabric-coordinator role writes" in r.stderr,
              r.stderr)
        bind(None)
        r = attempt("tools/a.py")
        check("no role bound: refused", r.returncode != 0, r.stderr)
        r = attempt("tools/a.py", msg="typed\n\nFabric-Role: python-dev")
        check("a typed trailer is no binding", r.returncode != 0, r.stderr)
        bind("fabric-coordinator")
        r = attempt("src/a.py")
        check("the owner role commits anything, on any branch", r.returncode == 0, r.stderr)

        print("the CI tripwire reads the base's entry")

        def ci(head_ref: str = "") -> tuple[int, str, str]:
            out, er = io.StringIO(), io.StringIO()
            cwd = os.getcwd()
            os.chdir(fab)
            pr_env = {"GITHUB_HEAD_REF": head_ref} if head_ref else {}
            try:
                with redirect_stdout(out), redirect_stderr(er):
                    rc = da.run({**GIT_ENV, "AGENT_FABRIC_CHARTER_BASE": "main", **pr_env})
            finally:
                os.chdir(cwd)
            return rc, out.getvalue(), er.getvalue()

        def commit_raw(path: str, msg: str) -> None:
            with open(os.path.join(fab, path), "a") as f:
                f.write("ci\n")
            sh(fab, "add", "-A")
            sh(fab, "-c", "core.hooksPath=/dev/null", "commit", "-qm", msg)

        sh(fab, "checkout", "-q", "-b", "ci", "main")
        commit_raw("tools/a.py", "port\n\nFabric-Role: python-dev")
        rc, o, e = ci()
        check("a contributor's commit within its entry passes", rc == 0 and "contributor carve-out" in o, o + e)
        rc, o, e = ci(f"h/{LOGIN}/feat/port")
        check("…but as its own pull request, without merges on main: refused",
              rc == 1 and "does not merge its own work" in e, o + e)
        rc, o, e = ci(f"h/{LOGIN}/for/user/port")
        check("a supply branch as a pull request: refused", rc == 1 and "supply branch" in e, o + e)
        commit_raw("tools/b.py", "fold\n\nFabric-Role: fabric-coordinator")
        rc, o, e = ci(f"h/{LOGIN}/feat/fold")
        check("with an owner commit in it, the owner's pull request: admitted", rc == 0, o + e)
        sh(fab, "reset", "-q", "--hard", "HEAD~1")
        sh(fab, "checkout", "-q", "main")
        with auth_file(fab) as f:
            json.dump({**AUTHORITY, "contributors": [{**ENTRY, "merges": True}]}, f)
        sh(fab, "add", "-A")
        sh(fab, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "merges\n\nFabric-Role: fabric-coordinator")
        # main moved past ci's fork point; main..ci is still ci's own commits.
        sh(fab, "checkout", "-q", "ci")
        rc, o, e = ci(f"h/{LOGIN}/feat/port")
        check("with merges on main, its own pull request: admitted", rc == 0, o + e)
        sh(fab, "checkout", "-q", "main")
        sh(fab, "reset", "-q", "--hard", "HEAD~1")
        sh(fab, "checkout", "-q", "ci")
        commit_raw("src/a.py", "stray\n\nFabric-Role: python-dev")
        rc, o, e = ci()
        check("one outside it fails the branch", rc == 1 and "[Fabric-Role: python-dev]" in e, o + e)
        sh(fab, "reset", "-q", "--hard", "HEAD~1")
        os.makedirs(os.path.join(fab, "tools", "fabric", "cli", "checks"))
        commit_raw("tools/fabric/cli/checks/__init__.py", "shadow\n\nFabric-Role: python-dev")
        rc, o, e = ci()
        check("a package shadowing an excluded module fails the branch (review of #941, §2 item 1)",
              rc == 1 and "shadow  [Fabric-Role: python-dev]  import shadows: tools/fabric/cli/checks/__init__.py "
              "(imported in place of tools/fabric/cli/checks.py)" in e, o + e)
        sh(fab, "reset", "-q", "--hard", "HEAD~1")
        shutil.rmtree(os.path.join(fab, "tools", "fabric", "cli", "checks"), ignore_errors=True)
        with auth_file(fab) as f:
            json.dump({**AUTHORITY, "contributors": [{**ENTRY, "paths": ENTRY["paths"] + ["src/"]}]}, f)
        sh(fab, "add", "-A")
        sh(fab, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "widen\n\nFabric-Role: fabric-coordinator")
        commit_raw("src/a.py", "uses the widening\n\nFabric-Role: python-dev")
        rc, o, e = ci()
        check("a branch's own widening is not read: main's entry decides", rc == 1, o + e)

        print("the CI tripwire: supply reaches main only in the owner role's pull request")
        sh(fab, "checkout", "-q", "main")
        with auth_file(fab) as f:
            json.dump({**SUPPLY_AUTHORITY, "contributors": [{**SUPPLY_ENTRY, "merges": True}]}, f)
        sh(fab, "add", "-A")
        sh(fab, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "supplies\n\nFabric-Role: fabric-coordinator")
        sh(fab, "checkout", "-q", "-b", "ci-supply")
        commit_raw("tools/sup.py", "supply\n\nFabric-Role: python-dev")
        rc, o, e = ci()
        check("a supply commit within its entry passes the path check, named as supply",
              rc == 0 and "as supply" in o, o + e)
        rc, o, e = ci(f"h/{LOGIN}/feat/supply")
        check("…in the merging contributor's own pull request: refused", rc == 1 and "is supply" in e, o + e)
        commit_raw("tools/b.py", "fold\n\nFabric-Role: fabric-coordinator")
        rc, o, e = ci(f"h/{LOGIN}/feat/fold")
        check("…folded into the owner's pull request: admitted", rc == 0, o + e)
        sh(fab, "checkout", "-q", "main")
        sh(fab, "reset", "-q", "--hard", "HEAD~1")

        print("a managed project's .agent-fabric/ admits no contributor, even one whose entry lists it")
        # A fabric whose entry DOES list .agent-fabric/ (review of #75, finding
        # 4): only the scoping can refuse here, so a guard that read the
        # fabric's entry for a project would fail these.
        fab2 = os.path.join(tmp, "fab2")
        shutil.copytree(fab, fab2, ignore=shutil.ignore_patterns(".git"))
        with auth_file(fab2) as f:
            json.dump({**AUTHORITY, "contributors": [{**ENTRY, "paths": ENTRY["paths"] + [".agent-fabric/"]}]}, f)
        proj = os.path.join(tmp, "proj")
        os.makedirs(os.path.join(proj, ".agent-fabric", "memory"))
        sh(proj, "init", "-q", "-b", "main")
        sh(proj, "commit", "-q", "--allow-empty", "-m", "base")
        sh(proj, "checkout", "-q", "-b", f"h/{LOGIN}/for/user/slice")
        sh(proj, "config", "core.hooksPath", os.path.join(fab2, "policies", "githooks"))
        with open(os.path.join(proj, ".agent-fabric", "memory", "s.md"), "w") as f:
            f.write("x\n")
        sh(proj, "add", "-A")
        bind("python-dev")
        r = sh(proj, "commit", "-q", "-m", "slice", env={**GIT_ENV, "AGENT_FABRIC_STATE_DIR": state}, check=False)
        check("the hooks refuse it in the project", r.returncode != 0, r.stderr)
        sh(proj, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "slice\n\nFabric-Role: python-dev")
        out, er = io.StringIO(), io.StringIO()
        cwd = os.getcwd()
        os.chdir(proj)
        try:
            with redirect_stdout(out), redirect_stderr(er):
                rc = da.run({**GIT_ENV, "AGENT_FABRIC_ROOT": fab2})
        finally:
            os.chdir(cwd)
        check("CI refuses it in the project", rc == 1, out.getvalue() + er.getvalue())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n{'all passed' if not fails else str(fails) + ' FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
