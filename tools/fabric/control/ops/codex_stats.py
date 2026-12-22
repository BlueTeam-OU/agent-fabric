"""tools/fabric/control/ops/codex_stats.py — the tokens op's `codex` provider path (j1606c): what Codex spent,
per ChatGPT account, per UTC day, per model. A part of the ops package (usage.tokens() calls it).

Two sources, disjoint by construction, each attributed to an account as a 12-hex fingerprint
(ledger.account_fingerprint) — never the account id, a token or an email:

  the dispatch ledger   a Codex review run's row (review_codex.py) carries `account`; a row written before that
                        field existed has none and reads `unknown`. One row is one run: it counts one request.
  Codex session logs    a login bound to Codex keeps ~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl (a session it
                        archives moves to ~/.codex/archived_sessions, read the same way); a review's
                        scratch CODEX_HOME is deleted with the review, so a review is never in both. The log
                        names no account: the sign-in beside it (~/.codex/auth.json, read for its account id only)
                        does, and a login with none reads `unknown`.

UNVERIFIED against a live Codex (codex-cli 0.162.1 here, no sign-in on the login that wrote this): the log's event
shapes below are the CLI's as documented by its source, pinned by tests/test_codex_stats.py's fixtures. A file or
event that does not have them is skipped and counted (`skipped`), never read as zero:
  {"timestamp": ISO, "type": "turn_context", "payload": {"model": str}}
  {"timestamp": ISO, "type": "event_msg", "payload": {"type": "token_count",
     "info": {"total_token_usage": {...}, "last_token_usage": {input_tokens, cached_input_tokens, output_tokens,
              reasoning_output_tokens, total_tokens}} | null,
     "rate_limits": {"primary"|"secondary": {used_percent, window_minutes, resets_at (epoch s)}} | null}}
The CLI emits a token_count again with an unchanged total (a rate-limit refresh): only an event that moves
total_token_usage.total_tokens is a request. Codex's input_tokens includes its cached tokens (the Responses API's
usage; review_codex.ledger_row says the same), so `input` here is the remainder and there is no cache write.

Counts only: no prompt, answer or path leaves this module.
"""
from __future__ import annotations

import datetime
import os
import re
import stat
from typing import Any

import chatgpt_signin  # noqa: E402 — util puts tools/fabric on sys.path
import ledger  # noqa: E402
from . import util
from gzcoord import jsvalues as js  # noqa: E402

COUNTS = ("requests", "input", "cache_write", "cache_read", "output")
UNKNOWN = "unknown"
FINGERPRINT = re.compile(r"[0-9a-f]{%d}" % ledger.ACCOUNT_FINGERPRINT_LEN)
MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}")
# A window is told by its length, not its name: Codex calls them primary and secondary whichever plan reports.
FIVE_HOUR_MIN, SEVEN_DAY_MIN = 300, 10080
MAX_LOG_BYTES = 64 * 1024 * 1024
MAX_DEPTH = 4


def day_of(ms: float) -> str:
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime("%Y-%m-%d")


def _blank() -> dict[str, int]:
    return {k: 0 for k in COUNTS}


class Tally:
    """account -> day -> model -> counts. `unknown` counts the requests whose counts the source did not report: they
    are in `requests` and in no sum, since unknown is not 0."""

    def __init__(self) -> None:
        self.accounts: dict[str, dict[str, Any]] = {}
        self.skipped = 0

    def _account(self, account: str) -> dict[str, Any]:
        return self.accounts.setdefault(account, {"days": {}, "total": _blank(), "unknown": 0,
                                                  "sources": {"ledger": 0, "sessions": 0}})

    def add(self, source: str, account: str | None, ms: float, model: str | None,
            counts: dict[str, int | None] | None) -> None:
        """One request. `counts` None, or without input or output, is a request of unknown cost."""
        name = account if isinstance(account, str) and FINGERPRINT.fullmatch(account) else UNKNOWN
        a = self._account(name)
        cell = a["days"].setdefault(day_of(ms), {}).setdefault(
            model if isinstance(model, str) and MODEL.fullmatch(model) else UNKNOWN, {**_blank(), "unknown": 0})
        a["sources"][source] += 1
        cell["requests"] += 1
        a["total"]["requests"] += 1
        if counts is None or counts.get("input") is None or counts.get("output") is None:
            cell["unknown"] += 1
            a["unknown"] += 1
            return
        for k in COUNTS[1:]:
            v = counts.get(k) or 0
            cell[k] += v
            a["total"][k] += v

    def result(self, days: float) -> dict:
        if not self.accounts:
            return {"status": "no-records", "days": days, **({"skipped": self.skipped} if self.skipped else {})}
        total = {**_blank(), "unknown": sum(a["unknown"] for a in self.accounts.values())}
        for a in self.accounts.values():
            for k in COUNTS:
                total[k] += a["total"][k]
        accounts = {k: self.accounts[k] for k in sorted(self.accounts, key=lambda n: (n == UNKNOWN, n))}
        for a in accounts.values():
            a["days"] = {d: dict(sorted(a["days"][d].items())) for d in sorted(a["days"])}
        return {"status": "ok", "days": days, "accounts": accounts, "total": total, "skipped": self.skipped}


