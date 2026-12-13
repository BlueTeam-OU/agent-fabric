#!/usr/bin/env python3
"""`fabric-ctl <login> session` says which model and effort the running session was launched with (read from its
argv in /proc), what routing resolves for the account now, and whether the two differ (tools/fabric/control/launched.py).
The process table is a built directory; routing is a stub except in the one case that asks the real resolver, on
a scratch copy of the routing files (tests/test_routing.py scratch_root)."""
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
from control import ctl, launched, ops  # noqa: E402
import roots  # noqa: E402
from instance_fixtures import own_instance_tree  # noqa: E402 - tests/, this script's own directory
from test_routing import scratch_root  # noqa: E402
own_instance_tree()

WHO = {"agent": "python-dev-02", "role": "python-dev"}
NOW = {"model": "claude-sonnet-5-5", "effort": "medium", "source": "roles.python-dev"}


class Fixture:
    def __init__(self, test: unittest.TestCase) -> None:
        self.proc = tempfile.mkdtemp(prefix="launched-proc-")
        test.addCleanup(shutil.rmtree, self.proc)

    def session(self, pid: int, *args: str, comm: str = "claude", argv0: str = "claude") -> None:
        d = os.path.join(self.proc, str(pid))
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "cmdline"), "wb") as fh:
            fh.write(b"\0".join(a.encode() for a in (argv0, *args)) + b"\0")

    def ctx(self, pids: list[int], resolve=lambda *a, **k: dict(NOW), provider: str | None = "anthropic") -> dict:
        env = f"PATH=/usr/bin\0{'AGENT_FABRIC_LAUNCH_PROVIDER=' + provider + chr(0) if provider else ''}".encode()
        run = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "")  # noqa: E731
        return {"uid": 1, "run": run, "who": WHO, "resolve": resolve, "home": self.proc,
                "session_opts": {"pids": pids, "env_of": lambda _p: env, "proc": self.proc}}


def session(ctx: dict) -> dict:
    return ops.collect("session", ctx)["session"]


PROMPT = ["--append-system-prompt-file", "/x/launch-prompt.md", "--", "--model", "evil", "--effort", "max"]


