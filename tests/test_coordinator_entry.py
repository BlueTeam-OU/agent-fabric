#!/usr/bin/env python3
"""The hosts registry's optional `coordinator` entry (ADR-009 rule 10, A 2026-12-20, step 1).

Five groups: the entry absent (today's behaviour pinned, so the oracle for "byte-identical" is a registry that
names none); present and signed by the coordinator (accepted); signed by the coordinator's key under another
`from` (refused); the coordinator's REQUEST queued beside the host operator's; the coordinator's account, not
a host operator, holds the account switch. Each runs against a registry file in a scratch directory, and
the keys are ones sign.generate_operator_key makes: accept() verifies with openssl.
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import agentd, pool, sign  # noqa: E402
from gzcoord import intake  # noqa: E402

COORD = "develop-qzapp/user"
OPERATOR = "develop-qzapp/operator-develop-qzapp"
ME = {"address": "develop-qzapp/db-admin"}
OPERATOR_KEY = sign.generate_operator_key()
COORD_KEY = sign.generate_operator_key()


def registry_doc(coordinator: object = ..., operator: str = "operator-develop-qzapp") -> dict:
    host = {"operator": operator, "operator_key": OPERATOR_KEY["publicKeySpec"]}
    doc: dict = {"hosts": {"develop-qzapp": host}, "placement": {"db-admin": "develop-qzapp"}}
    if coordinator is not ...:
        doc["coordinator"] = coordinator
    return doc


def iso(ms: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(ms / 1000)) + f".{int(ms) % 1000:03d}Z"


class Registry(unittest.TestCase):
    def reg(self, doc: dict) -> str:
        d = tempfile.mkdtemp(prefix="coordinator-entry-")
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        path = os.path.join(d, "registry.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        return path

    def action(self, key: dict, sender: str, op: str = "upgrade", **over) -> dict:
        body = {"v": 1, "kind": "request", "id": f"r{time.time_ns()}", "from": sender, "to": [ME["address"]], "op": op,
                "args": {"piece": "claude"}, "ts": iso(time.time() * 1000), "ttl_s": 60, **over}
        return {"content": json.dumps(sign.sign_request(body, key["privateKeySpec"]))}

    def accept(self, path: str, rec: dict, **kw) -> dict:
        return agentd.accept(rec, me=ME, operators=agentd.operator_addresses(path), accounts=agentd.account_addresses(path),
                             keys=lambda: agentd.operator_keys(path), ttl_s=30, seen=set(), **kw)


class Absent(Registry):
    """Without the entry nothing changes: the host operator is the only signer, the switch and the pool follow it."""

    def test_the_operator_set_keys_switch_and_pool_are_the_hosts_own(self):
        path = self.reg(registry_doc())
        self.assertEqual(agentd.operator_list(path), [OPERATOR])
        self.assertEqual(set(agentd.operator_keys(path)), {OPERATOR})
        self.assertIsNone(agentd.coordinator_address(path))
        self.assertEqual(agentd.coordinator_account_addresses(path), {OPERATOR}, "no entry: the host operator holds the account switch")
        self.assertEqual(pool.pool_holder({}, path), OPERATOR)

    def test_the_host_operators_signature_is_accepted_and_the_coordinator_key_is_not_a_signer(self):
        path = self.reg(registry_doc())
        self.assertTrue(self.accept(path, self.action(OPERATOR_KEY, OPERATOR))["ok"])
        self.assertFalse(self.accept(path, self.action(COORD_KEY, COORD))["ok"], "positive control above: refused for want of the entry")

    def test_a_request_from_the_coordinators_login_is_not_queued(self):
        hosts = registry_doc()
        self.assertIsNone(intake.coordinator_of(hosts))
        self.assertEqual(self.queue(hosts, sender="user", sender_host="develop-qzapp"), [])

    def queue(self, hosts: dict, *, sender: str, sender_host: str | None) -> list:
        calls: list = []

        def run(argv, **_kw):
            import subprocess
            calls.append(argv)
            out = "" if argv[2] == "jobs" else "added j1 on x\n"
            return subprocess.CompletedProcess(argv, 0, out, "")
        msg = {"type": "REQUEST", "metadata": {"TO": "develop-qzapp/db-admin", "MESSAGE-ID": "01a29586-2097-7a29-901d-53258dfcc9a0", "SUBJECT": "s"}}
        intake.queue_for_addressee(msg, sender=sender, hosts=hosts, run=run, err=io.StringIO(), sender_host=sender_host)
        return [c for c in calls if "jobs-add" in c]


class Present(Registry):
    entry = {"address": COORD, "key": COORD_KEY["publicKeySpec"]}

    def test_an_action_signed_by_the_coordinator_is_accepted_and_the_operators_still_is(self):
        path = self.reg(registry_doc(self.entry))
        self.assertEqual(agentd.operator_list(path), [OPERATOR, COORD])
        for key, sender in ((COORD_KEY, COORD), (OPERATOR_KEY, OPERATOR)):
            a = self.accept(path, self.action(key, sender))
            self.assertTrue(a["ok"], a)

    def test_every_action_op_is_admitted(self):
        path = self.reg(registry_doc(self.entry))
        for op in sorted(agentd.ACTION_OPS):
            a = self.accept(path, self.action(COORD_KEY, COORD, op=op, args={}))
            self.assertNotRegex(a.get("why", ""), r"not an operator|not signed", op)

    def test_the_coordinators_key_under_another_from_is_refused(self):
        path = self.reg(registry_doc(self.entry))
        for sender in (OPERATOR, "develop-qzapp/db-admin"):
            a = self.accept(path, self.action(COORD_KEY, sender))
            self.assertFalse(a["ok"], sender)
        self.assertRegex(self.accept(path, self.action(COORD_KEY, OPERATOR))["why"], r"not signed by develop-qzapp/operator-develop-qzapp's key")
        self.assertRegex(self.accept(path, self.action(OPERATOR_KEY, COORD))["why"], r"not signed by develop-qzapp/user's key")

    def test_a_coordinator_without_a_usable_key_orders_nothing(self):
        path = self.reg(registry_doc({"address": COORD, "key": "ed25519:####"}))
        self.assertRegex(self.accept(path, self.action(COORD_KEY, COORD))["why"], r"not signed by")

    def test_a_malformed_entry_names_no_coordinator(self):
        for bad in ("x", [], {"key": COORD_KEY["publicKeySpec"]}, {"address": 7}, {"address": ""}, None):
            path = self.reg(registry_doc(bad))
            self.assertEqual(agentd.operator_list(path), [OPERATOR], bad)
            self.assertEqual(agentd.coordinator_account_addresses(path), {OPERATOR}, bad)
            self.assertEqual(pool.pool_holder({}, path), OPERATOR, bad)
            self.assertIsNone(intake.coordinator_of(registry_doc(bad)), bad)

    def test_an_address_that_is_also_a_host_operator_keeps_the_hosts_key(self):
        path = self.reg(registry_doc(self.entry, operator="user"))
        self.assertEqual(agentd.operator_list(path), [COORD])
        self.assertEqual(agentd.operator_keys(path)[COORD], sign.public_key_from(OPERATOR_KEY["publicKeySpec"]))
        self.assertTrue(self.accept(path, self.action(OPERATOR_KEY, COORD))["ok"])
        self.assertFalse(self.accept(path, self.action(COORD_KEY, COORD))["ok"], "one sender, one key: lint refuses the registry")

    def test_the_ledger_floor_stays_per_sender(self):
        path = self.reg(registry_doc(self.entry))
        newer = self.action(OPERATOR_KEY, OPERATOR)
        floors = {OPERATOR: time.time() * 1000 + 10 ** 6}
        a = self.accept(path, newer, action_floor=lambda s: floors.get(s, 0))
        self.assertFalse(a["ok"], "the operator's own floor refuses an older action")
        b = self.accept(path, self.action(COORD_KEY, COORD), action_floor=lambda s: floors.get(s, 0))
        self.assertTrue(b["ok"], b)

    def test_the_account_switch_and_pool_follow_the_coordinator_not_the_host_operator(self):
        path = self.reg(registry_doc(self.entry))
        self.assertEqual(agentd.coordinator_account_addresses(path), {COORD})
        self.assertNotIn(OPERATOR, agentd.coordinator_account_addresses(path))
        self.assertIn(OPERATOR, agentd.operator_addresses(path), "it still signs")
        self.assertEqual(pool.pool_holder({}, path), COORD)
        self.assertEqual(pool.pool_holder({"pool_holder": "h/x"}, path), "h/x", "the config still wins")

    def test_a_request_from_the_coordinator_is_queued_beside_the_host_operators(self):
        hosts = registry_doc(self.entry, operator="boss")
        t = Absent.queue
        self.assertEqual(len(t(self, hosts, sender="user", sender_host="develop-qzapp")), 1, "the coordinator")
        self.assertEqual(len(t(self, hosts, sender="boss", sender_host="develop-qzapp")), 1, "the host operator, both kept")
        self.assertEqual(t(self, hosts, sender="user", sender_host="elsewhere"), [], "the login on another host is no coordinator")
        self.assertEqual(t(self, hosts, sender="user", sender_host=None), [], "no host, no match")
        self.assertEqual(t(self, hosts, sender="mallory", sender_host="develop-qzapp"), [])

    def test_send_forwards_the_senders_host_to_intake(self):
        from unittest import mock
        from gzcoord import send
        msg = {"type": "REQUEST", "metadata": {"TO": "develop-qzapp/db-admin", "MESSAGE-ID": "m"}}
        path = self.reg(registry_doc(self.entry))
        seen: dict = {}
        with mock.patch.object(send.paths.roots, "hosts_registry", lambda *a, **k: path), \
                mock.patch.object(intake, "queue_for_addressee", lambda m, **kw: seen.update(kw)):
            send.queue_request(msg, {"agent": "user", "host": "develop-qzapp"})
        self.assertEqual((seen["sender"], seen["sender_host"]), ("user", "develop-qzapp"))


if __name__ == "__main__":
    unittest.main()
