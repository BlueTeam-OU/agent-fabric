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
wrappers find it (AGENT_FABRIC_PYTHON, default /usr/local/bin/fabric-python, ADR-040), and only the interpreter is
pinned: `fabric-secret-run` is the helper's bare first word, found on the session's PATH through the ~/.local/bin
link bootstrap makes for every command (ADR-040 rule 7, a command is run by its bare name on PATH).

The file's rules, the exit code (3 = UNUSABLE, never 1, which an uncaught fault exits with) and the output lines are
runtime/mcp/stdio_entry.py's and websearch-locale/install.py's. A servers.json that refusals() rejects exits 1 too, with
each fault on stderr and nothing written: the installer stops on it, as it does on a fault.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys

# The shared module sits one level up, on sys.path neither as the installer runs this script (no -I) nor under -I.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import stdio_entry  # noqa: E402

UNUSABLE = stdio_entry.UNUSABLE
load = stdio_entry.load
save = stdio_entry.save
MARKER = "runtime/mcp/remote/header.py"
HERE = os.path.dirname(os.path.abspath(__file__))
# A copy of tools/fabric/secretstore/core.py NAME_RE, because this script imports nothing from tools/fabric/ (only the
# shared stdio_entry beside it); tests/test_remote_mcp.py pins the two patterns equal.
SECRET_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
# Whitespace and control characters: a header name or scheme with one would not be one token of a header line.
PLAIN_RE = re.compile(r"^[^\s\x00-\x1f\x7f]+$")


def helper(name: str, secret: str) -> str:
    # Claude Code runs this string through a shell, so every word is quoted, whatever servers.json holds.
    py = os.environ.get("AGENT_FABRIC_PYTHON") or "/usr/local/bin/fabric-python"
    words = ["fabric-secret-run", secret, "--", py, "-I", os.path.join(HERE, "header.py"), name]
    return " ".join(shlex.quote(w) for w in words)


def refusals(declared: object) -> list[str]:
    """Why servers.json cannot be written into anyone's file, one line per fault; empty when it can."""
    if not isinstance(declared, dict):
        return ["servers.json: not an object"]
    out: list[str] = []
    for name, spec in declared.items():
        if not NAME_RE.fullmatch(name):
            out.append(f"server name {name!r}: must match {NAME_RE.pattern}")
        if not isinstance(spec, dict):
            out.append(f"{name!r}: not an object")
            continue
        secret, url = spec.get("secret"), spec.get("url")
        # No refusal echoes the rejected value of a field: a key pasted into secret, url, header or scheme by mistake
        # ("Bearer <key>", "...?key=<key>") would reach every login's bootstrap output. The server name stays, since a
        # refusal must say which entry it is about.
        if not isinstance(secret, str) or not SECRET_RE.fullmatch(secret):
            out.append(f"{name!r}: secret must be the name of a variable matching {SECRET_RE.pattern} (value not shown)")
        if not isinstance(url, str) or not url.startswith("https://") or not PLAIN_RE.fullmatch(url):
            out.append(f"{name!r}: url must be one https:// token without whitespace (value not shown)")
        for key in ("header", "scheme"):
            if not isinstance(spec.get(key), str) or not PLAIN_RE.fullmatch(spec[key]):
                out.append(f"{name!r}: {key} must be a string without whitespace or control characters (value not shown)")
        # Each locale list must be a list: `locale in "ge"` on a string would be a substring test, and "g" a holder.
        holders = spec.get("holders", {})
        if not isinstance(holders, dict) or not all(
                isinstance(locales, list) and all(isinstance(loc, str) for loc in locales) for locales in holders.values()):
            out.append(f"{name!r}: holders must be an object of role to a list of locale strings")
    return out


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
    bad = refusals(declared)
    if bad:
        for line in bad:
            print(f"  !  servers.json refused: {line}", file=sys.stderr)
        print(f"  !  {path}: nothing written", file=sys.stderr)
        return 1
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
    # A server taken out of servers.json (removed or renamed) is no longer walked above, and its entry would stay on
    # every former holder for good; ours() is what keeps a login's own entry of the same name out of this.
    for name in [n for n, entry in servers.items() if n not in declared and ours(entry)]:
        where = f"{path} mcpServers.{name}"
        why = "no longer declared in servers.json"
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
