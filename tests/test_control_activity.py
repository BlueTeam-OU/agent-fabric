#!/usr/bin/env python3
"""The `activity` op (tools/fabric/control/ops/daily_counts.py) and its fabric-ctl table: per UTC day, counts of what only
the login holds. Every counter has its own fixture; an unreadable source is `unknown`, never 0; nothing but numbers and
an account fingerprint leaves the account."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import ctl, opnames, ops  # noqa: E402
from control.ops import daily_counts as dc  # noqa: E402
from control.ops import util  # noqa: E402

NOW = util.date_parse_ms("2026-12-21T12:00:00.000Z")
SECRET = "SECRET-BODY-planted-in-every-source"


def line(**fields) -> str:
    return json.dumps(fields)


def assistant(ts: str, rid: str, model: str = "claude-opus-5-5", session: str = "s1") -> str:
    return line(type="assistant", timestamp=ts, requestId=rid, uuid="u-" + rid, sessionId=session,
                message={"id": "m-" + rid, "model": model, "usage": {"input_tokens": 1, "output_tokens": 1},
                         "content": [{"type": "text", "text": SECRET}]})


class World:
    """A scratch home (transcripts) and state directory (the login's logs), removed at the end of the test."""

    def __init__(self, case: unittest.TestCase) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="activity-")
        case.addCleanup(tmp.cleanup)
        self.home = os.path.join(tmp.name, "home")
        self.state = os.path.join(tmp.name, "state")
        self.projects = os.path.join(self.home, ".claude", "projects", "-work")
        os.makedirs(self.projects)
        os.makedirs(self.state)

    def transcript(self, session: str, *lines: str, sub: str | None = None) -> str:
        directory = self.projects if sub is None else os.path.join(self.projects, session, "subagents")
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, f"{session}.jsonl" if sub is None else f"agent-{sub}.jsonl")
        with open(path, "w") as fh:
            fh.write("\n".join(lines) + "\n")
        return path

    def state_file(self, name: str, text: str) -> None:
        with open(os.path.join(self.state, name), "w") as fh:
            fh.write(text)

    def read(self, days: float = 3, **kw) -> dict:
        return dc.daily_activity(self.home, days=days, now=NOW, state=self.state, ident=kw.pop("ident", None), **kw)


def day(a: dict, d: str) -> dict:
    return a["by_day"][d]


