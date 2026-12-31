#!/usr/bin/env python3
"""tools/fabric/memory_check.py (bin/fabric-memory-check): a curated slice's
cited paths, checked against the tree they belong to. Every case builds its
own corpus and tree in a scratch directory and runs the real command line
with a minimal environment; nothing reads the checkout's memory/."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import memory_check  # noqa: E402

sys.path.insert(0, os.path.join(HERE, "tests"))
from engine_copy import engine_copy  # noqa: E402

TOOL = os.path.join(HERE, "tools", "fabric", "memory_check.py")


class FixtureEngine:
    """A copy of the code to stand as the engine of a case (ADR-045 rule 1: the engine is the tree the tool runs from,
    never AGENT_FABRIC_ROOT). The code is copied once per class and byte-compiled there; each case gets a copy of that
    copy, at the path its sibling lookups name (`agent-fabric` beside the tree), with the .pyc files valid: a copy of
    the source per case would pay a cold compile in every tool run."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.engine_base = tempfile.mkdtemp(prefix="memcheck-engine-")
        cls.addClassCleanup(shutil.rmtree, cls.engine_base, True)
        cls.engine_template = engine_copy(os.path.join(cls.engine_base, "template"), only=("tools/fabric/", "runtime/"))
        subprocess.run([sys.executable, "-m", "compileall", "-q", os.path.join(cls.engine_template, "tools", "fabric")],
                       check=True, timeout=120, stdout=subprocess.DEVNULL)

    def use_engine(self, path: str) -> str:
        return shutil.copytree(self.engine_template, path, symlinks=True)


def tool_of(engine: str) -> str:
    return os.path.join(engine, "tools", "fabric", "memory_check.py")
BIN = os.path.join(HERE, "bin", "fabric-memory-check")
FRONT = '---\nrole: "r"\nclass: {klass}\ntopic: "t"\n{origin}---\n\n'


def slice_text(*sections: tuple[str, str], klass: str = "domain", origins: tuple[tuple[str, str], ...] = ()) -> str:
    origin = "origin:\n" + "".join(f'  - project: "{p}"\n    working_copy: "{w}"\n' for p, w in origins) if origins else ""
    return FRONT.format(klass=klass, origin=origin) + "\n".join(f"## {h}\n\n{b}\n" for h, b in sections)


class Tree(unittest.TestCase):
    """A fabric-shaped checkout: tools/, docs/, a memory/ corpus, and a sibling."""

    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="memcheck-")
        self.addCleanup(shutil.rmtree, self.base, True)
        self.tree = os.path.join(self.base, "agent-fabric")
        self.corpus = os.path.join(self.tree, "memory")
        for rel in ("tools/fabric/layout.py", "docs/adr/ADR-001.md", "runtime/x.sh"):
            self.write(rel, "x\n")
        os.makedirs(os.path.join(self.corpus, "domains", "d", "domain"))

    def write(self, rel, text, root=None):
        path = os.path.join(root or self.tree, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def slice(self, name, *sections, klass="domain", origins=()):
        return self.write(f"memory/domains/d/domain/{name}.md", slice_text(*sections, klass=klass, origins=origins))

    def run_cli(self, *args, entry=None, env=None):
        e = {"PATH": "/usr/bin:/bin", **(env or {})}
        argv = [entry or sys.executable, *([] if entry else [TOOL]), *args]
        return subprocess.run(argv, capture_output=True, text=True, env=e, timeout=60, stdin=subprocess.DEVNULL, check=False)

    def report(self, *args):
        r = self.run_cli(self.corpus, "--json", *args)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r)
        return json.loads(r.stdout)

    def verdicts(self, *args):
        return {(s["slice"].rsplit("/", 1)[-1], s["heading"]): s["verdict"] for s in self.report(*args)["sections"]}


class Verdicts(Tree):
    def test_a_gone_path_is_stale_hard_an_existing_one_fresh_no_path_no_anchor(self):
        self.slice("a", ("gone", "see `tools/fabric/deleted.py`"), ("here", "see `tools/fabric/layout.py` and docs/adr/ADR-001.md"),
                   ("prose", "nothing cited, only prose"))
        self.assertEqual(self.verdicts(), {("a.md", "gone"): "stale-hard", ("a.md", "here"): "fresh", ("a.md", "prose"): "no-anchor"})

    def test_a_section_is_stale_if_any_of_its_paths_is_gone(self):
        self.slice("a", ("mixed", "`tools/fabric/layout.py` then `tools/fabric/deleted.py`"))
        (s,) = self.report()["sections"]
        self.assertEqual((s["verdict"], [(p["path"], p["status"]) for p in s["paths"]]),
                         ("stale-hard", [("tools/fabric/layout.py", "exists"), ("tools/fabric/deleted.py", "stale-hard")]))

    def test_a_sibling_path_is_checked_where_the_checkout_is_beside_the_tree_else_unchecked(self):
        self.slice("a", ("absent", "`../agent-gateway/src/main.rs`"), ("present", "`../other/src/lib.rs` and `../other/src/gone.rs`"),
                   ("fine", "`../other/src/lib.rs`"))
        self.write("src/lib.rs", "x", root=os.path.join(self.base, "other"))
        self.assertEqual(self.verdicts(), {("a.md", "absent"): "unchecked", ("a.md", "present"): "stale-hard", ("a.md", "fine"): "fresh"})

    def test_unchecked_never_masks_a_stale_path_and_never_counts_as_stale(self):
        self.slice("a", ("both", "`../none/x/y` and `tools/fabric/deleted.py`"), ("only", "`../none/x/y`"))
        self.assertEqual(self.verdicts(), {("a.md", "both"): "stale-hard", ("a.md", "only"): "unchecked"})
        self.assertEqual(self.report()["counts"]["stale-hard"], 1)

    def test_a_path_under_git_is_not_a_repository_path_in_a_clone_or_a_worktree(self):
        os.makedirs(os.path.join(self.tree, ".git", "objects"))     # a clone: .git is a directory
        self.slice("a", ("lock", "a commit can hold `.git/objects/maintenance.lock` for a while, "
                                  "and a sibling `../gzapp/.git/hooks/pre-push`"))
        (row,) = self.report()["sections"]
        self.assertEqual(row["paths"], [])
        shutil.rmtree(os.path.join(self.tree, ".git"))
        self.write(".git", "gitdir: /elsewhere\n")                  # a worktree: .git is a file
        (row,) = self.report()["sections"]
        self.assertEqual(row["paths"], [])

    def test_each_section_of_each_slice_is_its_own_row_and_a_path_cited_twice_is_listed_once(self):
        self.slice("a", ("one", "`tools/fabric/deleted.py` and again tools/fabric/deleted.py"), ("two", "`tools/fabric/deleted.py`"))
        self.slice("b", ("one", "`tools/fabric/layout.py`"))
        rows = self.report()["sections"]
        self.assertEqual([(r["slice"].rsplit("/", 1)[-1], r["heading"], len(r["paths"])) for r in rows], [("a.md", "one", 1), ("a.md", "two", 1), ("b.md", "one", 1)])


