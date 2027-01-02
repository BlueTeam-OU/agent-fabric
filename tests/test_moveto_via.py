#!/usr/bin/env python3
"""moveto --via ssh|sudo (ADR-048; job j78) and `fabric-host ssh-pin`, which says which is the default.

moveto's ssh path enters an account through its pinned sshd, whose forced command (enter-ssh) runs `enter`
in the workspace. What is pinned here: the exact ssh argv for each of the five words, the `--` OpenSSH
needs before a word that begins with `-`, the generated known_hosts, the default following the registry
(and degrading to sudo only where there is no registry to ask or an older fabric-host that cannot say),
the refusals (no key, a named clone, no pin for --via ssh), and that --via sudo never touches ssh.
A fake ssh records its argv; a fake getent and sudo place a role account `acct`. Plain script."""
from __future__ import annotations

import os
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from instance_fixtures import own_instance_tree  # noqa: E402

own_instance_tree()
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "runtime", "provisioning", "moveto"))
import fabric_host  # noqa: E402
import moveto  # noqa: E402

SHIM = os.path.join(HERE, "runtime", "provisioning", "moveto", "moveto")
ME = subprocess.run(["id", "-un"], capture_output=True, text=True, check=True, timeout=10).stdout.strip()


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    print("the ssh argv, exactly")
    pin = ("127.0.0.1", 22)
    for mode, word in (("--wait", "--wait"), ("--watch", "--watch"), ("--resume", "--resume"), ("--attach", "attach"), ("", "shell")):
        want = ["ssh", "-i", "/k", "-o", "IdentitiesOnly=yes", "-o", "UserKnownHostsFile=/kh", "-o", "StrictHostKeyChecking=yes",
                "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3", "-t", "acct@127.0.0.1", "--", word]
        check(f"mode {mode or '(none)'} → ... acct@127.0.0.1 -- {word}", moveto.ssh_argv("acct", mode, pin, "/kh", "/k") == want,
              moveto.ssh_argv("acct", mode, pin, "/kh", "/k"))
    check("a port other than 22 adds -p before -t", moveto.ssh_argv("acct", "", ("10.0.0.5", 2222), "/kh", "/k")[-7:-4] == ["ServerAliveCountMax=3", "-p", "2222"])

    print("fabric-host ssh-pin: sshd, never ssh")
    keys = ["ssh-ed25519 AAAA"]
    reg = {"hosts": {"h1": {"ssh": None, "sshd": {"address": "127.0.0.1", "port": 22, "host_keys": keys}},
                     "h2": {"ssh": "op@far", "sshd": None}, "h3": {"ssh": "op@far3"},
                     "h4": {"sshd": {"address": "a", "port": 22, "host_keys": []}},
                     "h5": {"sshd": {"address": "a", "port": True, "host_keys": keys}},
                     "h6": {"sshd": {"address": "", "port": 22, "host_keys": keys}},
                     "h7": {"sshd": {"address": "10.0.0.7", "port": 2222, "host_keys": keys}}},
           "placement": {"a": "h1", "b": "h2", "c": "h3", "d": "h4", "e": "h5", "f": "h6", "g": "h7", "z": "gone"}}
    pins = {k: fabric_host.ssh_pin(reg, k) for k in "abcdefgz"}
    check("a pinned sshd: `ssh <address> <port>`", pins["a"] == "ssh 127.0.0.1 22" and pins["g"] == "ssh 10.0.0.7 2222", pins)
    check("a null sshd, no sshd (the host's `ssh` destination is no pin), no keys, a bool port, an empty address: sudo",
          [pins[k] for k in "bcdef"] == ["sudo"] * 5, pins)
    check("a login placed on an unknown host, or nowhere: sudo", pins["z"] == "sudo" and fabric_host.ssh_pin(reg, "nobody") == "sudo")
    print("fabric-host placement: local, remote <host>, none")
    got = [fabric_host.placement_of(reg, k, "h1") for k in "abz"] + [fabric_host.placement_of(reg, "nobody", "h1"),
                                                                 fabric_host.placement_of({"placement": {"x": 3}}, "x", "h1")]
    check("placed here, on another host, on an unlisted host (still not here), nowhere, a non-name",
          got == ["local", "remote h2", "remote gone", "none", "none"], got)

    print("moveto, with a fake ssh, fabric-host, fabric-ssh-hosts, getent and sudo")
    with tempfile.TemporaryDirectory() as tmp:
        bin_, home = os.path.join(tmp, "bin"), os.path.join(tmp, "home")
        os.makedirs(bin_)
        os.makedirs(os.path.join(home, ".ssh"))
        open(os.path.join(home, ".ssh", "fabric_deck"), "w").close()
        log = os.path.join(tmp, "calls.log")
        acct_home = os.path.join(tmp, "acct-home")
        os.makedirs(os.path.join(acct_home, "projects", "agent-fabric"))

        def put(name: str, text: str) -> None:
            path = os.path.join(bin_, name)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            os.chmod(path, 0o755)
        put("ssh", f'#!/bin/sh\nprintf "ssh" >> "{log}"; for a in "$@"; do printf "\\t%s" "$a" >> "{log}"; done; echo >> "{log}"\nexit 0\n')
        put("sudo", f'#!/bin/sh\nprintf "sudo\\t%s\\n" "$*" >> "{log}"\nexit 0\n')
        put("getent", f'#!/bin/sh\n[ "$1" = passwd ] && [ "$2" = acct ] && {{ echo "acct:x:2000:2000::{acct_home}:/bin/bash"; exit 0; }}\n[ "$1" = passwd ] && [ "$2" = {ME} ] && {{ echo "{ME}:x:1000:1000::{home}:/bin/bash"; exit 0; }}\nexit 2\n')
        put("fabric-ssh-hosts", '#!/bin/sh\necho "# generated"\necho "127.0.0.1 ssh-ed25519 AAAAfixture"\n')

        def fabric_host_says(answer: str, rc: int = 0, err: str = "") -> None:
            put("fabric-host", f'#!/bin/sh\nprintf "fabric-host\\t%s\\n" "$*" >> "{log}"\n[ -n "{err}" ] && echo "{err}" >&2\necho "{answer}"\nexit {rc}\n')

        env = {"PATH": f"{bin_}:/usr/bin:/bin", "HOME": home, "XDG_STATE_HOME": os.path.join(tmp, "state"), "LANG": "C.UTF-8"}
        if os.environ.get("AGENT_FABRIC_PYTHON"):
            env["AGENT_FABRIC_PYTHON"] = os.environ["AGENT_FABRIC_PYTHON"]

        def mv(*args: str, drop: tuple[str, ...] = ()) -> tuple[int, str, list[list[str]]]:
            open(log, "w").close()
            e = {k: v for k, v in env.items() if k not in drop}
            r = subprocess.run([SHIM, *args], env=e, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
            calls = [ln.split("\t") for ln in open(log, encoding="utf-8").read().splitlines()]
            return r.returncode, r.stdout + r.stderr, calls

        kh = os.path.join(tmp, "state", "fabric-deck", "known_hosts")
        key = os.path.join(home, ".ssh", "fabric_deck")

        def ssh_calls(calls: list[list[str]]) -> list[list[str]]:
            return [c[1:] for c in calls if c[0] == "ssh"]

        fabric_host_says("ssh 127.0.0.1 22")
        for word, flag in (("--wait", ["--wait"]), ("--watch", ["--watch"]), ("--resume", ["--resume"]), ("attach", ["--attach"]), ("shell", [])):
            rc, out, calls = mv("acct", "--via", "ssh", *flag)
            want = ["-i", key, "-o", "IdentitiesOnly=yes", "-o", f"UserKnownHostsFile={kh}", "-o", "StrictHostKeyChecking=yes", "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3", "-t",
                    "acct@127.0.0.1", "--", word]
            check(f"--via ssh {' '.join(flag) or '(no mode)'}: exactly that argv, once, and no sudo", rc == 0 and ssh_calls(calls) == [want]
                  and not any(c[0] == "sudo" for c in calls), (rc, calls, out))
        check("the known_hosts is what fabric-ssh-hosts printed, private to the account",
              open(kh, encoding="utf-8").read() == "# generated\n127.0.0.1 ssh-ed25519 AAAAfixture\n"
              and stat.S_IMODE(os.stat(kh).st_mode) == 0o600 and stat.S_IMODE(os.stat(os.path.dirname(kh)).st_mode) == 0o700,
              oct(os.stat(kh).st_mode))
        rc, out, calls = mv("acct", "--via=ssh")
        check("--via=ssh spells the same", rc == 0 and len(ssh_calls(calls)) == 1 and ssh_calls(calls)[0][-2:] == ["--", "shell"], (rc, calls))
        rc, out, calls = mv("acct", "--wait")
        check("no --via and a pinned sshd: ssh is the default", rc == 0 and len(ssh_calls(calls)) == 1 and ssh_calls(calls)[0][-1] == "--wait", (rc, calls, out))
        rc, out, calls = mv("acct", "--via", "sudo", "--wait")
        check("--via sudo with a pin: sudo, and ssh is never run", rc == 0 and not ssh_calls(calls) and any(c[0] == "sudo" and "-u acct" in c[1] for c in calls), (rc, calls))
        rc, out, calls = mv("acct", "--print", "--wait")
        check("--print over ssh: the workspace, the account's title, the mode, `via: ssh`, and nothing spawned",
              rc == 0 and out == f"{acct_home}/projects\ntitle: acct\nthen: Enter to activate, then fabric-resume\nvia: ssh\n" and not ssh_calls(calls), (rc, out))

        print("moveto --attach: the fifth word over ssh, the same attach by sudo, and its refusals")
        rc, out, calls = mv("acct", "--attach")
        check("no --via and a pinned sshd: the remote argv is the one word `attach` (the deck recognises its pane by it)",
              rc == 0 and len(ssh_calls(calls)) == 1 and ssh_calls(calls)[0][-3:] == ["acct@127.0.0.1", "--", "attach"], (rc, calls, out))
        rc, out, calls = mv("acct", "--via", "sudo", "--attach")
        sudo = [c for c in calls if c[0] == "sudo"]
        check("--via sudo --attach: enter, as the account, with the mode --attach last; ssh never run",
              rc == 0 and not ssh_calls(calls) and sudo[-1][1] == f"-n -u acct -H /usr/local/share/moveto/enter {acct_home}/projects acct --attach", (rc, calls, out))
        rc, out, calls = mv("acct", "--attach", "--print")
        check("--attach --print over ssh says what it would do and spawns nothing",
              rc == 0 and out == f"{acct_home}/projects\ntitle: acct\nthen: attach to the harness pane of the account's own FleetDeck server\nvia: ssh\n" and not ssh_calls(calls), (rc, out))
        for argv, want in ((["acct", "--attach", "--wait"], "moveto: one of --wait, --resume, --watch, --attach at a time"),
                           (["acct", "--wait", "--attach"], "moveto: one of --wait, --resume, --watch, --attach at a time"),
                           (["acct", "--attach", "--watch"], "one of --wait, --resume, --watch, --attach at a time"),
                           (["acct", "--wait", "--resume"], "moveto: one of --wait, --resume, --watch at a time"),
                           (["acct", "--attach", "agent-fabric"], "has no directory"), (["acct", "agent-fabric", "--attach", "--via", "ssh"], "has no directory")):
            rc, out, calls = mv(*argv)
            check(f"{' '.join(argv)}: refused ({want!r}), nothing run", rc == 1 and want in out and not ssh_calls(calls) and not any(c[0] == "sudo" for c in calls), (rc, out, calls))
        rc, out, calls = mv("acct", "--attach", "--attach")
        check("--attach twice is the same mode, as --wait twice is", rc == 0 and len(ssh_calls(calls)) == 1, (rc, out, calls))

        print("moveto: refusals and the default's other answers")
        rc, out, calls = mv("acct", "--via", "ssh", "agent-fabric")
        check("--via ssh with a named clone: refused, nothing run", rc == 1 and "workspace only" in out and not ssh_calls(calls), (rc, out))
        rc, out, calls = mv("acct", "agent-fabric", "--print")
        check("a named clone with no --via goes by sudo even where ssh is pinned (enter-ssh enters the workspace only)",
              rc == 0 and out.startswith(f"{acct_home}/projects/agent-fabric\n") and "via: ssh" not in out and not ssh_calls(calls)
              and not any(c[0] == "fabric-host" for c in calls), (rc, out, calls))
        rc, out, calls = mv(ME, "--via", "ssh", "--print")
        check("--via ssh for the account's own login is refused, not ignored", rc == 1 and "enters another account" in out and not ssh_calls(calls), (rc, out))
        os.rename(key, key + ".away")
        rc, out, calls = mv("acct", "--via", "ssh")
        check("no operator key: one line naming it and --via sudo, nothing run", rc == 1 and "fabric_deck" in out and "--via sudo" in out and not ssh_calls(calls), (rc, out))
        rc, out, calls = mv("acct", "--via", "ssh", "--print")
        check("...but --print is a resolver and needs no key", rc == 0 and "via: ssh" in out, (rc, out))
        os.rename(key + ".away", key)
        for argv, want in ((["acct", "--via", "bogus"], "--via takes ssh or sudo"), (["acct", "--via"], "--via takes ssh or sudo"),
                           (["acct", "--via", "ssh", "--via", "sudo"], "one of --via ssh, --via sudo")):
            rc, out, calls = mv(*argv)
            check(f"{' '.join(argv)}: refused, {want!r}", rc == 1 and want in out and not ssh_calls(calls), (rc, out))
        fabric_host_says("sudo")
        rc, out, calls = mv("acct", "--wait")
        check("the registry says sudo: the default is sudo", rc == 0 and not ssh_calls(calls) and any(c[0] == "sudo" for c in calls), (rc, calls))
        rc, out, calls = mv("acct", "--via", "ssh")
        check("--via ssh where the registry has no pin: refused, naming sshd and --via sudo", rc == 1 and "no pinned sshd" in out and "--via sudo" in out and not ssh_calls(calls), (rc, out))
        fabric_host_says("", rc=1, err="fabric-host: the hosts registry is unreadable")
        rc, out, calls = mv("acct", "--wait")
        check("a registry that cannot be read is refused, not read as `no pin`; the way out named is sudo, which works",
              rc == 1 and "cannot read the registry's ssh pin" in out and "--via sudo" in out and "--via ssh" not in out
              and not ssh_calls(calls) and not any(c[0] == "sudo" for c in calls), (rc, out, calls))
        fabric_host_says("", rc=2, err="fabric-host: unknown subcommand ssh-pin")
        rc, out, calls = mv("acct", "--wait")
        check("an older fabric-host (usage status 2): sudo, said", rc == 0 and "no ssh-pin" in out and any(c[0] == "sudo" for c in calls) and not ssh_calls(calls), (rc, out, calls))
        rc, out, calls = mv("acct", "--via", "ssh")
        check("...and with --via ssh it is refused saying so, not told it will go through sudo",
              rc == 1 and "has no ssh-pin" in out and "entering through sudo" not in out and not ssh_calls(calls) and not any(c[0] == "sudo" for c in calls), (rc, out, calls))
        os.remove(os.path.join(bin_, "fabric-host"))
        rc, out, calls = mv("acct", "--wait")
        check("no fabric-host on the PATH (nothing to ask): sudo, as before", rc == 0 and any(c[0] == "sudo" for c in calls) and not ssh_calls(calls), (rc, out, calls))
        fabric_host_says("ssh 127.0.0.1 22")
        os.remove(os.path.join(bin_, "fabric-ssh-hosts"))
        rc, out, calls = mv("acct", "--via", "ssh")
        check("no fabric-ssh-hosts: refused naming --via sudo, ssh never run", rc == 1 and "known-hosts" in out and not ssh_calls(calls), (rc, out))
        put("fabric-ssh-hosts", '#!/bin/sh\nexit 1\n')
        rc, out, calls = mv("acct", "--via", "ssh")
        check("a fabric-ssh-hosts that fails: refused, ssh never run", rc == 1 and "no known_hosts" in out and not ssh_calls(calls), (rc, out))
        put("fabric-host", '#!/bin/sh\necho "ssh 127.0.0.1 22"\n')
        put("fabric-ssh-hosts", '#!/bin/sh\necho "127.0.0.1 ssh-ed25519 AAAAfixture"\n')
        rc, out, calls = mv("acct", "--via", "ssh")
        check("positive control: the same set-up with both tools answering runs ssh", rc == 0 and len(ssh_calls(calls)) == 1, (rc, out, calls))

        print("moveto: a login placed on another host has no passwd entry here and is entered by ssh only (j195)")

        def registry_says(placement: str, pin: str = "ssh 10.0.0.9 22", prc: int = 0, perr: str = "") -> None:
            put("fabric-host", f'#!/bin/sh\nprintf "fabric-host\\t%s\\n" "$*" >> "{log}"\n'
                f'case "$1" in placement) [ -n "{perr}" ] && echo "{perr}" >&2; echo "{placement}"; exit {prc};; '
                f'ssh-pin) echo "{pin}"; exit 0;; esac\nexit 2\n')
        registry_says("remote fabric-h2")
        rc, out, calls = mv("far", "--print")
        check("a remote placed login: --print says `via: ssh`, the workspace as ~/projects, and spawns nothing",
              rc == 0 and out == "~/projects\ntitle: far\nvia: ssh\n" and not ssh_calls(calls)
              and not any(c[0] == "sudo" for c in calls), (rc, out, calls))
        rc, out, calls = mv("far", "--wait")
        check("...and is entered through ssh_pin's address, never sudo",
              rc == 0 and len(ssh_calls(calls)) == 1 and ssh_calls(calls)[0][-3:] == ["far@10.0.0.9", "--", "--wait"]
              and not any(c[0] == "sudo" for c in calls), (rc, out, calls))
        rc, out, calls = mv("far", "--via", "ssh", "--print")
        check("--via ssh says the same", rc == 0 and out.endswith("via: ssh\n"), (rc, out))
        rc, out, calls = mv("far", "--via", "sudo", "--print")
        check("--via sudo for it: one line, another host, nothing run",
              rc == 1 and out == "moveto: far is placed on fabric-h2, another host: it is entered by ssh only (--via sudo is this host's)\n"
              and not ssh_calls(calls) and not any(c[0] == "sudo" for c in calls), (rc, out, calls))
        for argv in (["far", "agent-fabric", "--print"], ["far", "agent-fabric", "--via", "ssh"]):
            rc, out, calls = mv(*argv)
            check(f"{' '.join(argv)}: a named clone is refused in one line, nothing run",
                  rc == 1 and out.count("\n") == 1 and "placed on fabric-h2, another host" in out and "workspace only" in out and not ssh_calls(calls)
                  and not any(c[0] == "sudo" for c in calls), (rc, out, calls))
        registry_says("remote fabric-h2")
        rc, out, calls = mv("-oProxyCommand=touch /nonexistent/x; exit 1; ", "--wait")
        check("a name the login pattern refuses is no account even where the registry places it: never reaches ssh's option parser",
              rc == 1 and "no such account" in out and not ssh_calls(calls) and not any(c[0] == "sudo" for c in calls), (rc, out, calls))
        os.rename(key, key + ".away")
        rc, out, calls = mv("far", "--wait")
        check("no operator key for a remote login: refused, and sudo is not offered as the way out (it is refused for it)",
              rc == 1 and "no operator key" in out and "--via sudo" not in out and not ssh_calls(calls), (rc, out))
        os.rename(key + ".away", key)
        put("fabric-host", f'#!/bin/sh\nprintf "fabric-host\\t%s\\n" "$*" >> "{log}"\n[ "$1" = placement ] && {{ echo "remote fabric-h2"; exit 0; }}\nexit 2\n')
        rc, out, calls = mv("far", "--print")
        check("remote and an fabric-host with no ssh-pin: one refusal, and no false `entering through sudo`",
              rc == 1 and out.count("\n") == 1 and "no ssh-pin" in out and "entering through sudo" not in out
              and not ssh_calls(calls) and not any(c[0] == "sudo" for c in calls), (rc, out, calls))
        put("fabric-host", '#!/bin/sh\n[ "$1" = placement ] && { echo "remote fabric-h2"; exit 0; }\necho "boom" >&2\nexit 1\n')
        rc, out, calls = mv("far", "--print")
        check("remote and an ssh-pin that fails: refused, sudo not offered", rc == 1 and "cannot read the registry's ssh pin" in out and "--via sudo" not in out, (rc, out))
        registry_says("remote fabric-h2", pin="sudo")
        rc, out, calls = mv("far", "--print")
        check("placed on a host with no pinned sshd: refused, never sudo", rc == 1 and "no pinned sshd" in out and not any(c[0] == "sudo" for c in calls), (rc, out))
        registry_says("remote fabric-h2", prc=1, perr="fabric-host: the hosts registry is unreadable")
        rc, out, calls = mv("far", "--print")
        check("a registry that cannot be read is said, not taken for `placed nowhere`",
              rc == 1 and "cannot read the registry's placement" in out and "unreadable" in out and not ssh_calls(calls), (rc, out))
        registry_says("none")
        rc, out, calls = mv("far", "--print")
        check("placed nowhere (and unknown to passwd): still no such account", rc == 1 and out == "moveto: no such account: far\n", (rc, out))
        registry_says("local")
        rc, out, calls = mv("far", "--print")
        check("placed here but with no passwd entry: still no such account", rc == 1 and out == "moveto: no such account: far\n", (rc, out))
        registry_says("remote fabric-h2", prc=2)
        rc, out, calls = mv("far", "--print")
        check("an older fabric-host (no placement, status 2): no such account, said to be unable to say",
              rc == 1 and out == "moveto: no such account: far (this fabric-host cannot say whether it is placed on another host)\n", (rc, out))
        registry_says("sudo")
        rc, out, calls = mv("far", "--print")
        check("words moveto does not know are the same, never `placed nowhere`", rc == 1 and "cannot say whether" in out and not ssh_calls(calls), (rc, out))
        os.remove(os.path.join(bin_, "fabric-host"))
        rc, out, calls = mv("far", "--print")
        check("no fabric-host to ask: no such account, as before", rc == 1 and out == "moveto: no such account: far\n", (rc, out))
        registry_says("remote fabric-h2")
        rc, out, calls = mv("acct", "--print")
        check("a local login: getent answers, the registry is never asked for placement and the output is today's",
              rc == 0 and out == f"{acct_home}/projects\ntitle: acct\nvia: ssh\n"
              and not any(c[0] == "fabric-host" and c[1].startswith("placement") for c in calls), (rc, out, calls))

    print(f"\ntest_moveto_via: {'OK' if not fails else f'FAILED — {fails} check(s)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
