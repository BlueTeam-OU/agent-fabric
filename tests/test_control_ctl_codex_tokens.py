#!/usr/bin/env python3
"""`fabric-ctl <login|all> tokens --by account`, the Codex provider's rows (j1606c part 2; the op's `codex` section is
ops/codex_stats.py, merged in #923).

The table is built from replies, so every case feeds ctl.rows/ctl.table the section as the op writes it. Each case fails
when its guard is removed: the sum per account over logins, `unknown` for a count that is not a number (never 0 and never
a smaller total), the account the op could not name sorted last, the older agentd that sent no section counted in M and not
in N, the newest usage window of an account winning, a window without a figure reading `-`, the skipped count said, hostile
reply text escaped, and a fleet without Codex records printing the table it always printed."""
from __future__ import annotations

import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
from control import ctl  # noqa: E402
from test_control_ctl import placed, reply  # noqa: E402

A, B = "44c8062e781e", "0123456789ab"


def counts(requests, i, cw, cr, o):
    return {"requests": requests, "input": i, "cache_write": cw, "cache_read": cr, "output": o}


def acct(total, unknown=0):
    return {"days": {}, "total": total, "unknown": unknown, "sources": {"ledger": 0, "sessions": 0}}


def section(accounts, usage=None, skipped=0):
    return {"status": "ok", "days": 7, "accounts": accounts, "total": counts(0, 0, 0, 0, 0), "skipped": skipped,
            **({"usage": usage} if usage is not None else {})}


def window(used, resets="2026-12-24T15:00:00.000Z", minutes=300):
    return {"minutes": minutes, "utilization": used, "resets_at": resets}


def usage(five=None, seven=None, as_of="2026-12-24T10:00:00.000Z"):
    return {"status": "ok", "as_of": as_of, "five_hour": five, "seven_day": seven}


def tokens(codex=None):
    t = {"status": "no-records", "days": 7}
    return t if codex is None else {**t, "codex": codex}


def replies(*per_login):
    logins = [f"l{i}" for i in range(len(per_login))]
    rs = ctl.rows(placed(*logins), [reply(login, "tokens", {"identity": {}, "tokens": t}) for login, t in zip(logins, per_login)])
    ctl.mark_unknown_tokens(rs)
    return rs


def table(*per_login, by="account"):
    return ctl.table("tokens", replies(*per_login), by)


