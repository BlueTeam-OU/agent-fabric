#!/usr/bin/env python3
"""tools/fabric/github/repo_policy.py, fabric-repo-policy plan|verify|apply (arming steps C and E): the differences between a
repository's arming policy and the settings and ruleset GitHub holds, what is only advisory, what an unreadable
side means (never "no difference"), the exit codes and the --json shape. GitHub is a function answering by path;
the policy is the real arm_policy.render of a real policy, so what is compared is what apply writes."""
from __future__ import annotations

import base64
import contextlib
import copy
import io
import json
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import gh  # noqa: E402
from github import actions_policy, arm_policy, repo_policy  # noqa: E402

REPO = "O/R"
POLICY = arm_policy.validate({"required_checks": [{"context": "ci-ok", "app": "github-actions"}], "github": {"ruleset": "main protection"}})
QUEUE = arm_policy.validate({"mode": "queue", "method": "squash", "required_checks": [{"context": "ci-ok", "app": "github-actions"}],
                             "queue": {"build": 3}, "github": {"ruleset": "main protection"}})


class Github:
    """What GitHub holds for REPO: the repository's fields and one ruleset, as `policy` would write them; each can be
    spoiled by a test. Answers the three reads and the App lookup; records the paths asked."""

    def __init__(self, policy: dict, apps: dict | None = None):
        want = arm_policy.render(policy, apps)
        self.repository = dict(want["repository"])
        self.ruleset = copy.deepcopy(want["ruleset"])
        self.name = policy["github"]["ruleset"]
        self.asked, self.fail, self.others = [], None, []
        self.apps = {}
        self.writes = []          # (method, path, body) of each accepted write
        self.refuse = None        # a method whose write GitHub refuses
        self.keep = False         # accept a write and change nothing, as a GitHub that ignored it

    def __call__(self, path, **kw):
        self.asked.append(path)
        method = kw.get("method", "GET")
        if method != "GET":
            if method == self.refuse:
                raise gh.GhError(f"gh api {method} x", "HTTP 422 Validation Failed", status=422)
            self.writes.append((method, path, copy.deepcopy(kw.get("body"))))
            if not self.keep:
                if method == "PATCH":
                    self.repository.update(kw["body"])
                else:
                    self.ruleset = {**copy.deepcopy(kw["body"]), "id": 7}
            return {}
        if self.fail and self.fail in path:
            raise gh.GhError("gh api GET x", "HTTP 403", status=403)
        if path.startswith("apps/"):
            if path[5:] not in self.apps:
                raise gh.GhError("gh api GET x", "Not Found", status=404)
            return {"id": self.apps[path[5:]]}
        if path == f"repos/{REPO}":
            return dict(self.repository)
        if path == f"repos/{REPO}/rulesets?includes_parents=false":
            listed = [{"id": o, "name": f"other {o}"} for o in self.others]
            return listed + ([{"id": 7, "name": self.name}] if self.ruleset is not None else [])
        if path == f"repos/{REPO}/rulesets/7":
            return {**copy.deepcopy(self.ruleset), "id": 7}
        raise AssertionError(f"unexpected read: {path}")


def rule(gh_state: Github, kind: str) -> dict:
    return next(r for r in gh_state.ruleset["rules"] if r["type"] == kind)


class Differences(unittest.TestCase):
    def check(self, g: Github, policy: dict = POLICY) -> list[str]:
        return repo_policy.check(REPO, policy, g)

    def test_a_repository_as_the_policy_writes_it_has_no_difference(self):
        for policy in (POLICY, QUEUE):
            self.assertEqual(self.check(Github(policy), policy), [])

    def test_github_adds_fields_of_its_own_to_a_rule_and_that_is_not_a_difference(self):
        g = Github(POLICY)
        rule(g, "pull_request")["parameters"]["automatic_copilot_code_review_enabled"] = False
        g.ruleset["id"], g.ruleset["source"], g.ruleset["created_at"] = 7, "O/R", "x"
        self.assertEqual(self.check(g), [])

    def test_rule_order_is_not_a_difference(self):
        g = Github(POLICY)
        g.ruleset["rules"].reverse()
        self.assertEqual(self.check(g), [])

    def test_the_repository_fields_are_compared_and_the_merge_method_ones_are_advisory(self):
        g = Github(POLICY)
        g.repository.update(allow_squash_merge=True, allow_rebase_merge=True, delete_branch_on_merge=True, allow_auto_merge=False)
        found = self.check(g)
        self.assertEqual(found, ["repository allow_auto_merge is False, the policy wants True",
                                 "repository allow_squash_merge is True, the policy wants False (advisory)",
                                 "repository allow_rebase_merge is True, the policy wants False (advisory)",
                                 "repository delete_branch_on_merge is True, the policy wants False (advisory)"])
        self.assertEqual(repo_policy.blocking(found), ["repository allow_auto_merge is False, the policy wants True"])

    def test_a_missing_ruleset_is_a_difference_and_so_is_one_that_should_not_be_there(self):
        g = Github(POLICY)
        g.ruleset = None
        self.assertEqual(self.check(g), ["ruleset 'main protection' is missing"])
        g = Github(arm_policy.validate({"mode": "direct", "github": {"ruleset": "main protection"}}))
        g.ruleset = {"name": "main protection", "rules": []}
        found = repo_policy.check(REPO, arm_policy.validate({"mode": "direct", "github": {"ruleset": "main protection"}}), g)
        self.assertEqual(found, ["ruleset 'main protection' exists, and the policy's mode has no server-side rule"])

    def test_only_the_ruleset_the_policy_names_is_looked_at(self):
        g = Github(POLICY)
        g.others = [1, 2, 3]
        self.assertEqual(self.check(g), [])
        self.assertIn(f"repos/{REPO}/rulesets?includes_parents=false", g.asked)

    def test_a_rule_missing_extra_or_with_other_parameters_is_a_difference(self):
        g = Github(POLICY)
        g.ruleset["rules"] = [r for r in g.ruleset["rules"] if r["type"] != "required_signatures"]
        g.ruleset["rules"].append({"type": "creation"})
        rule(g, "pull_request")["parameters"]["require_code_owner_review"] = True
        found = self.check(g)
        self.assertEqual(sorted(found), sorted([
            "rule required_signatures is missing",
            "rule creation is on the ruleset, and the policy does not want it",
            "rule pull_request: require_code_owner_review is True, the policy wants False"]))

    def test_a_ruleset_that_allows_the_policys_method_and_more_is_advisory_one_that_lacks_it_is_not(self):
        g = Github(POLICY)
        rule(g, "pull_request")["parameters"]["allowed_merge_methods"] = ["merge", "squash"]
        found = self.check(g)
        self.assertEqual(found, ["rule pull_request: allowed_merge_methods is ['merge', 'squash'], the policy wants ['merge'] (advisory)"])
        self.assertEqual(repo_policy.blocking(found), [])
        rule(g, "pull_request")["parameters"]["allowed_merge_methods"] = ["squash", "rebase"]
        found = self.check(g)
        self.assertEqual(repo_policy.blocking(found), ["rule pull_request: allowed_merge_methods is ['squash', 'rebase'], the policy wants ['merge']"])
        rule(g, "pull_request")["parameters"]["allowed_merge_methods"] = []
        self.assertEqual(len(repo_policy.blocking(self.check(g))), 1)

    def test_bypass_actors_a_token_cannot_see_are_said_and_do_not_refuse(self):
        g = Github(POLICY)
        del g.ruleset["bypass_actors"]
        found = self.check(g)
        self.assertEqual(found, ["ruleset bypass actors are not visible to this token, so none could be compared (advisory)"])
        self.assertEqual(repo_policy.blocking(found), [])

    def test_the_required_checks_are_compared_by_context_and_integration_id(self):
        g = Github(POLICY)
        rule(g, "required_status_checks")["parameters"]["required_status_checks"] = [{"context": "ci-ok"}, {"context": "fabric/armed"}]
        self.assertEqual(len(self.check(g)), 1)
        self.assertIn("required checks are [('ci-ok', None), ('fabric/armed', None)], the policy wants [('ci-ok', 15368), ('fabric/armed', None)]",
                      self.check(g)[0])
        rule(g, "required_status_checks")["parameters"]["required_status_checks"] = [{"context": "ci-ok", "integration_id": 15368},
                                                                                     {"context": "fabric/armed"}]
        self.assertEqual(self.check(g), [])

    def test_the_ruleset_target_enforcement_conditions_and_bypass_actors_are_compared(self):
        g = Github(POLICY)
        g.ruleset.update(enforcement="evaluate", target="tag", bypass_actors=[{"actor_id": 5, "actor_type": "Team", "bypass_mode": "always"}])
        g.ruleset["conditions"] = {"ref_name": {"include": ["refs/heads/other"], "exclude": []}}
        found = self.check(g)
        self.assertEqual(len(found), 4)
        self.assertTrue(all(line.startswith("ruleset ") for line in found), found)

    def test_a_queue_rules_parameters_are_compared_with_the_schemas_names_mapped(self):
        g = Github(QUEUE)
        rule(g, "merge_queue")["parameters"]["max_entries_to_build"] = 9
        self.assertEqual(self.check(g, QUEUE), ["rule merge_queue: max_entries_to_build is 9, the policy wants 3"])

    def test_an_app_arm_policy_does_not_know_is_asked_of_github_and_its_id_compared(self):
        policy = arm_policy.validate({"required_checks": [{"context": "x", "app": "circleci"}], "github": {"ruleset": "main protection"}})
        g = Github(policy, {"circleci": 18001})
        g.apps = {"circleci": 18001}
        self.assertEqual(self.check(g, policy), [])
        self.assertIn("apps/circleci", g.asked)
        g.apps = {"circleci": 1}
        self.assertEqual(len(self.check(g, policy)), 1)
        g.apps = {}
        with self.assertRaises(repo_policy.Unreadable):
            self.check(g, policy)

    def test_an_app_slug_that_could_shape_a_request_path_is_refused_before_any_call(self):
        for slug in ("../x", "A", "a b", "a/b", "a?x=1"):
            policy = arm_policy.validate({"required_checks": [{"context": "x", "app": slug}]})
            g = Github(POLICY)
            with self.assertRaises(repo_policy.Unreadable, msg=slug):
                repo_policy.resolve_apps(policy, g)
            self.assertEqual(g.asked, [], slug)

    def test_a_read_that_fails_or_answers_in_another_shape_is_unreadable_never_no_difference(self):
        for path in (f"repos/{REPO}", "rulesets?", "rulesets/7"):
            g = Github(POLICY)
            g.fail = path
            with self.assertRaises(repo_policy.Unreadable, msg=path):
                self.check(g)
        g = Github(POLICY)
        del g.repository["allow_squash_merge"]
        with self.assertRaises(repo_policy.Unreadable):
            self.check(g)
        g = Github(POLICY)
        g.repository["allow_auto_merge"] = "yes"
        with self.assertRaises(repo_policy.Unreadable):
            self.check(g)

    def test_a_policy_that_cannot_be_mapped_is_unreadable(self):
        policy = arm_policy.validate({"required_checks": [{"context": "x", "app": "nobody-knows"}]})
        g = Github(POLICY)
        with self.assertRaises(repo_policy.Unreadable):
            repo_policy.check(REPO, policy, g)

    def test_only_reads_are_made(self):
        g = Github(POLICY)
        g.repository["allow_auto_merge"] = False
        self.check(g)          # Github raises AssertionError on any call that is not a GET


