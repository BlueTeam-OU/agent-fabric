#!/usr/bin/env python3
"""contributors.committed_authority, the keyboard fence's read of policies/authority.json (ADR-018 §5 rule 8), in
both layouts of docs/split/move-plan.md: the engine's operator/ at HEAD (steps B to D), and the operator a
repository of its own (after step D), where HEAD keeps no authority.json and reading "" would refuse every
contributor commit as "not a contributor" without a word (precondition 6). Fixture repositories only; the
login's home is a temporary directory, never the live operator clone."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import types
from contextlib import redirect_stderr

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from guards import contributors as co  # noqa: E402
from instance_fixtures import nested_fabric, split_fabric  # noqa: E402

ENTRY = {"role": "python-dev", "paths": ["tools/"], "excluding": []}
AUTHORITY = json.dumps({"role_definitions": {"role": "fabric-coordinator", "holders": []}, "contributors": [ENTRY]})
_POINTING = ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")


class _Env:
    """Within the block: cwd `where`, no AGENT_FABRIC_* or repository-pointing GIT_* but `extra`, and
    contributors' password database answering `home` for the login."""

    def __init__(self, where: str, home: str, extra: dict[str, str] | None = None) -> None:
        self.where, self.home, self.extra = where, home, extra or {}

    def __enter__(self):
        self.cwd, self.env, self.pwd = os.getcwd(), dict(os.environ), co.pwd
        for k in list(os.environ):
            if k.startswith("AGENT_FABRIC_") or k in _POINTING:
                del os.environ[k]
        os.environ.update(self.extra)
        co.pwd = types.SimpleNamespace(getpwuid=lambda uid: types.SimpleNamespace(pw_dir=self.home))
        os.chdir(self.where)
        return self

    def __exit__(self, *exc) -> None:
        os.chdir(self.cwd)
        os.environ.clear()
        os.environ.update(self.env)
        co.pwd = self.pwd


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    with tempfile.TemporaryDirectory() as tmp:
        nested = nested_fabric(tmp, {"policies/authority.json": AUTHORITY})
        with _Env(nested, os.path.join(tmp, "nowhere")):
            check("nested: HEAD's operator/policies/authority.json is read", co.committed_authority() == AUTHORITY)
            check("nested: python-dev is a contributor there", "python-dev" in co.contributors_of(co.committed_authority()))

        engine, home, clone = split_fabric(os.path.join(tmp, "split"), {"policies/authority.json": AUTHORITY})
        with _Env(engine, home):
            try:
                got = co.committed_authority()
            except co.AuthorityUnreadable as e:
                got = e
            check("split: the engine without operator/ reads the operator clone's main", got == AUTHORITY, got)
        with _Env(engine, os.path.join(tmp, "nowhere"), {"AGENT_FABRIC_OPERATOR_GIT": clone}):
            check("split: ...and the checkout AGENT_FABRIC_OPERATOR_GIT names", co.committed_authority() == AUTHORITY)
        with _Env(engine, os.path.join(tmp, "nowhere")):
            try:
                co.committed_authority()
                check("split: no operator to read refuses, never reads as no entry", False)
            except co.OperatorUnreadable as e:
                check("split: no operator to read refuses, never reads as no entry", "nowhere" in str(e), e)
            err = io.StringIO()
            with redirect_stderr(err):
                rc = co.main(["hook", engine, "python-dev"])
            check("split: the hook then refuses, exit 1, and says why (not exit 3, 'not a contributor')",
                  rc == 1 and "operator" in err.getvalue(), (rc, err.getvalue()))

        # A managed project, no engine: its own HEAD, and no authority there is "" as it always was.
        project = os.path.join(tmp, "project")
        os.makedirs(project)
        subprocess.run(["git", "-C", project, "init", "-q", "-b", "main"], check=True, capture_output=True)
        with _Env(project, os.path.join(tmp, "nowhere")):
            check("a repository with no commit and no engine: '' as before", co.committed_authority() == "")
    print(f"\n{'FAILED' if fails else 'passed'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
