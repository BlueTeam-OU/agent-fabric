#!/usr/bin/env python3
"""tools/fabric/layout.py project_writers_path and fabric_writers_path (j360): the drain writers files sit where the review gate
looks for them (review_coverage.writers_files_for), the project's beside its drain report and the operator's at the root of its
field corpus. Each case fails when a path moves away from the gate's, or follows the engine instead of the operator."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
import drain_writers  # noqa: E402
import layout  # noqa: E402
import roots  # noqa: E402
from github import review_coverage  # noqa: E402


class WritersPaths(unittest.TestCase):
    def test_the_project_file_is_beside_the_report(self):
        with tempfile.TemporaryDirectory() as corpus, \
                mock.patch.object(layout, "project_memory_root", lambda project, working_copy=None: os.path.join(corpus, project)):
            path = layout.project_writers_path("acme")
            self.assertEqual(os.path.dirname(path), os.path.dirname(layout.project_report_path("acme")))
            self.assertEqual(path, os.path.join(corpus, "acme", drain_writers.NAME))

    def test_the_project_file_is_where_the_gate_looks_in_a_working_copy_corpus(self):
        with tempfile.TemporaryDirectory() as wc, \
                mock.patch.object(layout, "project_memory_root", lambda project, working_copy=None: os.path.join(wc, layout.PROJECT_MEMORY_SUBDIR)):
            rel = os.path.relpath(layout.project_writers_path("acme"), wc).replace(os.sep, "/")
        self.assertEqual(rel, "/".join([*layout.PROJECT_MEMORY_SUBDIR.split(os.sep), review_coverage.WRITERS_NAME]))

    def test_the_operator_file_follows_the_operator_root_never_the_engine(self):
        with tempfile.TemporaryDirectory() as operator, mock.patch.dict(os.environ, {roots.ENV_OPERATOR: operator}):
            path = layout.fabric_writers_path()
        self.assertEqual(path, os.path.join(operator, "memory", review_coverage.WRITERS_NAME))
        self.assertFalse(path.startswith(os.path.abspath(layout.FABRIC_ROOT) + os.sep))

    def test_one_name_for_the_writer_the_layout_and_the_gate(self):
        self.assertEqual({layout.DRAIN_WRITERS_NAME, drain_writers.NAME, review_coverage.WRITERS_NAME}, {"drain-writers.json"})


if __name__ == "__main__":
    unittest.main()
