#!/usr/bin/env python3
"""A reply's parts and a fan-out's asks reach the receiver once the child is back (j329, j334; ADR-029 rule 18).

Two layers. A scripted child (no process) drives the order, the retry, the bound and the journal line exactly; one real
Child over tests/fake_interweave_human.py with a child that stops reading once proves the wedged-child kill is survived by
a fan-out of 32 sends.
"""
from __future__ import annotations

import os
import sys
import threading
import time
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from gzcoord.carrier import control_link as cc  # noqa: E402
from test_gzcoord_carrier_control_link import FAKE, PEERS, Scratch, until, reply, request  # noqa: E402

N_PARTS = 5


class ScriptedChild:
    """What Carrier reads of a Child: state, send, settle, wait_ok, pause. `script` maps the Nth hand-over (from 1)
    to a failure word: "ended" (the child ended under it), "silent" (no answer in time), "refused" (the daemon refused it)."""

    def __init__(self, script: dict[int, str] | None = None, back_after: int = 0) -> None:
        self.script, self.back_after = script or {}, back_after
        self.max_handed = 10**9   # wait_ok brings the child back only while fewer hand-overs than this were made
        self.state = "ok"
        self.events: list[tuple[str, str]] = []   # ("send"|"settle"|"pause"|"wait_ok", record id or "")
        self.delivered: list[str] = []            # record ids the receiver took, in arrival order
        self.handed = 0
        self.pauses: list[float] = []
        self._ids: dict[str, str] = {}
        self.stopped = threading.Event()

    def send(self, conversation: str, text: str, wait_s: float = cc.SEND_WAIT_S) -> cc.Send:
        rid = cc.unframe(text)["id"]
        self.handed += 1
        self.events.append(("send", rid))
        if self.state != "ok":
            s = cc.failed(f"the InterWeave channel is {self.state}")
            return s
        how = self.script.get(self.handed)
        s = cc.Send(f"t{self.handed}")
        self._ids[s.ref] = rid
        if how is None:
            self.delivered.append(rid)
            s.finish(True)
        elif how == "ended":
            self.state = "restarting"
            s.finish(False, "the child ended")
        elif how == "refused":
            s.finish(False, "the daemon refused it: busy")   # the word the human client prints for Overloaded
        elif how == "restarting":
            self.state = "restarting"
            s.finish(False, "the InterWeave channel is restarting")
        # "silent": never finished
        return s

    def settle(self, send: cc.Send, wait_s: float) -> tuple[bool, str]:
        self.events.append(("settle", self._ids.get(send.ref, "")))
        if send._done.is_set():
            return send.ok, send.why
        return False, f"no answer from the child in {max(0.0, wait_s):g} s"

    def wait_ok(self, timeout_s: float) -> bool:
        self.events.append(("wait_ok", ""))
        if self.state == "ok":
            return True
        if self.state == "restarting" and self.back_after >= 0 and timeout_s > 0 and self.handed < self.max_handed:
            self.state = "ok"
            return True
        return False

    def pause(self, seconds: float) -> bool:
        self.pauses.append(seconds)
        return False


def carrier_over(test: Scratch, child: ScriptedChild, logs: list[str]) -> cc.Carrier:
    rows = [{"login": n, "peer_id": p} for n, p in PEERS.items()]
    directory = cc.Directory(lambda: rows, "h", lambda: {"h/alice", "h/bob", "h/op"}, log=logs.append)
    arrivals = cc.ArrivalLog(os.path.join(test.scratch(), "arrivals.jsonl"), "agentd", log=logs.append)
    return cc.Carrier(directory=directory, child=child, me="h/alice", on_request=lambda r, s: None, arrivals=arrivals, log=logs.append)


def parts(n: int = N_PARTS) -> list[dict]:
    first = reply(rid="p0", to="q1", frm="h/alice", op="memory", data={"parts": n - 1})
    rest = [reply(rid=f"p{i}", to="q1", frm="h/alice", op="memory", data={"part": {"slug": "s", "part": i, "parts": n - 1, "chunk": "x"}})
            for i in range(1, n)]
    return [first, *rest]


