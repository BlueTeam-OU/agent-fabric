"""tests/test_control_ssh_agent.py — the `ssh-agent` read op (control/ssh_agent.py; j248).

A fake /proc tree and a faked `run` for the logic; two fake programs on a scratch PATH for the real subprocess call (its
argv, its environment). The environment is the test's own: nothing here reads the session's SSH_AUTH_SOCK or a real agent.
"""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import agentd, ctl, ops, ssh_agent  # noqa: E402

OPERATOR = "develop-qzapp/user"
ME = {"login": "me", "host": "develop-qzapp", "address": "develop-qzapp/me"}
FP = "SHA256:" + "A" * 43
CANARY = "canary-value-must-not-appear"
# comm holds a space and parentheses: field 22 is found after the LAST ')'.
STAT = "4242 (ssh-agent (x) y) S 1 4242 4242 0 -1 4194560 100 0 0 0 1 2 0 0 20 0 1 0 987654321 12345 100 18446744073709551615 0 0 0 0 0 0 0 0 0 0 0 0 17 0 0 0 0 0 0\n"
LIMITS = ("Limit                     Soft Limit           Hard Limit           Units     \n"
          "Max cpu time              unlimited            unlimited            seconds   \n"
          "Max core file size        0                    unlimited            bytes     \n")
SHOW = {"LoadState": "loaded", "ActiveState": "active", "SubState": "running", "MainPID": "4242",
        "ExecMainStartTimestamp": "Wed 2026-12-16 10:00:00 UTC", "LimitCORE": "0",
        "FragmentPath": "/usr/lib/systemd/user/ssh-agent.service",
        "DropInPaths": "/usr/lib/systemd/user/service.d/10-timeout-abort.conf /home/me/.config/systemd/user/ssh-agent.service.d/core.conf"}


def show_text(**over: str) -> str:
    return "".join(f"{k}={v}\n" for k, v in {**SHOW, **over}.items())


class Fake:
    """systemctl and ssh-add as run() sees them; records each call."""

    def __init__(self, show: str = "", add: tuple[int, str, str] = (0, f"256 {FP} me@host (ED25519)\n", ""), show_rc: int = 0, show_err: str = ""):
        self.show = show or show_text()
        self.add, self.show_rc, self.show_err = add, show_rc, show_err
        self.calls: list = []

    def __call__(self, argv: list, *, env: dict, timeout: float = 5) -> subprocess.CompletedProcess:
        self.calls.append((argv, env))
        if argv[0] == "systemctl":
            return subprocess.CompletedProcess(argv, self.show_rc, self.show, self.show_err)
        assert argv == ["ssh-add", "-l"], argv
        return subprocess.CompletedProcess(argv, self.add[0], self.add[1], self.add[2])

    def ran(self, name: str) -> list:
        return [c for c in self.calls if c[0][0] == name]


class Base(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="sa")
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.proc = os.path.join(self.tmp, "proc")
        self.write_proc(4242)

    def write_proc(self, pid: int, cmdline: bytes = b"/usr/bin/ssh-agent\0-D\0") -> None:
        d = os.path.join(self.proc, str(pid))
        os.makedirs(d, exist_ok=True)
        for name, body in (("stat", STAT), ("limits", LIMITS), ("cgroup", "0::/user.slice/user-1020.slice/ssh-agent.service\n"),
                           ("environ", f"SSH_AUTH_SOCK=/x\0CANARY_VAR={CANARY}\0")):
            with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                fh.write(body)
        with open(os.path.join(d, "cmdline"), "wb") as fh:
            fh.write(cmdline)

    def section(self, fake: Fake, **kw) -> dict:
        return ssh_agent.section(self.tmp, run=fake, proc=self.proc, runtime_dir="/run/user/1020", **kw)