class Launched(unittest.TestCase):
    def test_model_and_effort_are_the_argv_the_launcher_exec_d_and_nothing_after_the_prompt_separator(self):
        f = Fixture(self)
        f.session(7, "--model", "claude-sonnet-5-5", "--effort", "medium", *PROMPT)
        s = session(f.ctx([7]))
        self.assertEqual((s["model"], s["effort"]), ("claude-sonnet-5-5", "medium"))

    def test_the_equals_spelling_and_the_last_flag_win_as_the_callers_own_replaces_the_launchers(self):
        f = Fixture(self)
        f.session(7, "--model=claude-fable-5-2", "--effort", "low", "--model", "claude-opus-5-5", "--effort=high")
        s = session(f.ctx([7]))
        self.assertEqual((s["model"], s["effort"]), ("claude-opus-5-5", "high"))

    def test_a_launch_with_no_effort_says_none_and_a_launch_with_no_model_says_nothing_of_the_model(self):
        f = Fixture(self)
        f.session(7, "--model", "claude-sonnet-5-5", "--channels", "x", *PROMPT)
        s = session(f.ctx([7], resolve=lambda *a, **k: {**NOW, "effort": None}))
        self.assertIsNone(s["effort"])
        self.assertIn("effort", s)
        self.assertFalse(s["drift"], "no level asked, none resolved")
        f.session(8, "--effort", "high")
        s = session(f.ctx([8]))
        self.assertNotIn("model", s)
        self.assertNotIn("drift", s, "no launched model: unknown, not a difference")
        self.assertEqual(s["effort"], "high")
        self.assertEqual(s["resolved"], NOW)

    def test_a_flag_with_no_value_names_nothing(self):
        for argv in (["--model"], ["--model", "--effort", "high"], ["--model="]):
            self.assertEqual(launched.launched_flags(["claude", *argv])[0], None, argv)

    def test_resolved_is_what_routing_says_now_with_the_role_login_and_provider_of_the_session(self):
        f = Fixture(self)
        f.session(7, "--model", "claude-sonnet-5-5", "--effort", "medium")
        seen: list = []

        def resolve(provider, role, agent, root=None):
            seen.append((provider, role, agent))
            return dict(NOW)
        s = session(f.ctx([7], resolve=resolve, provider="openrouter"))
        self.assertEqual(seen, [("openrouter", "python-dev", "python-dev-02")])
        self.assertEqual(s["resolved"], NOW)
        self.assertIs(s["drift"], False)

    def test_drift_is_a_difference_in_either_the_model_or_the_effort(self):
        f = Fixture(self)
        for argv, want in ((["--model", "claude-sonnet-5-5", "--effort", "medium"], False),
                           (["--model", "claude-opus-5-5", "--effort", "medium"], True),
                           (["--model", "claude-sonnet-5-5", "--effort", "high"], True),
                           (["--model", "claude-sonnet-5-5"], True)):
            f.session(7, *argv)
            self.assertIs(session(f.ctx([7]))["drift"], want, argv)

    def test_the_source_is_spelled_as_the_layer_names_it(self):
        self.assertEqual([launched._source(k, "python-dev", "python-dev-02") for k in ("defaults", "role", "agent", "local")],
                         ["defaults", "roles.python-dev", "agents.python-dev-02", "local"])

    def test_two_sessions_that_differ_are_both_said_and_drift_if_either_does(self):
        f = Fixture(self)
        f.session(7, "--model", "claude-sonnet-5-5", "--effort", "medium")
        f.session(8, "--model", "claude-opus-5-5")
        s = session(f.ctx([7, 8]))
        self.assertEqual((s["model"], s["effort"], s["drift"]), ("claude-opus-5-5,claude-sonnet-5-5", "-,medium", True))

    def test_the_level_none_is_not_no_level(self):
        f = Fixture(self)
        f.session(7, "--model", "claude-sonnet-5-5", "--effort", "none")
        s = session(f.ctx([7], resolve=lambda *a, **k: {**NOW, "effort": None}))
        self.assertEqual((s["effort"], s["resolved"]["effort"], s["drift"]), ("none", None, True))
        f.session(7, "--model", "claude-sonnet-5-5")
        s = session(f.ctx([7], resolve=lambda *a, **k: {**NOW, "effort": "none"}))
        self.assertEqual((s["effort"], s["resolved"]["effort"], s["drift"]), (None, "none", True))
        self.assertIsNone(launched._join([None, None]))
        self.assertEqual(launched._join(["none", None]), "-,none")

    def test_no_session_carries_none_of_the_keys_and_an_unreadable_argv_or_routing_is_not_guessed(self):
        f = Fixture(self)
        s = session(f.ctx([]))
        for k in ("model", "effort", "resolved", "drift"):
            self.assertNotIn(k, s)
        s = session(f.ctx([7]))   # a pid with no cmdline
        for k in ("model", "effort", "drift"):
            self.assertNotIn(k, s)

        def broken(*a, **k):
            raise KeyError("no session model")
        f.session(7, "--model", "claude-sonnet-5-5", "--effort", "medium")
        s = session(f.ctx([7], resolve=broken))
        self.assertEqual(s["model"], "claude-sonnet-5-5")
        self.assertNotIn("resolved", s)
        self.assertNotIn("drift", s)

    def test_a_process_kept_as_a_session_whose_argv_is_no_launch_says_nothing_of_model_or_effort(self):
        # The argv shapes of tests/test_session_proc.py: the 2026-11-13 tree's comm-`claude` daemon, and a claimed
        # spare under 2.1.332, whose argv stays the spare's. Neither carries --model or --effort.
        spare = ["--bg-spare", "/tmp/cc-daemon-1/abc/spare/claimed.sock"]
        f = Fixture(self)
        f.session(9, *spare, argv0="claude bg-spare")
        s = session(f.ctx([9]))
        self.assertNotIn("effort", s, "a claimed spare's argv tells no level")
        self.assertNotIn("model", s)
        self.assertNotIn("drift", s)
        self.assertEqual(s["resolved"], NOW, "routing is still asked for the account")
        f.session(10, "daemon")
        f.session(7, "--model", "claude-sonnet-5-5", "--effort", "medium")
        s = session(f.ctx([10, 7, 9]))
        self.assertEqual((s["model"], s["effort"], s["drift"]), ("claude-sonnet-5-5", "medium", False))

    def test_resolved_now_asks_routing_with_the_login_local_layer_and_names_the_layer_that_won(self):
        import routing
        local = {"session": "claude-opus-5-5"}
        with unittest.mock.patch.object(routing, "load_local", return_value=local) as ll, \
                unittest.mock.patch.object(routing, "normalize_layer") as nl, \
                unittest.mock.patch.object(routing, "resolve_session", return_value={"composite": "claude-opus-5-5", "model": "m", "source": "local"}) as rs, \
                unittest.mock.patch.object(routing, "session_effort", return_value="high") as se:
            res = launched.resolved_now("anthropic", "python-dev", "python-dev-02", root="/r")
        self.assertEqual(res, {"model": "claude-opus-5-5", "effort": "high", "source": "local"})
        ll.assert_called_once_with("python-dev-02", root="/r")
        nl.assert_called_once_with(local, "local", "/r")
        rs.assert_called_once_with("python-dev", "python-dev-02", local, root="/r", provider="anthropic")
        se.assert_called_once_with("anthropic", "python-dev", "python-dev-02", local, "/r")


    def test_resolved_now_through_the_real_resolver_names_the_role_layer_and_the_logins_local_level(self):
        tmp = tempfile.mkdtemp(prefix="launched-routing-")
        self.addCleanup(shutil.rmtree, tmp)
        root = scratch_root(tmp)
        # The local layer's path comes from the tree's own identity resolver (routing.local_override_path).
        shutil.copy2(os.path.join(HERE, "runtime", "identity.py"), os.path.join(root, "runtime", "identity.py"))
        prof = roots.routing_profiles(root=os.path.join(root, "operator"))
        with open(prof, encoding="utf-8") as fh:
            p = json.load(fh)
        p.setdefault("roles", {})["lawyer"] = {"providers": {"anthropic": {"session": "claude-opus-5-5",
                                                                           "effort": {"session": "low"}}}}
        with open(prof, "w", encoding="utf-8") as fh:
            json.dump(p, fh)
        state = os.path.join(tmp, "state")
        # The resolver reads the operator's profiles from the exported operator, never from under `root`.
        with unittest.mock.patch.dict(os.environ, {"AGENT_FABRIC_STATE_DIR": state,
                                                   "AGENT_FABRIC_OPERATOR": os.path.join(root, "operator")}):
            self.assertEqual(launched.resolved_now("anthropic", "lawyer", "lawyer-01", root=root),
                             {"model": "claude-opus-5-5", "effort": "low", "source": "roles.lawyer"})
            self.assertNotEqual(launched.resolved_now("anthropic", "someone-else", "lawyer-01", root=root)["effort"], "low",
                                "control: another role keeps routing/effort.json's level")
            os.makedirs(os.path.join(state, "agents", "lawyer-01"))
            with open(os.path.join(state, "agents", "lawyer-01", "model-profile.local.json"), "w", encoding="utf-8") as fh:
                json.dump({"providers": {"anthropic": {"effort": {"session": "high"}}}}, fh)
            self.assertEqual(launched.resolved_now("anthropic", "lawyer", "lawyer-01", root=root)["effort"], "high",
                             "the login's own local layer is part of what routing resolves")

