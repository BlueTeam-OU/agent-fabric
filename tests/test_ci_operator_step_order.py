#!/usr/bin/env python3
"""The order of the steps around the operator checkout in .github/workflows/ci.yml
(docs/split/move-plan.md step D; agent-fabric ADR-045).

Past step D the job `guards-and-suites` checks out the private operator
repository's main into `.operator-main` and one step judges the branch's
authority and signatures against it with MAIN's guards. That is safe only
while the order holds, and nothing else in the tree notices when it stops:

  (a) no step before the judging step runs the branch's own code: a
      contributor's entry admits tools/ and tests/, so a python3 on them, a
      pip install (which puts the checkout first on sys.path) or `sudo
      python_pin.py` before it would run branch code beside the operator's
      checkout;
  (b) no step at all lies between that checkout and the judging step;
  (c) a step before the checkout refuses a `.operator-main` that already
      exists (file or symlink), before the probe's early `exit 0`: the
      checkout writes into the workspace, and what the branch left there
      would be read as the operator's.

The rules are checked as functions of a parsed workflow, so each one is shown
to fail on a workflow that breaks it (a good shape, then one mutation per
rule) before the real file is held to them. Plain script: prints ok/FAIL,
exit 1 on any failure. An optional argv[1] names the workflow to judge.
"""
from __future__ import annotations

import copy
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CI = os.path.join(ROOT, ".github", "workflows", "ci.yml")
JOB = "guards-and-suites"
AUTHORITY_NAME = "the branch's authority and signatures"
CHECKOUT_PATH = ".operator-main"

# Names of the repository's own top-level directories: a run: that names one
# runs, reads or builds from the branch. Taken from the tree, so a directory
# added later is covered without this file changing.
REPO_DIRS = sorted(d for d in os.listdir(ROOT)
                   if os.path.isdir(os.path.join(ROOT, d)) and d not in (".git", CHECKOUT_PATH))
# `origin/main:tools/x` is a git object of main, not the working tree.
_PATH = re.compile(r"(?<![\w/.:@-])(?:\./)?(?:%s)/" % "|".join(re.escape(d) for d in REPO_DIRS))
_PIP = re.compile(r"\bpip3?\b|-m\s+pip\b")
_SCRIPT = re.compile(r"(?:^|[;&|(]|\n)\s*(?:\./|bash\s|sh\s|source\s|\.\s)\S")


def is_checkout(step: dict) -> bool:
    return str(step.get("uses", "")).startswith("actions/checkout@")


def operator_checkout(step: dict) -> bool:
    return is_checkout(step) and (step.get("with") or {}).get("path") == CHECKOUT_PATH


def branch_code(step: dict) -> str | None:
    """Why this step runs the branch's own code, or None."""
    uses = str(step.get("uses", ""))
    if uses.startswith("./"):
        return f"local action {uses}"
    run = step.get("run")
    if not isinstance(run, str):
        return None
    for label, rx in (("a repository path", _PATH), ("pip", _PIP), ("a script", _SCRIPT)):
        found = rx.search(run)
        if found:
            return f"{label}: {found.group(0).strip()!r}"
    return None


def refuses_existing_checkout(step: dict) -> bool:
    """An unconditional run: that tests both -e and -L on the checkout path and fails
    before any early `exit 0` of the same script."""
    run = step.get("run")
    if not isinstance(run, str) or "if" in step:
        return False
    test_e = re.search(r"\[\s+-e\s+['\"]?%s['\"]?\s+\]" % re.escape(CHECKOUT_PATH), run)
    test_l = re.search(r"\[\s+-L\s+['\"]?%s['\"]?\s+\]" % re.escape(CHECKOUT_PATH), run)
    if not (test_e and test_l):
        return False
    refusal = re.search(r"\bexit\s+[1-9]", run[max(test_e.start(), test_l.start()):])
    early_ok = re.search(r"\bexit\s+0\b", run)
    return bool(refusal) and not (early_ok and early_ok.start() < min(test_e.start(), test_l.start()))


def violations(doc: dict) -> list[str]:
    steps = (doc.get("jobs", {}).get(JOB) or {}).get("steps")
    if not isinstance(steps, list):
        return [f"job {JOB} has no steps"]
    checkouts = [i for i, s in enumerate(steps) if operator_checkout(s)]
    judges = [i for i, s in enumerate(steps) if str(s.get("name", "")).startswith(AUTHORITY_NAME)]
    if len(checkouts) != 1 or len(judges) != 1:
        return [f"expected one operator checkout and one judging step, found {len(checkouts)} and {len(judges)}"]
    co, judge = checkouts[0], judges[0]
    found = []
    if judge < co:
        found.append("(b) the judging step comes before the operator checkout")
    else:
        for i in range(co + 1, judge):
            found.append(f"(b) step {i} ({steps[i].get('name', steps[i].get('uses', '?'))!r}) lies between the operator checkout and the judging step")
    for i in range(min(judge, len(steps))):
        why = branch_code(steps[i])
        if why:
            found.append(f"(a) step {i} ({steps[i].get('name', steps[i].get('uses', '?'))!r}) before the judging step runs the branch's code: {why}")
    if judge < co:
        found.append("(a) the judging step is not after the checkout, so the order cannot be judged")
    if not any(refuses_existing_checkout(s) for s in steps[:co]):
        found.append(f"(c) no unconditional step before the checkout refuses an existing {CHECKOUT_PATH}")
    return found