class Logic(Base):
    def test_a_running_agent_is_read_whole(self) -> None:
        fake = Fake()
        s = self.section(fake)
        self.assertEqual(s["status"], "ok")
        self.assertEqual(s["unit"], {"name": "ssh-agent.service", "load": "loaded", "active": "active", "sub": "running",
                                     "fragment": "/usr/lib/systemd/user/ssh-agent.service", "limit_core": "0",
                                     "drop_ins": ["/usr/lib/systemd/user/service.d/10-timeout-abort.conf",
                                                  "/home/me/.config/systemd/user/ssh-agent.service.d/core.conf"]})
        a = s["agent"]
        self.assertEqual((a["pid"], a["start_tick"], a["started"]), (4242, 987654321, "Wed 2026-12-16 10:00:00 UTC"))
        self.assertEqual(a["cmdline"], ["/usr/bin/ssh-agent", "-D"])
        self.assertEqual(a["cgroup"], ["0::/user.slice/user-1020.slice/ssh-agent.service"])
        self.assertEqual(a["core_limit"], {"soft": "0", "hard": "unlimited"})
        # The owner of the /proc file as read: a real, non-dumpable ssh-agent shows root here (docstring), the fixture's file is ours.
        self.assertEqual(a["environ_owner"]["uid"], os.stat(os.path.join(self.proc, "4242", "environ")).st_uid)
        self.assertEqual(a["unreadable"], [])
        self.assertEqual(s["keys"], {"status": "ok", "loaded": [{"bits": 256, "fingerprint": FP, "comment": "me@host", "type": "ED25519"}]})

    def test_the_start_tick_is_field_22_not_a_field_shifted_by_the_comm(self) -> None:
        self.assertEqual(ssh_agent._start_tick(STAT), 987654321)
        with self.assertRaises((ValueError, IndexError)):
            ssh_agent._start_tick("4242 (x) S 1\n")   # a truncated stat is unreadable, never another field

    def test_an_absent_unit_is_said_and_no_agent_is_asked(self) -> None:
        fake = Fake(show=show_text(LoadState="not-found", ActiveState="inactive", SubState="dead", MainPID="0", FragmentPath="", DropInPaths="", ExecMainStartTimestamp="", LimitCORE=""))
        s = self.section(fake)
        self.assertEqual((s["status"], s["unit"]["load"], s["unit"]["active"], s["agent"], s["keys"]), ("ok", "not-found", "inactive", None, {"status": "absent"}))
        self.assertEqual(s["unit"]["drop_ins"], [])
        # ssh-add would start a socket-activated agent: it is not run while the unit is not active.
        self.assertEqual(fake.ran("ssh-add"), [])

    def test_a_loaded_inactive_unit_asks_no_agent_either(self) -> None:
        fake = Fake(show=show_text(ActiveState="inactive", SubState="dead", MainPID="0"))
        self.assertEqual(self.section(fake)["keys"], {"status": "absent"})
        self.assertEqual(fake.ran("ssh-add"), [])
        self.assertEqual(len(self.section(Fake())["keys"]["loaded"]), 1)   # positive control: an active unit is asked

    def test_no_keys_is_none_and_a_failed_ask_is_unknown_without_echoing_the_socket(self) -> None:
        self.assertEqual(self.section(Fake(add=(1, "The agent has no identities.\n", "")))["keys"], {"status": "none"})
        k = self.section(Fake(add=(2, "", "Error connecting to agent: /run/user/1020/ssh-agent.socket\n")))["keys"]
        self.assertEqual(k["status"], "unknown")
        self.assertNotIn("/run/user", json.dumps(k))

    def test_a_line_not_in_the_list_form_is_unknown_and_not_echoed(self) -> None:
        k = self.section(Fake(add=(0, f"256 {FP} ok (ED25519)\n{CANARY}\n", "")))["keys"]
        self.assertEqual(k["status"], "unknown")
        self.assertNotIn(CANARY, json.dumps(k))

    def test_a_comment_with_spaces_and_parentheses_keeps_its_type(self) -> None:
        k = self.section(Fake(add=(0, f"4096 {FP} work key (2026) laptop (RSA)\n256 {FP} b (ED25519-SK)\n", "")))["keys"]
        self.assertEqual([(e["comment"], e["type"]) for e in k["loaded"]], [("work key (2026) laptop", "RSA"), ("b", "ED25519-SK")])

    def test_systemctl_that_cannot_answer_makes_the_whole_section_unknown(self) -> None:
        for fake in (Fake(show_rc=1, show_err="Failed to connect to bus\n"), Fake(show="Foo=bar\n")):
            s = self.section(fake)
            self.assertEqual(s["status"], "unknown", fake.show_err)
            self.assertNotIn("agent", s)

        def timeout(argv, *, env, timeout=5):
            raise subprocess.TimeoutExpired(argv, 5)
        self.assertEqual(ssh_agent.section(self.tmp, run=timeout, proc=self.proc)["status"], "unknown")

        def missing(argv, *, env, timeout=5):
            raise FileNotFoundError(2, "No such file or directory")
        self.assertEqual(ssh_agent.section(self.tmp, run=missing, proc=self.proc)["status"], "unknown")

    def test_a_process_that_vanished_leaves_fields_null_and_named(self) -> None:
        fake = Fake(show=show_text(MainPID="999"))
        s = ssh_agent.section(self.tmp, run=fake, proc=self.proc, runtime_dir="/run/user/1020")
        a = s["agent"]
        self.assertEqual({k: a[k] for k in ("start_tick", "cmdline", "cgroup", "core_limit", "environ_owner")}, dict.fromkeys(("start_tick", "cmdline", "cgroup", "core_limit", "environ_owner")))
        self.assertEqual(sorted(a["unreadable"]), ["cgroup", "cmdline", "core_limit", "environ_owner", "start_tick"])
        self.assertEqual(a["started"], "Wed 2026-12-16 10:00:00 UTC")   # what systemd said stays
        # F2 (review of #905 round 1): connecting would start a new agent on a socket-activated unit and report its keys under this pid.
        self.assertEqual(s["keys"]["status"], "unknown")
        self.assertEqual(fake.ran("ssh-add"), [])

    def test_no_secret_reaches_the_output(self) -> None:
        # The environ holds CANARY_VAR and a drop-in file holds an Environment=: only the owner and the path come out.
        with open(os.path.join(self.tmp, "core.conf"), "w", encoding="utf-8") as fh:
            fh.write(f"[Service]\nEnvironment=CANARY_VAR={CANARY}\n")
        s = self.section(Fake(show=show_text(DropInPaths=os.path.join(self.tmp, "core.conf"))))
        self.assertIn("core.conf", json.dumps(s))   # positive control: the path is there
        self.assertNotIn(CANARY, json.dumps(s))
        self.assertNotIn("/run/user/1020/ssh-agent.socket", json.dumps(s))

    def test_the_socket_path_is_not_in_the_reply_whichever_way_the_command_line_names_it(self) -> None:
        sock = "/run/user/1020/agent-x.sock"
        for argv in (b"/usr/bin/ssh-agent\0-D\0-a\0" + sock.encode() + b"\0", b"/usr/bin/ssh-agent\0-D\0-a" + sock.encode() + b"\0",
                     b"/usr/bin/ssh-agent\0--x=" + sock.encode() + b"\0-a\0" + sock.encode() + b"\0"):
            self.write_proc(4242, cmdline=argv)
            fake = Fake()
            s = self.section(fake)
            self.assertEqual(fake.ran("ssh-add")[0][1]["SSH_AUTH_SOCK"], sock, argv)   # positive control: the real path was used
            self.assertNotIn(sock, json.dumps(s), argv)
            self.assertIn("<socket>", json.dumps(s))

    def test_a_relative_joined_socket_argument_is_redacted_too(self) -> None:
        self.write_proc(4242, cmdline=b"/usr/bin/ssh-agent\0-arel.sock\0")
        s = self.section(Fake())
        self.assertEqual(s["agent"]["cmdline"], ["/usr/bin/ssh-agent", "-a<socket>"])

    def test_an_agent_replaced_while_ssh_add_ran_is_unknown(self) -> None:
        fake = Fake()
        real = fake.__call__

        def swap(argv, *, env, timeout=5):
            r = real(argv, env=env, timeout=timeout)
            if argv[0] == "ssh-add":
                with open(os.path.join(self.proc, "4242", "stat"), "w", encoding="utf-8") as fh:
                    fh.write(STAT.replace("987654321", "987654999"))
            return r
        s = ssh_agent.section(self.tmp, run=swap, proc=self.proc, runtime_dir="/r")
        self.assertEqual(s["keys"]["status"], "unknown")
        self.assertIn("start tick changed", s["keys"]["reason"])

    def test_oversized_lists_are_capped_and_counted(self) -> None:
        many = b"/usr/bin/ssh-agent\0" + b"x\0" * 500
        self.write_proc(4242, cmdline=many)
        with open(os.path.join(self.proc, "4242", "cgroup"), "w", encoding="utf-8") as fh:
            fh.write("0::/a\n" * 100)
        drops = " ".join(f"/d/{'p' * 400}{i}.conf" for i in range(100))
        s = self.section(Fake(show=show_text(DropInPaths=drops)))
        self.assertEqual((len(s["agent"]["cmdline"]), len(s["agent"]["cgroup"]), len(s["unit"]["drop_ins"])),
                         (ssh_agent.MAX_ARGS, ssh_agent.MAX_CGROUP, ssh_agent.MAX_DROP_INS))
        self.assertEqual(s["agent"]["truncated"], {"cgroup": 84, "cmdline": 437})
        self.assertEqual(s["unit"]["truncated"], {"drop_ins": 36})
        self.assertTrue(all(len(p) <= ssh_agent.MAX_TEXT + 1 for p in s["unit"]["drop_ins"]))

    def test_getopt_clusters_naming_the_socket_are_redacted_and_used(self) -> None:
        sock = "/run/user/1020/agent-x.sock"
        for argv in (b"/usr/bin/ssh-agent\0-Da\0" + sock.encode() + b"\0", b"/usr/bin/ssh-agent\0-Da" + sock.encode() + b"\0",
                     b"/usr/bin/ssh-agent\x00-t\x00300\x00-a\x00" + sock.encode() + b"\0"):
            self.write_proc(4242, cmdline=argv)
            fake = Fake()
            s = self.section(fake)
            self.assertEqual(fake.ran("ssh-add")[0][1]["SSH_AUTH_SOCK"], sock, argv)
            self.assertNotIn(sock, json.dumps(s), argv)
        self.write_proc(4242, cmdline=b"/usr/bin/ssh-agent\0-D\0--\0-a\0/not/a/socket\0")   # after `--` nothing is an option
        self.assertIn("/not/a/socket", json.dumps(self.section(Fake())))

    def test_an_argument_holding_the_socket_path_is_clipped_after_the_replacement(self) -> None:
        self.write_proc(4242, cmdline=b"/usr/bin/ssh-agent\x00-D\x00-a\x00/run/user/1020/agent-x.sock\x00--\x00--x=/run/user/1020/agent-x.sock" + b"y" * 40000 + b"\0")
        s = self.section(Fake())
        self.assertTrue(all(len(a) <= ssh_agent.MAX_TEXT + 1 for a in s["agent"]["cmdline"]))
        self.assertNotIn("agent-x.sock", json.dumps(s))

    def test_the_reply_as_posted_fits_whatever_control_characters_the_account_sends(self) -> None:
        # Each control character is 7 bytes once the reply is a JSON string inside a JSON message (review of #905, round 2).
        self.write_proc(4242, cmdline=b"/usr/bin/ssh-agent\0" + (b"\x01" * 300 + b"\0") * 80)
        s = self.section(Fake())
        self.assertLessEqual(len(json.dumps(json.dumps(s))), ssh_agent.MAX_POSTED_BYTES)
        self.assertGreater(s["agent"]["truncated"]["cmdline"], 16)   # said, with the element caps' own drop counted in
        self.assertGreater(len(s["agent"]["cmdline"]), 0)   # positive control: some of it is kept

    def test_the_last_a_option_wins_as_in_getopt(self) -> None:
        self.write_proc(4242, cmdline=b"/usr/bin/ssh-agent\x00-a\x00/run/first.sock\x00-a\x00/run/last.sock\x00")
        fake = Fake()
        s = self.section(fake)
        self.assertEqual(fake.ran("ssh-add")[0][1]["SSH_AUTH_SOCK"], "/run/last.sock")
        self.assertNotIn(".sock", json.dumps(s))

    def test_an_inactive_unit_with_hostile_drop_in_names_is_fitted_too(self) -> None:
        names = " ".join(f"/d/{chr(1) * 245}{i:02d}" for i in range(64))
        s = self.section(Fake(show=show_text(ActiveState="inactive", MainPID="0", DropInPaths=names)))
        self.assertLessEqual(len(json.dumps(json.dumps(s))), ssh_agent.MAX_POSTED_BYTES)
        self.assertIn("drop_ins", s["unit"]["truncated"])

    def test_the_table_says_how_many_cgroup_and_key_rows_were_dropped(self) -> None:
        with open(os.path.join(self.proc, "4242", "cgroup"), "w", encoding="utf-8") as fh:
            fh.write("0::/a\n" * 30)
        keys = "".join(f"256 {FP} k{i} (ED25519)\n" for i in range(ssh_agent.MAX_KEYS + 5))
        s = self.section(Fake(add=(0, keys, "")))
        rs = ctl.rows([{"login": "a", "host": "h", "address": "h/a"}],
                      [{"kind": "reply", "from": "h/a", "op": "ssh-agent", "latency_ms": 1, "data": {"ssh-agent": s}}])
        table = ctl.table("ssh-agent", rs)
        self.assertIn("... 14 more cgroup not shown", table)
        self.assertIn("... 5 more loaded not shown", table)

    def test_the_table_says_how_many_rows_were_dropped(self) -> None:
        many = b"/usr/bin/ssh-agent\0" + b"x\0" * 200
        self.write_proc(4242, cmdline=many)
        s = self.section(Fake(show=show_text(DropInPaths=" ".join(f"/d/{i}.conf" for i in range(100)))))
        rs = ctl.rows([{"login": "a", "host": "h", "address": "h/a"}],
                      [{"kind": "reply", "from": "h/a", "op": "ssh-agent", "latency_ms": 1, "data": {"ssh-agent": s}}])
        table = ctl.table("ssh-agent", rs)
        self.assertIn("... 36 more drop-ins not shown", table)
        self.assertIn("... 137 more cmdline not shown", table)

    def test_a_systemd_that_prints_no_drop_in_property_is_unknown_not_no_drop_ins(self) -> None:
        text = "".join(f"{k}={v}\n" for k, v in SHOW.items() if k != "DropInPaths")
        s = self.section(Fake(show=text))
        self.assertEqual(s["status"], "unknown")
        self.assertIn("DropInPaths", s["reason"])

    def test_the_socket_is_the_one_the_command_line_names_else_the_socket_units(self) -> None:
        self.write_proc(4242, cmdline=b"/usr/bin/ssh-agent\0-D\0-a\0/run/user/1020/agent-x.sock\0")
        fake = Fake()
        self.section(fake)
        self.assertEqual(fake.ran("ssh-add")[0][1]["SSH_AUTH_SOCK"], "/run/user/1020/agent-x.sock")
        self.write_proc(4242)
        fake = Fake()
        self.section(fake)
        self.assertEqual(fake.ran("ssh-add")[0][1]["SSH_AUTH_SOCK"], "/run/user/1020/ssh-agent.socket")
        self.write_proc(4242, cmdline=b"/usr/bin/ssh-agent\0-a\0relative.sock\0")   # a relative -a is not followed
        fake = Fake()
        self.section(fake)
        self.assertEqual(fake.ran("ssh-add")[0][1]["SSH_AUTH_SOCK"], "/run/user/1020/ssh-agent.socket")

    def test_no_socket_to_ask_is_unknown(self) -> None:
        s = ssh_agent.section(self.tmp, run=Fake(), proc=self.proc, runtime_dir="")
        self.assertEqual(s["keys"]["status"], "unknown")


