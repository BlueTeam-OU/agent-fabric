#!/usr/bin/env python3
"""fabric-ctl (tools/fabric/control/ctl.py) against a fake relay: the request it
posts, the replies it collects, the table it prints, and the row for an agent
that stayed silent. A port of runtime/control/tests/ctl.test.mjs case for
case (ADR-040 Wave 8)."""
from __future__ import annotations

import base64
import datetime
import gzip
import hashlib
import http.server
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import ctl  # noqa: E402
from control.gzcoord import whoami as _whoami  # noqa: E402
from control.sign import (ACTION_TTL_MAX_S, generate_operator_key, private_key_from, public_key_from, verify_request)  # noqa: E402
from control.carrier_install import CARRIER_RERENDER_BUDGET_S, CARRIER_RESTART_BUDGET_S  # noqa: E402
from control.carrier_plugin import CARRIER_PLUGIN_BUDGET_S  # noqa: E402
from control.upgrade import FABRIC_UPGRADE_BUDGET_S, UPGRADE_BUDGET_S, pinned_version  # noqa: E402

BASE = {"targets": [], "op": "status", "json": False, "timeout": 20, "out": None, "days": None, "piece": None, "version": None, "force": False,
        "expect": None, "restart": False, "title": None, "topic": None, "project": None, "priority": None, "role": None, "follow": False, "tool": None}


# The committed control_carrier may be "dual" or InterWeave alone (ADR-029 rule 18): an in-process fabric-ctl run would then append
# its fixture replies to the account's real control-arrivals.jsonl and dial its live agentd when this suite runs
# alone, outside tests/run.py's own pin (#583 F1). Each in-process ctl suite sets the carrier it means, this one the
# relay; test_run_control_carrier checks.
os.environ["FABRIC_CONTROL_CARRIER"] = "relay"


def raw_controls(text: str, keep: str = "\n") -> list[str]:
    """The C0 and C1 control characters in text, but those in `keep`: what a terminal would act on."""
    return [c for c in text if (ord(c) < 32 or 0x7F <= ord(c) <= 0x9F) and c not in keep]


def base(**over):
    return {**BASE, **over}


def placed(*logins, host="h"):
    return [{"login": l, "host": host, "address": f"{host}/{l}"} for l in logins]


def reply(login, op, data, **more):
    return {"kind": "reply", "from": f"h/{login}", "op": op, "data": data, **more}


class Args(unittest.TestCase):
    def test_parse_args_targets_op_flags_defaults(self):
        self.assertEqual(ctl.parse_args(["all"]), base(targets=["all"]))
        self.assertEqual(ctl.parse_args(["db-admin", "ping", "--json"]), base(targets=["db-admin"], op="ping", json=True, timeout=5))
        self.assertEqual(ctl.parse_args(["all", "memory", "--out", "/tmp/d"]), base(targets=["all"], op="memory", timeout=120, out="/tmp/d"))
        self.assertEqual(ctl.parse_args(["all", "tokens", "--days", "3"]), base(targets=["all"], op="tokens", timeout=60, days=3))
        self.assertEqual(ctl.parse_args(["all", "tokens", "--days=14"])["days"], 14)
        with self.assertRaisesRegex(ctl.CtlError, "--days"):
            ctl.parse_args(["all", "tokens", "--days", "0"])
        with self.assertRaisesRegex(ctl.CtlError, "--days"):
            ctl.parse_args(["all", "status", "--days", "3"])   # a window belongs to tokens only
        self.assertEqual(ctl.parse_args(["all", "memory", "--out=/tmp/d"])["out"], "/tmp/d")
        with self.assertRaisesRegex(ctl.CtlError, "--out"):
            ctl.parse_args(["all", "memory"])   # a drain needs somewhere to land
        self.assertEqual(ctl.parse_args(["a", "b", "usage", "--timeout", "3"])["timeout"], 3)
        self.assertEqual(ctl.parse_args(["a", "b", "usage"])["targets"], ["a", "b"])
        with self.assertRaisesRegex(ctl.CtlError, "unknown option"):
            ctl.parse_args(["all", "--nope"])
        with self.assertRaisesRegex(ctl.CtlError, "--timeout"):
            ctl.parse_args(["all", "--timeout", "20s"])
        with self.assertRaisesRegex(ctl.CtlError, "--timeout"):
            ctl.parse_args(["all", "--timeout=0"])


