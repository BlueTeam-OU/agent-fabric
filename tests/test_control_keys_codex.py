#!/usr/bin/env python3
"""The Codex review sign-in row of the `keys` read (agent-fabric ADR-053 rule 8, step 5): each login says until when it
can run the review and from which sign-in. Only the expiry leaves: no token, account id or fingerprint.

Each case fails when its guard is removed: the login's own sign-in is read before the synced one and a bad one of its
own is not replaced by the synced one; an unreadable file is "unreadable", never "none"; the row names no secret; the
keys section ends with the row."""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
import chatgpt_signin  # noqa: E402
import gateway_token  # noqa: E402
from chatgpt_fixtures import ACCOUNT, ID_TOKEN, REFRESH, fake_jwt, write_signin  # noqa: E402
from control import ops  # noqa: E402
import control.ops.keys  # noqa: E402,F401 — the package re-exports a function named keys, so the module comes from sys.modules

keys_mod = sys.modules["control.ops.keys"]
UID = os.getuid()
NOW = 1_800_000_000


class Row(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="codex-row-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        self.run = os.path.join(self.tmp, "run")
        os.makedirs(self.home)
        os.makedirs(os.path.join(self.run, str(UID)))

    def own(self, exp, **kw):
        write_signin(os.path.join(self.home, ".codex-chatgpt"), exp, who="OWN-SENTINEL", **kw)

    def synced(self, exp, mode=0o600, text=None):
        path = gateway_token.token_path(UID, self.run, gateway_token.SIGNIN_NAME)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text if text is not None else chatgpt_signin.synced_text(fake_jwt(exp, "SYNCED-SENTINEL"), ACCOUNT))
        os.chmod(path, mode)

    def row(self):
        return keys_mod.codex_signin(self.home, self.run, UID, NOW)

    def test_no_sign_in_at_all_is_none(self):
        self.assertEqual(self.row(), {"name": keys_mod.CODEX_ROW, "present": False})

    def test_the_synced_sign_in_says_when_it_ends_and_that_it_is_the_synced_one(self):
        self.synced(NOW + 3 * 86400)
        self.assertEqual(self.row(), {"name": keys_mod.CODEX_ROW, "present": True, "via": "synced", "state": "ok",
                                      "expires_at": "2027-01-18T08:00:00.000Z", "expired": False})

    def test_an_expired_one_is_said_expired_with_its_date(self):
        self.synced(NOW - 60)
        r = self.row()
        self.assertEqual((r["state"], r["expired"], r["expires_at"]), ("expired", True, "2027-01-15T07:59:00.000Z"))

    def test_the_login_s_own_sign_in_is_read_before_the_synced_one(self):
        self.own(NOW + 10 * 86400)
        self.synced(NOW + 3 * 86400)
        r = self.row()
        self.assertEqual((r["via"], r["expires_at"]), ("own", "2027-01-25T08:00:00.000Z"))

    def test_a_bad_sign_in_of_its_own_is_unreadable_not_replaced_by_the_synced_one(self):
        self.own(NOW + 10 * 86400, mode=0o644)
        self.synced(NOW + 3 * 86400)
        self.assertEqual(self.row(), {"name": keys_mod.CODEX_ROW, "present": True, "via": "own", "state": "unreadable"})

    def test_a_synced_file_that_is_group_readable_or_malformed_is_unreadable_never_none(self):
        for label, kw in (("group readable", {"mode": 0o640}), ("not json", {"text": "{nope"}), ("no account", {"text": json.dumps({"access_token": fake_jwt(NOW + 9999)})})):
            with self.subTest(label):
                self.synced(NOW + 3 * 86400, **kw)
                self.assertEqual(self.row()["state"], "unreadable")

    def test_a_sign_in_with_an_exp_no_date_can_hold_is_unreadable_and_costs_the_account_nothing_else(self):
        for exp in (10 ** 12, -5):
            with self.subTest(exp=exp):
                self.synced(exp)
                self.assertEqual(self.row(), {"name": keys_mod.CODEX_ROW, "present": True, "via": "synced", "state": "unreadable"})
                rows = ops.SECTIONS["keys"]({"home": self.home, "runtime_root": self.run, "run": lambda *a, **k: (_ for _ in ()).throw(OSError("no git"))})
                self.assertIsInstance(rows, list, "the keys section still answers")

    def test_a_fifo_where_the_sign_in_should_be_is_unreadable_at_once(self):
        import threading
        path = gateway_token.token_path(UID, self.run, gateway_token.SIGNIN_NAME)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.mkfifo(path, 0o600)
        got = []
        th = threading.Thread(target=lambda: got.append(self.row()), daemon=True)
        th.start()
        th.join(5)
        self.assertFalse(th.is_alive(), "the keys read must not block on a FIFO")
        self.assertEqual(got[0]["state"], "unreadable")

    def test_the_row_carries_no_token_account_id_or_fingerprint(self):
        self.own(NOW + 10 * 86400)
        self.synced(NOW + 3 * 86400)
        text = json.dumps([self.row(), keys_mod.codex_signin(self.home, self.run, UID, NOW + 99 * 86400)])
        for secret in (fake_jwt(NOW + 10 * 86400, "OWN-SENTINEL"), fake_jwt(NOW + 3 * 86400, "SYNCED-SENTINEL"), "SENTINEL", ACCOUNT, REFRESH, ID_TOKEN):
            self.assertNotIn(secret, text)
        self.assertEqual(sorted(self.row()), ["expired", "expires_at", "name", "present", "state", "via"])

    def test_the_keys_section_ends_with_the_row_and_hands_it_the_scratch_runtime_root(self):
        self.synced(int(time.time()) + 3 * 86400)
        rows = ops.SECTIONS["keys"]({"home": self.home, "runtime_root": self.run, "run": lambda *a, **k: (_ for _ in ()).throw(OSError("no git here"))})
        codex = [r for r in rows if r["name"] == keys_mod.CODEX_ROW]
        self.assertEqual((len(codex), rows[-1]["name"], codex[0]["via"]), (1, keys_mod.CODEX_ROW, "synced"))


