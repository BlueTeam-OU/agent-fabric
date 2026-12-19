#!/usr/bin/env python3
"""The engine's hashes of the operator's hygiene literals (agent-fabric ADR-050 §5 rule 12, A 2026-12-12): the
generator (tools/fabric/hygiene.py, `fabric-hygiene`), the lint rule that reads them (lint_rules/docs.py
hashed_findings, over lint_rules/hygiene_hashes.py), and the engine's generic patterns, which hold with no operator.

Every tree is a fixture and every literal invented (zorblax, quindar, frobnitz): a real name in a test would be the leak
the rule is for. Kills: a hashed rule that needs the operator; one blind to a spelling the name rule refuses (joined,
-, _, any case, a digit tail, a first and last name glued to further letters); one that gives a one-word name a tail; one that joins words across a path's slash or a string concatenation; a program that no
longer exempts its project's id; a generator whose bytes change between two runs or carry anything but the hashed content; a drift check that
prints a literal or a hash; a prefix test whose memory grows with the square of a word's length; an `add` that writes the list without the hashes, or twice, or whose rerun leaves hashes behind the list; generic patterns that still
need the operator's list."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tracemalloc
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import roots  # noqa: E402
import hygiene  # noqa: E402
from lint_rules import docs  # noqa: E402
from lint_rules import hygiene_hashes as hh  # noqa: E402
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
from test_lint import PROJECT as DEMO, SLICE, make_base, proj  # noqa: E402 — the lint suite's minimal fabric, operator/ included

LINT = os.path.join(ROOT, "tools", "fabric", "lint.py")
TOOL = os.path.join(ROOT, "tools", "fabric", "hygiene.py")
MARKER = roots.ENV_CHECKS_ELSEWHERE

NAME = "Zorblax Quindar"
PROJECT = "frobnitz-widgets"
REPO = "widgetry-core"          # a repository name that is no project id
PROGRAM = "frobnitz-widgets"    # the project's own binary, named as the project
UPSTREAM = "quuxforge"          # the project's old id, a fork's upstream name: writable, as the literal rule leaves it
LITERALS = ("zorblax", "quindar", "frobnitz", "widgetry")


def write(path: str, text: str) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def read_json(path: str):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def read_text(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def operator_tree(tmp: str, programs: bool = True, old_id_is_a_repository: bool = False,
                  names: tuple[str, ...] = ("zorblax", "quindar", NAME)) -> str:
    """An operator with one project (one extra repository name, its program) and a hygiene list naming one person
    in `names`; with `old_id_is_a_repository`, the project's old id is also one of its remotes' repository names."""
    op = os.path.join(tmp, "op")
    entry = {"client": "x", "remotes": [f"git@github.com:org/{PROJECT}.git", f"https://github.com/org/{REPO}"],
             "renamed_from": [UPSTREAM]}
    if old_id_is_a_repository:
        entry["remotes"].append(f"git@github.com:upstream/{UPSTREAM}.git")
    if programs:
        entry["programs"] = [PROGRAM]
    write(os.path.join(op, "projects", "registry.json"),
          json.dumps({"projects": {"agent-fabric": {"remotes": ["git@github.com:org/agent-fabric.git"]}, PROJECT: entry}}))
    write(os.path.join(op, "policies", "hygiene.json"),
          '{\n  "description": "fixture",\n  "patterns": [\n'
          '    {"pattern": "(?<![a-z0-9])zorblax[0-9]*(?![a-z0-9])", "flags": "i", "label": "person\'s name", '
          '"refer_as": "the tester", "literals": ' + json.dumps(list(names)) + '}\n  ]\n}\n')
    return op


def engine_tree(tmp: str, op: str) -> str:
    """An engine checkout: the marker module, a generic file to leak into, and the hashes built from `op`."""
    eng = os.path.join(tmp, "eng")
    write(os.path.join(eng, roots.ENGINE_MARKER), "# the engine marker\n")
    write(os.path.join(eng, "bin", "fabric-x"), "#!/bin/sh\necho clean\n")
    hygiene.export(eng, op)
    return eng


def lint_lines(eng: str) -> list[str]:
    return docs.hashed_findings(eng)


class Spellings(unittest.TestCase):
    """The hashed rule on an engine with no operator anywhere: the hashes alone judge it."""

    def leak(self, text: str, **tree) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            eng = engine_tree(tmp, operator_tree(tmp, **tree))
            shutil.rmtree(os.path.join(tmp, "op"))
            write(os.path.join(eng, "bin", "fabric-x"), f"#!/bin/sh\n{text}\n")
            return lint_lines(eng)

    def test_a_literal_in_engine_text_is_refused_by_its_hash(self) -> None:
        found = self.leak("echo signed by Zorblax")
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("bin/fabric-x:2: a name or handle on the fleet's hygiene list"), found)
        self.assertIn(hh.HASHES_FILE, found[0])
        self.assertNotIn("zorblax", found[0].casefold(), "a name's finding says the place, never the name: lint output is a CI log")

    def test_every_spelling_of_a_name_is_refused(self) -> None:
        for text in ("zorblax_quindar", "ZORBLAX-QUINDAR", "ZorblaxQuindar", "zorblaxquindar7", "Zorblax  Quindar",
                     "quindar.zorblax", "gh:zorblax01", "KEY_ZORBLAX_QUINDAR_X"):
            self.assertTrue(self.leak(f"echo {text}"), text)

    def test_a_project_and_a_repository_in_every_spelling(self) -> None:
        for text in ("FROBNITZ_WIDGETS_PORT", "Frobnitz.Widgets", "frobnitz_widgets", "widgetry-core", "WIDGETRY_CORE"):
            found = self.leak(f"echo {text}")
            self.assertTrue(found and "a managed project or repository" in found[0], (text, found))

    def test_a_two_word_name_glued_to_further_letters_is_refused(self) -> None:
        # The operator's pattern for a first and last name joined takes any tail: a CamelCase or run-together handle
        # built from it, with or without a separator inside the name, at the start of a word.
        for text in ("ZorblaxQuindarGE", "zorblaxquindarblueteam", "CLAUDE_APIKEY_ZORBLAXQUINDARGE", "zorblax-quindarge",
                     "Zorblax QuindarX2"):
            found = self.leak(f"echo {text}")
            self.assertTrue(found and "a name or handle" in found[0], (text, found))

    def test_a_two_word_name_listed_alone_is_refused_glued_across_its_separator(self) -> None:
        # What `fabric-hygiene add` writes for a first and last name: the joined literal only, neither word listed on
        # its own. No one-word run matches here, so only the two-word prefix test refuses these.
        joined = (NAME,)
        for text in ("zorblax-quindarxy", "Zorblax Quindarxy", "zorblax_QuindarGE", "KEY_ZORBLAX_QUINDARXY"):
            found = self.leak(f"echo {text}", names=joined)
            self.assertTrue(found and "a name or handle" in found[0], (text, found))
        for text in ("zorblax", "quindarxy", "zorblaxian quindar"):
            self.assertEqual(self.leak(f"echo {text}", names=joined), [], text)

    def test_a_glued_tail_is_a_two_word_names_alone(self) -> None:
        # The controls: a one-word name glued to letters is another word, as the name patterns' boundary says; a tail
        # on the other order of the words, or letters before the name, is no spelling the operator's pattern refuses.
        for text in ("zorblaxian", "Quindarberg", "quindarzorblaxge", "xzorblaxquindar", "prezorblaxquindar"):
            self.assertEqual(self.leak(f"echo {text}"), [], text)

    def test_words_that_do_not_match_pass(self) -> None:
        for text in ("zorblaxian", "the quindars", "frobnitz alone", "widgets", "frobnitz/widgets is a path",
                     '"frobnitz" + "-widgets"', "frobnitz widgets", "widgetry core", "frobnitz-widgets7"):
            self.assertEqual(self.leak(f"echo {text}"), [], text)

    def test_an_old_id_stays_writable(self) -> None:
        self.assertEqual(self.leak(f"echo built on {UPSTREAM}"), [], "renamed_from is not hashed: upstream's name stays")

    def test_an_old_id_that_is_also_a_repository_name_is_refused(self) -> None:
        # The hashes judge a spelling, not the field it came from: an old id the registry also lists as a repository
        # name is hashed as that name (policies/repo-lifecycle/SKILL.md, ADR-050 rule 12).
        found = self.leak(f"echo built on {UPSTREAM}", old_id_is_a_repository=True)
        self.assertTrue(found and "a managed project or repository" in found[0], found)

    def test_a_declared_program_exempts_the_id_inside_it(self) -> None:
        self.assertEqual(self.leak("systemctl start frobnitz-widgets.service"), [])
        self.assertTrue(self.leak("export FROBNITZ_WIDGETS_PORT=1"), "the program is its exact spelling, not every one")
        with tempfile.TemporaryDirectory() as tmp:
            eng = engine_tree(tmp, operator_tree(tmp, programs=False))
            write(os.path.join(eng, "bin", "fabric-x"), "#!/bin/sh\nsystemctl start frobnitz-widgets.service\n")
            self.assertTrue(lint_lines(eng), "without the program the same line is refused: the exemption is the program's")

    def test_a_tree_with_the_engines_code_and_no_hashes_is_a_finding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eng = engine_tree(tmp, operator_tree(tmp))
            os.remove(os.path.join(eng, hh.HASHES_FILE))
            self.assertEqual(len(lint_lines(eng)), 1)
            self.assertIn("missing", lint_lines(eng)[0])
            write(os.path.join(eng, hh.HASHES_FILE), json.dumps({"scheme": "other/v0"}))
            self.assertIn("is not scheme", lint_lines(eng)[0])
            for kind in hh.KINDS:
                # Every kind in turn: a file of the right scheme that lacks one must name it, not read as empty.
                write(os.path.join(eng, hh.HASHES_FILE), json.dumps(
                    {"scheme": hh.SCHEME, "max_words": 3, **{k: [] for k in hh.KINDS if k != kind}}))
                self.assertIn(f"has no {kind}", lint_lines(eng)[0], kind)
            os.remove(os.path.join(eng, roots.ENGINE_MARKER))
            os.remove(os.path.join(eng, hh.HASHES_FILE))
            self.assertEqual(lint_lines(eng), [], "a data tree with no engine code has no hashes to keep")


class Generator(unittest.TestCase):

    def test_deterministic_sorted_and_free_of_literals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            op = operator_tree(tmp)
            eng = engine_tree(tmp, op)
            with open(os.path.join(eng, hh.HASHES_FILE), encoding="utf-8") as fh:
                first = fh.read()
            self.assertFalse(hygiene.export(eng, op), "a second run over the same operator changes nothing")
            doc = json.loads(first)
            self.assertEqual(doc["scheme"], hh.SCHEME)
            self.assertEqual(doc["max_words"], 2)
            for kind in hh.KINDS:
                self.assertEqual(doc[kind], sorted(set(doc[kind])), kind)
            self.assertEqual(doc["names"], sorted({hh.literal_hash(x) for x in ("zorblax", "quindar", "zorblaxquindar")}))
            self.assertEqual(doc["name_prefixes"], [hh.literal_hash("zorblaxquindar")], "the two-word name alone")
            self.assertEqual(doc["projects"], sorted({hh.literal_hash(PROJECT), hh.literal_hash(REPO)}),
                             "agent-fabric's own id and repository are not hashed")
            self.assertEqual(doc["programs"], [hh.token_hash(PROGRAM)], "a program is hashed as it is spelled")
            for word in LITERALS:
                self.assertNotIn(word, first.casefold())
            self.assertEqual(set(doc), {"_comment", "scheme", "max_words", *hh.KINDS},
                             "nothing but the hashed content: no commit, time, host or path to change the bytes")


def tool(*argv: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in (roots.ENV_OPERATOR, MARKER)}
    return subprocess.run([sys.executable, TOOL, *argv], capture_output=True, text=True, env=env, timeout=120)


class Commands(unittest.TestCase):

    def test_check_hashes_says_counts_and_never_a_literal_or_a_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            op = operator_tree(tmp)
            eng = engine_tree(tmp, op)
            r = tool("check-hashes", "--engine", eng, "--operator", op)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, f"{hh.HASHES_FILE}: missing 0, stale 0"), r.stderr)
            reg = os.path.join(op, "projects", "registry.json")
            doc = read_json(reg)
            doc["projects"]["quuxnet"] = {"remotes": ["git@github.com:org/quuxnet.git"]}
            doc["projects"].pop(PROJECT)
            write(reg, json.dumps(doc))
            r = tool("check-hashes", "--engine", eng, "--operator", op)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("missing 1, stale 3", r.stdout, "quuxnet is new; the project, its repository and its program are gone")
            out = (r.stdout + r.stderr).casefold()
            for word in (*LITERALS, "quuxnet"):
                self.assertNotIn(word, out)
            self.assertIsNone(re.search(r"[0-9a-f]{64}", out), "no hash either")
            r = tool("check-hashes", "--engine", os.path.join(tmp, "nowhere"), "--operator", op)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_add_writes_the_entry_and_the_hashes_together_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            op = operator_tree(tmp)
            eng = engine_tree(tmp, op)
            listed = os.path.join(op, "policies", "hygiene.json")
            r = tool("add", "Vexwell Ombry", "--refer-as", "the auditor", "--engine", eng, "--operator", op)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("vexwell", (r.stdout + r.stderr).casefold())
            doc = read_json(listed)
            entry = doc["patterns"][-1]
            self.assertEqual((len(doc["patterns"]), entry["literals"], entry["refer_as"], entry["flags"]),
                             (2, ["Vexwell Ombry"], "the auditor", "i"))
            pattern = re.compile(entry["pattern"], re.I)
            for text in ("vexwell ombry", "VEXWELL_OMBRY", "VexwellOmbry2", "vexwell-ombry-ge", "VexwellOmbryGE",
                         "KEY_VEXWELLOMBRYX"):
                self.assertTrue(pattern.search(text), text)
            for text in ("vexwellian ombry", "vexwell/ombry", "xvexwellombry"):
                self.assertFalse(pattern.search(text), text)
            with open(listed, encoding="utf-8") as fh:
                self.assertEqual(fh.read().count("\n"), 7, "one line per entry: the list keeps its hand format")
            hashes = read_json(os.path.join(eng, hh.HASHES_FILE))
            self.assertIn(hh.literal_hash("vexwell ombry"), hashes["names"])
            self.assertEqual(tool("check-hashes", "--engine", eng, "--operator", op).returncode, 0)
            before = read_text(listed)
            r = tool("add", "VEXWELL-OMBRY", "--engine", eng, "--operator", op)
            self.assertEqual((r.returncode, "already" in r.stdout), (0, True), r.stdout + r.stderr)
            self.assertEqual(read_text(listed), before, "a spelling of a listed literal writes nothing")

    def test_add_whose_hashes_cannot_be_written_leaves_both_files_as_they_were(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            op = operator_tree(tmp)
            listed = os.path.join(op, "policies", "hygiene.json")
            before = read_text(listed)
            nowhere = os.path.join(tmp, "no-engine")    # no tools/fabric/ to write the hashes into
            r = tool("add", "Vexwell Ombry", "--engine", nowhere, "--operator", op)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertEqual(read_text(listed), before, "the list is not written ahead of hashes that failed")
            self.assertEqual(os.listdir(os.path.dirname(listed)), ["hygiene.json"],
                             "no temporary file is left holding the literal")
            eng = engine_tree(tmp, op)
            r = tool("add", "Vexwell Ombry", "--engine", eng, "--operator", op)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("added one entry", r.stdout)
            self.assertEqual(tool("check-hashes", "--engine", eng, "--operator", op).returncode, 0)

    def test_a_rerun_repairs_hashes_that_fell_behind_the_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            op = operator_tree(tmp)
            eng = engine_tree(tmp, op)
            stale = read_text(os.path.join(eng, hh.HASHES_FILE))
            self.assertEqual(tool("add", "Vexwell Ombry", "--engine", eng, "--operator", op).returncode, 0)
            write(os.path.join(eng, hh.HASHES_FILE), stale)    # the list holds the literal, the hashes do not
            self.assertEqual(tool("check-hashes", "--engine", eng, "--operator", op).returncode, 1)
            r = tool("add", "Vexwell Ombry", "--engine", eng, "--operator", op)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(f"already on the operator's policies/hygiene.json; {hh.HASHES_FILE}: written", r.stdout)
            self.assertEqual(tool("check-hashes", "--engine", eng, "--operator", op).returncode, 0)


def env(marker: bool) -> dict[str, str]:
    e = {k: v for k, v in os.environ.items() if k not in (roots.ENV_OPERATOR, MARKER)}
    if marker:
        e[MARKER] = "1"
    return e


class PrefixTest(unittest.TestCase):
    """glued_to_name's incremental hash against the rule it implements, and its cost."""

    def test_the_same_digests_as_hashing_each_prefix_whole(self) -> None:
        for name, token, before in (("zorblaxquindar", "zorblaxquindarge", 7), ("zorblaxquindar", "zorblaxquindar", 7),
                                    ("zörblaxquindar", "zörblaxquindarx", 7), ("zorblaxquindar", "zorblaxquindarge", 14),
                                    ("zorblax", "zorblaxquindarge", 7)):
            prefixes = frozenset({hh.literal_hash(name)})
            whole = any(hh.token_hash(token[:k]) in prefixes for k in range(before + 1, len(token)))
            self.assertEqual(hh.glued_to_name(token, before, prefixes), whole, (token, before))
        self.assertTrue(hh.glued_to_name("zörblaxquindarx", 7, frozenset({hh.literal_hash("zörblaxquindar")})),
                        "a character of two UTF-8 bytes is hashed as token_hash hashes it")

    def test_a_long_run_costs_memory_linear_in_its_length(self) -> None:
        # Every prefix hashed whole through token_hash's cache kept each as a key: about 200 MB for 20,000 characters.
        run = "".join("0123456789abcdef"[(i * 7919) % 16] for i in range(20000)) + "q"
        tracemalloc.start()
        try:
            hh.glued_to_name(run, 0, frozenset({hh.literal_hash("zorblaxquindar")}))
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertLess(peak, 2 << 20, f"{peak} bytes for a 20,000-character run")


