#!/usr/bin/env python3
"""agentd records each account's weekly usage reset (tools/fabric/control/usage_resets.py, wired by agentd.keep_accounts):
one key, usage_resets.weekly, set in the store's account file from each template's probe, every other byte kept (sibling
keys under usage_resets too); a probe that carries no reset leaves the field as it was. The store is faked at its seams
(tokens, probe, path, lock, put); the probe's shape is usage.probe_account's."""
from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import agentd, usage_resets as R  # noqa: E402

OWNER_FILE = (
    '{\n'
    '    "account": "claude-a",\n'
    '    "plan": "Max 20x",\n'
    '    "payment": {"card": "visa \\u2022\\u2022\\u2022\\u2022 4242",   "note": "caf\\u00e9"},\n'
    '    "api_credit": 12.50\n'
    '}\n')
WEEKLY = {"weekday": "thursday", "time_utc": "12:00", "next": "2026-10-01T12:00Z"}


def reading(resets="2026-10-01T12:00:00.000Z", status="ok"):
    """What usage.probe_account gives: the windows from the headers."""
    if status != "ok":
        return {"status": status}
    return {"status": "ok", "five_hour": {"utilization": 0.04, "resets_at": "2026-09-24T23:00:00.000Z"},
            "seven_day": {"utilization": 0.76, "resets_at": resets}, "organization_id": "org", "workspace_id": None,
            "overage": {"status": None, "disabled_reason": None}}


class Store(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="usage-resets-")
        self.addCleanup(t.cleanup)
        self.dir = t.name
        self.puts: list[dict[str, str]] = []
        self.said: list[str] = []

    def path(self, slug):
        return os.path.join(self.dir, f"{slug}.json")

    def seed(self, slug, text):
        with open(self.path(slug), "w", encoding="utf-8") as fh:
            fh.write(text)

    def text(self, slug):
        with open(self.path(slug), encoding="utf-8") as fh:
            return fh.read()

    def put(self, tree, expect_head=None):
        self.assertEqual(expect_head, "head-1", "the write is pinned to the head the files were read at")
        files = {}
        for f in os.listdir(os.path.join(tree, "accounts")):
            with open(os.path.join(tree, "accounts", f), encoding="utf-8") as fh:
                files[f] = fh.read()
        self.puts.append(files)
        for f, t in files.items():
            self.seed(f[:-5], t)
        return {"changed": True}

    @contextlib.contextmanager
    def locked(self):
        yield "head-1"

    def record(self, readings, **kw):
        """`readings`: slug → a probe reading (dict), None for a template with no token, or an exception to raise."""
        self.pushed = 0
        self.probed: list[str] = []

        def push():
            self.pushed += 1

        def probe(tok):
            self.probed.append(tok)
            r = readings[tok[len("tok-"):]]
            if isinstance(r, Exception):
                raise r
            return r
        tokens = {slug: (None if r is None else "tok-" + slug) for slug, r in readings.items()}
        return R.record(tokens=lambda: tokens, probe=probe, path_of=self.path, put=kw.pop("put", self.put),
                        locked=kw.pop("locked", self.locked), push_ahead=kw.pop("push_ahead", push),
                        present=lambda: True, say=self.said.append)


