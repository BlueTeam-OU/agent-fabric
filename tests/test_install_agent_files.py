#!/usr/bin/env python3
"""Tests for tools/fabric/install_agent_files.py's internals; the behaviour is
tests/test_install_agent_files_cli.py's, run against the shim (ADR-040 §5
rule 5). What that oracle cannot reach is here, against a fixture
fabric root whose routing.py, identity.py and MCP install.py are stubs that
record how they were called: the pin and effort placement, a model line that
appears twice, the provider reaching routing, the user configuration paths,
install.py's flags, lines and failures, the backup's marker rule, the file
mode, the retired reviewer's removal, the counts and the arguments.

Hermetic: the environment passed on is rebuilt from nothing but PATH, HOME and
CLAUDE_CONFIG_DIR in scratch, and no run touches the real ~/.claude."""
from __future__ import annotations

import json
import os
import pwd
import shutil
import subprocess
import sys
import tempfile
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import roots  # noqa: E402
MODULE = os.path.join(HERE, "tools", "fabric", "install_agent_files.py")
AGENTS = os.path.join(HERE, "runtime", "claude-code", "agents")
CLASSES = ("code-low", "code-medium", "code-high", "code-plan", "code-review")

ROUTING_STUB = """\
import json, os, sys
d = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(d, "calls.log"), "a") as f:
    f.write(json.dumps({"tool": "routing", "argv": sys.argv[1:], "root": os.environ.get("AGENT_FABRIC_ROOT"), "E": sys.flags.ignore_environment, "s": sys.flags.no_user_site}) + "\\n")
if os.path.exists(os.path.join(d, "fail-" + sys.argv[1])):
    sys.exit(3)
sys.stdout.write(open(os.path.join(d, sys.argv[1] + ".txt")).read())
"""
# Run, it is `identity.py --role`, answering role.txt; imported (fabric_writes
# resolves the state directory through it), it is the real module beside it.
IDENTITY_STUB = """\
import os, sys
if __name__ != "__main__":
    from identity_real import *  # noqa: F401,F403
else:
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "role.txt")
    if not os.path.exists(p):
        sys.exit(1)
    print(open(p).read().strip())
"""
INSTALL_STUB = """\
import json, os, sys
d = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(d, "..", "..", "..", "tools", "fabric", "calls.log"), "a") as f:
    f.write(json.dumps({"tool": "install", "argv": sys.argv[1:]}) + "\\n")
fail = os.path.join(d, "fail")
if os.path.exists(fail):
    if os.path.exists(os.path.join(d, "err.txt")):
        sys.stderr.write(open(os.path.join(d, "err.txt")).read())
    sys.exit(int(open(fail).read()))
out = os.path.join(d, "out-" + sys.argv[2] + ".txt")
if os.path.exists(out):
    sys.stdout.write(open(out).read())
"""