class Transcripts(unittest.TestCase):
    def setUp(self) -> None:
        self.w = World(self)

    def test_sessions_counts_each_session_file_on_the_day_its_own_first_line_is_dated_and_no_subagent_file(self):
        w = self.w
        w.transcript("s1", line(type="mode", sessionId="s1"), line(type="user", sessionId="s1", timestamp="2026-12-20T23:59:59Z"))
        w.transcript("s2", line(type="user", sessionId="s2", timestamp="2026-12-21T00:00:00Z"))
        w.transcript("s3", line(type="user", sessionId="s3", timestamp="2026-12-21T09:00:00Z"))
        w.transcript("s3", line(type="user", sessionId="s3", timestamp="2026-12-21T09:30:00Z"), sub="a1")
        w.transcript("old", line(type="user", sessionId="old", timestamp="2026-12-01T09:00:00Z"))
        a = w.read(3)
        self.assertEqual([day(a, d)["sessions"] for d in ("2026-12-19", "2026-12-20", "2026-12-21")], [0, 1, 2])

    def test_a_session_file_that_opens_with_history_of_another_session_starts_when_its_own_first_line_does(self):
        self.w.transcript("s1", line(type="user", sessionId="old", timestamp="2026-12-19T09:00:00Z"),
                          line(type="user", sessionId="s1", timestamp="2026-12-21T09:00:00Z"))
        a = self.w.read(3)
        self.assertEqual([day(a, d)["sessions"] for d in ("2026-12-19", "2026-12-20", "2026-12-21")], [0, 0, 1])

    def test_a_session_started_before_the_window_still_counts_its_requests_inside_it(self):
        w = self.w
        w.transcript("s1", line(type="user", sessionId="s1", timestamp="2026-12-01T09:00:00Z"), assistant("2026-12-21T01:10:00Z", "r1"))
        a = w.read(1)
        self.assertEqual((day(a, "2026-12-21")["sessions"], day(a, "2026-12-21")["active_hours"]), (0, 1))

    def test_active_hours_are_the_distinct_utc_hours_with_a_request_a_repeated_key_and_the_harnesss_own_message_are_none(self):
        w = self.w
        w.transcript("s1",
                     assistant("2026-12-21T01:00:00Z", "r1"), assistant("2026-12-21T01:59:59Z", "r2"),   # one hour
                     assistant("2026-12-21T09:30:00Z", "r1"),                                            # r1 again, in another hour: not a second request
                     assistant("2026-12-21T05:00:00Z", "r3"),
                     assistant("2026-12-21T07:00:00Z", "r4", model="<synthetic>"),
                     assistant("2026-12-20T05:00:00Z", "r5"),
                     assistant("2026-12-21T13:00:00Z", "r6"))                                            # after now: not yet
        w.transcript("s1", assistant("2026-12-21T05:20:00Z", "r7"), sub="a1")                           # a subagent's request is a request
        a = w.read(2)
        self.assertEqual([day(a, "2026-12-20")["active_hours"], day(a, "2026-12-21")["active_hours"]], [1, 2])

    def test_compactions_are_system_boundaries_counted_once_per_uuid(self):
        w = self.w
        boundary = lambda u, ts: line(type="system", subtype="compact_boundary", uuid=u, timestamp=ts, content="Conversation compacted")  # noqa: E731
        w.transcript("s1", boundary("c1", "2026-12-21T01:00:00Z"), boundary("c1", "2026-12-21T01:00:00Z"), boundary("c2", "2026-12-20T01:00:00Z"),
                     line(type="user", uuid="u1", timestamp="2026-12-21T02:00:00Z", message={"content": 'the word "compact_boundary" in a prompt'}),
                     line(type="user", subtype="compact_boundary", uuid="u2", timestamp="2026-12-21T02:00:00Z"))   # the subtype alone is no boundary
        a = w.read(2)
        self.assertEqual([day(a, "2026-12-20")["compactions"], day(a, "2026-12-21")["compactions"]], [1, 1])

    def test_a_usage_limit_refusal_and_an_overloaded_answer_are_counted_apart_and_any_other_error_is_neither(self):
        w = self.w
        err = lambda u, **f: line(type="assistant", uuid=u, timestamp="2026-12-21T03:00:00Z", isApiErrorMessage=True, **f)  # noqa: E731
        w.transcript("s1",
                     err("e1", apiError="usage_limit_reached", apiErrorStatus=429),
                     err("e1", apiError="usage_limit_reached", apiErrorStatus=429),   # the same line twice: one refusal
                     err("e2", apiError="usage_limit_reached", apiErrorStatus=429),
                     err("e3", apiErrorStatus=529),
                     err("e3b", apiErrorType="overloaded_error"),
                     err("e4", apiErrorStatus=429, apiErrorType="rate_limit_error"),   # a per-minute limit is no usage limit
                     err("e5", apiErrorStatus=403, error="oauth_org_not_allowed"),
                     line(type="assistant", uuid="e6", timestamp="2026-12-21T03:00:00Z", apiError="usage_limit_reached"))   # not flagged an error
        d = day(w.read(1), "2026-12-21")
        self.assertEqual((d["usage_limit"], d["overloaded"]), (2, 2))

    def test_an_unlistable_transcript_directory_makes_every_transcript_field_unknown_and_the_other_sources_still_answer(self):
        w = self.w
        os.rename(os.path.join(w.home, ".claude"), os.path.join(w.home, "moved"))
        w.state_file("jobs.json", json.dumps({"jobs": []}))
        d = day(w.read(1), "2026-12-21")
        self.assertEqual([d[k] for k in ("sessions", "active_hours", "compactions", "usage_limit", "overloaded")], ["unknown"] * 5)
        self.assertEqual(d["jobs"], {k: 0 for k in dc.JOB_KEYS})

    def test_a_transcript_that_exists_and_cannot_be_read_makes_the_fields_unknown_not_a_smaller_count(self):
        w = self.w
        path = w.transcript("s1", assistant("2026-12-21T01:00:00Z", "r1"))
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o600)
        if os.access(path, os.R_OK):
            self.skipTest("running as a user a mode does not bind")
        self.assertEqual(day(w.read(1), "2026-12-21")["active_hours"], "unknown")

    def test_a_project_or_subagents_directory_that_exists_and_cannot_be_listed_makes_the_fields_unknown(self):
        w = self.w
        w.transcript("s1", assistant("2026-12-21T01:00:00Z", "r1"))
        w.transcript("s1", assistant("2026-12-21T02:00:00Z", "r2"), sub="a1")
        # positive control: a session with no subagents directory at all is ordinary
        w.transcript("s2", assistant("2026-12-21T03:00:00Z", "r3"))
        open(os.path.join(w.projects, "notes.txt"), "w").close()   # a stray file where a session directory would be: ENOTDIR, ordinary
        self.assertEqual(day(w.read(1), "2026-12-21")["active_hours"], 3)
        sub = os.path.join(w.projects, "s1", "subagents")
        for directory in (sub, w.projects):
            os.chmod(directory, 0)
            self.addCleanup(os.chmod, directory, 0o700)
            if os.access(directory, os.R_OK):
                self.skipTest("running as a user a mode does not bind")
            self.assertEqual(day(w.read(1), "2026-12-21")["active_hours"], "unknown", directory)
            os.chmod(directory, 0o700)


