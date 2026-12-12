#!/usr/bin/env python3
"""Tests for tools/fabric/control/carrier_plugin.py: the `interweave-plugin-install` action as it is since j1359 (agent-fabric ADR-043
rule 3): it retires this account's user-scope copy of the channel plugin where the host's managed settings carry the plugin, and
refuses, changing nothing, where they do not. Claude Code is a fake `claude` that keeps what the real one keeps (the user-scope plugin
record and the marketplace list, measured against claude 2.1.332); the managed settings are a file the test plants. Nothing reaches
the network, no real claude runs, and nothing is written outside the scratch directories."""
from __future__ import annotations

import fcntl
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
import managed_settings  # noqa: E402
from control import agentd, carrier_install as iw, carrier_plugin as cp, ctl, ops  # noqa: E402
from control.sign import ACTION_OPS  # noqa: E402

# The names are the checked-in pin's channel_plugin, as the action reads them: a test that spelled them would pass a code that did too.
with open(os.path.join(HERE, iw.PIN_REL), encoding="utf-8") as _fh:
    NAMES = managed_settings.channel_plugin(_fh.read())
PLUG, MKT = NAMES["plugin"], NAMES["marketplace"]
PID = f"{PLUG}@{MKT}"


class FakeClaude:
    """The part of claude the action uses. `plugin` is the user-scope record, `markets` the marketplace list as `marketplace list --json`
    prints it (name, source, path)."""

    def __init__(self, home: str) -> None:
        self.home = home
        self.calls: list[list[str]] = []
        self.plugin = False
        self.markets: list[dict] = []
        self.fail: str | None = None       # a verb that exits 1
        self.hang: str | None = None
        self.garbage: str | None = None    # a list verb that prints no JSON
        self.sticky = False                # an uninstall that exits 0 and leaves the record

    def __call__(self, argv, **kw):
        assert os.path.basename(argv[0]) == "claude", argv
        assert kw.get("timeout"), "every claude call is bounded"
        assert kw["env"]["HOME"] == self.home and "GH_TOKEN" not in kw["env"], "claude gets a minimal environment"
        assert kw.get("check") is False and kw.get("stdin") == subprocess.DEVNULL
        self.calls.append(list(argv[1:]))
        verb = " ".join(argv[2:4]) if argv[2] == "marketplace" else argv[2]
        done = lambda rc=0, out="": subprocess.CompletedProcess(argv, rc, out, "")   # noqa: E731
        if self.hang == verb:
            raise subprocess.TimeoutExpired(argv, kw["timeout"])
        if self.fail == verb:
            return done(1, "")
        if verb == "list":
            if self.garbage == verb:
                return done(0, "not json")
            rows = [{"id": "cc-plugin-privacy@builtin", "scope": "user", "enabled": True}]
            if self.plugin:
                rows.append({"id": PID, "scope": "user", "enabled": True})
            return done(0, json.dumps(rows))
        if verb == "marketplace list":
            if self.garbage == verb:
                return done(0, "not json")
            return done(0, json.dumps(self.markets))
        if verb == "uninstall":
            assert argv[3:] == [PID, "--scope", "user"], argv
            self.plugin = self.plugin and self.sticky
            return done()
        if verb == "marketplace remove":
            assert argv[4:] == [MKT], argv
            self.markets = [m for m in self.markets if m["name"] != MKT]
            return done()
        raise AssertionError(f"unexpected claude call {argv}")

    def mutating(self) -> list[list[str]]:
        return [c for c in self.calls if c[1] != "list" and c[2:4] != ["marketplace", "list"] and c[1:3] != ["marketplace", "list"]]


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="test_control_carrier_plugin.")
        self.addCleanup(self._tmp.cleanup)
        t = self._tmp.name
        self.root, self.home, self.state = (os.path.join(t, n) for n in ("root", "home", "state"))
        self.managed_dir = os.path.join(t, "managed", "claude-plugin")
        self.managed_file = os.path.join(t, "etc", "managed-settings.json")
        os.makedirs(os.path.join(self.root, "runtime", "interweave"))
        os.makedirs(self.managed_dir)
        os.makedirs(os.path.dirname(self.managed_file))
        os.makedirs(os.path.join(self.home, ".local", "bin"))
        with open(os.path.join(self.home, ".local", "bin", "claude"), "w") as fh:
            fh.write("#!/bin/sh\nexit 1\n")
        with open(os.path.join(self.root, iw.PIN_REL), "w") as fh:
            json.dump({"channel_plugin": NAMES}, fh)
        env = unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": "x", "AGENT_FABRIC_MANAGED_ETC": ""})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("CLAUDE_CONFIG_DIR")
        os.environ.pop("AGENT_FABRIC_MANAGED_ETC")
        self.claude = FakeClaude(self.home)
        self.own_copy = cp.marketplace_dir(self.home)
        self.marker = os.path.join(self.state, cp.MARKER)

    # --- fixtures -----------------------------------------------------------------------------------------------------
    def managed(self, doc=None) -> None:
        good = {"enabledPlugins": {PID: True},
                "extraKnownMarketplaces": {MKT: {"source": {"source": "directory", "path": self.managed_dir}}}}
        with open(self.managed_file, "w") as fh:
            fh.write(doc if isinstance(doc, str) else json.dumps(good if doc is None else doc))

    def old_install(self, plugin=True, market=True) -> None:
        """What the user-scope install left: Claude Code's record, its marketplace entry, the directory and the marker."""
        os.makedirs(os.path.join(self.own_copy, PLUG))
        with open(os.path.join(self.own_copy, PLUG, "marker-file"), "w") as fh:
            fh.write("x")
        os.makedirs(self.state, exist_ok=True)
        with open(self.marker, "w") as fh:
            fh.write("{}")
        self.claude.plugin = plugin
        if market:
            self.claude.markets.append({"name": MKT, "source": "directory", "path": self.own_copy, "installLocation": self.own_copy})

    def go(self, request=None, **kw):
        return cp.plugin_install({} if request is None else request, root=self.root, home=self.home, state=self.state, run=self.claude,
                                 managed_path=self.managed_file, **kw)

    def untouched(self):
        self.assertEqual(self.claude.mutating(), [])
        self.assertTrue(os.path.isdir(self.own_copy), "this account's copy stays: it may be the only one loading")
        self.assertTrue(os.path.exists(self.marker))


