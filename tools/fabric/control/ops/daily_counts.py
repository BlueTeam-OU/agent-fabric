"""tools/fabric/control/ops/daily_counts.py — the `activity` op: per UTC day, COUNTS of what only the login itself holds
(its session transcripts, its dispatch ledger, its job list, its GZCoord logs). The owner's request (2026-12-21):
statistics of agents' activity, read through the control plane. A part of the ops package, whose __init__.py is the
contract every extractor here keeps.

What leaves the account is a number per day and field, never a text, a path, a message id or a body: the account is a
twelve-hex fingerprint, as the identity section's. A field whose source cannot be read is the string "unknown", never 0
(a count of nothing is a fact about the login; a count of what could not be read is not): the transcript fields share
one source, so one unreadable file makes them all unknown; an append-only log that does not exist yet is no rows, an
absent job list or state directory is unknown.

What is NOT counted here, on purpose: pull requests, commits and review rounds (derived from git and GitHub), and the
tokens of a day, which `tokens` owns.

Known limit, not hidden: the harness deletes old transcripts, and every log begins when its writer did, so a day before
a source began reads 0, not unknown — the window the caller asks for should lie inside what the login has kept."""
from __future__ import annotations

import errno
import math
import os
import re
import time
from datetime import datetime, timezone
from typing import Any

import ledger  # noqa: E402 — util puts tools/fabric on sys.path
from . import util

ACTIVITY_DAYS = 7
UNKNOWN = "unknown"

# The classes the dispatch guard knows (CLAUDE.md "Subagents") and the two harness types a dispatch also names; any other
# agent type, or none, is `other`.
DISPATCH_CLASSES = ("code-low", "code-medium", "code-high", "code-plan", "code-review", "Explore", "fork")

# The job log's states, under the names the owner asked for.
JOB_TRANSITIONS = {"queued": "added", "active": "started", "blocked": "blocked", "delivered": "delivered", "done": "done"}
JOB_KEYS = tuple(JOB_TRANSITIONS.values())

SENT_FILE = "gzcoord-sent.jsonl"
ARRIVALS_FILE = "gzcoord-arrivals.jsonl"
JOBS_FILE = "jobs.json"
DAY_MS = 86400000


