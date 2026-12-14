#!/usr/bin/env python3
"""The readers that run from an engine checkout with no login's clone to ask read the operator clone BESIDE that
checkout (roots.checkout_operator): fabric-host persist's persist_host_settings.py and install_cpu_shims.py and
ssh_host.py provision run under `sudo -n`, as root, with the environment reset, and a host's provisioning worker (and
its carrier step) runs from the checkout the hosts registry names. Each case runs with the login's home pointed at a
home that holds no clone and nothing exported: the login's clone, which operator_root() falls back on, is not there,
so only a read of the clone beside the checkout passes (move-plan step D, agent-fabric ADR-045)."""
from __future__ import annotations

import io
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stderr
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from instance_fixtures import login_home_at  # noqa: E402
import roots  # noqa: E402
from provisioning import carrier_step, install_cpu_shims, persist_host_settings as phs, ssh_host as sh, worker  # noqa: E402

HOST = "h1"
# What would move a read off the clone beside the checkout: each is cleared for every case.
EXPORTED = (roots.ENV_OPERATOR, roots.ENV_HOSTS_REGISTRY, "AGENT_FABRIC_HOST_LOAD")


def write_json(path: str, doc: object) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)


class BesideTheCheckout(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="beside-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        # The checkout may sit anywhere (a host's registry `fabric`), and the clone is beside it.
        self.engine = os.path.join(self.tmp, "srv", "agent-fabric")
        self.clone = os.path.join(self.tmp, "srv", "blueteam-fabric")
        os.makedirs(self.engine)
        self.home = os.path.join(self.tmp, "home-without-a-clone")
        os.makedirs(self.home)
        self.registry = {"version": 1, "placement": {}, "hosts": {HOST: {"platform": "fedora", "ssh": None,
                                                                         "operator": "op", "fabric": self.engine}}}
        write_json(roots.hosts_registry(root=self.clone, environ={}), self.registry)
        write_json(roots.policy("host-load.json", root=self.clone, environ={}), {"hosts": {HOST: {"account_memory_max": "12G"}}})
        saved = {k: os.environ.pop(k) for k in EXPORTED if k in os.environ}
        self.addCleanup(os.environ.update, saved)
        home = login_home_at(roots, self.home)
        home.__enter__()
        self.addCleanup(home.__exit__, None, None, None)

    def test_the_helper_is_the_clone_beside_and_the_export_still_first(self):
        self.assertEqual(roots.checkout_operator(self.engine, {}), self.clone)
        self.assertEqual(roots.checkout_operator(self.engine, {roots.ENV_OPERATOR: "/op"}), "/op")
        self.assertEqual(roots.checkout_operator(self.engine, {roots.ENV_OPERATOR: ""}), self.clone)

    def test_persist_host_settings_reads_the_registry_and_the_memory_policy_beside_its_checkout(self):
        self.assertEqual(phs.host_entry({}, self.engine, HOST)["operator"], "op")
        self.assertEqual(phs.account_memory_max({}, self.engine, HOST), "12G")

    def test_install_cpu_shims_copies_the_policy_beside_its_checkout(self):
        policy = [src for src, name in install_cpu_shims.sources(self.engine) if name == install_cpu_shims.POLICY]
        self.assertEqual(policy, [roots.policy("host-load.json", root=self.clone, environ={})])

    def test_ssh_host_provision_reads_the_registry_beside_its_checkout(self):
        read = []
        args = ["provision", "--dry-run", "-o", "/k.pub", "-c", "/k.pub", "--from", "192.0.2.1"]
        with mock.patch.object(sh, "CHECKOUT", self.engine, create=True), \
                mock.patch.object(sh, "provision", lambda a, tools, registry, host: read.append(registry) or 0), \
                redirect_stderr(io.StringIO()) as err:
            rc = sh.main(args, {"AGENT_FABRIC_SSH_HOST": HOST})
        self.assertEqual((rc, err.getvalue()), (0, ""))
        self.assertEqual(read, [self.registry])

    def worker(self) -> worker.Worker:
        a = types.SimpleNamespace(login="newbie", role="python-dev", account="", no_account=True, dry=True, projects=[])
        return worker.Worker(a, root=self.engine, env={})

    def test_the_worker_reads_the_registry_beside_the_checkout_it_runs_from(self):
        w = self.worker()
        with mock.patch.object(worker.hs, "host_check", lambda login: f"{HOST}\nyes\n"), redirect_stderr(io.StringIO()) as err:
            worker.operator_ssh(w)
        self.assertIn(f"9b. ssh: {HOST} pins no sshd", err.getvalue())

    def test_the_worker_reads_the_routing_profiles_beside_the_checkout_it_runs_from(self):
        asked = []
        with mock.patch.object(worker.lr, "profile_provider", lambda path, login, role: asked.append(path)), \
                redirect_stderr(io.StringIO()):
            worker.record_launch_provider(self.worker())
        self.assertEqual(asked, [roots.routing_profiles(root=self.clone, environ={})])

    def test_the_carrier_step_names_the_host_from_the_registry_beside_the_checkout(self):
        # The coordinator's host is the entry without ssh; another one placed here is the row's host.
        self.registry["hosts"]["h2"] = {**self.registry["hosts"][HOST], "ssh": "op@h2"}
        write_json(roots.hosts_registry(root=self.clone, environ={}), self.registry)
        from provisioning import host_steps
        with mock.patch.object(host_steps, "host_check", lambda login: "h2\nyes\n"), redirect_stderr(io.StringIO()):
            self.assertEqual(carrier_step.placement_host(self.worker()), "h2")


if __name__ == "__main__":
    unittest.main()