class Retire(Base):
    # --- the six branches ---------------------------------------------------------------------------------------------
    def test_managed_and_user_both_present_retires_the_users_copy(self):
        self.managed()
        self.old_install()
        r = self.go()
        self.assertEqual((r["status"], r["plugin"]), ("managed", PID))
        self.assertEqual(r["retired"], ["user-scope plugin", "user marketplace", "marketplace directory", "install marker"])
        self.assertEqual(self.claude.mutating(), [["plugin", "uninstall", PID, "--scope", "user"], ["plugin", "marketplace", "remove", MKT]])
        self.assertFalse(os.path.lexists(self.own_copy))
        self.assertFalse(os.path.lexists(self.marker))
        self.assertTrue(os.path.isdir(self.managed_dir), "the managed directory is never touched")

    def test_managed_only_has_nothing_to_retire_and_says_managed(self):
        self.managed()
        r = self.go()
        self.assertEqual((r["status"], r["retired"]), ("managed", []))
        self.assertEqual(self.claude.mutating(), [])

    def test_user_only_is_refused_naming_the_reinstall_and_changes_nothing(self):
        self.old_install()      # no managed file at all
        r = self.go()
        self.assertEqual(r["status"], "refused")
        self.assertIn("sudo fabric-managed install", r["reason"])
        self.assertIn("absent", r["reason"])
        self.untouched()

    def test_after_step_d_the_reinstall_names_the_operator_sha_as_a_placeholder(self):
        """An engine main with no operator/ (ADR-045 step D) installs only with --operator-sha: the remedy names it
        as a placeholder the operator reads from the remote (ADR-043 rule 9), never the account's clone's sha."""
        from instance_fixtures import ENGINE_MARKER, git_commit
        with open(os.path.join(self.root, iw.PIN_REL), encoding="utf-8") as fh:
            pin = fh.read()
        git_commit(self.root, {ENGINE_MARKER: "# the engine\n", iw.PIN_REL: pin})
        want = ("(sudo fabric-managed install --sha <main's sha> "
                "--operator-sha <the operator repository's main sha, by git ls-remote>)")
        with unittest.mock.patch.dict(os.environ):
            for k in ("AGENT_FABRIC_OPERATOR_GIT", "AGENT_FABRIC_OPERATOR_REF"):
                os.environ.pop(k, None)
            r = self.go()
            self.assertEqual(r["status"], "refused")
            self.assertIn(want, r["reason"])
            clone = os.path.join(self.home, "projects", "blueteam-fabric")
            op = git_commit(clone, {"policies/authority.json": "{}\n"})
            r = self.go()
        self.assertIn(want, r["reason"])
        self.assertNotIn(op, r["reason"])
        self.assertEqual(self.claude.mutating(), [])

    def test_neither_is_refused_too_and_has_no_claude_calls_at_all(self):
        r = self.go()
        self.assertEqual(r["status"], "refused")
        self.assertEqual(self.claude.calls, [])

    def test_an_unreadable_managed_file_is_refused_and_nothing_is_retired(self):
        self.old_install()
        for label, text in (("torn", "{torn"), ("not an object", "[]")):
            self.managed(text)
            r = self.go()
            self.assertEqual(r["status"], "refused", label)
            self.untouched()
        self.managed()
        os.chmod(self.managed_file, 0)
        try:
            if os.access(self.managed_file, os.R_OK):   # root reads a mode-0 file: no control to learn from
                self.skipTest("running as root")
            r = self.go()
            self.assertEqual(r["status"], "refused")
            self.assertIn("cannot be read", r["reason"])
            self.untouched()
        finally:
            os.chmod(self.managed_file, 0o644)
        self.assertEqual(self.go()["status"], "managed", "positive control: the same file, readable, retires")

    def test_a_managed_path_that_is_missing_is_refused_and_nothing_is_retired(self):
        self.old_install()
        os.rmdir(self.managed_dir)
        self.managed()
        r = self.go()
        self.assertEqual(r["status"], "refused")
        self.assertIn("does not exist", r["reason"])
        self.untouched()

    def test_a_managed_file_that_does_not_enable_the_plugin_or_names_no_directory_is_refused(self):
        self.old_install()
        src = {"source": "directory", "path": self.managed_dir}
        for label, doc in (("disabled", {"enabledPlugins": {PID: False}, "extraKnownMarketplaces": {MKT: {"source": src}}}),
                           ("no marketplace", {"enabledPlugins": {PID: True}}),
                           ("a github marketplace", {"enabledPlugins": {PID: True}, "extraKnownMarketplaces": {MKT: {"source": {"source": "github", "repo": "a/b"}}}})):
            self.managed(doc)
            self.assertEqual(self.go()["status"], "refused", label)
            self.untouched()

    # --- idempotence and the marketplace rule -------------------------------------------------------------------------
    def test_a_second_run_is_a_no_op_and_answers_the_same_status(self):
        self.managed()
        self.old_install()
        self.assertEqual(self.go()["status"], "managed")
        before = len(self.claude.calls)
        r = self.go()
        self.assertEqual((r["status"], r["retired"]), ("managed", []))
        self.assertEqual(self.claude.mutating()[2:], [], "the second run mutates nothing")
        self.assertGreater(len(self.claude.calls), before, "…and still reads what Claude Code holds")

    def test_a_marketplace_entry_that_is_not_this_accounts_copy_is_left_alone(self):
        self.managed()
        self.old_install(market=False)
        self.claude.markets.append({"name": MKT, "source": "directory", "path": self.managed_dir})
        r = self.go()
        self.assertEqual(r["retired"], ["user-scope plugin", "marketplace directory", "install marker"])
        self.assertEqual(self.claude.markets[0]["path"], self.managed_dir)

    def test_a_copy_that_is_a_link_to_the_managed_directory_does_not_make_the_managed_entry_ours(self):
        # The real `marketplace list --json` row, read back on claude 2.1.332: name, source "directory", path, installLocation.
        self.managed()
        os.makedirs(os.path.dirname(self.own_copy))
        os.symlink(self.managed_dir, self.own_copy)
        self.claude.markets.append({"name": MKT, "source": "directory", "path": self.managed_dir, "installLocation": self.managed_dir})
        r = self.go()
        self.assertEqual(r["retired"], ["marketplace directory"])
        self.assertEqual(self.claude.mutating(), [])
        self.assertEqual(self.claude.markets[0]["path"], self.managed_dir)
        # positive control: an entry naming the account's own path (the link) is the account's and goes
        os.symlink(self.managed_dir, self.own_copy)
        self.claude.markets[0]["path"] = self.own_copy
        self.assertEqual(self.go()["retired"], ["user marketplace", "marketplace directory"])

    def test_only_what_exists_is_retired(self):
        self.managed()
        self.old_install(plugin=False, market=False)
        r = self.go()
        self.assertEqual(r["retired"], ["marketplace directory", "install marker"])
        self.assertEqual(self.claude.mutating(), [])

    def test_a_symlink_at_the_marketplace_path_is_removed_as_a_link_and_its_target_stays(self):
        self.managed()
        os.makedirs(os.path.dirname(self.own_copy))
        os.symlink(self.managed_dir, self.own_copy)
        r = self.go()
        self.assertEqual(r["retired"], ["marketplace directory"])
        self.assertTrue(os.path.isdir(self.managed_dir))
        self.assertFalse(os.path.lexists(self.own_copy))

    # --- failure classes ----------------------------------------------------------------------------------------------
    def test_a_claude_that_cannot_say_what_it_holds_changes_nothing(self):
        self.managed()
        self.old_install()
        for verb in ("list", "marketplace list"):
            for how in ("garbage", "fail", "hang"):
                self.claude.garbage = self.claude.fail = self.claude.hang = None
                setattr(self.claude, how, verb)
                r = self.go()
                self.assertEqual(r["status"], "failed", (verb, how))
                self.assertIn("not known", r["reason"])
                self.untouched()
        os.unlink(os.path.join(self.home, ".local", "bin", "claude"))
        r = self.go()
        self.assertEqual(r["status"], "failed")
        self.assertIn("claude is not installed", r["reason"])

    def test_a_failed_uninstall_leaves_the_directory_and_marker_and_a_retry_finishes(self):
        self.managed()
        self.old_install()
        self.claude.fail = "uninstall"
        r = self.go()
        self.assertEqual(r["status"], "failed")
        self.assertIn("claude plugin uninstall", r["reason"])
        self.assertTrue(os.path.isdir(self.own_copy) and os.path.exists(self.marker))
        self.claude.fail = None
        self.assertEqual(self.go()["status"], "managed")
        self.assertFalse(os.path.lexists(self.own_copy))

    def test_a_failed_marketplace_remove_keeps_the_directory_the_marketplace_still_names(self):
        self.managed()
        self.old_install()
        self.claude.fail = "marketplace remove"
        r = self.go()
        self.assertEqual((r["status"], r["retired"]), ("failed", ["user-scope plugin"]))
        self.assertTrue(os.path.isdir(self.own_copy))

    def test_an_uninstall_that_leaves_the_record_is_a_failure(self):
        self.managed()
        self.old_install()
        self.claude.sticky = True
        r = self.go()
        self.assertEqual(r["status"], "failed")
        self.assertIn("still lists", r["reason"])

    def test_a_hung_uninstall_is_a_failure_naming_the_bound(self):
        self.managed()
        self.old_install()
        self.claude.hang = "uninstall"
        r = self.go()
        self.assertEqual(r["status"], "failed")
        self.assertIn(f"{cp.CLAUDE_TIMEOUT_S} s", r["reason"])

    def test_a_pin_without_a_usable_channel_plugin_changes_nothing(self):
        self.managed()
        self.old_install()
        with open(os.path.join(self.root, iw.PIN_REL), "w") as fh:
            json.dump({"channel_plugin": {"plugin": "Bad Name", "marketplace": MKT}}, fh)
        r = self.go()
        self.assertEqual(r["status"], "failed")
        self.assertEqual(self.claude.calls, [])

    def test_an_argument_is_refused_and_a_second_run_at_once_is_refused_not_queued(self):
        self.managed()
        self.old_install()
        self.assertEqual(self.go({"args": {"path": "/etc"}})["status"], "refused")
        self.assertEqual(self.claude.calls, [])
        os.makedirs(self.state, exist_ok=True)
        fd = os.open(os.path.join(self.state, cp.LOCK), os.O_WRONLY | os.O_CREAT, 0o600)
        self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX)
        r = self.go()
        self.assertEqual(r["status"], "refused")
        self.assertIn("another", r["reason"])
        self.assertEqual(self.claude.calls, [])