class Cli(unittest.TestCase):
    SOURCE = ("O/settings", {"mode": "owner-only"})       # a registered project with its own file, which sets a policy

    def run_cli(self, argv, g: Github | None = None, policy: dict = POLICY, load_error=None):
        out, err = io.StringIO(), io.StringIO()
        load = mock.Mock(side_effect=load_error) if load_error else mock.Mock(return_value=(policy, *self.SOURCE))
        with mock.patch.object(arm_policy, "load_with_file", load), mock.patch.object(gh, "this_repo", return_value=REPO):
            rc = repo_policy.run(argv, g or Github(policy), out, err)
        self.load = load
        return rc, out.getvalue(), err.getvalue()

    def test_no_difference_is_said_and_both_verbs_exit_zero(self):
        for verb in ("plan", "verify"):
            rc, out, _ = self.run_cli([verb, REPO])
            self.assertEqual((rc, out), (0, f"policy: repos/R.json in O/settings\n{REPO}: GitHub matches the arming policy\n"), verb)

    def test_plan_lists_the_differences_and_exits_zero_verify_exits_one(self):
        g = Github(POLICY)
        g.ruleset = None
        rc, out, _ = self.run_cli(["plan", REPO], g)
        self.assertEqual(rc, 0)
        self.assertIn("differs from the arming policy in 1 place(s)", out)
        self.assertIn("  ruleset 'main protection' is missing", out)
        rc, out2, _ = self.run_cli(["verify", REPO], g)
        self.assertEqual((rc, out2), (1, out))

    def test_verify_fails_on_an_advisory_difference_too(self):
        g = Github(POLICY)
        g.repository["allow_squash_merge"] = True
        rc, out, _ = self.run_cli(["verify", REPO], g)
        self.assertEqual(rc, 1)
        self.assertIn("(advisory)", out)

    def test_json_says_drift_blocking_and_every_difference(self):
        g = Github(POLICY)
        g.repository.update(allow_squash_merge=True, allow_auto_merge=False)
        rc, out, _ = self.run_cli(["verify", REPO, "--json"], g)
        d = json.loads(out)
        self.assertEqual((rc, d["drift"], d["repository"], d["verb"]), (1, True, REPO, "verify"))
        self.assertEqual(d["blocking"], ["repository allow_auto_merge is False, the policy wants True"])
        self.assertEqual(len(d["differences"]), 2)
        rc, out, _ = self.run_cli(["plan", "--json", REPO])
        self.assertEqual((rc, json.loads(out)["drift"]), (0, False))

    def test_the_repository_defaults_to_the_current_one_and_the_policy_is_loaded_for_it(self):
        rc, _, _ = self.run_cli(["verify"])
        self.assertEqual(rc, 0)
        self.load.assert_called_once()
        self.assertEqual(self.load.call_args.args[0], REPO)

    def test_usage_errors_exit_two_and_say_the_usage(self):
        for argv in ([], ["apply"], ["apply", REPO, "x/y"], ["plan", REPO, "x/y"], ["plan", "--force"], ["verify", "-x"],
                     ["plan", REPO, "--yes"], ["verify", REPO, "--yes"], ["apply", REPO, "--force"], ["plan", REPO, "--fleet-default"]):
            rc, out, err = self.run_cli(argv)
            self.assertEqual((rc, out), (2, ""), argv)
            self.assertIn("usage: fabric-repo-policy plan|verify", err)
            self.assertIn("apply <owner/repo> [--yes]", err)

    def test_a_repository_name_that_is_not_one_exits_two(self):
        for bad in ("../x", "o", "o/r r"):
            rc, _, err = self.run_cli(["plan", bad])
            self.assertEqual(rc, 2, bad)
            self.assertIn("is not an <owner>/<name>", err)

    def test_what_cannot_be_read_exits_two_for_both_verbs_and_says_why(self):
        g = Github(POLICY)
        g.fail = f"repos/{REPO}/rulesets/7"
        for verb in ("plan", "verify"):
            rc, out, err = self.run_cli([verb, REPO], g)
            self.assertEqual((rc, out), (2, ""), verb)
            self.assertIn("cannot be read", err)
        for e in (arm_policy.PolicyUnavailable("settings gone"), arm_policy.PolicyError("bad file")):
            rc, _, err = self.run_cli(["verify", REPO], load_error=e)
            self.assertEqual(rc, 2)
            self.assertIn(str(e), err)

    def test_the_shim_runs_the_module(self):
        import subprocess
        r = subprocess.run([os.path.join(HERE, "bin", "fabric-repo-policy")], capture_output=True, text=True, timeout=60,
                           env={"PATH": os.environ["PATH"], "AGENT_FABRIC_PYTHON": sys.executable})
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage: fabric-repo-policy plan|verify", r.stderr)

    def test_the_shim_header_names_the_actions_verbs(self):
        with open(os.path.join(HERE, "bin", "fabric-repo-policy"), encoding="utf-8") as f:
            header = f.read().split("set -uo pipefail", 1)[0]
        for line in ("fabric-repo-policy actions plan|verify <org> [--json]",
                     "fabric-repo-policy actions apply <org> [--yes] [--json]",
                     "tools/fabric/github/actions_policy.py"):
            self.assertIn(line, header)