class Tables(unittest.TestCase):
    def test_rows_and_table_an_answered_account_and_a_silent_one(self):
        expected = placed("db-admin", "web-dev-01")
        replies = [{"kind": "reply", "from": "h/db-admin", "op": "status", "latency_ms": 120,
                    "data": {"identity": {"role": "db-admin", "claude_account": {"email": "x@y.z"}},
                             "usage": {"status": "ok", "five_hour": {"utilization": 12, "resets_at": "2026-09-17T10:50:00+00:00"},
                                       "seven_day": {"utilization": 80, "resets_at": "2026-09-21T16:00:00+00:00"}},
                             "fabric": {"status": "ok", "head": "abc1234", "behind": 2, "dirty": False}}}]
        rs = ctl.rows(expected, replies)
        self.assertEqual((rs[0]["status"], rs[0]["email"], rs[1]["status"]), ("ok", "x@y.z", "no answer"))
        t = ctl.table("status", rs)
        self.assertRegex(t, r"db-admin\s+ok\s+x@y.z\s+12%\s+2026-09-17T10:50\s+80%\s+2026-09-21T16:00\s+db-admin\s+-\s+abc1234 \(2 behind\)")
        self.assertRegex(t, r"role\s+provider\s+fabric")
        with_provider = [{**replies[0], "data": {**replies[0]["data"], "session": {"provider": p}}} for p in ("openrouter", "gateway")]
        for reply_, want in zip(with_provider, ("openrouter", "gateway")):
            self.assertRegex(ctl.table("status", ctl.rows(placed("db-admin"), [reply_])), rf"db-admin\s+{want}\s+abc1234")
        # A joined provider list shows as `mixed` so the fabric column stays under its header.
        joined = {**replies[0], "data": {**replies[0]["data"], "session": {"provider": "anthropic,openrouter"}}}
        jt = ctl.table("status", ctl.rows(placed("db-admin"), [joined])).splitlines()
        self.assertRegex(jt[1], r"db-admin\s+mixed\s+abc1234")
        self.assertEqual(jt[1].index("abc1234"), jt[0].index("fabric"))
        # ADR-043 rule 6 reads "in force" off every host: the managed state is a cell of the row, whatever it is.
        def managed_row(m):
            d = {**replies[0]["data"], "managed": m} if m is not None else replies[0]["data"]
            return ctl.table("status", ctl.rows(placed("db-admin"), [{**replies[0], "data": d}])).splitlines()[1]
        self.assertTrue(managed_row({"state": "in force", "reasons": []}).endswith("  managed in force"))
        self.assertTrue(managed_row({"state": "drifted", "reasons": ["x"]}).endswith("  managed DRIFTED"))
        self.assertTrue(managed_row({"status": "failed", "error": "e"}).endswith("  managed ?"), "a section that failed is not in force")
        self.assertNotIn("managed", managed_row(None), "an older control agent does not answer it: no cell, not a guess")
        self.assertEqual(ctl.rows(placed("db-admin"), [{**replies[0], "data": {**replies[0]["data"], "managed": {"state": "missing"}}}])[0]["managed"], {"state": "missing"})
        self.assertRegex(t, r"web-dev-01\s+no answer")
        self.assertRegex(ctl.table("ping", rs), r"db-admin\s+ok\s+120 ms")
        # The script table: the workers column — input and answers binned — and `-` when there are none.
        sc = {"status": "ok", "turns": 3, "thinking": {"letters": 0}, "thinking_blocks": {"only": 0, "mixed": 0, "latin": 0, "empty": 3},
              "text": {"letters": 40, "georgian": 100}, "notes": {"status": "none"}}
        w = {"status": "ok", "files": 2, "other_subagents": 1, "turns": 4, "tool_uses": 0,
             "input": {"letters": 300, "georgian": 100, "blocks": {"only": 3, "mixed": 0, "latin": 1, "empty": 0},
                       "language": {"status": "ok", "paragraphs": 4, "unreliable": 1, "shares": {"ka": 71.4, "en": 28.6}, "dominant": {"ka": 3}}},
             "text": {"letters": 200, "georgian": 100, "blocks": {"only": 4, "mixed": 0, "latin": 0, "empty": 0}, "language": {"status": "unavailable"}}}

        def script(**more):
            return ctl.table("script", ctl.rows(expected, [reply("db-admin", "script", {"script": {**sc, **more}})]))
        st = script(workers=w)
        self.assertRegex(st, r"workers \(input / answers\)")
        self.assertRegex(st, r"db-admin\s+ok\s+none.*2 file\(s\): in 3 only / 0 mixed / 1 latin — lang ka 71.4%, en 28.6% \(1 unreliable\) / "
                             r"out 4 only / 0 mixed / 0 latin — lang unavailable")
        notes = {"status": "ok", "files": 1, "letters": 90, "georgian": 100, "blocks": {"only": 2, "mixed": 0, "latin": 0, "empty": 0},
                 "language": {"status": "ok", "paragraphs": 2, "unreliable": 0, "shares": {"ka": 100}, "dominant": {"ka": 2}}}
        self.assertRegex(script(notes=notes, workers={"status": "none", "other_subagents": 0}), r"1 file\(s\): 2 only / 0 mixed / 0 latin — lang ka 100% — georgian 100%")
        self.assertRegex(script(workers={"status": "none", "other_subagents": 0}), re.compile(r"db-admin\s+ok\s+none.*unreadable\s+-\s*$", re.M))
        self.assertRegex(script(notes={"status": "not measured", "reason": "the source locale"}), r"db-admin\s+ok\s+not measured: the source locale\s")   # never "none", which reads as no notes

    def test_memory_table_names_the_claims_that_came_from_reflection_and_reads_an_older_report_as_none(self):
        def line(counts):
            rep = {"claims": 5, "needs_rendering": [], "skipped_no_roles_class": []}
            if counts is not None:
                rep["counts"] = counts
            row = {"account": "db-admin", "status": "ok", "memory": {"status": "ok", "bundles": [
                {"slug": "s", "working_copy": "/h/projects/gzapp", "files": 1, "status": "ok", "report": rep}]}}
            return ctl._table_memory([row])[1]
        self.assertIn("5 claim(s), 3 from reflection, 0 need rendering", line({"in_scope": 5, "reflection": 3}))
        self.assertIn("5 claim(s), 0 from reflection, 0 need rendering", line({"in_scope": 5}), "an older agentd's report has no key")
        self.assertIn("5 claim(s), 0 from reflection, 0 need rendering", line(None))

    def test_keys_table_held_keys_whether_git_signs_and_a_refused_store_said_in_full(self):
        expected = placed("alpha", "beta", "quiet")
        t = ctl.table("keys", ctl.rows(expected, [
            reply("alpha", "keys", {"keys": [{"name": "GH_TOKEN", "present": True, "sha256_12": "x"}, {"name": "OPENAI_API_KEY", "present": False},
                                              {"name": "signing key secret", "present": True}, {"name": "store commits verified", "present": True}]}),
            reply("beta", "keys", {"keys": [{"name": "GH_TOKEN", "present": True}, {"name": "signing key secret", "present": False},
                                             {"name": "store commits verified", "present": False,
                                              "refused": {"commit": "0123456789ab", "at": "T", "reason": "not signed"}}]})])).split("\n")
        self.assertRegex(t[0], r"^account\s+status\s+keys\s+signing\s+store$")
        self.assertRegex(t[1], r"^alpha\s+ok\s+1/2\s+yes\s+verified$")
        self.assertRegex(t[2], r"^\s+absent: OPENAI_API_KEY$")
        self.assertRegex(t[3], r"^beta\s+ok\s+1/1\s+no\s+REFUSED 0123456789ab at T: not signed$")
        self.assertRegex(t[4], r"^quiet\s+no answer$")
        s = ctl.table("keys", ctl.rows(placed("gamma", "delta"), [
            reply("gamma", "keys", {"keys": [{"name": "store commits verified", "present": False, "state": "no base"}]}),
            reply("delta", "keys", {"keys": [{"name": "store commits verified", "present": False, "state": "verified",
                                              "mirrors": [{"agent_id": "kid-id", "commit": "ffff", "at": "T", "reason": "outsider"}]}]})])).split("\n")
        self.assertRegex(s[1], r"^gamma\s+ok\s+0/0\s+-\s+no base$")   # no base is said, never verified
        self.assertRegex(s[2], r"^delta\s+ok\s+0/0\s+-\s+verified$")
        self.assertRegex(s[3], r"^\s+mirror of kid-id: REFUSED ffff at T: outsider$")   # a mirror's refusal is a line of its own, named
        n = ctl.table("keys", ctl.rows(placed("eps"), [
            reply("eps", "keys", {"keys": [{"name": "store commits verified", "present": False, "state": "verified",
                                            "mirrors": [{"agent_id": "kid-2", "state": "no base"}]}]})])).split("\n")
        self.assertRegex(n[2], r"^\s+mirror of kid-2: no base$")   # a mirror with no base is a line of its own (review of #94)

    def test_keys_table_a_refusal_and_a_key_name_are_the_accounts_their_control_characters_shown_escaped(self):
        t = ctl.table("keys", ctl.rows(placed("beta"), [
            reply("beta", "keys", {"keys": [{"name": "X\u001b[2J", "present": False},
                                            {"name": "store commits verified", "present": False,
                                             "refused": {"commit": "ab\u009bc", "at": "T\u0007", "reason": "git: \u001b]0;pwned\u0007"}}]})]))
        self.assertEqual(raw_controls(t), [], repr(t))
        self.assertTrue("REFUSED ab\\x9bc at T\\x07: git: \\x1b]0;pwned\\x07" in t and "absent: X\\x1b[2J" in t, repr(t))

    def test_disk_table_one_row_per_account_the_largest_home_first_partial_failed_and_silent_are_rows(self):
        G = 1048576
        expected = placed("alpha", "beta", "gamma", "delta", "quiet")

        def r(login, disk):
            return reply(login, "disk", {"disk": disk})
        rs = ctl.rows(expected, [
            r("alpha", {"status": "ok", "total_kb": 2 * G, "largest": [{"name": ".cache", "kb": G}], "targets": [], "targets_kb": 0}),
            r("beta", {"status": "ok", "total_kb": 50 * G, "largest": [{"name": "projects", "kb": 45 * G}],
                       "targets": [{"path": "projects/a/target", "kb": 30 * G}, {"path": "projects/b/target", "kb": 10 * G},
                                   {"path": "projects/c/target", "kb": 2048}, {"path": "projects/d/target", "kb": 512}], "targets_kb": 40 * G + 2560}),
            r("gamma", {"status": "partial", "total_kb": 3072, "largest": [{"name": ".local", "kb": 3072}], "targets": [], "targets_kb": 0,
                        "errors": ["home entries: du exit 1, partial"]}),
            r("delta", {"status": "failed", "error": "/home/delta could not be listed (EACCES)"})])
        t = ctl.table("disk", rs).split("\n")
        self.assertRegex(t[0], r"^account\s+status\s+total\s+largest entry\s+target/\s+target/ directories$")
        self.assertEqual([w for w in (re.split(r"\s+", l)[0] for l in t[1:]) if w], ["beta", "alpha", "gamma", "delta", "quiet"],
                         "the largest home first, then the failed and the silent")
        self.assertRegex(t[1], r"^beta\s+ok\s+50\.0G\s+projects 45\.0G\s+40\.0G\s+projects/a/target 30\.0G, projects/b/target 10\.0G, projects/c/target 2M, \+1$")
        self.assertRegex(t[2], r"^alpha\s+ok\s+2\.0G\s+\.cache 1\.0G\s+0K\s+-$")
        self.assertTrue(any(re.match(r"^gamma\s+partial\s+3M", l) for l in t) and any(re.fullmatch(r"\s+home entries: du exit 1, partial", l) for l in t),
                        "a partial row says why under it")
        self.assertTrue(any(re.fullmatch(r"delta\s+failed\s+/home/delta could not be listed \(EACCES\)", l) for l in t))
        self.assertTrue(any(re.fullmatch(r"quiet\s+no answer", l) for l in t), "an account that did not answer is a row")
        self.assertEqual(len(rs[1]["disk"]["targets"]), 4, "--json carries every target/, the table the first three")
        self.assertEqual(ctl.parse_args(["all", "disk"])["timeout"], 200, "a whole home takes a while: disk waits longer than a status")

    def test_disk_table_round_4_the_failed_rank_above_the_silent_whatever_their_names_control_characters_escaped(self):
        expected = placed("aaa-quiet", "mid", "zzz-failed")
        t = ctl.table("disk", ctl.rows(expected, [
            reply("zzz-failed", "disk", {"disk": {"status": "failed", "error": "no\u0007bell"}}),
            reply("mid", "disk", {"disk": {"status": "ok", "total_kb": 5, "largest": [{"name": "evil\u001b[2Jname", "kb": 5}],
                                           "targets": [{"path": "projects/x\u009b/target", "kb": 1}], "targets_kb": 1}})])).split("\n")
        self.assertEqual([re.split(r"\s+", l)[0] for l in t[1:]], ["mid", "zzz-failed", "aaa-quiet"], "ok, then failed, then silent")
        self.assertTrue("evil\\x1b[2Jname" in t[1] and "projects/x\\x9b/target" in t[1] and not raw_controls("".join(t), keep=""), repr(t))
        self.assertIn("no\\x07bell", t[2])

    def test_disk_table_a_status_and_a_size_are_the_accounts_too_escaped_and_a_size_that_is_no_number_is_not_formatted(self):
        t = ctl.table("disk", ctl.rows(placed("odd"), [
            reply("odd", "disk", {"disk": {"status": "ok\u001b[2J", "total_kb": "9\u0007", "largest": [{"name": "n", "kb": "x\u009b"}],
                                           "targets": [{"path": "p", "kb": 1}], "targets_kb": 2048}})]))
        self.assertEqual(raw_controls(t), [], repr(t))
        self.assertTrue("ok\\x1b[2J" in t and "9\\x07" in t and "n x\\x9b" in t and " 2M " in t, repr(t))

    def test_host_table_one_row_per_host_from_whichever_answered_first_a_silent_host_is_a_row_leases_and_largest_under_it(self):
        expected = [{"login": "a", "host": "h1", "address": "h1/a"}, {"login": "b", "host": "h1", "address": "h1/b"}, {"login": "c", "host": "h2", "address": "h2/c"}]
        machine = {"status": "ok", "cpus": 6, "loadavg": [0.9, 1.2, 0.8], "mem_mb": {"total": 18152, "available": 12685, "swap_total": 9216, "swap_free": 9216},
                   "balloon_mb": {"current": 18345, "target": 18345, "static_max": 18363}, "disk": [{"mount": "/rw", "size_gb": 295, "avail_gb": 41, "use_pct": 87}],
                   "leases": [{"name": "backend-test", "holder": "db-admin", "pid": 42, "since": "2026-09-19T08:26:43Z"}],
                   "top_rss": [{"user": "backend-dev-02", "pid": 1, "rss_mb": 2140, "comm": "dotnet"}]}

        def hreply(frm, host):
            return {"kind": "reply", "from": frm, "op": "host", "data": {"host": host}}
        rs = ctl.rows(expected, [hreply("h1/a", machine), hreply("h1/b", {**machine, "loadavg": [9, 9, 9]})])
        self.assertEqual(rs[0]["machine"], machine)
        t = ctl.table("host", rs)
        self.assertRegex(t, re.compile(r"^h1\s+2/2\s+0\.90 1\.20 0\.80\s+6\s+12685/18152\s+9216\s+18345/18363\s+/rw 41G free \(87%\)$", re.M), "the first answer speaks for the host")
        self.assertEqual(len(re.findall(r"^h1\s", t, re.M)), 1, "one row per host, not per account")
        self.assertRegex(t, r"leases: backend-test: db-admin pid 42 since 08:26Z")
        self.assertRegex(t, r"largest: dotnet backend-dev-02 2140 MB")
        self.assertRegex(t, re.compile(r"^h2\s+0/1\s+no answer$", re.M))
        partial = ctl.table("host", ctl.rows(expected, [hreply("h1/a", machine)]))
        self.assertRegex(partial, re.compile(r"^h1\s+1/2\s", re.M))
        self.assertRegex(partial, re.compile(r"^\s+b: no answer$", re.M), "the silent account is named under its host")
        self.assertRegex(ctl.table("host", ctl.rows(expected, [hreply("h1/a", {**machine, "balloon_mb": None})])), r"\s+none\s+/rw", "no balloon: none")
        # every account failed: the failure text and each account's line, not a bare word
        failed = ctl.table("host", ctl.rows(expected, [hreply("h1/a", {"status": "failed", "error": "EACCES /proc"})]))
        self.assertRegex(failed, re.compile(r"^h1\s+1/2\s+failed: EACCES /proc$", re.M))
        self.assertRegex(failed, re.compile(r"^\s+a: failed$", re.M))
        self.assertRegex(failed, re.compile(r"^\s+b: no answer$", re.M))
        # the row with the balloon's static-max speaks for the host, whichever account answered first
        no_max = {**machine, "balloon_mb": {"current": 18345, "target": 18345, "static_max": None}}
        pref = ctl.table("host", ctl.rows(expected, [hreply("h1/a", no_max), hreply("h1/b", machine)]))
        self.assertRegex(pref, r"18345/18363", "the operator's row (the one that can read xenstore) is preferred")

    def test_tokens_table_grouped_by_claude_account_each_logins_share_the_broker_column_apart_a_login_without_records_named(self):
        expected = placed("a", "b", "c", "d")

        def tok(claude, broker, top, hit=None):
            return {"status": "ok", "days": 7, "files": 1, "requests": {"session": 1, "subagent": 0},
                    "models": {top: {"equiv": claude, "requests": 1, "input": 0, "cache_write": 0, "cache_read": 0, "output": 0, "path": "claude"}},
                    "claude": {"requests": 3, "input": 0, "cache_write": 0, "cache_read": 4000000, "output": 5000, "equiv": claude, "cache_hit": hit},
                    "broker": {"requests": 2, "input": 0, "cache_write": 0, "cache_read": 0, "output": 0, "equiv": broker}}

        def treply(login, email, t):
            return reply(login, "tokens", {"identity": {"claude_account": {"email": email} if email else None}, "tokens": t})
        rs = ctl.rows(expected, [treply("a", "x@y.z", tok(3000000, 100000, "claude-opus-5", 0.9)), treply("b", "x@y.z", tok(1000000, 0, "claude-sonnet-5", 0.9996)),
                                 treply("c", "q@y.z", tok(500, 0, "claude-opus-5")), treply("d", "x@y.z", {"status": "no-records", "days": 7})])
        t = ctl.table("tokens", rs)
        self.assertRegex(t, re.compile(r"^account\s+status\s+claude account\s+share\s+claude equiv.*cache read\s+hit\s+output.*top model \(7 days\)", re.M))
        self.assertRegex(t, re.compile(r"^c\s+ok\s+q@y.z\s+100%\s+500\s+3\s+4.0M\s+-\s+5k", re.M), "no hit (None): a dash")
        self.assertRegex(t, re.compile(r"^a\s+ok\s+x@y.z\s+75%\s+3.0M\s+3\s+4.0M\s+90%\s+5k\s+100k\s+2\s+claude-opus-5 3.0M$", re.M))
        self.assertRegex(t, re.compile(r"^b\s+ok\s+x@y.z\s+25%\s+1.0M\s+3\s+4.0M\s+100%\s+5k", re.M), "a whole percent, rounded")
        self.assertRegex(t, re.compile(r"= x@y.z\s+100%\s+4.0M\s+6\s+3 of 3 answered$", re.M), "an account with two logins gets a sum line")
        self.assertRegex(t, re.compile(r"^c\s+ok\s+q@y.z\s+100%\s+500\b", re.M), "the only login on its account holds all of it")
        self.assertNotIn("= q@y.z", t, "no sum line for one login")
        self.assertRegex(t, re.compile(r"^d\s+ok\s+x@y.z\s+tokens no-records$", re.M))
        self.assertLess(t.index("q@y.z"), t.index("x@y.z"), "accounts in order")


    def test_tokens_table_a_cache_hit_that_is_not_a_finite_number_is_a_dash_not_a_crash(self):
        # review of #221, F2: an integer past a double parses as Infinity; every other cell of the row prints something.
        for bad in (float("inf"), float("-inf"), float("nan")):
            t = {"status": "ok", "days": 7, "files": 1, "requests": {"session": 1, "subagent": 0},
                 "models": {"claude-opus-5": {"equiv": 10, "requests": 1, "input": 0, "cache_write": 0, "cache_read": 0, "output": 0, "path": "claude"}},
                 "claude": {"requests": 3, "input": 0, "cache_write": 0, "cache_read": 4, "output": 5, "equiv": 10, "cache_hit": bad},
                 "broker": {"requests": 0, "input": 0, "cache_write": 0, "cache_read": 0, "output": 0, "equiv": 0}}
            rs = ctl.rows(placed("a"), [reply("a", "tokens", {"identity": {"claude_account": {"email": "x@y.z"}}, "tokens": t})])
            out = ctl.table("tokens", rs)
            self.assertRegex(out, re.compile(r"^a\s+ok\s+x@y.z\s+100%\s+10\s+3\s+4\s+-\s+5\b", re.M), repr(bad))

    def test_tokens_by_day_and_by_account_say_n_of_m_answered_and_an_older_agentd_reads_unknown_never_zero(self):
        expected = placed("a", "b", "c", "e")

        def cell(n, eq=100):
            return {"requests": n, "input": 1, "cache_write": 2, "cache_read": 3, "output": 4, "equiv": eq, "cache_hit": 0.5}

        def tok(series, hours=("2026-09-18T09",)):
            return {"status": "ok", "days": 7, "files": 1, "requests": {"session": 1, "subagent": 0}, "models": {},
                    "claude": cell(9), "broker": cell(0, 0), "days_series": series, "concurrency": {"hours": list(hours), "peak_per_minute": 4},
                    "account_log": {"status": "ok", "entries": 2, "since": "2026-09-17T00:00:00.000Z"},
                    "codex": {"status": "no-records", "days": 7}}
        old = {"status": "ok", "days": 7, "files": 1, "requests": {"session": 1, "subagent": 0}, "models": {},
               "claude": cell(9), "broker": cell(0, 0)}

        def treply(login, t):
            return reply(login, "tokens", {"identity": {"claude_account": {"email": "x@y.z"}}, "tokens": t})
        day = lambda d, acct, n, eq: {"day": d, "account": acct, "claude": cell(n, eq), "broker": cell(0, 0)}
        rs = ctl.rows(expected, [treply("a", tok([day("2026-09-16", None, 0, 0), day("2026-09-17", "sign-in:aaa", 2, 300), day("2026-09-18", "sign-in:bbb", 3, 100)])),
                                 treply("b", tok([day("2026-09-18", "unknown", 5, 100)], hours=("2026-09-18T09", "2026-09-18T10"))), treply("c", old), treply("e", {"status": "failed", "error": "x"})])
        ctl.mark_unknown_tokens(rs)
        self.assertEqual((rs[2]["tokens"]["days_series"], rs[2]["tokens"]["concurrency"], rs[2]["tokens"]["account_log"], rs[2]["tokens"]["codex"]), ("unknown",) * 4,
                         "an agentd without the field reads unknown in --json, each new field of the op")
        self.assertEqual(rs[2]["tokens"]["claude"]["requests"], 9, "what it did answer is kept")
        self.assertNotIn("unknown", json.dumps(rs[0]["tokens"]))
        d = ctl.table("tokens", rs, "day")
        self.assertRegex(d, re.compile(r"^2026-09-17\s+a\s+sign-in:aaa\s+2\b", re.M))
        self.assertRegex(d, re.compile(r"^2026-09-18\s+= all\s+8\b.*\b200\b", re.M), "a day with two logins is summed")
        self.assertRegex(d, re.compile(r"^b\s+2\s+4$", re.M), "hours worked and the peak in a minute")
        self.assertRegex(d, re.compile(r"most logins working in one hour: 2 \(2026-09-18T09; of 2 of 4 answered\)"))
        self.assertRegex(d, re.compile(r"^c\s+unknown \(its control agent predates", re.M))
        a = ctl.table("tokens", rs, "account")
        self.assertEqual(len(a.splitlines()), 1 + 3 + 1 + 2 + 1, "a quiet day's account-less entry is no account row: header, three accounts, the fleet line, the two silent logins, the codex footer (neither answered the section)")
        self.assertRegex(a, re.compile(r"^sign-in:aaa\s+a\s+2\b.*\b300\b.*\b60%\s+2 of 4 answered", re.M | re.S))
        self.assertRegex(a, re.compile(r"^unknown\s+b\s+5\b", re.M), "a day the log does not cover is its own row, never the current account")
        self.assertRegex(a, re.compile(r"^fleet: 500 claude equiv, 2 of 4 answered$", re.M))
        self.assertRegex(a, re.compile(r"^c\s+unknown \(its control agent", re.M))
        t = ctl.table("tokens", rs)
        self.assertRegex(t, re.compile(r"^fleet\s+.*\b3 of 4 answered$", re.M), "the default table's total line: c answered its totals, e's section failed")
        self.assertRegex(t, re.compile(r"= x@y.z\s+100%.*3 of 4 answered$", re.M))
        with self.assertRaises(ctl.CtlError):
            ctl.parse_args(["all", "tokens", "--by", "week"])
        with self.assertRaises(ctl.CtlError):
            ctl.parse_args(["all", "status", "--by", "day"])
        self.assertEqual(ctl.parse_args(["a", "tokens", "--by=day"])["by"], "day")

    def test_tokens_by_cache_sums_the_split_per_login_and_per_account_and_a_missing_count_is_a_dash(self):
        expected = placed("a", "b", "c")

        def claude(n, rd, wr, w5, w1, un, cold, ceq, inp=0):
            return {"requests": n, "input": inp, "cache_write": wr, "cache_read": rd, "output": 1, "equiv": 1, "cache_hit": None,
                    "cache_write_5m": w5, "cache_write_1h": w1, "cache_write_unsplit": un, "cold_requests": cold, "cold_equiv": ceq}

        def tok(series):
            return {"status": "ok", "days": 7, "files": 1, "requests": {"session": 1, "subagent": 0}, "models": {}, "claude": claude(1, 0, 0, 0, 0, 0, 0, 0),
                    "broker": claude(0, 0, 0, 0, 0, 0, 0, 0), "days_series": series, "concurrency": {"hours": [], "peak_per_minute": 0}}

        def day(d, acct, c):
            return {"day": d, "account": acct, "claude": c, "broker": claude(0, 0, 0, 0, 0, 0, 0, 0)}

        def treply(login, t):
            return reply(login, "tokens", {"identity": {"claude_account": {"email": "x@y.z"}}, "tokens": t})
        split = day("2026-09-17", "sign-in:aaa", claude(4, 900, 100, 60, 30, 10, 1, 125))
        later = day("2026-09-18", "sign-in:aaa", claude(2, 300, 100, 40, 40, 20, 1, 125, inp=100))
        no_split = claude(1, 0, 7, 0, 0, 0, 0, 0)
        for k in ("cache_write_5m", "cache_write_1h", "cache_write_unsplit", "cold_requests", "cold_equiv"):
            del no_split[k]
        rs = ctl.rows(expected, [treply("a", tok([split, later])), treply("b", tok([day("2026-09-18", "sign-in:aaa", claude(3, 1, 1, 0, 0, 1, 3, 10))])),
                                 treply("c", tok([day("2026-09-18", "unknown", no_split), day("2026-09-19", "unknown", claude(1, 0, 7, 7, 0, 0, 1, 9))]))])
        out = ctl.table("tokens", rs, "cache")
        # a: 1200 read of 1400 (1200 + 200 written + 100 input = 1500) = 80%; the split adds to the write: 100 + 70 + 30 = 200
        self.assertRegex(out, re.compile(r"^a\s+6\s+80%\s+200\s+100\s+70\s+30\s+2\s+250$", re.M), out)
        self.assertRegex(out, re.compile(r"^b\s+3\s+50%\s+1\s+0\s+0\s+1\s+3\s+10$", re.M), "an unsplit record counts to unsplit, and a request with no read is cold")
        self.assertRegex(out, re.compile(r"^c\s+2\s+0%\s+14\s+-\s+-\s+-\s+-\s+-$", re.M), "a count one day did not carry is a dash for the sum, never a zero")
        self.assertRegex(out, re.compile(r"^sign-in:aaa\s+9\s+.*\s+a,b$", re.M), "the account sums its logins")
        self.assertRegex(out, re.compile(r"^unknown\s+2\s+0%\s+14\s+-", re.M))
        self.assertIn("logins: 3 of 3 answered", out)
        old = {"status": "ok", "days": 7, "files": 1, "requests": {"session": 1, "subagent": 0}, "models": {}, "claude": claude(1, 0, 0, 0, 0, 0, 0, 0), "broker": claude(0, 0, 0, 0, 0, 0, 0, 0)}
        rs = ctl.rows(placed("a", "c"), [treply("a", tok([split])), treply("c", old)])
        ctl.mark_unknown_tokens(rs)
        self.assertRegex(ctl.table("tokens", rs, "cache"), re.compile(r"^c\s+unknown \(its control agent predates", re.M))
        self.assertEqual(ctl.parse_args(["a", "tokens", "--by=cache"])["by"], "cache")

    def test_tokens_by_tables_survive_huge_numbers_and_never_send_reply_text_to_the_terminal(self):
        expected = placed("a")

        def cell(eq, hit):
            return {"requests": 1, "input": 1, "cache_write": 1, "cache_read": 1, "output": 1, "equiv": eq, "cache_hit": hit}
        for eq, hit in ((1e307, 1e307), (1.7e308, 0.5)):
            t = {"status": "ok", "days": 7, "files": 1, "requests": {"session": 1, "subagent": 0}, "models": {}, "claude": cell(1, hit), "broker": cell(0, 0),
                 "days_series": [{"day": "2026-09-12", "account": "sign-in:x\x1b[31m", "partial_from": "2026-09-12T06:00:00.000Z", "claude": cell(eq, hit), "broker": cell(0, 0)},
                                 {"day": "2026-09-13", "account": "sign-in:y", "claude": cell(eq, hit), "broker": cell(0, 0)}],
                 "concurrency": {"hours": ["h\x1b[2J"], "peak_per_minute": 1}}
            rs = ctl.rows(expected, [reply("a", "tokens", {"identity": {"claude_account": {"email": "x@y.z"}}, "tokens": t})])
            self.assertNotIn("\x1b", ctl.table("tokens", rs), "the default table too: a huge hit rate is a dash, not a crash")
            for by in ("day", "account"):
                out = ctl.table("tokens", rs, by)
                self.assertNotIn("\x1b", out, (eq, by))
            d = ctl.table("tokens", rs, "day")
            self.assertRegex(d, re.compile(r"^2026-09-12\*\s", re.M), "the partial first day is starred")
            self.assertIn("* the window starts inside that UTC day", d)
            self.assertRegex(d, re.compile(r"^days: 1 of 1 answered", re.M), "the day table always says how many answered")
        # The default table: every cell that is text an account sent is escaped too (the login's requests, the days header, the top model, the email, the status).
        evil = "\x1b]0;owned\x07"
        for field in ("claude.requests", "broker.requests", "days", "model", "email", "status", "tail email"):
            t = {"status": evil if field == "status" else "no-records" if field == "tail email" else "ok", "days": evil if field == "days" else 7, "files": 1, "requests": {"session": 1, "subagent": 0},
                 "models": {evil if field == "model" else "claude-opus-5": cell(1, 0.5)}, "claude": dict(cell(1, 0.5), requests=evil if field == "claude.requests" else 1),
                 "broker": dict(cell(0, 0), requests=evil if field == "broker.requests" else 0)}
            who = {"email": evil if field in ("email", "tail email") else "x@y.z"}
            rs = ctl.rows(placed("a", "b"), [reply("a", "tokens", {"identity": {"claude_account": who}, "tokens": t}), reply("b", "tokens", {"identity": {"claude_account": who}, "tokens": dict(t, status="ok", days=7)})])
            out = ctl.table("tokens", rs)
            self.assertNotIn("\x1b", out, field)
            self.assertIn("\\x1b]0;owned\\x07", out, f"{field}: shown escaped, so the case reached the cell")
        # A tokens section whose status is text an account sent, and one that answered too large: said, escaped, and not counted as answered.
        evil = "\x1b]0;owned\x07"
        silent = [reply("a", "tokens", {"identity": {"claude_account": {"email": "x@y.z"}}, "tokens": {"status": evil}}),
                  reply("b", "tokens", {"identity": {"claude_account": {"email": "x@y.z"}},
                                        "tokens": {"status": "ok", "days": 7, "files": 1, "requests": {"session": 1, "subagent": 0}, "models": {}, "claude": cell(1, 0.5), "broker": cell(0, 0),
                                                   "days_series": "too-large", "concurrency": "too-large"}})]
        for by in ("day", "account"):
            out = ctl.table("tokens", ctl.rows(placed("a", "b"), silent), by)
            self.assertNotIn("\x1b", out, by)
            self.assertIn("tokens \\x1b]0;owned\\x07", out, f"{by}: the status shown escaped, so the case reached the line")
            self.assertRegex(out, re.compile(r"^b\s+too large to answer", re.M), by)
            self.assertIn("0 of 2 answered", out, f"{by}: a series that was too large is no answer")
        # A count or the peak that is text an account sent: escaped like the account and the hours beside it, in this table as in the default one.
        for field in ("count", "peak"):
            evil = "\x1b]0;owned\x07"
            t = {"status": "ok", "days": 7, "files": 1, "requests": {"session": 1, "subagent": 0}, "models": {}, "claude": cell(1, 0.5), "broker": cell(0, 0),
                 "days_series": [{"day": "2026-09-13", "account": "sign-in:y", "claude": dict(cell(1, 0.5), requests=evil) if field == "count" else cell(1, 0.5), "broker": cell(0, 0)}],
                 "concurrency": {"hours": ["h"], "peak_per_minute": evil if field == "peak" else 1}}
            rs = ctl.rows(expected, [reply("a", "tokens", {"identity": {"claude_account": {"email": "x@y.z"}}, "tokens": t})])
            out = ctl.table("tokens", rs, "day")
            self.assertNotIn("\x1b", out, field)
            self.assertIn("\\x1b]0;owned\\x07", out, f"{field}: shown escaped, so the case reached the cell (the control of the test above)")


