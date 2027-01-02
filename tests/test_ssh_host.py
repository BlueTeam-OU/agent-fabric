#!/usr/bin/env python3
"""tools/fabric/provisioning/ssh_host.py (j196; agent-fabric ADR-048 A 2026-11-11): the sshd of a host reached over
ssh, off Qubes. What is pinned here: the render (the operator's line has no forced command and the coordinator's
address, the placed logins' lines are forced, the listen address is the registry's, AllowUsers holds the operator),
the lockout guard (any failure after the first write puts the old files back and sshd with them), the dry run,
and that ssh_add_login.py reads the staging this makes. sshd, systemctl and the journal are stand-ins; the
listener the banner check meets is a real socket on loopback."""
from __future__ import annotations

import argparse
import io
import os
import signal
import socket
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from provisioning import ssh_add_login as sal, ssh_host as sh  # noqa: E402

DECK = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGb1y2fxD0RkCq3dHn2iN8f3mR1vD0n1QvJx2v0r2X7a"
COORD = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIKk5dU50E4mRKhEeuqyyUxzUMJQd4TZjUxpPWSQ7CDRw"
OLD = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOLDOLDOLDOLDOLDOLDOLDOLDOLDOLDOLDOLDOLDOLDO"
LIBEXEC = "/usr/local/libexec/agent-fabric"
REGISTRY = {"hosts": {"h2": {"ssh": "op@192.168.200.79", "operator": "op", "sshd": {"address": "192.168.200.79", "port": 22, "host_keys": []}},
                      "home": {"ssh": None, "sshd": {"address": "127.0.0.1", "port": 22}}},
            "placement": {"probe-h2": "h2", "far": "home"}}
OP_PLACED = {**REGISTRY, "placement": {"op": "h2", "probe-h2": "h2"}}
T_OUT = ("passwordauthentication no\nauthorizedkeysfile /etc/ssh/authorized_keys/%u\npermitrootlogin no\npubkeyauthentication yes\n"
       "kbdinteractiveauthentication no\nauthenticationmethods publickey\ndisableforwarding yes\nclientaliveinterval 15\nclientalivecountmax 3\n")


def plan(**kw) -> sh.Plan:
    args = dict(deck_key=DECK, coordinator_key=COORD, coordinator_addr="10.10.10.3")
    args.update(kw)
    return sh.plan(kw.pop("registry", REGISTRY) if "registry" in kw else REGISTRY, kw.pop("host", "h2") if "host" in kw else "h2", **{
        k: v for k, v in args.items() if k not in ("registry", "host")})


class Listener:
    def __init__(self) -> None:
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        # A thread born with every signal blocked: a process-directed signal then has only the main thread to land in,
        # as in the tool itself, which has no other thread.
        old = signal.pthread_sigmask(signal.SIG_BLOCK, set(signal.valid_signals()) - {signal.SIGKILL, signal.SIGSTOP})
        try:
            threading.Thread(target=self._serve, daemon=True).start()
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)

    def _serve(self) -> None:
        while True:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            c.sendall(b"SSH-2.0-fake\r\n")
            c.close()

    def close(self) -> None:
        self.sock.close()


class Fixture(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="sshh")
        self.addCleanup(self._tmp.cleanup)
        self.tmp = self._tmp.name
        self.etc = os.path.join(self.tmp, "etc")
        self.stage = os.path.join(self.tmp, "stage")
        self.libexec = os.path.join(self.tmp, "libexec")
        self.bin = os.path.join(self.tmp, "bin")
        for d in (self.etc, self.stage, self.bin):
            os.makedirs(d)
        self.calls = os.path.join(self.tmp, "calls")
        self.listener = Listener()
        self.addCleanup(self.listener.close)
        self.script("sshd", f'echo "sshd $*" >> {self.calls}\n'
                    f'case "$1" in -t) exit $(cat {self.tmp}/t_rc 2>/dev/null || echo 0);;\n'
                    f'-T) cat {self.tmp}/T_out;; esac\n')
        self.script("systemctl", f'echo "systemctl $*" >> {self.calls}\n'
                    f'[ "$1" = restart ] && exit $(cat {self.tmp}/restart_rc 2>/dev/null || echo 0); exit 0\n')
        self.tools = sh.Tools(sshd=f"{self.bin}/sshd", systemctl=f"{self.bin}/systemctl", restorecon=None)
        self.write(self.tmp, "T_out", T_OUT)

    def script(self, name: str, body: str) -> None:
        p = os.path.join(self.bin, name)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\n" + body)
        os.chmod(p, 0o755)

    @staticmethod
    def write(d: str, name: str, text: str) -> str:
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, name)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
        return p

    def read(self, *parts: str) -> str:
        with open(os.path.join(*parts), encoding="utf-8") as fh:
            return fh.read()

    def sshd_calls(self) -> list[str]:
        try:
            return self.read(self.calls).splitlines()
        except FileNotFoundError:
            return []

    def stage_it(self, *, port: int | None = None, allow: str = "op probe-h2") -> None:
        """A staging as provision writes it, on the loopback listener this test owns."""
        dropin = f"ListenAddress 127.0.0.1\nPort {port or self.listener.port}\nAllowUsers {allow}\n"
        self.write(self.stage, sh.DROPIN, dropin)
        self.write(os.path.join(self.stage, "authorized_keys"), "probe-h2", f'command="{LIBEXEC}/enter-ssh",restrict,pty {DECK}\n')
        self.write(os.path.join(self.stage, "coordinator_keys"), "op", f'from="10.10.10.3",restrict {COORD}\n')
        self.T_listen(port or self.listener.port, allow)

    def T_listen(self, port: int, allow: str) -> None:
        self.write(self.tmp, "T_out", T_OUT + f"listenaddress 127.0.0.1:{port}\n" + "".join(f"allowusers {n}\n" for n in allow.split()))

    def apply(self, proof=None) -> None:
        sh.apply(self.stage, self.etc, self.tools, libexec=self.libexec, proof=proof, sleep=lambda s: None)

    def old_state(self) -> None:
        self.write(os.path.join(self.etc, "sshd_config.d"), sh.DROPIN, "# the old drop-in\nAllowUsers op\n")
        self.write(os.path.join(self.etc, "authorized_keys"), "op", f"{OLD}\n")
        self.write(os.path.join(self.etc, "authorized_keys"), "stale", f"{OLD}\n")


