#!/usr/bin/env python3
"""tools/fabric/github/writers_guard.py holds copies of what the engine owns (j344), so that arm.py's import closure stays inside the
boundary: each case holds one copy equal to its original, and the closure case holds review_coverage off the engine modules the copies
stand for. A copy that drifts, or an import that comes back directly or through another module, is red here."""
from __future__ import annotations

import ast
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
import corpus_place  # noqa: E402
import layout  # noqa: E402
from assembler.slices import decode_scalar, parse_slice  # noqa: E402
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
    # a heading inside a terminated frontmatter block is no section, and a block that never closes is no frontmatter
    "---\nname: x\n## InFront\n---\n## Body\n",
    "---\nname: x\n## InFront\n---",
    "---\r\nname: x\r\n---\r\n## Crlf\r\n",
    # frontmatter parse_slice cannot take: a list item under a scalar key, an origin continuation with no mapping
    "---\ntags: x\n  - y\n---\n## A\nbody\n",
    "---\norigin: x\n    k: v\n---\n## A\n",
    "---\norigin:\n  - plain\n    k: v\n---\n## A\n",
    "---\norigin:\n  - agent: a\n    host: h\n---\n## A\n",
    "---\nk: v\n  - item\n---\n## A\n",
    "---\nk:\n  - item\n---\n## A\n",
    # a quoted empty value is empty to parse_slice (decode_scalar): the indented line continues no mapping, and the file is a slice
    '---\norigin: ""\n    k: v\n---\n## A\n',
    '---\norigin: ""\n  - agent: a\n---\n## A\n',
    '---\norigin: "x"\n    k: v\n---\n## A\n',
    '---\ntags: ""\n  - y\n---\n## A\n',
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

    def test_decode_scalar(self):
        for text in ("", "  x ", '""', '"a\\"b"', '"unterminated', "'q'", '"\\u00e9"'):
            with self.subTest(text=text):
                self.assertEqual(wg.decode_scalar(text), decode_scalar(text))

    def test_sections(self):
        """The copy answers as parse_slice does: the same headings, or SliceUnreadable where parse_slice raises."""
        unreadable = 0
        for text in SLICES:
            with self.subTest(text=text):
                try:
                    want = set(parse_slice(text)[1])
                except (AttributeError, TypeError):
                    unreadable += 1
                    with self.assertRaises(wg.SliceUnreadable):
                        wg.section_headings(text)
                else:
                    self.assertEqual(wg.section_headings(text), want)
        self.assertGreaterEqual(unreadable, 5, "the positive control: parse_slice raises on some of the cases")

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


class Gate(unittest.TestCase):
    """writers_problem through a real repository: a slice the assembler cannot read is a reason, never a pass, and a readable one passes."""

    def problem(self, slice_text: str) -> str:
        with tempfile.TemporaryDirectory() as repo:
            env = {"PATH": os.environ["PATH"], "HOME": repo, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                   "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
            Path(repo, "s.md").write_text(slice_text, encoding="utf-8")
            Path(repo, "w.json").write_text('{"s.md#A": {"agent": "dev-1", "host": "h1", "observed": "2026-12-24"}}', encoding="utf-8")
            for argv in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "x"]):
                subprocess.run(["git", "-C", repo, *argv], check=True, env=env, capture_output=True, timeout=60)
            head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], check=True, env=env, capture_output=True, text=True, timeout=60).stdout.strip()
            return review_coverage.writers_problem(repo, head, "w.json")

    def test_a_readable_slice_passes(self):
        self.assertEqual(self.problem("---\nname: x\n---\n## A\nbody\n"), "")

    def test_a_slice_the_assembler_cannot_read_is_a_reason(self):
        self.assertIn("is no slice", self.problem("---\ntags: x\n  - y\n---\n## A\nbody\n"))

    def test_a_heading_inside_frontmatter_is_no_section(self):
        self.assertIn("no `## A` section", self.problem("---\nname: x\n## A\n---\n## B\n"))


class Closure(unittest.TestCase):
    ENGINE = os.path.join(HERE, "tools", "fabric")
    BANNED = ("corpus_place", "layout", "lint_rules", "assembler", "gzcoord")

    def closure(self, start: str) -> set[str]:
        """Every module `start` imports, directly or through another, on the two roots arm.py puts on sys.path."""
        roots_ = (self.ENGINE, os.path.join(self.ENGINE, "github"))

        def find(dotted: str) -> str | None:
            for root in roots_:
                base = os.path.join(root, *dotted.split("."))
                for cand in (base + ".py", os.path.join(base, "__init__.py")):
                    if os.path.isfile(cand):
                        return cand
            return None

        seen: set[str] = set()
        todo = [start]
        while todo:
            f = todo.pop()
            if f in seen:
                continue
            seen.add(f)
            for node in ast.walk(ast.parse(Path(f).read_text(encoding="utf-8"), f)):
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
        return {os.path.relpath(f, self.ENGINE) for f in seen}

    def test_review_coverage_reaches_none_of_what_the_copies_stand_for(self):
        found = self.closure(os.path.join(self.ENGINE, "github", "review_coverage.py"))
        self.assertIn(os.path.join("github", "writers_guard.py"), found, "the walk sees the lazy imports")
        self.assertEqual({f for f in found if f.split(os.sep)[0].split(".")[0] in self.BANNED}, set())

    def test_the_module_imports_no_engine_module(self):
        tree = ast.parse(Path(wg.__file__).read_text(encoding="utf-8"))
        imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        self.assertLessEqual(imported, {"__future__", "json", "re"})


if __name__ == "__main__":
    unittest.main()