class Apply(unittest.TestCase):
    """apply: the plan, then with --yes only what differs, exactly as render() says it, then a read-back."""
    run_cli = Cli.run_cli
    SOURCE = Cli.SOURCE

    def setUp(self):
        self.slept = []
        patch = mock.patch.object(repo_policy, "_sleep", self.slept.append)
        patch.start()
        self.addCleanup(patch.stop)

    def drifted(self, policy=POLICY) -> Github:
        g = Github(policy)
        g.repository.update(allow_auto_merge=False, allow_squash_merge=True)
        return g

    def render(self, policy=POLICY) -> dict:
        return arm_policy.render(policy)

    def test_no_difference_writes_nothing_and_says_so(self):
        for yes in ([], ["--yes"]):
            g = Github(POLICY)
            rc, out, _ = self.run_cli(["apply", REPO, *yes], g)
            self.assertEqual((rc, out, g.writes), (0, f"policy: repos/R.json in O/settings\n{REPO}: GitHub matches the arming policy\n", []), yes)

    def test_without_yes_it_is_plan_with_a_hint_and_writes_nothing(self):
        g = self.drifted()
        rc, plan, _ = self.run_cli(["plan", REPO], g)
        rc2, out, _ = self.run_cli(["apply", REPO], g)
        self.assertEqual((rc2, g.writes), (0, []))
        self.assertEqual(out, plan + "re-run with --yes to write\n")

    def test_yes_patches_only_the_differing_fields_with_renders_values_and_leaves_the_ruleset(self):
        g = self.drifted()
        rc, out, _ = self.run_cli(["apply", REPO, "--yes"], g)
        want = self.render()["repository"]
        self.assertEqual(g.writes, [("PATCH", f"repos/{REPO}", {"allow_auto_merge": want["allow_auto_merge"], "allow_squash_merge": want["allow_squash_merge"]})])
        self.assertEqual(rc, 0)
        self.assertIn("GitHub now matches the arming policy", out)

    def test_a_ruleset_that_exists_is_put_by_id_with_renders_body_and_one_that_does_not_is_posted(self):
        for policy in (POLICY, QUEUE):
            g = Github(policy)
            rule(g, "pull_request")["parameters"]["require_code_owner_review"] = True
            rc, _, _ = self.run_cli(["apply", REPO, "--yes"], g, policy)
            self.assertEqual((rc, g.writes), (0, [("PUT", f"repos/{REPO}/rulesets/7", self.render(policy)["ruleset"])]))
            g = Github(policy)
            g.ruleset = None
            rc, _, _ = self.run_cli(["apply", REPO, "--yes"], g, policy)
            self.assertEqual((rc, g.writes), (0, [("POST", f"repos/{REPO}/rulesets", self.render(policy)["ruleset"])]))

    def test_an_unknown_apps_id_from_github_reaches_the_written_body(self):
        policy = arm_policy.validate({"required_checks": [{"context": "x", "app": "circleci"}], "github": {"ruleset": "main protection"}})
        g = Github(policy, {"circleci": 18001})
        g.apps = {"circleci": 18001}
        g.ruleset = None
        self.run_cli(["apply", REPO, "--yes"], g, policy)
        checks = next(r for r in g.writes[0][2]["rules"] if r["type"] == "required_status_checks")
        self.assertEqual(checks["parameters"]["required_status_checks"], [{"context": "x", "integration_id": 18001}, {"context": "fabric/armed"}])

    def test_fields_then_ruleset_in_that_order(self):
        g = self.drifted()
        g.ruleset = None
        self.run_cli(["apply", REPO, "--yes"], g)
        self.assertEqual([w[0] for w in g.writes], ["PATCH", "POST"])

    def test_a_refused_patch_stops_before_the_ruleset_and_exits_one_saying_the_call_and_the_reason(self):
        g = self.drifted()
        g.ruleset = None
        g.refuse = "PATCH"
        rc, _, err = self.run_cli(["apply", REPO, "--yes"], g)
        self.assertEqual((rc, g.writes), (1, []))
        self.assertIn("gh api PATCH x", err)
        self.assertIn("HTTP 422 Validation Failed", err)

    def test_a_refused_ruleset_write_exits_one_and_says_the_fields_stay(self):
        g = self.drifted()
        g.ruleset = None
        g.refuse = "POST"
        rc, _, err = self.run_cli(["apply", REPO, "--yes"], g)
        self.assertEqual((rc, [w[0] for w in g.writes]), (1, ["PATCH"]))
        self.assertIn("a rerun is safe", err)
        g.refuse = None
        rc, _, _ = self.run_cli(["apply", REPO, "--yes"], g)       # the rerun writes only the ruleset
        self.assertEqual((rc, [w[0] for w in g.writes]), (0, ["PATCH", "POST"]))

    def test_a_read_back_that_still_differs_is_exit_one_and_names_what(self):
        g = self.drifted()
        g.keep = True
        rc, out, _ = self.run_cli(["apply", REPO, "--yes"], g)
        self.assertEqual((rc, len(g.writes)), (1, 1))
        self.assertIn("still differs after the write, in 2 place(s)", out)

    def test_a_read_back_that_lags_behind_the_write_is_repeated_until_it_matches(self):
        g = self.drifted()
        stale = copy.deepcopy(g.repository)
        reads = {"n": 0}
        def lagging(path, **kw):
            out = g(path, **kw)
            if path == f"repos/{REPO}" and kw.get("method", "GET") == "GET" and g.writes:
                reads["n"] += 1
                if reads["n"] <= 2:
                    return {**out, **stale}
            return out
        rc, out, _ = self.run_cli(["apply", REPO, "--yes"], lagging)
        self.assertEqual((rc, len(g.writes), self.slept), (0, 1, [1, 2]))
        self.assertIn("GitHub now matches the arming policy", out)

    def test_a_read_back_that_never_matches_waits_the_whole_bound_and_still_exits_one(self):
        g = self.drifted()
        g.keep = True
        rc, _, _ = self.run_cli(["apply", REPO, "--yes"], g)
        self.assertEqual((rc, self.slept), (1, list(repo_policy.READ_BACK_WAITS)))

    def test_a_matching_first_read_back_waits_for_nothing(self):
        self.run_cli(["apply", REPO, "--yes"], self.drifted())
        self.assertEqual(self.slept, [])

    def test_a_read_back_advisory_difference_counts(self):
        g = Github(POLICY)
        del g.ruleset["bypass_actors"]            # the token cannot see them: writing them does not make them visible
        g.keep = True
        rc, out, _ = self.run_cli(["apply", REPO, "--yes"], g)
        self.assertEqual((rc, [w[0] for w in g.writes]), (1, ["PUT"]))
        self.assertIn("(advisory)", out)

    def test_direct_mode_leaves_an_existing_ruleset_alone_says_so_and_does_not_verify(self):
        policy = arm_policy.validate({"mode": "direct", "github": {"ruleset": "main protection"}})
        g = Github(policy)
        g.ruleset = {"name": "main protection", "rules": []}
        rc, out, _ = self.run_cli(["apply", REPO, "--yes"], g, policy)
        self.assertEqual((rc, g.writes), (1, []))
        self.assertIn("left alone", out)
        self.assertEqual(self.slept, [])          # nothing was written, so there is no lag to wait out

    def test_json_names_the_writes_and_the_difference_left(self):
        g = self.drifted()
        rc, out, _ = self.run_cli(["apply", REPO, "--yes", "--json"], g)
        d = json.loads(out)
        self.assertEqual((rc, d["repository"], d["verb"], d["after"]), (0, REPO, "apply", []))
        self.assertEqual(len(d["written"]), 1)
        self.assertTrue(d["written"][0].startswith(f"PATCH repos/{REPO}"))
        self.assertEqual(len(d["differences"]), 2)

    def test_an_unreadable_side_exits_two_with_reads_only(self):
        g = self.drifted()
        g.fail = f"repos/{REPO}/rulesets/7"
        rc, _, _ = self.run_cli(["apply", REPO, "--yes"], g)
        self.assertEqual((rc, g.writes), (2, []))

    def test_an_unmappable_policy_writes_nothing(self):
        policy = arm_policy.validate({"required_checks": [{"context": "x", "app": "nobody-knows"}]})
        g = Github(POLICY)
        rc, _, err = self.run_cli(["apply", REPO, "--yes"], g, policy)
        self.assertEqual((rc, g.writes), (2, []))
        self.assertIn("cannot be looked up", err)

    def test_a_ruleset_answer_without_an_id_is_refused_before_the_first_write(self):
        g = self.drifted()
        rule(g, "pull_request")["parameters"]["require_code_owner_review"] = True
        real = g.__call__
        def no_id(path, **kw):
            r = real(path, **kw)
            if path.endswith("/rulesets/7") and isinstance(r, dict):
                r.pop("id", None)
            return r
        rc, _, err = self.run_cli(["apply", REPO, "--yes"], no_id)
        self.assertEqual((rc, g.writes), (2, []))
        self.assertIn("no id", err)

    def test_the_repository_name_is_required(self):
        rc, _, err = self.run_cli(["apply", "--yes"])
        self.assertEqual(rc, 2)