class Render(unittest.TestCase):
    def test_the_operators_line_has_no_forced_command_and_the_coordinators_address(self):
        p = plan()
        self.assertEqual(p.coordinator_line, f'from="10.10.10.3",restrict {COORD}\n')
        self.assertNotIn("command=", p.coordinator_line)

    def test_placed_logins_are_forced_to_the_installed_enter_ssh_in_the_shape_ssh_add_login_reads(self):
        p = plan()
        self.assertEqual(p.deck_lines, {"probe-h2": f'command="{LIBEXEC}/enter-ssh",restrict,pty {DECK}\n'})

    def test_the_dropin_listens_on_the_registry_address_and_allows_the_operator(self):
        lines = plan().dropin.splitlines()
        for want in ("ListenAddress 192.168.200.79", "Port 22", "AllowUsers op probe-h2", "PasswordAuthentication no",
                     "AuthenticationMethods publickey", "AuthorizedKeysFile /etc/ssh/authorized_keys/%u", "PermitRootLogin no",
                     "AllowTcpForwarding no", "PerSourcePenaltyExemptList 127.0.0.1,::1",
                     "ClientAliveInterval 15", "ClientAliveCountMax 3"):
            self.assertIn(want, lines)
        self.assertNotIn("ListenAddress 127.0.0.1", lines)
        self.assertEqual(sum(ln.startswith("AllowUsers ") for ln in lines), 1)

    def test_an_operator_that_is_also_placed_has_one_keys_file_with_both_lines_and_is_allowed_once(self):
        p = plan(registry=OP_PLACED)
        deck = f'command="{LIBEXEC}/enter-ssh",restrict,pty {DECK}\n'
        coord = f'from="10.10.10.3",restrict {COORD}\n'
        self.assertEqual(p.etc_keys, {"op": coord + deck, "probe-h2": deck})
        self.assertEqual(p.allow, ["op", "probe-h2"])
        self.assertEqual([ln for ln in p.dropin.splitlines() if ln.startswith("AllowUsers ")], ["AllowUsers op probe-h2"])
        self.assertEqual(plan().etc_keys, {"op": coord, "probe-h2": deck})    # the unplaced operator: as before

    def test_the_same_key_is_found_whatever_comment_or_options_come_with_it(self):
        for reg in (REGISTRY, OP_PLACED):
            for deck in (COORD + " deck@h1", f'command="a b",restrict {COORD} x y'):
                with self.subTest(deck=deck), self.assertRaisesRegex(sh.Refused, "same key"):
                    plan(registry=reg, deck_key=deck)
        plan(deck_key=DECK + " same comment", coordinator_key=COORD + " same comment")

    def test_key_identity_reads_a_line_as_sshd_does(self):
        blob = COORD.split()[1]
        rsa = "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQC7"
        same = {
            "escaped quote hides nothing": f'command="echo \\"",restrict {COORD}',
            "escaped quote and comment": f'command="/x \\"a",restrict,pty {COORD} deck@h1',
            "tab separated": f"restrict\t{COORD.replace(' ', chr(9))}\tc",
            "a key type outside the whitelist": f'from="a b",restrict {rsa} c',
        }
        for name, line in same.items():
            with self.subTest(name):
                self.assertIsNotNone(sh.key_identity(line))
        self.assertEqual(sh.key_identity(f'command="echo \\"",restrict {COORD}'), tuple(COORD.split()))
        self.assertEqual(sh.key_identity(f'command="x {COORD}" {DECK}'), tuple(DECK.split()))  # quoted key text is no key
        # sshd: the first backslash is literal, \" is skipped, the quote stays open, the options end after y"
        self.assertEqual(sh.key_identity(f'command="x\\\\" y" {COORD} c'), tuple(COORD.split()))
        for option in ("restrict", "no-pty", "cert-authority", "ssh-rsa"):     # no type, or a type its blob does not carry
            with self.subTest(option=option):
                self.assertIsNone(sh.key_identity(f"{option} {blob}"))
        self.assertEqual(sh.key_identity(f'x\\" {COORD} c'), tuple(COORD.split()))   # sshd skips \" outside quotes too
        rsa_blob = "AAAAB3NzaC1yc2EAAAADAQABAAABgQC7"
        self.assertEqual(sh.key_identity(f"rsa-sha2-512 {rsa_blob} c"), ("ssh-rsa", rsa_blob))   # one key to sshd as ssh-rsa
        self.assertIsNone(sh.key_identity(f"rsa-sha2-512 {blob}"))
        self.assertIsNone(sh.key_identity("ssh-rsa AAAAEHNzaC1yc2E="))    # the blob claims more bytes than it holds
        self.assertIsNone(sh.key_identity(f"# {COORD}"))
        self.assertIsNone(sh.key_identity(f"restrict {DECK.split()[0]} comment {blob}"))
        self.assertIsNone(sh.key_identity(""))

    def test_a_non_whitelisted_key_type_and_escaped_quotes_are_still_the_same_key(self):
        rsa = "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQC7"
        for deck, coord in ((f"{rsa} a\n", f'from="10.10.10.3",restrict {rsa} b\n'),
                            (f'command="e \\"",restrict,pty {COORD} c\n', f'from="10.10.10.3",restrict {COORD}\n'),
                            (f'command="x\\\\" y" {COORD} c\n', f'from="10.10.10.3",restrict {COORD}\n'),
                            (f"rsa-sha2-512 {rsa.split()[1]} a\n", f'from="10.10.10.3",restrict rsa-sha2-512 {rsa.split()[1]}\n'),
                            (f"{rsa} a\n", f'from="10.10.10.3",restrict rsa-sha2-256 {rsa.split()[1]}\n')):
            with self.subTest(deck=deck), self.assertRaisesRegex(sh.Refused, "hold the same key"):
                sh.merge_keys({"op": deck}, {"op": coord})

    def test_distinct_keys_are_not_the_same_key_for_any_comment_shape(self):
        for deck in (f'command="x {COORD}" {DECK}\n', f"# {COORD}\n{DECK} c\n", "\n"):
            with self.subTest(deck=deck):
                sh.merge_keys({"op": deck}, {"op": f'from="10.10.10.3",restrict {COORD}\n'})

    def test_a_deck_key_equal_to_the_coordinators_is_refused_with_the_other_key_as_the_positive_control(self):
        for reg in (REGISTRY, OP_PLACED):
            with self.subTest(placed=reg is OP_PLACED), self.assertRaisesRegex(sh.Refused, "same key"):
                plan(registry=reg, deck_key=COORD)
        plan(registry=OP_PLACED, deck_key=DECK)

    def test_refusals(self):
        def reg(**over):
            r = {"hosts": {"h2": {**REGISTRY["hosts"]["h2"], **over}}, "placement": dict(REGISTRY["placement"])}
            return r
        cases = {
            "no ssh entry": dict(registry=reg(ssh=None)),
            "loopback listen": dict(registry=reg(sshd={"address": "127.0.0.1", "port": 22})),
            "any listen": dict(registry=reg(sshd={"address": "0.0.0.0", "port": 22})),
            "no sshd pin": dict(registry=reg(sshd=None)),
            "operator mismatch": dict(registry=reg(operator="root")),
            "unknown host": dict(host="nowhere"),
            "from a pattern": dict(coordinator_addr="10.10.10.*"),
            "from any": dict(coordinator_addr="0.0.0.0"),
            "from any network": dict(coordinator_addr="0.0.0.0/0"),
            "from any v6 network": dict(coordinator_addr="::/0"),
            "from the unspecified address as a network": dict(coordinator_addr="0.0.0.0/32"),
            "from a network with host bits set": dict(coordinator_addr="10.10.10.3/24"),
            "from a network with trailing text": dict(coordinator_addr="10.10.10.0/24x"),
            "from a zoned network": dict(coordinator_addr="fe80::%eth0/64"),
            "nobody placed": dict(registry={**reg(), "placement": {"far": "home"}}),
        }
        for label, kw in cases.items():
            with self.subTest(label), self.assertRaises(sh.Refused):
                plan(**kw)
        plan()    # the positive control: the same registry, unmodified, plans

    def test_from_a_network_writes_the_cidr_and_an_address_stays_bare(self):
        for given, label in (("10.10.10.0/24", "10.10.10.0/24"), ("10.10.10.3", "10.10.10.3"), ("10.10.10.3/32", "10.10.10.3"),
                             ("fd00::/64", "fd00::/64"), ("fd00::3/128", "fd00::3"),
                             ("10.10.0.0/255.255.0.0", "10.10.0.0/16"), ("fe80::3%eth0", "fe80::3%eth0")):
            with self.subTest(given):
                p = plan(coordinator_addr=given)
                self.assertEqual(p.coordinator_line, f'from="{label}",restrict {COORD}\n')
                self.assertEqual(p.coordinator_addr, label)

    def test_keys(self):
        with tempfile.TemporaryDirectory() as d:
            ok = Fixture.write(d, "ok.pub", COORD + " owner@x\n")
            self.assertEqual(sh.read_key(ok), COORD)
            for label, text in (("options", 'command="x" ' + COORD + "\n"), ("two", COORD + "\n" + DECK + "\n"),
                                ("private", "-----BEGIN OPENSSH PRIVATE KEY-----\n"), ("empty", "")):
                with self.subTest(label), self.assertRaises(sh.Refused):
                    sh.read_key(Fixture.write(d, "bad.pub", text))


