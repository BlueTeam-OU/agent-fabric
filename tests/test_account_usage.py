#!/usr/bin/env python3
"""fabric-accounts usage (control/account_usage.py): one row per Claude account, its logins joined by setup-token
fingerprint, weekly used/left/reset. Fixtures: an unused account, a login on no known account, an unreadable
account, two logins on one account. No full token or fingerprint ever reaches the output."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import sys
import unittest
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import account_usage as U  # noqa: E402
from control import accounts as A  # noqa: E402

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc).timestamp() * 1000
TOK = {"claude-a": "sk-ant-oat01-AAAAAAAAAAAAAAAAAAAAAAAA", "claude-b": "sk-ant-oat01-BBBBBBBBBBBBBBBBBBBBBBBB",
       "claude-c": "sk-ant-oat01-CCCCCCCCCCCCCCCCCCCCCCCC", "claude-d": "sk-ant-oat01-DDDDDDDDDDDDDDDDDDDDDDDD"}


def fp(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()[:12]


def status(login: str, token: str | None, ok: bool = True, email: str | None = None) -> dict:
    if not ok:
        return {"account": login, "host": "h", "status": "no answer"}
    return {"account": login, "host": "h", "status": "ok", "email": email or (f"setup-token {fp(token)}" if token else None)}


def probe(token: str) -> dict:
    if token == TOK["claude-c"]:
        return {"status": "read-failed", "http": 401}
    if token == TOK["claude-d"]:
        return {"status": "ok", "five_hour": {"utilization": 3}, "seven_day": None}
    used = {TOK["claude-a"]: 62.5, TOK["claude-b"]: 0}[token]
    return {"status": "ok", "seven_day": {"utilization": used, "resets_at": "2026-12-14T16:00:00.000Z"}}


ROWS = [status("a-one", TOK["claude-a"]), status("a-two", TOK["claude-a"]),
        status("stray", "sk-ant-oat01-UNKNOWNUNKNOWNUNKNOWN"), status("silent", None, ok=False),
        status("owner-signin", None, email="x@example.org")]


def run(argv, held=None, rows=ROWS, probe_fn=probe):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out):
        code = U.main(argv, tokens=lambda: TOK if held is None else held, probe=probe_fn, ctl=lambda a: rows if a == ["all", "status"] else [],
                      now=lambda: NOW, say=lambda m: err.write(m + "\n"))
    return code, out.getvalue(), err.getvalue()


class Usage(unittest.TestCase):
    def doc(self, **kw):
        code, out, err = run(["--json"], **kw)
        return code, json.loads(out), err

    def test_two_logins_on_one_account_and_the_weekly_figures(self):
        _, d, _ = self.doc()
        a = next(x for x in d["accounts"] if x["account"] == "claude-a")
        self.assertEqual(a["logins"], ["a-one", "a-two"])
        self.assertEqual(a["weekly"], {"used_percent": 62.5, "left_percent": 37.5, "resets_at": "2026-12-14T16:00:00.000Z",
                                       "seconds_left": 4 * 86400 + 4 * 3600})
        self.assertEqual(a["fingerprint_prefix"], fp(TOK["claude-a"])[:6])

    def test_an_unused_account_is_a_row_with_no_logins(self):
        _, d, _ = self.doc()
        b = next(x for x in d["accounts"] if x["account"] == "claude-b")
        self.assertEqual((b["status"], b["logins"], b["weekly"]["used_percent"], b["weekly"]["left_percent"]), ("ok", [], 0, 100))

    def test_unreadable_accounts_are_rows_saying_so_never_a_zero(self):
        code, d, _ = self.doc()
        c = next(x for x in d["accounts"] if x["account"] == "claude-c")
        self.assertEqual((c["status"], c["weekly"]), ("unreadable", None))
        dd = next(x for x in d["accounts"] if x["account"] == "claude-d")
        self.assertEqual(dd["status"], "no-weekly")
        self.assertIsNone(dd["weekly"])
        self.assertEqual(code, 1)
        _, _, _ = run([], held={"claude-e": None})
        _, d2, _ = self.doc(held={"claude-e": None})
        self.assertEqual(d2["accounts"][0]["status"], "no-token")
        self.assertIsNone(d2["accounts"][0]["fingerprint_prefix"])

    def test_a_probe_that_raises_is_unreadable_with_fixed_words(self):
        def boom(t):
            raise OSError(f"connection to {t} failed")
        _, d, _ = self.doc(probe_fn=boom)
        self.assertTrue(all(a["status"] == "unreadable" and TOK["claude-a"] not in json.dumps(a) for a in d["accounts"]))

    def test_logins_on_no_account_are_listed_apart(self):
        _, d, _ = self.doc()
        by = {u["login"]: u for u in d["unmatched_logins"]}
        self.assertEqual(sorted(by), ["owner-signin", "silent", "stray"])
        self.assertEqual(by["stray"]["fingerprint_prefix"], fp("sk-ant-oat01-UNKNOWNUNKNOWNUNKNOWN")[:6])
        self.assertIn("matches no template", by["stray"]["reason"])
        self.assertIn("no status", by["silent"]["reason"])
        self.assertIn("not on a template", by["owner-signin"]["reason"])
        for acct in d["accounts"]:
            self.assertFalse({"stray", "silent", "owner-signin"} & set(acct["logins"]))

    def test_fabric_ctl_silent_means_logins_unknown_not_none(self):
        code, out, err = run([], rows=[])
        self.assertEqual(code, 1)
        self.assertIn("unknown", out)
        self.assertNotIn("(none)", out)
        self.assertIn("answered nothing", err)
        _, d, _ = self.doc(rows=[])
        self.assertTrue(all(a["logins"] is None for a in d["accounts"]) and not d["logins_known"])
        self.assertIsNone(d["unmatched_logins"])
        self.assertIn("answered nothing", run(["--json"], rows=[])[2])

    def test_two_templates_on_one_token_both_list_the_login(self):
        same = {"claude-a": TOK["claude-a"], "claude-b": TOK["claude-a"]}
        _, d, _ = self.doc(held=same, rows=[status("x", TOK["claude-a"])])
        self.assertEqual([a["logins"] for a in d["accounts"]], [["x"], ["x"]])

    def test_exit_status_reads_only_readable_accounts_and_known_logins(self):
        only_a = {"claude-a": TOK["claude-a"]}
        self.assertEqual(run([], held=only_a)[0], 0)           # unmatched logins alone are not a failure
        self.assertEqual(run([], held=only_a, rows=[])[0], 1)  # unknown logins are

    def test_the_table_has_a_row_per_account_and_the_apart_section(self):
        _, out, _ = run([])
        lines = out.splitlines()
        self.assertEqual(lines[0].split()[:2], ["ACCOUNT", "TOKEN"])
        self.assertEqual(sum(ln.startswith("claude-") for ln in lines), 4)
        row = next(ln for ln in lines if ln.startswith("claude-a"))
        for want in ("62.5%", "37.5%", "2026-12-14 16:00 UTC", "4d 04h", "a-one, a-two"):
            self.assertIn(want, row)
        self.assertIn("logins on no known account:", out)
        self.assertIn("[unreadable: the inference probe gave no reading]", out)

    def test_a_passed_reset_reads_passed(self):
        late = lambda t: {"status": "ok", "seven_day": {"utilization": 10, "resets_at": "2026-12-01T16:00:00.000Z"}}  # noqa: E731
        _, d, _ = self.doc(probe_fn=late, held={"claude-a": TOK["claude-a"]})
        self.assertEqual(d["accounts"][0]["weekly"]["seconds_left"], 0)
        _, out, _ = run([], probe_fn=late, held={"claude-a": TOK["claude-a"]})
        self.assertIn("passed", out)

    def test_no_secret_and_no_full_fingerprint_in_either_output(self):
        for argv in ([], ["--json"]):
            _, out, err = run(argv)
            for t in TOK.values():
                self.assertNotIn(t, out + err)
                self.assertNotIn(fp(t), out + err)
            self.assertNotIn(fp("sk-ant-oat01-UNKNOWNUNKNOWNUNKNOWN"), out)

    def test_a_token_in_a_login_row_is_scrubbed_from_output(self):
        # observe's scrub, applied to the whole document: a login named by a token's text leaves nothing
        rows = [{"account": TOK["claude-a"], "status": "ok", "email": None}]
        _, out, _ = run(["--json"], rows=rows)
        self.assertNotIn(TOK["claude-a"], out)

    def test_usage_and_store_failures(self):
        self.assertEqual(run(["--bogus"])[0], 2)
        self.assertEqual(run(["--bogus"])[2].strip(), U.USAGE)
        code, _, err = run([], held={})
        self.assertEqual(code, 1)
        self.assertIn("no template", err)

        def fail():
            raise RuntimeError("store is behind")
        out = io.StringIO()
        msgs = []
        with contextlib.redirect_stdout(out):
            self.assertEqual(U.main([], tokens=fail, say=msgs.append), 1)
        self.assertIn("could not be read", msgs[0])
        self.assertEqual(out.getvalue(), "")

    def test_reached_through_fabric_accounts(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = A.main(["usage", "--bogus"], home="/nonexistent", env={})
        # account_usage's own text: the top-level USAGE (the fall-through of a deleted branch) is longer and never equals it
        self.assertEqual((code, err.getvalue().strip()), (2, U.USAGE))


if __name__ == "__main__":
    unittest.main()