class Source(unittest.TestCase):
    """Where the policy comes from, with the real arm_policy.load and load_with_source: the registry, the clients file, the
    settings repository's contents and the fleet policy (fleet_policy, mocked to POLICY) are the only things answered by the test."""
    REGISTRY = {"projects": {"p": {"remotes": [f"https://github.com/{REPO}"], "client": "c"}}}
    CLIENTS = {"clients": {"c": {"settings_repo": "O/settings"}}}

    def world(self, g: Github, file: dict | None, registered: bool = True, settings_down: bool = False):
        def api(path, **kw):
            if path == f"repos/O/settings/contents/repos/R.json":
                if file is None:
                    raise gh.GhError("gh api GET x", "Not Found", status=404)
                return {"type": "file", "encoding": "base64", "content": base64.b64encode(json.dumps(file).encode()).decode()}
            if path == "repos/O/settings/contents/repos/R.git.md":   # load also reads the git.md (ADR-019 §5 rule 9); none here
                raise gh.GhError("gh api GET x", "Not Found", status=404)
            if path == "repos/O/settings":
                if settings_down:
                    raise gh.GhError("gh api GET x", "Not Found", status=404)
                return {}
            return g(path, **kw)
        return api

    def patched(self, registered=True):
        """The registry and the clients file as the files they are read from, and fleet_policy mocked to POLICY; nothing else
        between them and load is replaced."""
        real = arm_policy._read_json_file
        registry = self.REGISTRY if registered else {"projects": {}}
        return (mock.patch.object(arm_policy.workingcopy, "load_registry", return_value=registry),
                mock.patch.object(arm_policy, "_read_json_file",
                                  side_effect=lambda path: self.CLIENTS if path.endswith("clients.json") else real(path)),
                mock.patch.object(arm_policy, "fleet_policy", return_value=POLICY))

    def run_cli(self, argv, g, file, registered=True, settings_down=False):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as stack:
            for patch in self.patched(registered):
                stack.enter_context(patch)
            rc = repo_policy.run(argv, self.world(g, file, registered, settings_down), out, err)
        return rc, out.getvalue(), err.getvalue()

    def test_the_policy_readers_run_unmocked_and_agree_on_the_source(self):
        g = Github(POLICY)
        with contextlib.ExitStack() as stack:
            for patch in self.patched():
                stack.enter_context(patch)
            for file, want in (({"mode": "owner-only"}, True), (None, False)):
                api = self.world(g, file)
                policy, settings, has_file = arm_policy.load_with_source(REPO, api=api)
                self.assertEqual((settings, has_file), ("O/settings", want))
                self.assertEqual(arm_policy.load(REPO, api=api), policy)
            self.assertEqual(arm_policy.load_with_source("X/y", api=self.world(g, None))[1:], (None, False))

    def test_one_fetch_decides_the_source_and_the_policy(self):
        g, fetches = Github(POLICY), []
        inner = self.world(g, {"mode": "owner-only"})
        def api(path, **kw):
            fetches.append(path)
            return inner(path, **kw)
        with contextlib.ExitStack() as stack:
            for patch in self.patched():
                stack.enter_context(patch)
            arm_policy.load_with_source(REPO, api=api)
        self.assertEqual(fetches.count("repos/O/settings/contents/repos/R.json"), 1)

    def drifted(self) -> Github:
        g = Github(POLICY)
        g.repository.update(allow_auto_merge=False)
        return g

    def test_a_registered_repo_without_its_file_is_refused_by_apply_before_any_write_with_only_reads_made(self):
        for argv in (["apply", REPO, "--yes"], ["apply", REPO, "--yes", "--fleet-default"], ["apply", REPO]):
            g = self.drifted()
            rc, out, err = self.run_cli(argv, g, None)
            self.assertEqual((rc, out, g.writes), (2, "", []), argv)
            self.assertIn("repos/R.json is not in O/settings", err)
            self.assertIn("nothing written", err)
            self.assertEqual([m for m in g.asked if m.startswith("repos/O/R")][:1], [], "no read of the repository before the refusal")

    def test_a_description_only_file_is_no_word_for_apply_and_a_file_with_any_policy_key_is(self):
        for file in ({"description": "only words"}, {}):
            for argv in (["apply", REPO, "--yes"], ["apply", REPO, "--yes", "--fleet-default"], ["apply", REPO]):
                g = self.drifted()
                rc, out, err = self.run_cli(argv, g, file)
                self.assertEqual((rc, out, g.writes), (2, "", []), (argv, file))
                self.assertIn("repos/R.json in O/settings sets no policy key", err)
                self.assertIn("nothing written", err)
        for verb in ("plan", "verify"):      # unchanged for every file: the source line says the file is there
            rc, out, _ = self.run_cli([verb, REPO], self.drifted(), {"description": "d"})
            self.assertIn("policy: repos/R.json in O/settings\n", out, verb)
        g = Github(POLICY)       # the positive control: one policy key beside the description is applied
        rc, out, _ = self.run_cli(["apply", REPO, "--yes"], g, {"description": "d", "mode": "owner-only"})
        self.assertEqual((rc, [w[2] for w in g.writes if w[0] == "PATCH"]), (0, [{"allow_auto_merge": False}]))
        self.assertTrue(out.startswith("policy: repos/R.json in O/settings\n"), out)

    def test_sets_policy_is_the_source_of_has_file(self):
        g = Github(POLICY)
        with contextlib.ExitStack() as stack:
            for patch in self.patched():
                stack.enter_context(patch)
            for file, want in (({"description": "d"}, False), ({}, False), ({"description": "d", "mode": "owner-only"}, True)):
                self.assertEqual(arm_policy.load_with_source(REPO, api=self.world(g, file))[1:], ("O/settings", want), file)

    def test_plan_and_verify_keep_working_in_that_window_and_say_the_default_is_in_use(self):
        for verb, want_rc in (("plan", 0), ("verify", 1)):
            g = self.drifted()
            rc, out, _ = self.run_cli([verb, REPO], g, None)
            self.assertEqual(rc, want_rc, verb)
            self.assertIn("policy: the fleet default (repos/R.json is not in O/settings", out)
            self.assertEqual(g.writes, [])

    def test_a_registered_repo_with_its_file_is_applied_and_the_source_is_said(self):
        g = Github(POLICY)       # GitHub holds the fleet's setting; the repository's own file asks for the opposite
        rc, out, _ = self.run_cli(["apply", REPO, "--yes"], g, {"mode": "owner-only"})
        patch = [w for w in g.writes if w[0] == "PATCH"]
        self.assertEqual([w[2] for w in patch], [{"allow_auto_merge": False}], g.writes)
        self.assertTrue(out.startswith("policy: repos/R.json in O/settings\n"), out)

    def test_a_repo_that_is_no_projects_needs_fleet_default_to_be_applied(self):
        g = self.drifted()
        rc, _, err = self.run_cli(["apply", REPO, "--yes"], g, None, registered=False)
        self.assertEqual((rc, g.writes), (2, []))
        self.assertIn("--fleet-default", err)
        rc, out, _ = self.run_cli(["apply", REPO, "--yes", "--fleet-default"], g, None, registered=False)
        self.assertEqual((rc, [w[0] for w in g.writes]), (0, ["PATCH"]))
        self.assertIn("policy: the fleet default (O/R is no registered project's)", out)

    def test_a_settings_repository_that_does_not_answer_is_not_a_missing_file(self):
        g = self.drifted()
        rc, _, err = self.run_cli(["apply", REPO, "--yes"], g, None, settings_down=True)
        self.assertEqual((rc, g.writes), (2, []))
        self.assertIn("is not known to be absent", err)

    def test_a_settings_file_whose_required_checks_omit_the_armed_status_still_gets_it_applied(self):
        # The settings file's list replaces the fleet's, and the ruleset apply writes still requires fabric/armed:
        # without it a push after an arming of the old head merges the new head on that arming. Mutation: render
        # reading the armed status from required_checks (dropped with the list) fails both assertions.
        g = Github(POLICY)
        rc, out, _ = self.run_cli(["apply", REPO, "--yes"], g, {"required_checks": [{"context": "build"}]})
        put = [w[2] for w in g.writes if w[0] == "PUT"]
        self.assertEqual(rc, 0, out)
        self.assertEqual([c for r in put[0]["rules"] if r["type"] == "required_status_checks"
                          for c in r["parameters"]["required_status_checks"]],
                         [{"context": "build"}, {"context": "fabric/armed"}], g.writes)
        self.assertIn("the policy wants [('build', None), ('fabric/armed', None)]", out)

    def test_a_ruleset_without_the_armed_status_is_a_blocking_difference(self):
        # arm refuses on a blocking difference, so a repository whose ruleset lacks the context is not armed until
        # apply writes it (the rollout's order). Mutation: required checks compared as a subset fails this.
        g = Github(POLICY)
        checks = rule(g, "required_status_checks")["parameters"]["required_status_checks"]
        checks[:] = [c for c in checks if c["context"] != "fabric/armed"]
        found = repo_policy.check(REPO, POLICY, g)
        self.assertEqual(repo_policy.blocking(found), ["rule required_status_checks: required checks are [('ci-ok', 15368)], the policy"
                                                       " wants [('ci-ok', 15368), ('fabric/armed', None)]"], found)

    def test_json_carries_the_source_for_every_verb(self):
        for verb in ("plan", "verify", "apply"):
            rc, out, _ = self.run_cli([verb, REPO, "--json"], self.drifted(), {"mode": "owner-only"})
            self.assertEqual(json.loads(out)["policy_source"], "repos/R.json in O/settings", verb)