def _count(v: Any) -> int | None:
    return ledger.count(v)


def session_account(home: str) -> tuple[str, float] | None:
    """(the fingerprint of the ChatGPT account the login's own Codex is signed in to, when that sign-in's file was
    last written in ms), None when it has no sign-in or one this module cannot read.

    A rollout names no account, so the sign-in vouches only for what it can have seen: events at or after the
    file's mtime. Earlier ones may be another account's (a `codex logout` and `login` between) and read `unknown`;
    a token refresh rewrites the file too, which errs the same way, toward unknown and never toward a wrong account.
    Only the account id is kept of the file (it holds a refresh token): ADR-053 rule 3 keeps `~/.codex` from the
    review engine, and this read is the tokens op's, which is raised in the PR as the rule's owner's to scope."""
    path = os.path.join(home, ".codex")
    try:
        _access, account, _exp = chatgpt_signin.read_signin(path)
        mtime = os.stat(os.path.join(path, "auth.json")).st_mtime * 1000
    except (chatgpt_signin.Refused, OSError):
        return None
    return ledger.account_fingerprint(account), mtime


def session_logs(root: str, unreadable: list[str]) -> list[str] | None:
    """Every rollout-*.jsonl under `root` (sessions/YYYY/MM/DD, and archived_sessions, where Codex moves a session it
    archives: its spend stays in the window), sorted; None when `root` cannot be listed. A directory below it that
    cannot be listed is appended to `unreadable`: it is said (skipped), never read as an empty day."""
    try:
        os.listdir(root)
    except FileNotFoundError:
        return None   # no such directory: this login has no such Codex data
    except OSError:
        unreadable.append(root)   # there (or behind a directory that cannot be searched) and not listable: said
        return None
    files: list[str] = []
    for dirpath, dirnames, names in os.walk(root, onerror=lambda e: unreadable.append(str(e.filename))):
        if dirpath[len(root):].count(os.sep) >= MAX_DEPTH:
            dirnames[:] = []   # Codex nests three deep (YYYY/MM/DD); anything deeper is not a rollout this module knows
        files.extend(os.path.join(dirpath, n) for n in names if re.fullmatch(r"rollout-.*\.jsonl", n))
    return sorted(files)


def _window(w: Any, now_s: float) -> dict | None:
    if not isinstance(w, dict):
        return None
    minutes, used, reset = w.get("window_minutes"), w.get("used_percent"), w.get("resets_at")
    if isinstance(minutes, bool) or not isinstance(minutes, (int, float)):
        return None
    ok = isinstance(reset, (int, float)) and not isinstance(reset, bool)
    # A window that has reset since the event was written says nothing of the one running now: unknown, not the old figure.
    live = ok and reset > now_s and isinstance(used, (int, float)) and not isinstance(used, bool)
    try:
        resets_at = util.iso_ms(reset * 1000) if ok else None
    except (OverflowError, OSError, ValueError):
        resets_at = None   # a time no calendar holds (1e15, 1e400) is unknown, never an exception out of the op
    return {"minutes": minutes, "utilization": used if live else None, "resets_at": resets_at}


