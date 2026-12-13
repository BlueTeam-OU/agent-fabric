#!/usr/bin/env python3
"""A test that builds the fabric tree it runs a tool on owns that tree's
instance data (agent-fabric ADR-045 rule 3): it starts without the runner's
AGENT_FABRIC_OPERATOR, which would outrank the tree the tool is handed
(tools/fabric/roots.py) and make the tool read, or write, the operator's data
instead of the fixture's. A suite that names AGENT_FABRIC_ROOT, hands a tool a
tree as --fabric or --root, or is named in EXTRA builds or points at such a
tree, so each one either calls own_instance_tree() as a module-level statement
before the entry guard, or names AGENT_FABRIC_OPERATOR itself (it sets or
clears it for the cases that mean one). The helper clears AGENT_FABRIC_OPERATOR_GIT
and _REF as well: either outranks even an operator the case names itself (a git
reader then asks that repository), and the operator repository's CI exports them
after move-plan step D; check_fixture_wins holds that the fixture is what a reader
gets with all three exported. The rule is discovered, with EXTRA for
what a scan cannot see (a tree handed in-process, or built by a helper): a
suite added tomorrow that hands a tool a tree the usual ways is held to it.
Running every suite with an operator exported costs most of the suite's run
(lint and assemble alone take minutes), so this holds the cheap half, and the
whole-suite run with an operator exported is the check that found the class.
Plain script."""
from __future__ import annotations

import ast
import glob
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from instance_fixtures import ENGINE_MARKER, own_instance_tree  # noqa: E402
import roots  # noqa: E402 — tools/fabric, on the path instance_fixtures put it on

# What a runner exports to name the operator: CI's step-D form (the repository and its ref) and the tree form.
RUNNER_OPERATOR = {roots.ENV_OPERATOR: "/nonexistent/operator", roots.ENV_OPERATOR_GIT: "/nonexistent/operator-git",
                   roots.ENV_OPERATOR_REF: "origin/main"}


# A suite that names AGENT_FABRIC_OPERATOR is exempt from the scan below, so a case that drops "the operator" by listing
# AGENT_FABRIC_ROOT and AGENT_FABRIC_OPERATOR and no more left _GIT and _REF to a runner (j241: test_roots_readers'
# no-operator lint case). Such a suite either calls own_instance_tree(), or names the git variables in that very list (roots.OPERATOR_GIT_VARS).
# These five do neither and were run whole with all three exported: they read no operator git, so they pass.
LISTS_TWO_ONLY_MEASURED = {
    "test_git_rules.py": "builds a child env for git_rules.py, which reads no operator repository",
    "test_hostexec_cli.py": "runs hostexec with a hosts registry; no git reader",
    "test_secrets_sync.py": "saves and restores the environment around an in-process run; reads no operator git",
    "test_roots_seam.py": "its operator()/engine_env set and clear trees only; every reader there takes roots.operator_root, which ignores the git variables (run whole with all three exported: 14/14)",
    "test_link_sections.py": "links one section; no git reader",
}