def tar_with(manifest: dict, filler: int = 1200) -> bytes:
    """A tar as the harvester writes it: manifest.json first (ustar header, size in octal), then padding."""
    body = (json.dumps(manifest) + "\n").encode()
    h = bytearray(512)

    def put(text: str, at: int) -> None:
        h[at:at + len(text)] = text.encode()
    put("manifest.json", 0)
    put("0000644\0", 100)
    put("0000000\0", 108)
    put("0000000\0", 116)
    put(f"{len(body):o}".rjust(11, "0") + "\0", 124)
    put("00000000000\0", 136)
    put("        ", 148)
    put("0", 156)
    put("ustar\0", 257)
    put("00", 263)
    put(f"{sum(h):o}".rjust(6, "0") + "\0 ", 148)
    return bytes(h) + body + bytes((512 - len(body) % 512) % 512) + os.urandom(filler)


class Js(unittest.TestCase):
    def test_to_fixed_rounds_half_up_and_keeps_the_sign_of_a_negative_that_rounds_to_zero(self):
        for v, d, want in ((2.5, 0, "3"), (0.5, 0, "1"), (1.005, 2, "1.00"), (-0.4, 0, "-0"), (-0.004, 2, "-0.00"), (-0.0, 0, "0"), (-2.5, 0, "-3"), (1e21, 2, "1e+21"), (0, 2, "0.00")):
            self.assertEqual(ctl.to_fixed(v, d), want, (v, d))

    def test_basename_ignores_a_trailing_separator(self):
        self.assertEqual([ctl.js_basename(p) for p in ("/h/a/gzapp", "/h/a/gzapp/", "/h/a/gzapp//", "/", "gzapp")], ["gzapp", "gzapp", "gzapp", "", "gzapp"])

    def test_agentd_reads_a_malformed_registry_and_config_as_the_node_does(self):
        from control import agentd
        d = tempfile.mkdtemp(prefix="agentd-")
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))

        def reg(obj) -> str:
            f = os.path.join(d, f"r{len(os.listdir(d))}.json")
            with open(f, "w") as fh:
                json.dump(obj, fh)
            return f
        self.assertEqual(agentd.operator_addresses(reg({"hosts": {"h": {"operator": "op"}, "k": {}, "m": "x"}})), {"h/op", "k/user", "m/user"})
        self.assertEqual(agentd.operator_addresses(reg({"hosts": {"h": {"operator": "op"}, "k": None}})), set(), "a null host entry throws inside the Node's try: nobody")
        self.assertEqual(agentd.operator_addresses(reg({"hosts": [{"operator": "op"}]})), {"0/op"})
        self.assertEqual(agentd.operator_addresses(reg([])), set())
        self.assertEqual(agentd.account_addresses(reg({"placement": {"a": "h", "b": "k"}})), {"h/a", "k/b"})
        self.assertEqual(agentd.account_addresses(reg({"placement": ["h"]})), {"h/0"})
        self.assertEqual(agentd.account_addresses(os.path.join(d, "absent.json")), set())
        cfg = agentd.control_config({}, reg({"relay_url": "http://r", "ttl_s": "45", "channel": None}))
        self.assertEqual((cfg["relay_url"], cfg["ttl_s"], cfg["channel"]), ("http://r", 45, "fabric:control"))
        self.assertEqual(agentd.control_config({"CLAUDE_BRIDGE_URL": ""}, reg({"relay_url": "http://r"}))["relay_url"], "", "set and empty is a value, as `??` has it")
        self.assertEqual(agentd.control_config({}, reg({"ttl_s": 0}))["ttl_s"], 30)
        self.assertEqual(agentd.control_config({}, reg([1]))["ttl_s"], 30)
        with self.assertRaises(TypeError):
            agentd.control_config({}, reg(None))


class Forged(unittest.TestCase):
    def test_a_number_or_a_null_where_an_array_is_read_is_an_empty_one_never_a_stop(self):
        exp = placed("a")
        cases = {
            "disk": ({"status": "ok", "total_kb": 5, "largest": [{"name": "n", "kb": 1}], "targets": 5, "errors": 5, "targets_kb": 1}, r"^a\s+ok\s+5K\s+n 1K\s+1K\s+-$"),
            "host": ({"status": "ok", "cpus": 2, "loadavg": 5, "mem_mb": None, "disk": 5, "leases": 5, "top_rss": 5, "memory_pressure": {"status": "ok", "last": 5, "hour": {"samples": 1}}}, r"^h\s+1/1\s+2\s+-"),
            "accounts": ({"status": "ok", "accounts": 5}, r"no Claude account is observed"),
            "secrets-selftest": ({"status": "pass", "steps": None}, r"^a\s+pass\s*$"),
        }
        for op, (data, pattern) in cases.items():
            key = {"host": "host", "accounts": "accounts", "disk": "disk", "secrets-selftest": "secrets-selftest"}[op]
            table = ctl.table(op, ctl.rows(exp if op != "host" else [{"login": "a", "host": "h", "address": "h/a"}], [
                {"from": "h/a" if op == "host" else "h/a", "op": op, "data": {key: data}}]))
            self.assertRegex(table, re.compile(pattern, re.M), (op, table))
        local = ctl.table("local", ctl.rows(exp, [reply("a", "local", {"local": {"status": "ok", "files": [
            {"working_copy": "w", "status": "ok", "env": ["A"], "secrets": None, "permissions": {"allow": 1, "deny": 0, "ask": 0}, "keys": []}]}})]))
        self.assertRegex(local, r"w\s+ok\s+A  allow 1/deny 0/ask 0  -")
        limits = ctl.table("accounts", ctl.rows(exp, [reply("a", "accounts", {"accounts": {"status": "ok", "accounts": [{"slug": "s", "status": "ok", "limits": 5}]}})]))
        self.assertRegex(limits, re.compile(r"^s\s+ok\s+-\s+-\s+-", re.M))

    def test_a_memory_reply_whose_bundles_are_not_an_array_is_a_refused_drain(self):
        for bundles, want in (("x", 1), ("xyz", 3), ({}, 1), (5, 1), (None, 0), ([], 0)):
            out = tempfile.mkdtemp(prefix="drain-shape-")
            self.addCleanup(lambda d=out: __import__("shutil").rmtree(d, ignore_errors=True))
            replies = [{"from": "h/a", "data": {"memory": {"status": "ok", "bundles": bundles}}}]
            r = Relay()
            self.addCleanup(r.close)
            reg = registry_file(self)
            a = Answering(r, lambda rid, bundles=bundles: reply_record(r, f"{H}/db-admin", rid, "memory", {"memory": {"status": "ok", "bundles": bundles}, "parts": 0}))
            self.addCleanup(a.stop)
            res = run_ctl(self, r.url(), reg, ["db-admin", "memory", "--out", out, "--timeout", "3"])
            self.assertEqual(res.returncode, 1 if want else 0, (bundles, res.stdout, res.stderr))
            self.assertEqual(len(replies), 1)

    def test_base64_is_read_as_buffer_from_reads_it(self):
        self.assertEqual(ctl._b64decode("YWI=YWI="), b"ab", "decoding stops at the first =")
        self.assertEqual(ctl._b64decode("YWJj"), b"abc")
        self.assertEqual(ctl._b64decode("YWJjA"), b"abc", "one stray character is not a byte")
        self.assertEqual(ctl._b64decode("YW Jj\n"), b"abc", "whitespace is skipped")
        self.assertEqual(ctl._b64decode("YWI"), b"ab", "no padding")
        self.assertEqual(ctl._b64decode("-_-_"), ctl._b64decode("+/+/"), "the URL alphabet too")

    def test_a_bundle_without_a_slug_is_matched_by_the_parts_that_have_none(self):
        d = tempfile.mkdtemp(prefix="drain-slug-")
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        tar = tar_with({"format": "agent-fabric-drain/1", "agent": "db-admin", "host": "h"})
        b64 = base64.b64encode(gzip.compress(tar)).decode()
        replies = [{"from": "h/db-admin", "data": {"memory": {"status": "ok", "bundles": [
            {"working_copy": "/h/db-admin/projects/gzapp", "files": 1, "status": "ok", "sha256": hashlib.sha256(tar).hexdigest(), "parts": 1}]}}}]
        parts = {"h/db-admin": {ctl.part_key("h/db-admin", {"part": 1}): {"part": 1, "parts": 1, "chunk": b64}}}
        ctl.write_bundles(d, placed("db-admin"), replies, parts)
        self.assertEqual(replies[0]["data"]["memory"]["bundles"][0]["status"], "ok")


class Bundles(unittest.TestCase):
    def scratch(self, prefix: str) -> str:
        d = tempfile.mkdtemp(prefix=prefix)
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        return d

    # The bundles a drain answers with, put back together: by slug and part,
    # gunzipped, checked against the sha the report named, written under the
    # login; anything short, corrupt or wrong-sha is a status, not a file.
    def test_write_bundles_the_projects_roots_bundle_and_the_checkouts_are_two_files_a_second_for_one_file_is_refused(self):
        out = self.scratch("drain-root-")
        tar = tar_with({"format": "agent-fabric-drain/1", "agent": "db-admin", "host": "h"})
        sha = hashlib.sha256(tar).hexdigest()
        b64 = base64.b64encode(gzip.compress(tar)).decode()
        wc = "/h/db-admin/projects/agent-fabric"

        def bundle(slug, **over):
            return {"slug": slug, "working_copy": wc, "files": 1, "status": "ok", "bytes": len(tar), "sha256": sha, "parts": 1, **over}
        expected = placed("db-admin")
        replies = [{"from": "h/db-admin", "data": {"memory": {"status": "ok", "bundles": [bundle("s-fabric"), bundle("s-root", projects_root=True), bundle("s-again")]}}}]
        parts = {"h/db-admin": {ctl.part_key("h/db-admin", {"slug": s, "part": 1}): {"slug": s, "part": 1, "parts": 1, "chunk": b64} for s in ("s-fabric", "s-root", "s-again")}}
        ctl.write_bundles(out, expected, replies, parts)
        fabric, root, again = replies[0]["data"]["memory"]["bundles"]
        self.assertEqual(fabric["written"], os.path.join(out, "db-admin", "agent-fabric.tar"))
        self.assertEqual(root["written"], os.path.join(out, "db-admin", "agent-fabric-projects-root.tar"))
        self.assertEqual((again["status"], again["written"]), ("duplicate-target", None))
        self.assertEqual(sorted(os.listdir(os.path.join(out, "db-admin"))), ["agent-fabric-projects-root.tar", "agent-fabric.tar"])

    def test_write_bundles_a_part_numbered_wrong_is_incomplete_though_the_count_is_right(self):
        out = self.scratch("drain-gap-")
        tar = tar_with({"format": "agent-fabric-drain/1", "agent": "db-admin", "host": "h"})
        b64 = base64.b64encode(gzip.compress(tar)).decode()
        half = len(b64) // 2
        replies = [{"from": "h/db-admin", "data": {"memory": {"status": "ok", "bundles": [
            {"slug": "s", "working_copy": "/h/db-admin/projects/gzapp", "files": 1, "status": "ok", "sha256": hashlib.sha256(tar).hexdigest(), "parts": 2}]}}}]
        parts = {"h/db-admin": {ctl.part_key("h/db-admin", {"slug": "s", "part": n}): {"slug": "s", "part": n, "parts": 2, "chunk": c} for n, c in ((1, b64[:half]), (3, b64[half:]))}}
        ctl.write_bundles(out, placed("db-admin"), replies, parts)
        self.assertEqual(replies[0]["data"]["memory"]["bundles"][0]["status"], "incomplete")
        self.assertFalse(os.path.exists(os.path.join(out, "db-admin", "gzapp.tar")))

    def test_write_bundles_forged_parts_and_bundles_are_statuses_never_a_crash(self):
        out = self.scratch("drain-forged-")
        tar = tar_with({"format": "agent-fabric-drain/1", "agent": "db-admin", "host": "h"})
        b64 = base64.b64encode(gzip.compress(tar)).decode()
        unpadded = b64.rstrip("=")
        sha = hashlib.sha256(tar).hexdigest()

        def b(slug, **over):
            return {"slug": slug, "working_copy": f"/h/db-admin/projects/{slug}", "files": 1, "status": "ok", "sha256": sha, "parts": 1, **over}
        replies = [{"from": "h/db-admin", "data": {"memory": {"status": "ok", "bundles": [
            b("mixed", parts=2), b("plain"), "x", 5, b("bool", parts=True), b("slash", working_copy="/h/db-admin/projects/slash/"), b("unpadded")]}}}]

        def part(slug, n, chunk, parts=1):
            return {"slug": slug, "part": n, "parts": parts, "chunk": chunk}
        parts = {"h/db-admin": {
            "k1": part("mixed", 1, b64[:5], 2), "k2": part("mixed", "2", b64[5:], 2), "k3": 5, "k4": part("plain", 1, b64),
            "k5": part("bool", True, b64), "k6": part("slash", 1, b64), "k7": part("unpadded", 1, unpadded)}}
        ctl.write_bundles(out, placed("db-admin"), replies, parts)
        st = {x["slug"]: x["status"] for x in replies[0]["data"]["memory"]["bundles"] if isinstance(x, dict)}
        self.assertEqual(st["mixed"], "incomplete", "parts numbered 1 and \"2\" are not 1 and 2")
        self.assertEqual(st["bool"], "incomplete", "true is not part 1, nor a count of 1")
        self.assertEqual((st["slash"], st["unpadded"]), ("ok", "ok"))
        self.assertEqual(sorted(os.listdir(os.path.join(out, "db-admin"))), ["plain.tar", "slash.tar", "unpadded.tar"], "a trailing separator does not name a bundle .tar; base64 without its padding is read")

    def test_write_bundles_parts_are_ordered_by_number_not_by_text(self):
        out = self.scratch("drain-ten-")
        tar = tar_with({"format": "agent-fabric-drain/1", "agent": "db-admin", "host": "h"}, 6000)
        b64 = base64.b64encode(gzip.compress(tar)).decode()
        size = -(-len(b64) // 10)
        chunks = [b64[i * size:(i + 1) * size] for i in range(10)]
        replies = [{"from": "h/db-admin", "data": {"memory": {"status": "ok", "bundles": [
            {"slug": "s", "working_copy": "/h/db-admin/projects/gzapp", "files": 1, "status": "ok", "sha256": hashlib.sha256(tar).hexdigest(), "parts": 10}]}}}]
        order = [10, 2, 9, 1, 3, 8, 4, 7, 5, 6]   # on the wire, as text they sort 1, 10, 2, 3, ...
        parts = {"h/db-admin": {ctl.part_key("h/db-admin", {"slug": "s", "part": n}): {"slug": "s", "part": n, "parts": 10, "chunk": chunks[n - 1]} for n in order}}
        ctl.write_bundles(out, placed("db-admin"), replies, parts)
        self.assertEqual(replies[0]["data"]["memory"]["bundles"][0]["status"], "ok")
        with open(os.path.join(out, "db-admin", "gzapp.tar"), "rb") as fh:
            self.assertEqual(fh.read(), tar)

    def test_write_bundles_makes_every_directory_it_creates_private(self):
        base = self.scratch("drain-new-")
        out = os.path.join(base, "not", "yet", "there")
        tar = tar_with({"format": "agent-fabric-drain/1", "agent": "db-admin", "host": "h"})
        b64 = base64.b64encode(gzip.compress(tar)).decode()
        replies = [{"from": "h/db-admin", "data": {"memory": {"status": "ok", "bundles": [
            {"slug": "s", "working_copy": "/h/db-admin/projects/gzapp", "files": 1, "status": "ok", "sha256": hashlib.sha256(tar).hexdigest(), "parts": 1}]}}}]
        parts = {"h/db-admin": {ctl.part_key("h/db-admin", {"slug": "s", "part": 1}): {"slug": "s", "part": 1, "parts": 1, "chunk": b64}}}
        ctl.write_bundles(out, placed("db-admin"), replies, parts)
        self.assertEqual(replies[0]["data"]["memory"]["bundles"][0]["status"], "ok")
        for d in (os.path.join(base, "not"), os.path.join(base, "not", "yet"), out, os.path.join(out, "db-admin")):
            self.assertEqual(stat.S_IMODE(os.stat(d).st_mode), 0o700, d)   # a drain is other people's memory: no directory of it is group- or world-readable

    def test_write_bundles_reassembly_and_the_three_ways_a_bundle_is_refused(self):
        out = self.scratch("drain-out-")
        tar = tar_with({"format": "agent-fabric-drain/1", "agent": "db-admin", "host": "h"})
        sha = hashlib.sha256(tar).hexdigest()
        self.assertEqual(ctl.manifest_agent(tar), "db-admin")
        self.assertIsNone(ctl.manifest_agent(os.urandom(2000)))
        b64 = base64.b64encode(gzip.compress(tar)).decode()
        cut = -(-len(b64) // 2)
        chunks = [b64[:cut], b64[cut:]]

        def bundle(slug, wc, **over):
            return {"slug": slug, "working_copy": wc, "files": 2, "status": "ok", "bytes": len(tar), "sha256": sha, "parts": 2, **over}
        expected = placed("db-admin", "web-dev-01", "silent")
        replies = [
            {"from": "h/db-admin", "data": {"memory": {"status": "ok", "bundles": [
                bundle("s-a", "/h/db-admin/projects/gzapp"), bundle("s-b", "/h/db-admin/projects/other", sha256="not-the-sha"),
                bundle("s-c", "/h/db-admin/projects/short"), {"slug": "s-d", "files": 1, "status": "no-working-copy"}]}}},
            {"from": "h/web-dev-01", "data": {"memory": {"status": "ok", "bundles": [bundle("s-e", "/h/web-dev-01/projects/gzapp")]}}}]

        def as_map(frm, lst):
            m: dict = {}
            for p in lst:
                m.setdefault(ctl.part_key(frm, p), p)
            return m
        parts = {"h/db-admin": as_map("h/db-admin", [
                     {"slug": "s-b", "part": 1, "parts": 2, "chunk": chunks[0]}, {"slug": "s-a", "part": 2, "parts": 2, "chunk": chunks[1]},
                     {"slug": "s-b", "part": 2, "parts": 2, "chunk": chunks[1]}, {"slug": "s-a", "part": 1, "parts": 2, "chunk": chunks[0]},
                     {"slug": "s-a", "part": 1, "parts": 2, "chunk": "a replayed copy of part 1"}, {"slug": "s-c", "part": 1, "parts": 2, "chunk": chunks[0]}]),
                 "h/web-dev-01": as_map("h/web-dev-01", [
                     {"slug": "s-e", "part": 1, "parts": 2, "chunk": "not base64 of a gzip!!"}, {"slug": "s-e", "part": 2, "parts": 2, "chunk": ""},
                     {"slug": "s-f", "part": 1, "parts": 2, "chunk": chunks[0]}, {"slug": "s-f", "part": 2, "parts": 2, "chunk": chunks[1]}])}
        replies[1]["data"]["memory"]["bundles"].append(bundle("s-f", "/h/web-dev-01/projects/gzapp2"))   # a bundle whose manifest says db-admin, under web-dev-01's name
        ctl.write_bundles(out, expected, replies, parts)
        a, b, c, d = replies[0]["data"]["memory"]["bundles"]
        self.assertEqual(a["status"], "ok")
        self.assertEqual(a["written"], os.path.join(out, "db-admin", "gzapp.tar"))
        with open(a["written"], "rb") as fh:
            self.assertEqual(fh.read(), tar, "parts out of order on the wire, a replayed one ignored, in order in the file")
        self.assertEqual(stat.S_IMODE(os.stat(a["written"]).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(out, "db-admin")).st_mode), 0o700)
        # A tree an earlier drain left world-readable is tightened on the next write, not kept.
        os.chmod(a["written"], 0o644)
        os.chmod(os.path.join(out, "db-admin"), 0o755)
        a["status"] = "ok"
        del a["written"]
        ctl.write_bundles(out, expected, replies, parts)
        self.assertEqual(stat.S_IMODE(os.stat(a["written"]).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(out, "db-admin")).st_mode), 0o700)
        self.assertEqual((b["status"], c["status"], d["status"]), ("sha-mismatch", "incomplete", "no-working-copy"))
        self.assertEqual(replies[1]["data"]["memory"]["bundles"][0]["status"], "unreadable")
        self.assertEqual(replies[1]["data"]["memory"]["bundles"][1]["status"], "wrong-agent")
        self.assertEqual(replies[1]["data"]["memory"]["bundles"][1]["manifest_agent"], "db-admin")
        self.assertEqual(os.listdir(os.path.join(out, "db-admin")), ["gzapp.tar"], "a refused bundle leaves no file")
        self.assertFalse(os.path.exists(os.path.join(out, "web-dev-01")) or os.path.exists(os.path.join(out, "silent")))
        t = ctl.table("memory", ctl.rows(expected, replies))
        self.assertRegex(t, r"db-admin\s+ok\s+gzapp\s+2 memories\s+ok -> .*gzapp\.tar")
        self.assertRegex(t, r"db-admin\s+ok\s+other\s+2 memories\s+sha-mismatch")
        self.assertRegex(t, r"web-dev-01\s+ok\s+gzapp2\s+2 memories\s+wrong-agent: manifest names db-admin")
        failed = ctl.table("memory", ctl.rows(expected, [
            {"from": "h/silent", "data": {"memory": {"status": "failed", "error": "boom"}}},
            {"from": "h/db-admin", "data": {"memory": {"status": "ok", "bundles": [
                {"slug": "x", "working_copy": "/h/db-admin/projects/gzapp", "files": 3, "status": "harvest-failed",
                 "error": "harvest_memory: refusing rather than guessing where these belong:\n  leaky.md: carries a credential by shape"}]}}}]))
        self.assertRegex(failed, r"silent\s+ok\s+memory failed: boom")
        self.assertRegex(failed, r"db-admin\s+ok\s+gzapp\s+3 memories\s+harvest-failed: .*leaky\.md: carries a credential by shape")
        self.assertRegex(t, r"db-admin\s+ok\s+s-d\s+1 memories\s+no-working-copy")
        self.assertRegex(t, r"silent\s+no answer")
        self.assertRegex(ctl.table("memory", ctl.rows(expected, [{"from": "h/silent", "data": {"memory": {"status": "ok", "bundles": []}}}])), r"silent\s+ok\s+no memory")
        root_row = ctl.table("memory", ctl.rows(expected, [{"from": "h/db-admin", "data": {"memory": {"status": "ok", "bundles": [
            {"slug": "-h-db-admin-projects", "working_copy": "/h/db-admin/projects/agent-fabric", "projects_root": True, "files": 2, "status": "harvest-failed", "error": "x"}]}}}]))
        self.assertRegex(root_row, r"db-admin\s+ok\s+agent-fabric \(projects root\)\s+2 memories", "the projects root's memory is named as such")