def read_session_logs(tally: Tally, home: str, since: float, now: float) -> dict | None:
    """Add the login's Codex sessions' requests in [since, now] (ms) to `tally`; returns its usage windows
    ({status, as_of, five_hour, seven_day}: the newest rate_limits seen), None with no session log at all."""
    unreadable: list[str] = []
    files: list[str] = []
    for name in ("sessions", "archived_sessions"):
        root = os.path.join(home, ".codex", name)
        found = session_logs(root, unreadable)
        if found is not None:
            files.extend(found)
    tally.skipped += len(unreadable)
    if not files:
        return None
    signin = session_account(home)

    def vouched(ts: float) -> str | None:
        return signin[0] if signin and ts >= signin[1] else None
    newest: tuple[float, dict] | None = None
    for f in files:
        try:
            # A FIFO or a device named rollout-*.jsonl would block the op in open() or read(): only a regular file is
            # opened, without waiting (O_NONBLOCK) and without following a link, and what the descriptor is is asked of
            # the descriptor, not of the path it was listed under.
            fd = os.open(f, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as fh:
                st = os.fstat(fh.fileno())
                if not stat.S_ISREG(st.st_mode):
                    tally.skipped += 1
                    continue
                if st.st_mtime * 1000 < since:
                    continue
                body = fh.read(MAX_LOG_BYTES + 1)
        except OSError:
            tally.skipped += 1
            continue
        if len(body) > MAX_LOG_BYTES:
            tally.skipped += 1
            continue
        model: str | None = None
        last_total: int | None = None
        for line in body.decode("utf-8", "replace").split("\n"):
            if '"turn_context"' not in line and '"token_count"' not in line:
                continue
            try:
                ev = util.loads(line)
            except ValueError:
                tally.skipped += 1
                continue
            payload = js.get(ev, "payload")
            if not isinstance(payload, dict):
                tally.skipped += 1
                continue
            if js.get(ev, "type") == "turn_context":
                m = payload.get("model")
                model = m if isinstance(m, str) else None
                continue
            if js.get(ev, "type") != "event_msg" or payload.get("type") != "token_count":
                continue
            ts = util.date_parse_ms(js.get(ev, "timestamp"))
            if ts is None:
                tally.skipped += 1
                continue
            limits = payload.get("rate_limits")
            # An event dated after now (clock skew, a hostile line) cannot be the newest reading: it would pin the windows.
            if isinstance(limits, dict) and ts <= now and (newest is None or ts >= newest[0]):
                newest = (ts, limits)
            info = payload.get("info")
            total = (info.get("total_token_usage") or {}).get("total_tokens") if isinstance(info, dict) \
                and isinstance(info.get("total_token_usage"), dict) else None
            last = info.get("last_token_usage") if isinstance(info, dict) else None
            if info is None:
                continue   # no usage reported yet
            if _count(total) is None:
                tally.skipped += 1   # checked before the repeat: a file's first malformed event has total None == last_total None
                continue
            if total == last_total:
                continue   # the same total repeated (a rate-limit refresh)
            last_total = total   # the total moved: a request, whatever its own counts are worth
            if not since <= ts <= now:
                continue
            fields = {k: last.get(k) for k in ("input_tokens", "cached_input_tokens", "output_tokens")} if isinstance(last, dict) else {}
            if len(fields) < 3 or any(_count(v) is None for v in fields.values()) or fields["cached_input_tokens"] > fields["input_tokens"]:
                tally.add("sessions", vouched(ts), ts, model, None)
                continue
            tally.add("sessions", vouched(ts), ts, model,
                      {"input": fields["input_tokens"] - fields["cached_input_tokens"], "cache_read": fields["cached_input_tokens"],
                       "cache_write": 0, "output": fields["output_tokens"]})
    if newest is None:
        return {"status": "no-limits"}
    ts, limits = newest
    by_minutes = {w["minutes"]: w for w in (_window(limits.get(k), now / 1000) for k in ("primary", "secondary")) if w}
    out: dict[str, Any] = {"status": "ok", "as_of": util.iso_ms(ts), "account": vouched(ts),
                           "five_hour": by_minutes.get(FIVE_HOUR_MIN), "seven_day": by_minutes.get(SEVEN_DAY_MIN)}
    return out
