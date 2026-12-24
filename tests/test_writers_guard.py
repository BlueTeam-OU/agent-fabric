#!/usr/bin/env python3
"""tools/fabric/github/writers_guard.py holds copies of what the engine owns (j344), so that arm.py's import closure stays inside the
boundary: each case holds one copy equal to its original, and the closure case holds review_coverage off the engine modules the copies
stand for. A copy that drifts, or an import that comes back, is red here."""
from __future__ import annotations

import ast
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
import corpus_place  # noqa: E402
import layout  # noqa: E402
from assembler.slices import parse_slice  # noqa: E402
from gzcoord.carrier import roster  # noqa: E402
from lint_rules import docs  # noqa: E402
from github import review_coverage, writers_guard as wg  # noqa: E402

SLICES = (
    "",
    "## A\nbody\n## B\n",
    "---\nname: x\nmetadata:\n  a: b\n---\n## Heading one \nx\n\n## Two\n",
    "---\nname: x\n---\n\n## Late\n",
    "no frontmatter\n## Only\ntext ## not a heading\n",
    "---\nunterminated\n## Hidden\n",
    "## Same\none\n## Same\ntwo\n",
    "# H1\n### H3\n## \n##Nospace\n  ## indented\n",
)
ENTRIES = (None, {}, {"memory": None}, {"memory": ".agent-fabric/memory"}, {"memory": "projects/acme/memory"},
           {"memory": "projects/other/memory"}, {"memory": ""}, {"memory": 3}, "str", [])


class Parity(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(wg.OPERATOR_PROJECT_ID, docs.OPERATOR_PROJECT_ID)
        self.assertEqual(wg.HOST_RE.pattern, roster.HOST_RE.pattern)
        self.assertEqual(wg.HOST_RE.flags, roster.HOST_RE.flags)
        self.assertEqual(wg.LOGIN_RE.pattern, roster.LOGIN_RE.pattern)
        self.assertEqual(wg.LOGIN_RE.flags, roster.LOGIN_RE.flags)
        self.assertEqual(wg.DEFAULT_MEMORY, corpus_place.DEFAULT)
        self.assertEqual((wg.WORKING_COPY, wg.OPERATOR), (corpus_place.WORKING_COPY, corpus_place.OPERATOR))
        self.assertEqual(wg.PROJECT_MEMORY_SEGMENTS, tuple(layout.PROJECT_MEMORY_SUBDIR.split(os.sep)))

    def test_sections(self):
        for text in SLICES:
            with self.subTest(text=text):
                self.assertEqual(wg.section_headings(text), set(parse_slice(text)[1]))

    def test_registry_form(self):
        for entry in ENTRIES:
            with self.subTest(entry=entry):
                try:
                    want = corpus_place.registry_form(entry, "acme")
                except corpus_place.Misdeclared:
                    with self.assertRaises(wg.Misdeclared):
                        wg.registry_form(entry, "acme")
                else:
                    self.assertEqual(wg.registry_form(entry, "acme"), want)


class Closure(unittest.TestCase):
    def test_review_coverage_imports_none_of_what_the_copies_stand_for(self):
        path = os.path.join(HERE, "tools", "fabric", "github", "review_coverage.py")
        names: set[str] = set()
        for node in ast.walk(ast.parse(open(path, encoding="utf-8").read())):
            if isinstance(node, ast.Import):
                names.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module)
        banned = {"corpus_place", "layout", "lint_rules", "assembler", "gzcoord"}
        self.assertEqual({n for n in names if n.split(".")[0] in banned}, set())
        self.assertTrue(hasattr(review_coverage, "writers_problem"))

    def test_the_module_imports_no_engine_module(self):
        tree = ast.parse(open(wg.__file__, encoding="utf-8").read())
        imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        self.assertLessEqual(imported, {"__future__", "re"})


if __name__ == "__main__":
    unittest.main()
