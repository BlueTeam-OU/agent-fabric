"""tools/fabric/control/ops/memory.py — the drain over the control plane: the account's own memory, harvested by its own daemon.
A part of the ops package, whose __init__.py is the contract every
extractor here keeps."""
from __future__ import annotations

import base64
import errno
import gzip
import hashlib
import os
import re
import stat
import subprocess
import sys
from typing import Any, Callable

from . import util
import roots  # noqa: E402 — util puts tools/fabric on sys.path

# THE DRAIN, over the control plane (the CEO, 2026-09-17: the way out of
# god mode). Until now a drain read another account's home through sudo
# (bin/fabric-host drain). Here the account's own daemon runs the
# harvester on its own memory — one bundle per memory directory Claude
# Code keeps for it (~/.claude/projects/<slug>/memory), each resolved to
# the working copy it belongs to by matching the slug against the
# account's ~/projects/* — and answers with the bundles gzipped and
# base64, in parts that fit the relay's 128 KiB message limit, plus each
# harvest report (`needs_rendering` and the skipped list included). No
# request field reaches argv: the op takes none. The harvester refuses
# the whole drain when a memory carries a credential by shape
# (harvest_memory.CREDENTIAL_PATTERNS), so no secret reaches the channel;
# a memory directory with no working copy beside it, or with two, is
# named and left where it is.
# The harness keeps an account's per-project memory in <slug>/memory under its own
# projects directory: the account's, not the operator's instance data (roots.py).
HARNESS_MEMORY = "memory"
MEMORY_PART_BYTES = 90 * 1024
GZIP_OS_BYTE, GZIP_OS_UNIX = 9, 3
HARVEST_TIMEOUT_S = 120
HARVEST_MAX_BYTES = 64 * 1024 * 1024
ERROR_TAIL = 400

_ALNUM = re.compile("[A-Za-z0-9]")


def memory_slug(directory: str) -> str:
    """The harness's name for a launch directory: every character that is not
    a letter or a digit becomes `-` — `/` and `.` alike (read back 2026-09-17:
    ~/projects/foo.bar is -home-…-projects-foo-bar). The harvester's
    memory_slug is the same rule. The harness counts UTF-16 units, so a
    character outside the Basic Multilingual Plane is two dashes."""
    return "".join(c if _ALNUM.fullmatch(c) else ("--" if ord(c) > 0xFFFF else "-")
                   for c in os.path.abspath(directory))


def _slug_table(copies: list[str]) -> tuple[dict[str, str], set[str]]:
    by_slug: dict[str, str] = {}
    ambiguous: set[str] = set()
    for d in copies:
        k = memory_slug(d)
        if k in by_slug:
            ambiguous.add(k)
        else:
            by_slug[k] = d
    return by_slug, ambiguous


def resolves_to_working_copy(slug: str, home: str | None = None, projects_dir: str | None = None,
                             fabric: str | None = None) -> bool:
    """Whether the drain would read a memory directory of this slug: the one rule memory_dirs applies, for a caller
    that holds one slug (the write-time check). A slug that names no direct child of projects_dir, or two, is not read."""
    home = os.path.expanduser("~") if home is None else home
    projects_dir = os.path.join(home, "projects") if projects_dir is None else projects_dir
    # The checkout the drain itself files the projects root under (memory() passes this root to memory_dirs).
    fabric = roots.checkout_root(home, empty_is_set=True) if fabric is None else fabric
    if slug == memory_slug(projects_dir):
        return os.path.isdir(fabric)
    try:
        copies = [d for d in (os.path.join(projects_dir, n) for n in sorted(os.listdir(projects_dir))) if os.path.isdir(d)]
    except OSError:
        return False
    by_slug, ambiguous = _slug_table(copies)
    return slug in by_slug and slug not in ambiguous


