#!/usr/bin/env python3
"""fabric-grant, the command (agent-fabric ADR-076; tools/fabric/fabric_grant.py, bin/fabric-grant).

The contract: exit 0 done, 1 refused or not confirmed with one `fabric-grant: <why>` line on stderr and no traceback, 2
usage; stdout carries the handoff, entry, recipient, token and expiry lines and the INFO the granter sends, or one JSON
object; the INFO names the handoff, entry, scope, expiry, reason and request and nothing that reads the value; sweep
prints `closed <id>` and `open <id>: <why>` and exits 1 while one is open. The forwarder execs the module on the
Python AGENT_FABRIC_PYTHON names and says so when it is absent.

Mutations each case fails on: a StoreError let out as a traceback (the refusal case), the exit code of a refusal or of an
open sweep (the exit cases), the value printed in any stream (the marker case), `--json` printing the text form, the two
expiry spellings both accepted or neither required (the usage cases), the forwarder not passing its arguments.

The command runs in this process against the scratch fleet of tests/grant_world.py (its fake provider is a module of
this process); the forwarder and the usage and refusal paths, which reach no provider, run as a real command.
Plain script: ok/FAIL, exit 1."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import grant_world as gw  # noqa: E402
import fabric_grant  # noqa: E402

BIN = os.path.join(ROOT, "bin", "fabric-grant")
BASE = ["mint", "--entry", gw.READ, "--to", "edge-hosting", "--scope", "zone:read", "--expires-in", "30d",
        "--reason", "read the certificate status", "--request", gw.REQUEST]


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:600]}"))
        fails += not good

    w = gw.make_world()
    try:
        w.add_minting_key()
        prov = w.provider

        def run(*argv: str, env: dict | None = None) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            with w.acting(env or w.granter), redirect_stdout(out), redirect_stderr(err):
                try:
                    rc = fabric_grant.main(list(argv))
                except SystemExit as e:  # argparse's usage exit
                    rc = int(e.code or 0)
            return rc, out.getvalue(), err.getvalue()

        def real(*argv: str) -> subprocess.CompletedProcess:
            return subprocess.run([BIN, *argv], env={**w.granter, "AGENT_FABRIC_PYTHON": sys.executable}, capture_output=True, text=True)

        print("mint: the lines, the INFO and the JSON")
        w.reset_provider()
        rc, out, err = run(*BASE)
        lines = dict(ln.split(" ", 1) for ln in out.splitlines() if ln.split(" ", 1)[0] in ("handoff", "entry", "recipient", "token", "expires"))
        check("exit 0 with the five lines", rc == 0 and set(lines) == {"handoff", "entry", "recipient", "token", "expires"}
              and lines["entry"] == gw.READ and lines["recipient"] == "edge-hosting" and lines["token"] == "tok-1", (rc, out, err))
        hid = lines.get("handoff", "")
        info = out.split("\n\n", 1)[1] if "\n\n" in out else ""
        check("the INFO names the handoff, entry, scope, expiry, reason and request",
              all(x in info for x in (hid, gw.READ, "scope: zone:read", "expires: ", "reason: read the certificate status", f"answers: {gw.REQUEST}")), info)
        check("…and no value, ciphertext or minting key", gw.TOKEN_MARKER.decode() not in out + err and gw.MINTING_KEY_VALUE not in out + err, out)
        check("the provider was asked for the expiry asked for, about 30 days out",
              prov.calls[0][0] == "mint" and timedelta(days=29) < prov.calls[0][2] - datetime.now(timezone.utc) < timedelta(days=31), prov.calls)
        rc, out, err = run(*BASE[:-1], gw.REQUEST, "--json")
        doc = json.loads(out) if rc == 0 else {}
        check("--json is one object with the fields and the INFO", rc == 0 and {"handoff", "entry", "recipient", "token", "expires", "info"} <= set(doc)
              and doc["recipient"] == "edge-hosting" and "handoff:" in doc["info"], (rc, out, err))

        print("refusals and usage")
        rc, out, err = run(*BASE[:2], "client/gzapi/OTHER.gpg", *BASE[3:])
        check("a refusal is exit 1, one line, `fabric-grant: `, no traceback",
              rc == 1 and out == "" and err.startswith("fabric-grant: ") and err.count("\n") == 1 and "Traceback" not in err, (rc, err))
        check("no value is in any stream of a refusal", gw.TOKEN_MARKER.decode() not in out + err)
        rc, _, err = run("mint", *BASE[1:][:-2])
        check("a missing --request is usage, exit 2", rc == 2 and "--request" in err, (rc, err))
        rc, _, err = run(*BASE, "--expires", "2099-01-01T00:00:00Z")
        check("two spellings of the expiry are usage, exit 2", rc == 2 and "once" in err, (rc, err))
        rc, _, err = run(*[a for a in BASE if a not in ("--expires-in", "30d")])
        check("no expiry is usage, exit 2", rc == 2 and "once" in err, (rc, err))
        rc, _, err = run(*BASE[:8], "30x", *BASE[9:])
        check("an expiry that is not a count and h or d is usage", rc == 2, (rc, err))
        rc, out, err = run(*BASE[:7], "--expires", "2099-01-01T00:00:00+02:00", *BASE[9:])
        check("an expiry in another zone is usage", rc == 2 and "UTC" in err, (rc, err))
        rc, _, err = run("nonsense")
        check("an unknown verb is usage, exit 2", rc == 2, (rc, err))

        print("widen")
        rc, out, err = run("widen", "--entry", gw.READ, "--to", "edge-hosting", "--permission", "zone:read:more", "--expires-in", "5d",
                           "--reason", "more", "--request", gw.REQUEST)
        check("a widening prints the lines and its INFO", rc == 0 and "permissions added: zone:read:more" in out and ("widen", "tok-1", ("zone:read:more",)) in prov.calls, (rc, out, err))

        print("sweep")
        rc, out, err = run("sweep")
        check("nothing due: exit 0 and nothing printed", rc == 0 and out == "", (rc, out, err))
        w.reset_provider()
        rc, out, err = run("mint", "--entry", gw.READ, "--to", "edge-hosting", "--scope", "s", "--expires-in", "1h", "--reason", "r", "--request", gw.REQUEST)
        check("a short grant is minted", rc == 0, (rc, err))
        check("…and is not due yet", run("sweep")[1] == "" and run("sweep")[0] == 0)
        # the command reads the real clock; the suite moves it by wrapping the module call, not by waiting
        real_sweep = fabric_grant.grant.sweep
        fabric_grant.grant.sweep = lambda **kw: real_sweep(clock=lambda: datetime.now(timezone.utc) + timedelta(days=40), **kw)
        try:
            w.reset_provider()
            prov.fail.add("revoke")
            rc, out, err = run("sweep")
            check("a due grant whose revoke is not confirmed: exit 1 and an `open <id>: <why>` line",
                  rc == 1 and any(ln.startswith("open ") and ": " in ln for ln in out.splitlines()), (rc, out, err))
            rc, out, err = run("sweep", "--json")
            doc = json.loads(out) if out else {}
            check("--json: one object, exit 1 while one is open", rc == 1 and doc.get("open") and "closed" in doc, (rc, out, err))
            w.reset_provider()
            rc, out, err = run("sweep")
            check("once the provider confirms: exit 0 and `closed <id>` lines", rc == 0 and out.startswith("closed ") and "open " not in out, (rc, out, err))
        finally:
            fabric_grant.grant.sweep = real_sweep

        print("the forwarder")
        p = real("--help")
        check("--help is the module's, exit 0", p.returncode == 0 and "usage: fabric-grant" in p.stdout, p.stderr)
        p = real("mint")
        check("the forwarder passes the arguments: a usage error is the module's", p.returncode == 2 and "--entry" in p.stderr, (p.returncode, p.stderr))
        p = subprocess.run([BIN, "--help"], env={**w.granter, "AGENT_FABRIC_PYTHON": "/nonexistent/python"}, capture_output=True, text=True)
        check("no pinned Python: exit 127 and a line saying so", p.returncode == 127 and "pinned Python is not installed" in p.stderr, (p.returncode, p.stderr))
        w.write_operator(policy=None)
        p = real(*BASE)
        check("a real refusal (no grant policy) is exit 1, one line, no traceback",
              p.returncode == 1 and p.stderr.startswith("fabric-grant: ") and "no grant policy" in p.stderr and "Traceback" not in p.stderr, (p.returncode, p.stderr))
    finally:
        w.close()
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
