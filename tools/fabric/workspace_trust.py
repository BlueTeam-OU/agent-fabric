#!/usr/bin/env python3
"""tools/fabric/workspace_trust.py — the folders the fabric itself set up
for an account are trusted in Claude Code before its first session.

    workspace_trust.py [--dry-run] <dir>...

Run AS THE ACCOUNT, by bootstrap.sh: the workspace (~/projects), the
fabric's checkout and each registered project's working copy — clones the
fabric made from the remotes projects/registry.json names — and the
drain's working copies, ~/drain-wc/<date>/<copy> (DRAIN_WC_ROOT), and
nothing else. Claude Code asks, once per folder, whether it is trusted, and keeps
the answer as `projects.<dir>.hasTrustDialogAccepted` in the account's
.claude.json; a new account met that question at its first launch, in a
terminal, for folders the coordinator had just cloned (the owner,
2026-10-01: a new agent's setup asks no such question).

The same folders get Claude Code's approval of external CLAUDE.md
imports (`hasClaudeMdExternalIncludesApproved`, and the warning marked
shown): the workspace `projects/CLAUDE.md` imports `agent-fabric/CLAUDE.md`,
outside every project's git root, and an unapproved import is not read —
the session starts without the fabric's rules, silently in `claude -p`
(docs/live-checks/2026-10-13-agents-md-import.md). A new account's first
launch asked about it, and the owner (2026-10-09) said it should be
managed and approved without asking. Claude Code 2.1.286 keeps both keys
per project beside the trust. In a linked worktree `claude -p` reads the
external-include approval of its main checkout, never its own path's, so
a worktree needs no approval of its own; which entry the trust question
reads there is unmeasured
(docs/live-checks/2026-10-20-worktree-include-approval.md).

Every other key of the file is kept as read; the file is replaced
atomically with its own mode, and only when something changes, since a
running session writes the same file. A folder that does not exist is
skipped, never recorded.

exit 0 done; 1 the file is unreadable or not an object (nothing written);
2 usage.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

# The drain's working copies are made BY HAND on an operator's host, as
# ~/drain-wc/<date>/<copy>; no code makes them (owner's decision j1368, 2026-12-08,
# after a drain launch stopped on the trust dialog). A tool that makes them later
# imports this constant rather than spelling the path again. Only the copies two
# levels down are trusted, never the root, a <date> directory or anything else in it.
DRAIN_WC_ROOT = "~/drain-wc"

# Every key must be true for a folder to count as settled; a false one is set, never another kept.
KEYS = ("hasTrustDialogAccepted", "hasClaudeMdExternalIncludesApproved", "hasClaudeMdExternalIncludesWarningShown")


def config_path(environ: dict[str, str] | None = None) -> str:
    env = os.environ if environ is None else environ
    base = env.get("CLAUDE_CONFIG_DIR")
    return os.path.join(base, ".claude.json") if base else os.path.join(env.get("HOME") or os.path.expanduser("~"), ".claude.json")


def drain_copies(home: str | None = None) -> list[str]:
    """Each <date>/<copy> directory under the drain's root, sorted; none when the root is absent.

    A symlink is not a copy, and neither is anything under a symlinked root: trust() resolves a path, so
    it would record folders the drain never made."""
    root = os.path.join(home, DRAIN_WC_ROOT[2:]) if home else os.path.expanduser(DRAIN_WC_ROOT)
    if os.path.islink(root):
        return []
    found: list[str] = []
    try:
        for date in sorted(os.listdir(root)):
            dpath = os.path.join(root, date)
            if os.path.islink(dpath) or not os.path.isdir(dpath):
                continue
            found += [c for c in (os.path.join(dpath, n) for n in sorted(os.listdir(dpath)))
                      if os.path.isdir(c) and not os.path.islink(c)]
    except OSError:
        pass
    return found


def trust(dirs: list[str], path: str, dry_run: bool = False) -> list[tuple[str, str]]:
    """(dir, "+" a key newly set | "=" all three already set | "-" skipped: not a directory)."""
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except FileNotFoundError:
        doc = {}
    if not isinstance(doc, dict):
        raise ValueError(f"{path} is not a JSON object")
    projects = doc.setdefault("projects", {})
    if not isinstance(projects, dict):
        raise ValueError(f"{path}: `projects` is not an object")
    rows, changed = [], False
    for d in dirs:
        d = os.path.realpath(d)
        if not os.path.isdir(d):
            rows.append((d, "-"))
            continue
        entry = projects.setdefault(d, {})
        if not isinstance(entry, dict):
            raise ValueError(f"{path}: projects[{d!r}] is not an object")
        if all(entry.get(k) is True for k in KEYS):
            rows.append((d, "="))
        else:
            entry.update(dict.fromkeys(KEYS, True))
            rows.append((d, "+"))
            changed = True
    if changed and not dry_run:
        mode = os.stat(path).st_mode & 0o777 if os.path.exists(path) else 0o600
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".", prefix=".claude.json.")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(doc, f, indent=2)
                f.write("\n")
            os.chmod(tmp, mode)
            os.replace(tmp, path)
        except BaseException:
            os.unlink(tmp)
            raise
    return rows


def main(argv: list[str]) -> int:
    dry = "--dry-run" in argv
    dirs = [a for a in argv if a != "--dry-run"]
    if not dirs or any(a.startswith("-") for a in dirs):
        print("usage: workspace_trust.py [--dry-run] <dir>...", file=sys.stderr)
        return 2
    try:
        rows = trust(dirs, config_path(), dry)
    except (OSError, ValueError) as e:
        print(f"workspace_trust: {e}; nothing written", file=sys.stderr)
        return 1
    for d, mark in rows:
        print({"+": f"  +  {d}: trusted in Claude Code, its external imports approved" + (" (would write)" if dry else ""),
               "=": f"  =  {d}: trusted in Claude Code, its external imports approved",
               "-": f"  -  {d}: not a directory; not recorded"}[mark])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