def _carries_roles_class(head: str) -> bool:
    """The harvester's reading of one front matter, reduced to the one question: a non-empty `roles_class`, at the top
    level or directly under `metadata:` (harvest_memory.parse_memory flattens exactly these), its value unquoted.
    An empty `roles_class: ""` or one nested under another section is a memory the harvester skips."""
    section = None
    for line in head.split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if re.fullmatch(r"^\S+:\s*$", line):
            section = line.split(":")[0].strip()
            continue
        km = re.fullmatch(r"^\s*([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", line)
        if not km:
            continue
        if not line.startswith((" ", "\t")):
            section = None
        if km.group(1) == "roles_class" and section in (None, "metadata"):
            value = km.group(2).strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            if value.strip():
                return True
    return False


def _drainable(memory: str) -> int | None:
    """How many memories of a directory opt into the drain (carry a roles_class): the count a store nobody resolves
    still owes, since the harvester never runs on it. Read off the front matter only, so a file the harvester would
    refuse or hold is still counted: the number says work waits, not what the drain will make of it. None when the
    count cannot be made (the directory or a regular memory file unreadable): unknown stays unknown. Only regular files
    are opened, without blocking: any session of the account may leave a FIFO named *.md there, and an open on it would
    hold the whole op for ever."""
    try:
        names = os.listdir(memory)
    except OSError:
        return None
    n = 0
    for name in names:
        if not name.endswith(".md") or name == "MEMORY.md":
            continue
        fd = -1
        path = os.path.join(memory, name)
        try:
            # Looked at before it is opened: a socket or a device is refused by open() itself (ENXIO, EACCES), which
            # would read as an unreadable memory. The fstat after the open is the check that holds against a swap.
            if not stat.S_ISREG(os.stat(path).st_mode):
                continue
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOCTTY)
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                continue
            with os.fdopen(fd, encoding="utf-8", errors="replace", closefd=False) as fh:
                text = fh.read(65536)
        except OSError as e:
            if e.errno in (errno.ENOENT, errno.ELOOP):
                continue   # gone since the listing, or a dangling link: not a memory of this directory
            return None
        finally:
            if fd >= 0:
                os.close(fd)
        if text.startswith("---\n") and "\n---\n" in text:
            n += _carries_roles_class(text[4:text.index("\n---\n", 3)])
    return n


def memory_dirs(home: str | None = None, projects_dir: str | None = None, fabric: str | None = None) -> list[dict]:
    """A session started in ~/projects itself keeps its memory under the
    projects root's slug, which names no working copy: that workspace's
    CLAUDE.md is the fabric's, so its memory is filed under the account's
    fabric checkout, and the row says so (projects_root). Without a checkout
    there it stays a no-working-copy row: reported, never guessed.
    Listings are sorted, where the Node took the directory's order."""
    home = os.path.expanduser("~") if home is None else home
    projects_dir = os.path.join(home, "projects") if projects_dir is None else projects_dir
    fabric = os.path.join(projects_dir, "agent-fabric") if fabric is None else fabric
    root = os.path.join(home, ".claude", "projects")
    try:
        slugs = sorted(os.listdir(root))
    except OSError:
        return []
    try:
        copies = [d for d in (os.path.join(projects_dir, n) for n in sorted(os.listdir(projects_dir))) if os.path.isdir(d)]
    except OSError:
        copies = []   # no projects dir
    by_slug, ambiguous = _slug_table(copies)
    root_slug = memory_slug(projects_dir)
    fabric_here = os.path.isdir(fabric)
    out: list[dict] = []
    for slug in slugs:
        memory = os.path.join(root, slug, HARNESS_MEMORY)
        try:
            n = len([f for f in os.listdir(memory) if f.endswith(".md") and f != "MEMORY.md"])
        except OSError:
            continue
        if not n:
            continue
        # Two working copies with one slug (foo.bar and foo-bar): the
        # harness cannot tell them apart and neither can this; named, not guessed.
        if slug == root_slug and fabric_here:
            out.append({"slug": slug, "memory": memory, "files": n, "working_copy": fabric, "projects_root": True})
            continue
        row: dict[str, Any] = {"slug": slug, "memory": memory, "files": n,
                               "working_copy": None if slug in ambiguous else by_slug.get(slug)}
        if slug in ambiguous:
            row["ambiguous"] = True
        if row["working_copy"] is None:
            # Never resolved by remote or by path (the scratch clone is gone by drain time, and what it held was
            # about the fabric, not the clone's project): counted, so the report shows it as work.
            row["drainable"] = _drainable(memory)
        out.append(row)
    return out