class Record(Store):
    def test_a_template_with_a_reset_writes_usage_resets_and_keeps_every_other_byte(self):
        self.seed("claude-a", OWNER_FILE)
        self.assertEqual(self.record({"claude-a": reading()}), {"claude-a": "updated"})
        out = self.text("claude-a")
        self.assertEqual(json.loads(out)["usage_resets"], {"weekly": WEEKLY})
        self.assertTrue(out.startswith(OWNER_FILE[:OWNER_FILE.index("\n}")] + ",\n    \"usage_resets\""), out)
        self.assertIn('visa \\u2022\\u2022', out)
        self.assertIn('4242",   "note"', out)
        self.assertEqual({k: v for k, v in json.loads(out).items() if k != "usage_resets"}, json.loads(OWNER_FILE))

    def test_an_account_with_a_template_and_no_sign_in_is_written(self):
        # No sign-in is consulted anywhere in record(): the template is the whole source.
        self.assertEqual(self.record({"claude-b": reading()}), {"claude-b": "created"})
        self.assertEqual(json.loads(self.text("claude-b")), {"account": "claude-b", "usage_resets": {"weekly": WEEKLY}})

    def test_every_template_in_the_store_is_written_not_one_slug(self):
        out = self.record({"claude-a": reading(), "claude-b": reading(), "claude-c": reading("2026-10-02T09:30:00.000Z")})
        self.assertEqual(out, {"claude-a": "created", "claude-b": "created", "claude-c": "created"})
        self.assertEqual(len(self.puts), 1)
        self.assertEqual(json.loads(self.text("claude-c"))["usage_resets"]["weekly"],
                         {"weekday": "friday", "time_utc": "09:30", "next": "2026-10-02T09:30Z"})

    def test_a_sign_in_reading_no_report_does_not_stop_its_templates_write(self):
        # agentd.keep_accounts: the sign-in read fails and says so, and the record still runs.
        class Keeper:
            def refresh(self):
                return {"accounts": [{"slug": "claude-a", "status": "no-report", "error": "no report"}]}
        said, got = [], []
        agentd.keep_accounts(Keeper(), lambda: True, lambda: got.append(self.record({"claude-a": reading()})), said.append)
        self.assertEqual(said, ["agentd: account claude-a: no-report (no report)"])
        self.assertEqual(got, [{"claude-a": "created"}])
        self.assertEqual(json.loads(self.text("claude-a"))["usage_resets"]["weekly"], WEEKLY)

    def test_next_is_the_reset_to_the_minute_in_the_owners_shape(self):
        for at, nxt in (("2026-12-10T17:59:59.620Z", "2026-12-10T18:00Z"), ("2026-12-10T18:00:00.160Z", "2026-12-10T18:00Z"),
                        ("2026-12-10T18:00:29.000Z", "2026-12-10T18:00Z"), ("2026-12-10T18:00:31.000Z", "2026-12-10T18:01Z")):
            with self.subTest(at=at):
                self.puts.clear()
                self.record({"claude-n": reading(at)})
                self.assertEqual(json.loads(self.text("claude-n"))["usage_resets"]["weekly"]["next"], nxt)
                os.remove(self.path("claude-n"))

    def test_two_reads_that_differ_by_sub_second_jitter_make_one_write(self):
        self.record({"claude-a": reading("2026-12-10T17:59:59.620Z")})
        self.assertEqual(self.record({"claude-a": reading("2026-12-10T18:00:00.160Z")}), {"claude-a": "unchanged"})
        self.assertEqual(len(self.puts), 1)
        self.assertEqual(self.record({"claude-a": reading("2026-12-17T18:00:00.160Z")}), {"claude-a": "updated"})
        self.assertEqual(len(self.puts), 2, "positive control: the next week's reset is a new value")

    def test_sibling_keys_under_usage_resets_survive_byte_for_byte(self):
        sib = ('{\n  "account": "claude-a",\n  "usage_resets": {\n    "five_hour": {"next": "x",  "n": 1e3},\n'
               '    "measured_on": "2026-10-24",\n    "weekly": {"old": 1},\n    "source": "owner"\n  },\n  "z": 1\n}\n')
        self.seed("claude-a", sib)
        self.record({"claude-a": reading()})
        want = sib.replace('{"old": 1}', '{\n        "weekday": "thursday",\n        "time_utc": "12:00",\n        "next": "2026-10-01T12:00Z"\n    }')
        self.assertEqual(self.text("claude-a"), want)
        # a usage_resets with no weekly gets it appended, the siblings untouched
        self.seed("claude-a", sib.replace('    "weekly": {"old": 1},\n', ""))
        self.record({"claude-a": reading()})
        out = self.text("claude-a")
        self.assertIn('"five_hour": {"next": "x",  "n": 1e3}', out)
        self.assertEqual(json.loads(out)["usage_resets"]["weekly"], WEEKLY)
        self.assertEqual(json.loads(out)["usage_resets"]["source"], "owner")

    def test_a_usage_resets_that_is_not_an_object_is_refused_by_name(self):
        for v in ('[1]', '"x"', 'null', '3'):
            with self.subTest(v=v):
                text = '{"account": "claude-a", "usage_resets": %s}\n' % v
                self.seed("claude-a", text)
                self.assertEqual(self.record({"claude-a": reading()}), {"claude-a": "refused: the key 'usage_resets' is not an object"})
                self.assertEqual(self.text("claude-a"), text)
        self.assertEqual(self.puts, [])

    def test_a_probe_without_a_reset_leaves_the_file_and_the_field_as_they_were(self):
        keep = OWNER_FILE.replace('"api_credit": 12.50', '"api_credit": 12.50,\n    "usage_resets": {"weekly": {"old": 1}}')
        failed = "agentd: usage resets: claude-a: the probe gave no reading"
        for none, line in ((reading(status="read-failed"), failed), ({"status": "read-failed", "http": 401}, failed + " (HTTP 401)"),
                           ({"status": "ok"}, None), ({"status": "ok", "seven_day": None}, None), (reading(resets=None), None),
                           (reading(resets="soon"), None), (reading(resets=12345), None), (None, None),
                           (RuntimeError("tok-claude-a"), failed), ("junk", failed), (reading("99999999999-01-01T00:00:00Z"), None)):
            with self.subTest(none=none):
                self.said.clear()
                self.seed("claude-a", keep)
                self.assertEqual(self.record({"claude-a": none}), {})
                self.assertEqual(self.text("claude-a"), keep)
                self.assertEqual(self.said, [line] if line else [])
                self.assertFalse(any("tok-" in m for m in self.said), "an exception's text may quote the token")
        self.assertEqual(self.puts, [])
        self.assertEqual(self.record({}), {})

    def test_positive_control_the_same_file_changes_when_the_probe_carries_a_reset(self):
        keep = OWNER_FILE.replace('"api_credit": 12.50', '"api_credit": 12.50,\n    "usage_resets": {"weekly": {"old": 1}}')
        self.seed("claude-a", keep)
        self.record({"claude-a": reading()})
        self.assertEqual(json.loads(self.text("claude-a"))["usage_resets"], {"weekly": WEEKLY})

    def test_the_probe_s_59_second_is_rounded_to_the_hour(self):
        self.record({"claude-a": reading("2026-09-28T15:59:59Z")})
        w = json.loads(self.text("claude-a"))["usage_resets"]["weekly"]
        self.assertEqual((w["weekday"], w["time_utc"], w["next"]), ("monday", "16:00", "2026-09-28T16:00Z"))

    def test_one_commit_for_every_changed_file_and_a_refused_file_does_not_stop_the_others(self):
        self.seed("claude-a", OWNER_FILE)
        self.seed("claude-c", "{ not json")
        out = self.record({"claude-a": reading(), "claude-c": reading(), "claude-b": reading(), "claude-d": reading(status="read-failed")})
        self.assertEqual(out, {"claude-a": "updated", "claude-b": "created", "claude-c": "refused: not valid JSON"})
        self.assertEqual(len(self.puts), 1)
        self.assertEqual(sorted(self.puts[0]), ["claude-a.json", "claude-b.json"])
        self.assertEqual(self.text("claude-c"), "{ not json")
        self.assertEqual(self.said, ["agentd: usage resets: claude-d: the probe gave no reading",
                                     "agentd: usage resets: claude-c: refused: not valid JSON"])

    def test_a_slug_that_is_no_file_name_is_ignored(self):
        self.assertEqual(self.record({"../x": reading(), "A b": reading(), "": reading()}), {})
        self.assertEqual(self.puts, [])

    def test_a_store_failure_is_one_line_and_never_raised(self):
        self.seed("claude-a", OWNER_FILE)

        def boom(tree, expect_head=None):
            raise RuntimeError("the store moved while the files were being prepared; nothing written")
        self.assertEqual(self.record({"claude-a": reading()}, put=boom), {})
        self.assertEqual(self.text("claude-a"), OWNER_FILE)
        self.assertEqual(len(self.said), 1)
        self.assertIn("nothing written", self.said[0])

        @contextlib.contextmanager
        def no_store():
            raise OSError("no store")
            yield
        self.assertEqual(self.record({"claude-a": reading()}, locked=no_store), {})
        self.assertEqual(len(self.said), 2)

    def test_an_account_with_no_store_says_nothing_and_probes_nothing(self):
        probed = []
        out = R.record(tokens=lambda: {"claude-a": "tok"}, probe=lambda t: probed.append(t) or reading(), present=lambda: False,
                       say=self.said.append)
        self.assertEqual((out, probed, self.said), ({}, [], []))

    def test_a_store_with_no_template_takes_no_lock_and_says_nothing(self):
        # Every agent account has a store; the lock fetches and rebases it, so the answer must come before the lock.
        env = os.path.join(self.dir, "store", "env")
        os.makedirs(env)
        open(os.path.join(env, "GH_TOKEN.gpg"), "w").close()
        locks, probed = [], []

        @contextlib.contextmanager
        def locked():
            locks.append(1)
            yield "head-1"
        old = os.environ.get("AGENT_FABRIC_SECRET_STORE")
        os.environ["AGENT_FABRIC_SECRET_STORE"] = os.path.join(self.dir, "store")
        try:
            run = lambda: R.record(tokens=lambda: {}, probe=lambda t: probed.append(t) or reading(), path_of=self.path,  # noqa: E731
                                   put=self.put, locked=locked, push_ahead=lambda: None, say=self.said.append)
            self.assertEqual((run(), locks, probed, self.said), ({}, [], [], []))
            open(os.path.join(env, "CLAUDE_ACCOUNT_A.gpg"), "w").close()
            run()
            self.assertEqual(locks, [1], "positive control: a store that names a template is read under the lock")
        finally:
            if old is None:
                os.environ.pop("AGENT_FABRIC_SECRET_STORE", None)
            else:
                os.environ["AGENT_FABRIC_SECRET_STORE"] = old


