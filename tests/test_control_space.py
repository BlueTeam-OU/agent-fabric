#!/usr/bin/env python3
"""The disk fence's second half (j206): the filesystem holding $HOME under 10 % free is said in the account's status (`space`), in its
state record (`disk_low`) and, on the coordinator, in one INFO per episode (control/space.py, disk_alarm.py). Every filesystem here is a
fake `usage`; nothing reads this host's disk. Each negative case has its positive control: the same account, one number changed."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import ctl, disk_alarm, protocol, sessions, space  # noqa: E402
from control.ops import SECTIONS, _wants  # noqa: E402


def usage(free_percent: float, total: int = 1000):
    return lambda path: types.SimpleNamespace(total=total, used=total - int(total * free_percent / 100), free=int(total * free_percent / 100))


class Section(unittest.TestCase):
    def test_the_threshold_is_under_ten_percent_free(self) -> None:
        for pct, low in ((9, True), (9.9, True), (10, False), (11, False), (0, True), (100, False)):
            s = space.section("/h", usage(pct, 10_000))
            self.assertEqual((s["status"], s["low"]), ("ok", low), pct)
        self.assertEqual(space.section("/h", usage(8))["free_percent"], 8.0)
        near = space.section("/h", lambda p: types.SimpleNamespace(total=10_000, used=9_004, free=996))
        self.assertEqual((near["low"], near["free_percent"]), (True, 9.9))      # never "10%" beside "alarm under 10%"

    def test_what_cannot_be_asked_is_unknown_never_not_low(self) -> None:
        def gone(path):
            raise FileNotFoundError(2, "No such file or directory")
        self.assertEqual(space.section("/h", gone)["status"], "unknown")
        self.assertIsNone(space.low_flag("/h", gone))
        self.assertEqual(space.section("/h", lambda p: types.SimpleNamespace(total=0, used=0, free=0))["status"], "unknown")
        self.assertIs(space.low_flag("/h", usage(9)), True)      # positive control: asked, it says

    def test_status_carries_the_section(self) -> None:
        self.assertIn("space", _wants("status"))
        self.assertEqual(SECTIONS["space"]({"home": "/"})["status"], "ok")

    def test_the_status_cell_says_only_what_is_low_or_unknown(self) -> None:
        self.assertEqual(ctl._space_cell(space.section("/h", usage(11))), "")
        self.assertIn("DISK LOW: 9% free", ctl._space_cell(space.section("/h", usage(9))))
        self.assertIn("disk ?", ctl._space_cell({"status": "unknown", "reason": "x"}))
        self.assertEqual(ctl._space_cell(None), "")      # an older control agent has no section


class Record(unittest.TestCase):
    def watcher(self, flag, posts):
        d = tempfile.mkdtemp(prefix="space-test-")
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        return sessions.StateWatcher(address="h/x", post=posts.append, file=os.path.join(d, "none.json"), proc=d, now=lambda: 0.0,
                                     log=lambda m: None, disk_low=flag)

    def test_the_record_says_low_and_posts_again_when_it_changes(self) -> None:
        posts: list = []
        state = [True]
        w = self.watcher(lambda: state[0], posts)
        w.tick()
        w.tick()
        state[0] = False
        w.tick()
        self.assertEqual([p.get("disk_low") for p in posts], [True, False])      # unchanged: not posted again
        self.assertTrue(set(posts[0]) <= set(protocol.ENVELOPE_KEYS["state"]["required"]) | set(protocol.ENVELOPE_KEYS["state"]["optional"]))

    def test_an_unmeasured_disk_leaves_the_key_out(self) -> None:
        posts: list = []
        self.watcher(lambda: None, posts).tick()
        self.assertNotIn("disk_low", posts[0])

    def test_the_record_carries_the_filesystem_beside_the_flag_and_only_then(self) -> None:
        posts: list = []
        d = tempfile.mkdtemp(prefix="space-test-")
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))

        def mk(low, fs):
            return sessions.StateWatcher(address="h/x", post=posts.append, file=os.path.join(d, "none.json"), proc=d, now=lambda: 0.0,
                                         log=lambda m: None, disk_low=lambda: low, disk_fs=lambda: fs)
        mk(True, "8:1").tick()
        mk(True, None).tick()
        mk(None, "8:1").tick()      # no measurement of the disk: no filesystem either
        self.assertEqual([(p.get("disk_low"), p.get("disk_fs")) for p in posts], [(True, "8:1"), (True, None), (None, None)])
        self.assertIn("disk_fs", protocol.ENVELOPE_KEYS["state"]["optional"])

    def test_fs_id_is_major_minor_of_the_home_and_none_when_unreadable(self) -> None:
        self.assertRegex(space.fs_id(tempfile.gettempdir()), r"^\d+:\d+$")
        self.assertEqual(space.fs_id("/x", stat=lambda p: os.stat_result((0,) * 10)) , "0:0")
        def boom(p):
            raise OSError("no")
        self.assertIsNone(space.fs_id("/x", stat=boom))

    def test_a_reader_holds_the_filesystem_to_a_string(self) -> None:
        rec = {"v": 1, "kind": "state", "from": "h/x", "ts": "2026-12-02T00:00:00.000Z", "sessions": []}
        ok = lambda r: ctl.state_record_of({"content": json.dumps(r)}, {"h/x"})  # noqa: E731
        self.assertIsNotNone(ok({**rec, "disk_fs": "8:1"}))
        self.assertIsNone(ok({**rec, "disk_fs": 8}))

    def test_a_reader_holds_the_flag_to_a_bool(self) -> None:
        rec = {"v": 1, "kind": "state", "from": "h/x", "ts": "2026-12-02T00:00:00.000Z", "sessions": []}
        ok = lambda r: ctl.state_record_of({"content": json.dumps(r)}, {"h/x"})  # noqa: E731
        self.assertIsNotNone(ok({**rec, "disk_low": True}))
        self.assertIsNone(ok({**rec, "disk_low": "yes"}))


def row(account: str, low, host: str = "h", address: str | None = None, fs: str | None = None) -> dict:
    rec = {"v": 1, "kind": "state", "from": address or f"{host}/{account}", "ts": "t", "sessions": []}
    if low is not None:
        rec["disk_low"] = low
    if fs is not None:
        rec["disk_fs"] = fs
    return {"account": account, "host": host, "status": "ok", "state": {"address": address or f"{host}/{account}", "state": rec}}


class Alarm(unittest.TestCase):
    def run_alarm(self, rows, ledger=None, dry=False):
        sent: list = []
        out = disk_alarm.alarm(rows, ledger or {}, "h/user", dry, lambda a, d, t: sent.append((a, t)))
        return out, sent

    def test_low_is_said_once_per_episode_and_a_recovery_ends_it(self) -> None:
        (ledger, said, failed), sent = self.run_alarm([row("a", True), row("b", False)])
        self.assertEqual((sent, ledger, failed), ([("h|", "h/user")], {"h|": "low"}, []))
        self.assertEqual(len(said), 1)
        (ledger2, _, _), sent2 = self.run_alarm([row("a", True)], ledger)
        self.assertEqual(sent2, [])      # the same episode is not said again
        (ledger3, _, _), _ = self.run_alarm([row("a", False)], ledger2)
        self.assertEqual(ledger3, {})
        _, sent4 = self.run_alarm([row("a", True)], ledger3)
        self.assertEqual(len(sent4), 1)      # the next fill is a new episode

    def test_unknown_is_neither_an_alarm_nor_a_recovery(self) -> None:
        (ledger, _, _), sent = self.run_alarm([row("a", None), {"account": "b", "host": "h", "status": "no answer"}], {"h|": "low", "b": "low"})
        self.assertEqual((sent, ledger), ([], {"h|": "low", "b": "low"}))

    def test_a_record_that_is_not_the_rows_own_is_ignored(self) -> None:
        _, sent = self.run_alarm([row("a", True, address="h/other")])
        self.assertEqual(sent, [])
        self.assertEqual(len(self.run_alarm([row("a", True)])[1]), 1)      # positive control

    def test_a_dry_run_sends_nothing_and_records_nothing(self) -> None:
        (ledger, said, _), sent = self.run_alarm([row("a", True)], dry=True)
        self.assertEqual((sent, ledger, len(said)), ([], {}, 1))

    def test_a_dry_run_leaves_the_ledger_file_byte_identical(self) -> None:
        from unittest import mock
        from control import deaf_alarm
        from control.ops import util
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, disk_alarm.LEDGER)
            deaf_alarm.write_ledger(path, {"h|": "low"})
            before = open(path, "rb").read()
            for dry, changed in ((True, False), (False, True)):      # the live run is the positive control: it does drop the recovered
                with mock.patch.object(util, "state_dir", return_value=d), mock.patch.object(deaf_alarm, "read_rows", return_value=[row("a", False)]):
                    self.assertEqual(disk_alarm.main(["--to", "h/user"] + (["--dry-run"] if dry else [])), 0)
                self.assertEqual(open(path, "rb").read() != before, changed, dry)

    def test_a_failed_send_is_not_recorded(self) -> None:
        def boom(a, d, t):
            raise RuntimeError("gzcoord-send exited 1")
        ledger, said, failed = disk_alarm.alarm([row("a", True)], {}, "h/user", False, boom)
        self.assertEqual((ledger, said, len(failed)), ({}, [], 1))

    def test_the_message_is_composed_and_sent_through_the_deaf_alarms_send(self) -> None:
        from control import deaf_alarm
        seen: dict = {}

        def run(argv, **kw):
            if argv[0] == "gzcoord-compose":
                seen["subject"] = argv[argv.index("--subject") + 1]
                with open(argv[argv.index("-o") + 1], "w") as fh:
                    fh.write("[GZCOORD/1] INFO\nTO: h/user\nSUBJECT: s\n\nCONTEXT:\n\nNOTES:\n\nREFERENCES:\n")
            else:
                with open(argv[1]) as fh:
                    seen["text"] = fh.read()
            return subprocess.CompletedProcess(argv, 0, "", "")
        deaf_alarm.send("h|", {"episode": "low", "host": "h", "accounts": ["a", "b"]}, "h/user", run, message=disk_alarm.message)
        self.assertEqual(seen["subject"], "h: /home under 10% free (2 accounts)")
        self.assertIn("a, b", seen["text"])
        self.assertIn("fabric-jobs tidy --dry-run", seen["text"])

    def test_31_low_accounts_on_one_filesystem_are_one_message_naming_all(self) -> None:
        rows = [row(f"acct{i:02d}", True, host="develop-qzapp", fs="8:1") for i in range(31)]
        seen: list = []
        ledger, said, failed = disk_alarm.alarm(rows, {}, "h/user", False, lambda g, d, t: seen.append((g, d)))
        self.assertEqual((len(seen), len(said), failed, ledger), (1, 1, [], {"develop-qzapp|8:1": "low"}))
        self.assertEqual(len(seen[0][1]["accounts"]), 31)
        subject, context, _ = disk_alarm.message(*seen[0])
        self.assertEqual(subject, "develop-qzapp: /home under 10% free (31 accounts)")
        self.assertTrue(all(f"acct{i:02d}" in context for i in range(31)))
        _, again, _ = disk_alarm.alarm(rows, ledger, "h/user", False, lambda g, d, t: seen.append((g, d)))
        self.assertEqual((len(seen), again), (1, []))      # the same episode is not said again

    def test_two_filesystems_on_one_host_are_two_messages_and_hosts_are_apart(self) -> None:
        rows = [row("a", True, fs="8:1"), row("b", True, fs="8:2"), row("c", True, fs="8:1"), row("d", True, host="g", fs="8:1")]
        seen: list = []
        ledger, _, _ = disk_alarm.alarm(rows, {}, "h/user", False, lambda g, d, t: seen.append((g, d["accounts"])))
        self.assertEqual(seen, [("g|8:1", ["d"]), ("h|8:1", ["a", "c"]), ("h|8:2", ["b"])])
        self.assertEqual(sorted(ledger), ["g|8:1", "h|8:1", "h|8:2"])

    def test_a_group_that_recovers_and_refills_is_a_new_episode(self) -> None:
        sent: list = []
        send = lambda g, d, t: sent.append(g)  # noqa: E731
        ledger, _, _ = disk_alarm.alarm([row("a", True, fs="8:1")], {}, "h/user", False, send)
        ledger, _, _ = disk_alarm.alarm([row("a", False, fs="8:1"), row("b", False, fs="8:1")], ledger, "h/user", False, send)
        self.assertEqual(ledger, {})
        self.assertEqual(disk_alarm.alarm([row("a", False, fs="8:1"), row("b", True, fs="8:1")], ledger, "h/user", False, send)[1:], (["h: disk under 10% free, 1 account (b) -> h/user"], []))
        self.assertEqual(sent, ["h|8:1", "h|8:1"])
        # a group where one account is still low has not recovered
        ledger2, _, _ = disk_alarm.alarm([row("a", False, fs="8:1"), row("b", True, fs="8:1")], {"h|8:1": "low"}, "h/user", False, send)
        self.assertEqual((ledger2, len(sent)), ({"h|8:1": "low"}, 2))

    def test_a_row_without_a_filesystem_groups_by_host_alone(self) -> None:
        seen: list = []
        rows = [row("a", True), row("b", True), row("c", True, fs="8:1"), row("d", True, fs="not-a-dev")]
        disk_alarm.alarm(rows, {}, "h/user", False, lambda g, d, t: seen.append((g, d["accounts"])))
        self.assertEqual(seen, [("h|", ["a", "b", "d"]), ("h|8:1", ["c"])])      # a malformed disk_fs is no filesystem

    def test_a_ledger_from_before_the_filesystem_key_is_read_and_holds_its_episode(self) -> None:
        sent: list = []
        send = lambda g, d, t: sent.append(g)  # noqa: E731
        rows = [row("a", True, fs="8:1"), row("b", True, fs="8:1"), row("c", False, fs="8:1"), row("e", None)]
        ledger, said, failed = disk_alarm.alarm(rows, {"a": "low", "c": "low", "e": "low", "gone": "low"}, "h/user", False, send)
        self.assertEqual((sent, said, failed), ([], [], []))      # a was told once: no second message for the same fill
        self.assertEqual(ledger, {"a": "low", "h|8:1": "low", "e": "low", "gone": "low"})      # a stays beside the group's entry, c dropped (not low), unknown and absent kept
        # positive control: with no old entry for a low account the group is sent
        disk_alarm.alarm(rows, {}, "h/user", False, send)
        self.assertEqual(sent, ["h|8:1"])

    def test_a_filesystem_that_appears_mid_episode_does_not_send_the_held_fill_again(self) -> None:
        sent: list = []
        send = lambda g, d, t: sent.append(g)  # noqa: E731
        old = {"a": "low", "b": "low"}      # the ledger of the code before disk_fs
        ledger, _, _ = disk_alarm.alarm([row("a", True), row("b", True)], old, "h/user", False, send)      # control agents not yet restarted
        ledger, _, _ = disk_alarm.alarm([row("a", True, fs="8:1"), row("b", True, fs="8:1")], ledger, "h/user", False, send)
        self.assertEqual(sent, [])
        self.assertNotIn("h|", ledger)      # the host-only entry no row names any more would hold back a real new fill
        # positive control: it is the account entries that hold it. From an empty ledger nothing says the host-only group and the
        # filesystem are one, and the fill is told once under each key (the brief's rule for a mixed fleet).
        sent.clear()
        ledger, _, _ = disk_alarm.alarm([row("a", True), row("b", True)], {}, "h/user", False, send)
        disk_alarm.alarm([row("a", True, fs="8:1"), row("b", True, fs="8:1")], ledger, "h/user", False, send)
        self.assertEqual(sent, ["h|", "h|8:1"])

    def test_a_host_only_episode_is_not_dropped_while_its_account_says_nothing(self) -> None:
        sent: list = []
        send = lambda g, d, t: sent.append(g)  # noqa: E731
        ledger, _, _ = disk_alarm.alarm([row("a", True), row("b", True, fs="8:1")], {}, "h/user", False, send)
        self.assertEqual(sent, ["h|", "h|8:1"])
        ledger, _, _ = disk_alarm.alarm([row("a", None), row("b", True, fs="8:1")], ledger, "h/user", False, send)
        self.assertIn("h|", ledger)      # a is unknown: not recovered
        disk_alarm.alarm([row("a", True), row("b", True, fs="8:1")], ledger, "h/user", False, send)
        self.assertEqual(len(sent), 2)      # the same fill is not told again
        # positive control: when every row of the host speaks and none names the host-only group, its entry goes
        ledger, _, _ = disk_alarm.alarm([row("a", True, fs="8:1"), row("b", True, fs="8:1")], {"h|": "low"}, "h/user", False, send)
        self.assertNotIn("h|", ledger)

    def test_an_old_account_entry_does_not_hold_the_fill_after_its_group_recovered(self) -> None:
        sent: list = []
        send = lambda g, d, t: sent.append(g)  # noqa: E731
        ledger, _, _ = disk_alarm.alarm([row("a", True, fs="8:1"), row("b", True, fs="8:1")], {"a": "low"}, "h/user", False, send)
        ledger, _, _ = disk_alarm.alarm([row("a", None), row("b", False, fs="8:1")], ledger, "h/user", False, send)      # a says nothing
        self.assertEqual(ledger, {})
        disk_alarm.alarm([row("a", True, fs="8:1"), row("b", True, fs="8:1")], ledger, "h/user", False, send)
        self.assertEqual(sent, ["h|8:1"])      # the refill is a new episode
        # positive control: while the group stays low, the old entry of an account that says nothing is kept
        ledger, _, _ = disk_alarm.alarm([row("a", None), row("b", True, fs="8:1")], {"a": "low", "h|8:1": "low"}, "h/user", False, send)
        self.assertEqual((len(sent), ledger.get("a")), (1, "low"))

    def test_a_pending_file_kept_under_an_account_by_the_old_code_is_removed(self) -> None:
        from control import deaf_alarm
        with tempfile.TemporaryDirectory() as d:
            kept = deaf_alarm.pending_path(d, "a", "low")
            for episode_rows, ledger in (([row("a", False, fs="8:1")], {}), ([row("a", True, fs="8:1")], {"a": "low"}),
                                         ([row("a", True, fs="8:1")], {})):      # recovered; held by its old entry; told now
                with open(kept, "w") as fh:
                    fh.write("kept")
                disk_alarm.alarm(episode_rows, ledger, "h/user", False, lambda g, dd, t: None, pending_dir=d)
                self.assertFalse(os.path.exists(kept), episode_rows)
            with open(kept, "w") as fh:
                fh.write("kept")
            disk_alarm.alarm([row("a", False, fs="8:1")], {}, "h/user", True, pending_dir=d)      # a dry run removes nothing
            self.assertTrue(os.path.exists(kept))

    def test_a_dry_run_prints_one_line_per_filesystem_and_changes_nothing(self) -> None:
        rows = [row("a", True, fs="8:1"), row("b", True, fs="8:1"), row("c", True, fs="8:2")]
        ledger, said, _ = disk_alarm.alarm(rows, {"x": "low"}, "h/user", True)
        self.assertEqual((len(said), ledger), (2, {"x": "low"}))
        self.assertIn("2 accounts (a, b)", said[0])

    def test_rows_are_read_with_the_state_verb(self) -> None:
        from control import deaf_alarm
        argvs: list = []

        def run(argv, **kw):
            argvs.append(argv)
            return subprocess.CompletedProcess(argv, 0, json.dumps(row("a", True)) + "\n", "")
        self.assertEqual(len(deaf_alarm.read_rows(run, op="state")), 1)
        self.assertEqual(argvs[0], ["fabric-ctl", "all", "state", "--json"])


if __name__ == "__main__":
    unittest.main()
