#!/usr/bin/env python3
"""fabric-project import (tools/fabric/project.py) and where a new project's corpus lives (agent-fabric ADR-075): the entry
never takes `memory` from its --like sibling, whose operator form names the sibling's own id; --corpus operator declares
`projects/<new id>/memory`. Pure: build_entry and the parser, no tree."""
from __future__ import annotations

import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402
own_instance_tree()
import corpus_place  # noqa: E402
import project as pj  # noqa: E402

FAILS = 0
ARGV = ["--id", "fixture-new", "--like", "fixture-old", "--client", "c", "--default-branch", "main", "--license", "MIT"]


def check(label: str, good: bool, detail: object = "") -> None:
    global FAILS
    print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
    FAILS += not good


def main() -> int:
    like = {"client": "c", "memory": corpus_place.operator_value("fixture-old"), "license": "MIT"}
    args = pj.parser().parse_args(ARGV)
    entry = pj.build_entry(like, args, "2026-12-20")
    check("a sibling in the operator form gives the new project the default, not the sibling's id",
          entry["memory"] == corpus_place.DEFAULT, entry)
    args = pj.parser().parse_args([*ARGV, "--corpus", "operator"])
    entry = pj.build_entry(like, args, "2026-12-20")
    check("--corpus operator declares the new project's own operator form",
          entry["memory"] == corpus_place.operator_value("fixture-new"), entry)
    check("…a value the registry reader takes as the operator form",
          corpus_place.registry_form(entry, "fixture-new") == corpus_place.OPERATOR)
    print(f"test_project_corpus: {'FAILED ' + str(FAILS) if FAILS else 'ok'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