class CorpusLint(unittest.TestCase):
    """The whole lint, as agent-fabric's CI runs it after step D: no operator, the marker set."""

    def fabric(self, tmp: str) -> str:
        fabric = make_base(tmp)
        shutil.copy2(os.path.join(ROOT, "REUSE.toml"), os.path.join(fabric, "REUSE.toml"))
        shutil.copytree(os.path.join(ROOT, "LICENSES"), os.path.join(fabric, "LICENSES"))
        op = operator_tree(tmp)
        os.makedirs(os.path.join(fabric, "tools", "fabric"))
        hygiene.export(fabric, op)
        shutil.rmtree(os.path.join(fabric, "operator"))
        return fabric

    def lint(self, fabric: str, *extra: str) -> tuple[int, str]:
        # No operator, named so: unexported, lint would read the login's clone (move-plan step D).
        absent = {roots.ENV_OPERATOR: os.path.join(fabric, "operator")}
        p = subprocess.run([sys.executable, LINT, "--fabric", fabric, "--no-siblings", *extra], capture_output=True, text=True,
                           env={**env(True), **absent}, timeout=600, stdin=subprocess.DEVNULL)
        return p.returncode, p.stdout + p.stderr

    def test_a_slice_is_held_to_the_hashed_names_where_the_fleet_list_is_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fabric = self.fabric(tmp)
            wc = f"{DEMO}={os.path.join(tmp, 'wc-demo')}"
            said = "solution/who.md: a name or handle on the fleet's hygiene list, found by its hash"
            write(proj(fabric, "solution", "who.md"), SLICE.replace("A claim with provenance.", "Ask the tester first."))
            _code, out = self.lint(fabric, "--working-copy", wc)
            self.assertNotIn(said, out, "the control: the same slice without the name")
            write(proj(fabric, "solution", "who.md"), SLICE.replace("A claim with provenance.", "Ask Zorblax-Quindar first."))
            code, out = self.lint(fabric, "--working-copy", wc)
            self.assertEqual(code, 1, out)
            self.assertIn(said, out)
            self.assertNotIn("zorblax", out.casefold(), "a slice's finding names the label and the place, never the hit")

    def test_clean_then_a_hashed_literal_and_a_generic_shape_are_refused_with_no_operator(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fabric = self.fabric(tmp)
            code, out = self.lint(fabric)
            self.assertEqual(code, 0, out)
            self.assertIn("corpus lint: SKIPPED the fleet's hygiene list's own patterns", out)
            write(os.path.join(fabric, "runtime", "provisioning", "notes.md"), "# Notes\n\nAsk zorblax_quindar first.\n")
            with open(os.path.join(fabric, "identities", "prompt", "team.md"), "a", encoding="utf-8") as fh:
                fh.write("\nThe bridge listens on 10.20.30.40 here.\n")
            code, out = self.lint(fabric)
            self.assertEqual(code, 1, out)
            self.assertIn("runtime/provisioning/notes.md:3: a name or handle on the fleet's hygiene list", out)
            self.assertNotIn("zorblax", out.casefold(), "a generic file's finding names the place, never the hit")
            self.assertIn("identities/prompt/team.md: private-network address (10.0.0.0/8)", out,
                          "the generic patterns are the engine's: they run with no operator")


if __name__ == "__main__":
    unittest.main()
