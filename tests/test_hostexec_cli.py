#!/usr/bin/env python3
"""runtime/hostexec/hostexec: one command, two backends, the same result.
Ported from runtime/hostexec/test_hostexec.sh (ADR-040 Wave 6), case for
case.

A fixture registry with the local host and a remote one; a fake ssh that
records what it was asked and runs the remote line in a local shell (so the
SAME worker runs, as it would on the target); a fake sudo that drops
`-n -u X -H` and runs the rest. What is proved: the backend is the
registry's choice, the remote line quotes every word, stdin and the exit
status pass through both backends, --as reaches the worker, @fabric/
resolves on the target, a host absent from the registry is a refusal, and
fabric-host's check compares what the host reports with the id it was
reached as. Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import json
import os
import pwd
import re
import shutil
import socket
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import roots  # noqa: E402
HX = os.path.join(ROOT, "runtime", "hostexec", "hostexec")
FH = os.path.join(ROOT, "bin", "fabric-host")
ME = pwd.getpwuid(os.geteuid()).pw_name
# `hostname -s` itself, as the bash test and fabric-host's check read it.
LOCAL = subprocess.run(["hostname", "-s"], capture_output=True, text=True, check=True, timeout=30).stdout.strip()


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + detail.replace("\n", "\n      "))
        fails += not good

    with tempfile.TemporaryDirectory() as sandbox:
        bin_ = os.path.join(sandbox, "bin")
        os.makedirs(bin_)
        sshlog, sudolog, fault = (os.path.join(sandbox, n) for n in ("ssh.log", "sudo.log", "fault"))
        far_home = os.path.join(sandbox, "home", "zz-far-login")
        os.makedirs(far_home)
        registry = os.path.join(sandbox, "registry.json")
        with open(registry, "w", encoding="utf-8") as fh:
            json.dump({"version": 1,
                       "hosts": {LOCAL: {"platform": "fedora-qubes", "ssh": None, "operator": ME, "fabric": ROOT},
                                 "far-host": {"platform": "debian", "ssh": "op@far.example", "operator": "op",
                                              "fabric": ROOT}},
                       "placement": {ME: LOCAL, "zz-far-login": "far-host"}}, fh)

        def put(name: str, text: str) -> None:
            path = os.path.join(bin_, name)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            os.chmod(path, 0o755)

        # The fake ssh: `ssh -o IdentitiesOnly=yes -o BatchMode=yes [-t] <dest> -- <line>` → record,
        # then run <line> through a local shell, as the remote operator's
        # shell would.
        put("ssh", "#!/usr/bin/env bash\n"
                   f'printf \'%s\\n\' "$*" >> "{sshlog}"\n'
                   'args=("$@"); line="${args[-1]}"\n'
                   f'grep -qsxF down "{fault}" && {{ echo "ssh: connect to host far.example port 22: Connection refused" >&2; exit 255; }}\n'
                   'exec bash -c "$line"\n')
        put("sudo", "#!/usr/bin/env bash\n"
                    '[[ "$1" == -n ]] && shift; '
                    f'[[ "$1" == -u ]] && {{ echo "sudo-as $2" >> "{sudolog}"; shift 2; }}; [[ "$1" == -H ]] && shift\n'
                    'exec "$@"\n')
        put("getent", "#!/usr/bin/env bash\n"
                      f'[[ "$1" == passwd && "$2" == zz-far-login ]] && {{ echo "zz-far-login:x:1000:1000::{far_home}:/bin/bash"; exit 0; }}\n'
                      'exec /usr/bin/getent "$@"\n')
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("GITHUB_", "AGENT_FABRIC_", "CLAUDE_", "ANTHROPIC_")) and k != "GIT_DIR"}
        # The persist case below runs the real persist_host_settings.py (the fake sudo execs it): its journal step gets scratch
        # places and a recording systemctl, never this host's journald. The runtime dir the account-side stub reads is scratch too.
        runuser = os.path.join(sandbox, "runuser")
        env.update(AGENT_FABRIC_RUN_USER=runuser, AGENT_FABRIC_JOURNALD_D=os.path.join(sandbox, "journald.conf.d"),
                   AGENT_FABRIC_JOURNAL_DIR=os.path.join(sandbox, "journal"), AGENT_FABRIC_MACHINE_ID=os.path.join(sandbox, "machine-id"))
        put("systemctl", f'#!/usr/bin/env bash\necho "$*" >> "{os.path.join(sandbox, "systemctl.log")}"\nexit 1\n')
        env.update(PATH=f"{bin_}:/usr/bin:/bin", AGENT_FABRIC_HOSTS_REGISTRY=registry,
                   SUDO=os.path.join(bin_, "sudo"), SSH=os.path.join(bin_, "ssh"))

        def run(*argv: str, stdin: str | None = None, merge: bool = False) -> tuple[int, str]:
            r = subprocess.run(list(argv), env=env, input=stdin, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT if merge else None, text=True, timeout=60,
                               stdin=None if stdin is not None else subprocess.DEVNULL)
            return r.returncode, r.stdout

        def log(path: str) -> str:
            try:
                with open(path, encoding="utf-8") as fh:
                    return fh.read()
            except OSError:
                return ""

        def clear(path: str) -> None:
            open(path, "w").close()

        print("hostexec: the backend is the registry's choice")
        _, out = run(HX, "--resolve", LOCAL)
        check("the local host resolves to the local backend", "backend local" in out, out)
        _, out = run(HX, "--resolve", "far-host")
        check("another host resolves to ssh with its destination",
              "backend ssh, destination op@far.example" in out, out)
        rc, out = run(HX, "nowhere", "--", "true", merge=True)
        check("an unregistered host is a refusal naming the known ones",
              rc == 2 and "unknown host 'nowhere'" in out and "far-host" in out, f"rc={rc}\n{out}")

        print("hostexec: the same command, both backends")
        _, out = run(HX, LOCAL, "--", "sh", "-c", 'echo "local:$(id -un)"')
        check("local: runs as the operator", out.rstrip("\n") == f"local:{ME}", out)
        check("…and ssh was never called for the local host", not log(sshlog), log(sshlog))
        _, out = run(HX, "far-host", "--", "sh", "-c", 'echo "far:$(id -un)"')
        check("ssh: the worker ran on the far side (here, through the fake)", out.rstrip("\n") == f"far:{ME}", out)
        check("…as: ssh -o BatchMode=yes <destination> -- <fabric>/runtime/hostexec/worker",
              f"-o BatchMode=yes op@far.example -- {ROOT}/runtime/hostexec/worker" in log(sshlog), log(sshlog))
        check("…offering only the identities ssh is told of: -o IdentitiesOnly=yes before BatchMode (ADR-048 rule 1)",
              "-o IdentitiesOnly=yes -o BatchMode=yes op@far.example --" in log(sshlog), log(sshlog))
        clear(sshlog)
        _, out = run(HX, "far-host", "--", "printf", "%s|", "two words", "it's", 'a"b', "$HOME")
        check("every word reaches the far side whole (spaces, quotes, no expansion)",
              out == "two words|it's|a\"b|$HOME|", out)
        for h in (LOCAL, "far-host"):
            _, out = run(HX, h, "--", "cat", stdin="secret-on-stdin\n")
            check(f"{h}: stdin passes through", out.rstrip("\n") == "secret-on-stdin", out)
            rc, _ = run(HX, h, "--", "sh", "-c", "exit 7")
            check(f"{h}: the exit status is the command's", rc == 7, f"rc={rc}")
        check("…and never in argv", "secret-on-stdin" not in log(sshlog), log(sshlog))

        print("hostexec: --as, --cwd, @fabric/")
        _, out = run(HX, "far-host", "--as", "zz-far-login", "--", "sh", "-c", 'echo "$HOME|$PWD"')
        check("--as reaches the worker: sudo -u, HOME and cwd the account's",
              out.rstrip("\n") == f"{far_home}|{far_home}" and "sudo-as zz-far-login" in log(sudolog), out)
        # The account-side stub sees /run/user/<uid>, private to the account, through the test's own directory.
        show = 'echo "xdg=${XDG_RUNTIME_DIR-unset} dbus=${DBUS_SESSION_BUS_ADDRESS-unset}"'
        r = subprocess.run([HX, "far-host", "--as", "zz-far-login", "--", "sh", "-c", show], env=env, capture_output=True, text=True,
                           timeout=60, stdin=subprocess.DEVNULL)
        check("--as without the runtime dir: both unset on stdout, and the one line is on stderr",
              r.stdout == "xdg=unset dbus=unset\n" and r.returncode == 0 and "no linger" in r.stderr
              and f"{runuser}/{os.getuid()}" in r.stderr and "no linger" not in r.stdout, f"{r.stdout!r} {r.stderr!r}")
        rt = os.path.join(runuser, str(os.getuid()))
        os.makedirs(rt)
        rc, out = run(HX, "far-host", "--as", "zz-far-login", "--", "sh", "-c", show, merge=True)
        check("--as with the runtime dir: XDG_RUNTIME_DIR set, no bus socket so no DBUS address, nothing said",
              out == f"xdg={rt} dbus=unset\n", out)
        sock = socket.socket(socket.AF_UNIX)
        sock.bind(os.path.join(rt, "bus"))
        rc, out = run(HX, "far-host", "--as", "zz-far-login", "--", "sh", "-c", show, merge=True)
        sock.close()
        check("--as with its bus socket: DBUS_SESSION_BUS_ADDRESS names it",
              out == f"xdg={rt} dbus=unix:path={rt}/bus\n", out)
        _, out = run(HX, LOCAL, "--cwd", "/tmp", "--", "pwd")
        check("--cwd sets the directory (operator)", out.rstrip("\n") == "/tmp", out)
        _, out = run(HX, "far-host", "--", "@fabric/runtime/hostexec/worker", "--", "echo", "via-fabric")
        check("@fabric/<rel> resolves on the target host (the operator's checkout)",
              out.rstrip("\n") == "via-fabric", out)
        rc, out = run(HX, "far-host", "--as", "zz-far-login", "--", "@fabric/x", merge=True)
        check("…as an account: the account's own checkout, refused when it has none",
              rc == 2 and f"no fabric checkout at {far_home}/projects/agent-fabric" in out, f"rc={rc}\n{out}")
        probe = os.path.join(far_home, "projects", "agent-fabric", "bin", "probe")
        os.makedirs(os.path.dirname(probe))
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("#!/usr/bin/env bash\necho mine\n")
        os.chmod(probe, 0o755)
        _, out = run(HX, "far-host", "--as", "zz-far-login", "--", "@fabric/bin/probe")
        check("…and resolves there when it exists", out.rstrip("\n") == "mine", out)
        clear(sshlog)
        run(HX, "far-host", "--tty", "--", "true")
        check("--tty asks ssh for a terminal (-t)", " -t op@far.example " in log(sshlog), log(sshlog))

        print("hostexec: the connection drops")
        with open(fault, "w", encoding="utf-8") as fh:
            fh.write("down\n")
        rc, out = run(HX, "far-host", "--", "true", merge=True)
        check("ssh's failure is the caller's, with its status", rc == 255 and "Connection refused" in out,
              f"rc={rc}\n{out}")
        os.remove(fault)

        print("fabric-host")
        _, out = run(FH, "list")
        check("list: hosts with their placements",
              re.search(r"far-host.*ssh op@far\.example", out) is not None and "accounts: zz-far-login" in out, out)
        rc, out = run(FH, LOCAL, "check")
        check("check: this host answers as its id", rc == 0 and f"answers as {LOCAL}" in out, f"rc={rc}\n{out}")
        rc, out = run(FH, "far-host", "check", merge=True)
        check("check: a host answering under another name is refused (the fake far host is this machine)",
              rc == 1 and f"answers as '{LOCAL}'" in out and "registry id is the host's short hostname" in out,
              f"rc={rc}\n{out}")
        _, out = run(FH, "far-host", "run", "--as", "zz-far-login", "--", "sh", "-c", 'echo "$HOME"')
        check("run: hostexec with --as", out.rstrip("\n") == far_home, out)
        clear(sshlog)
        run(FH, "far-host", "rename", "zz-far-login", "old", "new", "--dry-run", merge=True)
        check("rename: the target's own rename_working_copy.py, on its pinned Python",
              "/usr/local/bin/fabric-python -I @fabric/tools/fabric/provisioning/rename_working_copy.py zz-far-login old new --dry-run" in log(sshlog),
              log(sshlog))
        clear(sshlog)
        run(FH, "far-host", "persist", merge=True)
        check("persist: the target's own persist_accounts.py, as root, on its pinned Python, for every placement there",
              "sudo -n /usr/local/bin/fabric-python -I @fabric/tools/fabric/provisioning/persist_accounts.py zz-far-login" in log(sshlog),
              log(sshlog))
        check("persist: and then its persist_host_settings.py, as root, on the same interpreter, once",
              log(sshlog).count("sudo -n /usr/local/bin/fabric-python -I @fabric/tools/fabric/provisioning/persist_host_settings.py") == 1
              and log(sshlog).index("persist_accounts.py") < log(sshlog).index("persist_host_settings.py"), log(sshlog))
        clear(sshlog)
        run(FH, "far-host", "drain", "zz-far-login", "--dry-run", merge=True)
        check("drain: the account's own harvest, as the account, bundle to stdout",
              "--as zz-far-login -- python3 @fabric/tools/fabric/harvest_memory.py --bundle - --dry-run" in log(sshlog),
              log(sshlog))

        print("fabric-host: the registry is roots.py's to find")
        op_tree = os.path.join(sandbox, "operator")
        os.makedirs(os.path.join(op_tree, "runtime", "hosts"))
        with open(os.path.join(op_tree, "runtime", "hosts", "registry.json"), "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "hosts": {"op-only-host": {"platform": "debian", "ssh": "op@op-only.example", "operator": ME, "fabric": ROOT}},
                       "placement": {"zz-op-login": "op-only-host"}}, fh)

        # The checkout's own registry is an instance file (ADR-045): "the
        # checkout's" is a copy of the engine holding a fixture one, so the
        # cases that name the default read no live file.
        engine = os.path.join(sandbox, "engine")
        for part in ("bin", "tools", "runtime"):
            shutil.copytree(os.path.join(ROOT, part), os.path.join(engine, part), ignore=shutil.ignore_patterns("__pycache__", "node_modules", "registry.json"))
        # hostexec's own default: the operator clone beside its checkout (roots.operator_beside), not an engine tree's
        # operator/ (move-plan step D).
        engine_registry = roots.hosts_registry(root=roots.operator_beside(engine), environ={})
        os.makedirs(os.path.dirname(engine_registry), exist_ok=True)
        with open(engine_registry, "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "hosts": {"engine-host": {"platform": "debian", "ssh": None, "operator": ME, "fabric": engine}},
                       "placement": {"zz-engine-login": "engine-host"}}, fh)
        FH_E, HX_E = os.path.join(engine, "bin", "fabric-host"), os.path.join(engine, "runtime", "hostexec", "hostexec")

        def run_with(extra: dict[str, str], drop: tuple[str, ...], *argv: str) -> tuple[int, str]:
            e = {k: v for k, v in env.items() if k not in drop}
            e.update(extra)
            r = subprocess.run(list(argv), env=e, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
            return r.returncode, r.stdout + r.stderr

        rc, out = run_with({"AGENT_FABRIC_OPERATOR": op_tree}, ("AGENT_FABRIC_HOSTS_REGISTRY",), FH, "list")
        check("list: a separate operator's registry, not the checkout's own",
              rc == 0 and "op-only-host" in out and "zz-op-login" in out and "far-host" not in out, f"rc={rc}\n{out}")
        rc, out = run_with({"AGENT_FABRIC_OPERATOR": roots.operator_beside(engine)}, ("AGENT_FABRIC_HOSTS_REGISTRY",), FH_E, "list")
        check("…and with the engine's own clone named, its registry (positive control)", rc == 0 and "engine-host" in out and "op-only-host" not in out, f"rc={rc}\n{out}")
        rc, out = run_with({"AGENT_FABRIC_OPERATOR": op_tree}, (), FH, "list")
        check("AGENT_FABRIC_HOSTS_REGISTRY outranks the operator's tree", rc == 0 and "far-host" in out and "op-only-host" not in out, f"rc={rc}\n{out}")
        rc, out = run_with({"AGENT_FABRIC_OPERATOR": op_tree}, ("AGENT_FABRIC_HOSTS_REGISTRY",), FH, "op-only-host", "run", "--", "echo", "via-operator")
        check("hostexec, run by fabric-host, reads the same registry", rc == 0 and out.strip() == "via-operator", f"rc={rc}\n{out}")
        rc, out = run_with({"AGENT_FABRIC_OPERATOR": op_tree}, ("AGENT_FABRIC_HOSTS_REGISTRY",), HX_E, "op-only-host", "--", "echo", "direct")
        check("…whereas hostexec alone keeps its own default (it is the host executor and does not consult roots.py)",
              rc == 2 and "unknown host 'op-only-host'" in out, f"rc={rc}\n{out}")
        # The engine root never selects the operator (step D): with the clone named, a session's AGENT_FABRIC_ROOT
        # naming another tree, even one holding an operator/ with a registry, changes nothing.
        named = {"AGENT_FABRIC_OPERATOR": roots.operator_beside(engine)}
        _, plain = run_with(named, ("AGENT_FABRIC_HOSTS_REGISTRY", "AGENT_FABRIC_ROOT"), FH_E, "list")
        for label, tree in (("an empty tree", os.path.join(sandbox, "nothing")), ("another clone with a registry of its own", op_tree)):
            os.makedirs(os.path.join(tree, "operator", "runtime", "hosts"), exist_ok=True)
            shutil.copy(os.path.join(op_tree, "runtime", "hosts", "registry.json"), os.path.join(tree, "operator", "runtime", "hosts"))
            rc, out = run_with({**named, "AGENT_FABRIC_ROOT": tree}, ("AGENT_FABRIC_HOSTS_REGISTRY",), FH_E, "list")
            check(f"AGENT_FABRIC_ROOT naming {label} does not move the registry (every session exports one)",
                  rc == 0 and out == plain and "op-only-host" not in out, f"rc={rc}\n{out}")
        # Unexported, a run of fabric-host would read the live login's clone, so this one is in-process, with the
        # login's home a home that holds no clone: AGENT_FABRIC_ROOT naming a tree whose operator/ holds a registry
        # (op_tree, above) still does not select it, and the registry is the absent clone's, said by its reader.
        import fabric_host  # noqa: PLC0415
        from instance_fixtures import login_home_at  # noqa: PLC0415
        no_clone = os.path.join(sandbox, "home-without-a-clone")
        os.makedirs(no_clone)
        unset = ("AGENT_FABRIC_OPERATOR", "AGENT_FABRIC_HOSTS_REGISTRY", "AGENT_FABRIC_ROOT")
        saved = {k: os.environ.pop(k) for k in unset if k in os.environ}
        os.environ["AGENT_FABRIC_ROOT"] = op_tree
        try:
            with login_home_at(roots, no_clone):
                got = fabric_host.resolve_registry()
        finally:
            os.environ.pop("AGENT_FABRIC_ROOT", None)
            os.environ.update(saved)
        check("unexported, AGENT_FABRIC_ROOT naming a tree whose operator/ holds a registry: the login's clone, never that tree",
              got == roots.hosts_registry(root=roots.operator_clone(no_clone), environ={}), got)
        # Ported to Python (ADR-040 Wave 9): a broken interpreter is no longer a step this file can
        # tell from the program failing, so the two cases that used one say what they meant directly.
        rc, out = run_with({"AGENT_FABRIC_HOSTS_REGISTRY": os.path.join(sandbox, "no-such-registry.json")}, (), FH, "--help")
        check("--help prints the synopsis and exits 0 (its registry is not read)", rc == 0 and "fabric-host list" in out, f"rc={rc}\n{out}")
        notjson = os.path.join(sandbox, "not-json.json")
        with open(notjson, "w", encoding="utf-8") as fh:
            fh.write("{")
        rc, out = run_with({"AGENT_FABRIC_HOSTS_REGISTRY": notjson}, (), FH, "list")
        check("a registry that cannot be read is a refusal, one line, never the checkout's file",
              rc == 1 and "is unreadable" in out and "Traceback" not in out and "far-host" not in out, f"rc={rc}\n{out}")
        rc, out = run_with({"AGENT_FABRIC_PYTHON": os.path.join(sandbox, "absent")}, (), FH, "list")
        check("no pinned Python: 127 with the install command", rc == 127 and "python_pin.py install" in out, f"rc={rc}\n{out}")

        print("hostexec: the host we stand on is local whatever its row says; another host with ssh null is no route")
        sys.path.insert(0, os.path.join(ROOT, "runtime"))
        sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
        own = os.path.join(sandbox, "own-registry.json")
        with open(own, "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "hosts": {
                "own-host": {"platform": "debian", "ssh": "op@own.example", "operator": "someone-else", "fabric": ROOT},
                "null-host": {"platform": "debian", "ssh": None, "operator": ME, "fabric": ROOT}}}, fh)

        def as_host(fake: str, host: str, *rest: str) -> tuple[int, str]:
            # In a child, because both backends exec: current_host is faked there, never this machine's name.
            code = ("import sys; sys.path[:0] = [%r, %r]; import identity, hostexec; identity.current_host = lambda: %r; "
                    "sys.exit(hostexec.main(%r))" % (os.path.join(ROOT, "runtime"), os.path.join(ROOT, "tools", "fabric"), fake, [host, *rest]))
            r = subprocess.run([sys.executable, "-I", "-c", code], env={**env, "AGENT_FABRIC_HOSTS_REGISTRY": own}, timeout=60,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            return r.returncode, r.stdout
        clear(sshlog)
        rc, out = as_host("own-host", "own-host", "--", "true")
        check("own host with ssh set: local, the fake ssh never invoked (even for a caller who is not its operator)",
              rc == 0 and not log(sshlog), f"rc={rc} {out} {log(sshlog)}")
        rc, out = as_host("own-host", "--resolve", "own-host")
        check("--resolve says local for it", "backend local" in out, out)
        rc, out = as_host("null-host", "null-host", "--", "true")
        check("own host with ssh null: local", rc == 0 and not log(sshlog), f"rc={rc} {out}")
        rc, out = as_host("not-own-host", "own-host", "--", "true")
        check("another host with ssh set: ssh (positive control for the two above)", "op@own.example" in log(sshlog), f"rc={rc} {out} {log(sshlog)}")
        clear(sshlog)
        rc, out = as_host("not-own-host", "null-host", "--", "sh", "-c", "echo ran-locally")
        check("another host with ssh null: refused, exit 2, naming it, nothing run",
              rc == 2 and "host 'null-host' has no ssh route from 'not-own-host'" in out and "ran-locally" not in out and not log(sshlog),
              f"rc={rc} {out} {log(sshlog)}")
        rc, out = as_host("not-own-host", "--resolve", "null-host")
        check("--resolve refuses it too", rc == 2 and "no ssh route" in out, f"rc={rc} {out}")

    print(f"\ntest_hostexec_cli: {'OK' if not fails else f'FAILED — {fails} check(s)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
