#!/usr/bin/env python3
"""agentd on both carriers (agent-fabric ADR-029 rule 18), the account's side: the real agentd.main() in a thread of
this process, its relay a tests/test_control_agentd.py FakeRelay, its second carrier a real control_link.Carrier
over tests/fake_interweave_human.py children joined by a directory. The operator's end is a second Carrier of this
process (what the operator's agentd is to fabric-ctl). The background work main() starts beside the loop (the
tickers, the session watcher, the tools report) is replaced by nothing: it is not under test and would touch the
account. Nothing leaves this process or touches a live relay, daemon or home.
"""
from __future__ import annotations

import io
import hashlib
import json
import os
import platform
import socket
import sys
import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from control import agentd, ops  # noqa: E402
from control import sessions as sessions_mod, sign  # noqa: E402
from gzcoord.carrier import control_link as link  # noqa: E402
from test_control_agentd import FakeRelay, executable, iso, now_iso  # noqa: E402
from test_gzcoord_carrier_control_link import FAKE, PEERS, PLACED, ROWS, Node, Scratch, until  # noqa: E402

REGISTRY = {"hosts": {"h": {"operator": "op"}}, "placement": {"alice": "h", "bob": "h"}}


def body(rid: str, **over) -> dict:
    return {"v": 1, "kind": "request", "id": rid, "from": "h/op", "to": ["h/alice"], "op": "ping", "ts": now_iso(), "ttl_s": 30, **over}


