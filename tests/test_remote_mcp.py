#!/usr/bin/env python3
"""tests/test_remote_mcp.py: runtime/mcp/remote/install.py and header.py, the fabric's remote (HTTP) MCP servers in a login's
Claude Code user configuration (ADR-043 A 2026-12-11). Plain script: prints ok/FAIL, exit 1 on any failure.

Hermetic: each child gets an explicit minimal environment (no session PATH, key or proxy) and a scratch directory; no
call leaves the machine, and the only key is a made-up value that the cases look for in every output."""
from __future__ import annotations

import importlib.util
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REMOTE = os.path.join(HERE, "runtime", "mcp", "remote")
INSTALL = os.path.join(REMOTE, "install.py")
HEADER = os.path.join(REMOTE, "header.py")
PIN = "/pinned/fabric-python"
KEY = "k-test-0123456789-not-a-real-key"
MINE = {"command": "x", "args": ["--mine"]}
HOLDER = ("legal-expert", "ge")


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + detail.replace("\n", "\n      "))
        fails += not good

    with tempfile.TemporaryDirectory(prefix="test_remote_mcp.") as t:
        n = [0]

        def config(doc, mode: int = 0o600) -> str:
            n[0] += 1
            path = os.path.join(t, f"c{n[0]}.json")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(doc if isinstance(doc, str) else json.dumps(doc))
            os.chmod(path, mode)
            return path

        def sync(path: str, role: str, locale: str, *extra: str):
            r = subprocess.run([sys.executable, "-I", INSTALL, path, "sync", role, locale, *extra], capture_output=True, text=True,
                               timeout=60, env={"PATH": "/usr/bin:/bin", "AGENT_FABRIC_PYTHON": PIN})
            return r.returncode, r.stdout, r.stderr

        def read(path: str):
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)

        def raw(path: str) -> str:
            with open(path, encoding="utf-8") as fh:
                return fh.read()

        def servers(path: str) -> dict:
            return read(path).get("mcpServers", {})

        print("install.py: a holder")
        path = config({"theme": "dark", "mcpServers": {"mine": MINE}})
        rc, out, err = sync(path, *HOLDER)
        e = servers(path).get("legalge", {})
        check("legal-expert + ge gets the entry, said with a +", rc == 0 and out == f"  +  {path} mcpServers.legalge\n", out + err)
        check("…type http, the declared url, a headersHelper only",
              (e.get("type"), e.get("url"), sorted(e)) == ("http", "https://legal.ge/api/mcp/account", ["headersHelper", "type", "url"]), str(e))
        check("…the helper takes the key by name through fabric-secret-run, with the pinned interpreter",
              e["headersHelper"].startswith(f"fabric-secret-run LEGAL_GE_API_KEY -- {PIN} -I ") and e["headersHelper"].endswith("header.py legalge"), e["headersHelper"])
        check("the login's other servers and keys are kept", servers(path)["mine"] == MINE and read(path)["theme"] == "dark")
        check("an existing file keeps its mode", oct(os.stat(path).st_mode & 0o777) == "0o600")
        check("no temporary file is left beside it", not any(f.endswith(".tmp") for f in os.listdir(t)), str(os.listdir(t)))
        before = raw(path)
        rc, out, err = sync(path, *HOLDER)
        check("the same again: a =, byte for byte", (rc, out, raw(path)) == (0, f"  =  {path} mcpServers.legalge\n", before), out + err)

        print("install.py: not a holder")
        for role, locale in (("legal-expert", "en"), ("backend-dev", "ge"), ("", ""), ("legal-expert", "")):
            path = config({"mcpServers": {"mine": MINE}})
            before = raw(path)
            rc, out, err = sync(path, role, locale)
            check(f"role {role!r} locale {locale!r} without the entry: nothing said, nothing written", (rc, out, raw(path)) == (0, "", before), out + err)
        path = config({"mcpServers": {"mine": MINE}})
        sync(path, *HOLDER)
        rc, out, err = sync(path, "backend-dev", "ge")
        check("a former holder loses the entry, said with a -; its own server stays",
              rc == 0 and out == f"  -  {path} mcpServers.legalge (removed: not a holder of this server for this role and locale)\n"
              and servers(path) == {"mine": MINE}, out + err)

        print("install.py: a same-name entry that is not ours")
        foreign = {"type": "http", "url": "https://elsewhere.example/mcp", "headersHelper": "my-own-helper"}
        for role, locale in (HOLDER, ("backend-dev", "en")):
            path = config({"mcpServers": {"legalge": foreign}})
            before = raw(path)
            rc, out, err = sync(path, role, locale)
            check(f"{role}/{locale}: left as is, reported with a !, file byte for byte",
                  rc == 0 and raw(path) == before and (("left as is" in out) == (role == "legal-expert")), out + err)

        print("install.py: the helper string and servers.json validation")
        spec = importlib.util.spec_from_file_location("remote_install", INSTALL)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        os.environ["AGENT_FABRIC_PYTHON"] = PIN
        check("the helper string splits, as a shell does, to the expected argv",
              shlex.split(mod.helper("legalge", "LEGAL_GE_API_KEY")) == ["fabric-secret-run", "LEGAL_GE_API_KEY", "--", PIN, "-I", HEADER, "legalge"])
        nasty = mod.helper("a b; touch x", "K$(id)")
        check("…metacharacters stay one word each, not shell syntax",
              shlex.split(nasty)[1] == "K$(id)" and shlex.split(nasty)[-1] == "a b; touch x" and len(shlex.split(nasty)) == 7, nasty)
        core = open(os.path.join(HERE, "tools", "fabric", "secretstore", "core.py"), encoding="utf-8").read()
        check("the secret-name pattern is secretstore's NAME_RE", f'NAME_RE = re.compile(r"{mod.SECRET_RE.pattern}")' in core)
        check("…and header.py checks the same pattern", f'r"{mod.SECRET_RE.pattern.strip("^$")}"' in open(HEADER, encoding="utf-8").read())

        good = {"url": "https://x.example/mcp", "holders": {"legal-expert": ["ge"]}, "secret": "SOME_KEY", "header": "Authorization", "scheme": "Bearer"}

        def staged(declared) -> str:
            n[0] += 1
            base = os.path.join(t, f"s{n[0]}")
            shutil.copytree(REMOTE, os.path.join(base, "runtime", "mcp", "remote"))
            shutil.copy(os.path.join(HERE, "runtime", "mcp", "stdio_entry.py"), os.path.join(base, "runtime", "mcp"))
            with open(os.path.join(base, "runtime", "mcp", "remote", "servers.json"), "w", encoding="utf-8") as fh:
                json.dump(declared, fh)
            return os.path.join(base, "runtime", "mcp", "remote", "install.py")

        def sync_with(declared, path: str, *extra: str):
            r = subprocess.run([sys.executable, "-I", staged(declared), path, "sync", *HOLDER, *extra], capture_output=True, text=True,
                               timeout=60, env={"PATH": "/usr/bin:/bin", "AGENT_FABRIC_PYTHON": PIN})
            return r.returncode, r.stdout, r.stderr

        path = config({"mcpServers": {"mine": MINE}})
        before = raw(path)
        rc, out, err = sync_with({"ok-1": good}, path)
        check("a valid declaration is written (control for the refusals)", rc == 0 and "ok-1" in servers(path), f"{rc} {out} {err}")
        for label, declared in (
                ("a server name with shell metacharacters", {"x; touch /tmp/pwn": good}),
                ("an upper-case server name", {"Legal": good}),
                ("a secret with shell metacharacters", {"ok": {**good, "secret": "K$(id)"}}),
                ("a lower-case secret", {"ok": {**good, "secret": "key"}}),
                ("a non-https url", {"ok": {**good, "url": "http://x.example/mcp"}}),
                ("a url with whitespace", {"ok": {**good, "url": "https://x.example/a b"}}),
                ("a header with whitespace", {"ok": {**good, "header": "X Key"}}),
                ("a scheme that is not a string", {"ok": {**good, "scheme": 3}}),
                ("a locale list that is a string", {"ok": {**good, "holders": {"legal-expert": "ge"}}}),
                ("a locale that is not a string", {"ok": {**good, "holders": {"legal-expert": [1]}}})):
            path = config({"mcpServers": {"mine": MINE}})
            before = raw(path)
            rc, out, err = sync_with(declared, path)
            check(f"{label}: refused on stderr with the reason, exit 1 (not 3), file unchanged",
                  rc == 1 and out == "" and "refused" in err and "Traceback" not in err and raw(path) == before, f"{rc} {out} {err}")
        for field, pasted in (("secret", "sk-pasted-key-value"), ("scheme", "Bearer sk-pasted-key-value"),
                              ("header", "Authorization: Bearer sk-pasted-key-value"),
                              ("url", "http://x.example/mcp?key=sk-pasted-key-value")):
            path = config({"mcpServers": {"mine": MINE}})
            rc, out, err = sync_with({"ok": {**good, field: pasted}}, path)
            check(f"a key pasted into {field} is refused without echoing it", rc == 1 and "sk-pasted-key-value" not in out + err
                  and "value not shown" in err, f"{rc} {err}")

        print("install.py: a server no longer declared")
        orphan = {"type": "http", "url": "https://old.example/mcp", "headersHelper": mod.helper("old", "OLD_KEY")}
        lookalike = {"type": "http", "url": "https://old.example/mcp", "headersHelper": "fabric-secret-run OLD_KEY -- my-own-helper old"}
        path = config({"mcpServers": {"old": orphan, "lookalike": lookalike, "mine": MINE}})
        rc, out, err = sync_with({"ok-1": good}, path, "--dry-run")
        check("dry run says would remove, for the orphan only, and writes nothing",
              rc == 0 and f"  -  {path} mcpServers.old (would remove: no longer declared in servers.json)\n" in out and "lookalike" not in out
              and set(servers(path)) == {"old", "lookalike", "mine"}, out + err)
        rc, out, err = sync_with({"ok-1": good}, path)
        check("the orphan is removed, said with a -",
              rc == 0 and f"  -  {path} mcpServers.old (removed: no longer declared in servers.json)\n" in out and "old" not in servers(path), out + err)
        check("a same-shape entry without the marker is kept byte for byte, as is the login's own",
              servers(path)["lookalike"] == lookalike and servers(path)["mine"] == MINE)

        print("install.py: unusable file")
        for label, doc in (("not JSON", "{nope"), ("top level not an object", "[]"), ("mcpServers not an object", '{"mcpServers": []}'),
                           ("mcpServers a string", '{"mcpServers": "x"}')):
            path = config(doc)
            before = raw(path)
            rc, out, err = sync(path, *HOLDER)
            check(f"{label}: exit 3, one stderr line naming the file, nothing written, no traceback",
                  rc == 3 and out == "" and path in err and "Traceback" not in err and raw(path) == before, f"{rc} {out} {err}")
        os.mkdir(os.path.join(t, "d"))
        rc, out, err = sync(os.path.join(t, "d"), *HOLDER)
        check("a directory as the file: exit 3, not 1", rc == 3 and "Traceback" not in err, f"{rc} {err}")

        print("install.py: --dry-run")
        path = config({"mcpServers": {"mine": MINE}})
        before = raw(path)
        rc, out, err = sync(path, *HOLDER, "--dry-run")
        check("a would-be write is said and writes nothing", (rc, out, raw(path)) == (0, f"  +  {path} mcpServers.legalge (would write)\n", before), out + err)
        sync(path, *HOLDER)
        before = raw(path)
        rc, out, err = sync(path, "backend-dev", "ge", "--dry-run")
        check("a would-be removal is said and removes nothing",
              rc == 0 and out.startswith(f"  -  {path} mcpServers.legalge (would remove") and raw(path) == before, out + err)
        path = os.path.join(t, "absent.json")
        rc, out, err = sync(path, *HOLDER, "--dry-run")
        check("an absent file is not created", rc == 0 and not os.path.exists(path), out + err)
        # positive control: the same call without the flag does create it
        rc, out, err = sync(path, *HOLDER)
        check("…and without the flag it is", os.path.isfile(path) and "legalge" in servers(path))
        rc, out, err = sync(path, "a", "b", "c")
        check("a wrong argument count is exit 2 with the usage", rc == 2 and "install.py" in err, f"{rc} {err}")

        print("header.py")

        def header(*args: str, env: dict | None = None):
            r = subprocess.run([sys.executable, "-I", HEADER, *args], capture_output=True, text=True, timeout=60,
                               env={"PATH": "/usr/bin:/bin", **(env or {})})
            return r.returncode, r.stdout, r.stderr

        rc, out, err = header("legalge", env={"LEGAL_GE_API_KEY": KEY})
        check("prints the header from the named variable, on stdout, one JSON object",
              rc == 0 and err == "" and json.loads(out) == {"Authorization": f"Bearer {KEY}"} and out.count("\n") == 1, f"{rc} {out} {err}")
        for label, env in (("unset", {}), ("empty", {"LEGAL_GE_API_KEY": ""})):
            rc, out, err = header("legalge", env=env)
            check(f"{label} variable: exit 1, stdout empty, stderr names the variable and the server",
                  rc == 1 and out == "" and "LEGAL_GE_API_KEY" in err and "legalge" in err and "Traceback" not in err, f"{rc} {out} {err}")
        rc, out, err = header("nope", env={"LEGAL_GE_API_KEY": KEY})
        check("an unknown server: exit 1, the name only, the key in no stream",
              rc == 1 and out == "" and "nope" in err and KEY not in out + err and "Traceback" not in err, f"{rc} {out} {err}")
        rc, out, err = header(env={"LEGAL_GE_API_KEY": KEY})
        check("no argument: exit 2, the key in no stream", rc == 2 and KEY not in out + err, f"{rc} {out} {err}")
        rc, out, err = header("legalge", "extra", env={"LEGAL_GE_API_KEY": KEY})
        check("an extra argument: exit 2", rc == 2 and out == "" and KEY not in err)
        pasted_header = os.path.join(os.path.dirname(staged({"legalge": {**good, "secret": "sk-pasted-key-value"}})), "header.py")
        r = subprocess.run([sys.executable, "-I", pasted_header, "legalge"], capture_output=True, text=True, timeout=60,
                           env={"PATH": "/usr/bin:/bin", "LEGAL_GE_API_KEY": KEY})
        check("a key pasted as the secret's name after install: exit 1, the pasted value and the key in no stream",
              r.returncode == 1 and r.stdout == "" and "sk-pasted-key-value" not in r.stderr and KEY not in r.stderr
              and "value not shown" in r.stderr and "Traceback" not in r.stderr, f"{r.returncode} {r.stderr}")

    print(f"{'FAIL' if fails else 'ok'}: {fails} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