class Origins(Tree):
    """A slice's paths belong to the project it came from, which is not always the tree it is kept in."""

    def test_a_path_of_another_origin_project_without_its_checkout_is_unchecked_never_stale(self):
        self.slice("a", ("s", "`tools/checks/gzapp_only.sh`"), origins=(("gzapp", "gzapp"),))
        (row,) = self.report()["sections"]
        self.assertEqual(row["verdict"], "unchecked")
        self.assertEqual(row["paths"], [{"path": "tools/checks/gzapp_only.sh", "status": "unchecked",
                                          "why": "origin gzapp: no checkout 'gzapp' beside the tree"}])

    def test_with_the_origin_checkout_beside_the_tree_the_path_is_judged_there(self):
        self.write("tools/checks/here.sh", "x", root=os.path.join(self.base, "gzapp"))
        self.slice("a", ("present", "`tools/checks/here.sh`"), ("gone", "`tools/checks/gone.sh`"), origins=(("gzapp", "gzapp"),))
        self.assertEqual(self.verdicts(), {("a.md", "present"): "fresh", ("a.md", "gone"): "stale-hard"})

    def test_the_trees_own_project_is_the_tree_whatever_its_directory_is_called(self):
        self.slice("a", ("s", "`tools/fabric/deleted.py`"), origins=(("agent-fabric", "fabric-na"),))
        self.assertEqual(self.verdicts(), {("a.md", "s"): "stale-hard"})

    def test_a_path_that_exists_in_the_corpus_tree_exists_whatever_the_origin(self):
        self.slice("a", ("s", "`tools/fabric/layout.py`"), origins=(("gzapp", "gzapp"),))
        self.assertEqual(self.verdicts(), {("a.md", "s"): "fresh"})

    def test_with_two_origins_one_missing_a_path_found_in_neither_here_is_unchecked(self):
        self.write("tools/x.sh", "x", root=os.path.join(self.base, "gzapp"))
        self.slice("a", ("s", "`tools/x.sh` and `tools/fabric/deleted.py`"), origins=(("agent-fabric", "agent-fabric"), ("interweave", "InterWeave")))
        (row,) = self.report()["sections"]
        self.assertEqual([(p["path"], p["status"]) for p in row["paths"]], [("tools/x.sh", "unchecked"), ("tools/fabric/deleted.py", "unchecked")])

    def test_a_working_copys_corpus_takes_every_origin_for_its_own_tree(self):
        wc = os.path.join(self.base, "proj")
        self.write("src/app.rs", "x", root=wc)
        self.write(".agent-fabric/memory/r/solution/s.md", slice_text(("s", "`src/gone.rs`"), klass="solution", origins=(("whatever", "proj"),)), root=wc)
        doc = json.loads(self.run_cli(os.path.join(wc, ".agent-fabric", "memory"), "--json").stdout)
        self.assertEqual(doc["sections"][0]["verdict"], "stale-hard")

    def test_project_names_the_trees_own_project_when_the_layout_does_not(self):
        self.slice("a", ("s", "`tools/fabric/deleted.py`"), origins=(("gzapp", "gzapp"),))
        self.assertEqual(self.verdicts(), {("a.md", "s"): "unchecked"})
        self.assertEqual(self.verdicts("--project", "gzapp"), {("a.md", "s"): "stale-hard"})

    def test_an_origin_with_no_working_copy_says_so_not_none(self):
        self.write("memory/domains/d/domain/c.md", "---\nclass: domain\norigin:\n  - project: \"gzapp\"\n---\n\n## s\n\n`tools/gone.ts`\n")
        (row,) = self.report()["sections"]
        self.assertEqual(row["paths"][0]["why"], "origin gzapp: names no working_copy to look in")

    def test_an_origin_checkout_that_goes_unreadable_after_it_was_found_is_unknown_never_stale(self):
        from unittest import mock
        self.write("tools/web/app.ts", "x", root=os.path.join(self.base, "gzapp"))
        self.slice("a", ("s", "`tools/web/app.ts` and `tools/fabric/deleted.py`"), origins=(("gzapp", "gzapp"),))
        (row,) = self.report()["sections"]
        self.assertEqual({p["path"]: p["status"] for p in row["paths"]}, {"tools/web/app.ts": "exists", "tools/fabric/deleted.py": "stale-hard"},
                         "while the checkout can be read: the file is there, the other is gone from both")
        sib = os.path.join(self.base, "gzapp")
        os.chmod(sib, 0)
        self.addCleanup(os.chmod, sib, 0o755)
        if os.geteuid() == 0:
            self.skipTest("a root user lists everything")
        with mock.patch.object(memory_check, "readable_dir", lambda p: True):      # the race: found readable, then not
            rows = memory_check.check(self.corpus, self.tree)
        (row,) = rows
        self.assertEqual(row["verdict"], "unchecked")
        self.assertEqual({p["path"]: p["status"] for p in row["paths"]}, {"tools/web/app.ts": "unchecked", "tools/fabric/deleted.py": "unchecked"})
        self.assertEqual(row["paths"][0]["why"], "origin checkout 'gzapp': cannot read it")

    def test_a_working_copy_name_that_climbs_is_no_checkout_even_where_it_would_reach_one(self):
        self.write("tools/x.sh", "x", root=os.path.join(self.base, "gzapp"))
        climbing = f"../{os.path.basename(self.base)}/gzapp"      # from beside the tree, it reaches base/gzapp
        self.slice("a", ("s", "`tools/x.sh`"), origins=(("gzapp", climbing),))
        self.assertEqual(self.verdicts(), {("a.md", "s"): "unchecked"})

    def test_a_citation_is_recognised_by_any_tree_the_slice_may_belong_to(self):
        os.makedirs(os.path.join(self.base, "gzapp", "apps"))
        self.slice("a", ("s", "`apps/web/gone.ts`"), origins=(("gzapp", "gzapp"),))
        self.assertEqual(self.verdicts(), {("a.md", "s"): "stale-hard"})


class Unreadable(Tree):
    def setUp(self):
        super().setUp()
        if os.geteuid() == 0:
            self.skipTest("a root user reads everything")

    def chmod(self, path, mode):
        os.chmod(path, mode)
        self.addCleanup(os.chmod, path, 0o755 if os.path.isdir(path) else 0o644)

    def test_an_unreadable_corpus_root_is_a_refusal_not_a_clean_report(self):
        self.chmod(self.corpus, 0)
        r = self.run_cli(self.corpus)
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertTrue(r.stderr.startswith("fabric-memory-check: cannot read the corpus"), r.stderr)

    def test_an_unreadable_directory_is_a_row_and_the_rest_is_still_reported(self):
        self.slice("a", ("s", "`tools/fabric/deleted.py`"))
        locked = os.path.join(self.corpus, "domains", "locked")
        os.makedirs(locked)
        self.chmod(locked, 0)
        doc = self.report()
        self.assertEqual({r["verdict"] for r in doc["sections"]}, {"stale-hard", "unreadable"})
        (bad,) = [r for r in doc["sections"] if r["verdict"] == "unreadable"]
        self.assertEqual((bad["slice"], bad["paths"]), ("domains/locked", []))
        self.assertIn("cannot read the directory", bad["why"])
        self.assertEqual(doc["counts"]["unreadable"], 1)

    def test_an_unreadable_slice_and_a_slice_that_is_not_utf8_are_rows_not_tracebacks(self):
        locked = self.slice("locked", ("s", "x"))
        self.chmod(locked, 0)
        broken = self.slice("broken", ("s", "x"))
        with open(broken, "ab") as fh:
            fh.write(b"\xff\xfe")
        self.slice("ok", ("s", "`tools/fabric/layout.py`"))
        r = self.run_cli(self.corpus)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(sorted(ln.split("\t")[1] for ln in r.stdout.splitlines() if ln.startswith("unreadable")),
                         ["domains/d/domain/broken.md", "domains/d/domain/locked.md"])
        self.assertIn("1 fresh", r.stdout.splitlines()[-1])

    def test_a_dangling_link_in_the_corpus_is_a_row_not_a_silent_skip(self):
        os.symlink(os.path.join(self.base, "nowhere.md"), os.path.join(self.corpus, "domains", "d", "domain", "dangling.md"))
        (row,) = self.report()["sections"]
        self.assertEqual((row["verdict"], row["slice"], row["why"]), ("unreadable", "domains/d/domain/dangling.md", "cannot read it: No such file or directory"))

    def test_a_sibling_checkout_that_exists_but_cannot_be_read_is_unchecked(self):
        sib = os.path.join(self.base, "sib")
        self.write("src/a.rs", "x", root=sib)
        self.chmod(sib, 0)
        self.slice("a", ("s", "`../sib/src/a.rs`"))
        self.assertEqual(self.verdicts(), {("a.md", "s"): "unchecked"})


class Recognition(Tree):
    def paths(self, text):
        self.slice("a", ("s", text))
        (s,) = self.report()["sections"]
        return [p["path"] for p in s["paths"]]

    def test_patterns_placeholders_urls_absolute_paths_and_word_pairs_are_not_citations(self):
        text = ("runtime/*.mjs and tests/test_<x>.py and tools/{a,b}.py and docs/$X/y and tools/fabric/[ab].py "
                "https://example.com/tools/fabric/layout.py /home/u/tools/fabric/deleted.py ~/tools/fabric/deleted.py "
                "HELLO/GOODBYE P1/P2 origin/main and/or")
        self.assertEqual(self.paths(text), [])

    def test_a_line_suffix_a_trailing_slash_and_sentence_punctuation_are_dropped(self):
        self.assertEqual(self.paths("`tools/fabric/layout.py:120`, then docs/adr/. And (runtime/x.sh), also tools/fabric/layout.py:12:3."),
                         ["tools/fabric/layout.py", "docs/adr", "runtime/x.sh"])

    def test_a_dot_slash_is_dropped_and_a_trailing_dash_is_punctuation(self):
        self.assertEqual(self.paths("`./tools/fabric/layout.py` and tools/fabric/layout.py- then ./docs/adr/ADR-001.md"),
                         ["tools/fabric/layout.py", "docs/adr/ADR-001.md"])

    def test_a_fenced_block_counts_like_prose(self):
        self.assertEqual(self.paths("```sh\nbash runtime/x.sh --go\n```"), ["runtime/x.sh"])

    def test_only_a_top_level_directory_the_tree_has_makes_a_path_unless_named(self):
        self.assertEqual(self.paths("`vanished/dir/x.py`"), [])
        self.assertEqual(self.report("--known-dir", "vanished")["sections"][0]["paths"], [{"path": "vanished/dir/x.py", "status": "stale-hard"}])

    def test_a_dot_directory_of_the_tree_is_a_top_level_directory(self):
        self.write(".agent-fabric/roles/r.md", "x")
        self.assertEqual(self.paths("`.agent-fabric/roles/r.md` and `.agent-fabric/roles/gone.md`"),
                         [".agent-fabric/roles/r.md", ".agent-fabric/roles/gone.md"])

    def test_a_double_dot_path_is_only_ever_a_sibling_one_directory_up(self):
        self.assertEqual(self.paths("`../../x/y/z` and `../a/b` and `tools/../docs/x`"), ["../a/b"])