class Review(Store):
    def test_a_deeply_nested_file_is_refused_by_name_and_the_others_are_written(self):
        self.seed("claude-a", '{"a": ' + "[" * 200000 + "]" * 200000 + "}")
        out = self.record({"claude-a": reading(), "claude-b": reading()})
        self.assertEqual(out, {"claude-a": "refused: not valid JSON", "claude-b": "created"})
        self.assertEqual(sorted(self.puts[0]), ["claude-b.json"])
        self.assertEqual(self.said, ["agentd: usage resets: claude-a: refused: not valid JSON"])

    def test_the_real_settings_put_runs_on_a_worker_thread(self):
        from secretstore import settings
        got = []

        def go():
            try:
                settings.settings_put(self.dir)
            except BaseException as e:  # noqa: BLE001
                got.append(e)
        os.makedirs(os.path.join(self.dir, "accounts"))
        t = threading.Thread(target=go)
        t.start()
        t.join()
        self.assertEqual(len(got), 1)
        self.assertNotIsInstance(got[0], ValueError, "signal.signal is not called off the main thread")

    def test_a_failure_says_a_commit_may_stand_unless_nothing_was_written(self):
        self.seed("claude-a", OWNER_FILE)

        def push_failed(tree, expect_head=None):
            raise RuntimeError("git push failed")
        self.record({"claude-a": reading()}, put=push_failed)
        self.assertTrue(self.said[-1].endswith("(a commit may be made but not pushed)"), self.said)

    def test_a_tick_with_nothing_changed_still_pushes_a_commit_left_ahead(self):
        self.seed("claude-a", OWNER_FILE)
        self.record({"claude-a": reading()})
        self.assertEqual(self.pushed, 0, "a write pushes in settings_put")
        self.record({"claude-a": reading()})
        self.assertEqual(self.pushed, 1)

        def bad_push():
            raise RuntimeError("remote down")
        self.assertEqual(self.record({"claude-a": reading()}, push_ahead=bad_push), {})
        self.assertIn("remote down", self.said[-1])