class PartsInOrder(Scratch):
    def run_with(self, child: ScriptedChild, bound: float | None = 60.0, records: list[dict] | None = None):
        logs: list[str] = []
        records = records or parts()
        carrier_over(self, child, logs).reply_in_order(request(rid="q1", frm="h/bob", op="memory"), records, bound)
        return logs, [r["id"] for r in records]

    def test_every_part_is_delivered_once_in_order_when_nothing_fails(self):
        child = ScriptedChild()
        logs, ids = self.run_with(child)
        self.assertEqual((child.delivered, logs), (ids, []))

    def test_each_part_is_settled_before_the_next_is_handed_over(self):
        child = ScriptedChild()
        _, ids = self.run_with(child)
        self.assertEqual(child.events, [e for i in ids for e in (("send", i), ("settle", i))])

    def test_a_part_the_child_ended_under_is_sent_again_under_its_own_id_and_none_is_sent_twice(self):
        for k in range(1, N_PARTS + 1):
            for how in ("ended", "silent", "refused"):
                with self.subTest(part=k, how=how):
                    child = ScriptedChild({k: how})
                    logs, ids = self.run_with(child)
                    self.assertEqual(child.delivered, ids, "all of them, in order, each once")
                    self.assertEqual(logs, [])
                    sent = [r for e, r in child.events if e == "send"]
                    self.assertEqual(sent, ids[:k] + [ids[k - 1]] + ids[k:], "only the failed part went twice, with the first try's id")
                    self.assertEqual(child.pauses, [cc.BACKOFF_S[0]])

    def test_a_part_that_fails_twice_waits_the_next_backoff(self):
        child = ScriptedChild({2: "refused", 3: "refused"})
        self.run_with(child)
        self.assertEqual(child.pauses, list(cc.BACKOFF_S[:2]))

    def test_a_part_still_unsent_at_the_bound_is_journalled_with_its_number_and_the_replys_id_and_so_are_the_ones_after_it(self):
        child = ScriptedChild({3: "ended"}, back_after=-1)   # the child never comes back
        logs, ids = self.run_with(child, bound=5.0)
        self.assertEqual(child.delivered, ids[:2])
        self.assertEqual(len(logs), N_PARTS - 2, logs)
        for line, rid, n in zip(logs, ids[2:], range(2, N_PARTS)):
            self.assertIn(cc.short_id(rid), line)
            self.assertIn("part %d of %d of s" % (n, N_PARTS - 1), line)
            self.assertIn("not sent within 5 s", line)
            self.assertIn("q1", line)
        self.assertIn("the child ended", logs[0], "the first names what went wrong")

    def test_a_reply_that_is_not_a_memory_reply_is_one_attempt_as_before(self):
        child = ScriptedChild({1: "ended"})
        logs: list[str] = []
        carrier_over(self, child, logs).reply(request(rid="q1", frm="h/bob", op="ping"), reply(rid="p1"))
        self.assertEqual((child.handed, child.pauses, child.delivered), (1, [], []))
        self.assertEqual(len(logs), 1)
        self.assertIn("not sent: the child ended", logs[0])
        self.assertNotIn("within", logs[0])

    def test_a_sender_with_no_roster_row_is_not_retried(self):
        child = ScriptedChild()
        logs: list[str] = []
        carrier_over(self, child, logs).reply_in_order(request(rid="q1", frm="h/stranger", op="memory"), parts(3), 60.0)
        self.assertEqual((child.handed, child.pauses), (0, []))
        self.assertEqual(len(logs), 3)
        self.assertIn("no roster row", logs[0])

    def test_an_off_channel_fails_at_once_and_is_not_waited_for(self):
        child = ScriptedChild()
        child.state = "off"
        logs: list[str] = []
        started = time.monotonic()
        results = carrier_over(self, child, logs).send_to(["h/bob"], request(), 30.0, retry=True)
        self.assertEqual(results, {"h/bob": (False, "the InterWeave channel is off")})
        self.assertEqual((child.handed, child.pauses), (1, []))
        self.assertLess(time.monotonic() - started, 5)

    def test_every_way_a_send_dies_with_the_child_is_retried_and_the_daemons_overloaded_in_both_spellings(self):
        for why in ("the child's input is closed ([Errno 32] Broken pipe)", "the InterWeave channel is ok", "the InterWeave channel is restarting",
                    "the child does not drain its input", "the child ended", "the daemon refused it: busy", "the daemon refused it: Overloaded"):
            with self.subTest(why=why):
                self.assertTrue(cc._transient(why))
        for why in ("the InterWeave channel is off", "no roster row", "this account (only a request may loop back)",
                    "the child refused the line: x", "the daemon refused it: route-unavailable"):
            with self.subTest(why=why):
                self.assertFalse(cc._transient(why))

    def test_a_send_that_failed_on_a_closed_pipe_is_handed_over_again_once_the_child_is_back(self):
        child = ScriptedChild()
        sends = []

        def send(conversation, text, wait_s=cc.SEND_WAIT_S, _real=child.send):
            sends.append(1)
            if len(sends) == 1:
                child.state = "restarting"
                return cc.failed("the child's input is closed ([Errno 32] Broken pipe)")
            return _real(conversation, text, wait_s)
        child.send = send   # type: ignore[method-assign]
        results = carrier_over(self, child, []).send_to(["h/bob"], request(), 30.0, retry=True)
        self.assertEqual(results, {"h/bob": (True, "")})
        self.assertEqual(len(sends), 2)

    def test_a_refused_line_is_not_retried(self):
        for why in ("the child refused the line: too long", "the daemon refused it: route-unavailable"):
            with self.subTest(why=why):
                child = ScriptedChild()
                child.send = lambda c, t, w=0, _why=why: cc.failed(_why)   # type: ignore[method-assign]
                results = carrier_over(self, child, []).send_to(["h/bob"], request(), 30.0, retry=True)
                self.assertEqual(results, {"h/bob": (False, why)})
                self.assertEqual(child.pauses, [])

    def test_a_later_never_sent_reason_does_not_hide_an_earlier_one_that_may_have_been_delivered(self):
        child = ScriptedChild({1: "ended", 2: "restarting"})
        child.max_handed = 2   # the child is not back for a third try
        results = carrier_over(self, child, []).send_to(["h/bob"], request(), 30.0, retry=True)
        self.assertEqual(results, {"h/bob": (False, "the child ended")})
        self.assertFalse(cc.never_sent(results["h/bob"][1]), "unknown stays unknown")
        self.assertEqual(child.handed, 2)

    def test_a_retry_is_stopped_by_the_child_being_stopped(self):
        child = ScriptedChild({1: "ended"})
        child.pause = lambda seconds: True   # type: ignore[method-assign]
        logs: list[str] = []
        carrier_over(self, child, logs).reply_in_order(request(rid="q1", frm="h/bob", op="memory"), parts(3), 60.0)
        self.assertEqual(child.handed, 1)
        self.assertEqual(len(logs), 3)