class Corpus(Tree):
    def test_readmes_rubrics_and_indexes_are_never_slices_whatever_their_front_matter_says(self):
        for name in ("README.md", "RUBRIC.md", "INDEX.md"):
            self.write(f"memory/domains/d/{name}", slice_text(("s", "`tools/fabric/deleted.py`")))
        self.write("memory/domains/d/domain/emptyclass.md", "---\nclass:\n---\n\n## s\n\n`tools/fabric/deleted.py`\n")
        self.assertEqual(self.report()["sections"], [])

    def test_only_slices_with_a_class_other_than_index_are_read(self):
        self.write("memory/README.md", "# r\n\n## s\n\n`tools/fabric/deleted.py`\n")
        self.write("memory/domains/d/INDEX.md", slice_text(("s", "`tools/fabric/deleted.py`"), klass="index"))
        self.write("memory/domains/d/domain/nofront.md", "## s\n\n`tools/fabric/deleted.py`\n")
        self.slice("real", ("s", "`tools/fabric/deleted.py`"), klass="solution")
        self.assertEqual(self.verdicts(), {("real.md", "s"): "stale-hard"})

    def test_a_working_copys_corpus_is_checked_in_the_working_copy(self):
        wc = os.path.join(self.base, "proj")
        self.write("src/app.rs", "x", root=wc)
        self.write(".agent-fabric/memory/r/solution/s.md", slice_text(("s", "`src/app.rs` and `src/gone.rs`"), klass="solution"), root=wc)
        r = self.run_cli(os.path.join(wc, ".agent-fabric", "memory"), "--json")
        doc = json.loads(r.stdout)
        self.assertEqual(doc["tree"], wc)
        self.assertEqual([(p["path"], p["status"]) for p in doc["sections"][0]["paths"]], [("src/app.rs", "exists"), ("src/gone.rs", "stale-hard")])

    def test_a_root_that_is_not_a_memory_directory_needs_its_tree_named(self):
        odd = os.path.join(self.base, "odd")
        os.makedirs(odd)
        r = self.run_cli(odd)
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertIn("name the tree its paths belong to with --tree", r.stderr)
        self.write("x.md", slice_text(("s", "`tools/fabric/layout.py`")), root=odd)
        ok = self.run_cli(odd, "--tree", self.tree, "--json")
        self.assertEqual(json.loads(ok.stdout)["sections"][0]["verdict"], "fresh")

    def test_no_corpus_and_no_tree_are_refusals_in_one_line(self):
        for args in ([os.path.join(self.base, "nothing", "memory")], [self.corpus, "--tree", os.path.join(self.base, "nowhere")]):
            r = self.run_cli(*args)
            self.assertEqual((r.returncode, r.stdout), (2, ""), args)
            self.assertEqual(len(r.stderr.strip().splitlines()), 1)
            self.assertTrue(r.stderr.startswith("fabric-memory-check: "))

    def test_nothing_is_written_to_the_corpus_or_the_tree(self):
        self.slice("a", ("s", "`tools/fabric/deleted.py`"))
        before = sorted((d, f, os.stat(os.path.join(d, f)).st_mtime_ns) for d, _, fs in os.walk(self.base) for f in fs)
        self.run_cli(self.corpus)
        self.run_cli(self.corpus, "--json", "--all")
        after = sorted((d, f, os.stat(os.path.join(d, f)).st_mtime_ns) for d, _, fs in os.walk(self.base) for f in fs)
        self.assertEqual(before, after)


GIT_ENV = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "LC_ALL": "C"}


def git(tree: str, *args: str, date: str | None = None) -> str:
    env = {**GIT_ENV, **({"GIT_AUTHOR_DATE": f"{date}T12:00:00Z", "GIT_COMMITTER_DATE": f"{date}T12:00:00Z"} if date else {})}
    r = subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.test", "-c", "commit.gpgsign=false",
                        # git commit may start a detached maintenance that holds objects/maintenance.lock for a moment: a test that
                        # digests the repository before and after would see the lock come and go.
                        "-c", "gc.auto=0", "-c", "maintenance.auto=false", *args],
                       capture_output=True, text=True, env=env, timeout=60, check=True, stdin=subprocess.DEVNULL)
    return r.stdout.strip()


def anchored(body: str, anchors: list[str], observed: str | None = "2026-03-10", role: str = "python-dev") -> str:
    """A section's text as the assembler writes it: the body, the Anchors line, the Observed tail."""
    return (body + ("\n\n*Anchors: " + ", ".join(f"`{x}`" for x in anchors) + "*" if anchors else "")
            + (f"\n\n*Observed {observed} ({role})*" if observed else ""))