# The fabric-memory installer is called as <claude.json> set [--dry-run]; logged apart so the locale checks stay as they are.
MEMORY_STUB = INSTALL_STUB.replace('"tool": "install"', '"tool": "memory-install"')
# fabric-review's is called the same way, after fabric-memory's.
REVIEW_STUB = INSTALL_STUB.replace('"tool": "install"', '"tool": "review-install"')
# runtime/mcp/remote/install.py (ADR-043 A 2026-12-11) is called as <claude.json> sync <role> <locale> [--dry-run], last.
REMOTE_STUB = INSTALL_STUB.replace('"tool": "install"', '"tool": "remote-install"')


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print(f"       {detail}")
        fails += not good

    scratch = tempfile.mkdtemp(prefix="test_install_agent_files.")
    n = 0
    try:
        def fixture() -> tuple[str, str, str]:
            """A fresh fabric root, HOME and CLAUDE_CONFIG_DIR, each its own directory."""
            nonlocal n
            n += 1
            base = os.path.join(scratch, f"f{n}")
            root, home, cfg = (os.path.join(base, x) for x in ("fabric", "home", "cfg"))
            for d in (home, cfg, os.path.join(root, "tools", "fabric"), os.path.join(root, "runtime", "mcp", "websearch-locale"), os.path.join(root, "runtime", "mcp", "fabric-memory"), os.path.join(root, "runtime", "mcp", "fabric-review"), os.path.join(root, "runtime", "mcp", "remote")):
                os.makedirs(d)
            shutil.copy(MODULE, os.path.join(root, "tools", "fabric", "install_agent_files.py"))
            for sibling in ("fabric_writes.py", "launch_locale.py", "roots.py"):
                shutil.copy(os.path.join(os.path.dirname(MODULE), sibling), os.path.join(root, "tools", "fabric"))
            shutil.copytree(AGENTS, os.path.join(root, "runtime", "claude-code", "agents"))
            shutil.copy(os.path.join(HERE, "runtime", "identity.py"), os.path.join(root, "runtime", "identity_real.py"))
            for rel, body in (("tools/fabric/routing.py", ROUTING_STUB), ("runtime/identity.py", IDENTITY_STUB),
                              ("runtime/mcp/websearch-locale/install.py", INSTALL_STUB), ("runtime/mcp/fabric-memory/install.py", MEMORY_STUB),
                              ("runtime/mcp/fabric-review/install.py", REVIEW_STUB), ("runtime/mcp/remote/install.py", REMOTE_STUB)):
                with open(os.path.join(root, rel), "w") as f:
                    f.write(body)
            put(root, "tools/fabric/pins.txt", "code-review fable claude-pinned-model\n")
            put(root, "tools/fabric/efforts.txt", "".join(f"{k} - none\n" for k in CLASSES))
            return root, home, cfg

        def locale_file(root: str, suffix: str, name: str) -> str:
            """Where roots.py reads a locale's file in a fixture tree: operator/ since step B."""
            return os.path.join(roots.locale_dir("language-culture", suffix, root=os.path.join(root, "operator"), environ={}), name)

        def put(root: str, rel: str, text: str) -> None:
            p = os.path.join(root, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(text)

        def env_for(home: str, cfg: str | None, **extra: str) -> dict:
            # An empty managed directory: this host's real /etc/claude-code names a snapshot, and a run that
            # read it would route from that tree, not from the fixture's stub.
            env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": home,
                   "AGENT_FABRIC_MANAGED_ETC": os.path.join(scratch, "no-managed-etc")}
            if cfg is not None:
                env["CLAUDE_CONFIG_DIR"] = cfg
            env.update(extra)
            return env

        def run(root: str, home: str, cfg: str | None, *args: str, **extra: str) -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, "-I", os.path.join(root, "tools", "fabric", "install_agent_files.py"), *args],
                                  capture_output=True, text=True, check=False,
                                  # The fixture's operator half is named: the tool no longer finds it under the tree it runs from.
                                  env=env_for(home, cfg, **{"AGENT_FABRIC_OPERATOR": os.path.join(root, "operator"), **extra}))

        def calls(root: str) -> list[dict]:
            p = os.path.join(root, "tools", "fabric", "calls.log")
            return [json.loads(x) for x in open(p).read().splitlines()] if os.path.exists(p) else []

        def read(p: str) -> str:
            with open(p) as f:
                return f.read()

        # The pin replaces the FIRST model line only, and the effort sits right after it.
        root, home, cfg = fixture()
        put(root, "tools/fabric/efforts.txt", "".join(f"{k} high ok\n" for k in CLASSES))
        two = os.path.join(root, "runtime", "claude-code", "agents", "code-review.md")
        text = read(two)
        with open(two, "w") as f:
            f.write(text + "\nmodel: second-in-the-body\n")
        r = run(root, home, cfg)
        got = read(os.path.join(cfg, "agents", "code-review.md")).splitlines()
        i = next(k for k, ln in enumerate(got) if ln.startswith("model: "))
        check("the pin replaces the model line", got[i] == "model: claude-pinned-model", got[i])
        check("the effort line follows the model line directly", got[i + 1] == "effort: high", got[i:i + 2])
        check("only the first model line is replaced", "model: second-in-the-body" in got and got.count("effort: high") == 1, str(got))
        low = read(os.path.join(cfg, "agents", "code-low.md"))
        check("a class with no pin keeps the repo file's model line", read(os.path.join(root, "runtime", "claude-code", "agents", "code-low.md")).splitlines()[1:3] == [ln for ln in low.splitlines() if ln != "effort: high"][1:3], low[:200])
        check("exit 0 and the count line", r.returncode == 0 and r.stdout.splitlines()[-1] == "agent files (anthropic): 5 written, 0 already current.", r.stdout + r.stderr)

        # omitClaudeMd lives in the committed source, which the installer copies
        # with only the model and effort lines rewritten; a pin and an effort
        # must not take the field with them.
        root2, home2, cfg2 = fixture()
        put(root2, "tools/fabric/efforts.txt", "".join(f"{k} high ok\n" for k in CLASSES))
        run(root2, home2, cfg2)
        head = read(os.path.join(cfg2, "agents", "code-review.md")).split("\n---\n", 1)[0]
        check("the installed code-review agent file carries omitClaudeMd: true in its frontmatter",
              "\nomitClaudeMd: true" in head, head[-300:])

        # An agents directory that cannot be written: one line and exit 1, as
        # install(1) said it under the bash, never a traceback (review of #86).
        root2, home2, cfg2 = fixture()
        os.makedirs(cfg2, exist_ok=True)
        with open(os.path.join(cfg2, "agents"), "w") as f:   # a file where the directory goes
            f.write("not a directory\n")
        r = run(root2, home2, cfg2)
        check("a destination that cannot be written: exit 1, one line naming it, no traceback",
              r.returncode == 1 and "install-agent-files: cannot write" in r.stderr
              and "Traceback" not in r.stderr and r.stderr.strip().count("\n") == 0, r.stderr)

        # A remove that fails is one line and exit 1 too: the agents directory
        # made read-only after a first run, so every class file is current and
        # only the retired reviewer's removal is attempted (review of #86).
        if os.geteuid() != 0:
            root2, home2, cfg2 = fixture()
            run(root2, home2, cfg2)
            put(cfg2, "agents/blind-reviewer.md", "a reviewer from agent-fabric\n")
            os.chmod(os.path.join(cfg2, "agents"), 0o555)
            try:
                r = run(root2, home2, cfg2)
            finally:
                os.chmod(os.path.join(cfg2, "agents"), 0o755)
            check("a file that cannot be removed: exit 1, one line naming it, no traceback",
                  r.returncode == 1 and "install-agent-files: cannot remove" in r.stderr and "blind-reviewer.md" in r.stderr
                  and "Traceback" not in r.stderr and r.stderr.strip().count("\n") == 0, r.stderr)

        # A file found already current is recorded as the fabric's, so its first
        # change upstream is not kept as a person's version (review of #86).
        root2, home2, cfg2 = fixture()
        run(root2, home2, cfg2)
        record = os.path.join(home2, ".local", "state", "agent-fabric", "agents", pwd.getpwuid(os.geteuid()).pw_name,
                              "fabric-written.json")
        os.unlink(record)
        r = run(root2, home2, cfg2)
        recorded = json.load(open(record)) if os.path.exists(record) else {}
        check("a run that finds every class file current still records each one",
              r.stdout.splitlines()[-1] == "agent files (anthropic): 0 written, 5 already current."
              and all(os.path.join(cfg2, "agents", f"{c}.md") in recorded for c in CLASSES), r.stdout + str(sorted(recorded)))

        # The provider a run without one installs for: the account's last
        # launch, recorded by the launcher, not anthropic (2026-10-01: a
        # bootstrap from the control agent rewrote a broker session's
        # reviewer file for anthropic).
        root2, home2, cfg2 = fixture()
        rec_dir = os.path.join(home2, ".local", "state", "agent-fabric", "agents", pwd.getpwuid(os.geteuid()).pw_name)
        os.makedirs(rec_dir)
        with open(os.path.join(rec_dir, "launch-provider.json"), "w") as f:
            json.dump({"provider": "openrouter", "at": "x"}, f)
        r = run(root2, home2, cfg2)
        check("no --provider, no environment: the provider of the account's last launch",
              r.stdout.splitlines()[-1].startswith("agent files (openrouter):"), r.stdout + r.stderr)
        r = run(root2, home2, cfg2, AGENT_FABRIC_LAUNCH_PROVIDER="anthropic")
        check("…the environment outranks the record", r.stdout.splitlines()[-1].startswith("agent files (anthropic):"),
              r.stdout)
        r = run(root2, home2, cfg2, "--provider", "anthropic")
        check("…and so does --provider", r.stdout.splitlines()[-1].startswith("agent files (anthropic):"), r.stdout)
        with open(os.path.join(rec_dir, "launch-provider.json"), "w") as f:
            f.write("{not json")
        r = run(root2, home2, cfg2)
        check("an unreadable record: anthropic, as before", r.stdout.splitlines()[-1].startswith("agent files (anthropic):"),
              r.stdout)

        # A level of "-" is no effort line at all.
        root, home, cfg = fixture()
        run(root, home, cfg)
        check("effort '-' writes no effort: line", all("effort:" not in read(os.path.join(cfg, "agents", f"{k}.md")) for k in CLASSES))

        # The mode is 644 whatever the umask.
        root, home, cfg = fixture()
        old = os.umask(0o077)
        try:
            run(root, home, cfg)
        finally:
            os.umask(old)
        st = os.stat(os.path.join(cfg, "agents", "code-low.md")).st_mode & 0o777
        check("a file is written with mode 644", st == 0o644, oct(st))

        # The provider: argument, then AGENT_FABRIC_LAUNCH_PROVIDER, then anthropic; and what routing is told.
        root, home, cfg = fixture()
        r = run(root, home, cfg, "--provider=openrouter")
        rc = [c for c in calls(root) if c["tool"] == "routing"]
        check("--provider=P reaches routing for pins and efforts, with --me and the root",
              [c["argv"] for c in rc] == [["pins", "--me", "--provider", "openrouter"], ["efforts", "--me", "--provider", "openrouter"]]
              and all(c["root"] == root for c in rc), str(rc))
        check("the count line names the provider", "agent files (openrouter):" in r.stdout, r.stdout)
        root, home, cfg = fixture()
        r = run(root, home, cfg, "--provider", "openrouter")
        check("--provider P (two words) is the same", "agent files (openrouter):" in r.stdout, r.stdout + r.stderr)
        root, home, cfg = fixture()
        r = run(root, home, cfg, AGENT_FABRIC_LAUNCH_PROVIDER="openrouter")
        check("AGENT_FABRIC_LAUNCH_PROVIDER is the default provider", "agent files (openrouter):" in r.stdout, r.stdout)
        root, home, cfg = fixture()
        r = run(root, home, cfg, "--provider", "anthropic", AGENT_FABRIC_LAUNCH_PROVIDER="openrouter")
        check("the argument outranks the environment", "agent files (anthropic):" in r.stdout, r.stdout)

        # Arguments.
        root, home, cfg = fixture()
        r = run(root, home, cfg, "--bogus")
        check("an unknown argument exits 2, names it, writes nothing",
              r.returncode == 2 and "unknown argument --bogus" in r.stderr and not os.path.exists(os.path.join(cfg, "agents")), r.stderr)
        r = run(root, home, cfg, "--provider")
        check("--provider with no value exits 2", r.returncode == 2, r.stdout + r.stderr)

        # Where the user configuration lives, and what install.py is told.
        root, home, cfg = fixture()
        put(root, "runtime/mcp/websearch-locale/out-remove.txt", "  +  a mcpServers.websearch-locale (removed)\n\n  =  b\n  +  c (would write)\n")
        put(root, "runtime/mcp/websearch-locale/out-allow-websearch.txt", "  +  d\n")
        r = run(root, home, cfg, "--dry-run")
        ic = [c["argv"] for c in calls(root) if c["tool"] == "install"]
        check("a non-language-culture login: remove, then allow-websearch, in CLAUDE_CONFIG_DIR, each told --dry-run",
              ic == [[os.path.join(cfg, ".claude.json"), "remove", "--dry-run"], [os.path.join(cfg, "settings.json"), "allow-websearch", "--dry-run"]], str(ic))
        check("install.py's lines are printed, blank ones dropped, and counted (+ written, = current, would-write not)",
              r.stdout.splitlines()[-5:-1] == ["  +  a mcpServers.websearch-locale (removed)", "  =  b", "  +  c (would write)", "  +  d"]
              and r.stdout.splitlines()[-1] == "agent files (anthropic): 2 written, 1 already current.", r.stdout)
        check("the blank line is gone", "\n\n" not in r.stdout, r.stdout)
        root, home, cfg = fixture()
        run(root, home, cfg)
        ic = [c["argv"] for c in calls(root) if c["tool"] == "install"]
        check("no --dry-run to install.py on a real run", all("--dry-run" not in a for a in ic), str(ic))
        root, home, _ = fixture()
        run(root, home, None)
        ic = [c["argv"] for c in calls(root) if c["tool"] == "install"]
        check("without CLAUDE_CONFIG_DIR: ~/.claude.json and ~/.claude/settings.json, agents in ~/.claude/agents",
              ic == [[os.path.join(home, ".claude.json"), "remove"], [os.path.join(home, ".claude", "settings.json"), "allow-websearch"]]
              and os.path.isfile(os.path.join(home, ".claude", "agents", "code-low.md")), str(ic))

        # fabric-memory (ADR-049 §5 rule 1): every login, whatever its role, by bare name (no server path passed).
        def memory_calls(root: str) -> list[list[str]]:
            return [c["argv"] for c in calls(root) if c["tool"] == "memory-install"]

        root, home, cfg = fixture()
        put(root, "runtime/mcp/fabric-memory/out-set.txt", "  +  m mcpServers.fabric-memory\n  =  n\n")
        r = run(root, home, cfg)
        check("a login with no role: fabric-memory install.py <claude.json> set, nothing more",
              memory_calls(root) == [[os.path.join(cfg, ".claude.json"), "set"]], str(memory_calls(root)))
        check("fabric-review (ADR-065) is installed the same way, after it",
              [c["tool"] for c in calls(root) if c["tool"] in ("memory-install", "review-install")] == ["memory-install", "review-install"]
              and [c["argv"] for c in calls(root) if c["tool"] == "review-install"] == [[os.path.join(cfg, ".claude.json"), "set"]],
              str(calls(root)))
        check("its lines are printed and counted (+ written, = current)",
              "  +  m mcpServers.fabric-memory" in r.stdout and r.stdout.splitlines()[-1] == "agent files (anthropic): 6 written, 1 already current.", r.stdout)
        r = run(root, home, cfg, "--dry-run")
        check("--dry-run is passed on", memory_calls(root)[-1] == [os.path.join(cfg, ".claude.json"), "set", "--dry-run"], str(memory_calls(root)))
        root, home, _ = fixture()
        run(root, home, None)
        check("without CLAUDE_CONFIG_DIR: ~/.claude.json", memory_calls(root) == [[os.path.join(home, ".claude.json"), "set"]], str(memory_calls(root)))
        root, home, cfg = fixture()
        put(root, "runtime/role.txt", "code-medium\n")
        run(root, home, cfg)
        check("any other role gets it too", len(memory_calls(root)) == 1, str(memory_calls(root)))
        root, home, cfg = fixture()
        put(root, "runtime/mcp/fabric-memory/fail", "5")
        r = run(root, home, cfg)
        check("its failure is the installer's: exit 5, no count line, class files already written",
              r.returncode == 5 and "agent files (" not in r.stdout and os.path.isfile(os.path.join(cfg, "agents", "code-low.md")), f"{r.returncode} {r.stdout}")

        root, home, cfg = fixture()
        put(root, "runtime/mcp/fabric-memory/fail", "3")
        put(root, "runtime/mcp/fabric-memory/err.txt", "  !  c.json: unusable (top level is not an object); left alone, nothing written\n")
        r = run(root, home, cfg)
        check("an unusable .claude.json (exit 3): said on both streams, the run goes on to its summary, exit 0",
              r.returncode == 0 and "unusable (top level" in r.stdout and "unusable (top level" in r.stderr
              and r.stdout.splitlines()[-1].startswith("agent files ("), f"{r.returncode} {r.stdout} {r.stderr}")
        # The real installer on an unreadable ~/.claude.json (a directory; mode 000 when not root): bootstrap says it
        # and carries on, never a traceback (review round 1 of #253).
        for label in ("a directory", "mode 000"):
            if label == "mode 000" and os.geteuid() == 0:
                continue
            root, home, cfg = fixture()
            shutil.copy(os.path.join(HERE, "runtime", "mcp", "fabric-memory", "install.py"), os.path.join(root, "runtime", "mcp", "fabric-memory", "install.py"))
            shutil.copy(os.path.join(HERE, "runtime", "mcp", "stdio_entry.py"), os.path.join(root, "runtime", "mcp", "stdio_entry.py"))
            cj = os.path.join(cfg, ".claude.json")
            if label == "a directory":
                os.mkdir(cj)
            else:
                put(cfg, ".claude.json", "{}")
                os.chmod(cj, 0)
            r = run(root, home, cfg)
            check(f"the real fabric-memory installer on {label} as .claude.json: said on both streams, exit 0, the summary reached",
                  r.returncode == 0 and "Traceback" not in r.stderr and "unreadable" in r.stdout and "unreadable" in r.stderr
                  and r.stdout.splitlines()[-1].startswith("agent files ("), f"{r.returncode} {r.stdout} {r.stderr}")
        root, home, cfg = fixture()
        put(root, "runtime/mcp/fabric-memory/fail", "1")
        put(root, "runtime/mcp/fabric-memory/err.txt", "Traceback (most recent call last):\nPermissionError: [Errno 13] denied\n")
        r = run(root, home, cfg)
        check("an installer fault (exit 1, a traceback) fails the run, no count line",
              r.returncode == 1 and "agent files (" not in r.stdout and "PermissionError" in r.stderr, f"{r.returncode} {r.stdout} {r.stderr}")

        # The remote MCP servers (ADR-043 A 2026-12-11): every login, last, with the bound role and the launch locale.
        def remote_calls(root: str) -> list[list[str]]:
            return [c["argv"] for c in calls(root) if c["tool"] == "remote-install"]

        root, home, cfg = fixture()
        put(root, "runtime/role.txt", "legal-expert\n")
        put(home, f".local/state/agent-fabric/agents/{pwd.getpwuid(os.getuid()).pw_name}/launch-locale.json", json.dumps({"locale": "ge"}) + "\n")
        put(root, "runtime/mcp/remote/out-sync.txt", "  +  r mcpServers.legalge\n  =  q\n")
        r = run(root, home, cfg)
        check("remote install.py <claude.json> sync <role> <locale>, once, after the other two",
              remote_calls(root) == [[os.path.join(cfg, ".claude.json"), "sync", "legal-expert", "ge"]]
              and [c["tool"] for c in calls(root) if c["tool"].endswith("-install") and c["tool"] != "install"] == ["memory-install", "review-install", "remote-install"],
              str(calls(root)))
        check("its lines are printed and counted (+ written, = current)",
              "  +  r mcpServers.legalge" in r.stdout and r.stdout.splitlines()[-1] == "agent files (anthropic): 6 written, 1 already current.", r.stdout)
        run(root, home, cfg, "--dry-run")
        check("--dry-run is passed on", remote_calls(root)[-1][-1] == "--dry-run", str(remote_calls(root)))
        root, home, cfg = fixture()
        run(root, home, cfg)
        check("an unbound login is still asked, with an empty role and the default locale",
              remote_calls(root) == [[os.path.join(cfg, ".claude.json"), "sync", "", "en"]], str(remote_calls(root)))
        root, home, cfg = fixture()
        put(root, "runtime/mcp/remote/fail", "3")
        put(root, "runtime/mcp/remote/err.txt", "  !  c.json: unusable (not JSON); left alone, nothing written\n")
        r = run(root, home, cfg)
        check("exit 3 (UNUSABLE): said on both streams, the run goes on to its summary, exit 0",
              r.returncode == 0 and "unusable (not JSON)" in r.stdout and "unusable (not JSON)" in r.stderr
              and r.stdout.splitlines()[-1].startswith("agent files ("), f"{r.returncode} {r.stdout} {r.stderr}")
        root, home, cfg = fixture()
        put(root, "runtime/mcp/remote/fail", "1")
        put(root, "runtime/mcp/remote/err.txt", "Traceback (most recent call last):\nPermissionError: denied\n")
        r = run(root, home, cfg)
        check("any other non-zero exit fails the run, no count line, the installer's code and stderr",
              r.returncode == 1 and "agent files (" not in r.stdout and "PermissionError" in r.stderr, f"{r.returncode} {r.stdout} {r.stderr}")

        # language-culture with a locale file: set and deny-websearch. The locale is the one the last launch
        # recorded for this login (launch_locale.py), here qx.
        root, home, cfg = fixture()
        me = pwd.getpwuid(os.getuid()).pw_name
        suffix = "qx"
        put(home, f".local/state/agent-fabric/agents/{me}/launch-locale.json", json.dumps({"locale": suffix}) + "\n")
        put(root, "runtime/role.txt", "language-culture\n")
        put(root, locale_file(root, suffix, "locale.json"), "{}")
        put(root, "bin/fabric-websearch-locale", "")
        run(root, home, cfg)
        ic = [c["argv"] for c in calls(root) if c["tool"] == "install"]
        lf = locale_file(root, suffix, "locale.json")
        check("a language-culture login with a locale file: set <server> <locale.json>, then deny-websearch",
              ic == [[os.path.join(cfg, ".claude.json"), "set", os.path.join(root, "bin/fabric-websearch-locale"), lf],
                     [os.path.join(cfg, "settings.json"), "deny-websearch"]], str(ic))
        os.unlink(lf)
        run(root, home, cfg)
        ic = [c["argv"] for c in calls(root) if c["tool"] == "install"][2:]
        check("the same role with no locale file: remove and allow", [a[1] for a in ic] == ["remove", "allow-websearch"], str(ic))

        # No --locale and no launch record: English, whatever the login ends in (ADR-060 §5 rule 8); a record
        # names the locale for a login named otherwise. Kills: reading the login's suffix.
        root, home, cfg = fixture()
        put(root, "runtime/role.txt", "language-culture\n")
        put(root, locale_file(root, "ka", "worker.md"), "---\nname: locale-worker\ndescription: (agent-fabric) ka\n---\n")
        drv = ("import sys; sys.path.insert(0, sys.argv[1]); import install_agent_files as m; "
               "m.login = lambda: sys.argv[2]; sys.exit(m.main([]))")
        r = subprocess.run([sys.executable, "-c", drv, os.path.join(root, "tools", "fabric"), "gz-writer-ka"], capture_output=True,
                           text=True, env=env_for(home, cfg, AGENT_FABRIC_OPERATOR=os.path.join(root, "operator")), check=False)
        check("login 'gz-writer-ka' with no launch record takes no ka worker",
              r.returncode == 0 and not os.path.isfile(os.path.join(cfg, "agents", "locale-worker.md")), r.stdout + r.stderr)
        put(home, ".local/state/agent-fabric/agents/gz-writer-x/launch-locale.json", json.dumps({"locale": "ka"}) + "\n")
        r = subprocess.run([sys.executable, "-c", drv, os.path.join(root, "tools", "fabric"), "gz-writer-x"], capture_output=True,
                           text=True, env=env_for(home, cfg, AGENT_FABRIC_OPERATOR=os.path.join(root, "operator")), check=False)
        check("login 'gz-writer-x' whose launch recorded ka takes ka's worker",
              os.path.isfile(os.path.join(cfg, "agents", "locale-worker.md")), r.stdout + r.stderr)

        # A session launched before launch-locale.json existed has only launch-holder.json: its worker stays.
        put(home, ".local/state/agent-fabric/agents/gz-writer-y/launch-holder.json", json.dumps({"holder": {"locale": "ka"}}) + "\n")
        r = subprocess.run([sys.executable, "-c", drv, os.path.join(root, "tools", "fabric"), "gz-writer-y"], capture_output=True,
                           text=True, env=env_for(home, cfg, AGENT_FABRIC_OPERATOR=os.path.join(root, "operator")), check=False)
        check("login 'gz-writer-y' with only launch-holder.json (ka) keeps ka's worker",
              r.returncode == 0 and os.path.isfile(os.path.join(cfg, "agents", "locale-worker.md")), r.stdout + r.stderr)

        # --locale (the holder's holder.json, agent-fabric ADR-060 §5 rule 8) installs its locale's worker.
        root, home, cfg = fixture()
        put(root, "runtime/role.txt", "language-culture\n")
        put(root, locale_file(root, "ka", "worker.md"), "---\nname: locale-worker\ndescription: (agent-fabric) ka\n---\n")
        drv = ("import sys; sys.path.insert(0, sys.argv[1]); import install_agent_files as m; "
               "m.login = lambda: 'gz-writer-renamed'; sys.exit(m.main(sys.argv[2:]))")
        r = subprocess.run([sys.executable, "-c", drv, os.path.join(root, "tools", "fabric"), "--locale", "ka"], capture_output=True,
                           text=True, env=env_for(home, cfg, AGENT_FABRIC_OPERATOR=os.path.join(root, "operator")), check=False)
        check("--locale ka installs ka's worker for a login named otherwise", os.path.isfile(os.path.join(cfg, "agents", "locale-worker.md")), r.stdout + r.stderr)
        rm_worker = os.path.join(cfg, "agents", "locale-worker.md")
        os.remove(rm_worker)
        r = subprocess.run([sys.executable, "-c", drv, os.path.join(root, "tools", "fabric"), "--locale=ka"], capture_output=True,
                           text=True, env=env_for(home, cfg, AGENT_FABRIC_OPERATOR=os.path.join(root, "operator")), check=False)
        check("--locale=ka behaves as --locale ka", os.path.isfile(rm_worker), r.stdout + r.stderr)
        r = subprocess.run([sys.executable, "-c", drv, os.path.join(root, "tools", "fabric"), "--locale=Not A Tag"], capture_output=True,
                           text=True, env=env_for(home, cfg, AGENT_FABRIC_OPERATOR=os.path.join(root, "operator")), check=False)
        check("…and --locale=X that is no tag is the same usage error", r.returncode == 2 and "not a locale tag" in r.stderr, r.stderr)
        r = subprocess.run([sys.executable, "-c", drv, os.path.join(root, "tools", "fabric"), "--locale", "Not A Tag"], capture_output=True,
                           text=True, env=env_for(home, cfg, AGENT_FABRIC_OPERATOR=os.path.join(root, "operator")), check=False)
        check("a --locale that is no tag is a usage error", r.returncode == 2 and "not a locale tag" in r.stderr, r.stderr)

        # install.py's failure is the installer's, after the class files, and prints no count line.
        root, home, cfg = fixture()
        put(root, "runtime/mcp/websearch-locale/fail", "7")
        r = run(root, home, cfg)
        check("install.py exiting 7 makes the installer exit 7 with no count line, class files already written",
              r.returncode == 7 and "agent files (" not in r.stdout and os.path.isfile(os.path.join(cfg, "agents", "code-low.md")), f"{r.returncode} {r.stdout}")

        # install.py's exit 3 (UNUSABLE) is "websearch-locale not configured": said, and the run goes on.
        root, home, cfg = fixture()
        put(root, "runtime/mcp/websearch-locale/fail", "3")
        put(root, "runtime/mcp/websearch-locale/err.txt", "  !  c.json: unreadable (Permission denied); left alone, nothing written\n")
        r = run(root, home, cfg)
        check("install.py exiting 3: said on both streams, the run goes on to its summary, exit 0",
              r.returncode == 0 and "unreadable (Permission denied)" in r.stdout and "unreadable (Permission denied)" in r.stderr
              and r.stdout.splitlines()[-1].startswith("agent files ("), f"{r.returncode} {r.stdout} {r.stderr}")

        # The backup: a file carrying the marker is never backed up, one without is, once.
        root, home, cfg = fixture()
        a = os.path.join(cfg, "agents")
        os.makedirs(a)
        put(cfg, "agents/code-low.md", "this was written by agent-fabric earlier\n")
        put(cfg, "agents/code-high.md", "the user's own\n")
        r = run(root, home, cfg)
        check("a file with the marker and no backup is overwritten without one", not os.path.exists(os.path.join(a, "code-low.md.before-agent-fabric")), r.stdout)
        check("an unmarked file is kept aside, and the run says so",
              read(os.path.join(a, "code-high.md.before-agent-fabric")) == "the user's own\n"
              and f"(kept the previous file as {os.path.join(a, 'code-high.md.before-agent-fabric')})" in r.stdout, r.stdout)
        root, home, cfg = fixture()
        put(cfg, "agents/code-high.md", "the user's own\n")
        run(root, home, cfg, "--dry-run")
        check("a dry run writes and backs up nothing",
              read(os.path.join(cfg, "agents", "code-high.md")) == "the user's own\n"
              and not os.path.exists(os.path.join(cfg, "agents", "code-high.md.before-agent-fabric")))

        # The retired blind-reviewer.md: removed by the marker, counted, said; dry run touches nothing.
        root, home, cfg = fixture()
        old = os.path.join(cfg, "agents", "blind-reviewer.md")
        put(cfg, "agents/blind-reviewer.md", "a reviewer from agent-fabric\n")
        r = run(root, home, cfg, "--dry-run")
        check("dry run: the retired reviewer is named and stays",
              os.path.exists(old) and f"  -  {old} (would remove: retired name of code-review)" in r.stdout, r.stdout)
        r = run(root, home, cfg)
        check("the retired reviewer carrying the marker is removed, said and counted",
              not os.path.exists(old) and f"  -  {old} (retired name of code-review)" in r.stdout
              and r.stdout.splitlines()[-1] == "agent files (anthropic): 6 written, 0 already current.", r.stdout)
        put(cfg, "agents/blind-reviewer.md", "the user's own reviewer\n")
        run(root, home, cfg)
        check("a blind-reviewer.md without the marker is left", os.path.exists(old))

        # The locale worker's removal is counted too.
        root, home, cfg = fixture()
        w = os.path.join(cfg, "agents", "locale-worker.md")
        put(cfg, "agents/locale-worker.md", "(agent-fabric)\n")
        r = run(root, home, cfg)
        check("a removed worker counts as written", not os.path.exists(w) and r.stdout.splitlines()[-1] == "agent files (anthropic): 6 written, 0 already current.", r.stdout)
        check("…and the reason says the role is unbound when identity.py gives none", "role is unbound" in r.stdout, r.stdout)


        # ADR-043 §5 rule 10: routed from the tree the dispatch guard reads.
        def snapshot(base: str) -> str:
            """A managed snapshot whose routing differs from the checkout stub's: the real routing.py and
            identity beside it, routing/ copied with code-low at `low` and code-review's anthropic model changed."""
            snap = os.path.join(base, "snap")
            os.makedirs(snap)
            for d in ("tools", "runtime", "policies", "projects", "identities"):
                os.symlink(os.path.join(HERE, d), os.path.join(snap, d))
            shutil.copytree(os.path.join(HERE, "routing"), os.path.join(snap, "routing"))
            eff = os.path.join(snap, "routing", "effort.json")
            doc = json.loads(read(eff))
            doc["classes"]["code-low"] = "low"
            with open(eff, "w") as f:
                json.dump(doc, f)
            caps = os.path.join(snap, "routing", "capabilities.json")
            doc = json.loads(read(caps))
            doc["providers"]["anthropic"]["models"]["code-review"] = "claude-sonnet-5-5"
            with open(caps, "w") as f:
                json.dump(doc, f)
            return snap

        def managed_for(base: str, snap: str, body: dict | None = None) -> str:
            """A managed-settings.json in its own directory, naming the dispatch guard under a `current` link."""
            etc = os.path.join(base, "etc")
            os.makedirs(etc)
            link = os.path.join(base, "current")
            os.symlink(snap, link)
            entry = link + "/runtime/claude-code/managed/hook_entry.py"
            doc = body if body is not None else {"hooks": {"PreToolUse": [{"matcher": "Agent", "hooks": [
                {"type": "command", "command": "/usr/local/bin/fabric-python",
                 "args": ["-I", "-S", entry, "agent-dispatch-guard"]}]}]}}
            put(etc, "managed-settings.json", json.dumps(doc))
            return etc

        root, home, cfg = fixture()
        snap = snapshot(os.path.dirname(root))
        etc = managed_for(os.path.dirname(root), snap)
        r = run(root, home, cfg, AGENT_FABRIC_MANAGED_ETC=etc)
        agent = lambda k: read(os.path.join(cfg, "agents", k + ".md"))
        check("a managed file naming the guard: the agent files carry the snapshot's pin and effort",
              r.returncode == 0 and "model: claude-sonnet-5-5\neffort: high" in agent("code-review")
              and "effort: low" in agent("code-low"), r.stdout + r.stderr)
        check("…the checkout's routing.py is never asked", not calls(root) or all(c["tool"] != "routing" for c in calls(root)), str(calls(root)))

        root, home, cfg = fixture()
        r = run(root, home, cfg)
        check("no managed file: the checkout's pin, and no effort where it names none",
              r.returncode == 0 and "model: claude-pinned-model" in agent("code-review") and "effort:" not in agent("code-low"), r.stdout + r.stderr)
        check("…routed from the checkout, as before: no --fabric, no -E -s (argv and the interpreter's flags)",
              [c["argv"] for c in calls(root) if c["tool"] == "routing"] == [["pins", "--me", "--provider", "anthropic"], ["efforts", "--me", "--provider", "anthropic"]]
              and all(c["E"] == 0 and c["s"] == 0 for c in calls(root) if c["tool"] == "routing"), str(calls(root)))

        for label, body in (("no dispatch guard", {"hooks": {"PreToolUse": [{"hooks": [{"type": "command", "args": ["-I", "-S", "/x/runtime/claude-code/managed/hook_entry.py", "pipe-status-guard"]}]}]}}),
                            ("no hooks", {"env": {}}), ("a list for a document", [])):
            root, home, cfg = fixture()
            snap = snapshot(os.path.dirname(root))
            etc = managed_for(os.path.dirname(root), snap, body)
            r = run(root, home, cfg, AGENT_FABRIC_MANAGED_ETC=etc)
            check(f"a managed file with {label}: the checkout's routing",
                  r.returncode == 0 and "model: claude-pinned-model" in agent("code-review"), r.stdout + r.stderr)
        root, home, cfg = fixture()
        etc = os.path.join(os.path.dirname(root), "etc")
        put(etc, "managed-settings.json", "{not json")
        r = run(root, home, cfg, AGENT_FABRIC_MANAGED_ETC=etc)
        check("an unreadable managed file: the checkout's routing", r.returncode == 0 and "model: claude-pinned-model" in agent("code-review"), r.stdout + r.stderr)
        root, home, cfg = fixture()
        etc = managed_for(os.path.dirname(root), os.path.join(os.path.dirname(root), "gone"))
        r = run(root, home, cfg, AGENT_FABRIC_MANAGED_ETC=etc)
        check("a snapshot that is not there: routing fails visibly, nothing written (never the checkout's)",
              r.returncode == 1 and "routing.py pins failed" in r.stderr and not os.path.exists(os.path.join(cfg, "agents")), r.stderr)

        # The snapshot's routing.py is called as the guard calls it: the tree named by --fabric, -E and -s on.
        root, home, cfg = fixture()
        base = os.path.dirname(root)
        stub_snap = os.path.join(base, "stub-snap")
        put(stub_snap, "tools/fabric/routing.py", (
            "import json, os, sys\n"
            "open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'argv.log'), 'a').write(json.dumps("
            "{'argv': sys.argv[1:], 'E': sys.flags.ignore_environment, 's': sys.flags.no_user_site}) + '\\n')\n"
            "sub = sys.argv[sys.argv.index('--fabric') + 2]\n"
            "sys.stdout.write('code-review fable m-snap\\n' if sub == 'pins' else ''.join(f'{k} high ok\\n' for k in "
            + repr(list(CLASSES)) + "))\n"))
        # The snapshot's own hook_entry.py is where the child's environment is read from (F2): this one keeps
        # a variable no real KEEP names, so the test shows the snapshot's list is the one used.
        put(stub_snap, "runtime/claude-code/managed/hook_entry.py",
            'KEEP = ("HOME", "CLAUDE_CONFIG_DIR", "SNAPSHOT_KEPT")\nPATH = "/snap/bin:/bin"\n')
        put(stub_snap, "tools/fabric/routing.py", read(os.path.join(stub_snap, "tools/fabric/routing.py"))
            + "open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'env.log'), 'a').write("
              "json.dumps(dict(os.environ)) + '\\n')\n")
        etc = managed_for(base, stub_snap)
        r = run(root, home, cfg, AGENT_FABRIC_MANAGED_ETC=etc, AGENT_FABRIC_OPERATOR=os.path.join(base, "other-op"),
                PYTHONPATH=os.path.join(base, "pp"), SNAPSHOT_KEPT="1", AGENT_FABRIC_ROOT="/elsewhere")
        envs = [json.loads(x) for x in read(os.path.join(stub_snap, "tools", "fabric", "env.log")).splitlines()]
        check("a snapshot's routing.py sees hook_entry's environment: the snapshot's KEEP, ROOT, PYTHON and PATH, "
              "no AGENT_FABRIC_OPERATOR or PYTHONPATH",
              r.returncode == 0 and len(envs) == 2 and all(
                  e.get("SNAPSHOT_KEPT") == "1" and e["HOME"] == home and e["AGENT_FABRIC_ROOT"] == os.path.realpath(stub_snap)
                  and e["PATH"] == "/snap/bin:/bin" and e["AGENT_FABRIC_PYTHON"] == sys.executable
                  and "AGENT_FABRIC_OPERATOR" not in e and "PYTHONPATH" not in e
                  and "AGENT_FABRIC_MANAGED_ETC" not in e for e in envs), r.stderr + str(envs))
        os.unlink(os.path.join(stub_snap, "tools", "fabric", "env.log"))
        # A hook_entry.py that names OPERATOR (ADR-043 rule 2, A 2026-12-12) exports the snapshot's operator/, never the
        # session's: the guard's routing reads the root-owned copy after ADR-045 step D too.
        put(stub_snap, "runtime/claude-code/managed/hook_entry.py",
            'KEEP = ("HOME", "CLAUDE_CONFIG_DIR", "SNAPSHOT_KEPT")\nPATH = "/snap/bin:/bin"\nOPERATOR = "operator"\n')
        r = run(root, home, cfg, AGENT_FABRIC_MANAGED_ETC=etc, AGENT_FABRIC_OPERATOR=os.path.join(base, "other-op"))
        envs = [json.loads(x) for x in read(os.path.join(stub_snap, "tools", "fabric", "env.log")).splitlines()]
        check("a snapshot whose hook_entry.py names OPERATOR: its routing.py sees AGENT_FABRIC_OPERATOR=<snapshot>/operator",
              r.returncode == 0 and len(envs) == 2 and all(
                  e.get("AGENT_FABRIC_OPERATOR") == os.path.join(os.path.realpath(stub_snap), "operator") for e in envs),
              r.stderr + str(envs))
        os.unlink(os.path.join(stub_snap, "tools", "fabric", "env.log"))
        os.unlink(os.path.join(stub_snap, "tools", "fabric", "argv.log"))
        os.unlink(os.path.join(stub_snap, "runtime/claude-code/managed/hook_entry.py"))
        r = run(root, home, cfg, AGENT_FABRIC_MANAGED_ETC=etc)
        check("a snapshot with no readable hook_entry.py: routing fails, nothing is routed from the checkout",
              r.returncode == 1 and "routing.py pins failed" in r.stderr, r.stderr)
        put(stub_snap, "runtime/claude-code/managed/hook_entry.py", read(os.path.join(HERE, "runtime/claude-code/managed/hook_entry.py")))
        r = run(root, home, cfg, AGENT_FABRIC_MANAGED_ETC=etc)
        seen = [json.loads(x) for x in read(os.path.join(stub_snap, "tools", "fabric", "argv.log")).splitlines()]
        check("a snapshot's routing.py runs with --fabric <tree>, -E and -s",
              r.returncode == 0 and [c["argv"] for c in seen] == [["--fabric", os.path.realpath(stub_snap), "pins", "--me", "--provider", "anthropic"],
                                                                  ["--fabric", os.path.realpath(stub_snap), "efforts", "--me", "--provider", "anthropic"]]
              and all(c["E"] == 1 and c["s"] == 1 for c in seen), r.stderr + str(seen))

        # A routing failure writes nothing and says which subcommand.
        for sub in ("pins", "efforts"):
            root, home, cfg = fixture()
            put(root, f"tools/fabric/fail-{sub}", "")
            r = run(root, home, cfg)
            check(f"routing {sub} failing: exit 1, named, nothing written",
                  r.returncode == 1 and f"routing.py {sub} failed" in r.stderr and not os.path.exists(os.path.join(cfg, "agents")), r.stderr)

        # A missing class source is an error, not a traceback.
        root, home, cfg = fixture()
        os.unlink(os.path.join(root, "runtime", "claude-code", "agents", "code-plan.md"))
        r = run(root, home, cfg)
        check("a missing class source exits 1 naming it", r.returncode == 1 and "code-plan.md" in r.stderr and "Traceback" not in r.stderr, r.stderr)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print("test_install_agent_files:", "FAILED" if fails else "OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
