#!/usr/bin/env python3
"""The fleet hold in `status` (j293): the account's own hold.json, read with runtime/identity.py read_hold, said by the control agent and
marked on the account's row by fabric-ctl. The files are real ones in a scratch state directory; nothing reads this account's own hold.
Each negative case has its positive control: the same account, one file changed."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import ctl, fleet_hold  # noqa: E402
from control.ops import SECTIONS, _wants  # noqa: E402

DECISION = "01a24185-ec8a-784d-be05-07fabb57f8c2"


def placed(*logins, host="h"):
    return [{"login": l, "host": host, "address": f"{host}/{l}"} for l in logins]


def status_reply(login, **sections):
    return {"kind": "reply", "from": f"h/{login}", "op": "status", "data": {"identity": {"role": "r"}, **sections}}


class Scratch(unittest.TestCase):
    def setUp(self) -> None:
        self.state = tempfile.mkdtemp(prefix="fleet-hold-test-")
        self.addCleanup(lambda: __import__("shutil").rmtree(self.state, ignore_errors=True))
        # AGENT_FABRIC_STATE_DIR is what identity.state_root reads first: every read in this class lands in the scratch directory.
        patcher = mock.patch.dict(os.environ, {"AGENT_FABRIC_STATE_DIR": self.state})
        patcher.start()
        self.addCleanup(patcher.stop)

    def hold_file(self, text: str) -> str:
        from control import hold
        path = hold.identity_module().hold_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path


class Section(Scratch):
    def test_held_says_the_record(self) -> None:
        rec = {"agent": None, "host": "h", "reason": "fleet hold for the move", "decision": DECISION, "set_by": "operator-x", "set_at": "2026-12-01T10:00:00Z"}
        self.hold_file(json.dumps(rec))
        self.assertEqual(fleet_hold.section(), {"status": "ok", "held": True, "reason": rec["reason"], "decision": DECISION,
                                                "set_by": "operator-x", "set_at": rec["set_at"]})

    def test_not_held_is_false_and_the_same_account_held_is_not(self) -> None:
        self.assertEqual(fleet_hold.section(), {"status": "ok", "held": False})
        self.hold_file(json.dumps({"reason": "r"}))
        self.assertIs(fleet_hold.section()["held"], True)      # positive control: the file is what changed

    def test_a_hold_json_that_read_hold_refuses_is_unknown_with_the_reason(self) -> None:
        for text in ("{not json", "[]", json.dumps({"agent": None}), json.dumps({"reason": "r", "agent": "someone-else"})):
            with self.subTest(text=text):
                self.hold_file(text)
                s = fleet_hold.section()
                self.assertEqual(s["status"], "unknown")
                self.assertNotIn("held", s)
                self.assertIn("identity:", s["reason"])

    def test_a_document_nested_past_the_stack_is_unknown_not_a_failed_section(self) -> None:
        self.hold_file("[" * 200000)
        s = fleet_hold.section()
        self.assertEqual(s["status"], "unknown")
        self.assertNotIn("held", s)

    def test_an_unreadable_path_is_unknown_never_not_held(self) -> None:
        path = self.hold_file("{}")
        os.remove(path)
        os.mkdir(path)      # a directory where the file belongs: open() raises IsADirectoryError
        s = fleet_hold.section()
        self.assertEqual(s["status"], "unknown")
        self.assertNotIn("held", s)

    def test_status_asks_for_it_and_the_section_runs_in_the_daemon_context(self) -> None:
        self.assertIn("fleet_hold", _wants("status"))
        self.assertEqual(SECTIONS["fleet_hold"]({}), {"status": "ok", "held": False})
        self.assertEqual(SECTIONS["fleet_hold"]({"hold_read": lambda: {"reason": "x"}})["held"], True)


class Row(unittest.TestCase):
    def line(self, section) -> str:
        data = {} if section is None else {"fleet_hold": section}
        rs = ctl.rows(placed("probe"), [status_reply("probe", **data)])
        return ctl.table("status", rs).splitlines()[1]

    def test_held_is_marked_on_the_row_with_its_reason(self) -> None:
        line = self.line({"status": "ok", "held": True, "reason": "fleet hold", "decision": None, "set_by": "operator-x", "set_at": "2026-12-01T10:00:00Z"})
        self.assertIn("HELD: fleet hold (by operator-x, 2026-12-01T10:00:00Z)", line)

    def test_not_held_is_unmarked(self) -> None:
        self.assertNotIn("HELD", self.line({"status": "ok", "held": False}))
        self.assertNotIn("hold ?", self.line({"status": "ok", "held": False}))

    def test_unknown_is_marked_unknown_never_held(self) -> None:
        line = self.line({"status": "unknown", "reason": "identity: x is not valid JSON"})
        self.assertIn("hold ? (identity: x is not valid JSON)", line)
        self.assertNotIn("HELD", line)
        self.assertIn("hold ?", self.line({"status": "failed", "error": "boom"}))
        self.assertIn("hold ?", self.line({"status": "ok"}))      # an answer that does not say held is not "not held"

    def test_an_older_agentd_with_no_section_is_unmarked(self) -> None:
        line = self.line(None)
        self.assertNotIn("HELD", line)
        self.assertNotIn("hold ?", line)
        rows = ctl.rows(placed("probe"), [status_reply("probe")])
        self.assertNotIn("fleet_hold", rows[0], "a row never says null for a section nobody asked")

    def test_the_hold_of_a_hostile_reply_cannot_carry_a_control_character(self) -> None:
        line = self.line({"status": "ok", "held": True, "reason": "a\x1b[31mb\nc", "set_by": "x", "set_at": "y"})
        self.assertNotIn("\x1b", line)
        self.assertEqual(len(ctl.table("status", ctl.rows(placed("probe"), [status_reply("probe", fleet_hold={"status": "ok", "held": True, "reason": "a\nb"})])).splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
