#!/usr/bin/env python3
"""tools/fabric/drain_writers.py for a project whose corpus the operator holds (agent-fabric ADR-075, j360 finding 2).

Its writers file is committed in the operator repository, where a key is a path of that repository: the report spells the project's
keys `.agent-fabric/memory/<path>`, which no tree there holds, so the gate (review_coverage.writers_problem) would refuse every one.
The file therefore keeps `projects/<id>/memory/<path>` and `read` gives the report's spelling back. A project whose corpus is its own
keeps the report's spelling in both directions. Each case fails when a key is left unrebased, rebased the wrong way, or rebased for a
project that is not operator-held."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
import corpus_place  # noqa: E402
import drain_writers  # noqa: E402
from assembler import core  # noqa: E402
from github import review_coverage  # noqa: E402

WRITER = {"agent": "dev-01", "host": "hostA", "observed": "2026-09-18"}


def where(root: str, form: str) -> SimpleNamespace:
    """A layout that keeps `project`'s corpus under root/<project>/ and says it is held in `form`."""
    return SimpleNamespace(
        project_memory_place=lambda project, working_copy=None: (os.path.join(root, project), form),
        project_writers_path=lambda project: os.path.join(root, project, drain_writers.NAME),
        fabric_writers_path=lambda: os.path.join(root, "operator-memory", drain_writers.NAME))


def stored(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


class Held(unittest.TestCase):
    def test_an_operator_held_projects_keys_are_stored_as_paths_of_the_operator_repository_and_read_back_as_the_report_spells_them(self):
        with tempfile.TemporaryDirectory() as root:
            w = where(root, corpus_place.OPERATOR)
            writers = {".agent-fabric/memory/alpha/solution/x.md#Heading": WRITER,
                       "operator/memory/shared/y.md#Other": WRITER,
                       "docs/elsewhere.md#Outside the corpus": WRITER}
            drain_writers.write("acme", writers, w)
            self.assertEqual(sorted(stored(w.project_writers_path("acme"))),
                             ["docs/elsewhere.md#Outside the corpus", "projects/acme/memory/alpha/solution/x.md#Heading"],
                             "the corpus's keys are rebased, one that is not under the corpus is left as it is, an operator/ key goes to the operator's file")
            self.assertEqual(sorted(stored(w.fabric_writers_path())), ["memory/shared/y.md#Other"])
            got, why = drain_writers.read("acme", None, w)
            self.assertEqual((why, got), (None, writers), "read gives the report's spelling back")

    def test_a_project_whose_corpus_is_its_own_keeps_the_reports_spelling(self):
        with tempfile.TemporaryDirectory() as root:
            w = where(root, corpus_place.WORKING_COPY)
            drain_writers.write("acme", {".agent-fabric/memory/alpha/solution/x.md#Heading": WRITER}, w)
            self.assertEqual(list(stored(w.project_writers_path("acme"))), [".agent-fabric/memory/alpha/solution/x.md#Heading"])
            self.assertEqual(drain_writers.read("acme", None, w)[0], {".agent-fabric/memory/alpha/solution/x.md#Heading": WRITER})

    def test_the_prefix_is_the_registrys_corpus_for_that_project_only(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(drain_writers.corpus_prefix("acme", where(root, corpus_place.OPERATOR)), "projects/acme/memory/")
            self.assertEqual(drain_writers.corpus_prefix("other", where(root, corpus_place.OPERATOR)), "projects/other/memory/")
            self.assertIsNone(drain_writers.corpus_prefix("acme", where(root, corpus_place.WORKING_COPY)))

    def test_a_report_written_before_the_split_is_read_in_its_own_spelling_for_an_operator_held_project(self):
        with tempfile.TemporaryDirectory() as root:
            w = where(root, corpus_place.OPERATOR)
            older = {".agent-fabric/memory/alpha/solution/old.md#Old": WRITER}
            got, why = drain_writers.read("acme", {"section_writers": older}, w)
            self.assertEqual((why, got), (None, older), "the legacy key is the report's own spelling and is not rebased")


class Whole(unittest.TestCase):
    def test_a_legacy_writer_left_short_is_not_carried_into_the_file_and_a_whole_one_is(self):
        with tempfile.TemporaryDirectory() as root:
            w = where(root, corpus_place.WORKING_COPY)
            legacy = {"a.md#Whole": WRITER, "b.md#No date": {"agent": "dev-01", "host": "hostA"},
                      "c.md#Placeholder host": {"agent": "dev-01", "host": "unknown", "observed": "2026-09-18"},
                      "d.md#Extra": dict(WRITER, extra="x")}
            got, why = drain_writers.read("acme", {"section_writers": legacy}, w)
            self.assertEqual((why, got), (None, {"a.md#Whole": WRITER}))

    def test_the_placeholder_host_is_one_word_for_the_assembler_the_writers_file_and_the_gate(self):
        self.assertEqual({core.UNKNOWN_HOST, drain_writers.UNKNOWN_HOST, review_coverage.UNKNOWN_HOST}, {"unknown"})


if __name__ == "__main__":
    unittest.main()
