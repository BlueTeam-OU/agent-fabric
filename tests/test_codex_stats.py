#!/usr/bin/env python3
"""The tokens op's `codex` path (tools/fabric/control/ops/codex_stats.py, j1606c): Codex tokens per ChatGPT account,
UTC day and model, from the ledger's Codex rows and a Codex-bound login's session logs. Fixtures only: the session
log's shapes are the CLI's as documented, not read from a live one (the module header says so)."""
from __future__ import annotations

import base64
import json
import os
import signal
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import ops  # noqa: E402
import ledger  # noqa: E402

DAY = 86400000
NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc).timestamp() * 1000
ACCT_A, ACCT_B = "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d", "1a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
FA, FB = ledger.account_fingerprint(ACCT_A), ledger.account_fingerprint(ACCT_B)


def iso(ms: float) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def row(at: float, account: object = "absent", model: str = "gpt-5.2-codex", **counts: object) -> dict:
    base = {"schema_version": 1, "engine": "codex", "purpose": "second-engine-review", "status": "completed",
            "completed_at": iso(at), "input": 100, "cache_write": None, "cache_read": 40, "output": 10, "model": model}
    base.update(counts)
    if account != "absent":
        base["account"] = account
    return base


def jwt(exp: int) -> str:
    def b(d: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    return f"{b({'alg': 'none'})}.{b({'exp': exp})}.sig"


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.mkdtemp(prefix="codex-stats-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.home = os.path.join(self.dir, "home")
        self.state = os.path.join(self.dir, "state")
        os.makedirs(self.home)
        os.makedirs(self.state)

    def ledger(self, *rows: dict) -> None:
        with open(os.path.join(self.state, "ledger.jsonl"), "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))

    def tokens(self) -> dict:
        return ops.tokens(self.home, days=7, now=NOW, state=self.state)["codex"]


class Fingerprint(unittest.TestCase):
    def test_case_and_whitespace_do_not_make_a_second_account(self) -> None:
        self.assertEqual(ledger.account_fingerprint(" " + ACCT_A.upper() + "\n"), FA)
        self.assertNotEqual(FA, FB)
        self.assertRegex(FA, r"[0-9a-f]{12}")


class LedgerRows(Base):
    def test_two_accounts_and_an_old_row_sum_per_account_and_day(self) -> None:
        d1, d2 = NOW - DAY, NOW - 2 * DAY
        self.ledger(row(d1, FA), row(d1 + 1000, FA, input=1, cache_read=0, output=1), row(d2, FB, input=7, cache_read=0, output=3),
                    row(d1, None), row(d1, model="gpt-other"))   # an explicit null and an absent account: both an old row
        c = self.tokens()
        self.assertEqual(list(c["accounts"]), [FA, FB, "unknown"] if FA < FB else [FB, FA, "unknown"], "unknown sorts last")
        a = c["accounts"][FA]
        day = iso(d1)[:10]
        self.assertEqual(a["days"][day]["gpt-5.2-codex"], {"requests": 2, "input": 101, "cache_write": 0, "cache_read": 40, "output": 11, "unknown": 0})
        self.assertEqual(c["accounts"][FB]["days"][iso(d2)[:10]]["gpt-5.2-codex"]["input"], 7)
        u = c["accounts"]["unknown"]
        self.assertEqual((u["total"]["requests"], u["sources"], sorted(u["days"][day])), (2, {"ledger": 2, "sessions": 0}, ["gpt-5.2-codex", "gpt-other"]))
        self.assertEqual(c["total"]["requests"], 5)
        self.assertNotIn(ACCT_A, json.dumps(c), "the account id is nowhere in the answer")

    def test_unknown_counts_are_not_zero_and_the_window_holds(self) -> None:
        self.ledger(row(NOW - DAY, FA, input=None), row(NOW - DAY, FA, output=None), row(NOW - 30 * DAY, FA), row(NOW + DAY, FA),
                    {**row(NOW - DAY, FA), "engine": "claude"}, row(NOW - DAY, "not-a-fingerprint"))
        c = self.tokens()
        a = c["accounts"][FA]
        self.assertEqual((a["total"]["requests"], a["unknown"], a["total"]["input"], a["total"]["output"]), (2, 2, 0, 0),
                         "a run that reported no input or output is a request of unknown cost, added to no sum")
        self.assertEqual(a["days"][iso(NOW - DAY)[:10]]["gpt-5.2-codex"]["unknown"], 2, "the day's cell says it too, not only the account")
        self.assertEqual(c["accounts"]["unknown"]["total"]["requests"], 1, "a malformed account reads unknown, never a made-up one")

    def test_no_codex_rows_is_no_records_and_unreadable_ledger_costs_nothing(self) -> None:
        self.assertEqual(self.tokens(), {"status": "no-records", "days": 7})
        os.makedirs(os.path.join(self.state, "ledger.jsonl"))
        r = ops.tokens(self.home, days=7, now=NOW, state=self.state)
        self.assertEqual((r["ledger"]["status"], r["codex"]["status"]), ("unreadable", "no-records"))


class SessionLogs(Base):
    def log(self, name: str, *events: dict, at: float = NOW - DAY) -> str:
        d = os.path.join(self.home, ".codex", "sessions", *iso(at)[:10].split("-"))
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, name)
        with open(path, "w") as f:
            f.write("".join(json.dumps(e) + "\n" for e in events))
        return path

    def signin(self, account: str, written: float = NOW - 2 * DAY) -> None:
        os.makedirs(os.path.join(self.home, ".codex"), exist_ok=True)
        p = os.path.join(self.home, ".codex", "auth.json")
        with open(os.open(p, os.O_WRONLY | os.O_CREAT, 0o600), "w") as f:
            json.dump({"auth_mode": "chatgpt", "tokens": {"access_token": jwt(int(NOW / 1000) + 3600), "account_id": account,
                                                           "refresh_token": "r"}}, f)
        os.utime(p, (written / 1000, written / 1000))

    @staticmethod
    def tc(at: float, total: int, last: dict | None, limits: dict | None = None) -> dict:
        info = None if last is None else {"total_token_usage": {"total_tokens": total}, "last_token_usage": last}
        return {"timestamp": iso(at), "type": "event_msg", "payload": {"type": "token_count", "info": info, "rate_limits": limits}}

    def test_requests_models_and_the_account_of_the_sign_in(self) -> None:
        self.signin(ACCT_A)
        t = NOW - DAY
        use = {"input_tokens": 1000, "cached_input_tokens": 600, "output_tokens": 50, "reasoning_output_tokens": 30, "total_tokens": 1050}
        self.log("rollout-1.jsonl",
                 {"timestamp": iso(t), "type": "turn_context", "payload": {"model": "gpt-5.2-codex"}},
                 self.tc(t, 1050, use), self.tc(t + 1000, 1050, use),   # the same total again: a rate-limit refresh, not a request
                 self.tc(t + 2000, 1200, {"input_tokens": 100, "cached_input_tokens": 0, "output_tokens": 50}),
                 self.tc(t + 3000, 1200, None),
                 self.tc(NOW - 20 * DAY, 9, {"input_tokens": 1, "cached_input_tokens": 0, "output_tokens": 1}))
        c = self.tokens()
        cell = c["accounts"][FA]["days"][iso(t)[:10]]["gpt-5.2-codex"]
        self.assertEqual(cell, {"requests": 2, "input": 500, "cache_write": 0, "cache_read": 600, "output": 100, "unknown": 0},
                         "input is what is left of Codex's input after its cached tokens")
        self.assertEqual(c["accounts"][FA]["sources"], {"ledger": 0, "sessions": 2})
        self.assertEqual(list(c["accounts"]), [FA], "the event 20 days back is outside the window: no unknown account appears for it")

    def test_events_before_the_sign_in_file_was_written_read_unknown(self) -> None:
        self.signin(ACCT_B, written=NOW - DAY + 5000)   # the account changed after the first event, before the second
        use = {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}
        early = {"primary": {"used_percent": 3, "window_minutes": 300, "resets_at": int(NOW / 1000) + 600}}
        self.log("rollout-1.jsonl", self.tc(NOW - DAY, 5, use, early), self.tc(NOW - DAY + 9000, 9, use))
        c = self.tokens()
        self.assertEqual(list(ops.tokens(self.home, days=7, now=NOW, state=self.state)["codex"]["usage"]), ["unknown"],
                         "the newest limits event predates the sign-in file: its windows are no account's")
        self.assertEqual((c["accounts"][FB]["total"]["requests"], c["accounts"]["unknown"]["total"]["requests"]), (1, 1),
                         "only what the sign-in can have seen is its account's")

    def test_malformed_events_are_skipped_and_counted_and_the_total_says_unknown(self) -> None:
        t = NOW - DAY
        use = {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}
        bad = {"timestamp": iso(t), "type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {"total_tokens": "x"}, "last_token_usage": use}}}
        self.log("rollout-1.jsonl", self.tc(t, 5, use), bad, {"timestamp": iso(t), "type": "event_msg", "payload": "token_count"},
                 self.tc(t + 1000, 6, {"input_tokens": "x", "cached_input_tokens": 0, "output_tokens": 1}))
        c = self.tokens()
        self.assertEqual((c["skipped"], c["total"]["requests"], c["total"]["unknown"]), (2, 2, 1))

    def test_a_first_malformed_token_count_is_counted_and_no_records_says_skipped(self) -> None:
        bad = {"timestamp": iso(NOW - DAY), "type": "event_msg", "payload": {"type": "token_count", "info": {}}}
        self.log("rollout-1.jsonl", bad)
        c = self.tokens()
        self.assertEqual((c["status"], c["skipped"]), ("no-records", 1))

    @staticmethod
    def moved(at: float, total: int, last: dict | None) -> dict:
        """A token_count whose total is `total` and whose own counts are `last` (None: null, which tc() reads as no info)."""
        return {"timestamp": iso(at), "type": "event_msg",
                "payload": {"type": "token_count", "info": {"total_token_usage": {"total_tokens": total}, "last_token_usage": last}}}

    def test_a_total_that_moved_without_its_own_counts_is_a_request_of_unknown_cost(self) -> None:
        use = {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}
        self.log("rollout-1.jsonl", self.tc(NOW - DAY, 11, use), self.moved(NOW - DAY + 1000, 22, None), self.moved(NOW - DAY + 2000, 22, None))
        c = self.tokens()
        self.assertEqual((c["total"]["requests"], c["total"]["unknown"], c["total"]["input"], c["skipped"]), (2, 1, 10, 0),
                         "the second event moved the total, the third repeated it")

    def test_a_reset_time_no_calendar_holds_is_unknown_and_never_raises(self) -> None:
        self.signin(ACCT_A)
        for reset in (10 ** 17, 1e308, -10 ** 18):
            limits = {"primary": {"used_percent": 10, "window_minutes": 300, "resets_at": reset}}
            self.log("rollout-1.jsonl", self.tc(NOW - 3600000, 5, {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}, limits))
            c = ops.tokens(self.home, days=7, now=NOW, state=self.state)["codex"]
            self.assertEqual(c["usage"][FA]["status"], "ok", reset)
            self.assertEqual(c["usage"][FA]["five_hour"]["resets_at"], None, reset)
            self.assertEqual(c["total"]["requests"], 1, "the counts survive the window")

    def test_a_sessions_directory_that_cannot_be_listed_is_counted_not_read_as_no_codex(self) -> None:
        root = os.path.join(self.home, ".codex", "sessions")
        os.makedirs(os.path.dirname(root), exist_ok=True)
        with open(root, "w") as f:   # a file where the directory belongs: it exists and cannot be listed
            f.write("x")
        c = self.tokens()
        self.assertEqual((c["status"], c["skipped"]), ("no-records", 1))

    def test_a_future_dated_limits_event_never_wins_the_windows(self) -> None:
        self.signin(ACCT_A)
        use = {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}
        real = {"primary": {"used_percent": 5, "window_minutes": 300, "resets_at": int(NOW / 1000) + 600}}
        future = {"primary": {"used_percent": 99, "window_minutes": 300, "resets_at": int(NOW / 1000) + 600}}
        self.log("rollout-1.jsonl", self.tc(NOW - 3600000, 5, use, real), self.tc(NOW + 10 * DAY, 9, use, future))
        u = ops.tokens(self.home, days=7, now=NOW, state=self.state)["codex"]["usage"][FA]
        self.assertEqual(u["five_hour"]["utilization"], 5)

    def test_a_codex_ledger_row_with_a_bad_count_is_said_skipped_not_no_records(self) -> None:
        bad = row(NOW - DAY, account=FA, input="x")
        with open(os.path.join(self.state, "ledger.jsonl"), "w") as f:
            f.write(json.dumps(bad) + "\n")
        c = self.tokens()
        self.assertEqual((c["status"], c.get("skipped")), ("no-records", 1))

    def test_an_archived_session_still_counts_and_an_unlistable_day_is_said(self) -> None:
        self.signin(ACCT_A)
        use = {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}
        archived = os.path.join(self.home, ".codex", "archived_sessions")
        os.makedirs(archived)
        with open(os.path.join(archived, "rollout-old.jsonl"), "w") as f:
            f.write(json.dumps(self.tc(NOW - DAY, 5, use)) + "\n")
        self.assertEqual(self.tokens()["total"]["requests"], 1, "the archive is read")
        day = os.path.join(self.home, ".codex", "sessions", "2026", "12", "21")
        os.makedirs(day)
        os.chmod(day, 0)
        try:
            if os.access(day, os.R_OK):   # root reads it anyway: nothing to prove
                return
            self.assertEqual(self.tokens()["skipped"], 1, "a day that cannot be listed is not an empty day")
        finally:
            os.chmod(day, 0o700)

    def test_an_undated_codex_ledger_row_is_said_skipped_not_no_records(self) -> None:
        undated = row(NOW - DAY, account=FA)
        undated["completed_at"] = "garbage"
        with open(os.path.join(self.state, "ledger.jsonl"), "w") as f:
            f.write(json.dumps(undated) + "\n")
        c = self.tokens()
        self.assertEqual((c["status"], c.get("skipped")), ("no-records", 1))

    def test_a_fifo_named_like_a_rollout_is_skipped_and_never_waited_for(self) -> None:
        self.signin(ACCT_A)
        day = os.path.join(self.home, ".codex", "sessions", "2026", "12", "21")
        os.makedirs(day)
        os.mkfifo(os.path.join(day, "rollout-blocked.jsonl"))
        use = {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}
        with open(os.path.join(day, "rollout-ok.jsonl"), "w") as f:
            f.write(json.dumps(self.tc(NOW - DAY, 5, use)) + "\n")
        signal.alarm(20)   # a regression blocks in open(): the alarm ends the test instead of the suite
        try:
            c = self.tokens()
        finally:
            signal.alarm(0)
        self.assertEqual((c["total"]["requests"], c["skipped"]), (1, 1))

    def test_a_codex_directory_that_cannot_be_searched_is_said_not_read_as_no_codex(self) -> None:
        use = {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}
        self.log("rollout-1.jsonl", self.tc(NOW - DAY, 5, use))
        codex = os.path.join(self.home, ".codex")
        os.chmod(codex, 0)
        try:
            if os.access(codex, os.R_OK):
                return   # root searches it anyway: nothing to prove
            self.assertEqual(self.tokens()["skipped"], 2, "sessions and archived_sessions, both behind it")
        finally:
            os.chmod(codex, 0o700)

    def test_windows_are_told_by_length_whichever_name_carries_them(self) -> None:
        self.signin(ACCT_A)
        t = NOW - 3600000
        limits = {"primary": {"used_percent": 70, "window_minutes": 10080, "resets_at": int(NOW / 1000) + 600},
                  "secondary": {"used_percent": 5, "window_minutes": 300, "resets_at": int(NOW / 1000) + 600}}
        self.log("rollout-1.jsonl", self.tc(t, 5, {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}, limits))
        u = ops.tokens(self.home, days=7, now=NOW, state=self.state)["codex"]["usage"][FA]
        self.assertEqual((u["five_hour"]["utilization"], u["seven_day"]["utilization"]), (5, 70))

    def test_no_sign_in_reads_unknown_and_a_bad_event_is_unknown_not_zero(self) -> None:
        t = NOW - DAY
        self.log("rollout-1.jsonl", self.tc(t, 5, {"input_tokens": 3, "cached_input_tokens": 9, "output_tokens": 1}),
                 self.tc(t, 6, {"input_tokens": "x", "cached_input_tokens": 0, "output_tokens": 1}))
        a = self.tokens()["accounts"]["unknown"]
        self.assertEqual((a["total"]["requests"], a["unknown"], a["total"]["input"]), (2, 2, 0),
                         "cached over input, or a non-count: a request of unknown cost")

    def test_ledger_and_session_rows_of_one_account_add_up(self) -> None:
        self.signin(ACCT_A)
        self.ledger(row(NOW - DAY, FA))
        self.log("rollout-1.jsonl", self.tc(NOW - DAY, 9, {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}))
        a = self.tokens()["accounts"][FA]
        self.assertEqual((a["total"]["requests"], a["sources"]), (2, {"ledger": 1, "sessions": 1}))

    def test_usage_windows_by_length_and_a_reset_window_is_unknown(self) -> None:
        self.signin(ACCT_A)
        t = NOW - 3600000
        limits = {"primary": {"used_percent": 12.5, "window_minutes": 300, "resets_at": int(NOW / 1000) + 600},
                  "secondary": {"used_percent": 80, "window_minutes": 10080, "resets_at": int(NOW / 1000) - 600}}
        self.log("rollout-1.jsonl", self.tc(t, 5, {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}, limits))
        u = ops.tokens(self.home, days=7, now=NOW, state=self.state)["codex"]["usage"][FA]
        self.assertEqual((u["status"], u["as_of"], u["five_hour"]["utilization"], u["seven_day"]["utilization"]),
                         ("ok", iso(t)[:-1] + ".000Z", 12.5, None),
                         "the window that has reset since the event says nothing of the one running: unknown, not 80")
        self.assertEqual(u["seven_day"]["minutes"], 10080)

    def test_no_sessions_dir_is_nothing_and_a_login_without_limits_says_so(self) -> None:
        self.assertNotIn("usage", self.tokens())
        self.log("rollout-1.jsonl", self.tc(NOW - DAY, 5, {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1}))
        self.assertEqual(self.tokens()["usage"], {"unknown": {"status": "no-limits"}})


if __name__ == "__main__":
    unittest.main()