def memory(home: str | None = None, root: str | None = None, run: Callable[..., Any] = util.run_bounded,
           dirs: list[dict] | None = None, all: bool = False,  # noqa: A002 — the op's own word
           part_bytes: int = MEMORY_PART_BYTES) -> dict:
    home = os.path.expanduser("~") if home is None else home
    if root is None:
        root = roots.checkout_root(home, empty_is_set=True)
    if dirs is None:
        dirs = memory_dirs(home, os.path.join(home, "projects"), root)
    tool = os.path.join(root, "tools", "fabric", "harvest_memory.py")
    bundles: list[dict] = []
    for d in dirs:
        if not d.get("working_copy"):
            bundles.append({"slug": d["slug"], "files": d["files"], **({"drainable": d["drainable"]} if "drainable" in d else {}),
                            "status": "ambiguous-working-copy" if d.get("ambiguous") else "no-working-copy"})
            continue
        where = {"slug": d["slug"], "files": d["files"], "working_copy": d["working_copy"],
                 **({"projects_root": True} if d.get("projects_root") else {})}
        # The tar on stdout, the report on stderr: one run gives both.
        # The projects root's store files under the fabric checkout beside the
        # checkout's own: named apart, so the two never share a watermark.
        args = [sys.executable, tool, "--bundle", "-", "--memory", d["memory"], "--working-copy", d["working_copy"],
                *(["--store", "projects-root"] if d.get("projects_root") else []), *(["--all"] if all else [])]
        try:
            r = run(args, timeout=HARVEST_TIMEOUT_S, max_bytes=HARVEST_MAX_BYTES,
                    env={**os.environ, "AGENT_FABRIC_ROOT": root})
        except (subprocess.SubprocessError, OSError) as e:
            # The harvester's own words when it said any; a timeout or a
            # missing interpreter says none, and is named instead of "".
            said = util.decode(getattr(e, "stderr", None)) or str(e)
            bundles.append({**where, "status": "harvest-failed", "error": said[-ERROR_TAIL:]})
            continue
        tar = bytes(r.stdout or b"")
        # zlib.gzipSync writes OS = 3 (Unix) where gzip.compress writes 255
        # (unknown): the header is the same from either daemon. The deflate
        # stream after it is whatever the linked zlib makes, and may differ.
        gz = bytearray(gzip.compress(tar, compresslevel=9, mtime=0))
        gz[GZIP_OS_BYTE] = GZIP_OS_UNIX
        gz = bytes(gz)
        b64 = base64.b64encode(gz).decode("ascii")
        parts = [b64[i:i + part_bytes] for i in range(0, len(b64), part_bytes)]
        bundles.append({**where, "status": "ok", "bytes": len(tar), "gzip_bytes": len(gz),
                        "sha256": hashlib.sha256(tar).hexdigest(), "parts": len(parts),
                        "report": _report(util.decode(r.stderr)), "_parts": parts})
    return {"status": "ok", "bundles": bundles}


def _report(stderr: str) -> dict | None:
    # The harvester prints one "harvest_memory: warning/applied correction/
    # superseded:" line per entry on this stream before the report, which it
    # dumps with indent=2: its opening brace is the only "{" alone at column 0
    # in it. Loading the whole stream made every store with such a line read
    # as having no report (j254); a stream that never has one still reads None.
    j = None
    starts = [0, *(m.start() for m in re.finditer(r"^\{$", stderr, re.MULTILINE))]
    for start in starts:
        try:
            j = util.loads(stderr[start:])
        except ValueError:
            continue
        break
    if not isinstance(j, dict):
        return None
    out: dict[str, Any] = {k: j[k] for k in ("claims", "counts", "oldest_drainable_ms", "drainable") if k in j}   # absent: undefined, which JSON left out
    out["needs_rendering"] = j["needs_rendering"] if j.get("needs_rendering") is not None else []
    out["skipped_no_roles_class"] = j["skipped_no_roles_class"] if j.get("skipped_no_roles_class") is not None else []
    return out