class Ledger(unittest.TestCase):
    def setUp(self) -> None:
        self.w = World(self)

    def row(self, agent_type, started="2026-12-21T04:00:00Z", engine="claude", n=[0]):  # noqa: B006 — a counter for unique agent ids
        n[0] += 1
        return json.dumps({"schema_version": 1, "engine": engine, "agent_type": agent_type, "started_at": started, "session_id": "s", "agent_id": f"a{n[0]}"})

    def test_dispatches_are_counted_by_class_on_the_day_started_and_any_other_type_or_none_is_other(self):
        w = self.w
        kinds = ["code-low", "code-medium", "code-high", "code-plan", "code-review", "code-review", "Explore", "fork", "general-purpose", None]
        w.state_file("ledger.jsonl", "\n".join([self.row(k) for k in kinds] + [self.row("code-low", started="2026-12-20T23:59:59Z")]) + "\n")
        a = w.read(2)
        self.assertEqual(day(a, "2026-12-21")["dispatches"], {"code-low": 1, "code-medium": 1, "code-high": 1, "code-plan": 1, "code-review": 2,
                                                              "Explore": 1, "fork": 1, "other": 2})
        self.assertEqual(day(a, "2026-12-20")["dispatches"]["code-low"], 1)

    def test_a_codex_review_run_and_a_row_outside_the_window_are_no_dispatch(self):
        w = self.w
        w.state_file("ledger.jsonl", "\n".join([self.row("code-review", engine="codex"), self.row("code-review", started="2026-11-01T04:00:00Z"),
                                                self.row("code-review", started="2026-12-21T12:00:01Z"), "not json"]) + "\n")
        self.assertEqual(sum(day(w.read(1), "2026-12-21")["dispatches"].values()), 0)

    def test_no_ledger_yet_is_no_dispatches_and_one_that_cannot_be_read_is_unknown(self):
        w = self.w
        self.assertEqual(sum(day(w.read(1), "2026-12-21")["dispatches"].values()), 0)
        os.mkdir(os.path.join(w.state, "ledger.jsonl"))   # exists, and is not a file a reader can open
        self.assertEqual(day(w.read(1), "2026-12-21")["dispatches"], "unknown")