CTL = os.path.join(HERE, "tools", "fabric", "control", "ctl.py")


class Relay:
    """A fake relay, in the shape the real one answers: /api/messages (since_id
    -> the rows after it, or the warning when it is not there) and /api/send."""

    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.hits: list[str] = []
        self.seq = 0
        self.lock = threading.Lock()
        relay = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_a):
                pass

            def _json(self, obj, status=200):
                body = json.dumps(obj).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                import urllib.parse as up
                u = up.urlsplit(self.path)
                q = dict(up.parse_qsl(u.query))
                with relay.lock:
                    relay.hits.append(u.path + ("?" + u.query if u.query else ""))
                    if u.path == "/api/messages":
                        since = q.get("since_id")
                        ids = [r["id"] for r in relay.rows]
                        i = ids.index(since) if since in ids else -1
                        if since and i < 0:
                            return self._json({"messages": [], "warning": "since_id_not_found"})
                        return self._json({"messages": relay.rows[i + 1:] if since else list(relay.rows)})
                self._json({}, 404)

            def do_POST(self):
                n = int(self.headers.get("content-length") or 0)
                body = self.rfile.read(n)
                with relay.lock:
                    relay.hits.append(self.path)
                if self.path == "/api/send":
                    j = json.loads(body)
                    r = relay.add(j["sender"], j["content"])
                    return self._json({"seq": r["seq"], "id": r["id"]})
                self._json({}, 404)
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def add(self, sender: str, content: str) -> dict:
        with self.lock:
            self.seq += 1
            r = {"seq": self.seq, "id": f"id-{self.seq}", "sender": sender, "content": content, "timestamp": "T"}
            self.rows.append(r)
            return r

    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def request(self) -> dict | None:
        """The first request record posted."""
        with self.lock:
            for r in self.rows:
                try:
                    if json.loads(r["content"]).get("kind") == "request":
                        return json.loads(r["content"])
                except ValueError:
                    continue
        return None


def run_ctl(tc: unittest.TestCase, url: str, registry: str, args: list[str], extra_env: dict | None = None, timeout: float = 120) -> subprocess.CompletedProcess:
    home = tempfile.mkdtemp(prefix="ctl-home-")
    tc.addCleanup(lambda: __import__("shutil").rmtree(home, ignore_errors=True))
    # A fresh environment does not inherit the module's FABRIC_CONTROL_CARRIER pin: these cases read the fake relay, and
    # the committed control_carrier names InterWeave alone (ADR-029 A 2026-12-02). A case for another carrier passes it.
    env = {"PATH": os.environ["PATH"], "HOME": home, "CLAUDE_BRIDGE_URL": url, "CLAUDE_BRIDGE_AUTH_TOKEN": "tok", "FABRIC_CONTROL_CHANNEL": "test:control",
           "AGENT_FABRIC_HOSTS_REGISTRY": registry, "FABRIC_CONTROL_CARRIER": "relay", **(extra_env or {})}
    return subprocess.run([sys.executable, CTL, *args], capture_output=True, text=True, env=env, timeout=timeout, stdin=subprocess.DEVNULL, check=False)


def after(delay: float, fn) -> threading.Timer:
    t = threading.Timer(delay, fn)
    t.daemon = True
    t.start()
    return t


ME = _whoami()
H = ME["host"]


def registry_file(tc: unittest.TestCase, operator: str | None = None) -> str:
    """The placements live on THIS host with THIS login as its operator, whatever
    they are (CI runs as runner): fabric-ctl refuses to send as a non-operator."""
    d = tempfile.mkdtemp(prefix="reg-")
    tc.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
    f = os.path.join(d, "registry.json")
    with open(f, "w") as fh:
        json.dump({"hosts": {H: {"operator": operator or ME["agent"]}}, "placement": {"db-admin": H, "web-dev-01": H, "edge-hosting": H}}, fh)
    return f


class Answering:
    """A responder that waits for the request on the relay and answers it once."""

    def __init__(self, relay: Relay, respond) -> None:
        self.relay, self.respond, self.done = relay, respond, False
        self.timer: threading.Timer | None = None
        self.arm()

    def arm(self) -> None:
        self.done = False
        self.timer = after(0.05, self.poll)

    def poll(self) -> None:
        if self.done:
            return
        req = self.relay.request()
        if req is None:
            self.timer = after(0.05, self.poll)
            return
        self.done = True
        self.respond(req["id"])

    def stop(self) -> None:
        self.done = True


def reply_record(relay: Relay, from_: str, rid: str, op: str, data: dict, **more) -> None:
    relay.add(from_, json.dumps({"v": 1, "kind": "reply", "id": "r-" + os.urandom(4).hex(), "in_reply_to": rid, "from": from_, "op": op, "ok": True, "data": data, **more}))