class Anchors(Tree):
    """ADR-050 rules 1 and 2: anchors, the symbol they name, and a change since the section was written."""

    def setUp(self):
        super().setUp()
        git(self.tree, "init", "-q")
        self.write("tools/fabric/runner.py", "def run_it():\n    return 1\n")
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "the first state", date="2026-03-01")

    def verdicts(self, *args):
        return {s["heading"]: s for s in self.report(*args)["sections"]}

    def test_an_anchor_that_holds_and_whose_file_has_not_moved_is_fresh_and_silent(self):
        self.slice("a", ("ok", anchored("Body.", ["tools/fabric/runner.py::run_it"])))
        row = self.verdicts()["ok"]
        self.assertEqual((row["verdict"], row["anchors"][0]["status"], row["observed"], row["role"]), ("fresh", "exists", "2026-03-10", "python-dev"))
        self.assertNotIn("ok", self.run_cli(self.corpus).stdout.replace("summary", ""), "a fresh section is not listed without --all")

    def test_a_path_that_is_gone_a_symbol_that_is_gone_and_a_directory_with_a_symbol_are_stale_hard(self):
        self.slice("a", ("path", anchored("B.", ["tools/fabric/deleted.py::run_it"])),
                   ("symbol", anchored("B.", ["tools/fabric/runner.py::renamed_it"])),
                   ("dir", anchored("B.", ["tools/fabric::run_it"])),
                   ("whole", anchored("B.", ["tools/fabric/runner.py"])))
        v = self.verdicts()
        self.assertEqual({h: v[h]["verdict"] for h in v}, {"path": "stale-hard", "symbol": "stale-hard", "dir": "stale-hard", "whole": "fresh"})
        self.assertIn("renamed_it", v["symbol"]["anchors"][0]["why"])
        out = [ln.split("\t") for ln in self.run_cli(self.corpus).stdout.splitlines()]
        self.assertIn(["stale-hard", "domains/d/domain/a.md", "symbol", "tools/fabric/runner.py::renamed_it",
                       "the file no longer holds 'renamed_it'"], out)
        self.assertIn(["stale-hard", "domains/d/domain/a.md", "path", "tools/fabric/deleted.py::run_it", "the path is gone"], out)

    def test_a_file_changed_after_the_observed_day_is_maybe_stale_and_names_the_commit(self):
        self.write("tools/fabric/runner.py", "def run_it():\n    return 2\n")
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "the run changes its answer", date="2026-03-20")
        want = git(self.tree, "rev-parse", "--short", "HEAD")
        self.slice("a", ("moved", anchored("B.", ["tools/fabric/runner.py::run_it"], observed="2026-03-10")),
                   ("later", anchored("B.", ["tools/fabric/runner.py::run_it"], observed="2026-03-25")),
                   ("sameday", anchored("B.", ["tools/fabric/runner.py::run_it"], observed="2026-03-20")))
        v = self.verdicts()
        self.assertEqual({h: v[h]["verdict"] for h in v}, {"moved": "maybe-stale", "later": "fresh", "sameday": "fresh"})
        a = v["moved"]["anchors"][0]
        self.assertEqual((a["commit"], a["date"], a["subject"]), (want, "2026-03-20", "the run changes its answer"))
        out = [ln.split("\t") for ln in self.run_cli(self.corpus).stdout.splitlines()]
        self.assertIn(["maybe-stale", "domains/d/domain/a.md", "moved", "tools/fabric/runner.py::run_it", f"{want} 2026-03-20 the run changes its answer"], out)

    def test_an_anchor_at_a_moved_path_is_judged_by_the_history_where_the_file_is_stored(self):
        # ADR-045 step B: policies/ is a symlink shim into operator/policies/, whose commits are the file's.
        self.write("operator/policies/authority.json", "{}\n")
        os.symlink("operator/policies", os.path.join(self.tree, "policies"))
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "the move", date="2026-03-05")
        self.write("operator/policies/authority.json", '{"v": 2}\n')
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "the policy changes", date="2026-03-20")
        want = git(self.tree, "rev-parse", "--short", "HEAD")
        self.slice("a", ("old", anchored("B.", ["policies/authority.json"], observed="2026-03-10")),
                   ("after", anchored("B.", ["policies/authority.json"], observed="2026-03-25")),
                   ("stays", anchored("B.", ["tools/fabric/runner.py"], observed="2026-03-10")))
        v = self.verdicts()
        self.assertEqual({h: v[h]["verdict"] for h in v}, {"old": "maybe-stale", "after": "fresh", "stays": "fresh"})
        self.assertEqual(v["old"]["anchors"][0]["commit"], want)

    def test_a_moved_anchor_is_judged_by_the_stored_history_with_an_operator_exported_outside(self):
        self.write("operator/policies/authority.json", "{}\n")
        os.symlink("operator/policies", os.path.join(self.tree, "policies"))
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "the move", date="2026-03-05")
        self.write("operator/policies/authority.json", '{"v": 2}\n')
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "the policy changes", date="2026-03-20")
        self.slice("a", ("old", anchored("B.", ["policies/authority.json"], observed="2026-03-10")))
        outside = os.path.join(self.base, "elsewhere")
        os.makedirs(outside)
        r = self.run_cli(self.corpus, "--json", env={"AGENT_FABRIC_OPERATOR": outside})
        self.assertEqual(json.loads(r.stdout)["sections"][0]["verdict"], "maybe-stale", r.stdout)

    def moved_after_observed(self, edit: bool):
        """policies/authority.json written before the observed day, then git-mv'd into operator/ behind a symlink after it."""
        self.write("policies/authority.json", "{}\n")
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "the policy", date="2026-03-02")
        os.makedirs(os.path.join(self.tree, "operator", "policies"))
        git(self.tree, "mv", "policies/authority.json", "operator/policies/authority.json")
        # a symlink at the old name, as step B left each moved file: git sees a typechange there, not a rename
        os.symlink("../operator/policies/authority.json", os.path.join(self.tree, "policies", "authority.json"))
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "split: move the instance data into operator/", date="2026-03-20")
        if edit:
            self.write("operator/policies/authority.json", '{"v": 2}\n')
            git(self.tree, "add", "-A")
            git(self.tree, "commit", "-q", "-m", "the policy changes", date="2026-03-22")
        self.slice("a", ("s", anchored("B.", ["policies/authority.json"], observed="2026-03-10")))
        return self.verdicts()["s"]

    def test_a_pure_rename_into_the_operator_tree_is_no_change_to_the_anchor(self):
        row = self.moved_after_observed(edit=False)
        self.assertEqual(row["verdict"], "fresh", row)

    def test_a_pure_move_behind_a_directory_link_off_the_move_list_is_no_change_either(self):
        # identities/agents/<file> is no item of roots' move list (only its README is), yet step B moved the
        # directory behind a link like the rest: stored_path's realpath fallback finds it (docs/legal was
        # this case until it joined the list, j1068).
        self.write("identities/agents/draft.md", "the contract applies\n")
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "the draft", date="2026-03-02")
        os.makedirs(os.path.join(self.tree, "operator", "identities"))
        git(self.tree, "mv", "identities/agents", "operator/identities/agents")
        os.symlink("../operator/identities/agents", os.path.join(self.tree, "identities", "agents"))
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "split: move the instance data into operator/", date="2026-03-20")
        self.slice("a", ("s", anchored("B.", ["identities/agents/draft.md"], observed="2026-03-10")))
        self.assertEqual(self.verdicts()["s"]["verdict"], "fresh")

    def test_a_merge_that_brings_in_what_a_parent_held_is_no_change(self):
        # #692 F23: main edits the file at its old path; the move branch merges main after the anchor was observed.
        # The merge differs from its first parent but holds what its second already held: no change to name.
        self.write("policies/authority.json", "{}\n")
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "the policy", date="2026-03-02")
        moving = git(self.tree, "rev-parse", "--abbrev-ref", "HEAD")
        git(self.tree, "branch", "mainline")
        os.makedirs(os.path.join(self.tree, "operator", "policies"))
        git(self.tree, "mv", "policies/authority.json", "operator/policies/authority.json")
        os.symlink("../operator/policies/authority.json", os.path.join(self.tree, "policies", "authority.json"))
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "split: move the instance data into operator/", date="2026-03-20")
        git(self.tree, "checkout", "-q", "mainline")
        self.write("policies/authority.json", '{"v": 2}\n')
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "main edits the policy", date="2026-03-12")
        git(self.tree, "checkout", "-q", moving)
        try:
            git(self.tree, "merge", "-q", "--no-commit", "mainline")
        except subprocess.CalledProcessError:
            pass  # modify/typechange: resolved by hand below, as the step B branch resolved its merges of main
        os.remove(os.path.join(self.tree, "policies", "authority.json"))
        os.symlink("../operator/policies/authority.json", os.path.join(self.tree, "policies", "authority.json"))
        self.write("operator/policies/authority.json", '{"v": 2}\n')
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "--no-edit", "-m", "merge main into the move", date="2026-03-25")
        self.slice("a", ("s", anchored("B.", ["policies/authority.json"], observed="2026-03-15")))
        row = self.verdicts()["s"]
        self.assertEqual(row["verdict"], "fresh", row)

    def test_a_rename_inside_a_moved_directory_anchor_still_counts(self):
        # #692 F20: the move of the directory is no change; a later rename inside it is one.
        self.write("docs/legal/draft.md", "the contract applies\n")
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "the draft", date="2026-03-02")
        os.makedirs(os.path.join(self.tree, "operator", "docs"))
        git(self.tree, "mv", "docs/legal", "operator/docs/legal")
        os.symlink("../operator/docs/legal", os.path.join(self.tree, "docs", "legal"))
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "split: move the instance data into operator/", date="2026-03-20")
        self.slice("a", ("s", anchored("B.", ["docs/legal"], observed="2026-03-10")))
        self.assertEqual(self.verdicts()["s"]["verdict"], "fresh")
        git(self.tree, "mv", "operator/docs/legal/draft.md", "operator/docs/legal/final.md")
        git(self.tree, "commit", "-q", "-m", "the draft becomes final", date="2026-03-25")
        row = self.verdicts()["s"]
        self.assertEqual((row["verdict"], row["anchors"][0].get("subject")), ("maybe-stale", "the draft becomes final"), row)

    def test_an_edit_after_the_rename_still_counts_and_names_the_edit_not_the_move(self):
        row = self.moved_after_observed(edit=True)
        self.assertEqual((row["verdict"], row["anchors"][0]["subject"]), ("maybe-stale", "the policy changes"), row)

    def test_stale_hard_outranks_maybe_stale_outranks_unchecked_outranks_fresh(self):
        self.write("tools/fabric/runner.py", "def run_it():\n    return 2\n")
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "moved", date="2026-03-20")
        self.slice("a", ("all", anchored("B. `tools/fabric/deleted.py`", ["tools/fabric/runner.py::run_it", "tools/fabric/layout.py"])),
                   ("movedfresh", anchored("B.", ["tools/fabric/runner.py::run_it", "tools/fabric/layout.py"])),
                   ("uncheckedfresh", anchored("B.", ["tools/fabric/layout.py"], observed="2026-03-25") + "\n\n`../zz/y/z`"))
        v = self.verdicts()
        self.assertEqual({h: v[h]["verdict"] for h in v}, {"all": "stale-hard", "movedfresh": "maybe-stale", "uncheckedfresh": "unchecked"})

    def test_history_that_cannot_be_read_is_unchecked_never_stale_and_never_fresh(self):
        self.slice("a", ("s", anchored("B.", ["tools/fabric/runner.py::run_it"])))
        # not a repository
        shutil.rmtree(os.path.join(self.tree, ".git"))
        row = self.verdicts()["s"]
        self.assertEqual((row["verdict"], row["anchors"][0]["status"]), ("unchecked", "unchecked"))
        self.assertIn("no git history", row["anchors"][0]["why"])
        # git not installed
        r = self.run_cli(self.corpus, "--json", env={"PATH": "/nonexistent"})
        self.assertEqual(json.loads(r.stdout)["sections"][0]["verdict"], "unchecked")
        # a shallow clone
        origin = self.tree + "-origin"
        shutil.copytree(self.tree, origin, ignore=shutil.ignore_patterns("memory"))
        git(origin, "init", "-q")
        git(origin, "add", "-A")
        git(origin, "commit", "-q", "-m", "one", date="2026-03-01")
        self.write("tools/fabric/runner.py", "def run_it():\n    return 3\n", root=origin)
        git(origin, "commit", "-q", "-am", "two", date="2026-03-02")
        shutil.rmtree(self.tree)
        subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + origin, self.tree], check=True, env=GIT_ENV, capture_output=True, timeout=60)
        self.slice("a", ("s", anchored("B.", ["tools/fabric/runner.py::run_it"])))
        row = self.verdicts()["s"]
        self.assertEqual(row["verdict"], "unchecked")
        self.assertIn("shallow", row["anchors"][0]["why"])

    def test_anchors_with_no_observed_date_cannot_be_judged_for_a_change(self):
        self.slice("a", ("undated", anchored("B.", ["tools/fabric/runner.py::run_it"], observed=None)),
                   ("gone", anchored("B.", ["tools/fabric/deleted.py"], observed=None)))
        v = self.verdicts()
        self.assertEqual((v["undated"]["verdict"], v["gone"]["verdict"]), ("unchecked", "stale-hard"))
        self.assertIn("no Observed date", v["undated"]["why"])
        self.assertIn(["unchecked", "domains/d/domain/a.md", "undated", "-", v["undated"]["why"]],
                      [ln.split("\t") for ln in self.run_cli(self.corpus).stdout.splitlines()])

    def test_an_anchor_in_an_origin_projects_checkout_is_judged_there_by_that_checkouts_history(self):
        other = os.path.join(self.base, "other")
        os.makedirs(os.path.join(other, "src"))
        git(other, "init", "-q")
        self.write("src/engine.py", "class Engine: ...\n", root=other)
        git(other, "add", "-A")
        git(other, "commit", "-q", "-m", "engine v1", date="2026-03-01")
        self.write("src/engine.py", "class Engine:\n    pass\n", root=other)
        git(other, "commit", "-q", "-am", "engine v2", date="2026-03-20")
        self.slice("a", ("far", anchored("B.", ["src/engine.py::Engine"])), origins=(("other", "other"),))
        row = self.verdicts("--project", "agent-fabric")["far"]
        self.assertEqual((row["verdict"], row["anchors"][0]["subject"]), ("maybe-stale", "engine v2"))

    def second_project(self, name="gzapp"):
        """A checkout beside the tree with its own history: engine.py changed on 2026-03-20."""
        root = os.path.join(self.base, name)
        os.makedirs(os.path.join(root, "src"))
        git(root, "init", "-q")
        self.write("src/engine.py", "class Engine: ...\n", root=root)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "engine v1", date="2026-03-01")
        self.write("src/engine.py", "class Engine:\n    pass\n", root=root)
        git(root, "commit", "-q", "-am", "engine v2", date="2026-03-20")
        return root

    def test_a_named_anchor_is_judged_in_that_projects_checkout_fresh_stale_hard_and_maybe_stale(self):
        self.second_project()
        self.write("src/engine.py", "class Engine_in_the_fabric_tree: ...\n")   # the same path here must say nothing
        self.slice("a", ("fresh", anchored("B.", ["gzapp:src/engine.py::Engine"], observed="2026-03-25")),
                   ("hard-symbol", anchored("B.", ["gzapp:src/engine.py::Engine_in_the_fabric_tree"], observed="2026-03-25")),
                   ("hard-path", anchored("B.", ["gzapp:src/gone.py"], observed="2026-03-25")),
                   ("maybe", anchored("B.", ["gzapp:src/engine.py::Engine"], observed="2026-03-10")))
        v = self.verdicts()
        self.assertEqual({h: (r["verdict"], r["anchors"][0]["status"]) for h, r in v.items()},
                         {"fresh": ("fresh", "exists"), "hard-symbol": ("stale-hard", "stale-hard"),
                          "hard-path": ("stale-hard", "stale-hard"), "maybe": ("maybe-stale", "maybe-stale")})
        self.assertEqual((v["maybe"]["anchors"][0]["subject"], v["maybe"]["anchors"][0]["project"], v["maybe"]["anchors"][0]["path"]),
                         ("engine v2", "gzapp", "src/engine.py"))
        self.assertIn("Engine_in_the_fabric_tree", v["hard-symbol"]["anchors"][0]["why"])
        self.assertIn("maybe-stale\tdomains/d/domain/a.md\tmaybe\tgzapp:src/engine.py::Engine\t",
                      self.run_cli(self.corpus).stdout, "the finding names the anchor as written")

    def test_a_named_anchor_whose_checkout_is_not_here_is_unchecked_never_stale_hard(self):
        self.write("src/engine.py", "class Engine: ...\n")        # a same-named file in the tree must not stand in
        self.slice("a", ("far", anchored("B.", ["gzapp:src/engine.py::Engine"])), ("gone", anchored("B.", ["gzapp:src/nothing.py"])))
        v = self.verdicts()
        for heading in ("far", "gone"):
            self.assertEqual((v[heading]["verdict"], v[heading]["anchors"][0]["status"]), ("unchecked", "unchecked"), heading)
            self.assertIn("project gzapp: no checkout 'gzapp' beside the tree", v[heading]["anchors"][0]["why"])
        self.assertNotIn("stale-hard", self.run_cli(self.corpus).stdout.split("summary")[0])

    def test_a_named_anchor_uses_the_origin_working_copy_of_its_project_and_an_unnamed_one_stays_the_origins(self):
        self.second_project("gzapp-wc")
        self.write("README.md", "the fabric's readme\n")
        self.slice("a", ("named", anchored("B.", ["gzapp:src/engine.py::Engine"], observed="2026-03-25")),
                   ("unnamed", anchored("B.", ["README.md::the fabric's"], observed="2026-03-25")),
                   origins=(("gzapp", "gzapp-wc"), ("agent-fabric", "agent-fabric")))
        v = self.verdicts("--project", "agent-fabric")
        self.assertEqual((v["named"]["verdict"], v["unnamed"]["verdict"]), ("fresh", "fresh"))
        self.assertEqual(v["named"]["anchors"][0]["status"], "exists")

    def test_a_named_anchor_is_judged_in_the_tree_when_it_names_the_corpus_own_project(self):
        self.write("README.md", "the fabric's readme\n")
        self.slice("a", ("own", anchored("B.", ["tree-id:README.md::the fabric's"], observed=None)),
                   ("gone", anchored("B.", ["tree-id:README.md::absent text"], observed=None)))
        v = self.verdicts("--project", "tree-id")   # no directory beside the tree is named for it: only the tree can answer
        self.assertEqual((v["own"]["anchors"][0]["status"], v["gone"]["anchors"][0]["status"]), ("exists", "stale-hard"))

    def test_an_anchor_is_judged_in_its_origins_checkout_never_by_a_same_named_file_of_another_project(self):
        self.write("README.md", "the fabric's own readme, without the literal\n")
        self.slice("a", ("far", anchored("B.", ["README.md::only-in-the-other-readme"], observed=None)), origins=(("other", "other"),))
        row = self.verdicts("--project", "agent-fabric")["far"]
        self.assertEqual(row["verdict"], "unchecked", "the other project's checkout is not here: unknown, never stale")
        self.assertIn("no checkout 'other' beside the tree", row["anchors"][0]["why"])
        other = os.path.join(self.base, "other")
        self.write("README.md", "# other\nonly-in-the-other-readme\n", root=other)
        self.assertEqual(self.verdicts("--project", "agent-fabric")["far"]["anchors"][0]["status"], "exists",
                         "present, it is the origin's file that is searched, not the tree's")
        self.write("README.md", "# other, changed\n", root=other)
        row = self.verdicts("--project", "agent-fabric")["far"]
        self.assertEqual((row["verdict"], row["anchors"][0]["status"]), ("stale-hard", "stale-hard"))
        # the corpus's own project, and a slice with no origin, are judged in the tree
        self.slice("b", ("own", anchored("B.", ["README.md::a literal the readme lacks"], observed=None)), origins=(("agent-fabric", "agent-fabric"),))
        self.assertEqual(self.verdicts("--project", "agent-fabric")["own"]["anchors"][0]["status"], "stale-hard")

    def test_an_anchor_that_is_not_one_is_never_opened_and_a_link_out_of_the_tree_is_not_followed(self):
        outside = os.path.join(self.base, "outside.txt")
        with open(outside, "w", encoding="utf-8") as fh:
            fh.write("MARKER-ONLY-OUTSIDE\n")
        os.symlink(outside, os.path.join(self.tree, "tools", "fabric", "link.py"))
        # a forged line in a slice: absolute and climbing anchors are not anchors; the link is one, and is refused
        self.slice("a", ("forged", anchored("B.", [f"{outside}::MARKER-ONLY-OUTSIDE", "../outside.txt::MARKER-ONLY-OUTSIDE",
                                                   "../../x::y"], observed=None)),
                   ("link", anchored("B.", ["tools/fabric/link.py::MARKER-ONLY-OUTSIDE"], observed=None)))
        v = self.verdicts()
        self.assertEqual(v["forged"]["anchors"], [], "nothing is read for them")
        self.assertEqual(v["forged"]["verdict"], "no-anchor")
        self.assertEqual((v["link"]["verdict"], v["link"]["anchors"][0]["status"]), ("unchecked", "unchecked"))
        self.assertIn("leaves its tree through a link", v["link"]["anchors"][0]["why"])

    def test_a_file_too_large_to_search_is_unchecked_not_stale(self):
        self.slice("a", ("big", anchored("B.", ["tools/fabric/runner.py::run_it"])))
        orig = memory_check.ANCHOR_FILE_MAX
        memory_check.ANCHOR_FILE_MAX = 10
        try:
            row = memory_check.check(self.corpus, self.tree)[0]
        finally:
            memory_check.ANCHOR_FILE_MAX = orig
        self.assertEqual((row["verdict"], row["anchors"][0]["status"]), ("unchecked", "unchecked"))
        self.assertIn("larger than 10 bytes", row["anchors"][0]["why"])
        self.assertEqual(memory_check.check(self.corpus, self.tree)[0]["verdict"], "fresh", "positive control: within the bound it is searched")

    def test_the_history_asks_git_with_an_argument_list_a_timeout_and_a_minimal_environment(self):
        calls = []

        class Done:
            def __init__(self, out, rc=0):
                self.stdout, self.stderr, self.returncode = out, "", rc

        def fake(argv, **kw):
            calls.append((argv, kw))
            return Done("false\n" if "rev-parse" in argv else "abc1234\t2026-03-20\tsubject\n")
        h = memory_check.History(run=fake)
        self.assertEqual(h.changed_after("/t", "a/b.py", "2026-03-10"), {"commit": "abc1234", "date": "2026-03-20", "subject": "subject"})
        self.assertEqual(len(calls), 2)
        for argv, kw in calls:
            self.assertIsInstance(argv, list)
            self.assertEqual(argv[:3], ["git", "-C", "/t"])
            self.assertEqual(kw["timeout"], memory_check.GIT_TIMEOUT_S)
            self.assertFalse(kw.get("shell"))
            self.assertNotIn("GIT_DIR", kw["env"])
            self.assertEqual(kw["env"]["GIT_TERMINAL_PROMPT"], "0")
        self.assertTrue(any(a.startswith("--since=") and a.endswith(" +0000") for a in calls[1][0]), calls[1][0])
        self.assertEqual(calls[1][0][-2:], ["--", "a/b.py"], "the path follows `--`, never read as an option")
        # a timeout and a failing git are unknown, not an exception out of the check
        def slow(argv, **kw):
            raise subprocess.TimeoutExpired(argv, 1)
        with self.assertRaises(memory_check.NoHistory):
            memory_check.History(run=slow).changed_after("/t", "a", "2026-03-10")
        with self.assertRaises(memory_check.NoHistory):
            memory_check.History(run=lambda argv, **kw: Done("", 128)).changed_after("/t", "a", "2026-03-10")


