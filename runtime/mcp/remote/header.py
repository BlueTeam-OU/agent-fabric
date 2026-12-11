#!/usr/bin/env python3
"""runtime/mcp/remote/header.py — the headersHelper of a remote MCP server (servers.json).

    header.py <server>

Prints one JSON object, {"<header>": "<scheme> <value>"}, on stdout: what Claude Code sends as the server's request
header. The value is the environment variable servers.json names as the server's `secret`. install.py wires this
script behind `fabric-secret-run <SECRET> --`, so the key is in the environment of this one short process and never
in the session's, in claude.json or in a model's context. Stdout is the only place the value is ever written.

An unknown server or an unset or empty variable is one stderr line naming the server and the variable's NAME, and
exit 1: a helper that printed nothing usable must fail loudly, not send an empty credential. A secret field that is not
a variable name is the same exit 1, its value not shown.
"""
from __future__ import annotations

import json
import os
import re
import sys


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: header.py <server>", file=sys.stderr)
        return 2
    name = argv[0]
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "servers.json"), encoding="utf-8") as fh:
        server = json.load(fh).get(name)
    if not isinstance(server, dict):
        print(f"header.py: no remote MCP server {name} in servers.json", file=sys.stderr)
        return 1
    var = server.get("secret")
    # Named only once it is a variable name: a key pasted into servers.json's secret field after install.py wrote this
    # entry would otherwise be printed here (install.py refuses it, but leaves the old entry in place). The pattern is
    # secretstore's NAME_RE, copied as install.py's SECRET_RE is; tests/test_remote_mcp.py pins all three equal.
    if not isinstance(var, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", var):
        print(f"header.py: {name}: secret in servers.json is not a variable name (value not shown)", file=sys.stderr)
        return 1
    value = os.environ.get(var, "")
    if not value:
        print(f"header.py: {name}: {var} is not set", file=sys.stderr)
        return 1
    print(json.dumps({server["header"]: f"{server['scheme']} {value}"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