class UnknownOutcome(unittest.TestCase):
    run_cli = Cli.run_cli
    SOURCE = Cli.SOURCE

    def test_a_transient_failure_says_unknown_and_lists_the_call_as_possibly_written(self):
        g = Github(POLICY)
        g.repository.update(allow_auto_merge=False)
        real = g.__call__
        def lost(path, **kw):
            if kw.get("method") == "PATCH":
                raise gh.GhError("gh api PATCH repos/O/R", "the answer is not JSON", transient=True)
            return real(path, **kw)
        for as_json in ([], ["--json"]):
            rc, out, err = self.run_cli(["apply", REPO, "--yes", *as_json], lost)
            self.assertEqual(rc, 1)
            self.assertIn("outcome of gh api PATCH repos/O/R is unknown", err)
            self.assertNotIn("refused", err)
            self.assertIn(f"fabric-repo-policy verify {REPO}", err)
            if as_json:
                d = json.loads(out)
                self.assertEqual((d["written"], d["possibly_written"]), ([], [f"PATCH repos/{REPO} (allow_auto_merge)"]))
            else:
                self.assertIn(f"possibly written (outcome unknown): PATCH repos/{REPO} (allow_auto_merge)", out)

    def test_a_definite_refusal_is_not_listed_as_possibly_written(self):
        g = Github(POLICY)
        g.repository.update(allow_auto_merge=False)
        g.refuse = "PATCH"
        rc, out, err = self.run_cli(["apply", REPO, "--yes", "--json"], g)
        self.assertEqual(rc, 1)
        self.assertIn("refused", err)
        self.assertEqual(json.loads(out)["possibly_written"], [])


# ---- an organisation's Actions policies (actions_policy.py, `fabric-repo-policy actions ...`) ----

ORG = "BlueTeam-OU"
SETTINGS = "BlueTeam-OU/settings"
REGISTRY = {"projects": {"a": {"client": "c", "remotes": ["https://github.com/BlueTeam-OU/agent-fabric"]},
                         "b": {"client": "c", "remotes": ["git@github.com:BlueTeam-OU/InterWeave.git"]},
                         "z": {"client": "other", "remotes": ["https://github.com/Elsewhere/z"]}}}
CLIENTS = {"clients": {"c": {"settings_repo": SETTINGS}, "other": {"settings_repo": "Elsewhere/settings"}}}
NAME = "disarm-on-push: allow pull_request_target"


def policy_entry(**over) -> dict:
    """The real consumer's one policy."""
    return {"name": NAME, "description": "disarm-on-push may run on pull_request_target", "enforcement": "active",
            "conditions": {"repository_name": {"include": ["InterWeave", "agent-fabric"], "exclude": []},
                           "workflow_path": {"include": [".github/workflows/disarm-on-push.yml"], "exclude": []}},
            "rules": [{"type": "restrict_action_events", "parameters": {"allowed_events": ["pull_request_target"]}}], **over}


def org_file(*entries: dict) -> dict:
    return {"description": "the organisation's Actions policies", "actions_policies": list(entries or [policy_entry()])}


def live_detail(pid: int = 29869, **over) -> dict:
    """What GitHub answers for one policy: the file's, plus its own fields."""
    return {"id": pid, "name": NAME, "target": "actions", "source_type": "Organization", "source": ORG,
            "enforcement": "active",
            "conditions": {"repository_name": {"exclude": [], "include": ["InterWeave", "agent-fabric"]},
                           "workflow_path": {"exclude": [], "include": [".github/workflows/disarm-on-push.yml"]}},
            "rules": [{"type": "restrict_action_events", "parameters": {"allowed_events": ["pull_request_target"]}}],
            "node_id": "x", "created_at": "t", "updated_at": "t", "_links": {}, **over}


def contents(doc) -> dict:
    raw = doc if isinstance(doc, bytes) else json.dumps(doc).encode()
    return {"type": "file", "encoding": "base64", "content": base64.b64encode(raw).decode()}


class OrgGithub:
    """The settings repository's orgs/<ORG>.json (`file`: a document, bytes, or None for absent) and the organisation's
    live policies by id; records every call and each write."""

    def __init__(self, file=None, live=()):
        self.file, self.live = file, {d["id"]: copy.deepcopy(d) for d in live}
        self.asked, self.writes = [], []
        self.refuse = None            # a method GitHub refuses
        self.lose = None              # a method whose call times out after it landed
        self.settings_down = False
        self.lag_after = 0            # list reads after a write that still answer the old state
        self.lag = 0
        self.stale = None
        self.next_id = 100

    def __call__(self, path, **kw):
        method = kw.get("method", "GET")
        self.asked.append((method, path, kw))
        base = f"orgs/{ORG}/actions/policies"
        if method != "GET":
            if method == self.refuse:
                raise gh.GhError(f"gh api {method} x", "HTTP 422 Validation Failed", status=422)
            self.writes.append((method, path, copy.deepcopy(kw.get("body"))))
            self.stale = copy.deepcopy(self.live)
            self.lag = self.lag_after
            if method == "POST":
                self.live[self.next_id] = {**copy.deepcopy(kw["body"]), "id": self.next_id}
                self.next_id += 1
            elif method == "PUT":
                pid = int(path.rsplit("/", 1)[1])
                self.live[pid] = {**self.live[pid], **copy.deepcopy(kw["body"])}
            if method == self.lose:
                raise gh.GhError(f"gh api {method} x", "no answer within 30 s", transient=True)
            return {}
        if path == f"repos/{SETTINGS}":
            if self.settings_down:
                raise gh.GhError("gh api GET x", "HTTP 404", status=404)
            return {}
        if path == f"repos/{SETTINGS}/contents/orgs/{ORG}.json":
            if self.settings_down or self.file is None:
                raise gh.GhError("gh api GET x", "HTTP 404 Not Found", status=404)
            return contents(self.file)
        if path == base:
            # One read-back is a list and its details: all stale or all fresh.
            self.serving_stale = self.lag > 0
            self.lag = max(0, self.lag - 1)
        shown = self.stale if getattr(self, "serving_stale", False) else self.live
        if path == base:
            return [{k: d[k] for k in ("id", "name", "enforcement")} for d in shown.values()]
        if path.startswith(base + "/"):
            return copy.deepcopy(shown[int(path.rsplit("/", 1)[1])])
        raise AssertionError(f"unexpected read: {path}")


class ActionsProblems(unittest.TestCase):
    W = f"orgs/{ORG}.json"

    def bad(self, doc, needle: str):
        found = actions_policy.problems(doc, self.W)
        self.assertTrue(found, f"no problem for {needle}")
        self.assertTrue(all(line.startswith(self.W) for line in found), found)
        self.assertTrue(any(needle in line for line in found), (needle, found))

    def with_policy(self, **over) -> dict:
        return org_file({**policy_entry(), **over})

    def test_the_real_consumer_file_is_valid(self):
        self.assertEqual(actions_policy.problems(org_file(), self.W), [])
        self.assertEqual(actions_policy.problems({"description": "none yet"}, self.W), [])

    def test_a_document_that_is_no_object(self):
        for doc in ([], "x", None, 3):
            self.bad(doc, "is not an object")

    def test_an_unknown_key_at_every_level(self):
        self.bad({**org_file(), "actions_policy": []}, "unknown key(s) actions_policy")
        self.bad(self.with_policy(enforce="active"), "unknown key(s) enforce")
        d = self.with_policy()
        d["actions_policies"][0]["conditions"]["repo_name"] = {"include": [], "exclude": []}
        self.bad(d, "unknown key(s) repo_name")
        d = self.with_policy()
        d["actions_policies"][0]["conditions"]["workflow_path"]["includes"] = []
        self.bad(d, "unknown key(s) includes")
        d = self.with_policy()
        d["actions_policies"][0]["rules"][0]["param"] = {}
        self.bad(d, "unknown key(s) param")

    def test_actions_policies_is_a_list(self):
        self.bad({"description": "d", "actions_policies": {}}, "actions_policies is not a list")
        self.bad({"description": "d", "actions_policies": ["x"]}, "actions_policies[0] is not an object")

    def test_the_description_is_required_and_non_empty(self):
        self.bad({"actions_policies": []}, "description is not a non-empty string")
        self.bad({**org_file(), "description": ""}, "description is not a non-empty string")
        d = self.with_policy()
        del d["actions_policies"][0]["description"]
        self.bad(d, "actions_policies[0]: description")

    def test_a_bad_enforcement(self):
        self.bad(self.with_policy(enforcement="enabled"), "enforcement is 'enabled'")
        for ok in ("active", "disabled", "evaluate"):
            self.assertEqual(actions_policy.problems(self.with_policy(enforcement=ok), self.W), [])

    def test_conditions_must_name_a_key_and_state_both_lists(self):
        self.bad(self.with_policy(conditions={}), "neither repository_name nor workflow_path")
        self.bad(self.with_policy(conditions=[]), "conditions is not an object")
        self.bad(self.with_policy(conditions={"workflow_path": {"include": ["a"]}}), "exclude is not a list")
        self.bad(self.with_policy(conditions={"workflow_path": {"include": [1], "exclude": []}}), "include is not a list")
        ok = self.with_policy(conditions={"workflow_path": {"include": ["a"], "exclude": []}})
        self.assertEqual(actions_policy.problems(ok, self.W), [])

    def test_a_name_is_non_empty_and_unique(self):
        self.bad(self.with_policy(name=""), "name is not a non-empty string")
        self.bad(org_file(policy_entry(), policy_entry()), f"names {NAME!r} twice")

    def test_rules_are_a_non_empty_list_of_typed_rules_once_each(self):
        self.bad(self.with_policy(rules=[]), "rules is not a non-empty list")
        self.bad(self.with_policy(rules={}), "rules is not a non-empty list")
        self.bad(self.with_policy(rules=[{"parameters": {}}]), "type is not a non-empty string")
        self.bad(self.with_policy(rules=[{"type": "x", "parameters": []}]), "parameters is not an object")
        self.bad(self.with_policy(rules=[{"type": "x"}, {"type": "x"}]), "names 'x' twice")

    def test_restrict_action_events_needs_allowed_events(self):
        for params in (None, {}, {"allowed_events": []}, {"allowed_events": [3]}):
            rule = {"type": "restrict_action_events", **({} if params is None else {"parameters": params})}
            self.bad(self.with_policy(rules=[rule]), "needs parameters.allowed_events")
        # Another rule type has no such demand.
        self.assertEqual(actions_policy.problems(self.with_policy(rules=[{"type": "other"}]), self.W), [])

    def test_a_restrict_action_events_parameter_key_beside_allowed_events_is_refused(self):
        rule = {"type": "restrict_action_events",
                "parameters": {"allowed_events": ["push"], "allowed_event": ["pull_request_target"]}}
        self.bad(self.with_policy(rules=[rule]), "unknown key(s) allowed_event")
        # Another rule type's parameters are not ours to know, so they pass as stated.
        other = {"type": "other", "parameters": {"anything": 1}}
        self.assertEqual(actions_policy.problems(self.with_policy(rules=[other]), self.W), [])

    def test_every_problem_is_reported_not_the_first(self):
        d = self.with_policy(enforcement="x", rules=[], conditions={})
        d["description"] = ""
        self.assertGreaterEqual(len(actions_policy.problems(d, self.W)), 4)