class Apply(Fixture):
    def test_writes_the_staged_files_where_sshd_reads_them_and_restarts(self):
        self.stage_it()
        self.apply()
        self.assertEqual(self.read(self.etc, "sshd_config.d", sh.DROPIN), self.read(self.stage, sh.DROPIN))
        self.assertEqual(self.read(self.etc, "authorized_keys", "op"), f'from="10.10.10.3",restrict {COORD}\n')
        self.assertEqual(self.read(self.etc, "authorized_keys", "probe-h2"), f'command="{LIBEXEC}/enter-ssh",restrict,pty {DECK}\n')
        self.assertEqual(oct(os.stat(os.path.join(self.etc, "sshd_config.d", sh.DROPIN)).st_mode & 0o777), "0o600")
        self.assertEqual(self.sshd_calls(), ["sshd -t", "sshd -T", "systemctl enable sshd.service", "systemctl restart sshd.service"])

    def stage_operator_placed(self) -> tuple[str, str]:
        self.stage_it()
        deck = f'command="{LIBEXEC}/enter-ssh",restrict,pty {DECK}\n'
        self.write(os.path.join(self.stage, "authorized_keys"), "op", deck)
        return f'from="10.10.10.3",restrict {COORD}\n', deck

    def test_an_operator_that_is_also_placed_gets_one_keys_file_with_both_lines(self):
        coord, deck = self.stage_operator_placed()
        self.apply()
        self.assertEqual(self.read(self.etc, "authorized_keys", "op"), coord + deck)
        self.assertEqual(self.read(self.etc, "authorized_keys", "probe-h2"), deck)

    def test_a_failed_proof_puts_the_old_file_back_over_the_two_line_one(self):
        self.old_state()
        self.stage_operator_placed()
        with self.assertRaises(sh.Refused):
            self.apply(proof=lambda since: (_ for _ in ()).throw(sh.Refused("no fresh login")))
        self.assertEqual(self.read(self.etc, "authorized_keys", "op"), f"{OLD}\n")
        self.assertEqual(sorted(os.listdir(os.path.join(self.etc, "authorized_keys"))), ["op", "stale"])
        self.assertEqual(sum("restart" in c for c in self.sshd_calls()), 2)

    def test_a_staged_keys_file_without_a_final_newline_is_refused_before_a_write(self):
        self.stage_operator_placed()
        self.write(os.path.join(self.stage, "authorized_keys"), "op", "no newline")
        with self.assertRaisesRegex(sh.Refused, "does not end in a newline"):
            self.apply()
        self.assertEqual(os.listdir(self.etc), [])

    def test_a_coordinator_file_without_a_final_newline_is_refused_too_it_is_the_one_that_would_join_lines(self):
        self.stage_operator_placed()
        self.write(os.path.join(self.stage, "coordinator_keys"), "op", f'from="10.10.10.3",restrict {COORD}')
        with self.assertRaisesRegex(sh.Refused, "does not end in a newline"):
            self.apply()
        self.assertEqual(os.listdir(self.etc), [])

    def test_a_staged_deck_line_holding_the_coordinators_key_is_refused_before_a_write(self):
        self.stage_operator_placed()
        self.write(os.path.join(self.stage, "authorized_keys"), "op", f'command="{LIBEXEC}/enter-ssh",restrict,pty {COORD}\n')
        with self.assertRaisesRegex(sh.Refused, "hold the same key"):
            self.apply()
        self.assertEqual(os.listdir(self.etc), [])

    def test_staged_lines_differing_only_in_comment_or_options_hold_the_same_key(self):
        for deck in (f'command="{LIBEXEC}/enter-ssh",restrict,pty {COORD} deck@h1\n',
                     f'command="{LIBEXEC}/enter-ssh",restrict,pty {COORD}\n'):
            self.stage_operator_placed()
            self.write(os.path.join(self.stage, "authorized_keys"), "op", deck)
            self.write(os.path.join(self.stage, "coordinator_keys"), "op", f'from="10.10.10.3",restrict {COORD} coord@h2\n')
            with self.subTest(deck=deck), self.assertRaisesRegex(sh.Refused, "hold the same key"):
                self.apply()
            self.assertEqual(os.listdir(self.etc), [])

    def test_sshd_t_refusing_puts_the_old_files_back_and_never_restarts(self):
        self.old_state()
        self.stage_it()
        self.write(self.tmp, "t_rc", "1")
        # the rollback's own sshd -t fails too here; the case is the order: nothing was restarted
        with self.assertRaises(sh.RollbackFailed):
            self.apply()
        self.assertFalse(any("restart" in c for c in self.sshd_calls()))

    def test_effective_settings_overridden_by_an_earlier_file_roll_back_without_a_restart(self):
        self.old_state()
        self.stage_it()
        self.write(self.tmp, "T_out", self.read(self.tmp, "T_out").replace("passwordauthentication no", "passwordauthentication yes"))
        with self.assertRaisesRegex(sh.Refused, "passwordauthentication.*earlier sshd_config file wins"):
            self.apply()
        self.assertEqual(self.read(self.etc, "sshd_config.d", sh.DROPIN), "# the old drop-in\nAllowUsers op\n")
        self.assertFalse(any("restart" in c for c in self.sshd_calls()))

    def test_a_keepalive_overridden_by_an_earlier_file_is_refused(self):
        for k in ("clientaliveinterval 15", "clientalivecountmax 3"):
            with self.subTest(k):
                self.old_state()
                self.stage_it()
                self.write(self.tmp, "T_out", self.read(self.tmp, "T_out").replace(k, k.split()[0] + " 0"))
                with self.assertRaisesRegex(sh.Refused, k.split()[0] + ".*earlier sshd_config file wins"):
                    self.apply()
                self.assertFalse(any("restart" in c for c in self.sshd_calls()))

    def test_a_wrong_listen_address_or_allowusers_rolls_back(self):
        for label, bad in (("listen", lambda t: t.replace("listenaddress 127.0.0.1:", "listenaddress 0.0.0.0:")),
                           ("allowusers", lambda t: t.replace("allowusers op\n", ""))):
            with self.subTest(label):
                self.old_state()
                self.stage_it()
                self.write(self.tmp, "T_out", bad(self.read(self.tmp, "T_out")))
                with self.assertRaises(sh.Refused):
                    self.apply()
                self.assertEqual(self.read(self.etc, "authorized_keys", "op"), f"{OLD}\n")

    def test_a_failed_proof_restores_the_old_config_and_restarts_sshd_on_it(self):
        """The lockout guard. The old files are exactly back, a file of ours that did not exist is gone, and sshd
        was restarted twice: onto the new configuration, then back onto the old."""
        self.old_state()
        self.stage_it()

        def refuse(since: float) -> None:
            raise sh.Refused("no fresh login of op")
        with self.assertRaisesRegex(sh.Refused, "no fresh login of op; the old configuration is back and sshd restarted on it"):
            self.apply(proof=refuse)
        self.assertEqual(self.read(self.etc, "sshd_config.d", sh.DROPIN), "# the old drop-in\nAllowUsers op\n")
        self.assertEqual(sorted(os.listdir(os.path.join(self.etc, "authorized_keys"))), ["op", "stale"])
        self.assertEqual(self.read(self.etc, "authorized_keys", "op"), f"{OLD}\n")
        self.assertEqual(sum("restart" in c for c in self.sshd_calls()), 2)

    def test_a_failed_proof_with_nothing_before_leaves_nothing_of_ours(self):
        self.stage_it()
        with self.assertRaises(sh.Refused):
            self.apply(proof=lambda since: (_ for _ in ()).throw(sh.Refused("no")))
        self.assertFalse(os.path.exists(os.path.join(self.etc, "sshd_config.d", sh.DROPIN)))
        self.assertFalse(os.path.exists(os.path.join(self.etc, "authorized_keys")))

    def test_a_proof_that_passes_keeps_the_new_files_and_is_given_the_restart_time(self):
        """The positive control of the two cases above: the same staging, the proof satisfied."""
        self.old_state()
        self.stage_it()
        seen: list[float] = []
        self.apply(proof=seen.append)
        self.assertEqual(len(seen), 1)
        self.assertEqual(self.read(self.etc, "authorized_keys", "op"), f'from="10.10.10.3",restrict {COORD}\n')
        self.assertFalse(os.path.exists(os.path.join(self.etc, "authorized_keys", "stale")))

    def test_a_failed_restart_rolls_back(self):
        self.old_state()
        self.stage_it()
        self.write(self.tmp, "restart_rc", "1")
        with self.assertRaises(sh.RollbackFailed):    # the restart onto the old config fails as well here
            self.apply()
        self.assertEqual(self.read(self.etc, "authorized_keys", "op"), f"{OLD}\n")

    def test_no_banner_rolls_back(self):
        self.old_state()
        self.stage_it(port=1)    # nothing listens there
        with self.assertRaisesRegex(sh.Refused, "does not answer"):
            self.apply()
        self.assertEqual(self.read(self.etc, "authorized_keys", "op"), f"{OLD}\n")

    def test_staging_that_disagrees_with_itself_is_refused_before_a_write(self):
        self.stage_it(allow="op probe-h2 extra")
        with self.assertRaisesRegex(sh.Refused, "AllowUsers names"):
            self.apply()
        self.assertEqual(os.listdir(self.etc), [])

    def restorecon_tools(self) -> None:
        """restorecon as the real one behaves on a path that is gone: it fails."""
        self.script("restorecon", f'echo "restorecon $*" >> {self.calls}\nfor a in "$@"; do case "$a" in -*) ;; *) [ -e "$a" ] || exit 255;; esac; done\n')
        self.tools = sh.Tools(sshd=self.tools.sshd, systemctl=self.tools.systemctl, restorecon=f"{self.bin}/restorecon")

    def test_a_first_install_rolls_back_through_selinux_and_still_restarts_sshd(self):
        """Nothing existed before: the rollback removes both paths, restorecon on them would fail, and sshd must be
        restarted all the same or it runs the new configuration with its keys directory gone."""
        self.restorecon_tools()
        self.stage_it()
        with self.assertRaisesRegex(sh.Refused, "the old configuration is back and sshd restarted on it"):
            self.apply(proof=lambda since: (_ for _ in ()).throw(sh.Refused("no fresh login")))
        self.assertEqual(sum("systemctl restart" in c for c in self.sshd_calls()), 2)
        self.assertFalse(os.path.exists(os.path.join(self.etc, "authorized_keys")))

    def test_a_rollback_step_that_fails_does_not_skip_the_restart(self):
        self.old_state()
        self.stage_it()
        # fine on the way in, failing on the way back
        self.script("restorecon", f'n=$(cat {self.tmp}/n 2>/dev/null || echo 0); echo $((n+1)) > {self.tmp}/n; [ "$n" -ge 1 ] && exit 1; exit 0\n')
        self.tools = sh.Tools(sshd=self.tools.sshd, systemctl=self.tools.systemctl, restorecon=f"{self.bin}/restorecon")
        with self.assertRaises(sh.RollbackFailed):
            self.apply(proof=lambda since: (_ for _ in ()).throw(sh.Refused("no")))
        self.assertEqual(sum("systemctl restart" in c for c in self.sshd_calls()), 2)

    def test_the_proof_window_opens_after_the_restart_not_before(self):
        self.stage_it()
        seen: list[float] = []
        stamps: list[float] = []
        real = sh.restart

        def restart_then_stamp(tools):
            real(tools)
            stamps.append(__import__("time").time())
        with mock.patch.object(sh, "restart", restart_then_stamp):
            self.apply(proof=seen.append)
        self.assertGreaterEqual(seen[0], stamps[0])

    def signalling_sshd(self) -> None:
        """sshd whose second -t (the rollback's) sends INT, TERM and HUP to its parent, once."""
        n = os.path.join(self.tmp, "t_count")
        self.script("sshd", f'echo "sshd $*" >> {self.calls}\n'
                    f'case "$1" in -t) c=$(cat {n} 2>/dev/null || echo 0); echo $((c+1)) > {n}; '
                    f'if [ "$c" -eq 1 ]; then : > {self.tmp}/sent; kill -INT $PPID; kill -TERM $PPID; kill -HUP $PPID; fi; exit 0;;\n'
                    f'-T) cat {self.tmp}/T_out;; esac\n')

    def with_term_handler(self, proof):
        def interrupted(n, f):
            raise KeyboardInterrupt
        old = [signal.signal(sig, interrupted) for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)]
        try:
            self.apply(proof=proof)
        finally:
            for sig, h in zip((signal.SIGINT, signal.SIGTERM, signal.SIGHUP), old):
                signal.signal(sig, h)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "sent")), "the stand-in never signalled")

    @staticmethod
    def refuse(since: float) -> None:
        raise sh.Refused("no fresh login")

    def test_a_second_signal_during_the_rollback_does_not_stop_it(self):
        self.old_state()
        self.stage_it()
        self.signalling_sshd()
        with self.assertRaisesRegex(sh.Refused, "the old configuration is back"):
            self.with_term_handler(self.refuse)
        self.assertEqual(self.read(self.etc, "authorized_keys", "op"), f"{OLD}\n")
        self.assertEqual(sum("systemctl restart" in c for c in self.sshd_calls()), 2)

    def test_a_second_signal_does_not_hide_a_rollback_that_failed(self):
        """The signals are dropped when the hold ends; the operator must still hear RollbackFailed (exit 3)."""
        self.old_state()
        self.stage_it()
        self.signalling_sshd()
        self.write(self.tmp, "restart_rc", "1")     # the restart onto the old configuration fails too
        with self.assertRaises(sh.RollbackFailed):
            self.with_term_handler(self.refuse)

    def test_an_interrupt_or_a_signal_during_the_proof_puts_the_old_config_back(self):
        for label, raiser in (("ctrl-c", KeyboardInterrupt), ("term", None)):
            with self.subTest(label):
                self.old_state()
                self.stage_it()

                def wait(since: float, raiser=raiser) -> None:
                    if raiser:
                        raise raiser()
                    os.kill(os.getpid(), signal.SIGTERM)
                old = signal.signal(signal.SIGTERM, lambda n, f: (_ for _ in ()).throw(KeyboardInterrupt()))
                try:
                    with self.assertRaises(KeyboardInterrupt):
                        self.apply(proof=wait)
                finally:
                    signal.signal(signal.SIGTERM, old)
                self.assertEqual(self.read(self.etc, "authorized_keys", "op"), f"{OLD}\n")
                self.assertEqual(self.read(self.etc, "sshd_config.d", sh.DROPIN), "# the old drop-in\nAllowUsers op\n")

    def test_an_extra_or_wildcard_listen_address_from_another_file_is_refused(self):
        for extra in ("listenaddress 0.0.0.0:22\n", "listenaddress [::]:22\n", "listenaddress 127.0.0.1:2222\n"):
            with self.subTest(extra):
                self.old_state()
                self.stage_it()
                self.write(self.tmp, "T_out", self.read(self.tmp, "T_out") + extra)
                with self.assertRaisesRegex(sh.Refused, "not only"):
                    self.apply()
                self.assertFalse(any("restart" in c for c in self.sshd_calls()))
                os.unlink(self.calls)

    def test_each_hardening_setting_overridden_elsewhere_is_refused(self):
        for k in ("kbdinteractiveauthentication no", "authenticationmethods publickey", "disableforwarding yes"):
            with self.subTest(k):
                self.old_state()
                self.stage_it()
                self.write(self.tmp, "T_out", self.read(self.tmp, "T_out").replace(k, k.split()[0] + " other"))
                with self.assertRaises(sh.Refused):
                    self.apply()

    def test_a_key_file_that_is_not_utf8_is_a_refusal_not_a_traceback(self):
        self.stage_it()
        os.makedirs(os.path.join(self.etc, "authorized_keys"))
        with open(os.path.join(self.etc, "authorized_keys", "x"), "wb") as fh:
            fh.write(b"\xff\xfe")
        with self.assertRaisesRegex(sh.Refused, "not UTF-8"):
            self.apply()

    def test_nothing_staged_is_refused(self):
        with self.assertRaisesRegex(sh.Refused, "nothing staged"):
            self.apply()


