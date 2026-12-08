#!/usr/bin/env python3
"""Tests for tools/fabric/control/carrier_plugin.py: the `interweave-plugin-install` action (agent-fabric ADR-043 rule 1, ADR-064).
The release is the carrier-install tests' archive with the layout of the real one's `claude-plugin/` added; the download is
their fake; Claude Code is a fake `claude` that keeps the state the real one keeps (the user settings' pluginConfigs, the
installed plugin and its recorded version), measured against claude 2.1.332. Nothing reaches the network, no real claude
runs, and nothing is written outside the scratch directories."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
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
from test_control_carrier_install import OTHER_FIXTURE_ENTROPY, TOKEN, VERSION, Case, default_members, minisig_for  # noqa: E402

# The names are the checked-in pin's channel_plugin, as the action reads them: a test that spelled them would pass a code that did too.
with open(os.path.join(HERE, iw.PIN_REL), encoding="utf-8") as _fh:
    NAMES = managed_settings.channel_plugin(_fh.read())
PLUG, MKT = NAMES["plugin"], NAMES["marketplace"]
PID = f"{PLUG}@{MKT}"
MARKET_JSON = json.dumps({"name": MKT, "owner": {"name": "o"}, "metadata": {"description": "d"},
                          "plugins": [{"name": PLUG, "source": f"./{PLUG}"}]})


def plugin_json(version: str = VERSION, name: str = PLUG) -> bytes:
    return json.dumps({"name": name, "version": version}).encode()


def members(version: str = VERSION, **drop) -> list[tuple[str, bytes, str]]:
    over = {"claude-plugin": (b"", "dir"), "claude-plugin/.claude-plugin": (b"", "dir"), f"claude-plugin/{PLUG}": (b"", "dir"),
            f"claude-plugin/{PLUG}/.claude-plugin": (b"", "dir"), f"claude-plugin/{PLUG}/bin": (b"", "dir"),
            "claude-plugin/.claude-plugin/marketplace.json": (MARKET_JSON.encode(), "file"),
            f"claude-plugin/{PLUG}/.claude-plugin/plugin.json": (plugin_json(version), "file"),
            f"claude-plugin/{PLUG}/bin/claude-channel": (b"#!/bin/sh\n# the bridge\n", "exec")}
    return default_members({k: v for k, v in over.items() if k not in drop})


class FakeClaude:
    """The part of claude the action uses. State lives where the real one keeps it: the user settings file and a record of the
    installed plugin, which keeps the version it was installed at until `update` (measured: a directory marketplace loads in
    place but records the old version)."""

    def __init__(self, home: str) -> None:
        self.home = home
        self.settings = os.path.join(home, ".claude", "settings.json")
        self.calls: list[list[str]] = []
        self.installed: dict | None = None
        self.markets: list[str] = []
        self.fail: str | None = None       # a verb that exits 1
        self.hang: str | None = None
        self.list_garbage = False
        self.drop_options = False         # an install that does not write the options (a claude that changed its settings keys)

    def folder_version(self) -> str:
        with open(os.path.join(self.markets[-1], PLUG, ".claude-plugin", "plugin.json")) as fh:
            return json.load(fh)["version"]

    def write_options(self, options: dict) -> None:
        os.makedirs(os.path.dirname(self.settings), exist_ok=True)
        doc = {"pluginConfigs": {PID: {"options": options}}}
        with open(self.settings, "w") as fh:
            json.dump(doc, fh)

    def __call__(self, argv, **kw):
        if os.path.basename(argv[0]) != "claude":
            return subprocess.run(argv, **kw)
        assert kw.get("timeout"), "every claude call is bounded"
        assert kw["env"]["HOME"] == self.home and "GH_TOKEN" not in kw["env"], "claude gets a minimal environment"
        self.calls.append(list(argv[1:]))
        verb = " ".join(argv[2:4]) if argv[2] == "marketplace" else argv[2]
        done = lambda rc=0, out="": subprocess.CompletedProcess(argv, rc, out, "")   # noqa: E731
        if self.hang == verb:
            raise subprocess.TimeoutExpired(argv, kw["timeout"])
        if self.fail == verb:
            return done(1, "")
        if verb == "list":
            if self.list_garbage:
                return done(0, "not json")
            rows = [{"id": "cc-plugin-privacy@builtin", "version": "unknown", "scope": "user", "enabled": True}]
            if self.installed:
                rows.append({"id": PID, "scope": "user", "readFromFolder": os.path.join(self.markets[-1], PLUG),
                             "version": self.installed["version"], "enabled": self.installed["enabled"]})
            return done(0, json.dumps(rows))
        if verb == "marketplace add":
            assert os.path.isdir(argv[4]), "the marketplace is added from a directory that exists"
            self.markets.append(argv[4])
            return done()
        if verb == "install":
            opts = {a.split("=", 1)[0]: a.split("=", 1)[1] for i, a in enumerate(argv) if i and argv[i - 1] == "--config"}
            assert argv[3:6] == [PID, "--scope", "user"], argv
            self.installed = self.installed or {"version": self.folder_version(), "enabled": True}
            self.write_options({} if self.drop_options else opts)
            return done()
        if verb == "enable":
            assert argv[3:] == [PID, "--scope", "user"], argv
            self.installed["enabled"] = True
            return done()
        if verb == "update":
            self.installed["version"] = self.folder_version()
            return done()
        raise AssertionError(f"unexpected claude call {argv}")


class Plugin(Case):
    def setUp(self):
        super().setUp()
        env = {"CLAUDE_CONFIG_DIR": "x"}
        patcher = unittest.mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("CLAUDE_CONFIG_DIR")
        os.makedirs(self.bindir)
        with open(os.path.join(self.bindir, "claude"), "w") as fh:
            fh.write("#!/bin/sh\nexit 1\n")
        self.claude = FakeClaude(self.home)
        self.sentinel_calls = self.claude.calls
        self.release(members())

    def release(self, members=None, pin_over=None, artifact=None):
        """The pin as the install suite writes it, plus the channel_plugin the real pin carries (the names are the pin's to say)."""
        art = super().release(members, pin_over, artifact)
        self.set_names(NAMES)
        return art

    def set_names(self, names):
        with open(os.path.join(self.root, iw.PIN_REL)) as fh:
            pin = json.load(fh)
        pin["channel_plugin"] = names
        with open(os.path.join(self.root, iw.PIN_REL), "w") as fh:
            json.dump(pin, fh)

    def run_logged(self, argv, **kw):
        self.events.append(f"run {os.path.basename(argv[0])} {' '.join(argv[2:4])}")
        return self.claude(argv, **kw)

    def plugin(self, request=None, **kw):
        opts = dict(root=self.root, home=self.home, state=self.state, fetch=self.fetch, token=lambda name: TOKEN, machine="x86_64",
                    run=self.run_logged, lease=self.lease)
        opts.update(kw)
        return cp.plugin_install({} if request is None else request, **opts)

    def mutating(self) -> list[list[str]]:
        return [c for c in self.claude.calls if c[1] != "list"]

    def nothing_changed(self):
        self.assertEqual(self.mutating(), [])
        self.assertFalse(os.path.exists(cp.marketplace_dir(self.home)))
        self.assertFalse(os.path.exists(os.path.join(self.state, cp.MARKER)))
        self.assertFalse(os.path.exists(os.path.join(self.state, cp.WORK)), "the temporary directory is gone")


class Install(Plugin):
    def test_it_installs_the_plugin_of_the_pinned_archive_at_user_scope_with_the_two_options(self):
        r = self.plugin()
        sha = hashlib.sha256(self.artifact).hexdigest()
        self.assertEqual(r, {"status": "installed", "version": VERSION, "sha256": sha, "plugin": PID, "options": {"profile": "gzcoord", "endpoint": "claude"}})
        market = cp.marketplace_dir(self.home)
        self.assertEqual(self.mutating(), [["plugin", "marketplace", "add", market],
                                           ["plugin", "install", PID, "--scope", "user", "--config", "profile=gzcoord", "--config", "endpoint=claude"]])
        with open(self.claude.settings) as fh:
            self.assertEqual(json.load(fh)["pluginConfigs"][PID]["options"], {"profile": "gzcoord", "endpoint": "claude"})
        with open(os.path.join(market, PLUG, ".claude-plugin", "plugin.json"), "rb") as fh:
            self.assertEqual(fh.read(), plugin_json())
        self.assertTrue(os.stat(os.path.join(market, PLUG, "bin", "claude-channel")).st_mode & 0o100, "the bridge keeps its execute bit")
        (url, token, k), = self.fetched
        self.assertEqual((url, token, k["max_bytes"]), ("https://api.github.com/repos/o/r/releases/assets/1", TOKEN, len(self.artifact) + 1))
        self.assertEqual([e for e in self.events if e.startswith(("lease", "fetch", "release"))], [f"lease {iw.DOWNLOAD_LEASE} wait_s={iw.LEASE_WAIT_S}", "fetch", "release"])
        marker = cp._read_marker(self.state)
        self.assertEqual(marker, {"version": VERSION, "tag": f"v{VERSION}", "sha256": sha, "options": r["options"], "plugin": PID})
        self.assertEqual(sorted(os.listdir(self.state)), sorted([cp.LOCK, cp.MARKER]), "no temporary file survives")
        self.assertEqual(sorted(os.listdir(os.path.dirname(market))), ["claude-plugin"], "no staging directory survives")
        self.assertNotIn(TOKEN, json.dumps(r) + json.dumps(marker))

    def test_the_profile_is_the_rosters_never_a_default(self):
        with open(os.path.join(self.root, iw.ROSTER_REL), "w") as fh:
            json.dump({"version": 1, "profile": "fleet", "endpoint": "gzcoord", "port_range": [47100, 47199], "rows": []}, fh)
        r = self.plugin()
        self.assertEqual(r["options"], {"profile": "fleet", "endpoint": "claude"})
        self.assertIn("profile=fleet", self.mutating()[1])

    def test_the_second_run_is_a_no_op_that_downloads_nothing_and_changes_nothing(self):
        first = self.plugin()
        before = list(self.claude.calls)
        again = self.plugin()
        self.assertEqual(again, {**first, "status": "current"})
        self.assertEqual(len(self.fetched), 1)
        self.assertEqual(self.claude.calls[len(before):], [["plugin", "list", "--json"]], "a current plugin costs one read")

    def test_what_claude_code_holds_decides_not_the_marker_alone(self):
        self.plugin()
        cases = {"the options were changed": lambda: self.claude.write_options({"profile": "other", "endpoint": "claude"}),
                 "the plugin was disabled": lambda: self.claude.installed.update(enabled=False),
                 "the plugin was removed": lambda: setattr(self.claude, "installed", None),
                 "the marketplace moved": lambda: self.claude.markets.append(os.path.join(self.home, "elsewhere"))}
        for why, change in cases.items():
            with self.subTest(why):
                change()
                self.assertEqual(self.plugin()["status"], "installed", why)
                self.assertEqual(self.plugin()["status"], "current", why)

    def test_a_pin_bump_updates_the_recorded_version_and_rewrites_the_options(self):
        self.plugin()
        self.release(members("0.1.1"))
        with open(os.path.join(self.root, iw.PIN_REL)) as fh:
            pin = json.load(fh)
        rel = pin["releases"].pop(VERSION)
        rel["tag"] = "v0.1.1"
        pin["releases"]["0.1.1"], pin["current"] = rel, "0.1.1"
        with open(os.path.join(self.root, iw.PIN_REL), "w") as fh:
            json.dump(pin, fh)
        r = self.plugin()
        self.assertEqual((r["status"], r.get("version"), r.get("reason")), ("installed", "0.1.1", None))
        self.assertEqual(self.claude.installed["version"], "0.1.1")
        self.assertEqual(self.mutating()[-1], ["plugin", "update", PID, "--scope", "user"])
        self.assertEqual(self.plugin()["status"], "current")


class Names(Plugin):
    def test_the_names_are_the_pins_not_the_codes(self):
        """A release that renames the plugin is one pin commit: the archive check follows it, and nothing is installed from a mismatch."""
        for names, why in (({"plugin": PLUG, "marketplace": "renamed-market"}, r"marketplace is not named renamed-market"),
                           ({"plugin": "renamed", "marketplace": MKT}, r"no usable claude-plugin/")):
            with self.subTest(names):
                self.set_names(names)
                r = self.plugin()
                self.assertEqual(r["status"], "failed")
                self.assertRegex(r["reason"], why)
                self.assertEqual(self.mutating(), [])

    def test_a_pin_without_a_usable_channel_plugin_installs_nothing(self):
        for bad in (None, {"plugin": "x"}, {"plugin": "A B", "marketplace": "m"}, "interweave@interweave"):
            with self.subTest(bad=bad):
                self.set_names(bad)
                r = self.plugin()
                self.assertEqual(r["status"], "failed")
                self.assertRegex(r["reason"], "channel_plugin")
                self.assertEqual(self.mutating(), [])


class Refusals(Plugin):
    def test_a_digest_that_is_not_the_pins_installs_nothing(self):
        self.artifact = self.artifact + b"x"
        r = self.plugin()
        self.assertEqual(r["status"], "failed")
        self.assertRegex(r["reason"], r"size mismatch|sha256 mismatch")
        self.nothing_changed()
        self.assertEqual(self.claude.calls, [["plugin", "list", "--json"]], "claude was only asked what it holds")

    def test_a_same_size_archive_with_another_digest_is_refused_by_the_digest(self):
        flipped = bytearray(self.artifact)
        flipped[-1] ^= 1
        self.artifact = bytes(flipped)
        r = self.plugin()
        self.assertEqual(r["status"], "failed")
        self.assertIn("sha256 mismatch", r["reason"])
        self.nothing_changed()

    def test_an_unsigned_release_a_bad_signature_and_an_argument_are_refused(self):
        self.release(members(), pin_over={"signed": False})
        r = self.plugin()
        self.assertEqual(r["status"], "refused")
        self.assertEqual(self.claude.calls, [])
        self.assertEqual(self.fetched, [])
        self.release(members(), pin_over={"minisig": minisig_for(self.artifact, f"interweave-{VERSION}-x86_64-unknown-linux-gnu.tar.gz", OTHER_FIXTURE_ENTROPY)})
        r = self.plugin()
        self.assertEqual(r["status"], "failed")
        self.assertIn("minisign", r["reason"])
        self.nothing_changed()
        self.assertEqual(self.plugin({"args": {"url": "https://x"}})["status"], "refused")
        self.assertEqual(self.plugin({"args": {"version": "0.4.0"}})["status"], "refused")

    def test_an_archive_whose_plugin_is_not_the_pinned_release_installs_nothing(self):
        for why, mem in {"another version": members("9.9.9"), "no plugin": members(**{f"claude-plugin/{PLUG}/.claude-plugin/plugin.json": 0}),
                         "another name": [(n, plugin_json(name="other") if n.endswith("plugin.json") else c, k) for n, c, k in members()],
                         "no bridge": members(**{f"claude-plugin/{PLUG}/bin/claude-channel": 0}),
                         "a bridge that cannot run": [(n, c, "file" if n.endswith("claude-channel") else k) for n, c, k in members()]}.items():
            with self.subTest(why):
                self.release(mem)
                r = self.plugin()
                self.assertEqual(r["status"], "failed", why)
                self.assertIn("nothing was installed", r["reason"])
                self.nothing_changed()

    def test_no_claude_or_one_that_cannot_say_what_it_holds_is_a_failure_and_never_an_install(self):
        os.unlink(os.path.join(self.bindir, "claude"))
        r = self.plugin()
        self.assertEqual((r["status"], self.fetched), ("failed", []))
        self.assertIn("claude is not installed", r["reason"])
        with open(os.path.join(self.bindir, "claude"), "w") as fh:
            fh.write("#!/bin/sh\n")
        for why, setup in {"list exits 1": lambda: setattr(self.claude, "fail", "list"), "list hangs": lambda: setattr(self.claude, "hang", "list"),
                           "list prints no JSON": lambda: setattr(self.claude, "list_garbage", True)}.items():
            with self.subTest(why):
                self.claude.fail = self.claude.hang = None
                self.claude.list_garbage = False
                setup()
                r = self.plugin()
                self.assertEqual(r["status"], "failed", why)
                self.assertIn("is not known", r["reason"])
                self.assertEqual(self.fetched, [], "unknown is not absent: nothing was downloaded")
                self.nothing_changed()

    def test_a_claude_call_that_fails_leaves_no_marker_and_a_retry_finishes(self):
        for verb in ("marketplace add", "install"):
            with self.subTest(verb):
                self.claude.fail = verb
                r = self.plugin()
                self.assertEqual(r["status"], "failed", verb)
                self.assertIn(verb.split()[0], r["reason"])
                self.assertFalse(os.path.exists(os.path.join(self.state, cp.MARKER)))
                self.assertFalse(os.path.exists(os.path.join(self.state, cp.WORK)))
        self.claude.fail = None
        self.assertEqual(self.plugin()["status"], "installed")
        self.assertEqual(self.plugin()["status"], "current")

    def test_a_state_that_is_not_what_was_asked_after_the_install_is_a_failure_with_no_marker(self):
        self.claude.drop_options = True
        r = self.plugin()
        self.assertEqual(r["status"], "failed")
        self.assertIn("does not show the plugin", r["reason"])
        self.assertIn('"options_ok": false', r["reason"])
        self.assertFalse(os.path.exists(os.path.join(self.state, cp.MARKER)))
        self.claude.drop_options = False
        self.assertEqual(self.plugin()["status"], "installed")

    def test_a_claude_call_that_hangs_is_a_failure_naming_the_bound(self):
        self.claude.hang = "install"
        r = self.plugin()
        self.assertEqual(r["status"], "failed")
        self.assertIn(f"{cp.CLAUDE_TIMEOUT_S} s", r["reason"])

    def test_no_token_and_a_refused_lease_download_nothing(self):
        r = self.plugin(token=lambda name: None)
        self.assertEqual((r["status"], self.fetched), ("failed", []))
        self.assertIn("GH_TOKEN", r["reason"])
        self.lease_refused = iw.LeaseRefused(1, "held")
        r = self.plugin()
        self.assertEqual((r["status"], self.fetched), ("failed", []))
        self.assertEqual(self.mutating(), [])

    def test_a_second_install_at_once_is_refused_not_queued(self):
        import fcntl
        os.makedirs(self.state, mode=0o700)
        fd = os.open(os.path.join(self.state, cp.LOCK), os.O_WRONLY | os.O_CREAT, 0o600)
        self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX)
        r = self.plugin()
        self.assertEqual(r["status"], "refused")
        self.assertIn("another", r["reason"])
        self.assertEqual(self.claude.calls, [])

    def test_a_leftover_marketplace_directory_is_replaced_whole(self):
        market = cp.marketplace_dir(self.home)
        os.makedirs(market)
        with open(os.path.join(market, "stale-file"), "w") as fh:
            fh.write("from an older release\n")
        self.assertEqual(self.plugin()["status"], "installed")
        self.assertFalse(os.path.exists(os.path.join(market, "stale-file")), "the old tree is not merged into the new")
        self.assertEqual(sorted(os.listdir(os.path.dirname(market))), ["claude-plugin"])