class Commands(unittest.TestCase):
    def setUp(self) -> None:
        self.relay = Relay()
        self.addCleanup(self.relay.close)

    def test_fabric_ctl_all_usage_two_of_three_answer_table_a_no_answer_row_exit_1_json_one_line_each(self):
        r = self.relay
        reg = registry_file(self)

        def respond(rid: str) -> None:
            reply_record(r, f"{H}/db-admin", rid, "usage", {"usage": {"status": "ok", "five_hour": {"utilization": 4, "resets_at": "2026-09-17T10:50:00+00:00"},
                                                                       "seven_day": {"utilization": 14, "resets_at": "2026-09-21T16:00:00+00:00"}}})
            reply_record(r, f"{H}/web-dev-01", rid, "usage", {"usage": {"status": "no-credentials"}})
            r.add(f"{H}/edge-hosting", json.dumps({"v": 1, "kind": "reply", "id": "x", "in_reply_to": "someone-else", "from": f"{H}/edge-hosting", "op": "usage", "ok": True, "data": {}}))   # not our request
        a = Answering(r, respond)
        self.addCleanup(a.stop)
        out = run_ctl(self, r.url(), reg, ["all", "usage", "--timeout", "3"])
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertRegex(out.stdout, r"db-admin\s+ok\s+-\s+4%\s+2026-09-17T10:50\s+14%")
        self.assertRegex(out.stdout, r"web-dev-01\s+ok\s+-\s+no-credentials")
        self.assertRegex(out.stdout, r"edge-hosting\s+no answer")
        req = json.loads(r.rows[0]["content"])
        self.assertEqual((req["kind"], req["op"], req["to"]), ("request", "usage", "*"))
        self.assertRegex(req["from"], r"^[^/]+/[^/]+$", "from is this login's own address, whatever the login is (CI runs as runner)")
        self.assertFalse(any(h.startswith("/api/ack") or h.startswith("/api/wait") for h in r.hits), "history reads only, no cursor")
        reads = [h for h in r.hits if h.startswith("/api/messages")]
        self.assertTrue(reads and all("channel=test%3Acontrol" in h and "limit=500" in h and "full=1" in h and "since_id=id-1" in h for h in reads[:1]), reads)
        self.assertTrue(any("since_id=id-4" in h for h in reads), f"the cursor moves to the last record read: {reads}")
        j = run_ctl(self, r.url(), reg, ["db-admin", "ping", "--json", "--timeout", "1"])
        self.assertEqual(j.returncode, 1)
        self.assertEqual(json.loads(j.stdout.strip()), {"account": "db-admin", "host": H, "status": "no answer"})
        # Not the operator: refused before anything is posted.
        n = len(r.rows)
        no = run_ctl(self, r.url(), registry_file(self, "someone-else"), ["db-admin", "ping", "--timeout", "1"])
        self.assertEqual(no.returncode, 2, no.stderr)
        self.assertRegex(no.stderr, r"not a host operator")
        self.assertEqual(len(r.rows), n, "nothing was sent")
        # A registry that cannot be read leaves who is placed unknown: said so, nothing sent, and never "not a host operator".
        d = os.path.dirname(reg)
        bad = os.path.join(d, "notjson.json")
        with open(bad, "w") as fh:
            fh.write("{ not json")
        for label, path in (("missing", os.path.join(d, "absent.json")), ("unreadable", d), ("not JSON", bad)):
            un = run_ctl(self, r.url(), path, ["db-admin", "presence", "--timeout", "1"])
            self.assertEqual(un.returncode, 1, (label, un.stderr))
            self.assertIn("hosts registry could not be read", un.stderr, label)
            self.assertNotIn("not a host operator", un.stderr, label)
            self.assertEqual(len(r.rows), n, f"nothing was sent ({label})")
        # The relay lost the request (history cleared): said, and the run ends early.
        r.rows.clear()   # the earlier runs' records
        stop = threading.Event()

        def clear() -> None:
            if stop.is_set():
                return
            if any('"request"' in x["content"] for x in list(r.rows)):
                r.rows.clear()
                return
            after(0.02, clear)
        after(0.02, clear)
        self.addCleanup(stop.set)
        lost = run_ctl(self, r.url(), reg, ["db-admin", "ping", "--timeout", "5"])
        # Ended early, read from the run's own words rather than the clock (a
        # loaded host failed a 4 s bound): a run that kept reading after the
        # warning would see it again every half second until the timeout.
        self.assertEqual(lost.returncode, 1)
        self.assertEqual(len(re.findall(r"history cleared", lost.stderr)), 1, lost.stderr)

    def test_a_forged_reply_cannot_stop_the_run_or_the_table(self):
        r = self.relay
        reg = registry_file(self)

        def respond(rid: str) -> None:
            def raw(obj: dict) -> None:
                r.add("anyone", json.dumps({"v": 1, "kind": "reply", "in_reply_to": rid, **obj}))
            raw({"data": {"part": {"slug": "s", "part": 1, "parts": 1, "chunk": "x"}}})                # no `from`
            raw({"from": ["h/a"], "data": {"part": {"slug": "s", "part": 1}}})                         # an unhashable `from`
            raw({"from": {"a": 1}, "op": "ping", "data": {}})
            raw({"from": 5, "op": "ping", "data": {}})
            r.add("anyone", "not json at all")                                                          # a record that is no JSON
            r.add("anyone", json.dumps([1, 2]))                                                         # JSON that is no object
            reply_record(r, f"{H}/db-admin", rid, "ping", {})
        a = Answering(r, respond)
        self.addCleanup(a.stop)
        out = run_ctl(self, r.url(), reg, ["db-admin", "ping", "--timeout", "3"])
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        self.assertRegex(out.stdout, r"db-admin\s+ok")

    def test_a_reply_without_op_has_no_op_in_its_json_row(self):
        r = self.relay
        reg = registry_file(self)
        a = Answering(r, lambda rid: r.add(f"{H}/db-admin", json.dumps({"v": 1, "kind": "reply", "in_reply_to": rid, "from": f"{H}/db-admin", "data": {}})))
        self.addCleanup(a.stop)
        out = run_ctl(self, r.url(), reg, ["db-admin", "ping", "--json", "--timeout", "3"])
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("op", json.loads(out.stdout.strip()))

    def test_a_reply_from_an_account_that_was_not_asked_is_not_an_answer(self):
        r = self.relay
        reg = registry_file(self)

        def respond(rid: str) -> None:
            reply_record(r, f"{H}/web-dev-01", rid, "usage", {"usage": {"status": "ok"}})   # the right request id, from an account that was not asked
        a = Answering(r, respond)
        self.addCleanup(a.stop)
        out = run_ctl(self, r.url(), reg, ["db-admin", "usage", "--timeout", "1"])
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertRegex(out.stdout, r"db-admin\s+no answer")
        self.assertNotIn("web-dev-01", out.stdout)

    def test_a_memory_bundle_with_no_working_copy_is_not_a_failure_a_refused_one_is(self):
        r = self.relay
        reg = registry_file(self)
        out = tempfile.mkdtemp(prefix="drain-nwc-")
        self.addCleanup(lambda: __import__("shutil").rmtree(out, ignore_errors=True))
        frm = f"{H}/db-admin"
        a = Answering(r, lambda rid: reply_record(r, frm, rid, "memory", {"memory": {"status": "ok", "bundles": [{"slug": "x", "files": 0, "status": "no-working-copy"}]}, "parts": 0}))
        self.addCleanup(a.stop)
        ok = run_ctl(self, r.url(), reg, ["db-admin", "memory", "--out", out, "--timeout", "3"])
        self.assertEqual(ok.returncode, 0, ok.stderr + ok.stdout)
        r.rows.clear()
        a2 = Answering(r, lambda rid: reply_record(r, frm, rid, "memory", {"memory": {"status": "ok", "bundles": [{"slug": "x", "files": 1, "status": "harvest-failed", "error": "e"}]}, "parts": 0}))
        self.addCleanup(a2.stop)
        bad = run_ctl(self, r.url(), reg, ["db-admin", "memory", "--out", out, "--timeout", "3"])
        self.assertEqual(bad.returncode, 1, bad.stderr + bad.stdout)

    def test_fabric_ctl_memory_out_the_report_record_then_the_parts_the_tar_lands_under_the_login(self):
        r = self.relay
        reg = registry_file(self)
        tar = tar_with({"format": "agent-fabric-drain/1", "agent": "db-admin", "host": H}, 4000)
        sha = hashlib.sha256(tar).hexdigest()
        b64 = base64.b64encode(gzip.compress(tar)).decode()
        cut = -(-len(b64) // 3)
        chunks = [b64[:cut], b64[cut:2 * cut], b64[2 * cut:]]
        frm = f"{H}/db-admin"
        out = tempfile.mkdtemp(prefix="drain-")
        self.addCleanup(lambda: __import__("shutil").rmtree(out, ignore_errors=True))

        def full(rid: str) -> None:
            reply_record(r, frm, rid, "memory", {"memory": {"status": "ok", "bundles": [{
                "slug": "s-1", "working_copy": "/home/db-admin/projects/gzapp", "files": 7, "status": "ok", "bytes": len(tar), "gzip_bytes": 4100, "sha256": sha, "parts": 3,
                "report": {"claims": 5, "counts": {"in_scope": 7, "total": 7}, "needs_rendering": ["ka-a", "ka-b"], "skipped_no_roles_class": ["private"]}}]}, "parts": 3})
            reply_record(r, frm, rid, "memory", {"part": {"slug": "s-1", "part": 1, "parts": 3, "chunk": chunks[0]}})
            reply_record(r, frm, rid, "memory", {"part": {"slug": "s-1", "part": 1, "parts": 3, "chunk": "a replayed part 1 that says something else"}})   # replayed: not the second part, and the first record for a key wins

            def late() -> None:
                reply_record(r, frm, rid, "memory", {"part": {"slug": "s-1", "part": 2, "parts": 3, "chunk": chunks[1]}})
                reply_record(r, frm, rid, "memory", {"part": {"slug": "s-1", "part": 3, "parts": 3, "chunk": chunks[2]}})
            after(0.8, late)   # the last two parts arrive a moment later: the poll must keep going past the first record
        a = Answering(r, full)
        self.addCleanup(a.stop)
        res = run_ctl(self, r.url(), reg, ["db-admin", "memory", "--out", out, "--timeout", "8"])
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        self.assertEqual(json.loads(r.rows[0]["content"])["op"], "memory")
        file = os.path.join(out, "db-admin", "gzapp.tar")
        with open(file, "rb") as fh:
            self.assertEqual(fh.read(), tar)
        self.assertRegex(res.stdout, r"db-admin\s+ok\s+gzapp\s+7 memories\s+ok -> .*gzapp\.tar\s+5 claim\(s\), 0 from reflection, 2 need rendering, 1 skipped")
        # --json: the row carries the report and where the tar went, never a chunk
        r.rows.clear()
        a.arm()
        j = run_ctl(self, r.url(), reg, ["db-admin", "memory", "--out", out, "--json", "--timeout", "8"])
        self.assertEqual(j.returncode, 0, j.stderr)
        row = json.loads(j.stdout.strip())
        self.assertEqual(row["memory"]["bundles"][0]["written"], file)
        self.assertEqual(row["memory"]["bundles"][0]["report"]["needs_rendering"], ["ka-a", "ka-b"])
        self.assertNotIn(chunks[0][:40], j.stdout, "no chunk in the output")
        # One announced part never arrives: the run waits to its timeout, the bundle is incomplete, nothing is written, exit 1.
        __import__("shutil").rmtree(os.path.join(out, "db-admin"))
        r.rows.clear()

        def short(rid: str) -> None:
            reply_record(r, frm, rid, "memory", {"memory": {"status": "ok", "bundles": [{
                "slug": "s-1", "working_copy": "/home/db-admin/projects/gzapp", "files": 7, "status": "ok", "bytes": len(tar), "sha256": sha, "parts": 3, "report": None}]}, "parts": 3})
            reply_record(r, frm, rid, "memory", {"part": {"slug": "s-1", "part": 1, "parts": 3, "chunk": chunks[0]}})
            reply_record(r, frm, rid, "memory", {"part": {"slug": "s-1", "part": 3, "parts": 3, "chunk": chunks[2]}})
        a2 = Answering(r, short)
        self.addCleanup(a2.stop)
        s = run_ctl(self, r.url(), reg, ["db-admin", "memory", "--out", out, "--timeout", "2"])
        polls = [h for h in r.hits if h.startswith("/api/messages")]
        asks = sum(1 for x in r.rows if json.loads(x["content"]).get("kind") == "request")
        self.assertEqual(asks, 2, "the account short of a part is asked a second time (j336)")
        self.assertLess(len(polls), 12 * asks, f"a wait for a missing part sleeps between reads, it does not hammer the relay: {len(polls)} reads in {2 * asks} s")
        self.assertTrue(a2.done)
        self.assertEqual(s.returncode, 1, s.stderr + s.stdout)
        self.assertRegex(s.stdout, r"db-admin\s+ok\s+gzapp\s+7 memories\s+incomplete")
        self.assertFalse(os.path.exists(file), "nothing written for a short bundle")
        # A daemon whose whole memory section failed: the row says so and the exit code is 1, as for a refused bundle.
        r.rows.clear()
        a3 = Answering(r, lambda rid: reply_record(r, frm, rid, "memory", {"memory": {"status": "failed", "error": "boom"}, "parts": 0}))
        self.addCleanup(a3.stop)
        f = run_ctl(self, r.url(), reg, ["db-admin", "memory", "--out", out, "--timeout", "5"])
        self.assertEqual(f.returncode, 1, f.stderr + f.stdout)
        self.assertRegex(f.stdout, r"db-admin\s+ok\s+memory failed: boom")


class Operator:
    """The operator's own store as fabric-ctl reads it at signing time: a
    scratch keyring outside the scratch HOME (gpg treats GNUPGHOME equal to
    $HOME/.gnupg as the default and puts its agent's socket elsewhere) and a
    pass-layout store whose env/FABRIC_CONTROL_SIGNING_KEY.gpg, when a key is
    given, is encrypted to it. The keyring's agent is the caller's to end:
    done() at cleanup, so the run leaves no process it did not find."""

    def __init__(self, tc: unittest.TestCase, private_spec: str | None) -> None:
        self.gnupg = tempfile.mkdtemp(prefix="ctl-gnupg-")
        self.store = tempfile.mkdtemp(prefix="ctl-store-")
        tc.addCleanup(self.done)
        self.env = {"GNUPGHOME": self.gnupg, "AGENT_FABRIC_SECRET_STORE": self.store}
        self._gpg(["--quick-gen-key", "operator <operator@agents.agent-fabric>", "future-default", "default", "never"])
        os.mkdir(os.path.join(self.store, "env"))
        if private_spec:
            self._gpg(["--trust-model", "always", "-r", "operator@agents.agent-fabric", "--output",
                       os.path.join(self.store, "env", "FABRIC_CONTROL_SIGNING_KEY.gpg"), "--encrypt"], private_spec.encode())

    def _gpg(self, args: list[str], data: bytes | None = None) -> bytes:
        r = subprocess.run(["gpg", "--batch", "--yes", "--no-tty", "--pinentry-mode", "loopback", "--passphrase", "", *args], input=data,
                           capture_output=True, timeout=60, env={**os.environ, "GNUPGHOME": self.gnupg}, check=False)
        if r.returncode != 0:
            raise RuntimeError(f"gpg {args[0]}: {r.stderr.decode(errors='replace')}")
        return r.stdout

    def done(self) -> None:
        subprocess.run(["gpgconf", "--homedir", self.gnupg, "--kill", "all"], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=False)
        for d in (self.gnupg, self.store):
            __import__("shutil").rmtree(d, ignore_errors=True)


class Said:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def __call__(self, m: str) -> None:
        self.lines.append(m)

    def text(self) -> str:
        return "\n".join(self.lines)


class Actions(unittest.TestCase):
    def test_accounts_one_row_per_observed_claude_account_the_observer_named_none_observed_is_said(self):
        expected = placed("user", "db-admin", "web-dev-01")
        limits = [{"kind": "session", "percent": 11, "resets_at": "2026-09-24T18:49:59Z"}, {"kind": "weekly_all", "percent": 83, "resets_at": "2026-09-28T15:59:59Z"},
                  {"kind": "weekly_scoped", "percent": 86, "resets_at": "2026-09-28T15:59:59Z", "model": "Opus"}]
        rs = ctl.rows(expected, [
            reply("user", "accounts", {"accounts": {"status": "ok", "accounts": [
                {"slug": "claude-a", "email": "a@example.org", "status": "ok", "limits": limits, "read_at": "2026-09-24T20:00:00Z"},
                {"slug": "claude-b", "email": None, "status": "not-signed-in", "read_at": "2026-09-24T20:00:00Z"}]}}),
            reply("db-admin", "accounts", {"accounts": {"status": "none"}})])
        t = ctl.table("accounts", rs).split("\n")
        self.assertEqual(len(t), 4, "\n".join(t))
        self.assertRegex(t[1], r"^a@example\.org\s+ok\s+11% 2026-09-24T18:49\s+83% 2026-09-28T15:59\s+86% 2026-09-28T15:59 Opus\s+2026-09-24T20:00\s+user$")
        self.assertRegex(t[2], r"^claude-b\s+not-signed-in\s", "an account with no email yet is named by its slug, its state said")
        silent = ctl.table("accounts", ctl.rows(expected, []))
        self.assertNotRegex(silent, r"no Claude account is observed", 'nobody answered is not "nothing is observed"')
        self.assertRegex(silent, r"no answer\s+\(user\)", "a login that did not answer is a row saying so")
        self.assertRegex(ctl.table("accounts", ctl.rows(expected, [reply("db-admin", "accounts", {"accounts": {"status": "none"}})])),
                         r"no Claude account is observed", "said only when a daemon answered none")
        self.assertEqual(ctl.parse_args(["user", "accounts"])["timeout"], 300, "a first read runs the harness per account")

    def test_upgrade_the_word_after_it_is_the_piece_version_is_digits_one_row_per_account_with_from_to_and_the_session(self):
        a = ctl.parse_args(["all", "upgrade", "claude"])
        self.assertEqual([a["targets"], a["op"], a["piece"], a["version"], a["timeout"]], [["all"], "upgrade", "claude", None, UPGRADE_BUDGET_S])
        self.assertGreater(UPGRADE_BUDGET_S, ACTION_TTL_MAX_S, "a queued fleet upgrade outlasts the action's acceptance window; the wait is for replies, not the TTL")
        self.assertEqual(ctl.parse_args(["db-admin", "web-dev-01", "upgrade", "claude", "--version=2.1.282"])["version"], "2.1.282")
        self.assertEqual(ctl.parse_args(["db-admin", "web-dev-01", "upgrade", "claude"])["targets"], ["db-admin", "web-dev-01"], "the piece is not a login")
        for argv, pattern in ((["all", "upgrade"], "upgrade takes a piece: claude"), (["all", "upgrade", "kernel"], "upgrade takes a piece: claude, fabric"),
                              (["all", "upgrade", "claude", "--version", "latest"], "digits"), (["all", "status", "--version", "2.1.282"], "with upgrade and gateway-install only")):
            with self.assertRaisesRegex(ctl.CtlError, pattern):
                ctl.parse_args(argv)
        expected = placed("db-admin", "web-dev-01", "user")

        def up(login, **u):
            return reply(login, "upgrade", {"upgrade": u})
        t = ctl.table("upgrade", ctl.rows(expected, [
            up("db-admin", status="upgraded", **{"from": "2.1.280"}, to="2.1.281", session="restarting"),
            up("web-dev-01", status="failed", **{"from": "2.1.280"}, to="2.1.281", session="none", reason="claude install 2.1.281: network")])).split("\n")
        self.assertRegex(t[1], r"^db-admin\s+upgraded\s+2\.1\.280 → 2\.1\.281\s+restarting$")
        self.assertRegex(t[2], r"^web-dev-01\s+failed\s+2\.1\.280 → 2\.1\.281\s+none\s+claude install 2\.1\.281: network$")
        self.assertRegex(t[3], r"^user\s+no answer$")
        busy = ctl.table("upgrade", ctl.rows(expected[:1], [up("db-admin", status="busy", note="an upgrade is already running on this account")])).split("\n")
        self.assertRegex(busy[1], r"^db-admin\s+busy\s.*an upgrade is already running on this account$", "a busy row shows its note")
        bare = ctl.table("upgrade", ctl.rows(expected[:1], [up("db-admin", **{"from": "2.1.280"}, to="2.1.281")])).split("\n")
        self.assertRegex(bare[1], r"^db-admin\s+no status\s+2\.1\.280 → 2\.1\.281", 'a reply with no status says so, never "undefined"')
        settings = ctl.table("upgrade", ctl.rows(expected[:2], [
            up("db-admin", status="upgraded", **{"from": "2.1.282"}, to="2.1.285", session="none", settings="refreshed"),
            up("web-dev-01", status="upgraded", **{"from": "2.1.282"}, to="2.1.285", session="none", reason="r", settings="not refreshed: defaults unreadable")])).split("\n")
        self.assertRegex(settings[1], r"\snone\s+settings refreshed$", "the settings refresh is in the row")
        self.assertRegex(settings[2], r"\snone\s+r; settings not refreshed: defaults unreadable$", "…after the reason, and a failed one says why")
        roster = ctl.table("upgrade", ctl.rows(expected[:2], [
            up("db-admin", status="upgraded", piece="fabric", **{"from": "a1", "to": "b2"}, session="none", roster="re-rendered",
               note="the control agent restarts on the new code after this reply"),
            up("web-dev-01", status="upgraded", **{"from": "a1", "to": "b2"}, session="none")])).split("\n")
        self.assertRegex(roster[1], r"after this reply; roster re-rendered$", "a re-render that ran is in the row")
        self.assertNotRegex(roster[2], r"roster", "no roster word when the reply has none")
        failed = ctl.table("upgrade", ctl.rows(expected[:1], [
            up("db-admin", status="failed", **{"from": "a1", "to": "b2"}, session="none", roster="failed (restarting x exited 1)",
               reason="roster: failed (restarting x exited 1)")])).split("\n")
        self.assertEqual(failed[1].count("restarting x exited 1"), 1, "a failed roster step is said once, in the reason")
        self.assertNotIn("re-rendered", failed[1], "a failed roster step is never shown as re-rendered")

    def test_jobs_add_listed_is_a_success_row_and_not_a_failed_action(self):
        # jobs-add answers "listed" when the title names a REQUEST the list already holds (one request, one job):
        # nothing failed, so the run exits 0 as for "added".
        r = reply("db-admin", "jobs-add", {"jobs-add": {"status": "listed", "job": "j4 queued normal x: s"}})
        row = ctl.table("jobs-add", ctl.rows(placed("db-admin"), [r])).split("\n")
        self.assertRegex(row[0], r"^db-admin\s+listed\s+j4 queued", "the row names the job it found")
        self.assertIn("listed", ctl.ACTION_OK["jobs-add"], "a listed answer is not a failed action")
        self.assertIn("added", ctl.ACTION_OK["jobs-add"], "the control: an added answer still is not")
        self.assertNotIn("refused", ctl.ACTION_OK["jobs-add"], "the control: a refusal still fails the run")

    def test_upgrade_fabric_no_version_its_own_wait_a_current_row_names_main_the_commit_sent_is_origin_main_never_head(self):
        a = ctl.parse_args(["all", "upgrade", "fabric"])
        self.assertEqual([a["piece"], a["timeout"]], ["fabric", FABRIC_UPGRADE_BUDGET_S + CARRIER_RESTART_BUDGET_S + CARRIER_RERENDER_BUDGET_S + CARRIER_PLUGIN_BUDGET_S])
        with self.assertRaisesRegex(ctl.CtlError, "takes no --version"):
            ctl.parse_args(["all", "upgrade", "fabric", "--version", "2.1.282"])
        expected = placed("db-admin", "web-dev-01")

        def up(login, **u):
            return reply(login, "upgrade", {"upgrade": u})
        t = ctl.table("upgrade", ctl.rows(expected, [
            up("db-admin", status="current", piece="fabric", **{"from": "188ed8b"}, to="188ed8b", session="none"),
            up("web-dev-01", status="refused", piece="fabric", **{"from": "057b5fc"}, session="none", reason="the checkout is on x, not main; not moved")])).split("\n")
        self.assertRegex(t[1], r"^db-admin\s+current\s+188ed8b \(main\)\s+none$")
        self.assertRegex(t[2], r"^web-dev-01\s+refused\s+057b5fc → -\s+none\s+the checkout is on x, not main; not moved$")
        calls = []

        def run(cmd, **kw):
            calls.append(" ".join(cmd[3:]))
            return subprocess.CompletedProcess(cmd, 0, ("c" * 40 + "\n") if cmd[3] == "rev-parse" else "", "")
        self.assertEqual(ctl.origin_main("/fabric", run), "c" * 40)
        self.assertEqual(calls, ["fetch -q origin main", "rev-parse origin/main"])

        def offline(cmd, **kw):
            raise subprocess.CalledProcessError(1, cmd)
        self.assertIsNone(ctl.origin_main("/fabric", offline), "a failed fetch sends nothing")

    def test_keygen_the_private_half_goes_into_the_store_on_stdin_and_nowhere_else_the_public_half_into_operator_key_an_existing_key_is_kept(self):
        d = tempfile.mkdtemp(prefix="ctl-keygen-")
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        reg = os.path.join(d, "registry.json")
        with open(reg, "w") as fh:
            json.dump({"hosts": {"h": {"operator": "user"}}, "placement": {}}, fh)
        calls = []

        def run(cmd, **kw):
            calls.append({"cmd": cmd, "input": kw.get("input"), "kw": kw})
            return subprocess.CompletedProcess(cmd, 0, "", "")
        say = Said()
        self.assertEqual(ctl.keygen({"force": False}, registry=reg, run=run, who={"host": "h", "agent": "web-dev-01"}, out=say, err=say), 2, "only the host operator makes the key")
        self.assertEqual(ctl.keygen({"force": False}, registry=reg, run=run, who={"host": "h", "agent": "user"}, out=say, err=say), 0)
        self.assertEqual(len(calls), 1, "one call: the store")
        s = calls[0]
        self.assertRegex(s["cmd"][0], r"bin/fabric-secrets$")
        self.assertEqual(s["cmd"][1:], ["store", "set", "--managed", "FABRIC_CONTROL_SIGNING_KEY"], "a managed name, on purpose (secretstore/reserved.py)")
        self.assertTrue(private_key_from(s["input"]), "a usable private key went to the store on stdin")
        self.assertFalse(any("pkcs8" in a for a in s["cmd"]), "never on the command line")
        self.assertNotIn(s["input"][14:40], say.text(), "never printed")
        self.assertTrue(any("next: commit the registry change" in l for l in say.lines) and "fabric-secrets sync" not in say.text(),
                        "the next step is the registry commit alone: sync no longer carries the key (review of #96)")
        with open(reg) as fh:
            saved = json.load(fh)["hosts"]["h"]["operator_key"]
        self.assertTrue(public_key_from(saved), "the public half is in the registry")
        self.assertEqual(ctl.keygen({"force": False}, registry=reg, run=run, who={"host": "h", "agent": "user"}, out=Said(), err=Said()), 2, "a registered key is kept")
        with open(reg) as fh:
            self.assertEqual(json.load(fh)["hosts"]["h"]["operator_key"], saved)

    def test_fabric_ctl_upgrade_the_coordinators_pin_travels_in_the_signed_request_no_key_in_the_store_nothing_is_sent(self):
        r = Relay()
        self.addCleanup(r.close)
        k = generate_operator_key()
        with_key, without = Operator(self, k["privateKeySpec"]), Operator(self, None)
        reg = registry_file(self)
        # The environment's key, valid and someone else's, is set on every run:
        # a signature by it, or a run that sends with it, is the leak back.
        env_key = generate_operator_key()

        def run_key(held: Operator, args: list[str]):
            return run_ctl(self, r.url(), reg, args, {"FABRIC_CONTROL_SIGNING_KEY": env_key["privateKeySpec"], **held.env})
        none = run_key(without, ["db-admin", "upgrade", "claude", "--timeout", "1"])
        self.assertEqual(none.returncode, 3, none.stderr)
        self.assertEqual(none.stderr, "fabric-ctl: no FABRIC_CONTROL_SIGNING_KEY in this login's store — fabric-ctl keygen makes it — an action is signed or not sent\n", "one line, naming keygen")
        self.assertEqual(len(r.rows), 0, "nothing was sent: the key in the environment is not read")
        sent = run_key(with_key, ["db-admin", "upgrade", "claude", "--timeout", "1"])
        req = json.loads(r.rows[0]["content"])
        self.assertFalse(verify_request(req, public_key_from(env_key["publicKeySpec"])), "not signed with the environment's key")
        self.assertEqual(req["args"], {"piece": "claude", "version": pinned_version(ctl.FABRIC_ROOT)}, "one command, one version: the pin is named, not left to each account")
        self.assertRegex(req["args"]["version"], r"^\d+\.\d+\.\d+$")
        self.assertTrue(verify_request(req, public_key_from(k["publicKeySpec"])), "signed, over the version too")
        self.assertTrue(k["privateKeySpec"][20:50] not in sent.stderr and k["privateKeySpec"][20:50] not in sent.stdout)
        run_key(with_key, ["db-admin", "upgrade", "claude", "--version", "2.1.279", "--timeout", "1"])
        self.assertEqual(json.loads(r.rows[-1]["content"])["args"]["version"], "2.1.279", "--version overrides the pin")

    def test_signing_key_each_way_the_store_can_fail_is_its_own_line_none_carries_a_value(self):
        self.assertEqual(ctl.store_dir({"AGENT_FABRIC_SECRET_STORE": "/s"}, "/h"), "/s")
        self.assertEqual(ctl.store_dir({"AGENT_FABRIC_SECRET_STORE": ""}, "/h"), "/h/.local/share/agent-fabric/secrets", "empty is unset, as in secret_store.py")
        d = tempfile.mkdtemp(prefix="ctl-sk-")
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        self.assertRegex(ctl.signing_key(os.path.join(d, "none"))["error"], r"^no secret store at .*none \(fabric-secrets store init\)$")
        os.mkdir(os.path.join(d, "env"))
        self.assertRegex(ctl.signing_key(d)["error"], r"fabric-ctl keygen makes it$", "a store without the entry names keygen")
        gpg = os.path.join(d, "env", "FABRIC_CONTROL_SIGNING_KEY.gpg")
        with open(gpg, "w") as fh:
            fh.write("ciphertext")
        calls = []

        def run(result):
            def go(cmd, **kw):
                calls.append({"cmd": cmd, "kw": kw})
                if isinstance(result, BaseException):
                    raise result
                return result
            return go

        def done(code, out="", err=""):
            return subprocess.CompletedProcess([], code, out, err)
        self.assertEqual(ctl.signing_key(d, run(FileNotFoundError(2, "gpg")))["error"], "gpg not found; the signing key cannot be decrypted")
        self.assertRegex(ctl.signing_key(d, run(subprocess.TimeoutExpired("gpg", 30)))["error"], r"timed out after 30 s$")
        self.assertEqual(ctl.signing_key(d, run(done(2, "", "gpg: encrypted with cv25519 key\ngpg: decryption failed: No secret key\n")))["error"],
                         "gpg --decrypt of FABRIC_CONTROL_SIGNING_KEY failed: gpg: decryption failed: No secret key", "gpg's last line says why")
        self.assertRegex(ctl.signing_key(d, run(done(-9)))["error"], r"failed: killed by SIGKILL$")
        self.assertRegex(ctl.signing_key(d, run(done(0, "\n")))["error"], r"is empty — fabric-ctl keygen --force replaces it$")
        self.assertEqual(ctl.signing_key(d, run(done(0, "ed25519-pkcs8:AAAA\nsecond line\n"))), {"key": "ed25519-pkcs8:AAAA"}, "the first line, as pass reads it")
        c = calls[-1]
        self.assertEqual(c["cmd"][0], "gpg")
        self.assertEqual(c["cmd"][-2:], ["--decrypt", gpg])
        self.assertEqual((c["kw"]["stdin"], c["kw"]["capture_output"]), (subprocess.DEVNULL, True), "the value comes back on a pipe")
        self.assertGreater(c["kw"]["timeout"], 0, "a decrypt that hangs is cut off")
        if os.getuid() != 0:
            os.chmod(gpg, 0)
            try:
                self.assertRegex(ctl.signing_key(d, run(done(0, "x")))["error"], r"^cannot read .*FABRIC_CONTROL_SIGNING_KEY\.gpg \(EACCES\)$")
            finally:
                os.chmod(gpg, 0o600)

    def test_secrets_sync_takes_expect_a_fingerprint_and_restart_and_nothing_else_takes_them(self):
        a = ctl.parse_args(["flutter-dev-01", "secrets-sync", "--expect", "183a68e97389", "--restart"])
        self.assertEqual([a["op"], a["expect"], a["restart"], a["timeout"]], ["secrets-sync", "183a68e97389", True, 240])
        with self.assertRaisesRegex(ctl.CtlError, "12-hex"):
            ctl.parse_args(["all", "secrets-sync", "--expect", "sk-ant-oat01-x"])
        with self.assertRaisesRegex(ctl.CtlError, "secrets-sync only"):
            ctl.parse_args(["all", "status", "--restart"])

    def test_fabric_ctl_upgrade_exits_1_when_any_account_failed_0_when_every_answer_is_upgraded_or_current(self):
        r = Relay()
        self.addCleanup(r.close)
        k = generate_operator_key()
        op = Operator(self, k["privateKeySpec"])
        reg = registry_file(self)
        last_ttl: list = [None]

        def go(statuses: dict, extra=("--timeout", "5")):
            answered = threading.Event()

            def answer() -> None:
                if answered.is_set():
                    return
                found = None
                with r.lock:
                    for x in reversed(r.rows):
                        try:
                            j = json.loads(x["content"])
                        except ValueError:
                            continue
                        if j.get("kind") == "request" and j.get("op") == "upgrade" and not x.get("answered"):
                            found = (x, j)
                            break
                if found is None:
                    after(0.03, answer)
                    return
                found[0]["answered"] = True
                answered.set()
                last_ttl[0] = found[1]["ttl_s"]
                for login, st in statuses.items():
                    reply_record(r, f"{H}/{login}", found[1]["id"], "upgrade", {"upgrade": {**({"status": st} if st else {}), "from": "2.1.281", "to": "2.1.282", "session": "none"}})
            after(0.03, answer)
            self.addCleanup(answered.set)
            return run_ctl(self, r.url(), reg, ["db-admin", "web-dev-01", "upgrade", "claude", *extra], op.env)
        bad = go({"db-admin": "upgraded", "web-dev-01": "failed"})
        self.assertEqual(bad.returncode, 1, bad.stdout)
        self.assertRegex(bad.stdout, r"web-dev-01\s+failed")
        self.assertEqual(go({"db-admin": "upgraded", "web-dev-01": "current"}).returncode, 0)
        self.assertEqual(go({"db-admin": "upgraded", "web-dev-01": None}).returncode, 1, "a reply with no status is not a success")
        self.assertEqual(go({"db-admin": "upgraded", "web-dev-01": "current", "edge-hosting": "failed"}).returncode, 0, "a failure reported by an account that was not asked is not this run's")
        self.assertEqual(go({"db-admin": "upgraded", "web-dev-01": "current"}, ["--timeout", "3600"]).returncode, 0)
        self.assertEqual(last_ttl[0], ACTION_TTL_MAX_S, "a long wait for replies does not stretch the signed action's lifetime")

    def test_presence_one_row_per_account_running_since_when_as_what_none_a_failed_read_says_unknown(self):
        expected = placed("web-dev-01", "db-admin", "edge-hosting", "user")

        def pres(frm, presence):
            return {"kind": "reply", "from": frm, "op": "presence", "data": {"presence": presence}}
        t = ctl.table("presence", ctl.rows(expected, [
            pres("h/web-dev-01", {"status": "ok", "online": True, "sessions": 2, "since": "2026-09-25T09:57:22.000Z", "role": "web-dev", "project": "gzapp"}),
            pres("h/db-admin", {"status": "ok", "online": False, "sessions": 0, "since": None, "role": "db-admin", "project": "gzapp"}),
            pres("h/edge-hosting", {"status": "failed", "error": "pgrep: spawn pgrep ENOENT"})])).split("\n")
        planning = ctl.table("presence", ctl.rows(expected[:1], [pres("h/web-dev-01", {
            "status": "ok", "online": True, "sessions": 2, "since": "2026-09-25T09:57:22.000Z", "role": "web-dev", "project": "gzapp", "planning": True})])).split("\n")
        self.assertRegex(planning[1], r"^web-dev-01\s+planning ×2\s+2026-09-25", "a session that is planning says so")
        self.assertEqual(planning[1].index("2026-09-25"), planning[0].index("since (UTC)"), "and the columns stay aligned at its widest")
        self.assertRegex(t[1], r"^web-dev-01\s+running ×2\s+2026-09-25 09:57:22\s+web-dev\s+gzapp$")
        self.assertRegex(t[2], r"^db-admin\s+none\s+-\s+db-admin\s+gzapp$")
        self.assertRegex(t[3], r"^edge-hosting\s+unknown\s+pgrep: spawn pgrep ENOENT$")
        self.assertRegex(t[4], r"^user\s+no answer$")

    def test_a_placed_non_operator_may_ask_presence_and_nothing_else_an_unplaced_one_not_even_that(self):
        r = Relay()
        self.addCleanup(r.close)
        # this login is placed, and not the host's operator
        d = tempfile.mkdtemp(prefix="reg-")
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        reg = os.path.join(d, "registry.json")
        with open(reg, "w") as fh:
            json.dump({"hosts": {H: {"operator": "someone-else"}}, "placement": {"db-admin": H, ME["agent"]: H}}, fh)
        asked = run_ctl(self, r.url(), reg, ["db-admin", "presence", "--timeout", "1"])
        reqs = [json.loads(x["content"]) for x in r.rows if json.loads(x["content"]).get("kind") == "request"]
        self.assertEqual([[x["op"], x["to"]] for x in reqs], [["presence", [f"{H}/db-admin"]]], asked.stderr)
        n = len(r.rows)
        refused = run_ctl(self, r.url(), reg, ["db-admin", "status", "--timeout", "1"])
        self.assertEqual(refused.returncode, 2)
        self.assertRegex(refused.stderr, r"not a host operator")
        self.assertEqual(len(r.rows), n, "nothing posted for an op only an operator may ask")
        stranger = run_ctl(self, r.url(), registry_file(self, "someone-else"), ["db-admin", "presence", "--timeout", "1"])
        self.assertEqual(stranger.returncode, 2, "neither operator nor placed: no daemon would answer, nothing sent")
        self.assertEqual(len(r.rows), n)


class StopStates(BaseException):
    """What a scripted `call` raises when its script is spent: the follow loop
    would wait for ever, as the Node's never-resolving promise did."""


def iso(ms: float) -> str:
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def ms_of(text: str) -> float:
    from control.ops import util
    return util.date_parse_ms(text)


CFG = {"channel": "fabric:control", "state_channel": "fabric:state:control", "relay_url": "x"}


def scripted(script: list, seen: list | None = None):
    items = iter(script)

    def call(p, **_kw):
        if seen is not None:
            seen.append(p)
        try:
            step = next(items)
        except StopIteration:
            raise StopStates() from None
        return step() if callable(step) else step
    return call


class States(unittest.TestCase):
    def test_states_the_newest_state_record_per_account_the_state_that_most_wants_a_person_stale_as_unknown(self):
        now = ms_of("2026-10-07T12:00:00Z")

        def rec(frm, sessions, ts="2026-10-07T11:59:00Z", **extra):
            return {"id": f"{frm}-{ts}", "content": json.dumps({"v": 1, "kind": "state", "from": frm, "ts": ts, "sessions": sessions, **extra})}
        messages = [
            rec("h/a", [{"session": "s1", "state": "working", "since": "t0"}], "2026-10-07T11:50:00Z"),
            {"id": "r", "content": json.dumps({"v": 1, "kind": "reply", "from": "h/a", "sessions": []})},
            {"id": "junk", "content": "not json"},
            rec("h/a", [{"session": "s1", "state": "idle", "since": "t1"}, {"session": "s2", "state": "blocked", "since": "t2"}], "2026-10-07T11:59:00Z", role="web-dev", project="gzapp"),
            rec("h/b", [], iso(now - ctl.STATES_STALE_MS - 1000)),
            rec("h/other", [{"session": "x", "state": "working", "since": "t"}])]
        out: list = []
        calls: list = []

        def call(p, **_kw):
            calls.append(p)
            return {"messages": messages}
        rc = ctl.states({"json": True, "follow": False}, [{"address": "h/a"}, {"address": "h/b"}, {"address": "h/c"}], call=call, cfg=CFG,
                        out=lambda m: out.append(json.loads(m)), now=lambda: now)
        self.assertEqual(rc, 1, "an account with no record is a short table")
        self.assertEqual(len(calls), 1)
        self.assertNotIn("/api/send", calls[0], "a read, nothing sent")
        self.assertEqual([[r["address"], r["state"], r.get("since"), r.get("role")] for r in out],
                         [["h/a", "blocked", "t2", "web-dev"], ["h/b", "unknown", None, None], ["h/c", "unknown", None, None]])
        self.assertEqual(ctl.state_row("h/d", {"ts": iso(now), "sessions": []}, now)["state"], "none", "no session: none, not unknown")

    def test_states_carries_last_session_and_resumable_as_agentd_wrote_them_and_drops_a_record_whose_are_forged(self):
        now = ms_of("2026-10-07T12:00:00Z")
        want = {"h/a"}

        def rec(**extra):
            return {"content": json.dumps({"v": 1, "kind": "state", "from": "h/a", "ts": "2026-10-07T11:59:00Z", "sessions": [], **extra})}
        ok = ctl.state_record_of(rec(last_session="0f0e0d0c-1111-4222-8333-444455556666", resumable=True), want)
        row = ctl.state_row("h/a", ok, now)
        self.assertEqual([row["last_session"], row["resumable"]], ["0f0e0d0c-1111-4222-8333-444455556666", True])
        self.assertNotIn("last_session", ctl.state_row("h/a", ctl.state_record_of(rec(), want), now), "none written, none shown")
        for bad in ({"last_session": "../../etc/x"}, {"last_session": "abc\u001b]0;t\u0007def"}, {"last_session": 7}, {"last_session": "0f0e0d0c-1111", "resumable": "yes"}):
            self.assertIsNone(ctl.state_record_of(rec(**bad), want), json.dumps(bad))

    def test_states_json_passes_a_sessions_ssh_client_through_unchanged(self):
        now = ms_of("2026-10-07T12:00:00Z")
        sess = [{"session": "s", "state": "idle", "since": "t", "ssh_client": {"addr": "192.0.2.7", "port": 51234}}]
        rec = {"content": json.dumps({"v": 1, "kind": "state", "from": "h/a", "ts": "2026-10-07T11:59:00Z", "sessions": sess})}
        row = ctl.state_row("h/a", ctl.state_record_of(rec, {"h/a"}), now)
        self.assertEqual(row["sessions"], sess)

    def test_states_follow_prints_each_new_record_for_an_expected_account_and_survives_a_relay_outage(self):
        now = ms_of("2026-10-07T12:00:00Z")

        def st(id_, frm, state):
            return {"id": id_, "content": json.dumps({"v": 1, "kind": "state", "from": frm, "ts": "2026-10-07T12:00:00Z", "sessions": [{"session": "s", "state": state, "since": "t"}]})}

        def down():
            raise ConnectionError("ECONNREFUSED")
        seen: list = []
        out: list = []
        err: list = []
        script = [{"messages": [st("1", "h/a", "idle")]}, down, {"messages": [st("2", "h/z", "working"), st("3", "h/a", "working")]},
                  {"warning": "since_id_not_found"}, {"messages": [{"id": "9"}]}, {"messages": [st("10", "h/a", "blocked")]}]
        with self.assertRaises(StopStates):
            ctl.states({"json": True, "follow": True}, [{"address": "h/a"}], call=scripted(script, seen), cfg=CFG,
                       out=lambda m: out.append(json.loads(m)["state"]), err=err.append, now=lambda: now, sleep=lambda _s: None)
        self.assertEqual(out, ["idle", "working", "blocked"], "the snapshot, then each change of h/a only")
        self.assertEqual(len(err), 2, f"down once, back once: {err}")
        self.assertTrue("since_id=1" in seen[1] and any("since_id=9" in p for p in seen), f"waits after the last id, re-anchors after a lost one: {seen}")

    def test_states_the_state_that_most_wants_a_person_wins_whatever_the_order(self):
        now = ms_of("2026-10-07T12:00:00Z")
        for order in (["blocked", "working", "idle"], ["idle", "working", "blocked"], ["working", "blocked", "idle"], ["idle", "blocked", "working"]):
            rec = {"ts": "2026-10-07T11:59:00Z", "sessions": [{"session": f"s{i}", "state": s, "since": f"t{i}"} for i, s in enumerate(order)]}
            row = ctl.state_row("h/a", rec, now)
            self.assertEqual((row["state"], row["since"]), ("blocked", f"t{order.index('blocked')}"), order)
        self.assertEqual(ctl.state_row("h/a", {"ts": "2026-10-07T11:59:00Z", "sessions": [{"session": "a", "state": "idle"}, {"session": "b", "state": "working"}]}, now)["state"], "working")

    def test_states_follow_an_outage_of_several_calls_is_said_once_and_a_lost_cursor_re_reads_the_snapshot(self):
        now = ms_of("2026-10-07T12:00:00Z")

        def down():
            raise ConnectionError("ECONNREFUSED")
        seen: list = []
        err: list = []
        st = {"id": "1", "content": json.dumps({"v": 1, "kind": "state", "from": "h/a", "ts": "2026-10-07T12:00:00Z", "sessions": []})}
        script = [{"messages": [st]}, down, down, down, {"messages": []}, {"warning": "since_id_not_found"}, {"messages": [st]}]
        with self.assertRaises(StopStates):
            ctl.states({"json": True, "follow": True}, [{"address": "h/a"}], call=scripted(script, seen), cfg=CFG, out=lambda _m: None, err=err.append, now=lambda: now, sleep=lambda _s: None)
        self.assertEqual(len(err), 2, f"down once and back once, however many calls failed: {err}")
        self.assertIn("limit=500", seen[6], f"after the warning the next call is the snapshot, not a wait: {seen}")
        self.assertNotIn("since_id", seen[6])

    def _op_states(self, answers, *, follow=True, as_json=True, clock_ms=None):
        """states() on the op path: `answers` is one ask() reply per cycle (the first is the snapshot); the clock steps with them."""
        t0 = ms_of("2026-12-26T12:00:00Z")
        step = iter(range(len(answers)))
        replies = iter(answers)
        clock = [t0]
        out: list = []

        def ask(_addrs):
            try:
                return next(replies)
            except StopIteration:
                raise StopStates() from None

        def sleep(_s):
            clock[0] = (clock_ms or (lambda i: t0))(next(step))
        ctl_args = {"json": as_json, "follow": follow}
        try:
            ctl.states(ctl_args, [{"address": "h/a"}], call=None, cfg=CFG, out=out.append, err=lambda _m: None, now=lambda: clock[0], sleep=sleep, ask=ask)
        except StopStates:
            pass
        return out

    @staticmethod
    def _rec(ts, state="working"):
        return {"record": {"v": 1, "kind": "state", "from": "h/a", "ts": ts, "sessions": [{"session": "s", "state": state, "since": "t"}]}}

    def test_states_op_a_failed_ask_keeps_the_last_record_and_prints_no_unknown_row(self):
        fresh = self._rec("2026-12-26T12:00:00Z")
        miss = {"error": "was not asked: no answer from the child in 0 s"}
        out = self._op_states([{"h/a": fresh}, {"h/a": miss}, {"h/a": fresh}])
        self.assertEqual([json.loads(m)["state"] for m in out], ["working"], f"one row, no flap: {out}")

    def test_states_op_asks_that_keep_failing_go_unknown_by_the_record_age_and_one_never_answered_keeps_the_error(self):
        miss = {"error": "was not asked: no answer from the child in 0 s"}
        t0 = ms_of("2026-12-26T12:00:00Z")
        out = self._op_states([{"h/a": self._rec("2026-12-26T12:00:00Z")}, {"h/a": miss}, {"h/a": miss}],
                              clock_ms=lambda i: t0 + (ctl.STATES_STALE_MS + 1000 if i else 0))
        rows = [json.loads(m) for m in out]
        self.assertEqual([r["state"] for r in rows], ["working", "unknown"], out)
        self.assertEqual(rows[1]["why"], "no record for two heartbeats")
        never = [json.loads(m) for m in self._op_states([{"h/a": miss}, {"h/a": miss}])]
        self.assertEqual([(r["state"], r["why"]) for r in never], [("unknown", miss["error"])], "no record at all: the ask's error, as before")

    def test_states_follow_json_prints_a_heartbeat_that_only_advanced_ts_and_text_does_not(self):
        t0 = ms_of("2026-12-26T12:00:00Z")
        answers = [{"h/a": self._rec("2026-12-26T12:00:00Z")}, {"h/a": self._rec("2026-12-26T12:10:00Z")}]
        as_json = self._op_states(answers, clock_ms=lambda i: t0 + 1000)
        self.assertEqual([json.loads(m)["ts"] for m in as_json], ["2026-12-26T12:00:00Z", "2026-12-26T12:10:00Z"])
        as_text = self._op_states(answers, as_json=False, clock_ms=lambda i: t0 + 1000)
        self.assertEqual(len(as_text), 1, as_text)

    def test_states_through_main_marks_an_old_record_unknown(self):
        # The clock main passes counts seconds; states compares milliseconds. Every other states test hands its own clock in.
        r = Relay()
        self.addCleanup(r.close)
        old = {"v": 1, "kind": "state", "from": f"{H}/db-admin", "ts": "2020-01-01T00:00:00Z", "sessions": [{"session": "s", "state": "working", "since": "x"}]}
        fresh = {"v": 1, "kind": "state", "from": f"{H}/web-dev-01", "ts": iso(time.time() * 1000), "sessions": [{"session": "s", "state": "working", "since": "x"}]}
        r.add(f"{H}/db-admin", json.dumps(old))
        r.add(f"{H}/web-dev-01", json.dumps(fresh))
        out = run_ctl(self, r.url(), registry_file(self), ["db-admin", "web-dev-01", "states", "--json"], {"FABRIC_STATE_CHANNEL": "any"})
        self.assertEqual(out.returncode, 0, out.stderr)
        rows = {json.loads(l)["address"]: json.loads(l) for l in out.stdout.strip().split("\n")}
        self.assertEqual(rows[f"{H}/db-admin"]["state"], "unknown")
        self.assertEqual(rows[f"{H}/db-admin"]["why"], "no record for two heartbeats")
        self.assertEqual(rows[f"{H}/web-dev-01"]["state"], "working")

    def test_states_takes_follow_and_follow_goes_with_nothing_else(self):
        self.assertEqual(ctl.parse_args(["all", "states", "--follow", "--json"])["op"], "states")
        self.assertIs(ctl.parse_args(["all", "states", "--follow"])["follow"], True)
        with self.assertRaisesRegex(ctl.CtlError, "--follow goes with states only"):
            ctl.parse_args(["all", "status", "--follow"])

    def test_states_a_forged_record_can_mislead_a_row_never_stop_the_table_or_reach_the_terminal_raw(self):
        now = ms_of("2026-10-07T12:00:00Z")
        ts = "2026-10-07T11:59:00Z"
        forged = [{"id": f"f{i}", "content": json.dumps(r)} for i, r in enumerate([
            {"v": 1, "kind": "state", "from": "h/a", "ts": ts, "sessions": [None]},
            {"v": 1, "kind": "state", "from": "h/a", "ts": ts, "sessions": [{"session": "s", "state": {"x": 1}}]},
            {"v": 1, "kind": "state", "from": "h/a", "ts": 5, "sessions": []},
            {"v": 1, "kind": "state", "from": "h/a", "ts": ts, "sessions": [], "role": ["x"]},
            {"v": True, "kind": "state", "from": "h/a", "ts": ts, "sessions": []},
            {"v": 1, "kind": "state", "from": ["h/a"], "ts": ts, "sessions": []}])]
        good = {"id": "g", "content": json.dumps({"v": 1, "kind": "state", "from": "h/b", "ts": ts, "role": "web\x1b]52;c;ZXZpbA==\x07dev",
                                                  "sessions": [{"session": "s", "state": "idle", "since": "t"}]})}
        out: list = []
        rc = ctl.states({"json": False, "follow": False}, [{"address": "h/a"}, {"address": "h/b"}], call=lambda *_a, **_k: {"messages": [*forged, good]},
                        cfg={"channel": "c", "state_channel": "c:state", "relay_url": "x"}, out=out.append, now=lambda: now)
        self.assertEqual(rc, 1)
        self.assertEqual(len(out), 2, "every account has its row")
        self.assertRegex(out[0], r"unknown", "a malformed record is no record")
        self.assertEqual(raw_controls("".join(out), keep=""), [], f"no control character reaches the terminal: {out!r}")
        # --follow: a forged record is skipped, never read as a relay outage.
        err: list = []
        lines: list = []
        script = [{"messages": [{"id": "z"}]}, {"messages": [*forged, {"id": "ok", "content": json.dumps({"v": 1, "kind": "state", "from": "h/a", "ts": ts, "sessions": []})}]}]
        with self.assertRaises(StopStates):
            ctl.states({"json": True, "follow": True}, [{"address": "h/a"}], call=scripted(script), cfg={"channel": "c", "state_channel": "c:state", "relay_url": "x"},
                       out=lambda m: lines.append(json.loads(m)["state"]), err=err.append, now=lambda: now, sleep=lambda _s: None)
        self.assertEqual(lines, ["unknown", "none"])
        self.assertEqual(err, [], "no outage said")

    def test_states_follow_a_row_goes_unknown_when_its_account_falls_silent_a_heartbeat_prints_nothing_the_reanchor_is_read(self):
        t = [ms_of("2026-10-07T12:00:00Z")]

        def st(id_, state, at=None):
            return {"id": id_, "content": json.dumps({"v": 1, "kind": "state", "from": "h/a", "ts": at or iso(t[0]), "sessions": [{"session": "s", "state": state, "since": "x"}]})}

        def silence():
            t[0] += ctl.STATES_STALE_MS + 1000
            return {"messages": []}
        paths: list = []
        script = [lambda: {"messages": [st("1", "working")]},          # snapshot
                  lambda: {"messages": [st("2", "working")]},          # the same record again (same ts): nothing new; a later ts prints in --json (test_states_follow_json_prints_a_heartbeat...)
                  silence,                                     # silence past the deadline
                  {"warning": "since_id_not_found"},           # the cursor is lost
                  lambda: {"messages": [st("5", "blocked")]},          # the re-anchor holds the news (its ts is read when it arrives)
                  {"messages": []},
                  {"messages": [None, {"content": "x"}, {"id": "6", "content": "{}"}]},   # odd replies the relay may give
                  None]
        out: list = []
        err: list = []
        with self.assertRaises(StopStates):
            ctl.states({"json": True, "follow": True}, [{"address": "h/a"}], call=scripted(script, paths), cfg=CFG,
                       out=lambda m: out.append(json.loads(m)["state"]), err=err.append, now=lambda: t[0], sleep=lambda _s: None)
        self.assertEqual(out, ["working", "unknown", "blocked"], "the snapshot, the staleness, the re-anchored record; no line for the repeated record or the odd replies")
        self.assertEqual(err, [])
        self.assertTrue(all("channel=fabric%3Astate%3Acontrol" in p for p in paths), f"the state channel only: {paths}")
        self.assertTrue(any("since_id=6" in p for p in paths), "an odd reply with an id still moves the cursor")

    def test_states_follow_a_row_goes_unknown_while_the_relay_itself_is_unreachable(self):
        t = [ms_of("2026-10-07T12:00:00Z")]
        rec = {"id": "1", "content": json.dumps({"v": 1, "kind": "state", "from": "h/a", "ts": iso(t[0]), "sessions": [{"session": "s", "state": "working", "since": "x"}]})}

        def refused():
            t[0] += ctl.STATES_STALE_MS + 1000
            raise ConnectionError("ECONNREFUSED")
        out: list = []
        err: list = []
        with self.assertRaises(StopStates):
            ctl.states({"json": True, "follow": True}, [{"address": "h/a"}], call=scripted([{"messages": [rec]}, refused]), cfg=CFG,
                       out=lambda m: out.append(json.loads(m)["state"]), err=err.append, now=lambda: t[0], sleep=lambda _s: None)
        self.assertEqual(out, ["working", "unknown"], "stale during the outage, not after it")
        self.assertEqual(len(err), 1, "the outage is said once")


class Humans(unittest.TestCase):
    def test_a_human_login_is_placed_with_its_kind_all_asks_only_agents_and_naming_one_is_refused(self):
        d = tempfile.mkdtemp(prefix="reg-")
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        f = os.path.join(d, "registry.json")
        with open(f, "w") as fh:
            json.dump({"hosts": {H: {"operator": ME["agent"]}}, "placement": {"db-admin": H, "deck-human": H}, "kinds": {"deck-human": "human"}}, fh)
        self.assertEqual([[p["login"], p["kind"]] for p in ctl.placements(f)], [["db-admin", "agent"], ["deck-human", "human"]])
        r = run_ctl(self, "http://127.0.0.1:9", f, ["deck-human", "ping", "--timeout", "1"])
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertRegex(r.stderr, r"deck-human is a human login \(ADR-044\)")
        self.assertEqual([p["login"] for p in ctl.targets_of(["all"], ctl.placements(f))["expected"]], ["db-admin"], "all asks the agent, never the human")


class Refusals(unittest.TestCase):
    # One wording for what became of a relay call (gzcoord relay_failure): a
    # refusal, and a relay nobody listens on, on the request's send and on
    # states' snapshot.
    def test_a_relay_that_refuses_or_is_not_there_is_said_in_relay_failures_words(self):
        class Refuse(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_a):
                pass

            def do_GET(self):
                self.send_response(401)
                self.send_header("content-length", "2")
                self.end_headers()
                self.wfile.write(b"{}")
            do_POST = do_GET
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Refuse)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_address[1]}"
        reg = registry_file(self)
        try:
            sent = run_ctl(self, url, reg, ["db-admin", "ping", "--timeout", "1"])
            self.assertEqual(sent.returncode, 3, sent.stderr)
            self.assertRegex(sent.stderr, r"fabric-ctl: the relay refused \(HTTP 401\)")
            snap = run_ctl(self, url, reg, ["db-admin", "states"])
            self.assertEqual(snap.returncode, 3, snap.stderr)
            self.assertRegex(snap.stderr, r"fabric-ctl: the relay refused \(HTTP 401\)")
        finally:
            server.shutdown()
            server.server_close()
        dead = run_ctl(self, url, reg, ["db-admin", "ping", "--timeout", "1"])
        self.assertEqual(dead.returncode, 3, dead.stderr)
        self.assertRegex(dead.stderr, f"fabric-ctl: the relay is unreachable at {re.escape(url)}")


