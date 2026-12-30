#!/usr/bin/env python3
"""The marker that says a run has no operator by design (roots.ENV_CHECKS_ELSEWHERE, set by agent-fabric's CI probes
(ci.yml, stripped-nightly.yml) once origin/main or the head under test keeps no operator tree, and by tests/stripped_run.py's
ci_env for every file it runs: ADR-045, A 2026-12-12), and its three readers: the live-data helpers of
tests/instance_fixtures, the corpus lint and `routing.py check`. Each in the three cases the owner's choice names:

  marker set, no operator tree     the operator-data check says it was skipped, one line naming it, and the run passes
                                   on that account alone; an engine check beside it still runs and still fails;
  marker unset, no operator tree   today's loud failure, unchanged;
  an operator tree present         the check runs, marker or not (a file the tree lacks still fails).

Every tree here is a fixture: the operator's own data is never read, so the file passes on a stripped copy and after
move-plan step D alike."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import roots  # noqa: E402
from instance_fixtures import login_home_at, own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
from test_lint import make_base  # noqa: E402 — the lint suite's minimal fabric, operator/ included
from test_routing import scratch_root  # noqa: E402 — the routing suite's engine copy with the fixture overlay

MARKER = roots.ENV_CHECKS_ELSEWHERE
LINT = os.path.join(ROOT, "tools", "fabric", "lint.py")
ROUTING = os.path.join(ROOT, "tools", "fabric", "routing.py")


def env(marker: bool, **extra: str) -> dict[str, str]:
    """The caller's environment less any operator or marker of its own, then the case's."""
    e = {k: v for k, v in os.environ.items() if k not in (roots.ENV_OPERATOR, MARKER)}
    if marker:
        e[MARKER] = "1"
    e.update(extra)
    return e


def read_json(path: str):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def run(argv: list[str], environ: dict[str, str]) -> tuple[int, str]:
    p = subprocess.run(argv, capture_output=True, text=True, env=environ, timeout=600, stdin=subprocess.DEVNULL)
    return p.returncode, p.stdout + p.stderr


class Predicate(unittest.TestCase):
    """roots.operator_checks_elsewhere: exactly "1", and no operator tree, and nothing else."""

    def test_only_the_marker_and_an_absent_tree_together(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, "none")
            self.assertTrue(roots.operator_checks_elsewhere({MARKER: "1"}, root=missing))
            self.assertFalse(roots.operator_checks_elsewhere({}, root=missing), "no marker: an absent tree stays loud")
            self.assertFalse(roots.operator_checks_elsewhere({MARKER: "1"}, root=tmp), "a tree present: the checks run")
            for other in ("0", "", "true", "yes", " 1"):
                self.assertFalse(roots.operator_checks_elsewhere({MARKER: other}, root=missing), other)
            # The tree is operator_root()'s when none is handed: an exported operator that does not exist is absent.
            self.assertTrue(roots.operator_checks_elsewhere({MARKER: "1", roots.ENV_OPERATOR: missing}))
            self.assertFalse(roots.operator_checks_elsewhere({MARKER: "1", roots.ENV_OPERATOR: tmp}))
            # Unexported, the tree is the login's clone (step D): absent there, the checks are elsewhere; never the
            # operator/ of an engine tree, which no longer selects it.
            os.makedirs(os.path.join(tmp, "operator"))
            with login_home_at(roots, missing):
                self.assertTrue(roots.operator_checks_elsewhere({MARKER: "1", "AGENT_FABRIC_ROOT": tmp}),
                                "<home>/projects/blueteam-fabric is absent, whatever <engine>/operator holds")
            with login_home_at(roots, tmp):
                os.makedirs(os.path.join(tmp, "projects", "blueteam-fabric"))
                self.assertFalse(roots.operator_checks_elsewhere({MARKER: "1"}), "the login's clone is there")


# A child that imports instance_fixtures (OPERATOR and the marker are read at its import) and reads one path.
LIVE_PROBE = """
import sys
sys.path.insert(0, sys.argv[1])
import instance_fixtures as f
try:
    f.{call}(*sys.argv[2:])
    print("RESULT read")
except f.OperatorAbsent as e:
    print("RESULT skipped", e)
except AssertionError as e:
    print("RESULT failed", e)