class ActionsDifferences(unittest.TestCase):
    def diff(self, want=None, have=None):
        return actions_policy.differences([policy_entry()] if want is None else want,
                                          [live_detail()] if have is None else have)

    def test_the_real_consumer_file_against_its_live_detail_is_no_difference(self):
        self.assertEqual(self.diff(), [])

    def test_a_policy_missing_on_github(self):
        self.assertEqual(self.diff(have=[]), [f"policy {NAME!r} is missing on GitHub"])

    def test_a_policy_not_in_the_file_is_unmanaged_and_listed_after_the_file_s(self):
        got = self.diff(have=[live_detail(), live_detail(2, name="b"), live_detail(3, name="a")])
        self.assertEqual(got, ["policy 'a' is on GitHub and not in the file (unmanaged)",
                               "policy 'b' is on GitHub and not in the file (unmanaged)"])
        self.assertEqual(actions_policy.blocking(got), [])

    def test_enforcement(self):
        got = self.diff(have=[live_detail(enforcement="evaluate")])
        self.assertEqual(got, [f"policy {NAME!r} enforcement is 'evaluate', the file wants 'active'"])

    def test_a_condition_list_is_compared_as_a_set(self):
        have = live_detail()
        have["conditions"]["repository_name"]["include"] = ["agent-fabric", "InterWeave"]
        self.assertEqual(self.diff(have=[have]), [])
        have["conditions"]["repository_name"]["include"] = ["agent-fabric"]
        self.assertEqual(self.diff(have=[have]), [f"policy {NAME!r} conditions.repository_name.include is ['agent-fabric'], "
                                                  f"the file wants ['InterWeave', 'agent-fabric']"])
        have = live_detail()
        have["conditions"]["workflow_path"]["exclude"] = ["x"]
        got = self.diff(have=[have])
        self.assertEqual(len(got), 1)
        self.assertIn("workflow_path.exclude", got[0])

    def test_an_absent_condition_is_empty_lists(self):
        want = policy_entry(conditions={"repository_name": {"include": ["a"], "exclude": []}})
        have = live_detail(conditions={"repository_name": {"include": ["a"], "exclude": []},
                                       "workflow_path": {"include": [], "exclude": []}})
        self.assertEqual(self.diff([want], [have]), [])
        bare = live_detail(conditions={"repository_name": {"include": ["a"], "exclude": []}})
        self.assertEqual(self.diff([want], [bare]), [])
        have["conditions"]["workflow_path"]["include"] = ["w"]
        self.assertEqual(len(self.diff([want], [have])), 1)

    def test_a_rule_missing_extra_and_a_parameter(self):
        self.assertEqual(self.diff(have=[live_detail(rules=[])]),
                         [f"policy {NAME!r} rule restrict_action_events is missing"])
        extra = live_detail()
        extra["rules"].append({"type": "zzz"})
        self.assertEqual(self.diff(have=[extra]),
                         [f"policy {NAME!r} rule zzz is on the policy, and the file does not want it"])
        other = live_detail()
        other["rules"][0]["parameters"]["allowed_events"] = ["push"]
        self.assertEqual(self.diff(have=[other]), [f"policy {NAME!r} rule restrict_action_events: allowed_events is ['push'], "
                                                   f"the file wants ['pull_request_target']"])

    def test_a_list_parameter_is_a_set_and_extra_github_fields_are_nothing(self):
        want = policy_entry(rules=[{"type": "restrict_action_events", "parameters": {"allowed_events": ["a", "b"]}}])
        have = live_detail(rules=[{"type": "restrict_action_events", "id": 5,
                                   "parameters": {"allowed_events": ["b", "a"], "added_by_github": True}}], mode="x")
        self.assertEqual(self.diff([want], [have]), [])

    def test_a_rule_without_parameters_in_the_file_leaves_github_s_alone(self):
        want = policy_entry(rules=[{"type": "restrict_action_events"}])
        self.assertEqual(self.diff([want], [live_detail()]), [])

    def test_the_order_is_stable(self):
        have = live_detail(enforcement="disabled", rules=[])
        have["conditions"]["repository_name"]["include"] = []
        got = self.diff(have=[have])
        self.assertEqual(got, self.diff(have=[have]))
        self.assertTrue(got[0].endswith("the file wants 'active'"))
        self.assertTrue(got[-1].endswith("is missing"))


class ActionsSettings(unittest.TestCase):
    def test_zero_one_and_several_settings_repositories(self):
        self.assertEqual(actions_policy.settings_repo_of_org(ORG, REGISTRY, CLIENTS), SETTINGS)
        self.assertEqual(actions_policy.settings_repo_of_org(ORG.lower(), REGISTRY, CLIENTS), SETTINGS)
        with self.assertRaisesRegex(actions_policy.Unreadable, "no registered project"):
            actions_policy.settings_repo_of_org("Nobody", REGISTRY, CLIENTS)
        two = {"projects": {**REGISTRY["projects"], "c": {"client": "other", "remotes": ["https://github.com/BlueTeam-OU/c"]}}}
        with self.assertRaisesRegex(actions_policy.Unreadable, "2 settings repositories"):
            actions_policy.settings_repo_of_org(ORG, two, CLIENTS)

    def test_only_the_first_remote_places_a_project(self):
        reg = {"projects": {"p": {"client": "c", "remotes": ["https://github.com/Elsewhere/p",
                                                             "https://github.com/BlueTeam-OU/p"]}}}
        with self.assertRaisesRegex(actions_policy.Unreadable, "no registered project"):
            actions_policy.settings_repo_of_org(ORG, reg, CLIENTS)

    def test_a_project_of_the_org_with_an_unknown_client_is_an_error_not_skipped(self):
        reg = {"projects": {"p": {"client": "ghost", "remotes": ["https://github.com/BlueTeam-OU/p"]}}}
        with self.assertRaises(actions_policy.Unreadable):
            actions_policy.settings_repo_of_org(ORG, reg, CLIENTS)
        with self.assertRaises(actions_policy.Unreadable):
            actions_policy.settings_repo_of_org(ORG, {}, CLIENTS)


class ActionsFetch(unittest.TestCase):
    def test_a_file_is_read_from_the_default_branch(self):
        g = OrgGithub(org_file())
        self.assertEqual(actions_policy.fetch(SETTINGS, ORG, g), org_file())
        self.assertEqual(g.asked, [("GET", f"repos/{SETTINGS}/contents/orgs/{ORG}.json", {})])

    def test_absent_only_when_the_settings_repository_answers(self):
        self.assertIsNone(actions_policy.fetch(SETTINGS, ORG, OrgGithub(None)))
        g = OrgGithub(None)
        g.settings_down = True
        with self.assertRaisesRegex(actions_policy.Unreadable, "is not known to be absent"):
            actions_policy.fetch(SETTINGS, ORG, g)

    def test_another_failure_is_unreadable_not_absent(self):
        def boom(path, **kw):
            raise gh.GhError("x", "HTTP 500", status=500, transient=True)
        with self.assertRaisesRegex(actions_policy.Unreadable, "could not be read"):
            actions_policy.fetch(SETTINGS, ORG, boom)

    def test_a_file_that_is_not_json_or_not_a_file_or_invalid_is_unreadable(self):
        for bad in (b"{not json", b"\xff\xfe", b"[]", json.dumps({"actions_policies": []}).encode(),
                    json.dumps(org_file(policy_entry(enforcement="x"))).encode()):
            with self.assertRaises(actions_policy.Unreadable, msg=bad):
                actions_policy.fetch(SETTINGS, ORG, OrgGithub(bad))
        with self.assertRaisesRegex(actions_policy.Unreadable, "not a JSON file"):
            actions_policy.fetch(SETTINGS, ORG, lambda path, **kw: {"type": "dir"})

    def test_the_contents_helper_is_the_one_rule_for_the_repository_policy_too(self):
        g = OrgGithub(None)
        g.settings_down = True
        with self.assertRaises(arm_policy.PolicyUnavailable):
            arm_policy.fetch_contents_at(SETTINGS, f"orgs/{ORG}.json", "where", g)


