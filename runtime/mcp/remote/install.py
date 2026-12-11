#!/usr/bin/env python3
"""runtime/mcp/remote/install.py — the fabric's remote (HTTP) MCP servers in a login's Claude Code user configuration.

    install.py <claude.json> sync <role> <locale> [--dry-run]

servers.json declares each server with the roles and locales that hold it. `sync` writes (or leaves, when identical)
mcpServers[name] = {"type": "http", "url", "headersHelper"} for every server whose holders name <role> with <locale>,
and removes the entry of every other server when it is this fabric's. The key is never in the file: headersHelper is
`fabric-secret-run <SECRET> -- <python> -I header.py <name>`, so the secret reaches only the helper process that
prints the header. A configured Authorization also keeps Claude Code from falling back to OAuth discovery.

An entry is this fabric's iff its headersHelper contains `runtime/mcp/remote/header.py`; one of the same name that is
not is the login's own, reported and left as it is. The <python> is the fleet's pinned interpreter, found as bin/
wrappers find it (AGENT_FABRIC_PYTHON, default /usr/local/bin/fabric-python, ADR-040), so the helper does not depend
on the session's PATH.

The file's rules, the exit code (3 = UNUSABLE, never 1, which an uncaught fault exits with) and the output lines are
runtime/mcp/stdio_entry.py's and websearch-locale/install.py's.
"""
from __future__ import annotations

import json
import os
import shlex
import sys

# -I leaves the script's directory off sys.path, and the shared module sits one level up.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import stdio_entry  # noqa: E402

UNUSABLE = stdio_entry.UNUSABLE
load = stdio_entry.load
save = stdio_entry.save
MARKER = "runtime/mcp/remote/header.py"
HERE = os.path.dirname(os.path.abspath(__file__))


def helper(name: str, secret: str) -> str:
    py = os.environ.get("AGENT_FABRIC_PYTHON") or "/usr/local/bin/fabric-python"
    return f"fabric-secret-run {secret} -- {shlex.quote(py)} -I {shlex.quote(os.path.join(HERE, 'header.py'))} {name}"


def ours(entry: object) -> bool:
    return isinstance(entry, dict) and MARKER in str(entry.get("headersHelper", ""))


def main(argv: list[str]) -> int:
    dry = "--dry-run" in argv
    argv = [a for a in argv if a != "--dry-run"]
    if len(argv) != 4 or argv[1] != "sync":
        print(__doc__, file=sys.stderr)
        return 2
    path, _, role, locale = argv
    try:
        data = load(path)
    except (OSError, ValueError, UnicodeDecodeError) as e:
        why = f"unreadable ({e.strerror or type(e).__name__})" if isinstance(e, OSError) else f"unusable ({e or type(e).__name__})"
        print(f"  !  {path}: {why}; left alone, nothing written", file=sys.stderr)
        return UNUSABLE
    with open(os.path.join(HERE, "servers.json"), encoding="utf-8") as fh:
        declared = json.load(fh)
    servers = data.get("mcpServers") if isinstance(data.get("mcpServers"), dict) else {}
    changed = False
    for name, spec in declared.items():
        current = servers.get(name)
        where = f"{path} mcpServers.{name}"
        if locale in spec.get("holders", {}).get(role, []):
            want = {"type": "http", "url": spec["url"], "headersHelper": helper(name, spec["secret"])}
            if current == want:
                print(f"  =  {where}")
            elif current is not None and not ours(current):
                print(f"  !  {where} is not this fabric's; left as is")
            elif dry:
                print(f"  +  {where} (would write)")
            else:
                servers[name] = want
                changed = True
                print(f"  +  {where}")
        elif ours(current):
            why = "not a holder of this server for this role and locale"
            if dry:
                print(f"  -  {where} (would remove: {why})")
            else:
                del servers[name]
                changed = True
                print(f"  -  {where} (removed: {why})")
    if changed:
        data["mcpServers"] = servers
        save(path, data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