class Proof(unittest.TestCase):
    FP = "SHA256:abcd"

    def run_proof(self, journal_text: str, timeout: float = 10, net: str = "10.10.10.3") -> None:
        now = [0.0]
        seen: list[float] = []

        def journal(since: float) -> str:
            seen.append(since)
            return journal_text

        def clock() -> float:
            return now[0]

        def sleep(s: float) -> None:
            now[0] += s
        with redirect_stderr(io.StringIO()):
            sh.journal_proof(sh.Tools(), operator="op", coord_addr=net, fp=self.FP, timeout_s=timeout,
                             clock=clock, sleep=sleep, journal=journal)(123.0)
        self.assertEqual(seen[0], 123.0)

    def test_the_coordinators_key_from_its_address_is_the_proof(self):
        self.run_proof(f"x\nAccepted publickey for op from 10.10.10.3 port 5 ssh2: ED25519 {self.FP}\n")

    def test_a_source_inside_the_network_is_the_proof_and_outside_is_not(self):
        line = "Accepted publickey for op from {} port 5 ssh2: ED25519 " + self.FP
        self.run_proof(line.format("10.10.10.3"), net="10.10.10.0/24")
        for label, src in (("another network", "10.10.11.3"), ("not an address", "host.example"), ("another family", "fd00::3")):
            with self.subTest(label), self.assertRaisesRegex(sh.Refused, "no fresh login of op from 10.10.10.0/24"):
                self.run_proof(line.format(src), net="10.10.10.0/24")
        # The same family and range: only the zone keeps it out (ip_address parses it, `in` ignores it).
        self.run_proof(line.format("fe80::1"), net="fe80::/64")
        with self.assertRaisesRegex(sh.Refused, "no fresh login"):
            self.run_proof(line.format("fe80::1%eth0"), net="fe80::/64")
        # A zoned address as --from, as the base accepted it: that zone only.
        self.run_proof(line.format("fe80::3%eth0"), net="fe80::3%eth0")
        for src in ("fe80::3%eth1", "fe80::3", "fe80::4%eth0"):
            with self.subTest(src), self.assertRaisesRegex(sh.Refused, "no fresh login of op from fe80::3%eth0"):
                self.run_proof(line.format(src), net="fe80::3%eth0")

    def test_anything_else_is_not(self):
        for label, line in (("another key", "Accepted publickey for op from 10.10.10.3 port 5 ssh2: ED25519 SHA256:other"),
                            ("another address", f"Accepted publickey for op from 10.9.9.9 port 5 ssh2: ED25519 {self.FP}"),
                            ("another user", f"Accepted publickey for probe-h2 from 10.10.10.3 port 5 ssh2: ED25519 {self.FP}"),
                            ("a password", f"Accepted password for op from 10.10.10.3 port 5 ssh2"),
                            ("nothing", "")):
            with self.subTest(label), self.assertRaisesRegex(sh.Refused, "no fresh login"):
                self.run_proof(line)


