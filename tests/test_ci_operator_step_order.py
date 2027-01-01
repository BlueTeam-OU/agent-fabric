#!/usr/bin/env python3
"""A change tripwire on .github/workflows/ci.yml (docs/split/move-plan.md step D;
agent-fabric ADR-045).

Past step D the job `authority` checks out the private operator
repository's main into `.operator-main`, and one step judges the branch's
authority, signatures and size against it with MAIN's guards. That is safe only while
the workflow keeps three rules:

  (a) the job `authority` is the only one that references OPERATOR_DEPLOY_KEY,
      and none of its steps, before the judging step or after it, runs the
      branch's own code: no command, action, environment, shell or container
      that the branch's tree can supply or steer, on the step, the job or the
      workflow. A secret a job references is the whole job's, so a step after
      the operator's checkout is gone could still reach the key (A 2026-12-25,
      agent-fabric ADR-045 rule 7);
  (b) no step lies between the operator checkout and the judging step;
  (c) a step before that checkout refuses, unconditionally and before any early
      `exit 0`, a `.operator-main` that already exists (file, directory or
      symlink): the checkout writes into the workspace, and what the branch
      left there would be read as the operator's.

This file does not judge those rules. It holds the sha256 of ci.yml as it stood
when it was last read against them, and fails when the file is anything else.
Whoever changes ci.yml reads the change against (a) to (c) and moves PINNED in
the same commit, so the review of that range sees the workflow and the pin move
together; .github/ is fabric-coordinator's alone to commit, Dependabot's action
bumps apart (policies/AUTHORITY.md), so that is one author, not every branch.

Why the whole file, and why no reading of it: a key anywhere in the workflow
(a job's or the workflow's `env:`, `defaults:`, `container:`) changes what the
steps before the judge run, so any narrower cut has to parse YAML, and judging
the steps' shell from here has to parse bash. A scanner of both stood here
first; each review found another spelling it let through. Equality with a read
text has no spelling to get past, at the cost of a pin to move on every change.

Plain script: prints ok/FAIL, exit 1 on any failure.
"""
from __future__ import annotations

import hashlib
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CI = os.path.join(ROOT, ".github", "workflows", "ci.yml")

# sha256 of ci.yml's bytes as last read against rules (a) to (c) above.
PINNED = "40d7636f01804136a36d6985ce37b356b1ea8838c4809efe97d9cefbf97eb575"

RULES = """\
  (a) the job `authority` alone references OPERATOR_DEPLOY_KEY, and no step of it, before or after the step
      "the branch's authority, signatures and size", runs the branch's own code
      (command, action, env, shell, container; step, job and workflow level);
  (b) no step between the `.operator-main` checkout and that step;
  (c) a step before that checkout refuses an existing `.operator-main`, unconditionally,
      before any early exit 0."""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_of(path: str) -> str:
    # Bytes, not text: a text read would fold line endings before the digest sees them.
    with open(path, "rb") as f:
        return digest(f.read())


def unchanged(path: str) -> bool:
    return digest_of(path) == PINNED


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"{'ok  ' if good else 'FAIL'} {label}")
        if not good:
            fails += 1
            if detail:
                print(detail)

    with open(CI, "rb") as f:
        real = f.read()
    if not real:
        # Every alteration below needs a byte to change; an empty ci.yml is itself the failure.
        check(".github/workflows/ci.yml has content", False, "     ci.yml is empty.")
        print(f"{fails} FAILED")
        return 1
    middle = len(real) // 2
    # Each altered copy goes through the same read and digest as ci.yml, from a
    # file: a read of a prefix, of a suffix (skipping leading bytes), of stripped
    # or of newline-folded text, or a digest of any of those, would pass one of these.
    with tempfile.TemporaryDirectory() as tmp:
        for label, altered in (
                ("a byte added at the end", real + b"\n"),
                ("a byte added at the start", b"#" + real),
                ("whitespace added at the start", b" \n" + real),
                ("a byte changed at the start", bytes([real[0] ^ 1]) + real[1:]),
                ("a byte changed at the end", real[:-1] + bytes([real[-1] ^ 1])),
                ("a byte dropped in the middle", real[:middle] + real[middle + 1:]),
                ("line endings changed", real.replace(b"\n", b"\r\n")),
                ("an empty file", b"")):
            path = os.path.join(tmp, "ci.yml")
            with open(path, "wb") as f:
                f.write(altered)
            check(f"ci.yml with {label} is refused", not unchanged(path))

    check(".github/workflows/ci.yml is the text last read against the operator-step rules", unchanged(CI),
          f"     ci.yml changed since it was read against these rules:\n{RULES}\n"
          f"     Read the change against them (git diff origin/main -- .github/workflows/ci.yml), and if they hold,\n"
          f"     set PINNED in tests/test_ci_operator_step_order.py to {digest_of(CI)} in the same commit.")

    print("all passed" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