class Jobs(unittest.TestCase):
    def setUp(self) -> None:
        self.w = World(self)

    def test_every_transition_the_owner_named_is_counted_on_its_day_and_the_others_are_not(self):
        w = self.w
        log = lambda *e: {"log": [{"at": at, "state": s} if s else {"at": at, "kind": "note"} for at, s in e]}  # noqa: E731
        w.state_file("jobs.json", json.dumps({"jobs": [
            log(("2026-12-20T10:00:00Z", "queued"), ("2026-12-20T10:05:00Z", "active"), ("2026-12-20T11:00:00Z", "blocked"),
                ("2026-12-21T09:00:00Z", "active"), ("2026-12-21T10:00:00Z", "delivered"), ("2026-12-21T10:01:00Z", "paused")),
            log(("2026-12-21T01:00:00Z", "queued"), ("2026-12-21T01:00:01Z", "done"), ("2026-12-21T01:00:02Z", None), ("2026-12-21T01:00:03Z", "dropped"),
                ("2026-11-01T01:00:00Z", "done")),
            "not a job", {"log": "not a log"}]}))
        a = w.read(2)
        self.assertEqual(day(a, "2026-12-20")["jobs"], {"added": 1, "started": 1, "blocked": 1, "delivered": 0, "done": 0})
        self.assertEqual(day(a, "2026-12-21")["jobs"], {"added": 1, "started": 1, "blocked": 0, "delivered": 1, "done": 1})

    def test_an_absent_or_broken_job_list_is_unknown_not_zero(self):
        w = self.w
        self.assertEqual(day(w.read(1), "2026-12-21")["jobs"], "unknown")
        w.state_file("jobs.json", "{not json")
        self.assertEqual(day(w.read(1), "2026-12-21")["jobs"], "unknown")
        w.state_file("jobs.json", json.dumps({"jobs": "no"}))
        self.assertEqual(day(w.read(1), "2026-12-21")["jobs"], "unknown")


class Messages(unittest.TestCase):
    def setUp(self) -> None:
        self.w = World(self)

    def test_sent_and_received_count_each_message_id_once_on_its_first_day_and_a_spent_line_is_a_sent_message(self):
        w = self.w
        w.state_file("gzcoord-sent.jsonl", "\n".join([
            json.dumps({"id": "m1", "sha256": SECRET, "seq": 1, "at": "2026-12-21T01:00:00.000Z"}),
            json.dumps({"id": "m2", "sha256": "x", "seq": 2, "at": "2026-12-20T01:00:00.000Z"}),
            json.dumps({"spent": "m3", "sha256": "x", "seq": None, "at": "2026-12-21T01:00:00.000Z"}),   # the carrier-era shape: the id sits in `spent`
            json.dumps({"id": "m2", "sha256": "x", "seq": 2, "at": "2026-12-21T05:00:00.000Z"}),   # the same message sent again: not a second one
            json.dumps({"spent": 5, "at": "2026-12-21T01:00:00.000Z"}),   # names no message
            "garbage"]) + "\n")
        arrival = lambda mid, t, verdict="ok": json.dumps({"mid": mid, "t": t, "verdict": verdict, "addressee": "h/x", "carrier": "interweave"})  # noqa: E731
        w.state_file("gzcoord-arrivals.jsonl", "\n".join([
            arrival("a", "2026-12-21T01:00:00Z"), arrival("a", "2026-12-20T23:00:00Z"),   # a repeat copy of a message already received
            arrival("b", "2026-12-21T02:00:00Z"), arrival("c", "2026-12-21T03:00:00Z", "unauthenticated")]) + "\n")
        a = w.read(2)
        self.assertEqual(day(a, "2026-12-20")["messages"], {"sent": 1, "received": 1})
        self.assertEqual(day(a, "2026-12-21")["messages"], {"sent": 2, "received": 1})

    def test_no_log_yet_is_zero_and_a_log_that_cannot_be_read_is_unknown(self):
        w = self.w
        self.assertEqual(day(w.read(1), "2026-12-21")["messages"], {"sent": 0, "received": 0})
        os.mkdir(os.path.join(w.state, "gzcoord-sent.jsonl"))
        self.assertEqual(day(w.read(1), "2026-12-21")["messages"], "unknown")