class Provision(Fixture):
    def args(self, dry: bool, **over) -> argparse.Namespace:
        keys = os.path.join(self.tmp, "keys")
        ns = dict(dry_run=dry, operator_key=self.write(keys, "deck.pub", DECK + " deck\n"),
                  coordinator_key=self.write(keys, "coord.pub", COORD + " coord\n"), coordinator_from="10.10.10.3", proof_timeout=5)
        ns.update(over)
        return argparse.Namespace(**ns)

    def enter(self) -> str:
        p = self.write(os.path.join(self.tmp, "moveto"), "enter", "#!/bin/sh\n")
        os.chmod(p, 0o755)
        return p

    def provision(self, dry: bool, enter: str | None = None, registry: dict = REGISTRY, **kw) -> tuple[int, str]:
        out: list[str] = []
        rc = sh.provision(self.args(dry), self.tools, registry, "h2", say=out.append, stage=self.stage, etc=self.etc, libexec=LIBEXEC,
                          enter=enter or self.enter(), checkout=HERE, sleep=lambda s: None, **kw)
        return rc, "\n".join(out)

    def test_dry_run_shows_every_change_and_writes_nothing(self):
        self.args(True), self.enter()    # the inputs a run is handed exist first
        before = sorted(os.listdir(self.tmp))
        rc, out = self.provision(True)
        self.assertEqual(rc, 0, out)
        for want in (f'would write {self.stage}/{sh.DROPIN} (0600):', "    ListenAddress 192.168.200.79", "    AllowUsers op probe-h2",
                     f'    from="10.10.10.3",restrict {COORD}', f'    command="{LIBEXEC}/enter-ssh",restrict,pty {DECK}',
                     f"would install {self.etc}/authorized_keys/op (0644)", f"would install {self.etc}/sshd_config.d/{sh.DROPIN} (0600)",
                     "a fresh login of op from 10.10.10.3", "passwords stop working", "restore.sh"):
            self.assertIn(want, out)
        opline = [ln for ln in out.splitlines() if "restrict " in ln and "from=" in ln]
        self.assertTrue(opline and all("command=" not in ln for ln in opline))
        self.assertEqual(sorted(os.listdir(self.tmp)), before)
        self.assertEqual(os.listdir(self.stage), [])
        self.assertEqual(os.listdir(self.etc), [])

    def test_dry_run_names_the_label_not_the_argv(self):
        self.args(True), self.enter()
        for given, label in (("10.10.10.0/24", "10.10.10.0/24"), ("10.10.10.3/32", "10.10.10.3"), ("10.10.0.0/255.255.0.0", "10.10.0.0/16")):
            with self.subTest(given):
                out: list[str] = []
                sh.provision(self.args(True, coordinator_from=given), self.tools, REGISTRY, "h2", say=out.append, stage=self.stage,
                             etc=self.etc, libexec=LIBEXEC, enter=self.enter(), checkout=HERE, sleep=lambda s: None)
                text = "\n".join(out)
                self.assertIn(f'    from="{label}",restrict {COORD}', text)
                self.assertIn(f"a fresh login of op from {label} (", text)

    def test_dry_run_of_an_operator_that_is_also_placed_prints_its_two_line_file(self):
        self.args(True), self.enter()
        rc, out = self.provision(True, registry=OP_PLACED)
        self.assertEqual(rc, 0, out)
        lines = out.splitlines()
        at = lines.index(f"would install {self.etc}/authorized_keys/op (0644) from the staging, two lines, the coordinator's then the deck's:")
        self.assertEqual(lines[at + 1:at + 3], [f'    from="10.10.10.3",restrict {COORD}', f'    command="{LIBEXEC}/enter-ssh",restrict,pty {DECK}'])
        self.assertEqual(sum(ln.startswith(f"would install {self.etc}/authorized_keys/op ") for ln in lines), 1)
        _, plain = self.provision(True)
        order = [ln.split("/authorized_keys/")[1].split(" ")[0] for ln in plain.splitlines() if ln.startswith(f"would install {self.etc}/authorized_keys/")]
        self.assertEqual(order, ["probe-h2", "op"])    # not placed: logins, then the operator, as before
        self.assertIn("AllowUsers op probe-h2", out)
        self.assertEqual(os.listdir(self.etc), [])

    def test_dry_run_without_moveto_shows_everything_and_says_a_real_run_refuses(self):
        rc, out = self.provision(True, enter=os.path.join(self.tmp, "nowhere", "enter"))
        self.assertEqual(rc, 1)
        self.assertIn("a real run would refuse: no ", out)
        self.assertIn("install moveto first", out)
        self.assertIn("    ListenAddress 192.168.200.79", out)

    def test_a_real_run_needs_root_and_moveto(self):
        with mock.patch("os.geteuid", return_value=1000), self.assertRaisesRegex(sh.Refused, "run as root"):
            self.provision(False)
        with mock.patch("os.geteuid", return_value=0), self.assertRaisesRegex(sh.Refused, "install moveto first"):
            self.provision(False, enter=os.path.join(self.tmp, "nowhere", "enter"))
        self.assertEqual(os.listdir(self.stage), [])

    def real_run(self, proof):
        # The sandbox is not root: chown is a no-op for the files it just made, and sshd's address is the listener's.
        reg = {**REGISTRY, "hosts": {"h2": {**REGISTRY["hosts"]["h2"], "sshd": {"address": "192.168.200.79", "port": self.listener.port}}}}
        self.script("ssh-keygen", 'echo "256 SHA256:abcd comment (ED25519)"\n')
        self.tools = sh.Tools(sshd=self.tools.sshd, systemctl=self.tools.systemctl, ssh_keygen=f"{self.bin}/ssh-keygen", restorecon=None)
        self.T_listen(self.listener.port, "op probe-h2")
        self.write(self.tmp, "T_out", self.read(self.tmp, "T_out").replace("127.0.0.1:", "192.168.200.79:"))
        out: list[str] = []
        with mock.patch("os.geteuid", return_value=0), mock.patch("os.chown"), \
                mock.patch.object(sh, "banner", lambda *a, **k: None):
            rc = sh.provision(self.args(False), self.tools, reg, "h2", say=out.append, stage=self.stage, etc=self.etc, libexec=self.libexec,
                              enter=self.enter(), checkout=HERE, proof_factory=lambda *a, **k: proof, sleep=lambda s: None)
        return rc

    def test_a_real_run_stages_applies_and_the_staging_is_one_ssh_add_login_reads(self):
        self.assertEqual(self.real_run(lambda since: None), 0)
        names = sorted(os.listdir(self.stage))
        for n in ("50-agent-fabric.conf", "authorized_keys", "coordinator_keys", "enter-ssh", "enter-ssh.conf", "restore.sh", "ssh_host.py"):
            self.assertIn(n, names)
        restore = self.read(self.stage, "restore.sh")
        self.assertIn(f"{self.stage}/ssh_host.py", restore)
        self.assertIn("exec /usr/bin/python3 -I ", restore)
        self.assertIn(" apply --stage ", restore)
        self.assertEqual(os.listdir(os.path.join(self.stage, "authorized_keys")), ["probe-h2"])
        self.assertEqual(self.read(self.etc, "authorized_keys", "op"), f'from="10.10.10.3",restrict {COORD}\n')
        # ssh_add_login.py's own reader of the staging: the operator's file is not among the ones it compares
        self.assertEqual(sal.operator_key(self.stage, self.libexec, os.getuid()), DECK)

    def test_a_real_run_whose_proof_fails_leaves_the_old_config_and_the_old_staging(self):
        self.old_state()
        prior = self.write(os.path.join(self.stage, "authorized_keys"), "probe-h2", "OLD STAGED LINE\n")
        self.write(self.stage, sh.DROPIN, "ListenAddress 127.0.0.1\nPort 1\nAllowUsers op probe-h2\n")
        with self.assertRaises(sh.Refused):
            self.real_run(lambda since: (_ for _ in ()).throw(sh.Refused("no fresh login")))
        self.assertEqual(self.read(self.etc, "authorized_keys", "op"), f"{OLD}\n")
        # restore.sh, run by the next ssh_add_login.py, must not find the rejected configuration waiting
        self.assertEqual(self.read(prior), "OLD STAGED LINE\n")
        self.assertEqual(self.read(self.stage, sh.DROPIN), "ListenAddress 127.0.0.1\nPort 1\nAllowUsers op probe-h2\n")
        self.assertFalse(os.path.exists(os.path.join(self.stage, "coordinator_keys", "op")))
        self.assertFalse(os.path.exists(os.path.join(self.stage, "restore.sh")))

    def test_a_first_run_whose_proof_fails_leaves_no_staging_at_all(self):
        os.rmdir(self.stage)
        with self.assertRaises(sh.Refused):
            self.real_run(lambda since: (_ for _ in ()).throw(sh.Refused("no fresh login")))
        self.assertFalse(os.path.exists(self.stage))
        self.assertFalse(os.path.exists(os.path.join(self.etc, "authorized_keys")))

    def test_dry_run_names_the_libexec_installs_and_every_removal(self):
        self.write(os.path.join(self.stage, "authorized_keys"), "gone-login", "x\n")
        self.write(os.path.join(self.etc, "authorized_keys"), "stale", f"{OLD}\n")
        rc, out = self.provision(True)
        self.assertEqual(rc, 0, out)
        self.assertIn(f"would install {LIBEXEC}/enter-ssh from the staging", out)
        self.assertIn(f"would install {LIBEXEC}/enter-ssh.conf from the staging", out)
        self.assertIn(f"would remove from the staging: {self.stage}/authorized_keys/gone-login", out)
        self.assertIn(f"would remove from {self.etc}/authorized_keys: stale", out)