class Wiring(Plugin):
    def test_the_op_is_an_operator_action_and_not_public(self):
        self.assertIn(cp.PLUGIN_OP, ops.OPS)
        self.assertIn(cp.PLUGIN_OP, ACTION_OPS)
        self.assertNotIn(cp.PLUGIN_OP, ops.PUBLIC_OPS)
        self.assertEqual(cp.PLUGIN_OP, "interweave-plugin-install")
        self.assertIn(cp.PLUGIN_OP, ctl.ACTION_OK)
        self.assertEqual(ctl.ACTION_OK[cp.PLUGIN_OP], ["installed", "current"])

    def test_the_daemon_answers_it_in_the_wires_reply_shape_and_refuses_an_argument(self):
        ctx = {"me": {"address": "h/a"}, "started": "2026-10-25T10:00:00.000Z", "home": self.home, "root": self.root,
               "carrier_plugin_opts": {"state": self.state, "fetch": self.fetch, "lease": self.lease, "token": lambda n: TOKEN, "machine": "x86_64",
                                       "run": self.run_logged}}
        r = agentd.answer({"id": "q", "op": cp.PLUGIN_OP, "to": "*", "from": "h/user"}, ctx)
        self.assertEqual((r["op"], list(r["data"]), r["data"][cp.PLUGIN_OP]["status"]), (cp.PLUGIN_OP, [cp.PLUGIN_OP, "agentd"], "installed"))
        r = agentd.answer({"id": "q2", "op": cp.PLUGIN_OP, "to": "*", "args": {"url": "https://x"}, "from": "h/user"}, ctx)
        self.assertEqual(r["data"][cp.PLUGIN_OP]["status"], "refused")

    def test_fabric_ctl_has_the_verb_signed_and_its_table_reads_the_reply(self):
        verb = next(v for v in ctl.VERBS if v.name == cp.PLUGIN_OP)
        self.assertEqual(verb.signed, "always")
        rows = [{"account": "a", "status": "ok", "interweavePluginInstall": {"status": "installed", "version": VERSION, "sha256": "ab" * 32}},
                {"account": "b", "status": "ok", "interweavePluginInstall": {"status": "failed", "version": VERSION, "reason": "claude is not installed"}}]
        lines = ctl.table(cp.PLUGIN_OP, rows).split("\n")
        self.assertIn("installed", lines[1])
        self.assertIn("abababababab", lines[1])
        self.assertIn("failed", lines[2])
        self.assertIn("claude is not installed", lines[2])


if __name__ == "__main__":
    unittest.main()