class Shape(unittest.TestCase):
    def setUp(self) -> None:
        self.w = World(self)

    def test_a_state_directory_that_is_not_there_makes_every_state_field_unknown(self):
        a = dc.daily_activity(self.w.home, days=1, now=NOW, state=os.path.join(self.w.state, "absent"))
        d = day(a, "2026-12-21")
        self.assertEqual([d["dispatches"], d["jobs"], d["messages"]], ["unknown"] * 3)
        self.assertEqual(a["sources"], {"transcripts": "ok", "ledger": "unknown", "jobs": "unknown", "messages": "unknown"})
        self.assertEqual(day(dc.daily_activity(self.w.home, days=1, now=NOW), "2026-12-21")["jobs"], "unknown")   # no state named: none read

    def test_the_window_is_whole_utc_days_ending_today_a_fraction_rounds_up_and_a_day_on_the_edge_is_in(self):
        self.assertEqual(list(self.w.read(1)["by_day"]), ["2026-12-21"])
        self.assertEqual(list(self.w.read(2.1)["by_day"]), ["2026-12-19", "2026-12-20", "2026-12-21"])
        self.assertEqual(dc.window(1, util.date_parse_ms("2026-12-21T00:00:00.000Z"))[0], ["2026-12-21"])
        self.assertEqual(dc.window(1, util.date_parse_ms("2026-12-20T23:59:59.999Z"))[0], ["2026-12-20"])

    def test_the_account_is_a_fingerprint_marked_current_and_neither_an_email_nor_a_token_leaves(self):
        email = "someone@example.invalid"
        for ident, want in (({"claude_account": {"via": "setup-token", "token_sha256_12": "0123456789ab", "email": None}}, "0123456789ab"),
                            ({"claude_account": {"email": email}}, util.sha12(email)), ({"claude_account": None}, "unknown"), (None, "unknown")):
            a = self.w.read(1, ident=ident)
            self.assertEqual(a["account"], {"fingerprint": want, "basis": "current"})
            self.assertNotIn(email, json.dumps(a))

    def test_nothing_but_numbers_the_day_keys_and_fixed_words_leave(self):
        w = self.w
        w.transcript("s1", assistant("2026-12-21T01:00:00Z", "req-planted"))
        w.state_file("gzcoord-sent.jsonl", json.dumps({"id": "mid-planted", "sha256": SECRET, "at": "2026-12-21T01:00:00Z"}) + "\n")
        w.state_file("jobs.json", json.dumps({"jobs": [{"id": "j-planted", "title": SECRET, "log": [{"at": "2026-12-21T01:00:00Z", "state": "done", "note": SECRET}]}]}))
        text = json.dumps(w.read(1))
        for planted in (SECRET, "req-planted", "mid-planted", "j-planted", w.home, w.state):
            self.assertNotIn(planted, text)

    def test_the_op_is_registered_in_both_places_a_request_names_it_and_a_collect_answers_it(self):
        self.assertIn("activity", opnames.OPS)
        self.assertIn("activity", ops.OPS)
        self.assertNotIn("activity", opnames.PUBLIC_OPS)   # a read for operators only
        w = self.w
        w.state_file("jobs.json", json.dumps({"jobs": []}))
        out = ops.collect("activity", {"home": w.home, "state": w.state, "days": 1, "who": {"agent": "x"}})
        self.assertEqual(list(out), ["activity"])
        self.assertEqual(out["activity"]["status"], "ok")
        self.assertEqual(list(out["activity"]["by_day"]), [dc.day_of(__import__("time").time() * 1000)])