class Base(Scratch):
    """No cases: the account's agentd running in this process, and the operator's carrier beside it."""
    carrier = "dual"
    token: str | None = "tok"   # what the account's token chain yields; None is an account the secrets sync never reached
    argv: list[str] | None = None
    registry: dict = REGISTRY
    wait_answer: dict | None = None   # what the relay's /api/wait answers at once, instead of holding the poll to its timeout

    def setUp(self) -> None:
        self.net, self.runtime, self.state, self.home = (self.scratch() for _ in range(4))
        self.operator = self.scratch()
        os.makedirs(os.path.join(self.operator, "runtime", "hosts"))
        with open(os.path.join(self.operator, "runtime", "hosts", "registry.json"), "w", encoding="utf-8") as fh:
            json.dump(self.registry, fh)
        self.argv_file = os.path.join(self.home, "argv")
        os.makedirs(os.path.join(self.home, ".local", "bin"))
        # The program agentd runs is where the pinned release's installer puts it: a wrapper, since the child's
        # environment is only what it needs to find its profile.
        program = os.path.join(self.home, ".local", "bin", "interweave-human")
        executable(program, f"#!/bin/sh\nFAKE_NET={self.net} FAKE_PEER={PEERS['alice']} FAKE_ARGV={self.argv_file} exec {sys.executable} {FAKE} \"$@\"\n")
        # agentd spawns it only if its digest is the release's (control_link.program_check): this release pins the wrapper.
        self.release = os.path.join(self.home, "release.json")
        with open(program, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        with open(self.release, "w", encoding="utf-8") as fh:
            json.dump({"current": "t", "releases": {"t": {platform.machine(): {"program_sha256": {"interweave-human": digest}}}}}, fh)
        self.relay = FakeRelay()
        self.relay.wait_answer = self.wait_answer
        self.addCleanup(self.relay.close)
        self.logs: list[str] = []
        self.tickers: dict[str, object] = {}   # every timer the daemon starts, by name: started never, callable by a test
        env = {"HOME": self.home, "XDG_RUNTIME_DIR": self.runtime, "AGENT_FABRIC_STATE_DIR": self.state, "AGENT_FABRIC_OPERATOR": self.operator,
               "CLAUDE_BRIDGE_URL": self.relay.url(), "FABRIC_CONTROL_CHANNEL": "test:control", "FABRIC_CONTROL_CARRIER": self.carrier,
               "PATH": os.environ["PATH"],
               "GZCOORD_CARRIER_RELEASE": self.release}
        p = mock.patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        who = {"host": "h", "agent": "alice", "project": None, "binding": None}
        directory = link.Directory(lambda: ROWS, "h", lambda: PLACED, log=self.logs.append)
        self.patches = [
            mock.patch.object(agentd.gzcoord, "whoami", return_value=who),
            mock.patch.object(agentd.gzcoord, "identity", return_value={"address": "h/alice", "slug": "alice"}),
            mock.patch.object(agentd.gzcoord, "inbox_root", return_value=self.state),
            mock.patch.object(agentd.gzcoord, "integration_config", return_value={"configured": False}),
            mock.patch.object(agentd.gzcoord, "token", return_value=self.token),
            mock.patch.object(agentd.gzcoord, "synced_token", return_value=self.token),
            mock.patch.object(link, "default_directory", return_value=directory),
            mock.patch.object(agentd, "POLL_S", 1),
            mock.patch.object(agentd, "watch_source", lambda *a, **k: None),
            mock.patch.object(agentd, "Ticker", lambda name, fn, *a, **k: (self.tickers.__setitem__(name, fn), SimpleNamespace(start=lambda: None))[1]),
            mock.patch.object(agentd, "start_tools_report", lambda *a, **k: SimpleNamespace(refresh_again=lambda: None)),
            mock.patch.object(sessions_mod, "StateWatcher", lambda **k: SimpleNamespace(tick=lambda: None)),
            mock.patch.object(agentd.pressure, "sampler", lambda: SimpleNamespace(tick=lambda: None)),
            mock.patch.object(agentd, "_stderr", self.logs.append),
        ]
        for q in self.patches:
            q.start()
            self.addCleanup(q.stop)
        self.leaver: list = []
        self.left: list = []   # every exit the daemon asks for: recorded, never made (os._exit would end the suite)
        real_leaver = agentd.leaver
        lv = mock.patch.object(agentd, "leaver", lambda *a, **k: (self.leaver.append(real_leaver(*a, exit=self.left.append, **k)), self.leaver[-1])[1])
        lv.start()
        self.addCleanup(lv.stop)
        self.stop = threading.Event()
        self.ctx_seen: list[dict] = []
        real_answer = agentd.answer

        def spying(request, ctx):
            self.ctx_seen.append({k: ctx.get(k) for k in ("part_bytes", "carrier_evidence_opts")})
            return real_answer(request, ctx)
        a = mock.patch.object(agentd, "answer", spying)
        a.start()
        self.addCleanup(a.stop)
        self.rc: list[int] = []   # main's return value: a thread's target return is otherwise lost
        self.thread = threading.Thread(target=lambda: self.rc.append(agentd.main(argv=self.argv, stop=self.stop)), daemon=True)
        self.thread.start()
        self.addCleanup(self.shutdown)
        if self.carrier != "interweave":   # InterWeave alone never polls: there is no wait to wait for
            self.relay.until_waiting()
        if self.carrier in ("dual", "interweave") and not self.argv:
            self.assertTrue(until(lambda: os.path.isdir(os.path.join(self.net, PEERS["alice"]))), self.logs)   # its child is up
        self.op = Node(self, self.net, "op", relay_off=self.carrier == "interweave")
        self.replies: list[tuple[dict, str]] = []
        self.op.carrier.watch("*", lambda r, s: None)

    def shutdown(self) -> None:
        self.stop.set()
        self.thread.join(timeout=15)
        agentd.run_exit_hooks()
        agentd.EXIT_HOOKS.clear()

    def watch(self, rid: str) -> list[tuple[dict, str]]:
        got: list[tuple[dict, str]] = []
        self.op.carrier.watch(rid, lambda r, s: got.append((r, s)))
        return got

    def send_iw(self, record: dict, via: Node | None = None) -> None:
        node = via or self.op
        ok, why = node.carrier.send_to(["h/alice"], record, 5)["h/alice"]
        self.assertTrue(ok, why)

    def relay_replies(self, rid: str) -> list[dict]:
        return [r for r in self.relay.replies() if r.get("in_reply_to") == rid]

    def barrier(self, rid: str, *, via: str) -> None:
        """Wait until a request sent after the one under test, on the carrier it came by, is answered: each carrier's inbox is
        read in order, so by then that earlier record has been judged and, were it to be answered, already was. The positive
        control and the bound of an assertion that nothing more happened, in place of a sleep."""
        got = self.watch(rid)
        if via == "relay":
            self.relay.add("h/op", json.dumps(body(rid)))
        else:
            self.send_iw(body(rid))
        self.assertTrue(until(lambda: got and self.relay_replies(rid)), self.logs)

    def arrival_verdicts(self) -> list[str]:
        from control.upgrade import state_dir
        try:
            with open(os.path.join(state_dir(), "control-arrivals.jsonl"), encoding="utf-8") as fh:
                return [json.loads(l)["verdict"] for l in fh]
        except FileNotFoundError:
            return []


class AgentdDual(Base):
    def test_a_request_by_the_second_carrier_is_answered_by_both_with_the_same_record(self):
        got = self.watch("r1")
        self.send_iw(body("r1"))
        self.assertTrue(until(lambda: got and self.relay_replies("r1")), self.logs)
        self.assertEqual(got[0][1], "h/alice")
        self.assertEqual(got[0][0], self.relay_replies("r1")[0], "the same reply, byte for byte: one record, two carriers")
        # The line is logged after deliver() returns, and deliver() does not wait for the second carrier's copy, so that copy's arrival does not say the line is there yet.
        self.assertTrue(until(lambda: any("answered ping for h/op (r1) (via interweave)" in l for l in self.logs)), self.logs)

    def memory_request(self, rid: str, chunks: int = 4, fail_hand_over: int | None = None) -> tuple[list, list[dict]]:
        """A memory ask by the second carrier with `chunks` parts; `fail_hand_over` is the Nth line agentd's child is handed
        (from 1) that fails once as a restarting channel's would."""
        handed: list[int] = []
        real_send = link.Child.send

        def send(child, conversation, text, wait_s=link.SEND_WAIT_S):
            if child.argv[0] == sys.executable and "FAKE_PEER" in child.env and child.env["FAKE_PEER"] == PEERS["alice"]:
                handed.append(len(handed) + 1)
                if handed[-1] == fail_hand_over:
                    return link.failed("the InterWeave channel is restarting")
            return real_send(child, conversation, text, wait_s)
        bundle = {"slug": "w", "_parts": [f"c{i}" for i in range(chunks)]}
        got = self.watch(rid)
        with mock.patch.object(ops, "memory", lambda home, **kw: {"status": "ok", "bundles": [dict(bundle)]}), \
                mock.patch.object(link.Child, "send", send):
            self.send_iw(body(rid, op="memory"))
            self.assertTrue(until(lambda: len(got) >= chunks + 1 and len(self.relay_replies(rid)) >= chunks + 1), (len(got), self.logs))
        return got, self.relay_replies(rid)

    def test_a_memory_reply_goes_by_both_carriers_in_order_part_by_part(self):
        got, relayed = self.memory_request("mem1")
        self.assertEqual([r["id"] for r, _ in got], [r["id"] for r in relayed], "the carrier's copies are the relay's, in the same order")
        self.assertEqual([r["data"]["part"]["part"] for r, _ in got[1:]], [1, 2, 3, 4])

    def test_a_memory_part_the_channel_refused_is_sent_again_and_arrives_once_in_order(self):
        got, relayed = self.memory_request("mem2", fail_hand_over=3)
        ids = [r["id"] for r in relayed]
        self.assertEqual([r["id"] for r, _ in got], ids, "every part, in order, once, under the id the relay copy has")
        self.assertEqual(len(set(ids)), 5)

    def test_a_request_that_arrives_on_both_is_answered_once(self):
        got = self.watch("dup")
        self.relay.add("h/op", json.dumps(body("dup")))
        self.send_iw(body("dup"))
        self.assertTrue(until(lambda: got and self.relay_replies("dup")), self.logs)
        # positive control, and the bound: a different id on each carrier is answered, so the silence on the duplicate is the
        # seen-set's and not a dead loop
        self.barrier("other", via="interweave")
        self.barrier("other-relay", via="relay")
        self.assertEqual((len(got), len(self.relay_replies("dup"))), (1, 1), "one seen-set across both carriers")

    def arrival_lines(self) -> list[dict]:
        from control.upgrade import state_dir
        try:
            with open(os.path.join(state_dir(), "control-arrivals.jsonl"), encoding="utf-8") as fh:
                return [json.loads(l) for l in fh]
        except FileNotFoundError:
            return []

    def request_lines(self, rid: str) -> list[tuple[str, str]]:
        return [(l["carrier"], l["verdict"]) for l in self.arrival_lines() if l["kind"] == "request" and l["id"] == rid]

    def test_the_relay_copy_of_a_request_is_logged_beside_the_carriers_and_a_copy_for_nobody_here_is_not(self):
        # j163: only the second carrier's copy had a line, so control-parity could not say which carriers carried a request.
        got = self.watch("rl")
        self.relay.add("h/op", json.dumps(body("rl")))
        self.assertTrue(until(lambda: got and self.relay_replies("rl")), self.logs)
        self.assertEqual(self.request_lines("rl"), [("relay", "ok")])
        # the control and the bound: a request for someone else on the relay writes nothing, and a later one is read after it
        self.relay.add("h/op", json.dumps(body("elsewhere", to=["h/bob"])))
        self.barrier("after", via="relay")
        self.assertEqual(self.request_lines("elsewhere"), [])

    def test_the_relay_copy_of_a_request_the_carrier_brought_first_is_logged_as_seen(self):
        got = self.watch("both")
        self.send_iw(body("both"))
        self.assertTrue(until(lambda: got and self.relay_replies("both")), self.logs)
        self.relay.add("h/op", json.dumps(body("both")))
        self.barrier("after-both", via="relay")
        self.assertEqual(sorted(self.request_lines("both")), [("interweave", "ok"), ("relay", "seen")])

    def test_a_seen_relay_copy_that_is_not_for_this_account_or_not_from_a_placed_one_is_not_logged(self):
        # j163 review F4: accept() tests the seen-set first, so "seen" alone says nothing about `to` or `from`
        got = self.watch("sn")
        self.send_iw(body("sn"))
        self.assertTrue(until(lambda: got and self.relay_replies("sn")), self.logs)
        self.relay.add("h/op", json.dumps(body("sn", to=["h/bob"])))
        self.relay.add("h/op", json.dumps(body("sn", **{"from": "h/mallory"})))
        self.barrier("after-sn", via="relay")
        self.assertEqual(self.request_lines("sn"), [("interweave", "ok")])

    def test_a_seen_relay_copy_whose_to_is_one_address_is_logged_as_accept_reads_it(self):
        # j163 review round 3: accept() reads a `to` that is no list as one address
        got = self.watch("ss")
        self.send_iw(body("ss"))
        self.assertTrue(until(lambda: got and self.relay_replies("ss")), self.logs)
        self.relay.add("h/op", json.dumps(body("ss", to="h/alice")))
        self.barrier("after-ss", via="relay")
        self.assertEqual(sorted(self.request_lines("ss")), [("interweave", "ok"), ("relay", "seen")])

    def test_a_seen_relay_copy_whose_from_is_no_string_does_not_stop_the_relay_loop(self):
        # j163 review round 3: `[] in set` raises TypeError; the loop would have backed off for a record that is only odd
        got = self.watch("sf")
        self.send_iw(body("sf"))
        self.assertTrue(until(lambda: got and self.relay_replies("sf")), self.logs)
        self.relay.add("h/op", json.dumps(body("sf", **{"from": []})))
        self.barrier("after-sf", via="relay")
        self.assertEqual(self.request_lines("sf"), [("interweave", "ok")])
        self.assertFalse([l for l in self.logs if "unreachable" in l], self.logs)

    def test_two_requests_of_one_minute_are_two_answers_and_their_lines_tell_them_apart(self):
        # j150: agentd logged "answered ping (01a1ddcd)" twice, 7 s apart, for one `fabric-ctl all ping`. A UUIDv7's first 8
        # characters are its clock to within about 65 s, so two requests print the same there. The seen-set keys the whole id.
        first, second = "01a1ddcd-0000-7000-8000-00000000aaaa", "01a1ddcd-1111-7000-8000-00000000bbbb"
        got1, got2 = self.watch(first), self.watch(second)
        self.send_iw(body(first))
        self.send_iw(body(second))
        self.assertTrue(until(lambda: got1 and got2), self.logs)
        self.assertTrue(until(lambda: len([l for l in self.logs if "answered ping for h/op (01a1ddcd" in l]) >= 2), self.logs)
        lines = [l for l in self.logs if "answered ping for h/op (01a1ddcd" in l]
        self.assertEqual(len(lines), 2, self.logs)
        self.assertEqual(len({l for l in lines}), 2, "the two lines differ: " + repr(lines))
        self.assertTrue(any(l.endswith(" #aaaa") for l in lines) and any(l.endswith(" #bbbb") for l in lines), lines)
        # the control: the same id twice is one answer, one line
        got3 = self.watch("01a1ddce-0000-7000-8000-00000000cccc")
        self.send_iw(body("01a1ddce-0000-7000-8000-00000000cccc"))
        self.send_iw(body("01a1ddce-0000-7000-8000-00000000cccc"))
        self.assertTrue(until(lambda: got3), self.logs)
        self.barrier("01a1ddcf-0000-7000-8000-00000000dddd", via="interweave")
        self.assertEqual(len([l for l in self.logs if "01a1ddce" in l and "answered" in l]), 1, self.logs)

    def test_a_request_the_other_way_round_is_answered_once_too(self):
        got = self.watch("dup2")
        self.send_iw(body("dup2"))
        self.assertTrue(until(lambda: got and self.relay_replies("dup2")), self.logs)
        self.relay.add("h/op", json.dumps(body("dup2")))
        self.barrier("other2", via="relay")
        self.assertEqual((len(got), len(self.relay_replies("dup2"))), (1, 1))

    def test_a_forged_from_is_not_answered_on_either_carrier(self):
        bob = Node(self, self.net, "bob")
        got = self.watch("forged")
        self.send_iw(body("forged"), via=bob)   # bob writes the operator's address
        self.assertTrue(until(lambda: "forged-from" in self.arrival_verdicts()), "the arrival the code logs for it")
        # That arrival is written before the drop returns, so it is no bound by itself: alice's inbox is read in order, and a request
        # of the operator's answered after it means the forged one has been through everything that would answer it.
        self.barrier("after-forged", via="interweave")
        self.assertEqual((got, self.relay_replies("forged")), ([], []))

    def test_a_request_older_than_its_ttl_is_dropped(self):
        got = self.watch("old")
        self.send_iw(body("old", ts=iso(time.time() * 1000 - 120_000), ttl_s=5))
        self.assertTrue(until(lambda: any('"expired"' in l and "via interweave" in l for l in self.logs)), self.logs)
        self.assertEqual((got, self.relay_replies("old")), ([], []))
        fresh = self.watch("fresh")
        self.send_iw(body("fresh"))
        self.assertTrue(until(lambda: fresh), "positive control: a fresh one is answered")

    def test_the_relay_only_ops_are_never_answered_when_they_arrive_by_the_second_carrier(self):
        got = self.watch("ro")
        for i, op in enumerate(sorted(link.RELAY_ONLY_OPS)):
            self.op.carrier.watch(f"ro{i}", lambda r, s: got.append((r, s)))
            self.send_iw(body(f"ro{i}", op=op))
        self.assertTrue(until(lambda: len(self.arrival_verdicts()) >= len(link.RELAY_ONLY_OPS)), "every arrival the code logs")
        self.assertEqual(got, [])
        verdicts = self.arrival_verdicts()
        self.assertEqual(verdicts, ["relay-only-op"] * 4, "each was logged with its carrier and why it was dropped")
        # and by the relay the same op IS answered (the relay carries these)
        self.relay.add("h/op", json.dumps(body("ro-relay", op="interweave")))
        self.assertTrue(until(lambda: self.relay_replies("ro-relay")), self.logs)
        self.assertEqual(len(self.relay_replies("ro-relay")), 1)

    def test_a_reply_to_a_relay_request_goes_by_the_second_carrier_too_but_not_for_a_relay_only_op(self):
        got = self.watch("viarelay")
        self.relay.add("h/op", json.dumps(body("viarelay")))
        self.assertTrue(until(lambda: got and self.relay_replies("viarelay")), self.logs)
        ro = self.watch("ro-relay2")
        self.relay.add("h/op", json.dumps(body("ro-relay2", op="interweave")))
        self.assertTrue(until(lambda: self.relay_replies("ro-relay2")), self.logs)
        # The relay's loop answers in order, both copies of one before the next: a later request's reply on the second carrier
        # (the positive control) comes after whatever it would have sent for this one.
        self.barrier("after-ro", via="relay")
        self.assertEqual(ro, [], "the reply to a relay-only op is relay-only")

    def test_with_the_relay_gone_the_answer_still_comes_by_the_second_carrier(self):
        got = self.watch("nore")
        # The read loop sleeps RETRY_S (30 s) after a relay failure without looking at `stop`, and shutdown() joins it for 15 s.
        retry = mock.patch.object(agentd, "RETRY_S", 0.2)
        retry.start()
        self.addCleanup(retry.stop)
        self.relay.closed.set()
        self.relay.server.shutdown()
        self.relay.server.server_close()
        self.send_iw(body("nore"))
        self.assertTrue(until(lambda: got), self.logs)
        self.assertTrue(until(lambda: any("relay copy of ping reply" in l and "not posted" in l for l in self.logs)), self.logs)
        self.shutdown()   # before the RETRY_S patch is undone (cleanups run last in, first out): a loop that woke in between would sleep 30 s

    def test_a_restart_asked_for_while_the_second_carriers_reply_is_going_waits_for_it(self):
        from gzcoord.carrier import control_link as cl
        gate, sent = threading.Event(), []
        left = self.left
        real = cl.Carrier.reply

        def slow(carrier, request, reply):
            gate.wait(10)
            sent.append(reply["id"])
            return real(carrier, request, reply)
        with mock.patch.object(cl.Carrier, "reply", slow):
            got = self.watch("lv")
            self.send_iw(body("lv"))
            self.assertTrue(until(lambda: self.relay_replies("lv")), self.logs)   # the relay copy is posted; the other is held
            leave = self.leaver[0]
            # request() decides, and calls the exit, before it returns: nothing later can be waited for
            self.assertFalse(leave.request("the fabric moved"))
            self.assertEqual(left, [], "the daemon did not leave with the second copy unsent")
            gate.set()
            self.assertTrue(until(lambda: left == [0]), self.logs)
            self.assertEqual(len(sent), 1)
            self.assertTrue(until(lambda: got), "and the copy reached the operator")

    def ctl_session(self, rid: str, **over) -> "link.Session":
        """fabric-ctl's end on this agentd's socket, asking h/op: what the operator's own session is to its agentd."""
        record = body(rid, **{"from": "h/alice", "to": ["h/op"], **over})
        session = link.Session(link.socket_path(), record, ["h/op"], 30)
        self.addCleanup(session.close)
        session.wait_sent(10)
        return session

    def op_replies(self, rid: str) -> None:
        self.assertTrue(until(lambda: self.op.requests), self.logs)
        self.op.carrier.reply(self.op.requests[0][0], {"v": 1, "kind": "reply", "id": "rp-" + rid, "in_reply_to": rid, "from": "h/op",
                                                       "op": "ping", "ts": now_iso(), "ok": True, "data": {}})

    def test_a_restart_asked_for_during_a_ctl_session_waits_for_it_and_its_replies_still_come(self):
        # j146: the operator's `upgrade fabric` moves its own agentd's code while the same command collects replies.
        session = self.ctl_session("hold")
        self.assertFalse(self.leaver[0].request("source changed"))   # decided, and the exit called, before it returns
        self.assertEqual(self.left, [], "the daemon did not leave under an open fabric-ctl session")
        self.op_replies("hold")
        got: list = []
        self.assertTrue(until(lambda: got.extend(session.poll(0.2)) or got), "the reply after the restart was asked for still comes")
        self.assertEqual(got[0]["from"], "h/op")
        self.assertEqual(self.left, [])
        session.close()
        self.assertTrue(until(lambda: self.left == [0]), "and the daemon leaves once the session is over")

    def test_a_session_whose_window_is_over_says_so_before_it_closes_and_a_close_without_it_is_still_an_error(self):
        # j249: agentd's wait_s starts when it writes sent-all, fabric-ctl's --timeout after its hand-off has read it, so
        # the window can end first; that close must not read as an agentd that went away.
        record = body("win", **{"from": "h/alice", "to": ["h/op"]})
        session = link.Session(link.socket_path(), record, ["h/op"], 1)
        self.addCleanup(session.close)
        session.wait_sent(10)
        self.assertFalse(session.ended)
        t0 = time.monotonic()
        while not session.ended and time.monotonic() - t0 < 10:
            session.poll(0.5)   # no RuntimeError: the close after `end` is expected
        self.assertTrue(session.ended)
        self.assertEqual(session.poll(0.2), [])
        # positive control: a peer that closes with no `end` is an agentd that went away
        path = os.path.join(self.scratch(), "x.sock")
        srv = socket.socket(socket.AF_UNIX)
        self.addCleanup(srv.close)
        srv.bind(path)
        srv.listen(1)
        gone = link.Session(path, record, ["h/op"], 1)
        self.addCleanup(gone.close)
        peer = srv.accept()[0]
        peer.recv(65536)   # the request read, so the close is a plain close and not a reset
        peer.close()
        with self.assertRaisesRegex(RuntimeError, "closed the connection"):
            gone.poll(2)
        self.assertFalse(gone.ended)
        # and one that closes with the request unread resets the socket: one RuntimeError line, not an OSError traceback
        reset = link.Session(path, record, ["h/op"], 1)
        self.addCleanup(reset.close)
        srv.accept()[0].close()
        with self.assertRaisesRegex(RuntimeError, "dropped the connection"):
            for _ in range(20):
                reset.poll(0.5)

    def test_a_ctl_session_holds_a_restart_back_only_for_the_cap(self):
        with mock.patch.object(link, "HOLD_MAX_S", 0.3):
            self.ctl_session("cap")
            self.leaver[0].request("source changed")
            self.assertTrue(until(lambda: self.left == [0]), "a fabric-ctl left waiting does not keep the daemon on old code")

    def test_the_cap_counts_from_the_hold_though_the_sends_never_finish(self):
        # A child that sends nothing keeps send_to for its whole budget; the cap must not wait for it.
        gate = threading.Event()
        self.addCleanup(gate.set)
        with mock.patch.object(link, "HOLD_MAX_S", 0.3), mock.patch.object(link.Carrier, "send_to", lambda *a, **k: gate.wait(30) and {}):
            session = link.Session(link.socket_path(), body("silent", **{"from": "h/alice", "to": ["h/op"]}), ["h/op"], 30)
            self.addCleanup(session.close)
            self.assertTrue(until(lambda: self.leaver[0].inflight), "the session took its hold")
            self.leaver[0].request("source changed")
            self.assertTrue(until(lambda: self.left == [0]), "a silent child did not keep the restart back past the cap")

    def test_a_session_opened_after_a_restart_was_asked_for_holds_nothing_new(self):
        first = self.ctl_session("one")
        self.leaver[0].request("source changed")
        said = io.StringIO()   # the socket server logs by link.say, to the process's stderr
        with mock.patch.object(sys, "stderr", said):
            late = link.Session(link.socket_path(), body("two", **{"from": "h/alice", "to": ["h/op"]}), ["h/op"], 30)
            self.addCleanup(late.close)
            late.wait_sent(10)
            self.assertTrue(until(lambda: "opened with a restart pending" in said.getvalue()), said.getvalue())
        first.close()
        self.assertTrue(until(lambda: self.left == [0]), "only the session open at the request held it; a later one did not")

    def test_a_request_the_daemon_refused_holds_nothing(self):
        session = link.Session(link.socket_path(), body("nope", **{"from": "h/mallory"}), ["h/op"], 30)
        self.addCleanup(session.close)
        with self.assertRaises(link.SessionRefused):
            session.wait_sent(10)
        self.leaver[0].request("source changed")
        self.assertTrue(until(lambda: self.left == [0]), self.logs)

    def test_an_account_on_both_splits_at_the_bound_the_second_carrier_carries(self):
        got = self.watch("ctx")
        self.send_iw(body("ctx"))
        self.assertTrue(until(lambda: got and self.ctx_seen), self.logs)
        self.assertEqual(self.ctx_seen[0]["part_bytes"], link.PART_BYTES)
        self.assertEqual(self.ctx_seen[0]["carrier_evidence_opts"], {"page_bytes": link.PART_BYTES})

    def test_the_child_is_the_one_listen_with_the_rules_argv_and_exit_ends_it(self):
        self.assertTrue(until(lambda: os.path.exists(self.argv_file)), self.logs)
        with open(self.argv_file, encoding="utf-8") as fh:
            self.assertEqual([json.loads(l) for l in fh], [list(link.LISTEN_ARGS)], "one child, started once")
        self.assertEqual(oct(os.stat(os.path.join(self.runtime, "agent-fabric", "control.sock")).st_mode & 0o777), "0o600")
        self.assertIn(link.Running.stop.__name__, [getattr(h, "__name__", "") for h in agentd.EXIT_HOOKS])
        agentd.run_exit_hooks()
        self.assertFalse(os.path.exists(os.path.join(self.runtime, "agent-fabric", "control.sock")), "the exit hook took the socket down")


class AgentdInterweave(Base):
    """control_carrier "interweave": the second carrier alone. The relay is never read, never posted to and never needed:
    every case below runs with the fake relay recording each path, and most close it first."""
    carrier = "interweave"

    def test_a_request_is_answered_by_the_carrier_and_the_relay_is_never_touched(self):
        got = self.watch("iw1")
        self.send_iw(body("iw1"))
        self.assertTrue(until(lambda: got), self.logs)
        self.assertEqual(got[0][1], "h/alice")
        self.assertEqual(self.relay.hits, [], "no prime, no poll, no reply post")
        # The line is logged after deliver() returns, and deliver() does not wait for the second carrier's copy, so that copy's arrival does not say the line is there yet.
        self.assertTrue(until(lambda: any("answered ping for h/op (iw1) (via interweave)" in l for l in self.logs)), self.logs)
        self.assertTrue(any("on InterWeave alone" in l for l in self.logs), self.logs)
        self.assertFalse(any("the relay stays the record" in l for l in self.logs), self.logs)

    def test_a_relay_that_refuses_every_connection_changes_nothing(self):
        self.relay.close()
        got = self.watch("iw2")
        self.send_iw(body("iw2"))
        self.assertTrue(until(lambda: got), self.logs)
        self.assertFalse(any("relay unreachable" in l or "not posted" in l for l in self.logs), self.logs)

    def test_the_carriers_own_read_is_answered_by_the_carrier_and_the_three_actions_never_are(self):
        # Under dual the same read is dropped (test_the_relay_only_ops_are_never_answered_when_they_arrive_by_the_second_carrier).
        got = self.watch("rd")
        self.send_iw(body("rd", op="interweave"))
        self.assertTrue(until(lambda: got), self.logs)
        self.assertIn("interweave", got[0][0]["data"])
        refused = self.watch("acts")
        for i, op in enumerate(sorted(link.CARRIER_ACTION_OPS)):
            self.op.carrier.watch(f"act{i}", lambda r, s: refused.append((r, s)))
            self.send_iw(body(f"act{i}", op=op))
        self.assertTrue(until(lambda: self.arrival_verdicts().count("relay-only-op") == 3), self.arrival_verdicts())
        after = self.watch("after-actions")   # the carrier's inbox is read in order: answered, so the actions before it were judged
        self.send_iw(body("after-actions"))
        self.assertTrue(until(lambda: after), self.logs)
        self.assertEqual(refused, [])
        self.assertEqual(self.relay.hits, [])

    def test_a_request_left_on_the_relay_is_not_answered(self):
        self.relay.add("h/op", json.dumps(body("on-relay")))
        got = self.watch("after")
        self.send_iw(body("after"))   # the positive control and the bound: the carrier answers, the relay's row would have by now
        self.assertTrue(until(lambda: got), self.logs)
        self.assertEqual(self.relay_replies("on-relay"), [])
        self.assertEqual(self.relay.hits, [])


class AgentdInterweaveBeside(Base):
    """j177: the answers made beside the read loop (an action, `gateway`) leave by the carrier the request came on, with the
    relay refusing every connection, and their log line names it as the inline reads' does."""
    carrier = "interweave"
    key = sign.generate_operator_key()
    registry = {"hosts": {"h": {"operator": "op", "operator_key": key["publicKeySpec"]}}, "placement": {"alice": "h", "bob": "h"}}

    def setUp(self) -> None:
        super().setUp()
        self.relay.close()

    def answered(self, rid: str, op: str) -> list[str]:
        return [l for l in self.logs if f"answered {op} for h/op ({rid[:8]})" in l]

    def test_a_gateway_read_is_answered_by_the_carrier_and_the_line_says_so(self):
        got = self.watch("gw1")
        self.send_iw(body("gw1", op="gateway"))
        self.assertTrue(until(lambda: got), self.logs)
        self.assertEqual(got[0][0]["op"], "gateway")
        self.assertTrue(until(lambda: self.answered("gw1", "gateway")), self.logs)
        self.assertTrue(all("(via interweave)" in l for l in self.answered("gw1", "gateway")), self.logs)
        self.assertFalse(any("not posted" in l or "relay unreachable" in l for l in self.logs), self.logs)

    def test_a_signed_action_is_answered_by_the_carrier_and_both_its_lines_say_so(self):
        got = self.watch("sy1")
        record = sign.sign_request(body("sy1", op="secrets-sync", args={}, ttl_s=60), self.key["privateKeySpec"])
        with mock.patch.object(agentd, "secrets_sync", lambda request, **k: {"status": "ok"}):
            self.send_iw(record)
            self.assertTrue(until(lambda: got), self.logs)
            self.assertEqual(got[0][0]["data"]["secrets-sync"], {"status": "ok"})
            self.assertTrue(until(lambda: self.answered("sy1", "secrets-sync")), self.logs)
        self.assertTrue(any("started secrets-sync for h/op (sy1) (via interweave)" in l for l in self.logs), self.logs)
        self.assertRegex(self.answered("sy1", "secrets-sync")[0], r"\(sy1\) \(via interweave\): ok")

    def test_a_failed_answer_names_its_carrier_like_the_answered_line(self):
        with mock.patch.object(agentd, "answer", side_effect=RuntimeError("boom")):
            self.send_iw(body("gw2", op="gateway"))
            self.assertTrue(until(lambda: any("failed to answer" in l for l in self.logs)), self.logs)
        self.assertTrue(any("gateway for h/op failed to answer (via interweave): boom" in l for l in self.logs), self.logs)


class AgentdInterweaveNoToken(Base):
    """control_carrier "interweave" on an account with no relay token, the relay's URL on a closed port: the control
    plane starts, answers, and reaches the relay by none of its paths (start, the inbox section; the backfill is gone)."""
    carrier = "interweave"
    token = None

    def setUp(self) -> None:
        super().setUp()
        self.relay.close()

    def test_it_starts_without_a_relay_token_and_answers_by_the_carrier(self):
        got = self.watch("nt1")
        self.send_iw(body("nt1"))
        self.assertTrue(until(lambda: got), self.logs)
        self.assertFalse(any("no CLAUDE_BRIDGE_AUTH_TOKEN" in l for l in self.logs), self.logs)

    def test_the_inbox_section_is_the_carriers_position_never_a_read_of_the_relay(self):
        # The transport mode is carrier-only whatever the file says (W15), so the section is the carrier's position, which this
        # case's runtime directory cannot answer: unknown, and the reason is the carrier's, not a relay's.
        got = self.watch("nt2")
        self.send_iw(body("nt2", op="status"))
        self.assertTrue(until(lambda: got), self.logs)
        section = got[0][0]["data"]["inbox"]
        self.assertEqual(section["status"], "unknown", section)
        self.assertIn("InterWeave carrier", section["reason"])

    def test_there_is_no_backfill_timer_to_hand_a_token_to(self):
        self.assertNotIn("gzcoord backfill", self.tickers)


class AgentdInterweaveOnce(Base):
    """--once is one read of the relay's control channel: refused, never an empty pass that exits 0."""
    carrier = "interweave"
    argv = ["--once"]

    def test_a_one_shot_is_refused_by_name(self):
        self.thread.join(timeout=30)
        self.assertFalse(self.thread.is_alive())
        self.assertTrue(any("--once reads the relay's control channel" in l for l in self.logs), self.logs)
        self.assertEqual(self.relay.hits, [])
        self.assertFalse(os.path.exists(self.argv_file), "no child was started")


class AgentdOnce(Base):
    """`--once` with FABRIC_CONTROL_CARRIER=dual: one pass on the relay, no second carrier. Without the `not once` on
    the dual start, a one-shot would start the child and socket and, on the first ctl session, hit hold_for_ctl's
    refusal (a ctl token is no thread: join_inflight() would raise on it)."""
    argv = ["--once"]
    # --once's one pass polls for 3 s (a constant of the code); one request waits on the relay, so the pass has something to answer
    wait_answer = {"messages": [{"id": "id-1", "sender": "h/op", "content": json.dumps(body("o1", ttl_s=3600))}]}

    def test_a_one_shot_on_a_dual_account_starts_no_child_no_socket_and_no_exit_hook(self):
        self.thread.join(timeout=30)
        self.assertFalse(self.thread.is_alive(), "--once returned")
        self.assertEqual(self.rc, [0], "the one pass ended clean")
        self.assertEqual(len(self.relay_replies("o1")), 1, f"and answered on the relay, once: {self.logs}")
        time.sleep(0.3)   # a child started by mistake writes its argv a moment after the start
        self.assertFalse(os.path.exists(self.argv_file), "no child was started")
        self.assertFalse(os.path.exists(os.path.join(self.runtime, "agent-fabric")), "no socket directory either")
        self.assertEqual(agentd.EXIT_HOOKS, [])
        self.assertFalse(any("also on" in l for l in self.logs), self.logs)


class AgentdRelay(Base):
    """Absent or "relay": the daemon is what it was — no child, no socket, no second reply."""
    carrier = "relay"

    def test_a_relay_daemon_starts_no_child_and_no_socket_and_splits_at_the_relays_bound(self):
        got = self.watch("r")
        self.relay.add("h/op", json.dumps(body("r")))
        self.assertTrue(until(lambda: self.relay_replies("r")), self.logs)
        time.sleep(0.5)
        self.assertFalse(os.path.exists(self.argv_file), "no child was started")
        self.assertFalse(os.path.exists(os.path.join(self.runtime, "agent-fabric")), "no socket directory either")
        self.assertEqual(got, [])
        self.assertEqual(self.ctx_seen[0], {"part_bytes": None, "carrier_evidence_opts": None})
        self.assertEqual(agentd.EXIT_HOOKS, [])
        self.assertFalse(any("(via" in l for l in self.logs), "and the log lines are the relay's, byte for byte")


class Parts(unittest.TestCase):
    def test_the_memory_and_evidence_parts_take_the_bound_they_are_given(self):
        from control import carrier_evidence as ev
        rows = [{"t": f"2026-11-01T00:00:{i:02d}Z", "pad": "x" * 100} for i in range(60)]
        page, nxt = ev._page(rows, "t", 2000)
        self.assertTrue(0 < len(page) < 20 and nxt == rows[len(page)]["t"], "a small bound cuts at a second")
        page, nxt = ev._page(rows, "t")
        self.assertEqual((len(page), nxt), (60, None), "the default is the relay's, as it was")
        self.assertEqual(ev.PAGE_BYTES, 64 * 1024)

    def test_a_memory_ctx_part_bytes_reaches_the_harvest(self):
        seen = {}

        def fake_memory(home, **kw):
            seen.update(kw)
            return {"status": "ok", "bundles": []}
        with mock.patch.object(ops, "memory", fake_memory):
            ops.collect("memory", {"part_bytes": 32768})
            self.assertEqual(seen["part_bytes"], 32768)
            seen.clear()
            ops.collect("memory", {})
        self.assertNotIn("part_bytes", seen, "and without it the harvest keeps its own bound")


if __name__ == "__main__":
    unittest.main()