class FanOut(Scratch):
    def test_a_fan_out_of_32_loses_none_to_a_child_that_stops_reading(self):
        """The real Child: the first one prints ready and never reads again, so the fourth line past the pipe's 64 KiB
        stalls WRITE_WAIT_S and the child is ended as wedged under every send it held; its successor reads."""
        net, marker = self.scratch(), os.path.join(self.scratch(), "deaf-once")
        names = [f"n{i:02d}" for i in range(32)]
        rows = [{"login": n, "peer_id": "12D3KooW" + n.ljust(44, "Z")} for n in names]
        for row in rows:
            os.makedirs(os.path.join(net, row["peer_id"]))
        logs: list[str] = []
        env = {"PATH": os.environ["PATH"], "FAKE_NET": net, "FAKE_PEER": PEERS["op"], "FAKE_DEAF_ONCE": marker}
        child = cc.Child([sys.executable, FAKE, *cc.LISTEN_ARGS], env, lambda ev: None, log=logs.append, backoff=(0.05,))
        directory = cc.Directory(lambda: rows, "h", lambda: {f"h/{n}" for n in names}, log=logs.append)
        arrivals = cc.ArrivalLog(os.path.join(self.scratch(), "arrivals.jsonl"), "agentd", log=logs.append)
        carrier = cc.Carrier(directory=directory, child=child, me="h/op", on_request=lambda r, s: None, arrivals=arrivals, log=logs.append)
        self.addCleanup(carrier.stop)
        carrier.start()
        self.assertTrue(until(lambda: child.state == "ok"), logs)
        record = request(rid="q9", frm="h/op", op="memory", to=[f"h/{n}" for n in names], pad="y" * 20000)
        started = time.monotonic()
        results = carrier.send_to([f"h/{n}" for n in names], record, 90.0, retry=True)
        took = time.monotonic() - started
        self.assertEqual({a: r[0] for a, r in results.items()}, {f"h/{n}": True for n in names}, (results, logs))
        self.assertTrue(any("wedged" in line for line in logs), "the wedge happened: " + str(logs))
        self.assertLess(took, 60, "inside the budget")

    def test_without_retry_the_same_wedge_loses_sends_and_says_so(self):
        """Positive control for the test above: the failure is real without `retry`."""
        net, marker = self.scratch(), os.path.join(self.scratch(), "deaf-once")
        names = [f"n{i:02d}" for i in range(32)]
        rows = [{"login": n, "peer_id": "12D3KooW" + n.ljust(44, "Z")} for n in names]
        for row in rows:
            os.makedirs(os.path.join(net, row["peer_id"]))
        logs: list[str] = []
        env = {"PATH": os.environ["PATH"], "FAKE_NET": net, "FAKE_PEER": PEERS["op"], "FAKE_DEAF_ONCE": marker}
        child = cc.Child([sys.executable, FAKE, *cc.LISTEN_ARGS], env, lambda ev: None, log=logs.append, backoff=(0.05,))
        directory = cc.Directory(lambda: rows, "h", lambda: {f"h/{n}" for n in names}, log=logs.append)
        arrivals = cc.ArrivalLog(os.path.join(self.scratch(), "arrivals.jsonl"), "agentd", log=logs.append)
        carrier = cc.Carrier(directory=directory, child=child, me="h/op", on_request=lambda r, s: None, arrivals=arrivals, log=logs.append)
        self.addCleanup(carrier.stop)
        carrier.start()
        self.assertTrue(until(lambda: child.state == "ok"), logs)
        record = request(rid="q9", frm="h/op", op="memory", to=[f"h/{n}" for n in names], pad="y" * 20000)
        results = carrier.send_to([f"h/{n}" for n in names], record, 30.0)
        self.assertTrue(any(not r[0] for r in results.values()), results)


if __name__ == "__main__":
    unittest.main()
