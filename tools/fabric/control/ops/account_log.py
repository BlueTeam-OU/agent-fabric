"""tools/fabric/control/ops/account_log.py — which provider account a login was signed in to, and since when (j224).

One file in the login's own state directory, <state>/claude-account-log.jsonl: append-only, one object a line
{"at": <UTC ISO ms>, "account": <label>}, mode 0600. A line is added when an identity read finds the account
differs from the log's last line, so `at` is when this daemon FIRST SAW the account, never when the login moved:
a request made between the move and the first look is attributed to the account before it. That is the log's
limit, said where the numbers are read (the tokens op's `account_log`); a clock the log does not reach back to is
`unknown`, never the account in use now.

A label is a fingerprint, never a token or an address: `setup-token:<sha256 of the token, 12 hex>` for a login on a
template's setup-token (what `fabric-accounts templates` maps to an account), `sign-in:<sha256 of the e-mail, 12 hex>`
for a login on its own /login. An identity that cannot be read adds nothing: unknown is not a change of account.
"""
from __future__ import annotations

import bisect
import json
import os
import re
import stat
import time
from typing import Callable

from . import util
from gzcoord.inbox_parts.tokens import synced_var  # noqa: E402 — util puts tools/fabric on sys.path

FILE = "claude-account-log.jsonl"
UNKNOWN = "unknown"
# A log that outgrew this is read from its end: lines are ~90 bytes and one is added per move of account.
READ_BYTES = 1 << 20
# What label() makes, and nothing else: a line holding any other text is not this module's and never reaches a reply.
LABEL = re.compile(r"(?:setup-token|sign-in):[0-9a-f]{12}")
# A time this log can hold: the epoch to the end of 2099. date_parse_ms accepts any parseable stamp, and one outside the years
# datetime prints (0001-01-01 in a zone east of UTC) makes iso_ms raise, which would fail the whole tokens section.
AT_RANGE = (0, 4102444800000.0)


def label(home: str | None = None) -> str | None:
    """The account label of the login whose home this is, as identity() resolves it: a synced setup-token
    outranks the login's own sign-in, whose file keeps naming its old account."""
    home = os.path.expanduser("~") if home is None else home
    template = synced_var("CLAUDE_CODE_OAUTH_TOKEN", home)
    if template:
        return f"setup-token:{util.sha12(template)}"
    cfg = util.read_json(os.path.join(home, ".claude.json"))
    own = cfg.get("oauthAccount") if isinstance(cfg, dict) else None
    email = own.get("emailAddress") if isinstance(own, dict) else None
    return f"sign-in:{util.sha12(email)}" if isinstance(email, str) and email else None


def read(state: str) -> list[tuple[float, str]] | None:
    """The log as (epoch ms, label) in file order, which is the order the lines were appended in; [] when there is none, None
    when it cannot be read. A line that is not an object with both keys, or whose time does not parse or is outside AT_RANGE,
    is skipped. File order, not time order, is what observe() compares with: after the clock stepped back the newest time is
    not the last line written."""
    try:
        # As opsutil.read_json opens: no final symlink followed, and a FIFO no writer holds must not hold this read (every
        # section of a status reply waits on the slowest).
        fd = os.open(os.path.join(state, FILE), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as fh:
            if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
                return None
            size = os.fstat(fh.fileno()).st_size
            fh.seek(max(0, size - READ_BYTES))
            raw = fh.read()
    except FileNotFoundError:
        return []
    except OSError:
        return None
    lines = raw.decode("utf-8", "replace").split("\n")
    if size > READ_BYTES:
        lines = lines[1:]   # the first may be cut
    out: list[tuple[float, str]] = []
    for text in lines:
        try:
            d = util.loads(text)
        except ValueError:
            continue
        at = util.date_parse_ms(d.get("at")) if isinstance(d, dict) else None
        acct = d.get("account") if isinstance(d, dict) else None
        if at is not None and AT_RANGE[0] <= at <= AT_RANGE[1] and isinstance(acct, str) and LABEL.fullmatch(acct):
            out.append((at, acct))
    return out


def observe(state: str, home: str | None = None, now_ms: float | None = None) -> bool:
    """Append the current account when it is not the log's last. True when a line was added. Never raises for a
    file it cannot write: the read that asked is not made to fail by its own bookkeeping."""
    current = label(home)
    now_ms = time.time() * 1000 if now_ms is None else now_ms
    if current is None or not AT_RANGE[0] <= now_ms <= AT_RANGE[1]:
        return False   # a line read() would refuse is not written: a clock in 2100 or garbage would append on every read
    entries = read(state)
    if entries is None or (entries and entries[-1][1] == current):
        return False
    at = util.iso_ms(now_ms)
    data = (json.dumps({"at": at, "account": current}, separators=(",", ":")) + "\n").encode("utf-8")
    try:
        os.makedirs(state, mode=0o700, exist_ok=True)
        fd = os.open(os.path.join(state, FILE), os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            os.write(fd, data)
        finally:
            os.close(fd)
    except OSError:
        return False
    return True


def account_at(entries: list[tuple[float, str]] | None) -> Callable[[float], str]:
    """ts (epoch ms) -> the account signed in then: the last line at or before ts, `unknown` before the first line or when the
    log could not be read. The lines are walked in the order they were written and each time is raised to the one before it: a
    clock that ran fast and was corrected leaves a line from the future, and the line written after it (the login's move) governs
    from the fast stamp on, not the account the login has left. The window between the corrected stamp and the fast one holds
    stamps of both clocks, which no line can tell apart: it is `unknown`, whatever line stands before it."""
    seq: list[tuple[float, str]] = []
    skew: list[tuple[float, float]] = []
    for t, acct in entries or []:
        if seq and t < seq[-1][0]:
            skew.append((t, seq[-1][0]))
            t = seq[-1][0]
        seq.append((t, acct))
    times = [t for t, _ in seq]

    def at(ts: float) -> str:
        if any(lo <= ts < hi for lo, hi in skew):
            return UNKNOWN
        i = bisect.bisect_right(times, ts)
        return seq[i - 1][1] if i else UNKNOWN
    return at