GOOD = yaml.safe_load(r"""
jobs:
  guards-and-suites:
    steps:
      - uses: actions/checkout@abc
        with: {fetch-depth: 0}
      - name: the timestamp proofs
        run: git fetch --no-tags origin '+refs/notes/fabric-ots:refs/notes/fabric-ots' || echo none
      - name: the operator's main
        id: operator
        run: |
          if [ -e .operator-main ] || [ -L .operator-main ]; then
            echo "::error::stale .operator-main"
            exit 1
          fi
          if git cat-file -e origin/main:operator 2>/dev/null; then
            exit 0
          fi
          echo needed=true >> "$GITHUB_OUTPUT"
      - uses: actions/checkout@abc
        with: {repository: x/y, path: .operator-main}
      - name: the branch's authority and signatures, judged by main's own guards and data
        run: /usr/bin/python3 -I "$base/tools/fabric/guards/ban_unsigned_commits.py"
      - name: no copy outlives
        if: always()
        run: rm -rf "$RUNNER_TEMP/operator-main"
      - name: pin
        run: sudo /usr/bin/python3 tools/fabric/python_pin.py install
""")


def mutate(fn):
    doc = copy.deepcopy(GOOD)
    fn(doc["jobs"][JOB]["steps"])
    return doc


def judge_below_pin(steps):
    steps.append(steps.pop(4))  # signing step moved below the pin step


def judge_below_pin_swap(steps):
    steps[4], steps[6] = steps[6], steps[4]


def step_between(steps):
    steps.insert(4, {"name": "inserted", "run": "echo hi"})


def no_refusal(steps):
    steps[2]["run"] = steps[2]["run"].replace("[ -e .operator-main ] || [ -L .operator-main ]", "false")


def pip_before(steps):
    steps.insert(1, {"name": "deps", "run": "python3 -m pip install -r requirements.txt"})


def refusal_after_early_exit(steps):
    run = steps[2]["run"]
    head, tail = run.split("if git cat-file", 1)
    steps[2]["run"] = "if git cat-file" + tail + "\n" + head


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(("ok   " if good else "FAIL ") + label + (f"\n     {detail}" if detail and not good else ""))
        fails += not good

    # Positive control first: the rules accept a workflow of the right shape.
    base = violations(GOOD)
    # GOOD's trailing `pin` step is after the judge and may run branch code.
    check("control: the right shape has no violation", base == [], "; ".join(base))

    def fails_with(label: str, doc: dict, tag: str) -> None:
        got = violations(doc)
        check(label, any(v.startswith(tag) for v in got), "; ".join(got) or "no violation")

    fails_with("mutation: the signing step moved below the python pin step -> (a)",
               mutate(judge_below_pin_swap), "(a)")
    fails_with("mutation: the signing step moved to the end -> (a)/(b)",
               mutate(judge_below_pin), "(")
    fails_with("mutation: a step inserted between checkout and the judging step -> (b)",
               mutate(step_between), "(b)")
    fails_with("mutation: the .operator-main refusal removed -> (c)",
               mutate(no_refusal), "(c)")
    fails_with("mutation: a pip install before the judging step -> (a)", mutate(pip_before), "(a)")
    fails_with("mutation: the refusal placed after the probe's early exit 0 -> (c)",
               mutate(refusal_after_early_exit), "(c)")

    def conditional(steps):
        steps[2]["if"] = "github.event_name == 'push'"
    fails_with("mutation: the refusal made conditional -> (c)", mutate(conditional), "(c)")

    def only_e(steps):
        steps[2]["run"] = steps[2]["run"].replace(" || [ -L .operator-main ]", "")
    fails_with("mutation: the refusal tests -e alone, not a dangling symlink -> (c)", mutate(only_e), "(c)")

    # The detector's own cases: each class of branch code, and what is not.
    for label, step in (
            ("python3 on tools/", {"run": "python3 tools/x.py"}),
            ("python3 on tests/", {"run": "/usr/bin/python3 -I tests/run.py"}),
            ("pip install", {"run": "pip install foo"}),
            ("sudo python_pin.py", {"run": "sudo /usr/bin/python3 tools/fabric/python_pin.py install"}),
            ("a sourced script", {"run": "source ./env.sh"}),
            ("a local action", {"uses": "./.github/actions/x"})):
        check(f"branch_code sees {label}", branch_code(step) is not None)
    for label, step in (
            ("git fetch", {"run": "git fetch --no-tags origin '+refs/notes/fabric-ots:refs/notes/fabric-ots'"}),
            ("git cat-file on a main object", {"run": "git cat-file -e origin/main:policies/authority.json"}),
            ("git archive of main's tools", {"run": "git cat-file -e origin/main:tools/fabric"}),
            ("a third-party action", {"uses": "actions/setup-node@abc"})):
        check(f"branch_code passes {label}", branch_code(step) is None)

    path = sys.argv[1] if len(sys.argv) > 1 else CI
    with open(path, encoding="utf-8") as f:
        real = yaml.safe_load(f)
    got = violations(real)
    check(f"{os.path.relpath(path, ROOT) if path.startswith(ROOT) else path}: the operator steps are in order",
          got == [], "\n     ".join(got))

    print("all passed" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