"""


class LiveHelpers(unittest.TestCase):

    def probe(self, call: str, operator: str, marker: bool, *args: str) -> str:
        code, out = run([sys.executable, "-c", LIVE_PROBE.format(call=call), HERE, *args],
                        env(marker, **{roots.ENV_OPERATOR: operator}))
        self.assertEqual(code, 0, out)
        return out

    def test_no_operator_and_the_marker_skips_naming_the_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            op = os.path.join(tmp, "operator")
            path = os.path.join(op, "policies", "hygiene.json")
            out = self.probe("live", op, True, path)
            self.assertIn("RESULT skipped", out)
            self.assertIn(f"SKIP operator data not read: {path}", out, "the line names what was not read, before the case ends")
            self.assertIn(f"{MARKER}=1", out)
            self.assertIn("RESULT skipped", self.probe("live_glob", op, True, os.path.join(op, "projects"), "*/x.json"))

    def test_no_operator_and_no_marker_fails_naming_each_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            op = os.path.join(tmp, "operator")
            out = self.probe("live", op, False, os.path.join(op, "policies", "hygiene.json"))
            self.assertIn("RESULT failed operator data not found", out)
            self.assertNotIn("SKIP", out)

    def test_an_operator_present_is_read_marker_or_not_and_a_file_it_lacks_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            op = os.path.join(tmp, "operator")
            os.makedirs(os.path.join(op, "policies"))
            present = os.path.join(op, "policies", "hygiene.json")
            with open(present, "w", encoding="utf-8") as fh:
                fh.write("{}")
            for marker in (True, False):
                self.assertIn("RESULT read", self.probe("live", op, marker, present), marker)
                out = self.probe("live", op, marker, os.path.join(op, "policies", "absent.json"))
                self.assertIn("RESULT failed", out, f"marker {marker}: a tree that lacks the file is a failure, never a skip")
                out = self.probe("live_glob", op, marker, os.path.join(op, "policies"), "*.yaml")
                self.assertIn("RESULT failed", out, f"marker {marker}: a glob matching nothing in a present tree fails")


class CorpusLint(unittest.TestCase):
    """make_base's fabric holds its operator at <fabric>/operator; without it, it is a fabric after step D."""

    def fabric(self, tmp: str, operator: bool) -> str:
        fabric = make_base(tmp)
        # The repository's own licence, which lint judges whatever the operator: an engine file a fabric carries.
        shutil.copy2(os.path.join(ROOT, "REUSE.toml"), os.path.join(fabric, "REUSE.toml"))
        shutil.copytree(os.path.join(ROOT, "LICENSES"), os.path.join(fabric, "LICENSES"))
        if not operator:
            shutil.rmtree(os.path.join(fabric, "operator"))
        return fabric

    def lint(self, fabric: str, marker: bool) -> tuple[int, str]:
        # The fixture names its operator, present or not: unexported, lint would read the login's clone.
        return run([sys.executable, LINT, "--fabric", fabric, "--no-siblings"],
                   env(marker, **{roots.ENV_OPERATOR: os.path.join(fabric, "operator")}))

    def test_no_operator_and_the_marker_skips_each_operator_rule_by_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self.lint(self.fabric(tmp, operator=False), True)
            self.assertEqual(code, 0, out)
            skipped = [line for line in out.splitlines() if line.startswith("corpus lint: SKIPPED ")]
            for label in ("the role catalogue", "the roles as adapted", "the signing policy", "the routing profiles",
                          "the contributors' entries", "the hosts registry", "the projects' clients",
                          "the arm.json boundary and its history", "the domain memory", "the decision records"):
                self.assertTrue(any(line.startswith(f"corpus lint: SKIPPED {label}") for line in skipped), (label, out))
            self.assertTrue(all(f"{MARKER}=1" in line for line in skipped), skipped)
            self.assertEqual(len(skipped), len(set(skipped)), "one line per rule")
            self.assertIn(f"{len(skipped)} operator rule(s) SKIPPED", out, "the last line counts them, never a bare clean")

    def test_no_operator_and_no_marker_fails_naming_each_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self.lint(self.fabric(tmp, operator=False), False)
            self.assertEqual(code, 1, out)
            self.assertIn("identities/roles/catalog.json: missing", out)
            self.assertNotIn("SKIPPED", out)

    def test_an_operator_present_is_linted_marker_or_not(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fabric = self.fabric(tmp, operator=True)
            for marker in (True, False):
                code, out = self.lint(fabric, marker)
                self.assertEqual(code, 0, out)
                self.assertNotIn("SKIPPED", out, marker)
            # A defect in the operator's data is found with the marker set: the marker never stands in for a tree.
            catalog = os.path.join(fabric, "operator", "identities", "roles", "catalog.json")
            doc = read_json(catalog)
            doc["roles"].append({**doc["roles"][0], "id": "no-such-role"})
            with open(catalog, "w", encoding="utf-8") as fh:
                json.dump(doc, fh)
            code, out = self.lint(fabric, True)
            self.assertEqual(code, 1, out)
            self.assertIn("role 'no-such-role' has no identities/roles/no-such-role/ directory", out)

    def test_the_marker_never_hides_an_engine_rule(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fabric = self.fabric(tmp, operator=False)
            os.remove(os.path.join(fabric, "runtime", "control", "agent-fabric-agentd.service"))
            with open(os.path.join(fabric, "REUSE.toml"), "a", encoding="utf-8") as fh:
                fh.write('\n[[annotations]]\npath = "x"\nSPDX-License-Identifier = "MIT"\n')
            code, out = self.lint(fabric, True)
            self.assertEqual(code, 1, out)
            self.assertIn("agent-fabric-agentd.service: is missing", out)
            self.assertIn("REUSE.toml: assigns 'MIT' to x", out, "the licence's engine half runs with the registry's skipped")
            self.assertIn("corpus lint: SKIPPED the role catalogue", out)

    def test_the_engines_own_decision_records_are_judged_under_the_marker(self) -> None:
        # The engine's records as committed (docs/adr is the engine's own; the operator's are under operator/): their
        # live-check Evidence and "gzapp's ADR-075" need the operator's data and are said skipped; the rest is judged.
        records = roots.engine_adr_dir(engine=ROOT)
        # The stripped run (tests/stripped_run.py) removes docs/adr whole as instance data (instance_fixtures'
        # INSTANCE_PATHS), so there are no committed records to judge: said, not passed.
        if not os.path.isdir(records):
            self.skipTest(f"no engine decision records at {records} (a stripped copy): the case needs the committed ones")
        with tempfile.TemporaryDirectory() as tmp:
            fabric = self.fabric(tmp, operator=False)
            shutil.copytree(records, os.path.join(fabric, "docs", "adr"))
            code, out = self.lint(fabric, True)
            self.assertEqual(code, 0, out)
            self.assertIn("corpus lint: SKIPPED the decision records' operator half", out)
            index = os.path.join(fabric, "docs", "adr", "index.json")
            with open(index, encoding="utf-8") as fh:
                text = fh.read()
            with open(index, "w", encoding="utf-8") as fh:
                fh.write(text.replace('"Decision records"', '"Decision notes"', 1))
            code, out = self.lint(fabric, True)
            self.assertEqual(code, 1, out)
            self.assertIn("adr (engine tree): docs/adr/index.json: stale", out)


class RoutingCheck(unittest.TestCase):
    """scratch_root's engine routing files, with the operator's half (profiles, review grade) at <root>/operator."""

    def root(self, tmp: str, operator: bool) -> str:
        root = scratch_root(tmp)
        if not operator:
            shutil.rmtree(os.path.join(root, "operator"))
        return root

    def check(self, root: str, marker: bool) -> tuple[int, str]:
        return run([sys.executable, ROUTING, "--fabric", root, "check"],
                   env(marker, **{roots.ENV_OPERATOR: os.path.join(root, "operator")}))

    def test_no_operator_and_the_marker_skips_the_review_grade_by_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self.check(self.root(tmp, operator=False), True)
            self.assertEqual(code, 0, out)
            self.assertIn("routing: SKIPPED the review grade", out)
            self.assertIn("routing/policies/review-grade.json", out)
            self.assertIn("routing: SKIPPED the profiles overlay", out)
            self.assertIn("routing: clean", out)

    def test_no_operator_and_no_marker_fails_naming_each_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp, operator=False)
            code, out = self.check(root, False)
            self.assertEqual(code, 1, out)
            # Each missing file is named where it was looked for, never read as an empty grade (F4, review of #890).
            operator = os.path.join(root, "operator")
            self.assertIn(f"review-grade.json: not found at {roots.routing_policy('review-grade.json', root=operator)}", out)
            self.assertIn(f"profiles.json: not found at {roots.routing_profiles(root=operator)}", out)
            self.assertNotIn("is not in routing/policies/review-grade.json", out)
            self.assertNotIn("SKIPPED", out)

    def test_an_operator_present_is_checked_marker_or_not(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp, operator=True)
            for marker in (True, False):
                code, out = self.check(root, marker)
                self.assertEqual((code, "SKIPPED" in out), (0, False), out)
            grade = roots.routing_policy("review-grade.json", root=os.path.join(root, "operator"))
            doc = read_json(grade)
            doc["models"] = [*doc["models"], "Not A Model"]
            with open(grade, "w", encoding="utf-8") as fh:
                json.dump(doc, fh)
            code, out = self.check(root, True)
            self.assertEqual(code, 1, out)
            self.assertIn("review-grade.json: 'Not A Model' is not a model id", out)

    def test_the_marker_never_hides_an_engine_rule(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp, operator=False)
            path = os.path.join(root, "routing", "effort.json")
            doc = read_json(path)
            klass = sorted(doc["classes"])[0]
            doc["classes"][klass] = "bogus"
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(doc, fh)
            code, out = self.check(root, True)
            self.assertEqual(code, 1, out)
            self.assertIn(f"routing/effort.json: classes.{klass} is 'bogus', not one of", out)
            self.assertIn("routing: SKIPPED the review grade", out)


if __name__ == "__main__":
    unittest.main()