class Wiring(Base):
    def test_the_op_is_an_operator_action_and_not_public(self):
        self.assertIn(cp.PLUGIN_OP, ops.OPS)
        self.assertIn(cp.PLUGIN_OP, ACTION_OPS)
        self.assertNotIn(cp.PLUGIN_OP, ops.PUBLIC_OPS)
        self.assertEqual(cp.PLUGIN_OP, "interweave-plugin-install")
        self.assertEqual(ctl.ACTION_OK[cp.PLUGIN_OP], ["managed"])

    def test_the_daemon_answers_it_in_the_wires_reply_shape_and_refuses_an_argument(self):
        self.managed()
        self.old_install()
        ctx = {"me": {"address": "h/a"}, "started": "2026-10-25T10:00:00.000Z", "home": self.home, "root": self.root,
               "carrier_plugin_opts": {"state": self.state, "run": self.claude, "managed_path": self.managed_file}}
        r = agentd.answer({"id": "q", "op": cp.PLUGIN_OP, "to": "*", "from": "h/user"}, ctx)
        self.assertEqual((r["op"], list(r["data"]), r["data"][cp.PLUGIN_OP]["status"]), (cp.PLUGIN_OP, [cp.PLUGIN_OP, "agentd"], "managed"))
        r = agentd.answer({"id": "q2", "op": cp.PLUGIN_OP, "to": "*", "args": {"url": "https://x"}, "from": "h/user"}, ctx)
        self.assertEqual(r["data"][cp.PLUGIN_OP]["status"], "refused")

    def test_fabric_ctl_has_the_verb_signed_and_its_table_reads_the_reply(self):
        verb = next(v for v in ctl.VERBS if v.name == cp.PLUGIN_OP)
        self.assertEqual(verb.signed, "always")
        rows = [{"account": "a", "status": "ok", "interweavePluginInstall": {"status": "managed", "retired": ["user-scope plugin", "marketplace directory"]}},
                {"account": "b", "status": "ok", "interweavePluginInstall": {"status": "managed", "retired": []}},
                {"account": "c", "status": "ok", "interweavePluginInstall": {"status": "refused", "reason": "the host's managed settings do not carry it"}}]
        lines = ctl.table(cp.PLUGIN_OP, rows).split("\n")
        self.assertIn("managed", lines[1])
        self.assertIn("user-scope plugin, marketplace directory", lines[1])
        self.assertIn("nothing to retire", lines[2])
        self.assertIn("refused", lines[3])
        self.assertIn("do not carry it", lines[3])


if __name__ == "__main__":
    unittest.main()