class CodexRows(unittest.TestCase):
    def test_accounts_sum_over_logins_and_the_one_the_op_could_not_name_sorts_last(self):
        t = table(tokens(section({"unknown": acct(counts(4, 40, 0, 0, 4), 1), "zzz": acct(counts(1, 1, 0, 0, 1)), A: acct(counts(3, 100, 0, 900, 50))})),
                  tokens(section({A: acct(counts(2, 100, 0, 100, 50)), B: acct(counts(1, 10, 0, 0, 5))})))
        rows = [r for r in t.splitlines() if r.startswith((A, B, "unknown", "zzz"))]
        self.assertEqual([r.split()[0] for r in rows], [B, A, "zzz", "unknown"], "the old row's account is last, whatever its letters")
        self.assertRegex(rows[1], rf"^{A}\s+l0,l1\s+5\s+200\s+0\s+1k\s+100\s+83%\s+0$", "sums of both logins; hit = cache read over all prompt tokens")
        self.assertRegex(rows[3], r"^unknown\s+l0\s+4\s+40\s+0\s+0\s+4\s+0%\s+1$", "a request of unreported cost is counted apart")
        self.assertIn("codex: 2 of 2 answered", t)

    def test_a_count_that_is_not_a_number_reads_unknown_and_is_not_summed_into_a_smaller_total(self):
        for bad in ("7", None, True, -1, 1.5):
            with self.subTest(bad=bad):
                t = table(tokens(section({A: acct(counts(3, 100, 0, 0, 50))})), tokens(section({A: acct(counts(2, bad, 0, 0, 50))})))
                row = next(r for r in t.splitlines() if r.startswith(A))
                self.assertRegex(row, rf"^{A}\s+l0,l1\s+5\s+unknown\s+0\s+0\s+100\s+-\s+0$")

    def test_a_login_with_no_section_is_in_m_and_not_in_n(self):
        t = table(tokens(section({A: acct(counts(1, 1, 0, 0, 1))})), tokens(), {"status": "failed", "error": "x"})
        self.assertIn("codex: 1 of 3 answered", t)
        failed = table(tokens({"status": "failed", "accounts": {A: acct(counts(9, 9, 0, 0, 9))}}))
        self.assertNotIn(A, failed, "a section that did not say ok has no rows, whatever it carries")
        self.assertEqual(replies({"status": "ok", "days": 7})[0]["tokens"]["codex"], "unknown", "an agentd without the field reads unknown in --json")

    def test_a_request_with_no_prompt_tokens_has_no_hit_rate_and_no_division(self):
        t = table(tokens(section({A: acct(counts(1, 0, 0, 0, 5))})))
        self.assertRegex(next(r for r in t.splitlines() if r.startswith(A)), r"\s-\s+0$")

    def test_a_fleet_whose_every_login_answered_no_records_prints_the_table_it_always_printed(self):
        quiet = table(tokens({"status": "no-records", "days": 7}), tokens({"status": "no-records", "days": 7}))
        self.assertEqual(quiet, table(tokens(), tokens()).replace("\ncodex: 0 of 2 answered", ""), "an answered nothing adds no row and no footer")
        self.assertNotIn("codex", quiet)

    def test_no_row_anywhere_still_says_a_section_that_failed_or_was_never_sent(self):
        for t in ({"status": "failed", "error": "x"}, None):
            with self.subTest(section=t):
                out = table(tokens(), tokens(t))
                self.assertEqual(out.rstrip().splitlines()[-1], "codex: 0 of 2 answered", out)
        self.assertIn("codex: 1 of 2 answered", table(tokens({"status": "no-records", "days": 7}), tokens({"status": "failed", "error": "x"})))

    def test_an_older_agentd_with_no_claude_records_reads_unknown_in_json(self):
        self.assertEqual(replies({"status": "no-records", "days": 7})[0]["tokens"]["codex"], "unknown")
        self.assertNotIn("days_series", replies({"status": "no-records", "days": 7})[0]["tokens"], "the other new fields stay absent from a no-records reply")

    def test_a_no_records_section_with_skipped_files_or_an_unreadable_reading_is_said(self):
        sec = {"status": "no-records", "days": 7, "skipped": 4, "usage": {"unknown": {"status": "unreadable", "error": "OSError"}}}
        out = table(tokens(sec), tokens(sec))
        self.assertIn("codex usage unknown (l0): unreadable", out)
        self.assertIn("codex usage unknown (l1): unreadable", out, "each login's failure is its own line")
        reading_only = table(tokens({"status": "no-records", "days": 7, "usage": {"unknown": {"status": "unreadable"}}}))
        self.assertIn("codex usage unknown (l0): unreadable", reading_only, "the reading alone, with no skipped file, is said")
        self.assertNotIn("codex", table(tokens({"status": "no-records", "days": 7, "usage": {"unknown": {"status": "no-limits"}}})), "a known nothing is silent")
        self.assertIn("8 log lines or files skipped", out)
        skipped_only = table(tokens({"status": "no-records", "days": 7, "skipped": 2}))
        self.assertIn("2 log lines or files skipped", skipped_only)
        self.assertNotIn("codex", table(tokens({"status": "no-records", "days": 7, "skipped": 0})), "positive control: a known nothing stays silent")

    def test_a_utilization_that_is_not_a_number_reads_unknown(self):
        for bad, shown in ((True, "unknown"), ("abc", "unknown"), (float("nan"), "unknown"), (42, "42%"), (None, "-")):
            with self.subTest(bad=bad):
                t = table(tokens(section({A: acct(counts(1, 1, 0, 0, 1))}, {A: usage(window(bad), None)})))
                self.assertRegex(next(r for r in t.splitlines() if "5h" in r), rf"5h\s+{shown}\s+resets")

    def test_the_claude_side_lines_of_silent_logins_stay_above_the_codex_block(self):
        rows = table(tokens(section({A: acct(counts(1, 1, 0, 0, 1))}))).splitlines()
        self.assertLess(next(i for i, r in enumerate(rows) if "tokens no-records" in r), next(i for i, r in enumerate(rows) if r.startswith("codex account")))

    def test_a_hostile_resets_at_never_reaches_the_terminal_raw(self):
        evil = "2026\x1b[2J\x1b]0;pwn\x07"
        t = table(tokens(section({A: acct(counts(1, 1, 0, 0, 1))}, {A: usage(window(1, evil), window(1, evil))})))
        self.assertNotIn("\x1b", t)
        self.assertNotIn("\x07", t)

    def test_usage_windows_come_from_the_newest_reading_and_a_window_with_no_figure_reads_a_dash(self):
        u_old = usage(window(90), window(10, minutes=10080), as_of="2026-12-24T09:00:00.000Z")
        u_new = usage(window(None), window(42, "2026-12-30T00:00:00.000Z", 10080), as_of="2026-12-24T10:30:00.000Z")
        t = table(tokens(section({A: acct(counts(1, 1, 0, 0, 1))}, {A: u_old})), tokens(section({A: acct(counts(1, 1, 0, 0, 1))}, {A: u_new})))
        line = next(r for r in t.splitlines() if "5h" in r)
        self.assertRegex(line, r"5h\s+-\s+resets 2026-12-24T15:00\s+7d\s+42%\s+resets 2026-12-30T00:00\s+as of 2026-12-24T10:30")
        self.assertNotIn("90%", t)

    def test_a_reading_without_figures_says_why_and_an_account_with_none_says_unknown(self):
        t = table(tokens(section({A: acct(counts(1, 1, 0, 0, 1))}, {A: {"status": "no-limits"}})), tokens(section({B: acct(counts(1, 1, 0, 0, 1))})))
        rows = t.splitlines()
        self.assertRegex(rows[next(i for i, r in enumerate(rows) if r.startswith(B)) + 1], r"^\s+usage windows: unknown$")
        self.assertRegex(rows[next(i for i, r in enumerate(rows) if r.startswith(A)) + 1], r"^\s+usage windows: no-limits$")

    def test_skipped_is_said_and_a_skipped_that_is_not_a_number_is_unknown(self):
        ok = section({A: acct(counts(1, 1, 0, 0, 1))}, skipped=3)
        self.assertIn("3 log lines or files skipped", table(tokens(ok)))
        self.assertIn("skipped: unknown", table(tokens(dict(ok, skipped="x"))))

    def test_reply_text_never_reaches_the_terminal_raw(self):
        t = table(tokens(section({"a\x1b[31mb": acct(counts(1, 1, 0, 0, 1))})), tokens(section({A: "x"})), tokens(section("x")))
        self.assertNotIn("\x1b", t)
        self.assertIn("codex: 3 of 3 answered", t)


if __name__ == "__main__":
    unittest.main()