class RealSubprocess(Base):
    """run() as shipped, against two scripts on a scratch PATH: the argv, the closed environment, a bounded wait."""

    def bin(self, systemctl: str, ssh_add: str) -> str:
        d = os.path.join(self.tmp, "bin")
        os.makedirs(d, exist_ok=True)
        for name, body in (("systemctl", systemctl), ("ssh-add", ssh_add)):
            p = os.path.join(d, name)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("#!/bin/sh\n" + body)
            os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
        return d

    def test_argv_and_environment(self) -> None:
        log = os.path.join(self.tmp, "log")
        d = self.bin(f'echo "$@" >> {log}; printf "%s" \'{show_text()}\'',
                     f'echo "SOCK=$SSH_AUTH_SOCK LEAK=$LEAKED_FROM_SESSION LC=$LC_ALL" >> {log}; echo "256 {FP} c (ED25519)"')
        old = {k: os.environ.get(k) for k in ("PATH", "LEAKED_FROM_SESSION", "XDG_RUNTIME_DIR")}
        os.environ.update(PATH=d + ":/usr/bin:/bin", LEAKED_FROM_SESSION="1", XDG_RUNTIME_DIR="/run/user/1020")
        try:
            s = ssh_agent.section(self.tmp, proc=self.proc)
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self.assertEqual(s["keys"]["status"], "ok")
        with open(log, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("--user show ssh-agent.service --property=LoadState", text)
        self.assertIn("SOCK=/run/user/1020/ssh-agent.socket LEAK= LC=C", text)   # the session's variable is not inherited

    def test_a_hung_ssh_add_is_ended_at_the_bound(self) -> None:
        d = self.bin(f"printf '%s' '{show_text()}'", "sleep 30")
        old, bound = os.environ["PATH"], ssh_agent.CALL_TIMEOUT_S
        os.environ["PATH"] = d + ":/usr/bin:/bin"
        ssh_agent.CALL_TIMEOUT_S = 1
        try:
            s = ssh_agent.section(self.tmp, run=lambda argv, *, env, timeout=1: ssh_agent._run(argv, env=env, timeout=1), proc=self.proc, runtime_dir="/run/user/1020")
        finally:
            os.environ["PATH"], ssh_agent.CALL_TIMEOUT_S = old, bound
        self.assertEqual(s["keys"]["status"], "unknown")
        self.assertIn("no answer", s["keys"]["reason"])


class Wiring(unittest.TestCase):
    def test_the_op_is_known_operator_only_and_not_an_action(self) -> None:
        self.assertIn("ssh-agent", ops.OPS)
        self.assertNotIn("ssh-agent", ops.PUBLIC_OPS)
        self.assertNotIn("ssh-agent", agentd.ACTION_OPS)
        self.assertTrue(agentd.beside_loop("ssh-agent", False))

    def test_the_daemon_answers_it_under_its_own_key(self) -> None:
        fake = Fake()
        with tempfile.TemporaryDirectory(prefix="sa") as tmp:
            answered = agentd.answer({"id": "i", "op": "ssh-agent", "from": OPERATOR},
                                     {"me": ME, "home": tmp, "root": HERE, "started": "2026-12-16T00:00:00Z",
                                      "ssh_agent_opts": {"run": fake, "proc": "/nonexistent-proc", "runtime_dir": "/r"}})
        self.assertEqual(list(answered["data"]), ["ssh-agent", "agentd"])
        self.assertEqual(answered["data"]["ssh-agent"]["unit"]["active"], "active")

    def test_a_non_operator_placed_account_gets_no_answer(self) -> None:
        body = {"v": 1, "kind": "request", "id": agentd.new_id(), "from": "develop-qzapp/peer", "to": "*", "op": "ssh-agent", "ts": agentd.js.iso_now(), "ttl_s": 30}
        r = agentd.accept({"content": json.dumps(body)}, me=ME, operators={OPERATOR}, accounts={"develop-qzapp/peer", "develop-qzapp/me"}, ttl_s=30, seen=agentd.Seen())
        self.assertFalse(r["ok"])
        self.assertIn("is not an operator", r["why"])
        body["from"], body["id"] = OPERATOR, agentd.new_id()
        self.assertTrue(agentd.accept({"content": json.dumps(body)}, me=ME, operators={OPERATOR}, accounts=set(), ttl_s=30, seen=agentd.Seen())["ok"])

    def test_fabric_ctl_asks_it_of_any_login_and_prints_a_table_and_json_row(self) -> None:
        a = ctl.parse_args(["db-admin", "ssh-agent"])
        self.assertEqual(a["op"], "ssh-agent")
        self.assertEqual(ctl.parse_args(["all", "ssh-agent", "--json"])["op"], "ssh-agent")
        with tempfile.TemporaryDirectory(prefix="sa") as tmp:
            base = Base()
            base.tmp, base.proc = tmp, os.path.join(tmp, "proc")
            base.write_proc(4242)
            section = ssh_agent.section(tmp, run=Fake(add=(0, f"256 {FP} evil\x1b[2Jcomment (ED25519)\n", "")), proc=base.proc, runtime_dir="/r")
        rs = ctl.rows([{"login": "a", "host": "h", "address": "h/a"}],
                      [{"kind": "reply", "from": "h/a", "op": "ssh-agent", "latency_ms": 1, "data": {"ssh-agent": section}}])
        self.assertEqual(rs[0]["sshAgent"], section)
        table = ctl.table("ssh-agent", rs)
        self.assertNotIn("\x1b", table)
        for want in ("ssh-agent.service active (running)", "pid 4242", "tick 987654321", "cmdline   /usr/bin/ssh-agent -D", "soft 0 hard unlimited",
                     "LimitCORE 0", "core.conf", f"key       256 {FP} evil\\x1b[2Jcomment (ED25519)"):
            self.assertIn(want, table)
        self.assertNotIn(CANARY, table)

    def test_the_table_says_an_absent_unit_and_an_unanswered_account(self) -> None:
        absent = ssh_agent.section("/nonexistent", run=Fake(show=show_text(LoadState="not-found", ActiveState="inactive", MainPID="0")))
        rs = ctl.rows([{"login": "a", "host": "h", "address": "h/a"}, {"login": "b", "host": "h", "address": "h/b"}],
                      [{"kind": "reply", "from": "h/a", "op": "ssh-agent", "latency_ms": 1, "data": {"ssh-agent": absent}}])
        lines = ctl.table("ssh-agent", rs).splitlines()
        self.assertIn("ssh-agent.service not-found", lines[0])
        self.assertTrue(any(ln.strip() == "keys      absent" for ln in lines))
        self.assertTrue(lines[-1].endswith("no answer"))


if __name__ == "__main__":
    unittest.main()