class MainContract(Fixture):
    """The documented exit codes of main: 0, 1 a refusal or an interrupt, 2 usage, 3 a rollback that failed."""

    def main(self, *argv: str) -> int:
        with redirect_stderr(io.StringIO()):
            return sh.main(list(argv), {})

    def test_usage_is_2(self):
        self.assertEqual(self.main(), 2)
        self.assertEqual(self.main("provision"), 2)

    def test_a_refusal_is_1_and_nothing_staged_is_one(self):
        self.assertEqual(self.main("apply", "--stage", self.stage), 1)

    def test_an_interrupted_apply_is_1_and_a_failed_rollback_is_3(self):
        with mock.patch.object(sh, "apply", side_effect=KeyboardInterrupt):
            self.assertEqual(self.main("apply", "--stage", self.stage), 1)
        with mock.patch.object(sh, "apply", side_effect=sh.RollbackFailed("x")):
            self.assertEqual(self.main("apply", "--stage", self.stage), 3)
        with mock.patch.object(sh, "apply", return_value=None):
            self.assertEqual(self.main("apply", "--stage", self.stage), 0)


class DefaultStage(unittest.TestCase):
    def test_per_platform(self):
        self.assertEqual(sal.default_stage({"AGENT_FABRIC_PLATFORM": "fedora-qubes"}), "/rw/config/agent-fabric-ssh")
        self.assertEqual(sal.default_stage({"AGENT_FABRIC_PLATFORM": "almalinux"}), "/etc/agent-fabric-ssh")
        self.assertEqual(sal.default_stage({"AGENT_FABRIC_PLATFORM": "debian"}), "/etc/agent-fabric-ssh")
        # a distribution detect() has no profile for, on Qubes: the markers decide, "" is not "off Qubes"
        with mock.patch.object(sal.host_platform, "qubes_marker", return_value=True):
            self.assertEqual(sal.default_stage({}), "/rw/config/agent-fabric-ssh")
        with mock.patch.object(sal.host_platform, "qubes_marker", return_value=False):
            self.assertEqual(sal.default_stage({}), "/etc/agent-fabric-ssh")


if __name__ == "__main__":
    unittest.main()