def placed(*logins):
    return [{"login": l, "host": "h", "address": f"h/{l}"} for l in logins]


def reply(login, data):
    return {"kind": "reply", "from": f"h/{login}", "op": "activity", "data": data}


def answer(sessions=2, jobs=None, **extra):
    day_ = {"sessions": sessions, "active_hours": 3, "compactions": 1,
            "dispatches": {"code-low": 1, "code-review": 2, "other": 0}, "usage_limit": 0, "overloaded": 4,
            "jobs": jobs or {"added": 1, "started": 2, "blocked": 0, "delivered": 1, "done": 1}, "messages": {"sent": 5, "received": 6}, **extra}
    return {"activity": {"status": "ok", "days": 2, "account": {"fingerprint": "183a68e97389", "basis": "current"},
                         "by_day": {"2026-12-20": day_, "2026-12-21": dict(day_)}}}


class Table(unittest.TestCase):
    def rows(self, logins, replies):
        return ctl.rows(placed(*logins), replies)

    def test_parse_args_takes_days_with_activity_and_still_refuses_it_with_any_other_verb(self):
        self.assertEqual(ctl.parse_args(["all", "activity", "--days", "3"])["days"], 3)
        self.assertEqual(ctl.parse_args(["all", "activity"])["timeout"], 60)
        with self.assertRaisesRegex(ctl.CtlError, "--days"):
            ctl.parse_args(["all", "status", "--days", "3"])
        with self.assertRaisesRegex(ctl.CtlError, "--days"):
            ctl.parse_args(["all", "activity", "--days", "0"])

    def test_the_table_sums_the_window_per_login_and_a_single_login_also_gets_its_days_the_fleet_line_counts_the_answers(self):
        one = ctl.table("activity", self.rows(["a"], [reply("a", answer())])).splitlines()
        self.assertEqual(len(one), 1 + 1 + 2 + 1)   # header, the sum, two days, the fleet line
        self.assertRegex(one[1], r"^a\s+183a68e97389\s+2 days\s+4\s+6\s+2\s+6\s+0\s+8\s+2/4/0/2/2\s+10/12$")
        self.assertRegex(one[2], r"2026-12-20\s+2\s+3\s+1\s+3\s+0\s+4\s+1/2/0/1/1\s+5/6$")
        self.assertEqual(one[-1], "1 of 1 answered")
        two = ctl.table("activity", self.rows(["a", "b"], [reply("a", answer()), reply("b", answer(sessions=7))])).splitlines()
        self.assertEqual(len(two), 1 + 2 + 1)   # no day lines for a fleet
        self.assertEqual(two[-1], "2 of 2 answered")

    def test_a_field_unknown_on_any_day_is_unknown_for_the_window_never_a_sum_of_the_rest(self):
        data = answer()
        data["activity"]["by_day"]["2026-12-21"]["sessions"] = "unknown"
        data["activity"]["by_day"]["2026-12-21"]["jobs"] = "unknown"
        line_ = ctl.table("activity", self.rows(["a"], [reply("a", data)])).splitlines()[1]
        self.assertRegex(line_, r"2 days\s+unknown\s+6\s+2\s+6\s+0\s+8\s+unknown\s+10/12$")

    def test_a_silent_login_an_agentd_without_the_op_and_a_failed_section_each_say_so_on_their_own_row(self):
        rs = self.rows(["a", "b", "c", "d"], [reply("a", answer()), reply("c", {"agentd": {"pid": 1}}), reply("d", {"activity": {"status": "failed", "error": "boom"}})])
        lines = ctl.table("activity", rs).splitlines()
        self.assertRegex(lines[2], r"^b\s+no answer\b.*older than the activity op")
        self.assertRegex(lines[3], r"^c\s+unknown op: activity$")
        self.assertRegex(lines[4], r"^d\s+failed\s+boom$")
        self.assertEqual(lines[-1], "1 of 4 answered")


if __name__ == "__main__":
    unittest.main()
