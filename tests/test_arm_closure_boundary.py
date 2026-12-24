#!/usr/bin/env python3
"""tools/fabric/guards/arm_closure_boundary.py (j1634), on throwaway trees and a throwaway operator: green when arm.py's
closure is boundary, red naming each module that is not, never the patterns, and refusing (exit 2) with no operator
named or an arm.json it cannot read. CI's authority step runs main's copy with the real operator; this needs none.

Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "tools", "fabric", "guards", "arm_closure_boundary.py")

_SCRATCH: list[str] = []
atexit.register(lambda: [shutil.rmtree(d, ignore_errors=True) for d in _SCRATCH])

# A secret-looking word in the patterns, so a run that printed them would show it.
PATHS = r"^tools/fabric/(github/|guards/|SENTINELPATTERN)"


def scratch(prefix: str) -> str:
    d = tempfile.mkdtemp(prefix=prefix)
    _SCRATCH.append(d)
    return d


def tree(files: dict[str, str]) -> str:
    t = scratch("closure-tree-")
    for rel, text in files.items():
        p = os.path.join(t, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
    return t


def operator(doc: object | str) -> str:
    op = scratch("closure-op-")
    d = os.path.join(op, "projects", "agent-fabric", "integration", "gh")
    os.makedirs(d)
    with open(os.path.join(d, "arm.json"), "w", encoding="utf-8") as fh:
        fh.write(doc if isinstance(doc, str) else json.dumps(doc))
    return op


def run(t: str, op: str | None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENT_FABRIC_")}
    if op is not None:
        env["AGENT_FABRIC_OPERATOR"] = op
    return subprocess.run([sys.executable, "-I", GUARD, t], env=env, capture_output=True, text=True)


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"{'ok  ' if good else 'FAIL'} {label}")
        if not good:
            fails += 1
            print(f"     {detail}")

    good_op = operator({"boundary": {"paths": PATHS, "exempt": r"\.md$"}})
    inside = {
        "tools/fabric/github/arm.py": "import os\nimport gh_helper\nfrom github import common\nimport roots\n",
        "tools/fabric/github/gh_helper.py": "import json\n",
        "tools/fabric/github/common.py": "",
        "tools/fabric/github/__init__.py": "",
        "tools/fabric/roots.py": "",
    }
    r = run(tree(inside), good_op)
    check("a closure inside the boundary, the named exception apart: exit 0", r.returncode == 0, (r.stdout, r.stderr))
    check("it says how many modules it judged", "(5 modules)" in r.stdout, r.stdout)

    # The #925 shape: a module arm.py reaches through another, outside the patterns.
    leaked = {**inside, "tools/fabric/github/gh_helper.py": "import corpus_place\n",
              "tools/fabric/corpus_place.py": "from lint_rules import docs\n",
              "tools/fabric/lint_rules/__init__.py": "", "tools/fabric/lint_rules/docs.py": ""}
    r = run(tree(leaked), good_op)
    check("a module reached indirectly and outside the boundary: exit 1", r.returncode == 1, (r.stdout, r.stderr))
    for f in ("tools/fabric/corpus_place.py", "tools/fabric/lint_rules/__init__.py", "tools/fabric/lint_rules/docs.py"):
        check(f"{f} named", f"{f} is in arm.py's import closure and outside" in r.stdout, r.stdout)
    check("the boundary's own modules are not named", "gh_helper.py" not in r.stdout, r.stdout)
    check("the patterns are never printed", "SENTINELPATTERN" not in r.stdout + r.stderr, r.stdout + r.stderr)

    exempt_op = operator({"boundary": {"paths": PATHS, "exempt": r"gh_helper"}})
    r = run(tree(inside), exempt_op)
    check("a closure module the exemption takes out is outside: exit 1",
          r.returncode == 1 and "tools/fabric/github/gh_helper.py" in r.stdout, (r.stdout, r.stderr))

    r = run(tree(inside), None)
    check("no operator named: exit 2, nothing judged", r.returncode == 2 and "AGENT_FABRIC_OPERATOR" in r.stderr,
          (r.returncode, r.stderr))

    bad_op = operator('{"boundary": {"paths": "SENTINELPATTERN(", ')
    r = run(tree(inside), bad_op)
    check("an unreadable arm.json: exit 2, its type only",
          r.returncode == 2 and "(JSONDecodeError)" in r.stderr and "SENTINELPATTERN" not in r.stderr,
          (r.returncode, r.stderr))
    bad_re = operator({"boundary": {"paths": "SENTINELPATTERN("}})
    r = run(tree(inside), bad_re)
    check("a pattern that does not compile: exit 2, its type only",
          r.returncode == 2 and "SENTINELPATTERN" not in r.stderr, (r.returncode, r.stderr))

    # The sentinel on the failing line itself, so a refusal that printed the error's text (e.text) would show it.
    broken = {**inside, "tools/fabric/github/gh_helper.py": "SENTINELPATTERN def (:\n"}
    r = run(tree(broken), good_op)
    check("a closure module that does not parse: exit 1, the module and the type, nothing of its text",
          r.returncode == 1 and "tools/fabric/github/gh_helper.py: SyntaxError" in r.stderr
          and "SENTINELPATTERN" not in r.stderr, (r.returncode, r.stderr))
    undecodable = tree(inside)
    with open(os.path.join(undecodable, "tools/fabric/github/gh_helper.py"), "wb") as fh:
        fh.write(b"SENTINELPATTERN = '\xff\xfe'\n")
    r = run(undecodable, good_op)
    check("a closure module that is not UTF-8: exit 1, the module and the type, nothing of its bytes",
          r.returncode == 1 and "gh_helper.py: UnicodeDecodeError" in r.stderr and "SENTINELPATTERN" not in r.stderr
          and "xff" not in r.stderr, (r.returncode, r.stderr))

    # Relative imports are followed as Python resolves them: the #925 shape again, the sibling reached by `from .`.
    relative = {**leaked, "tools/fabric/lint_rules/docs.py": "from .base import x\nfrom . import hashes\n",
                "tools/fabric/lint_rules/base.py": "", "tools/fabric/lint_rules/hashes.py": ""}
    r = run(tree(relative), good_op)
    for f in ("tools/fabric/lint_rules/base.py", "tools/fabric/lint_rules/hashes.py"):
        check(f"{f}, reached only by a relative import, named", r.returncode == 1 and f in r.stdout, (r.stdout, r.stderr))
    climbing = {**inside, "tools/fabric/github/gh_helper.py": "from ... import x\n"}
    r = run(tree(climbing), good_op)
    check("a relative import that climbs out of tools/fabric/ is refused, naming its module",
          r.returncode == 1 and "tools/fabric/github/gh_helper.py: a relative import (line 1) that leaves" in r.stderr,
          (r.returncode, r.stderr))

    # Links: CI's operator checkout sits beside the tree, so the verdict must not depend on whether a link's target
    # exists. The same refusal for a link to an existing file, a dangling one, a directory, and one inside the tree.
    secret_dir = scratch("closure-outside-")
    with open(os.path.join(secret_dir, "present.py"), "w", encoding="utf-8") as fh:
        fh.write("import decoy\n")
    cases = {
        "an existing file outside the tree": ("tools/fabric/probe.py", os.path.join(secret_dir, "present.py")),
        "a missing file outside the tree": ("tools/fabric/probe.py", os.path.join(secret_dir, "absent.py")),
        "a directory outside the tree": ("tools/fabric/probe", secret_dir),
        "a file inside the tree (an alias)": ("tools/fabric/probe.py", "corpus_place.py"),
    }
    answers: dict[str, set] = {}
    for label, (link, target) in cases.items():
        t = tree({**inside, "tools/fabric/github/gh_helper.py": "import probe.present\n",
                  "tools/fabric/decoy.py": "", "tools/fabric/corpus_place.py": ""})
        os.symlink(target, os.path.join(t, link))
        r = run(t, good_op)
        check(f"a module linked to {label}: exit 1, the link named",
              r.returncode == 1 and f"{link}: a symbolic link" in r.stderr and "decoy" not in r.stdout + r.stderr,
              (r.returncode, r.stdout, r.stderr))
        answers.setdefault(link, set()).add((r.returncode, r.stdout, r.stderr.replace(t, "<tree>")))
    check("whether a link's target exists, or is inside the tree, changes nothing in the answer",
          all(len(a) == 1 for a in answers.values()), answers)
    linked_root = tree(inside)
    os.rename(os.path.join(linked_root, "tools/fabric/github"), os.path.join(linked_root, "gh-real"))
    os.symlink(os.path.join(linked_root, "gh-real"), os.path.join(linked_root, "tools/fabric/github"))
    r = run(linked_root, good_op)
    check("arm.py reached through a linked directory: exit 1, nothing judged",
          r.returncode == 1 and "tools/fabric/github/arm.py: not a regular file of the tree" in r.stderr,
          (r.returncode, r.stderr))

    # paths is case-insensitive and exempt case-sensitive, as arm_rules.load_config compiles them: an upper-case
    # module only re.I admits, and an exemption that differs from a path only in case, which must not take it out.
    cased = {**inside, "tools/fabric/github/gh_helper.py": "import Upper\n", "tools/fabric/github/Upper.py": ""}
    cased_op = operator({"boundary": {"paths": r"^tools/fabric/(GITHUB/|guards/)", "exempt": r"upper\.py$"}})
    r = run(tree(cased), cased_op)
    check("paths matches regardless of case, exempt only in its own case: exit 0",
          r.returncode == 0 and "(6 modules)" in r.stdout, (r.returncode, r.stdout, r.stderr))

    print(f"\n{'all passed' if not fails else str(fails) + ' FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