class StoredPath(unittest.TestCase):
    """History.stored_path in each layout of docs/split/move-plan.md, through roots.operator_git: the engine's
    operator/ behind a shim (steps B to D) names the stored path; the engine with no operator/ (after step D)
    and the operator repository itself name the path as written, their own history. Fixtures only."""

    def setUp(self):
        sys.path.insert(0, os.path.join(HERE, "tests"))
        from instance_fixtures import nested_fabric, split_fabric
        self.tmp = tempfile.mkdtemp(prefix="stored-path-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.nested = nested_fabric(self.tmp, {"policies/authority.json": "{}\n"})
        os.makedirs(os.path.join(self.nested, "policies"), exist_ok=True)
        os.symlink("../operator/policies/authority.json", os.path.join(self.nested, "policies", "authority.json"))
        self.engine, _, self.clone = split_fabric(os.path.join(self.tmp, "split"), {"policies/authority.json": "{}\n"})

    def test_nested_names_the_stored_path_behind_the_shim(self):
        h = memory_check.History()
        self.assertEqual(h.stored_path(self.nested, "policies/authority.json"), "operator/policies/authority.json")
        self.assertEqual(h.stored_path(self.nested, "tools/fabric/roots.py"), "tools/fabric/roots.py")

    def test_split_engine_and_operator_name_the_path_as_written(self):
        h = memory_check.History()
        self.assertEqual(h.stored_path(self.engine, "policies/authority.json"), "policies/authority.json")
        self.assertEqual(h.stored_path(self.clone, "policies/authority.json"), "policies/authority.json")
        self.assertEqual(h.stored_path(self.engine, "tools/fabric/roots.py"), "tools/fabric/roots.py")

    def test_split_engine_with_a_leftover_operator_names_the_path_as_written(self):
        # #870 F4: HEAD keeps no operator/, but the working tree still holds one, untracked, and the shim to it
        # (a checkout pulled past step D). git's history of the file is the path as written; the shim's target
        # under operator/ has none here, and the pre-range stored_path answered it.
        sys.path.insert(0, os.path.join(HERE, "tests"))
        from instance_fixtures import split_fabric
        engine, _, _ = split_fabric(os.path.join(self.tmp, "leftover"), {"policies/authority.json": "{}\n"})
        os.makedirs(os.path.join(engine, "operator", "policies"))
        with open(os.path.join(engine, "operator", "policies", "authority.json"), "w", encoding="utf-8") as fh:
            fh.write("{}\n")
        os.makedirs(os.path.join(engine, "policies"))
        os.symlink("../operator/policies/authority.json", os.path.join(engine, "policies", "authority.json"))
        self.assertEqual(memory_check.History().stored_path(engine, "policies/authority.json"), "policies/authority.json")


class Output(Tree):
    def setUp(self):
        super().setUp()
        self.slice("a", ("gone", "`tools/fabric/deleted.py`"), ("fine", "`tools/fabric/layout.py`"), ("none", "prose"), ("far", "`../zz/y/z`"))

    def test_the_lines_are_findings_then_a_summary_and_the_exit_is_zero(self):
        r = self.run_cli(self.corpus)
        self.assertEqual(r.returncode, 0, "a report, not a gate")
        out = r.stdout.splitlines()
        self.assertEqual(out[0].split("\t"), ["stale-hard", "domains/d/domain/a.md", "gone", "tools/fabric/deleted.py"])
        self.assertEqual(out[1].split("\t"), ["unchecked", "domains/d/domain/a.md", "far", "../zz/y/z", "no checkout 'zz' beside the tree"])
        self.assertEqual(out[2], "summary\t1 stale-hard, 0 maybe-stale, 1 unchecked, 1 fresh, 1 no-anchor, 0 unreadable; 1 slice(s) cite a path that is gone")
        self.assertEqual(len(out), 3)

    def test_all_adds_the_fresh_and_no_anchor_sections(self):
        out = [ln.split("\t") for ln in self.run_cli(self.corpus, "--all").stdout.splitlines()]
        self.assertIn(["fresh", "domains/d/domain/a.md", "fine", "1 path(s)"], out)
        self.assertIn(["no-anchor", "domains/d/domain/a.md", "none"], out)

    def test_json_is_one_document_with_every_section_and_the_counts(self):
        doc = self.report()
        self.assertEqual(sorted(doc), ["corpus", "counts", "sections", "tree"])
        self.assertEqual(doc["counts"], {"stale-hard": 1, "maybe-stale": 0, "unchecked": 1, "fresh": 1, "no-anchor": 1, "unreadable": 0})
        self.assertEqual(doc["tree"], self.tree)
        self.assertEqual([s["heading"] for s in doc["sections"]], ["gone", "fine", "none", "far"])

    def test_usage_errors_are_two_with_one_stderr_line(self):
        for args in (["--nope"], ["a", "b"], ["--tree"]):
            r = self.run_cli(*args)
            self.assertEqual((r.returncode, r.stdout), (2, ""), args)
            self.assertEqual(len(r.stderr.strip().splitlines()), 1, args)

    def test_help_is_the_modules_text_and_exit_zero(self):
        r = self.run_cli("--help")
        self.assertEqual(r.returncode, 0)
        self.assertIn("fabric-memory-check [CORPUS]", r.stdout)

    def test_the_installed_entry_point_runs_the_module_and_names_a_missing_python(self):
        ok = self.run_cli(self.corpus, "--json", entry=BIN, env={"AGENT_FABRIC_PYTHON": sys.executable})
        self.assertEqual((ok.returncode, json.loads(ok.stdout)["counts"]["stale-hard"]), (0, 1))
        bad = self.run_cli(self.corpus, entry=BIN, env={"AGENT_FABRIC_PYTHON": "/nonexistent/python"})
        self.assertEqual(bad.returncode, 127)
        self.assertIn("fabric-memory-check: the fleet's pinned Python is not installed", bad.stderr)

    def test_the_module_is_importable_and_check_returns_the_rows(self):
        rows = memory_check.check(self.corpus, self.tree)
        self.assertEqual([r["verdict"] for r in rows], ["stale-hard", "fresh", "no-anchor", "unchecked"])


class TwoTrees(FixtureEngine, unittest.TestCase):
    """Step D (docs/split/move-plan.md): the operator's repository is a tree of its own, and its memory/ names engine
    paths and operator paths alike. Each is judged in the tree that holds it, never "gone" for being in the other."""

    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="memcheck-two-")
        self.addCleanup(shutil.rmtree, self.base, True)
        self.engine = self.use_engine(os.path.join(self.base, "engine"))
        self.operator = os.path.join(self.base, "operator-repo")
        for root, rel in ((self.engine, "docs/adr/ADR-001.md"), (self.engine, "runtime/x.sh"),
                          (self.operator, "policies/authority.json"), (self.operator, "docs/live-checks/c.md"),
                          (self.operator, "tools/fabric/only_in_operator.py"), (self.engine, "routing/profiles.json")):
            self.write(root, rel, "x\n")
        self.corpus = os.path.join(self.operator, "memory")
        self.write(self.operator, "memory/domains/d/domain/a.md", slice_text(
            ("anchors", anchored("t", ["tools/fabric/layout.py::x", "tools/fabric/gone.py", "policies/authority.json",
                                       "policies/missing.json", "tools/fabric/only_in_operator.py",
                                       "routing/profiles.json"], observed=None)),
            ("cited", "`tools/fabric/layout.py`, `tools/fabric/gone.py`, `docs/live-checks/c.md`, `docs/live-checks/gone.md`, "
                      "`tools/fabric/only_in_operator.py`, `runtime/x.sh`, `runtime/gone.sh`")))

    def write(self, root, rel, text):
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def report(self, *args, operator=True):
        env = {"PATH": "/usr/bin:/bin", **({"AGENT_FABRIC_OPERATOR": self.operator} if operator else {})}
        r = subprocess.run([sys.executable, tool_of(self.engine), self.corpus, "--json", *args], capture_output=True, text=True, env=env,
                           timeout=60, stdin=subprocess.DEVNULL, check=False)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r)
        return {s["heading"]: s for s in json.loads(r.stdout)["sections"]}

    def test_an_anchor_is_judged_in_the_tree_that_holds_it(self):
        rows = self.report()["anchors"]["anchors"]
        # the engine's exist there and are gone there; the operator's are looked for in the operator; and a file of the
        # right name in the wrong tree (only_in_operator.py, profiles.json) proves nothing
        self.assertEqual({a["anchor"]: a["status"] for a in rows},
                         {"tools/fabric/layout.py::x": "exists", "tools/fabric/gone.py": "stale-hard",
                          "policies/authority.json": "exists", "policies/missing.json": "stale-hard",
                          "tools/fabric/only_in_operator.py": "stale-hard", "routing/profiles.json": "stale-hard"})

    def test_a_cited_path_is_judged_in_the_tree_that_holds_it(self):
        paths = self.report()["cited"]["paths"]
        self.assertEqual({p["path"]: p["status"] for p in paths},
                         {"tools/fabric/layout.py": "exists", "tools/fabric/gone.py": "stale-hard", "docs/live-checks/c.md": "exists",
                          "docs/live-checks/gone.md": "stale-hard", "tools/fabric/only_in_operator.py": "stale-hard",
                          "runtime/x.sh": "exists", "runtime/gone.sh": "stale-hard"})

    def test_with_no_operator_named_the_corpus_tree_judges_everything_as_before(self):
        # a control (passes before the change too): the old findings stay
        rows = self.report(operator=False)["anchors"]["anchors"]
        self.assertEqual({a["anchor"]: a["status"] for a in rows}["tools/fabric/layout.py::x"], "stale-hard")
        self.assertEqual({a["anchor"]: a["status"] for a in rows}["tools/fabric/only_in_operator.py"], "exists")

    def test_an_operator_inside_the_engine_is_one_tree(self):
        self.assertIsNone(memory_check.engine_of(self.corpus, self.operator, {"AGENT_FABRIC_OPERATOR": self.operator}, engine=self.operator))
        inside = os.path.join(self.engine, "operator")
        os.makedirs(inside)
        self.assertIsNone(memory_check.engine_of(os.path.join(inside, 'memory'), inside, {"AGENT_FABRIC_OPERATOR": inside}, engine=self.engine))
        self.assertEqual(memory_check.engine_of(self.corpus, self.operator, {"AGENT_FABRIC_OPERATOR": self.operator}, engine=self.engine),
                         os.path.realpath(self.engine))

    def test_the_operators_own_project_memory_is_judged_in_its_own_tree(self):
        self.write(self.operator, ".agent-fabric/memory/domains/d/domain/b.md", slice_text(
            ("p", anchored("t", ["scripts/only_op.sh", "tools/fabric/layout.py"], observed=None))))
        self.write(self.operator, "scripts/only_op.sh", "x\n")
        env = {"PATH": "/usr/bin:/bin", "AGENT_FABRIC_OPERATOR": self.operator}
        r = subprocess.run([sys.executable, tool_of(self.engine), os.path.join(self.operator, ".agent-fabric", "memory"), "--json"], capture_output=True,
                           text=True, env=env, timeout=60, stdin=subprocess.DEVNULL, check=False)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r)
        (row,) = json.loads(r.stdout)["sections"]
        self.assertEqual({a["anchor"]: a["status"] for a in row["anchors"]},
                         {"scripts/only_op.sh": "exists", "tools/fabric/layout.py": "stale-hard"})

    def test_an_explicit_tree_is_the_one_tree(self):
        # a control (passes before the change too): --tree names where the paths are
        rows = self.report("--tree", self.operator)["anchors"]["anchors"]
        self.assertEqual({a["anchor"]: a["status"] for a in rows}["tools/fabric/layout.py::x"], "stale-hard")