class Help(unittest.TestCase):
    # `fabric-ctl <login|all> <verb> --help`, `help <verb>` and `--verbs` read the verb table (ctl.VERBS) and nothing else: no registry,
    # no relay, no token. The golden usage text is the one the verbs had before the table (tests/fixtures/ctl-usage.txt).
    NOT_VERBS = {"pool-list", "pool-claim", "job-state", "branches-sweep"}   # ops the parser refuses or reaches through branches --sweep

    def setUp(self):
        # parse_args checks a pool-add role against identities/roles/catalog.json, instance data a stripped tree does not carry: the
        # catalogue is a stand-in here, so the parser's own refusal of a flag is what the cases below judge.
        from unittest import mock
        from control import pool
        patcher = mock.patch.object(ctl, "check_pool_args", lambda args: pool.check_pool_args(args, known={"python-dev"}))
        patcher.start()
        self.addCleanup(patcher.stop)

    def bare(self, args: list[str]) -> subprocess.CompletedProcess:
        home = tempfile.mkdtemp(prefix="ctl-help-")
        self.addCleanup(lambda: __import__("shutil").rmtree(home, ignore_errors=True))
        return subprocess.run([sys.executable, CTL, *args], capture_output=True, text=True, env={"PATH": "/nonexistent", "HOME": home}, cwd=home,
                              timeout=60, stdin=subprocess.DEVNULL, check=False)

    def test_the_table_has_every_verb_the_ops_and_the_unit_ops_and_keygen_have(self):
        from control.ops import OPS
        from control import units
        expected = (set(OPS) - self.NOT_VERBS) | {"states", "keygen", *units.UNIT_OPS, units.RESTART_OP}
        self.assertEqual(set(ctl.VERB), expected)

    def test_usage_is_the_rendered_table_byte_for_byte_as_before_the_table(self):
        with open(os.path.join(HERE, "tests", "fixtures", "ctl-usage.txt"), encoding="utf-8") as fh:
            self.assertEqual(ctl.USAGE, fh.read())

    def test_every_verb_has_help_on_stdout_exit_0_with_no_registry_relay_or_token(self):
        # The command itself, bare (no PATH, an empty home), once per form for the first verb; the other 46 verbs go through main() in this
        # process with a relay, an identity and a sleep that raise, which is what the bare environment would make of a read: 141 starts
        # of the interpreter were 100 s of this suite's 110.
        def boom(*a, **k):
            raise AssertionError("help touched the relay, the identity or the clock")
        first = next(iter(ctl.VERB))
        for name in ctl.VERB:
            for args in (["all", name, "--help"], ["all", name, "-h"], ["help", name]):
                if name == first:
                    r = self.bare(args)
                    code, out, err = r.returncode, r.stdout, r.stderr
                else:
                    said, errs = [], []
                    code = ctl.main(args, registry="/nonexistent/registry.json", call=boom, who=boom, token=None, out=said.append, err=errs.append, sleep=boom)
                    out, err = "".join(f"{m}\n" for m in said), "".join(f"{m}\n" for m in errs)
                self.assertEqual((code, err), (0, ""), args)
                r = subprocess.CompletedProcess(args, code, out, err)
                self.assertEqual(r.stdout, ctl.render_help(name) + "\n", args)
                self.assertRegex(r.stdout, rf"(?m)^usage: fabric-ctl .*\b{re.escape(name)}\b", args)
                self.assertRegex(r.stdout, r"(?m)^action: ")
                self.assertRegex(r.stdout, r"(?m)^example:\n  fabric-ctl ")

    def test_help_reads_neither_the_registry_nor_the_relay_nor_the_token(self):
        # The registry is a file that is not JSON, the relay call and the identity raise: any of them read would fail the run.
        reg = os.path.join(tempfile.mkdtemp(prefix="ctl-help-reg-"), "registry.json")
        self.addCleanup(lambda: __import__("shutil").rmtree(os.path.dirname(reg), ignore_errors=True))
        with open(reg, "w", encoding="utf-8") as fh:
            fh.write("{ not json")

        def boom(*a, **k):
            raise AssertionError("help touched the relay or the identity")
        for argv in (["all", "upgrade", "--help"], ["help", "keygen"], ["--verbs"], ["--verbs", "tokens"]):
            seen: list[str] = []
            rc = ctl.main(argv, registry=reg, call=boom, who=boom, token=None, out=seen.append, err=seen.append, sleep=boom)
            self.assertEqual(rc, 0, argv)
            self.assertTrue(seen, argv)
        said: list[str] = []   # the positive control: this registry does fail a run that reads it
        rc = ctl.main(["all", "ping"], registry=reg, call=boom, who={"host": "h", "agent": "a"}, token="t", out=lambda m: None, err=said.append)
        self.assertEqual(rc, 1)
        self.assertTrue(any("hosts registry could not be read" in m for m in said), said)

    def test_help_names_every_option_the_verb_takes_and_whether_it_is_signed(self):
        from control.sign import ACTION_OPS
        for op in ACTION_OPS:
            verb = ctl.VERB["branches" if op == "branches-sweep" else op]
            self.assertEqual(verb.signed, '--sweep' if op == "branches-sweep" else "always", op)
        self.assertEqual({v.name for v in ctl.VERBS if v.signed}, {op.replace("-sweep", "") for op in ACTION_OPS})
        self.assertIn("--days N", ctl.render_help("tokens"))
        self.assertIn("--expect SHA12", ctl.render_help("secrets-sync"))
        self.assertIn("yes, signed", ctl.render_help("restart"))
        self.assertIn("no, a read", ctl.render_help("drift"))
        self.assertIn("only with --sweep", ctl.render_help("branches"))

    # What a verb needs beside the option under test for parse_args to accept the line, and a value each option takes.
    NEEDS = {"upgrade": ["claude"], "memory": ["--out", "d"], "gateway-install": ["--version", "1.2.3"], "jobs-add": ["a title"],
             "pool-add": ["--role", "python-dev", "a title"], "tools-install": ["shellcheck"], "clone": ["gzapp"], "worktree": ["j12"], "hold": ["--reason", "stop"],
             "interweave-mode": ["--mode", "carrier-record"],
             "interweave-evidence": ["--since", "2026-10-26T00:00:00Z", "--until", "2026-10-27T00:00:00Z"]}
    VALUES = {"--timeout": "5", "--days": "3", "--version": "1.2.3", "--expect": "0123456789ab", "--out": "d", "--topic": "t", "--project": "p",
              "--priority": "normal", "--role": "python-dev", "--since": "2026-10-26T00:00:00Z", "--until": "2026-10-27T00:00:00Z",
              "--section": "arrivals", "--by": "day", "--reason": "stop", "--mode": "carrier-record", "--decision": "01a18d02-edd3-7bef-8fe9-965718c256b5"}

    def takes(self, verb: str, flag: str) -> bool:
        argv = ["alice", verb, *self.NEEDS.get(verb, [])]
        try:
            ctl.parse_args([*argv, flag, *([self.VALUES[flag]] if flag in self.VALUES else [])])
        except ctl.CtlError:
            return False
        return True

    def test_the_options_a_verb_lists_are_exactly_the_scoped_options_the_parser_takes_with_it(self):
        # Every flag parse_args knows, read from its own source, so a flag the table leaves out of every row is still judged; bar the title
        # separator and those it takes on every verb (--force and --out are accepted and ignored everywhere, which the parser cannot tell
        # apart from "omitted").
        import inspect
        scoped = sorted(set(re.findall(r'a == "(--[a-z-]+)"', inspect.getsource(ctl.parse_args))) - {"--json", "--timeout", "--force", "--out"})
        self.assertIn("--follow", scoped)   # the read found the parser's flags: an empty or short list would pass the loop below for nothing
        for v in ctl.VERBS:
            listed = {f.split()[0] for f, _ in v.options}
            for flag in listed - {"--"}:
                self.assertTrue(self.takes(v.name, flag), f"{v.name} lists {flag}, which parse_args refuses with it")
            for flag in scoped:
                self.assertEqual(flag in listed, self.takes(v.name, flag), f"{v.name} {flag}: the table and the parser disagree")
        with self.assertRaisesRegex(ctl.CtlError, "unknown option --nope"):   # the positive control: the parser can refuse
            ctl.parse_args(["x", "status", "--nope"])
        self.assertFalse(self.takes("tokens", '--sweep'))   # …and a scoped option on the wrong verb is refused, which the first loop would catch

    def test_the_full_usage_stays_on_stderr_for_help_without_a_verb(self):
        for args in (["--help"], ["all", "--help"], ["help"]):
            r = self.bare(args)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ctl.USAGE + "\n"), args)

    def test_an_unknown_verb_is_said_and_exits_2_with_nothing_on_stdout(self):
        for args in (["all", "bogus", "--help"], ["help", "bogus"], ["--verbs", "bogus"]):
            r = self.bare(args)
            self.assertEqual((r.returncode, r.stdout), (2, ""), args)
            self.assertEqual(r.stderr, "fabric-ctl: unknown verb 'bogus' (fabric-ctl --verbs lists them)\n", args)

    def test_a_help_flag_after_a_title_stops_the_run_and_sends_nothing(self):
        # The early scan stops at `--`; the flag after the title reaches parse_args, and main must still stop on it.
        def boom(*a, **k):
            raise AssertionError("a help request reached the registry, the relay or the identity")
        for argv in (["db-admin", "jobs-add", "--", "fix the thing", "--help"], ["db-admin", "jobs-add", "--", "fix", "-h"],
                     ["holder", "pool-add", "--role", "python-dev", "--", "fix", "--help"]):
            self.assertIsNone(ctl.help_request(argv), argv)
            seen: list[str] = []
            rc = ctl.main(argv, registry="/nonexistent/registry.json", call=boom, who=boom, token="t", out=seen.append, err=seen.append, sleep=boom)
            self.assertEqual((rc, seen), (0, [ctl.USAGE]), argv)

    def test_two_words_before_help_name_a_verb_and_more_are_targets(self):
        self.assertEqual(ctl.help_request(["alice", "bogus", "--help"]), ("unknown", "bogus"))
        self.assertEqual(ctl.help_request(["alice", "bob", "carol", "--help"]), ("usage", None))
        self.assertEqual(ctl.help_request(["alice", "bob", "status", "--help"]), ("help", "status"))

    def test_a_title_after_dashes_is_not_a_help_request(self):
        self.assertIsNone(ctl.help_request(["db-admin", "jobs-add", "--", "--help"]))
        self.assertEqual(ctl.help_request(["db-admin", "jobs-add", "--help"]), ("help", "jobs-add"))
        self.assertEqual(ctl.help_request(["all", "--timeout", "status", "--help"]), ("usage", None))   # the value of --timeout is not a word

    def test_verbs_lists_names_sorted_one_per_line_and_a_verbs_options_and_fixed_words(self):
        r = self.bare(["--verbs"])
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        self.assertEqual(r.stdout.split("\n"), sorted(ctl.VERB) + [""])
        r = self.bare(["--verbs", "upgrade"])
        self.assertEqual(r.stdout.split("\n"), ["--json", "--timeout", "--version", "claude", "fabric", ""])
        # Single quotes: this lists words and runs no sweep, and test_branches_sweep scans for the double-quoted flag to find suites that do.
        self.assertEqual(self.bare(["--verbs", "branches"]).stdout.split("\n"), ["--json", '--sweep', "--timeout", ""])
        self.assertEqual(self.bare(["--verbs", "keygen"]).stdout, "--force\n")
        self.assertEqual(self.bare(["--verbs", "jobs-add"]).stdout.split("\n"), ["--json", "--priority", "--project", "--timeout", "--topic", ""])