class ActionsLive(unittest.TestCase):
    def test_the_list_is_paginated_and_each_policy_read_in_full(self):
        g = OrgGithub(None, [live_detail()])
        self.assertEqual(actions_policy.read_live(ORG, g)[0]["rules"], live_detail()["rules"])
        self.assertEqual(g.asked[0][1:], (f"orgs/{ORG}/actions/policies", {"paginate": True, "items_key": "policies"}))
        self.assertEqual(g.asked[1][1], f"orgs/{ORG}/actions/policies/29869")

    def test_a_failed_or_misshapen_read_is_unreadable(self):
        def refuse(path, **kw):
            raise gh.GhError("x", "HTTP 403", status=403)
        with self.assertRaisesRegex(actions_policy.Unreadable, "cannot be read"):
            actions_policy.read_live(ORG, refuse)
        for answer in ({}, [{"name": "x"}], [{"id": True}]):
            with self.assertRaises(actions_policy.Unreadable):
                actions_policy.read_live(ORG, lambda path, a=answer, **kw: a)
        with self.assertRaises(actions_policy.Unreadable):
            actions_policy.read_live(ORG, lambda path, **kw: [{"id": 1}] if path.endswith("policies") else [])

    def test_two_policies_of_one_name_cannot_be_matched(self):
        with self.assertRaisesRegex(actions_policy.Unreadable, "two Actions policies named"):
            actions_policy.read_live(ORG, OrgGithub(None, [live_detail(1), live_detail(2)]))

    def test_the_default_caller_sends_the_version_header_and_flattens_pages(self):
        seen = []

        def fake_run(args, **kw):
            seen.append((args, kw))
            return json.dumps([{"policies": [{"id": 1}]}, {"policies": [{"id": 2}]}])
        with mock.patch.object(gh, "run", fake_run):
            got = actions_policy.api("orgs/o/actions/policies", paginate=True, items_key="policies")
        self.assertEqual(got, [{"id": 1}, {"id": 2}])
        args = seen[0][0]
        self.assertEqual(args[args.index("-H") + 1], "X-GitHub-Api-Version: 2026-03-10")
        self.assertIn("--slurp", args)
        with mock.patch.object(gh, "run", lambda args, **kw: "<html>"), self.assertRaises(gh.GhError) as c:
            actions_policy.api("x", method="POST", body={})
        self.assertTrue(c.exception.transient)
        with mock.patch.object(gh, "run", lambda args, **kw: json.dumps([{"nope": 1}])), self.assertRaises(gh.GhError):
            actions_policy.api("x", paginate=True, items_key="policies")
        sent = []
        with mock.patch.object(gh, "run", lambda args, **kw: sent.append((args, kw["input"])) or "{}"):
            actions_policy.api("x", method="PUT", body={"a": 1})
        self.assertIn("--input", sent[0][0])
        self.assertEqual(json.loads(sent[0][1]), {"a": 1})