class RelayRow(unittest.TestCase):
    """The parent's relay report (ADR-076) as a row of the keys section: present only where a report is, before the
    codex row, saying what needs attention; an unreadable report is said, never read as clear."""

    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="keys-relay-")
        self.addCleanup(shutil.rmtree, self.home, True)
        self.path = os.path.join(self.home, ".local", "state", "agent-fabric", "store-relay.json")
        os.makedirs(os.path.dirname(self.path))

    def section(self):
        return ops.SECTIONS["keys"]({"home": self.home, "runtime_root": self.home,
                                     "run": lambda *a, **k: (_ for _ in ()).throw(OSError("no git here"))})

    def report(self, **doc):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "findings": [], "open_grants": [],
                       "problems": [], **doc}, fh)

    def test_no_report_no_row(self):
        self.assertNotIn(keys_mod.RELAY_ROW, [r["name"] for r in self.section()])

    def test_a_report_with_a_refused_handoff_is_a_row_before_the_codex_row_carrying_its_line(self):
        self.report(findings=[{"sender": "architect-cto", "handoff": "h1", "entry": "client/c/N.gpg", "state": "refused", "reason": "no"}])
        rows = self.section()
        names = [r["name"] for r in rows]
        self.assertEqual((names[-1], names[-2]), (keys_mod.CODEX_ROW, keys_mod.RELAY_ROW), names)
        row = rows[-2]
        self.assertEqual(row["state"], "attention")
        self.assertEqual(row["attention"], ["architect-cto handoff h1 client/c/N.gpg: refused \u2014 no"])

    def test_a_report_of_a_cycle_that_ended_long_ago_is_attention(self):
        self.report(at="2020-01-01T00:00:00Z")
        row = self.section()[-2]
        self.assertEqual(row["state"], "attention")
        self.assertTrue(any("relay is not running" in ln for ln in row["attention"]), row)

    def test_a_clean_report_is_clear_and_an_unreadable_one_is_not(self):
        self.report()
        self.assertEqual(self.section()[-2]["state"], "clear")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        self.assertEqual(self.section()[-2]["state"], "unreadable")


if __name__ == "__main__":
    unittest.main()