class Table(unittest.TestCase):
    def row(self, sec: dict) -> str:
        reply = {"kind": "reply", "from": "h/db-admin", "op": "status", "latency_ms": 1,
                 "data": {"identity": {"role": "db-admin", "claude_account": {"email": "x@y.z"}}, "session": sec,
                          "fabric": {"status": "ok", "head": "abc1234", "behind": 0, "dirty": False}}}
        return ctl.table("status", ctl.rows([{"login": "db-admin", "host": "h", "address": "h/db-admin"}], [reply])).splitlines()[1]

    def test_model_and_effort_show_and_drift_says_relaunch(self):
        self.assertTrue(self.row({"model": "claude-sonnet-5-5", "effort": "medium", "drift": False}).endswith("  claude-sonnet-5-5 medium"))
        self.assertTrue(self.row({"model": "claude-sonnet-5-5", "effort": None}).endswith("  claude-sonnet-5-5 no effort"))
        r = self.row({"model": "claude-opus-5-5", "effort": "high", "drift": True, "resolved": NOW})
        self.assertTrue(r.endswith("  claude-opus-5-5 high  DRIFT: routing now claude-sonnet-5-5 medium (relaunch)"), r)

    def test_a_drift_notice_never_shows_the_same_text_twice(self):
        x = {**NOW, "model": "claude-x"}
        r = self.row({"model": "claude-x", "effort": "none", "drift": True, "resolved": {**x, "effort": None}})
        self.assertTrue(r.endswith("  claude-x none  DRIFT: routing now claude-x no effort (relaunch)"), r)
        r = self.row({"model": "claude-x", "effort": None, "drift": True, "resolved": {**x, "effort": "none"}})
        self.assertTrue(r.endswith("  claude-x no effort  DRIFT: routing now claude-x none (relaunch)"), r)
        r = self.row({"model": "claude-x", "effort": "-,medium", "drift": True, "resolved": {**x, "effort": "medium"}})
        self.assertTrue(r.endswith("  claude-x no effort,medium  DRIFT: routing now claude-x medium (relaunch)"), r)
        # Two sessions, each drifted against the other's resolution: the joined lists agree, so the notice names none.
        r = self.row({"model": "a,b", "effort": "medium", "drift": True, "resolved": {**NOW, "model": "a,b", "effort": "medium"}})
        self.assertTrue(r.endswith("  a,b medium  DRIFT (relaunch)"), r)

    def test_an_account_with_no_session_or_an_older_daemon_shows_nothing(self):
        for sec in ({"claude_processes": 0}, {}, {"model": None}):
            self.assertTrue(self.row(sec).endswith("abc1234"), sec)


if __name__ == "__main__":
    unittest.main()
