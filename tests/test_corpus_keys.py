#!/usr/bin/env python3
"""A project's corpus kept in the operator (agent-fabric ADR-075) keeps every key and every judgement it had in the
working copy: drain-report keys (assembler core.report_rel, report_candidates, report_canonical) and index links
(layout.link_rel), and the readers that inferred a corpus's tree or project from its path (memory_check.tree_of,
own_project_of and check; assembler links' records and report keys; anchorkeep.corpus_of).

Each case names the operator it builds in AGENT_FABRIC_OPERATOR (ADR-045 rule 3); the ids are fixtures."""
from __future__ import annotations

import json
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402
own_instance_tree()
import corpus_place  # noqa: E402
import layout  # noqa: E402
import memory_check  # noqa: E402
import roots  # noqa: E402
from assembler import anchorkeep, core, links, report  # noqa: E402

PID = "fixture-pub"
FAILS = 0


def check(label: str, good: bool, detail: object = "") -> None:
    global FAILS
    print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
    FAILS += not good


def write(path: str, text: str) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


SLICE = """---
role: role-a
class: solution
description: a fixture slice
---

## The tool

Built in `src/tool.py`.

*Anchors: `src/tool.py::def tool`*

*Observed 2026-12-01 (role-a)*

*References: ADR-001, ADR-002*
"""


def main() -> int:
    saved = os.environ.get(roots.ENV_OPERATOR)
    with tempfile.TemporaryDirectory() as tmp:
        op = os.path.join(tmp, "operator")
        os.environ[roots.ENV_OPERATOR] = op
        wc = os.path.join(tmp, "ws", "pub")
        write(roots.projects_registry(root=op), json.dumps({"projects": {PID: {"memory": corpus_place.operator_value(PID)}}}))
        write(corpus_place.pointer_file(wc), corpus_place.pointer_line(PID) + "\n")
        write(os.path.join(wc, "src", "tool.py"), "def tool():\n    pass\n")
        write(os.path.join(wc, "docs", "adr", "ADR-001-own.md"), "# ADR-001 — x\n")
        corpus = roots.project_memory(PID)
        slice_file = write(os.path.join(corpus, "role-a", "solution", "tool.md"), SLICE)
        key = ".agent-fabric/memory/role-a/solution/tool.md"
        try:
            print("drain-report keys (assembler core)")
            for lay in (layout, core.layout):
                lay.set_working_copy(PID, None)
            check("a slice of the operator-held corpus keys as its logical name, no working copy known",
                  core.report_rel(slice_file, PID) == key, core.report_rel(slice_file, PID))
            core.layout.set_working_copy(PID, wc)
            check("…and with the working copy known, still the logical name, never operator/projects/…",
                  core.report_rel(slice_file, PID) == key, core.report_rel(slice_file, PID))
            check("the key resolves to the operator's file first",
                  core.report_files(PID, key)[0] == slice_file, core.report_files(PID, key))
            check("report_canonical keeps the key", report.report_canonical(PID, key) == key, report.report_canonical(PID, key))
            check("the report path is the corpus's", core.layout.project_report_path(PID) == os.path.join(corpus, "last-drain-report.json"))

            print("the index link")
            label = f"{layout.OPERATOR_LINK_PREFIX}/projects/{PID}/memory/role-a/solution/tool.md"
            check("a drain renders it through the operator's clone", core.layout.link_rel(slice_file, PID) == label,
                  core.layout.link_rel(slice_file, PID))

            print("the tree a moved corpus is judged in")
            layout.set_working_copy(PID, wc)
            check("memory_check.tree_of: the project's working copy", memory_check.tree_of(corpus) == wc, memory_check.tree_of(corpus))
            check("own_project_of: a project corpus, as a working copy's is", memory_check.own_project_of(corpus, None) is None)
            rows = memory_check.check(corpus, wc)
            verdicts = [r["verdict"] for r in rows]
            check("its anchors are judged in the working copy, not projects/<id>/", "stale-hard" not in verdicts, rows)
            layout.set_working_copy(PID, None)
            check("with no working copy known there is no tree", memory_check.tree_of(corpus) is None)
            core.layout.set_working_copy(PID, None)

            class Args:
                checkouts: dict = {}
            run = core.Run(args=Args(), project=PID)
            check("anchorkeep judges nothing without the project's checkout",
                  anchorkeep.verdict(run, "src/tool.py::def tool", slice_file, {}, memory_check.History()) == "unchecked")
            core.layout.set_working_copy(PID, wc)
            check("…and with it, the anchor resolves (control)",
                  anchorkeep.verdict(run, "src/tool.py::def tool", slice_file, {}, memory_check.History()) in anchorkeep.RESOLVES)

            print("links: report keys and the project's own records")
            rows = links.unresolved_links([key], [wc, layout.FABRIC_ROOT], layout.FABRIC_ROOT, corpus, [], set())
            records = sorted(r["target"] for r in rows if r["why"] == links.NO_SUCH_RECORD)
            check("a logical key is found in the operator-held corpus and its records read in the working copy",
                  records == ["ADR-002"], rows)
            core.layout.set_working_copy(PID, None)
            rows = links.unresolved_links([key], [layout.FABRIC_ROOT], layout.FABRIC_ROOT, corpus, [], set())
            check("with no checkout of the project a cited record is unknown, not missing",
                  not [r for r in rows if r["why"] == links.NO_SUCH_RECORD], rows)
            core.layout.set_working_copy(PID, wc)
            rows = links.unresolved_links([key], [wc], layout.FABRIC_ROOT, corpus, [], set(), project_tree=wc)
            check("a caller's own tree is taken as given", sorted(r["target"] for r in rows if r["why"] == links.NO_SUCH_RECORD) == ["ADR-002"], rows)
        finally:
            if saved is None:
                os.environ.pop(roots.ENV_OPERATOR, None)
            else:
                os.environ[roots.ENV_OPERATOR] = saved
    print(f"test_corpus_keys: {'FAILED ' + str(FAILS) if FAILS else 'ok'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