def lists_the_tree_vars_without_the_git_ones(src: str) -> list[int]:
    """Lines of a collection of names that holds AGENT_FABRIC_ROOT and AGENT_FABRIC_OPERATOR and no *_GIT or *_REF."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
            names = {e.value for e in n.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
            # `*roots.OPERATOR_GIT_VARS` covers them as the names do; judged per collection, never per file: a file that
            # names the git variables elsewhere (a fix beside a regression) must not excuse a bare two-name list (j241 review F1).
            spread = any(isinstance(e, ast.Starred) and "OPERATOR_GIT_VARS" in ast.unparse(e.value) for e in n.elts)
            if {roots.ENV_OPERATOR, "AGENT_FABRIC_ROOT"} <= names and not names & set(roots.OPERATOR_GIT_VARS) and not spread:
                out.append(n.lineno)
    return out


def starts_without_operator(src: str) -> bool:
    """own_instance_tree() is a statement of the module itself (not of a function or an
    `if __name__` block) and comes before the first function, class or entry guard."""
    for node in ast.parse(src).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return False
        # The entry guard ends the module's setup; an `if` before it (a missing-file exit) is setup.
        if isinstance(node, ast.If) and any(isinstance(n, ast.Name) and n.id == "__name__" for n in ast.walk(node.test)):
            return False
        if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name) and node.value.func.id == "own_instance_tree"):
            return True
    return False


# Suites that build a tree they run a tool on without naming AGENT_FABRIC_ROOT or handing
# it over as --fabric/--root: each says how.
EXTRA = {
    "test_assemble.py": "builds a fabric under a temporary directory and runs assemble.py and lint.py on it",
    "test_assemble_seams.py": "the same, through test_assemble's helpers",
    "test_assemble_shapes.py": "the same, through test_assemble's helpers",
    "test_assemble_passes.py": "the same, through test_assemble's helpers",
    "test_fleet.py": "builds placements and registries under a temporary directory for fleet.py",
    "test_hosts_registry.py": "builds a fabric under a temporary directory and calls lint.host_registry_findings on it in-process",
}


def check_fixture_wins(check) -> None:
    """With the runner's three exported, a fixture engine with an operator/ of its own is read only once
    own_instance_tree() ran: before, the tree form names another operator and the git form sends every git
    reader to another repository (the controls that show the check bites)."""
    saved = {k: os.environ.get(k) for k in RUNNER_OPERATOR}
    engine = tempfile.mkdtemp(prefix="own-instance-tree-")
    try:
        os.makedirs(os.path.join(engine, "operator"))
        os.makedirs(os.path.dirname(os.path.join(engine, ENGINE_MARKER)))
        open(os.path.join(engine, ENGINE_MARKER), "w").close()
        fixture = os.path.join(engine, "operator")
        os.environ.update(RUNNER_OPERATOR)
        check("control: exported, the runner's operator outranks the fixture's",
              roots.operator_root(engine=engine) == RUNNER_OPERATOR[roots.ENV_OPERATOR])
        check("control: exported, a git reader asks the runner's operator repository",
              roots.reads_operator_repository(fixture))
        own_instance_tree()
        check("the helper drops all three", not any(k in os.environ for k in RUNNER_OPERATOR),
              {k: os.environ.get(k) for k in RUNNER_OPERATOR})
        check("…and the fixture's operator tree is the one read", roots.operator_root(engine=engine) == fixture,
              roots.operator_root(engine=engine))
        check("…and a git reader reads the fixture, not an operator repository",
              not roots.reads_operator_repository(fixture))
        # A case that names its own fixture operator (the secret-store suites, test_gzcoord_protocol) after the helper.
        os.environ[roots.ENV_OPERATOR] = fixture
        check("a fixture the case names after the helper is not outranked by the runner's repository",
              roots.operator_root() == fixture and not roots.reads_operator_repository(fixture))
        own_instance_tree()
        check("…and the helper is fine with none exported", not any(k in os.environ for k in RUNNER_OPERATOR))
    finally:
        shutil.rmtree(engine, ignore_errors=True)
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    check_fixture_wins(check)

    ok_src = "import os\nfrom instance_fixtures import own_instance_tree\nown_instance_tree()\n\ndef main():\n    pass\n"
    check("positive control: the call before any definition is accepted", starts_without_operator(ok_src))
    for label, src in (("after a definition", "def main():\n    pass\n\nown_instance_tree()\n"),
                       ("inside the entry guard", "def main():\n    pass\n\nif __name__ == '__main__':\n    own_instance_tree()\n"),
                       ("inside a function", "def setup():\n    own_instance_tree()\n"),
                       ("absent", "import os\n\ndef main():\n    pass\n")):
        check(f"negative control: the call {label} is refused", not starts_without_operator(src))

    check("positive control: a drop of the tree variables alone is seen",
          lists_the_tree_vars_without_the_git_ones("x = ('AGENT_FABRIC_ROOT', 'AGENT_FABRIC_OPERATOR', 'B')\n") == [1])
    check("negative control: a spread of OPERATOR_GIT_VARS covers them",
          not lists_the_tree_vars_without_the_git_ones("x = ('AGENT_FABRIC_ROOT', 'AGENT_FABRIC_OPERATOR', *roots.OPERATOR_GIT_VARS)\n"))
    check("positive control: the git variables named elsewhere in the file do not excuse a bare list",
          lists_the_tree_vars_without_the_git_ones("y = 'AGENT_FABRIC_OPERATOR_GIT'\nx = ('AGENT_FABRIC_ROOT', 'AGENT_FABRIC_OPERATOR')\n") == [2])
    check("negative control: with the git variables beside them it is not",
          not lists_the_tree_vars_without_the_git_ones("x = ('AGENT_FABRIC_ROOT', 'AGENT_FABRIC_OPERATOR', 'AGENT_FABRIC_OPERATOR_GIT', 'AGENT_FABRIC_OPERATOR_REF')\n"))
    held = 0
    for path in sorted(glob.glob(os.path.join(HERE, "test_*.py"))):
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        name = os.path.basename(path)
        hands_a_tree = "AGENT_FABRIC_ROOT" in src or re.search(r"""["']--(fabric|root)["']""", src) or name in EXTRA
        if not hands_a_tree or "AGENT_FABRIC_OPERATOR" in src:
            continue
        held += 1
        check(f"{os.path.basename(path)} starts without the runner's operator", starts_without_operator(src),
              "it hands a tool a tree (AGENT_FABRIC_ROOT, --fabric, --root, or EXTRA), so it calls own_instance_tree() "
              "before any definition (tests/instance_fixtures.py)")
    check("the scan found suites to hold", held >= 25, held)
    for path in sorted(glob.glob(os.path.join(HERE, "test_*.py"))):
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        name = os.path.basename(path)
        lines = lists_the_tree_vars_without_the_git_ones(src)
        if lines and name not in LISTS_TWO_ONLY_MEASURED and "own_instance_tree()" not in src:
            check(f"{name} drops the operator's git variables with the tree's", False,
                  f"line {lines[0]} lists AGENT_FABRIC_ROOT and AGENT_FABRIC_OPERATOR only: add roots.OPERATOR_GIT_VARS")
    check("every measured exception still lists the tree variables alone (else delete it)",
          all(lists_the_tree_vars_without_the_git_ones(open(os.path.join(HERE, n), encoding="utf-8").read())
              for n in LISTS_TWO_ONLY_MEASURED), "")
    print(f"\n{'FAILED' if fails else 'all passed'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