class MemorySecondAsk(unittest.TestCase):
    """j336: an answer lost while the coordinator's InterWeave child restarts is asked for once more; the fake relay answers by
    the order of the requests it holds, so a case says what the first and the second ask got."""

    def setUp(self) -> None:
        self.relay = Relay()
        self.addCleanup(self.relay.close)
        self.out = tempfile.mkdtemp(prefix="drain-second-")
        self.addCleanup(lambda: __import__("shutil").rmtree(self.out, ignore_errors=True))
        tar = tar_with({"format": "agent-fabric-drain/1", "agent": "db-admin", "host": H})
        self.b64 = base64.b64encode(gzip.compress(tar)).decode()
        self.half = len(self.b64) // 2
        self.head = {"memory": {"status": "ok", "bundles": [
            {"slug": "s", "working_copy": "/h/db-admin/projects/gzapp", "files": 1, "status": "ok", "sha256": hashlib.sha256(tar).hexdigest(), "parts": 2}]},
            "parts": 2}
        self.seen: set[str] = set()

    def requests(self) -> list[dict]:
        out = []
        for r in list(self.relay.rows):
            rec = json.loads(r["content"])
            if rec.get("kind") == "request":
                out.append(rec)
        return out

    def part(self, rid: str, n: int) -> None:
        chunk = self.b64[:self.half] if n == 1 else self.b64[self.half:]
        reply_record(self.relay, f"{H}/db-admin", rid, "memory", {"part": {"slug": "s", "part": n, "parts": 2, "chunk": chunk}})

    def answer(self, nth: int, what: str) -> None:
        """what: whole (head and both parts), partial (head and part 1), none."""
        rid = self.requests()[nth]["id"]
        if what == "none":
            return
        reply_record(self.relay, f"{H}/db-admin", rid, "memory", self.head)
        self.part(rid, 1)
        if what == "whole":
            self.part(rid, 2)

    def drain(self, plan: list[str], flags: tuple[str, ...] = ("--json",)) -> subprocess.CompletedProcess:
        stop = threading.Event()

        def run() -> None:
            nth = 0
            while not stop.is_set():
                if len(self.requests()) > nth:
                    self.answer(nth, plan[nth] if nth < len(plan) else "none")
                    nth += 1
                time.sleep(0.05)
        t = threading.Thread(target=run, daemon=True)
        t.start()
        try:
            return run_ctl(self, self.relay.url(), registry_file(self), ["db-admin", "memory", *flags, "--out", self.out, "--timeout", "3"])
        finally:
            stop.set()
            t.join(5)

    def tar_written(self) -> bool:
        return os.path.exists(os.path.join(self.out, "db-admin", "gzapp.tar"))

    def test_an_answered_read_is_asked_once(self):
        res = self.drain(["whole"])   # the positive control of every case below
        self.assertEqual((res.returncode, len(self.requests())), (0, 1), res.stderr)
        self.assertNotIn("second_ask", json.loads(res.stdout))
        self.assertTrue(self.tar_written())

    def test_no_answer_to_the_first_ask_is_healed_by_the_second(self):
        res = self.drain(["none", "whole"])
        self.assertEqual((res.returncode, len(self.requests())), (0, 2), res.stderr)
        row = json.loads(res.stdout)
        self.assertEqual((row["status"], row["second_ask"]), ("ok", True))
        self.assertNotEqual(*[r["id"] for r in self.requests()])
        self.assertTrue(self.tar_written())

    def test_the_table_names_the_account_the_second_ask_healed(self):
        res = self.drain(["none", "whole"], flags=())
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("answered on the second ask: db-admin", res.stdout)

    def test_a_reply_short_of_its_parts_is_healed_by_the_second_ask(self):
        res = self.drain(["partial", "whole"])
        self.assertEqual((res.returncode, len(self.requests())), (0, 2), res.stderr)
        self.assertTrue(json.loads(res.stdout)["second_ask"])
        self.assertTrue(self.tar_written())

    def test_two_silent_asks_fail_the_run_and_never_a_third(self):
        res = self.drain(["none", "none"])
        self.assertEqual((res.returncode, len(self.requests())), (1, 2), res.stderr)
        row = json.loads(res.stdout)
        self.assertEqual(row["status"], "no answer")
        self.assertNotIn("second_ask", row)
        self.assertFalse(self.tar_written())

    def test_a_second_ask_that_is_short_too_heals_nothing(self):
        res = self.drain(["partial", "partial"])
        self.assertEqual((res.returncode, len(self.requests())), (1, 2), res.stderr)
        self.assertNotIn("second_ask", json.loads(res.stdout))
        self.assertFalse(self.tar_written())

    def test_two_bundles_split_over_two_short_asks_are_written_from_neither_mixed(self):
        tar_a = tar_with({"format": "agent-fabric-drain/1", "agent": "db-admin", "host": H})
        tar_b = tar_with({"format": "agent-fabric-drain/1", "agent": "db-admin", "host": H})

        def bundle(slug, wc, tar):
            return {"slug": slug, "working_copy": wc, "files": 1, "status": "ok", "sha256": hashlib.sha256(tar).hexdigest(), "parts": 1}

        def ask(nth, slug, tar):
            rid = self.requests()[nth]["id"]
            reply_record(self.relay, f"{H}/db-admin", rid, "memory", {"memory": {"status": "ok", "bundles": [
                bundle("a", "/h/db-admin/projects/ga", tar_a), bundle("b", "/h/db-admin/projects/gb", tar_b)]}, "parts": 2})
            reply_record(self.relay, f"{H}/db-admin", rid, "memory", {"part": {"slug": slug, "part": 1, "parts": 1, "chunk": base64.b64encode(gzip.compress(tar)).decode()}})
        stop = threading.Event()

        def run() -> None:
            done = 0
            while not stop.is_set():
                if len(self.requests()) > done:
                    ask(done, *(("a", tar_a) if done == 0 else ("b", tar_b)))
                    done += 1
                time.sleep(0.05)
        t = threading.Thread(target=run, daemon=True)
        t.start()
        try:
            res = run_ctl(self, self.relay.url(), registry_file(self), ["db-admin", "memory", "--json", "--out", self.out, "--timeout", "3"])
        finally:
            stop.set()
            t.join(5)
        self.assertEqual((res.returncode, len(self.requests())), (1, 2), res.stderr)
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, "db-admin"))), ["ga.tar"], "the first ask's bundle alone; the second ask wrote nothing")
        with open(os.path.join(self.out, "db-admin", "ga.tar"), "rb") as fh:
            self.assertEqual(fh.read(), tar_a)
        self.assertNotIn("second_ask", json.loads(res.stdout))

    def test_the_second_ask_waits_a_bounded_time_not_the_whole_timeout_again(self):
        """A silent account costs --timeout plus SECOND_ASK_S: the scheduled drain kills fabric-ctl at --timeout + 60 s."""
        clock = [1000.0]
        posts: list[dict] = []

        def call(path, method="GET", body=None, **_kw):
            if method == "POST":
                posts.append(json.loads(json.loads(body)["content"]))
                return {"seq": len(posts), "id": f"id-{len(posts)}"}
            return {"messages": []}

        def sleep(n):
            clock[0] += n
        who = {"host": H, "agent": ME["agent"], "project": "agent-fabric"}
        lines: list[str] = []
        rc = ctl.main(["all", "memory", "--json", "--out", self.out, "--timeout", "600"], registry=registry_file(self), call=call,
                      out=lines.append, err=lambda _m: None, sleep=sleep, now=lambda: clock[0], who=who, token="t")
        self.assertEqual((rc, len(posts)), (1, 2), lines)
        self.assertLessEqual(clock[0] - 1000.0, 600 + ctl.SECOND_ASK_S + 5)
        self.assertGreaterEqual(clock[0] - 1000.0, 600)

    def test_a_partial_first_answer_stays_the_row_when_the_second_gives_nothing(self):
        res = self.drain(["partial", "none"])
        self.assertEqual((res.returncode, len(self.requests())), (1, 2), res.stderr)
        self.assertEqual(json.loads(res.stdout)["memory"]["bundles"][0]["status"], "incomplete")
        self.assertFalse(self.tar_written())


if __name__ == "__main__":
    unittest.main()
