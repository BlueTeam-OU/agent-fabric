#!/usr/bin/env python3
"""tools/fabric/guards/arm_closure_boundary.py — every module arm.py imports is inside agent-fabric's security boundary
(the operator repository's projects/agent-fabric/integration/gh/arm.json), so a change to what an arm decides is armed
by the owner like the boundary it reaches.

WHY A GUARD AND NOT ONLY A TEST. tests/test_arm_fabric_config.py held this, but it reads arm.json from the operator,
and agent-fabric's CI hands its suites none (ADR-045): the case was skipped there, #925 widened arm.py's closure past
the boundary unseen, and the operator repository's main went red on 2026-12-23 (j1634). CI's authority step is the one
place that holds the operator, and there only main's code runs. So this file runs there, from main's archive, and reads
the branch's tree as DATA: its imports are found by ast.parse, never by importing a branch module. The suite's test
uses closure() below, so the two can never compute different closures.

WHAT IT SAYS. Only engine paths (the branch's tools/fabric/ files), never the patterns: the operator is private and
CI's logs are public. The boundary is read as arm_rules.load_config reads it (paths case-insensitive, exempt
case-sensitive); the guard does not import arm_rules, which is devex-tooling's code and would put tools/fabric/github/
under the guards' fence (test_lint), and the suite's test holds the two readings equal on the live arm.json.

CLI:
  arm_closure_boundary.py <tree>     with AGENT_FABRIC_OPERATOR naming the operator's checkout. Exit 0 when every module
                                     of <tree>'s closure but the named exceptions is boundary, 1 naming each that is not,
                                     2 when the operator's arm.json cannot be read.
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import roots  # noqa: E402

# The engine's code root as the branch's tree lays it out, taken from roots' own marker (tools/fabric/roots.py).
ENGINE = os.path.dirname(roots.ENGINE_MARKER)
ARM = os.path.join(ENGINE, "github", "arm.py")
# The general modules arm.json's arm-import-closure note keeps out of the boundary: arm.py needs them, and so does
# nearly everything else, so boundary would send every change of theirs to the owner. The suite's test checks each is
# still in the closure, so an exception cannot outlive the import it excuses.
GENERAL = frozenset(os.path.join(ENGINE, f) for f in ("git.py", "roots.py", "workingcopy.py"))


def closure(tree: str) -> set[str]:
    """Every module arm.py imports, directly or through another, found on the two roots it puts on sys.path
    (tools/fabric, tools/fabric/github), as paths relative to <tree>: the files whose change changes what an arm
    decides. Computed, not listed, so a new import is caught the day it is added. Relative imports are not followed:
    the two roots are flat, and arm.py's closure has none."""
    fabric = os.path.join(tree, ENGINE)
    search = (fabric, os.path.join(fabric, "github"))

    def find(dotted: str) -> str | None:
        parts = dotted.split(".")
        for root in search:
            base = os.path.join(root, *parts)
            for cand in (base + ".py", os.path.join(base, "__init__.py")):
                if os.path.isfile(cand):
                    return cand
        return None

    seen: set[str] = set()
    todo = [os.path.join(tree, ARM)]
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        with open(f, encoding="utf-8") as fh:
            parsed = ast.parse(fh.read(), f)
        for node in ast.walk(parsed):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
            for n in names:
                for i in range(1, n.count(".") + 2):
                    hit = find(".".join(n.split(".")[:i]))
                    if hit and hit not in seen:
                        todo.append(hit)
    return {os.path.relpath(f, tree) for f in seen}


def boundary_patterns(path: str) -> tuple[re.Pattern, re.Pattern | None]:
    """arm.json's boundary.paths and boundary.exempt, compiled as arm_rules.load_config compiles them."""
    with open(path, encoding="utf-8") as fh:
        b = json.load(fh)["boundary"]
    return re.compile(b["paths"], re.I), (re.compile(b["exempt"]) if b.get("exempt") else None)


def outside(tree: str, paths: re.Pattern, exempt: re.Pattern | None) -> list[str]:
    """The modules of <tree>'s closure under tools/fabric/, the named exceptions apart, that are not boundary."""
    fabric = ENGINE + os.sep
    return sorted(f for f in closure(tree)
                  if f.startswith(fabric) and f not in GENERAL
                  and ((exempt and exempt.search(f.replace(os.sep, "/"))) or not paths.search(f.replace(os.sep, "/"))))


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: arm_closure_boundary.py <tree>  (AGENT_FABRIC_OPERATOR names the operator)", file=sys.stderr)
        return 2
    tree = argv[0]
    if not roots.operator_named():
        print("arm_closure_boundary: AGENT_FABRIC_OPERATOR is unset; agent-fabric's arm.json is the operator's",
              file=sys.stderr)
        return 2
    config = roots.project_integration("agent-fabric", "gh", "arm.json", root=roots.operator_root())
    try:
        paths, exempt = boundary_patterns(config)
    except (OSError, ValueError, KeyError, TypeError, re.error) as e:
        # The exception's type alone: its text may quote the private file.
        print(f"arm_closure_boundary: the operator's agent-fabric arm.json cannot be read ({type(e).__name__})",
              file=sys.stderr)
        return 2
    try:
        found = closure(tree)
        bad = outside(tree, paths, exempt)
    except (OSError, SyntaxError, ValueError) as e:
        # The type alone, as above: the branch's tree may link a module to the operator's checkout beside it, and a
        # decode or syntax error's text can quote what it read.
        print(f"arm_closure_boundary: arm.py's import closure cannot be read in {tree} ({type(e).__name__})",
              file=sys.stderr)
        return 1
    if bad:
        for f in bad:
            print(f"arm_closure_boundary: {f} is in arm.py's import closure and outside agent-fabric's security boundary")
        print("arm_closure_boundary: widen the boundary first (projects/agent-fabric/integration/gh/arm.json in "
              "BlueTeam-OU/blueteam-fabric, a fabric-coordinator change), then land the import; or drop the import")
        return 1
    print(f"arm_closure_boundary: arm.py's import closure ({len(found)} modules) is inside the security boundary")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