class EngineCorpus(FixtureEngine, unittest.TestCase):
    """ADR-045 step D took operator/ and its shims out of the engine: agent-fabric's own project memory
    (<engine>/.agent-fabric/memory) still cites policies/auto-mode.json and the like, which now live in the operator's
    tree (roots.operator_root()). Judged in the engine they were all stale-hard, an operator named or not (#890 round 7
    F2). A move-list anchor or path of a corpus kept in an engine is judged in the operator; so is an
    `agent-fabric:`-qualified one from another project's corpus. A decoy file in the engine proves nothing."""

    LITERAL = "the literal the section names"

    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="memcheck-engine-")
        self.addCleanup(shutil.rmtree, self.base, True)
        self.engine = self.use_engine(os.path.join(self.base, "agent-fabric"))
        self.operator = os.path.join(self.base, "operator-repo")
        self.absent = os.path.join(self.base, "no-such-clone")
        # the engine keeps policies/ and projects/ for what stays (bash-allowlist.json, schemas/): a citation under them is a path
        for rel in ("docs/adr/ADR-001.md", "policies/bash-allowlist.json", "projects/schemas/project.json"):
            self.write(self.engine, rel, "x\n")
        self.corpus = os.path.join(self.engine, ".agent-fabric", "memory")

    def write(self, root, rel, text):
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def decoy(self):
        # what the engine kept before step D, literal and all: it must never stand in for the operator's file
        self.write(self.engine, "policies/auto-mode.json", f"{self.LITERAL}\n")

    def engine_slice(self, *sections):
        self.write(self.corpus, "python-dev/domain/a.md", slice_text(*sections))

    def run_tool(self, corpus, *args, operator, marker=False, json_out=True):
        env = {"PATH": "/usr/bin:/bin", "AGENT_FABRIC_OPERATOR": operator,
               **({"AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE": "1"} if marker else {})}
        r = subprocess.run([sys.executable, tool_of(self.engine), corpus, *(["--json"] if json_out else []), *args], capture_output=True, text=True,
                           env=env, timeout=60, stdin=subprocess.DEVNULL, check=False)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r)
        return json.loads(r.stdout) if json_out else r.stdout

    def anchor_rows(self, corpus=None, *args, operator, marker=False):
        doc = self.run_tool(corpus or self.corpus, *args, operator=operator, marker=marker)
        return {a["anchor"]: a for s in doc["sections"] for a in s["anchors"]}

    def test_a_move_list_anchor_with_no_operator_is_stale_hard_and_names_the_missing_clone(self):
        self.decoy()
        self.engine_slice(("s", anchored("B.", [f"policies/auto-mode.json::{self.LITERAL}"], observed=None)))
        row = self.anchor_rows(None, "--project", "agent-fabric", operator=self.absent)[f"policies/auto-mode.json::{self.LITERAL}"]
        self.assertEqual(row["status"], "stale-hard", row)
        self.assertIn(self.absent, row["why"])

    def test_a_move_list_anchor_is_judged_in_the_operator_holding_the_file_and_the_literal(self):
        self.write(self.operator, "policies/auto-mode.json", f"{{\"x\": \"{self.LITERAL}\"}}\n")
        self.engine_slice(("s", anchored("B.", [f"policies/auto-mode.json::{self.LITERAL}", "policies/auto-mode.json"], observed=None)),
                          ("cited", "See `policies/auto-mode.json` and `projects/registry.json`."))
        rows = self.anchor_rows(None, "--project", "agent-fabric", operator=self.operator)
        self.assertEqual({a: r["status"] for a, r in rows.items()},
                         {f"policies/auto-mode.json::{self.LITERAL}": "exists", "policies/auto-mode.json": "exists"})
        doc = self.run_tool(self.corpus, "--project", "agent-fabric", operator=self.operator)
        cited = {p["path"]: p["status"] for s in doc["sections"] for p in s["paths"]}
        self.assertEqual(cited, {"policies/auto-mode.json": "exists", "projects/registry.json": "stale-hard"},
                         "a cited move-list path is the operator's too, and one the operator lacks is gone")

    def test_an_operator_holding_the_file_without_the_literal_is_stale_hard_whatever_the_engine_holds(self):
        self.decoy()
        self.write(self.operator, "policies/auto-mode.json", "{}\n")
        self.engine_slice(("s", anchored("B.", [f"policies/auto-mode.json::{self.LITERAL}"], observed=None)))
        row = self.anchor_rows(None, "--project", "agent-fabric", operator=self.operator)[f"policies/auto-mode.json::{self.LITERAL}"]
        self.assertEqual(row["status"], "stale-hard", row)
        self.assertIn("no longer holds", row["why"])

    def test_the_flag_runs_project_corpus_with_no_project_named_is_judged_the_same(self):
        # memory_flagrun.corpora_of hands a working copy's corpus over with own_project None and engine None
        self.write(self.operator, "policies/auto-mode.json", f"{self.LITERAL}\n")
        self.engine_slice(("s", anchored("B.", [f"policies/auto-mode.json::{self.LITERAL}"], observed=None)))
        with unittest.mock.patch.dict(os.environ, {"AGENT_FABRIC_OPERATOR": self.operator}):
            rows = memory_check.check(self.corpus, self.engine, project=None, engine=None)
        self.assertEqual([a["status"] for r in rows for a in r["anchors"]], ["exists"])

    def test_an_anchor_off_the_move_list_is_still_the_engines(self):
        # a control (passes before the change too)
        self.write(self.operator, "tools/fabric/layout.py", "only the operator's\n")
        self.engine_slice(("s", anchored("B.", ["tools/fabric/layout.py::x", "tools/fabric/gone.py"], observed=None)))
        rows = self.anchor_rows(None, "--project", "agent-fabric", operator=self.operator)
        self.assertEqual({a: r["status"] for a, r in rows.items()}, {"tools/fabric/layout.py::x": "exists", "tools/fabric/gone.py": "stale-hard"})

    def test_an_agent_fabric_qualified_anchor_of_another_projects_corpus_is_judged_in_the_operator(self):
        self.decoy()                                   # the agent-fabric checkout beside the project holds the old file
        project = os.path.join(self.base, "gzapp")
        self.write(project, "src/app.py", "x\n")
        corpus = os.path.join(project, ".agent-fabric", "memory")
        anchor = f"agent-fabric:policies/auto-mode.json::{self.LITERAL}"
        self.write(corpus, "flutter-dev/domain/a.md", slice_text(("s", anchored("B.", [anchor, "agent-fabric:tools/fabric/layout.py::x"],
                                                                               observed=None))))
        self.assertEqual(self.anchor_rows(corpus, operator=self.absent)[anchor]["status"], "stale-hard")
        self.write(self.operator, "policies/auto-mode.json", "{}\n")
        rows = self.anchor_rows(corpus, operator=self.operator)
        self.assertEqual((rows[anchor]["status"], rows["agent-fabric:tools/fabric/layout.py::x"]["status"]), ("stale-hard", "exists"),
                         "the operator's file lacks the literal; the engine path is still the checkout beside")
        os.remove(os.path.join(self.engine, "policies", "auto-mode.json"))
        self.write(self.operator, "policies/auto-mode.json", f"{self.LITERAL}\n")
        self.assertEqual(self.anchor_rows(corpus, operator=self.operator)[anchor]["status"], "exists")

    def test_with_no_operator_and_the_marker_a_move_list_anchor_is_unchecked_and_the_run_says_so_once(self):
        self.engine_slice(("s", anchored("B.", ["policies/auto-mode.json::a", "policies/authority.json"], observed=None)),
                          ("t", "See `projects/registry.json`."))
        rows = self.anchor_rows(None, "--project", "agent-fabric", operator=self.absent, marker=True)
        self.assertEqual({r["status"] for r in rows.values()}, {"unchecked"})
        doc = self.run_tool(self.corpus, "--project", "agent-fabric", operator=self.absent, marker=True)
        self.assertEqual({p["path"]: p["status"] for s in doc["sections"] for p in s["paths"]},
                         {"policies/auto-mode.json": "unchecked", "policies/authority.json": "unchecked", "projects/registry.json": "unchecked"})
        self.assertNotIn("stale-hard", [s["verdict"] for s in doc["sections"]])
        self.assertEqual(len(doc.get("notes") or []), 1, doc.get("notes"))
        text = self.run_tool(self.corpus, "--project", "agent-fabric", operator=self.absent, marker=True, json_out=False)
        self.assertEqual(sum(1 for line in text.splitlines() if line.startswith("skipped\t")), 1, text)
        self.assertIn("AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE=1", text)

    # A citation of the nested layout step D removed (operator/<rest>) tells an agent a place the engine no longer has:
    # stale-hard, naming where the file is now, even when the operator holds <rest> (#890 round 8 F6).
    NESTED_CITED = "operator/docs/legal/x.md"
    NESTED_ANCHORS = ("operator/identities/roles/legal-expert/locale/ge", "operator/policies/auto-mode.json::a")

    def nested_slice(self):
        self.write(self.operator, "docs/legal/x.md", "x\n")
        self.write(self.operator, "identities/roles/legal-expert/locale/ge/charter.md", "x\n")
        self.write(self.operator, "policies/auto-mode.json", "a\n")
        self.engine_slice(("cited", f"See `{self.NESTED_CITED}`."),
                          ("anchored", anchored("B.", list(self.NESTED_ANCHORS), observed=None)))

    def nested_rows(self, operator, marker=False):
        doc = self.run_tool(self.corpus, "--project", "agent-fabric", operator=operator, marker=marker)
        paths = {p["path"]: p for s in doc["sections"] for p in s["paths"]}
        anchors = {a["anchor"]: a for s in doc["sections"] for a in s["anchors"]}
        return doc, paths, anchors

    def test_an_operator_slash_citation_in_an_engine_without_operator_is_stale_hard_naming_where_it_went(self):
        self.nested_slice()
        doc, paths, anchors = self.nested_rows(self.operator)
        self.assertEqual(paths[self.NESTED_CITED]["status"], "stale-hard", paths)
        self.assertIn("ADR-045 step D", paths[self.NESTED_CITED]["why"])
        self.assertIn(os.path.join(self.operator, "docs/legal/x.md"), paths[self.NESTED_CITED]["why"])
        self.assertEqual({a: anchors[a]["status"] for a in self.NESTED_ANCHORS}, dict.fromkeys(self.NESTED_ANCHORS, "stale-hard"))
        # the anchor branch's own answer: judged in the engine alone an anchor reads "the path is gone" without saying why
        for a in self.NESTED_ANCHORS:
            self.assertIn("ADR-045 step D", anchors[a]["why"], anchors[a])
        self.assertIn(os.path.join(self.operator, "identities/roles/legal-expert/locale/ge"), anchors[self.NESTED_ANCHORS[0]]["why"])
        self.assertEqual({s["verdict"] for s in doc["sections"]}, {"stale-hard"})

    def test_the_step_d_reason_names_the_file_only_where_the_operator_holds_it(self):
        self.write(self.operator, "docs/legal/kept.md", "x\n")
        self.engine_slice(("cited", "See `operator/docs/legal/kept.md` and `operator/docs/legal/never-was.md`."))
        _doc, paths, _anchors = self.nested_rows(self.operator)
        self.assertIn(f"the file is {os.path.join(self.operator, 'docs/legal/kept.md')}", paths["operator/docs/legal/kept.md"]["why"])
        gone = paths["operator/docs/legal/never-was.md"]
        self.assertEqual(gone["status"], "stale-hard", gone)
        self.assertNotIn("the file is", gone["why"])
        self.assertIn(f"not in the operator's tree at {self.operator} either", gone["why"])

    def test_an_operator_slash_citation_is_stale_hard_under_the_marker_with_no_operator(self):
        self.nested_slice()
        doc, paths, anchors = self.nested_rows(self.absent, marker=True)
        self.assertEqual(paths[self.NESTED_CITED]["status"], "stale-hard", paths)
        self.assertEqual({a: anchors[a]["status"] for a in self.NESTED_ANCHORS}, dict.fromkeys(self.NESTED_ANCHORS, "stale-hard"))
        self.assertNotIn("the file is", paths[self.NESTED_CITED]["why"])
        self.assertIn(f"no operator tree at {self.absent}", paths[self.NESTED_CITED]["why"])

    def test_an_operator_slash_citation_in_the_operators_own_corpus_is_stale_hard_too(self):
        # the operator's corpus apart from the engine (lint's fabric memory, memory_flagrun's `f`): neither tree has operator/
        self.write(self.operator, "docs/legal/x.md", "x\n")
        self.write(self.operator, "memory/domains/legal-expert/domain/a.md",
                   slice_text(("cited", f"See `{self.NESTED_CITED}`."),
                              ("anchored", anchored("B.", ["operator/identities/roles/legal-expert/locale/ge"], observed=None))))
        with unittest.mock.patch.dict(os.environ, {"AGENT_FABRIC_OPERATOR": self.operator}):
            rows = memory_check.check(os.path.join(self.operator, "memory"), self.operator, engine=self.engine)
        paths = {p["path"]: p for r in rows for p in r["paths"]}
        anchors = {a["anchor"]: a for r in rows for a in r["anchors"]}
        self.assertEqual(paths[self.NESTED_CITED]["status"], "stale-hard", rows)
        self.assertIn(f"the file is {os.path.join(self.operator, 'docs/legal/x.md')}", paths[self.NESTED_CITED]["why"])
        self.assertIn("ADR-045 step D", anchors["operator/identities/roles/legal-expert/locale/ge"]["why"])

    def test_a_managed_projects_slice_from_agent_fabric_flags_an_operator_slash_citation_too(self):
        # its origin checkout is the engine beside it, which has no operator/: the citation is the removed layout (round 10 F6)
        self.write(self.operator, "docs/legal/x.md", "x\n")
        project = os.path.join(self.base, "gzapp")
        self.write(project, "src/app.py", "x\n")
        corpus = os.path.join(project, ".agent-fabric", "memory")
        qualified = "agent-fabric:operator/docs/legal/x.md"
        self.write(corpus, "flutter-dev/domain/a.md",
                   slice_text(("cited", "See `operator/docs/legal/x.md` and `operator/docs/legal/gone.md`."),
                              ("anchored", anchored("B.", [qualified], observed=None)),
                              origins=(("agent-fabric", "agent-fabric"),)))
        doc = self.run_tool(corpus, "--project", "gzapp", operator=self.operator)
        paths = {p["path"]: p for s in doc["sections"] for p in s["paths"]}
        anchors = {a["anchor"]: a for s in doc["sections"] for a in s["anchors"]}
        self.assertEqual({k: v["status"] for k, v in paths.items()},
                         {"operator/docs/legal/x.md": "stale-hard", "operator/docs/legal/gone.md": "stale-hard"}, doc)
        self.assertIn(f"the file is {os.path.join(self.operator, 'docs/legal/x.md')}", paths["operator/docs/legal/x.md"]["why"])
        self.assertIn("ADR-045 step D", anchors[qualified]["why"], anchors[qualified])
        # control: the engine before step D, with its operator/, judges the nested path there as it did
        self.write(self.engine, "operator/docs/legal/x.md", "x\n")
        doc = self.run_tool(corpus, "--project", "gzapp", operator=self.operator)
        paths = {p["path"]: p for s in doc["sections"] for p in s["paths"]}
        self.assertEqual(paths["operator/docs/legal/x.md"]["status"], "exists", doc)
        self.assertNotIn("ADR-045 step D", paths["operator/docs/legal/gone.md"].get("why", ""))

    def test_a_sibling_origin_holding_its_own_operator_dir_judges_the_path_there(self):
        # two origins: the engine (no operator/ since step D) and a sibling with a real top-level operator/ (round 11 F7)
        project = os.path.join(self.base, "gzapp")
        self.write(project, "src/app.py", "x\n")
        self.write(os.path.join(self.base, "sib"), "operator/x.md", "x\n")
        corpus = os.path.join(project, ".agent-fabric", "memory")
        self.write(corpus, "flutter-dev/domain/b.md",
                   slice_text(("cited", "See `operator/x.md`."), origins=(("agent-fabric", "agent-fabric"), ("sib", "sib"))))
        doc = self.run_tool(corpus, "--project", "gzapp", operator=self.operator)
        paths = {p["path"]: p for s in doc["sections"] for p in s["paths"]}
        self.assertEqual(paths["operator/x.md"]["status"], "exists", doc)

    def test_a_known_dir_named_operator_does_not_switch_the_step_d_rule_off(self):
        # --known-dir names a top directory, not a tree that holds one (round 12 F8)
        self.write(self.operator, "x.md", "x\n")
        project = os.path.join(self.base, "gzapp")
        self.write(project, "src/app.py", "x\n")
        corpus = os.path.join(project, ".agent-fabric", "memory")
        self.write(corpus, "flutter-dev/domain/c.md",
                   slice_text(("cited", "See `operator/x.md`."), origins=(("agent-fabric", "agent-fabric"),)))
        doc = self.run_tool(corpus, "--project", "gzapp", "--known-dir", "operator", operator=self.operator)
        row = {p["path"]: p for s in doc["sections"] for p in s["paths"]}["operator/x.md"]
        self.assertEqual(row["status"], "stale-hard", doc)
        self.assertIn("ADR-045 step D", row.get("why", ""), row)

    def test_an_engine_that_still_has_operator_keeps_judging_the_nested_path_in_its_tree(self):
        self.write(self.engine, "operator/docs/legal/x.md", "x\n")
        self.engine_slice(("cited", f"See `{self.NESTED_CITED}`."))
        _doc, paths, _anchors = self.nested_rows(self.operator)
        self.assertEqual(paths[self.NESTED_CITED]["status"], "exists", paths)

if __name__ == "__main__":
    unittest.main(verbosity=1)