class ActionsCli(unittest.TestCase):
    def cli(self, argv, g, waits=(), sleeps=None):
        out, err = io.StringIO(), io.StringIO()
        rc = actions_policy.run(argv, g, out, err, read_back_waits=waits,
                                sleep=(sleeps.append if sleeps is not None else (lambda s: None)),
                                registry=REGISTRY, clients=CLIENTS)
        return rc, out.getvalue(), err.getvalue()

    def test_plan_and_verify_on_a_matching_org(self):
        for verb in ("plan", "verify"):
            rc, out, err = self.cli([verb, ORG], OrgGithub(org_file(), [live_detail()]))
            self.assertEqual(rc, 0, err)
            self.assertIn(f"policy: orgs/{ORG}.json in {SETTINGS}", out)
            self.assertIn("matches", out)

    def test_plan_exits_0_and_verify_1_on_a_difference(self):
        g = OrgGithub(org_file(), [live_detail(enforcement="disabled")])
        rc, out, _ = self.cli(["plan", ORG], g)
        self.assertEqual(rc, 0)
        self.assertIn("enforcement is 'disabled'", out)
        self.assertEqual(self.cli(["verify", ORG], g)[0], 1)
        rc, out, _ = self.cli(["verify", ORG, "--json"], g)
        d = json.loads(out)
        self.assertEqual((rc, d["drift"], len(d["blocking"]), d["policy_source"]),
                         (1, True, 1, f"orgs/{ORG}.json in {SETTINGS}"))

    def test_verify_fails_on_an_unmanaged_policy(self):
        g = OrgGithub(org_file(), [live_detail(), live_detail(5, name="stray")])
        rc, out, _ = self.cli(["verify", ORG], g)
        self.assertEqual(rc, 1)
        self.assertIn("(unmanaged)", out)

    def test_no_file_is_its_own_outcome_in_every_verb(self):
        for live in ([live_detail()], []):
            g = OrgGithub(None, live)
            rc, out, err = self.cli(["plan", ORG], g)
            self.assertEqual(rc, 0, err)
            self.assertIn(f"orgs/{ORG}.json is not in {SETTINGS}", out)
            self.assertNotIn("matches", out)
            self.assertEqual("(unmanaged)" in out, bool(live))
            d = json.loads(self.cli(["plan", ORG, "--json"], g)[1])
            self.assertEqual((d["policy_file"], d["drift"]), ("absent", None))
            # verify cannot judge GitHub against a file that is not there, and no apply can fix it: 2, never 0 or 1.
            rc, out, err = self.cli(["verify", ORG], g)
            self.assertEqual(rc, 2)
            self.assertIn(f"orgs/{ORG}.json is not in {SETTINGS}", err)
            self.assertNotIn("matches", out)
            rc, out, _ = self.cli(["verify", ORG, "--json"], g)
            self.assertEqual((rc, json.loads(out)["policy_file"], json.loads(out)["drift"]), (2, "absent", None))
            rc, out, err = self.cli(["apply", ORG, "--yes"], g)
            self.assertEqual(rc, 2)
            self.assertIn("nothing written", err)
            rc, out, _ = self.cli(["apply", ORG, "--yes", "--json"], g)
            self.assertEqual((rc, json.loads(out)["policy_file"], json.loads(out)["written"]), (2, "absent", []))
            self.assertEqual(g.writes, [])
        # A file that is there says so too.
        d = json.loads(self.cli(["plan", ORG, "--json"], OrgGithub(org_file(), [live_detail()]))[1])
        self.assertEqual((d["policy_file"], d["drift"]), ("present", False))

    def test_an_org_typed_in_another_case_reads_the_registered_spelling(self):
        # GitHub's contents API is case-sensitive in a file path, its orgs/ API is not: the fake answers likewise.
        g = OrgGithub(org_file(), [live_detail(enforcement="disabled")])

        def github(path, **kw):
            if "/contents/orgs/" in path and path != f"repos/{SETTINGS}/contents/orgs/{ORG}.json":
                raise gh.GhError("gh api GET x", "HTTP 404 Not Found", status=404)
            if path.lower().startswith(f"orgs/{ORG.lower()}/"):
                path = f"orgs/{ORG}/" + path[len(f"orgs/{ORG}/"):]
            return g(path, **kw)
        rc, out, err = self.cli(["verify", ORG.lower()], github)
        self.assertEqual(rc, 1, err)
        self.assertIn(f"repos/{SETTINGS}/contents/orgs/{ORG}.json", [a[1] for a in g.asked])
        self.assertIn(f"policy: orgs/{ORG}.json in {SETTINGS}", out)
        self.assertIn("enforcement is 'disabled'", out)
        # A registry spelling one organisation two ways leaves the file's name to a guess.
        reg = {"projects": {**REGISTRY["projects"],
                            "y": {"client": "c", "remotes": ["https://github.com/blueteam-ou/y"]}}}
        out_, err_ = io.StringIO(), io.StringIO()
        rc = actions_policy.run(["plan", ORG], g, out_, err_, registry=reg, clients=CLIENTS)
        self.assertEqual(rc, 2)
        self.assertIn("spell", err_.getvalue())

    def test_unreadable_is_exit_2_for_every_verb(self):
        bad = OrgGithub(b"{nope", [live_detail()])
        down = OrgGithub(org_file(), [live_detail()])
        down.settings_down = True
        healthy = OrgGithub(org_file(), [live_detail()])

        def no_live(path, **kw):
            if path.startswith(f"orgs/{ORG}/actions"):
                raise gh.GhError("x", "HTTP 403", status=403)
            return healthy(path, **kw)
        for verb in ("plan", "verify", "apply"):
            for g in (bad, down, no_live):
                rc, _, err = self.cli([verb, ORG], g)
                self.assertEqual(rc, 2, (verb, err))
                self.assertIn("fabric-repo-policy:", err)

    def test_an_org_that_forms_a_path_is_refused_before_any_call(self):
        g = OrgGithub(org_file())
        for org in ("../x", "a/b", "-x", "x-", "a b", "", "x" * 40):
            self.assertEqual(self.cli(["plan", org], g)[0], 2, org)
        self.assertEqual(g.asked, [])

    def test_a_login_gh_would_not_spell_is_refused_even_when_a_project_has_it(self):
        reg = {"projects": {"p": {"client": "c", "remotes": ["https://github.com/my_org/p"]}}}
        g = OrgGithub(org_file())
        out, err = io.StringIO(), io.StringIO()
        rc = actions_policy.run(["plan", "my_org"], g, out, err, registry=reg, clients=CLIENTS)
        self.assertEqual((rc, g.asked), (2, []))
        self.assertIn("not a GitHub organisation's login", err.getvalue())

    def test_a_project_on_another_host_does_not_place_the_org(self):
        reg = {"projects": {**REGISTRY["projects"],
                            "x": {"client": "other", "remotes": ["https://gitlab.example.com/BlueTeam-OU/x"]}}}
        self.assertEqual(actions_policy.settings_repo_of_org(ORG, reg, CLIENTS), SETTINGS)

    def test_apply_with_nothing_to_write_reads_once_and_writes_nothing(self):
        g = OrgGithub(org_file(), [live_detail()])
        rc, out, _ = self.cli(["apply", ORG, "--yes"], g, waits=(1,))
        self.assertEqual((rc, g.writes), (0, []))
        self.assertEqual(len([a for a in g.asked if a[1] == f"orgs/{ORG}/actions/policies"]), 1)

    def test_usage_errors(self):
        g = OrgGithub(org_file())
        for argv in ([], ["plan"], ["plan", ORG, "extra"], ["frob", ORG], ["plan", ORG, "--yes"], ["plan", "--org"]):
            rc, _, err = self.cli(argv, g)
            self.assertEqual(rc, 2, argv)
            self.assertIn("usage:", err)

    def test_apply_without_yes_writes_nothing(self):
        g = OrgGithub(org_file(), [])
        rc, out, _ = self.cli(["apply", ORG], g)
        self.assertEqual((rc, g.writes), (0, []))
        self.assertIn("re-run with --yes", out)

    def test_apply_posts_a_missing_policy_without_its_description(self):
        g = OrgGithub(org_file(), [])
        rc, out, err = self.cli(["apply", ORG, "--yes"], g)
        self.assertEqual(rc, 0, err)
        (method, path, body), = g.writes
        self.assertEqual((method, path), ("POST", f"orgs/{ORG}/actions/policies"))
        want = policy_entry()
        del want["description"]
        self.assertEqual(body, want)
        self.assertIn("now matches", out)

    def test_apply_puts_a_differing_policy_by_id_and_leaves_a_matching_one(self):
        g = OrgGithub(org_file(policy_entry(), policy_entry(name="second")),
                      [live_detail(7, enforcement="disabled"), live_detail(8, name="second")])
        rc, _, err = self.cli(["apply", ORG, "--yes"], g)
        self.assertEqual(rc, 0, err)
        (method, path, body), = g.writes
        self.assertEqual((method, path), ("PUT", f"orgs/{ORG}/actions/policies/7"))
        self.assertEqual(set(body), {"name", "enforcement", "conditions", "rules"})
        self.assertEqual(body["enforcement"], "active")

    def test_a_put_keeps_a_live_rule_parameter_the_file_does_not_state(self):
        # The fake's PUT replaces `rules` whole, as GitHub's may: what plan never showed must not be what apply drops.
        rules = [{"type": "restrict_action_events",
                  "parameters": {"allowed_events": ["push"], "unstated": ["kept"]}}]
        g = OrgGithub(org_file(), [live_detail(7, enforcement="disabled", rules=rules)])
        rc, _, err = self.cli(["apply", ORG, "--yes"], g)
        self.assertEqual(rc, 0, err)
        (_, _, body), = g.writes
        self.assertEqual(g.live[7]["rules"], [{"type": "restrict_action_events", "parameters": {
            "allowed_events": ["pull_request_target"], "unstated": ["kept"]}}])
        self.assertEqual(body["rules"], g.live[7]["rules"])

    def test_apply_never_deletes_and_an_unmanaged_policy_is_not_a_failure(self):
        g = OrgGithub(org_file(), [live_detail(), live_detail(5, name="stray")])
        rc, out, _ = self.cli(["apply", ORG, "--yes"], g)
        self.assertEqual((rc, g.writes), (0, []))
        self.assertIn("(unmanaged)", out)
        g = OrgGithub(org_file(), [live_detail(enforcement="disabled"), live_detail(5, name="stray")])
        rc, out, _ = self.cli(["apply", ORG, "--yes", "--json"], g)
        d = json.loads(out)
        self.assertEqual((rc, [m for m, *_ in g.writes]), (0, ["PUT"]))
        self.assertEqual(d["after"], ["policy 'stray' is on GitHub and not in the file (unmanaged)"])
        self.assertEqual(d["notes"], d["after"])
        self.assertEqual([m for m, *_ in g.asked if m == "DELETE"], [])

    def test_the_read_back_waits_until_it_matches_and_reports_what_still_differs(self):
        g = OrgGithub(org_file(), [live_detail(enforcement="disabled")])
        g.lag_after = 2
        sleeps = []
        rc, _, _ = self.cli(["apply", ORG, "--yes"], g, waits=(1, 2, 4, 8), sleeps=sleeps)
        self.assertEqual((rc, sleeps), (0, [1, 2]))
        g = OrgGithub(org_file(), [live_detail(enforcement="disabled")])
        g.lag_after = 99
        sleeps = []
        rc, out, _ = self.cli(["apply", ORG, "--yes"], g, waits=(1, 2, 4, 8), sleeps=sleeps)
        self.assertEqual((rc, sleeps), (1, [1, 2, 4, 8]))
        self.assertIn("still differs after the write", out)

    def test_a_refused_write_and_a_lost_one(self):
        g = OrgGithub(org_file(), [])
        g.refuse = "POST"
        rc, _, err = self.cli(["apply", ORG, "--yes"], g)
        self.assertEqual(rc, 1)
        self.assertIn("refused", err)
        g = OrgGithub(org_file(), [])
        g.lose = "POST"
        rc, out, err = self.cli(["apply", ORG, "--yes", "--json"], g)
        self.assertEqual(rc, 1)
        self.assertIn(f"fabric-repo-policy actions verify {ORG}", err)
        self.assertEqual(json.loads(out)["possibly_written"], [f"POST orgs/{ORG}/actions/policies ({NAME})"])

    def test_a_failed_read_back_is_exit_2_after_a_write(self):
        g = OrgGithub(org_file(), [live_detail(enforcement="disabled")])

        def drop(path, **kw):
            if g.writes and path.startswith(f"orgs/{ORG}/actions"):
                raise gh.GhError("x", "HTTP 502", status=502, transient=True)
            return g(path, **kw)
        rc, _, err = self.cli(["apply", ORG, "--yes"], drop)
        self.assertEqual(rc, 2)
        self.assertIn("read-back failed", err)


class ActionsDispatch(unittest.TestCase):
    def run_it(self, argv, g, sleeps):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(arm_policy, "_registry_and_clients", lambda root, r, c: (REGISTRY, CLIENTS)), \
                mock.patch.object(repo_policy, "READ_BACK_WAITS", (3, 5)), \
                mock.patch.object(repo_policy, "_sleep", sleeps.append):
            return repo_policy.run(argv, g, out, err), out.getvalue(), err.getvalue()

    def test_repo_policy_hands_actions_over_with_its_own_waits_and_sleep(self):
        g = OrgGithub(org_file(), [live_detail(enforcement="disabled")])
        g.lag_after = 99
        sleeps = []
        rc, _, _ = self.run_it(["actions", "apply", ORG, "--yes"], g, sleeps)
        self.assertEqual((rc, sleeps, [m for m, *_ in g.writes]), (1, [3, 5], ["PUT"]))

    def test_a_fake_api_is_passed_through_and_gh_api_is_not(self):
        seen = {}

        def spy(argv, **kw):
            seen.update(kw)
            return 0

        def fake(path, **kw):
            return {}
        with mock.patch.object(actions_policy, "run", spy):
            repo_policy.run(["actions", "plan", ORG], api=gh.api)
            self.assertNotIn("api", seen)
            repo_policy.run(["actions", "plan", ORG], api=fake)
            self.assertIs(seen["api"], fake)

    def test_the_usage_names_actions(self):
        rc, _, err = self.run_it(["nonsense"], OrgGithub(), [])
        self.assertEqual(rc, 2)
        self.assertIn("actions plan|verify <org>", err)


if __name__ == "__main__":
    unittest.main()
