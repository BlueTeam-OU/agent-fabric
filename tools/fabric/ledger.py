"""tools/fabric/ledger.py — the per-dispatch token ledger, row v1 (review
economics P1): <state>/agents/<login>/ledger.jsonl, one JSON line per
subagent stop (runtime/claude-code/hooks/subagent-ledger.py writes the
Claude rows) and per Codex review run (review_codex.py writes the codex
rows with append()). The row's fields are the hook's docstring and
devex-tooling's INFO 01a139cc; this module owns only the file: where it
is, how a line is appended, and how rows are read back for a reader
(control/ops/usage.py's tokens op).

The path is runtime/identity.py's agent_state_dir(), the one resolution the
hook shares, so a writer and the hook land in one file.

The ledger is a measurement for its readers, with one exception: post-review (github/post_review.py
rendered_refusal) reads a dispatch row to tie a report's header to the brief that was rendered, so a missing
or unreadable ledger keeps a report from posting.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime
from typing import Any, Mapping

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "runtime"))
import identity  # noqa: E402

FILE = "ledger.jsonl"
SCHEMA_VERSION = 1

# The dispatch header: the brief's first fenced block, `agent-fabric-dispatch v1`,
# a JSON object. Each field is copied only in its shape, else unknown — the
# hook's rules (runtime/claude-code/hooks/subagent-ledger.py), because a codex
# row and a claude row for one review must agree on what head_sha means.
HEADER_INFO = "agent-fabric-dispatch v1"
FENCE = re.compile(r"^(`{3,}|~{3,})[ \t]*([^\n`]*?)[ \t]*$", re.MULTILINE)
SHA = re.compile(r"[0-9a-f]{7,64}")
# The same shapes as runtime/claude-code/hooks/subagent-ledger.py (a test holds the two together): the brief's header writes
# "repository": "github.com/owner/name" and "review_id": "agent-fabric#257", and a row of either engine keeps the owner/name, lowercased.
REPO = re.compile(r"(?:[A-Za-z0-9.-]+(?::[0-9]+)?/)?([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)")
IDENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:#-]{0,199}")
HEADER_IDENT = ("dispatch_id", "parent_session_id", "job_id", "project", "review_id", "purpose")
HEADER_INT = ("pr", "review_round")
HEADER_SHA = ("base_sha", "head_sha")
EVIDENCE = ("pinned", "working-tree")


def path() -> str:
    return os.path.join(identity.agent_state_dir(), FILE)


def append(file: str, row: Mapping[str, Any]) -> None:
    """One line, written whole under an exclusive lock: the hook appends to
    the same file from other processes, and a row longer than a pipe buffer
    is not atomic without it. Raises OSError; the caller decides whether a
    measurement that could not be written may stand in a review's way (it
    may not, except that post-review then has no row to vouch for the report). The lock is waited for LOCK_WAIT_S, not as long as its holder
    holds it: a stalled holder (the hook) must not hang a review that has
    already posted."""
    identity.append_line(file, json.dumps(row, separators=(",", ":"), ensure_ascii=True), wait=LOCK_WAIT_S)


# Codex rows only, beyond the hook's v1 key list: `account` is account_fingerprint() of the run's ChatGPT account, null when
# none was named or the row's runs (a capacity retry) used more than one, absent from rows written before it existed; a reader reads both as unknown.
ACCOUNT_FINGERPRINT_LEN = 12


def account_fingerprint(account_id: str) -> str:
    """The 12-hex fingerprint a Codex row names its ChatGPT account by: the sha256 of the lowercased account id (a UUID).
    Never the id itself, the token or an email — the ledger is read by every tool that reads a login's state, and the
    fingerprint is the same one-way label however many logins hold the account's sign-in."""
    return hashlib.sha256(account_id.strip().lower().encode("ascii")).hexdigest()[:ACCOUNT_FINGERPRINT_LEN]


# Past a double's exact integers a count is not a measurement, and equivalent() would overflow on it.
MAX_COUNT = 2 ** 53
LOCK_WAIT_S = 5


def count(v: Any) -> int | None:
    """A token count as a row holds it: a non-negative int below MAX_COUNT, else unknown."""
    return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < MAX_COUNT else None


def rows(file: str) -> tuple[list[dict], int]:
    """(the rows a reader counts, lines it could not use). Absent file: no
    rows, none skipped; a file that exists and cannot be read raises OSError — no rows
    is a fact about the ledger, not about this read. A line that is not a JSON object of schema_version 1
    is skipped and counted, never guessed at. A Claude subagent stopped
    twice has two rows, the later cumulative: only the last per
    (session_id, agent_id) is kept (the hook's contract). A Claude row with
    either id unknown cannot be paired, so it stays; codex rows are one per
    review run and never paired."""
    try:
        with open(file, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().split("\n")
    except FileNotFoundError:
        return [], 0
    kept: list[dict] = []
    last: dict[tuple, int] = {}
    skipped = 0
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except (ValueError, RecursionError):   # a line nested past the parser's stack is a bad line
            skipped += 1
            continue
        if not isinstance(row, dict) or row.get("schema_version") != SCHEMA_VERSION:
            skipped += 1
            continue
        key = (row.get("session_id"), row.get("agent_id"))
        if row.get("engine") == "claude" and all(isinstance(k, str) for k in key):
            if key in last:
                kept[last[key]] = row
                continue
            last[key] = len(kept)
        kept.append(row)
    return kept, skipped


def _zoned(ts: str) -> bool:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).tzinfo is not None
    except ValueError:
        return False


def dispatch_header(brief: str) -> tuple[str, dict]:
    """("dispatch", the header's fields in their shapes) when the brief's
    first fenced block is the dispatch header; ("invalid-header", {}) when
    that block's body is not a JSON object; ("inferred", {}) when the brief
    has no header. The header's own `engine` is not copied: a row's engine
    is the one that ran."""
    opening = FENCE.search(brief)
    if not opening or opening.group(2) != HEADER_INFO:
        return "inferred", {}
    fence = opening.group(1)
    close = re.compile(rf"^{re.escape(fence[0])}{{{len(fence)},}}[ \t]*$", re.MULTILINE).search(brief, opening.end())
    try:
        doc = json.loads(brief[opening.end():close.start()]) if close else None
    except ValueError:
        doc = None
    if not isinstance(doc, dict):
        return "invalid-header", {}
    out: dict = {}
    for k in HEADER_IDENT:
        if isinstance(doc.get(k), str) and IDENT.fullmatch(doc[k]):
            out[k] = doc[k]
    # The header writes the mode as `evidence_mode` (review_brief.dispatch_header); the row's v1 key is `evidence`.
    if doc.get("evidence_mode") in EVIDENCE:
        out["evidence"] = doc["evidence_mode"]
    if isinstance(doc.get("started_at"), str) and len(doc["started_at"]) <= 40 and _zoned(doc["started_at"]):
        out["started_at"] = doc["started_at"]
    for k in HEADER_INT:
        if count(doc.get(k)) is not None:
            out[k] = doc[k]
    for k in HEADER_SHA:
        if isinstance(doc.get(k), str) and SHA.fullmatch(doc[k]):
            out[k] = doc[k]
    m = REPO.fullmatch(doc["repository"]) if isinstance(doc.get("repository"), str) else None
    if m:
        out["repository"] = m.group(1).lower()
    return "dispatch", out
