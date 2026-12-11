#!/usr/bin/env python3
"""tests/test_remote_mcp.py: runtime/mcp/remote/install.py and header.py, the fabric's remote (HTTP) MCP servers in a login's
Claude Code user configuration (ADR-043 A 2026-12-11). Plain script: prints ok/FAIL, exit 1 on any failure.

Hermetic: each child gets an explicit minimal environment (no session PATH, key or proxy) and a scratch directory; no
call leaves the machine, and the only key is a made-up value that the cases look for in every output."""
from __future__ import annotations

import json
import os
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

    print(f"{'FAIL' if fails else 'ok'}: {fails} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