class Keep(unittest.TestCase):
    class Keeper:
        def __init__(self, r=None, exc=None):
            self.r, self.exc, self.n = r, exc, 0

        def refresh(self):
            self.n += 1
            if self.exc:
                raise self.exc
            return self.r

    def run_keep(self, keeper, present=True, record=None):
        said, got = [], []
        agentd.keep_accounts(keeper, lambda: present, record or (lambda: got.append("recorded")), said.append)
        return said, got

    def test_a_failed_sign_in_row_is_said_and_the_record_runs(self):
        r = {"accounts": [{"slug": "claude-a", "status": "ok"}, {"slug": "claude-b", "status": "failed", "error": "boom"}]}
        said, got = self.run_keep(self.Keeper(r))
        self.assertEqual(got, ["recorded"])
        self.assertEqual(said, ["agentd: account claude-b: failed (boom)"])

    def test_no_sign_in_reads_nothing_and_still_records_the_templates(self):
        k = self.Keeper({"accounts": []})
        said, got = self.run_keep(k, present=False)
        self.assertEqual((k.n, said, got), (0, [], ["recorded"]))

    def test_a_failed_sign_in_read_is_said_and_the_record_runs(self):
        said, got = self.run_keep(self.Keeper(exc=RuntimeError("x")))
        self.assertEqual((said, got), (["agentd: accounts: x"], ["recorded"]))

    def test_a_record_that_raises_does_not_end_the_tick(self):
        def bad():
            raise RuntimeError("no store")
        said, _ = self.run_keep(self.Keeper({"accounts": []}), record=bad)
        self.assertEqual(said, ["agentd: usage resets: no store"])


class Background(unittest.TestCase):
    """F1 of the review of j250: a record that never returns must not hold the keeper's tick."""

    def test_a_stalled_record_does_not_hold_the_tick_and_the_next_is_skipped_by_name(self):
        import threading
        started, release, calls, said = threading.Event(), threading.Event(), [], []

        def stalled():
            calls.append(len(calls))
            started.set()
            release.wait(30)
        start = agentd.background_record(stalled, said.append)
        try:
            start()                      # returns while stalled() is still blocked
            self.assertTrue(started.wait(10))
            start()
            self.assertEqual(calls, [0])
            self.assertEqual(said, ["agentd: usage resets: the last record is still running; this tick is not recorded"])
        finally:
            release.set()
        start.wait(10)
        start()                          # positive control: a free store records again
        start.wait(10)
        self.assertEqual(calls, [0, 1])

    def test_a_raising_record_is_one_line_and_the_next_runs(self):
        said, n = [], []

        def bad():
            n.append(1)
            raise RuntimeError("no store")
        start = agentd.background_record(bad, said.append)
        for _ in range(2):
            start()
            start.wait(10)
        self.assertEqual((n, said), ([1, 1], ["agentd: usage resets: no store"] * 2))


if __name__ == "__main__":
    unittest.main()