def day_of(ms: float) -> str:
    return datetime.fromtimestamp(ms // 1000, timezone.utc).strftime("%Y-%m-%d")


def window(days: float, now: float) -> tuple[list[str], float]:
    """The UTC days the answer covers, oldest first, today last and partial, and the epoch ms its first day begins at.
    A fraction of a day is a whole day: a day is the unit a count is kept in."""
    n = max(1, math.ceil(days))
    today = int(now // DAY_MS)
    return [day_of((today - i) * DAY_MS) for i in range(n - 1, -1, -1)], float((today - n + 1) * DAY_MS)


def _zeros(names: tuple[str, ...]) -> dict[str, int]:
    return {k: 0 for k in names}


class Counts:
    """One source's per-day tallies; `days` is None when the source could not be read."""

    def __init__(self, days: list[str]) -> None:
        self.days = days
        self.rows: dict[str, dict[str, Any]] = {d: {} for d in days}

    def bump(self, day: str, key: str, by: int = 1) -> None:
        if day in self.rows:
            self.rows[day][key] = self.rows[day].get(key, 0) + by


def _in_window(ts: float | None, lo: float, hi: float) -> bool:
    return ts is not None and lo <= ts <= hi


def _listdir(path: str) -> list[str] | None:
    """The sorted names in `path`; [] when it is gone or is no directory (the harness's cleanup, or a stray file); None
    when it exists and cannot be listed. usage.transcripts skips every OSError, which would read as a smaller count here."""
    try:
        return sorted(os.listdir(path))
    except OSError as exc:
        return [] if exc.errno in (errno.ENOENT, errno.ENOTDIR) else None


def _transcript_files(root: str) -> list[tuple[str, str]] | None:
    """(path, "session"|"subagent") of every transcript under `root`; None when a directory that exists cannot be listed.
    A root that cannot be listed, a missing one included, is unknown, as for `tokens`."""
    files: list[tuple[str, str]] = []
    try:
        projects = sorted(os.listdir(root))
    except OSError:
        return None
    for d in projects:
        directory = os.path.join(root, d)
        names = _listdir(directory)
        if names is None:
            return None
        for n in names:
            if n.endswith(".jsonl"):
                files.append((os.path.join(directory, n), "session"))
                continue
            subs = _listdir(os.path.join(directory, n, "subagents"))
            if subs is None:
                return None
            files.extend((os.path.join(directory, n, "subagents", a), "subagent") for a in subs if re.fullmatch(r"agent-.*\.jsonl", a))
    return files


def transcript_counts(home: str, days: list[str], lo: float, hi: float) -> dict[str, dict[str, int]] | None:
    """sessions, active_hours, compactions, usage_limit, overloaded per day, from every session and subagent transcript;
    None when the transcripts cannot be read (the directory is unlistable, or a file that exists could not be read)."""
    files = _transcript_files(os.path.join(home, ".claude", "projects"))
    if files is None:
        return None
    c = Counts(days)
    requests: set[str] = set()
    hours: set[tuple[str, int]] = set()
    uuids: set[str] = set()
    for path, kind in files:
        try:
            if os.stat(path).st_mtime * 1000 < lo:
                continue   # last written before the window: it holds nothing inside it
            with open(path, encoding="utf-8", errors="replace") as fh:
                body = fh.read()
        except FileNotFoundError:
            continue   # the harness's own cleanup between the listing and the open
        except OSError:
            return None
        stem = os.path.basename(path)[:-len(".jsonl")]
        own_start: float | None = None
        any_start: float | None = None
        for line in body.split("\n"):
            wants_start = kind == "session" and own_start is None
            is_compact = '"compact_boundary"' in line
            is_error = '"isApiErrorMessage"' in line
            is_request = '"assistant"' in line and '"usage"' in line
            if not (wants_start or is_compact or is_error or is_request):
                continue
            try:
                d = util.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            ts = util.date_parse_ms(d.get("timestamp"))
            if ts is None:
                continue
            if wants_start:
                any_start = ts if any_start is None else any_start
                if d.get("sessionId") == stem:
                    own_start = ts
            uuid = d.get("uuid")
            if is_compact and d.get("type") == "system" and d.get("subtype") == "compact_boundary" and _in_window(ts, lo, hi):
                if isinstance(uuid, str) and uuid not in uuids:
                    uuids.add(uuid)
                    c.bump(day_of(ts), "compactions")
            elif is_error and d.get("isApiErrorMessage") is True and _in_window(ts, lo, hi):
                # A retry is a line of its own: one refusal is one uuid. The usage limit is the harness's `apiError`; a
                # 429 of another kind (a per-minute rate limit) is not a usage limit.
                field = ("usage_limit" if d.get("apiError") == "usage_limit_reached"
                         else "overloaded" if d.get("apiErrorStatus") in (529, "529") or d.get("apiErrorType") == "overloaded_error"
                         else None)
                if field and isinstance(uuid, str) and uuid not in uuids:
                    uuids.add(uuid)
                    c.bump(day_of(ts), field)
            elif is_request and d.get("type") == "assistant" and _in_window(ts, lo, hi):
                m = d.get("message")
                if not (isinstance(m, dict) and isinstance(m.get("usage"), dict)):
                    continue
                model = m.get("model")
                key = d.get("requestId") or m.get("id")
                # <synthetic> is the harness's own message, no request; a streamed answer is several lines of one key
                if not isinstance(model, str) or model.startswith("<") or not isinstance(key, str) or not key or key in requests:
                    continue
                requests.add(key)
                hours.add((day_of(ts), int(ts // 3600000) % 24))
        start = own_start if own_start is not None else any_start
        if kind == "session" and _in_window(start, lo, hi):
            c.bump(day_of(start), "sessions")   # type: ignore[arg-type]  # _in_window proved it is not None
    for day, _hour in hours:
        c.bump(day, "active_hours")
    return {d: {k: c.rows[d].get(k, 0) for k in ("sessions", "active_hours", "compactions", "usage_limit", "overloaded")} for d in days}


def dispatch_counts(state: str, days: list[str], lo: float, hi: float) -> dict[str, dict[str, int]] | None:
    """Subagent dispatches per day by class, from the Claude rows of the dispatch ledger (a Codex review run is no
    subagent). A day is the row's started_at. None when the ledger exists and cannot be read."""
    try:
        rows, _skipped = ledger.rows(os.path.join(state, ledger.FILE))
    except OSError:
        return None
    out = {d: _zeros(DISPATCH_CLASSES + ("other",)) for d in days}
    for row in rows:
        if row.get("engine") != "claude":
            continue
        ts = util.date_parse_ms(row.get("started_at"))
        if not _in_window(ts, lo, hi):
            continue
        kind = row.get("agent_type")
        out[day_of(ts)][kind if isinstance(kind, str) and kind in DISPATCH_CLASSES else "other"] += 1   # type: ignore[arg-type]
    return out


def job_counts(state: str, days: list[str], lo: float, hi: float) -> dict[str, dict[str, int]] | None:
    """Job transitions per day: every entry of every job's log whose state is one the owner named. None when the job
    list is absent or is not a job list."""
    doc = util.read_json(os.path.join(state, JOBS_FILE))
    jobs = doc.get("jobs") if isinstance(doc, dict) else None
    if not isinstance(jobs, list):
        return None
    out = {d: _zeros(JOB_KEYS) for d in days}
    for job in jobs:
        for entry in (job.get("log") if isinstance(job, dict) and isinstance(job.get("log"), list) else []):
            name = JOB_TRANSITIONS.get(entry.get("state")) if isinstance(entry, dict) and isinstance(entry.get("state"), str) else None
            ts = util.date_parse_ms(entry.get("at")) if name else None
            if name and _in_window(ts, lo, hi):
                out[day_of(ts)][name] += 1   # type: ignore[arg-type]
    return out


def _jsonl(path: str) -> list[dict] | None:
    """The object lines of an append-only log; [] when it does not exist yet, None when it exists and cannot be read.
    A line that is not an object is skipped, as every reader of these logs does."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().split("\n")
    except FileNotFoundError:
        return []
    except OSError:
        return None
    rows = []
    for line in lines:
        try:
            d = util.loads(line) if line.strip() else None
        except ValueError:
            continue
        if isinstance(d, dict):
            rows.append(d)
    return rows


def message_counts(state: str, days: list[str], lo: float, hi: float) -> dict[str, dict[str, int]] | None:
    """Messages sent and received per day, each by distinct message id: sent from the sender log (a line names its id in
    `id`, or in `spent` where the relay had not taken it: the carrier-era shape of 2026-11-18..27), on the day of the id's
    first line; received from the arrival log, where a copy was verified, on the day the first such copy came."""
    sent = _jsonl(os.path.join(state, SENT_FILE))
    arrived = _jsonl(os.path.join(state, ARRIVALS_FILE))
    if sent is None or arrived is None:
        return None
    out = {d: {"sent": 0, "received": 0} for d in days}
    sent_first: dict[str, float] = {}
    for row in sent:
        ts = util.date_parse_ms(row.get("at"))
        mid = row.get("id") if isinstance(row.get("id"), str) else row.get("spent")
        if isinstance(mid, str) and ts is not None and (mid not in sent_first or ts < sent_first[mid]):
            sent_first[mid] = ts
    for ts in sent_first.values():
        if _in_window(ts, lo, hi):
            out[day_of(ts)]["sent"] += 1
    first: dict[str, float] = {}
    for row in arrived:
        ts = util.date_parse_ms(row.get("t"))
        mid = row.get("mid")
        if row.get("verdict") == "ok" and isinstance(mid, str) and ts is not None and (mid not in first or ts < first[mid]):
            first[mid] = ts
    for ts in first.values():
        if _in_window(ts, lo, hi):
            out[day_of(ts)]["received"] += 1
    return out


def account_fingerprint(ident: Any) -> dict:
    """The Claude account the login runs on NOW, as a fingerprint (the identity section's token fingerprint, or the
    sign-in's email hashed). The account of each past day is the account log's (not landed): until then every day is
    stamped with the current one and the answer says so (`basis`)."""
    acct = ident.get("claude_account") if isinstance(ident, dict) else None
    if isinstance(acct, dict) and isinstance(acct.get("token_sha256_12"), str):
        return {"fingerprint": acct["token_sha256_12"], "basis": "current"}
    if isinstance(acct, dict) and isinstance(acct.get("email"), str) and acct["email"]:
        return {"fingerprint": util.sha12(acct["email"]), "basis": "current"}
    return {"fingerprint": UNKNOWN, "basis": "current"}


def daily_activity(home: str | None = None, days: float = ACTIVITY_DAYS, now: float | None = None, state: str | None = None,
             ident: Any = None) -> dict:
    """The per-day counts. Without `state` (the login's state directory) only the transcripts are read, as `tokens`
    reads no ledger without one: a caller that names no state directory is not handed whatever the account running it
    has, and the fields that live there are unknown."""
    home = os.path.expanduser("~") if home is None else home
    now = time.time() * 1000 if now is None else now
    day_list, lo = window(days, now)
    sources: dict[str, dict[str, dict[str, Any]] | None] = {"transcripts": transcript_counts(home, day_list, lo, now)}
    state_ok = state is not None and os.path.isdir(state)
    for name, fn in (("ledger", dispatch_counts), ("jobs", job_counts), ("messages", message_counts)):
        sources[name] = fn(state, day_list, lo, now) if state_ok else None   # type: ignore[arg-type]
    by_day: dict[str, dict[str, Any]] = {}
    for day in day_list:
        t, led, jobs, msg = (sources[k][day] if sources[k] is not None else None for k in ("transcripts", "ledger", "jobs", "messages"))  # type: ignore[index]
        by_day[day] = {
            "sessions": t["sessions"] if t else UNKNOWN,
            "active_hours": t["active_hours"] if t else UNKNOWN,
            "compactions": t["compactions"] if t else UNKNOWN,
            "dispatches": led if led else UNKNOWN,
            "usage_limit": t["usage_limit"] if t else UNKNOWN,
            "overloaded": t["overloaded"] if t else UNKNOWN,
            "jobs": jobs if jobs else UNKNOWN,
            "messages": msg if msg else UNKNOWN,
        }
    return {"status": "ok", "days": len(day_list), "from": day_list[0], "to": day_list[-1],
            "account": account_fingerprint(ident),
            "sources": {k: "ok" if v is not None else UNKNOWN for k, v in sources.items()},
            "by_day": by_day}
