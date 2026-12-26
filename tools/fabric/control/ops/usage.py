"""tools/fabric/control/ops/usage.py — the Claude account's usage windows, the Claude accounts this login observes, and the tokens its own sessions spent.
A part of the ops package, whose __init__.py is the contract every
extractor here keeps."""
from __future__ import annotations

import bisect
import errno
import fcntl
import http.client
import json
import math
import os
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from . import account_log
import ledger  # noqa: E402 — util puts tools/fabric on sys.path
from . import util
from . import codex_stats
from gzcoord import gzmsg, jsvalues as js  # noqa: E402 — util puts tools/fabric on sys.path
from gzcoord.inbox_parts.tokens import synced_var  # noqa: E402

USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
MESSAGES_URL = "https://api.anthropic.com/v1/messages"
HTTP_TIMEOUT_S = 15

# A login on a template runs on its setup-token, which cannot read the
# usage endpoint (HTTP 403, user:inference only) — but every inference
# reply carries the account's windows in anthropic-ratelimit-unified-*
# headers (docs/live-checks/2026-10-08-usage-from-inference-headers.md).
# So the windows are read from one reply: the smallest model, one output
# token, against the account's own allowance. The model is a pinned id,
# not routing's: the probe must answer the same way whatever a class rides.
PROBE_MODEL = "claude-haiku-4-5-20251001"


@dataclass
class Response:
    """What an HTTP exchange answered: any status, 3xx and 4xx included.
    headers are looked up lower-cased."""
    status: int
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes = b""

    @property
    def ok(self) -> bool:
        return 200 <= self.status <= 299


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_a, **_k):  # noqa: ANN002 — the stdlib's signature
        return None   # a 3xx is then an answer that is not 2xx


# The token goes to api.anthropic.com and nowhere else: urllib, unlike the
# Node's fetch, would go through http_proxy/https_proxy from the
# environment and follow a redirect with the Authorization header to
# whatever host it names. A redirect is a failed read here.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


def http_fetch(url: str, method: str = "GET", headers: Mapping[str, str] | None = None, body: bytes | None = None,
               timeout: float = HTTP_TIMEOUT_S) -> Response:
    """One exchange. Raises OSError (URLError, a timeout) when there is no
    answer, and ValueError for a header http.client refuses — a value with
    a line break; neither message is ever put in a reply, since the
    header's would quote the token."""
    req = urllib.request.Request(url, data=body, method=method, headers=dict(headers or {}))
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return Response(r.status, {k.lower(): v for k, v in r.headers.items()}, r.read())
    except urllib.error.HTTPError as e:
        with e:
            return Response(e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.read())


Fetch = Callable[..., Response]


def windows_from_headers(get: Callable[[str], Any]) -> dict:
    """The headers give a fraction and epoch seconds; the windows are reported
    as the usage endpoint reports them, a percentage and an ISO time."""
    def num(h: str) -> float:
        # Number(null) is 0: an absent header must stay absent, never a reading of 0%.
        v = get(h)
        if not (isinstance(v, str) and gzmsg.js_trim(v) != ""):
            return float("nan")
        try:
            return js.number(v)
        except OverflowError:
            return float("nan")   # "0x" and 300 digits: Number() would say Infinity; either way, no reading

    def finite(x: float) -> bool:
        return x == x and x not in (float("inf"), float("-inf"))

    def percent(u: float) -> Any:
        # A header is the network's: a fraction that is negative, or that overflows once scaled, is no reading.
        if not finite(u) or u < 0:
            return None
        p = util.js_round(u * 1000) / 10
        return util.whole(p) if finite(p) else None

    def instant(r: float) -> str | None:
        # A time past the year 9999 is not a time (datetime refuses it): unknown, not a traceback.
        if not finite(r) or r <= 0:
            return None
        try:
            return util.iso_ms(r * 1000)
        except (ValueError, OverflowError, OSError):
            return None

    def win(k: str) -> dict | None:
        u = num(f"anthropic-ratelimit-unified-{k}-utilization")
        r = num(f"anthropic-ratelimit-unified-{k}-reset")
        status = get(f"anthropic-ratelimit-unified-{k}-status")
        if not finite(u) and not finite(r):
            return None
        out: dict[str, Any] = {"utilization": percent(u), "resets_at": instant(r)}
        if out["utilization"] is None and out["resets_at"] is None:
            return None   # a header that normalised to nothing (a negative fraction, a year past 9999) is no reading
        if isinstance(status, str) and re.fullmatch(r"[a-z_]{1,32}", status):
            out["status"] = status
        return out
    return {"five_hour": win("5h"), "seven_day": win("7d")}


def _probe_post(tok: str, fetch: Fetch, url: str) -> Response | None:
    """The one-token inference call; None when there is no answer. The
    exception is dropped, not kept: http.client's message for a refused
    header quotes the token."""
    try:
        return fetch(url, method="POST", timeout=HTTP_TIMEOUT_S,
                     headers={"Authorization": f"Bearer {tok}", "anthropic-beta": "oauth-2025-04-20",
                              "anthropic-version": "2023-06-01", "content-type": "application/json"},
                     body=json.dumps({"model": PROBE_MODEL, "max_tokens": 1,
                                      "messages": [{"role": "user", "content": "."}]}, separators=(",", ":")).encode())
    except (OSError, ValueError, http.client.HTTPException):
        return None


def _from_inference(tok: str, fetch: Fetch, url: str) -> dict:
    r = _probe_post(tok, fetch, url)
    if r is None:
        return {"status": "read-failed", "via": "setup-token"}
    # A full window answers 429 and still names its windows: that is a reading.
    w = windows_from_headers(lambda k: r.headers.get(k))
    if not w["five_hour"] and not w["seven_day"]:
        return {"status": "read-failed", "via": "setup-token", "http": r.status}
    return {"status": "ok", "via": "setup-token", **w, "subscription": None}


_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_WORD = re.compile(r"[a-z_]{1,64}")


def probe_account(tok: str, fetch: Fetch = http_fetch, url: str = MESSAGES_URL) -> dict:
    """What one inference reply says of its account beyond the windows: the
    organization and workspace ids and the overage state
    (docs/live-checks/2026-10-24-account-metadata-from-api.md). A header
    that is absent or not the shape of its field is None: unknown, never a
    default. {"status": "read-failed"} when there is no reading at all."""
    r = _probe_post(tok, fetch, url)
    if r is None:
        return {"status": "read-failed"}
    w = windows_from_headers(lambda k: r.headers.get(k))
    if not w["five_hour"] and not w["seven_day"]:
        return {"status": "read-failed", "http": r.status}

    def word(h: str, shape: re.Pattern[str]) -> str | None:
        v = r.headers.get(h)
        return v if isinstance(v, str) and shape.fullmatch(v) else None
    return {"status": "ok", **w,
            "organization_id": word("anthropic-organization-id", _ID), "workspace_id": word("anthropic-workspace-id", _ID),
            "overage": {"status": word("anthropic-ratelimit-unified-overage-status", _WORD),
                        "disabled_reason": word("anthropic-ratelimit-unified-overage-disabled-reason", _WORD)}}


def usage(home: str | None = None, fetch: Fetch = http_fetch, url: str = USAGE_URL, messages_url: str = MESSAGES_URL) -> dict:
    """The five-hour and seven-day windows, read with the account's own OAuth
    token, which goes into one header and nowhere else."""
    home = os.path.expanduser("~") if home is None else home
    setup = synced_var("CLAUDE_CODE_OAUTH_TOKEN", home)
    if setup:
        return _from_inference(setup, fetch, messages_url)
    creds = util.read_json(os.path.join(home, ".claude", ".credentials.json"))
    oauth = js.get(creds, "claudeAiOauth")
    tok = js.get(oauth, "accessToken")
    if not util.truthy(tok):
        return {"status": "no-credentials"}
    try:
        r = fetch(url, headers={"Authorization": f"Bearer {js.string(tok)}", "anthropic-beta": "oauth-2025-04-20"},
                  timeout=HTTP_TIMEOUT_S)
    except (OSError, ValueError, http.client.HTTPException):
        return {"status": "read-failed"}
    if not r.ok:
        return {"status": "read-failed", "http": r.status}
    try:
        u = util.loads(r.body)
    except ValueError:
        return {"status": "unreadable"}

    def win(w: Any) -> dict | None:
        if not isinstance(w, (dict, list)):
            return None
        return {"utilization": None if js.nullish(js.get(w, "utilization")) else w["utilization"],
                "resets_at": None if js.nullish(js.get(w, "resets_at")) else w["resets_at"]}
    sub = js.get(oauth, "subscriptionType")
    return {"status": "ok", "five_hour": win(js.get(u, "five_hour")), "seven_day": win(js.get(u, "seven_day")),
            "subscription": None if js.nullish(sub) else sub}


# THE CLAUDE ACCOUNTS this login observes: one Claude Code config
# directory per Claude account under accounts_dir(), each signed in once
# with /login and held by this observer alone — a refresh token has one
# holder, or the first refresh signs the others out. The fleet's working
# sessions run on each account's one-year setup-token, which is
# `user:inference` only: the usage endpoint refuses it, and usage() above
# reads its five-hour and seven-day windows from the headers of an
# inference call it pays for. A sign-in here reads the account's whole
# report, the per-model weekly meter included, with no model call
# (docs/adr/ADR-031-claude-accounts-assigned-applied-and-proved-by-signed-action.md).
#
# The read is the harness's own `/usage`, run headless: no model call
# (0 turns, $0), and it renews an expired 8-hour sign-in the official way
# — measured 2026-09-24 on 2.1.281 (docs/live-checks/2026-09-24-claude-
# accounts.md). Reimplementing the OAuth refresh here was the rejected
# alternative: it would present Claude Code's client id without being
# Claude Code. `claude auth status` is not a keep-alive: it starts a
# refresh, exits, and leaves a lock the next run trips on until the
# harness calls it stale (60 s).
STALE_EMPTY_S = 5
ACCOUNTS_TIMEOUT_MS = 120000

ACCOUNTS_MAX_BYTES = 4 * 1024 * 1024

ACCOUNT_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")


def accounts_dir(home: str | None = None, env: Mapping[str, str] | None = None) -> str:
    """Under the login's fabric state root, the same one runtime/identity.py
    resolves: AGENT_FABRIC_STATE_DIR when set, else the XDG default."""
    home = os.path.expanduser("~") if home is None else home
    env = os.environ if env is None else env
    if env.get("AGENT_FABRIC_STATE_DIR"):
        root = os.path.abspath(env["AGENT_FABRIC_STATE_DIR"])
    else:
        root = os.path.join(env.get("XDG_STATE_HOME") or os.path.join(home, ".local", "state"), "agent-fabric")
    return os.path.join(root, "accounts")


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True   # another login's process: alive
    except (OSError, OverflowError):
        return False
    return True


def take_read_lock(directory: str, pid: int | None = None) -> Callable[[], None] | None:
    """One reader per account across PROCESSES, not only inside the daemon: a
    person's `fabric-accounts read` beside the keeper would start a second
    harness on the same config directory, and the loser fails on the
    refresh lock. The lock is created complete — the pid written to a file
    of our own, then linked into place, EEXIST being the busy answer — so a
    held lock is never empty and a second reader cannot mistake a holder
    between create and write for a crash. A holder that is gone (a killed
    read) does not keep the account. A lock naming no positive pid is stale
    only once it is older than STALE_EMPTY_S: the Node wrote its lock in two
    steps, so a Node daemon beside this one can be between them. (The Node
    signalled pid 0 — its own process group — for an empty file and kept the
    account busy for good.) Raises OSError for a failure that is not the race."""
    pid = os.getpid() if pid is None else pid
    f = os.path.join(directory, ".fabric-read.lock")
    tmp = f"{f}.{os.getpid()}.{threading.get_ident()}.tmp"
    # The examine-and-take-over below is a read, a decision and an unlink: two
    # takers that both saw the same stale holder would each unlink, the second
    # deleting the lock the first had just installed, and both would read. The
    # guard is a kernel lock (flock), held for those few calls only, so it has
    # no stale owner to find; it serialises Python readers, threads included. A
    # Node daemon beside this one does not take it (its own takeover has the
    # same shape).
    guard = os.open(f"{f}.guard", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(guard, fcntl.LOCK_EX)
        return _take(f, tmp, pid)
    finally:
        os.close(guard)


def _take(f: str, tmp: str, pid: int) -> Callable[[], None] | None:
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(f"{pid}\n")
        for _ in range(2):
            try:
                os.link(tmp, f)
            except FileExistsError:
                try:
                    with open(f, encoding="utf-8", errors="replace") as fh:
                        text = fh.read().strip()
                    age = time.time() - os.stat(f).st_mtime
                except FileNotFoundError:
                    continue   # released between our attempt and this read: try again; anything else is loud
                holder = int(text) if text.isascii() and text.isdigit() else 0
                if holder > 0:
                    if _alive(holder) and holder != pid:
                        return None
                elif age < STALE_EMPTY_S:
                    return None
                try:
                    os.unlink(f)
                except OSError:
                    pass   # raced
                continue

            def release() -> None:
                # Only a lock that still names us: after a takeover the file is another reader's.
                try:
                    with open(f, encoding="utf-8", errors="replace") as fh:
                        if fh.read().strip() != str(pid):
                            return
                    os.unlink(f)
                except OSError:
                    pass   # gone
            return release
        return None
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def account_slugs(directory: str) -> list[str]:
    try:
        with os.scandir(directory) as it:
            return sorted(e.name for e in it if e.is_dir(follow_symlinks=False) and ACCOUNT_SLUG.fullmatch(e.name))
    except OSError:
        return []


def claude_bin(home: str | None = None) -> str:
    home = os.path.expanduser("~") if home is None else home
    own = os.path.join(home, ".local", "bin", "claude")
    return own if os.path.exists(own) else "claude"


def parse_usage_report(stdout: str) -> dict:
    """The /usage events, reduced to fixed keys. `limits` are the server's
    meters in its order: session, weekly_all, weekly_scoped (per model)."""
    try:
        events = util.loads(stdout)
    except ValueError:
        return {"status": "unreadable"}
    if not isinstance(events, list):
        return {"status": "unreadable"}
    result = next((e for e in events if js.get(e, "type") == "result"), None)
    holder = next((e for e in events if util.truthy(js.get(e, "usage_report"))), None)
    report = js.get(holder, "usage_report")
    if util.truthy(js.get(result, "is_error")):
        res = js.get(result, "result")
        return {"status": "failed", "error": ("" if js.nullish(res) else js.string(res))[:200]}
    limits = js.get(js.get(report, "rate_limits"), "limits")
    if not isinstance(limits, list):
        return {"status": "no-report"}

    def val(v: Any) -> Any:
        return None if js.nullish(v) else v
    return {"status": "ok", "limits": [
        {"kind": val(js.get(lim, "kind")), "group": val(js.get(lim, "group")),
         "percent": lim["percent"] if isinstance(js.get(lim, "percent"), (int, float)) and not isinstance(lim["percent"], bool) else None,
         "resets_at": val(js.get(lim, "resets_at")),
         "model": val(js.get(js.get(js.get(lim, "scope"), "model"), "display_name"))} for lim in limits]}


def read_account(directory: str, home: str | None = None, run: Callable[..., Any] = util.run_bounded,
                 bin: str | None = None, now: Callable[[], float] = lambda: time.time() * 1000,  # noqa: A002
                 timeout_ms: int = ACCOUNTS_TIMEOUT_MS) -> dict:
    """One account's reading. The child gets an environment built from
    nothing: a token variable inherited from the observer's own session
    (CLAUDE_CODE_OAUTH_TOKEN, ANTHROPIC_API_KEY, a base URL) would outrank
    the account's sign-in and report another account's windows."""
    home = os.path.expanduser("~") if home is None else home
    bin = claude_bin(home) if bin is None else bin  # noqa: A001
    slug = os.path.basename(directory)
    profile = js.get(util.read_json(os.path.join(directory, ".claude.json")), "oauthAccount")
    email, org = js.get(profile, "emailAddress"), js.get(profile, "organizationUuid")
    out: dict[str, Any] = {"slug": slug, "email": None if js.nullish(email) else email,
                           "organization_uuid": None if js.nullish(org) else org, "read_at": util.iso_ms(now())}
    if not os.path.exists(os.path.join(directory, ".credentials.json")):
        return {**out, "status": "not-signed-in"}
    try:
        release = take_read_lock(directory)
    except OSError as e:   # this account's row, not the whole section's
        return {**out, "status": "failed", "error": f"read lock: {errno.errorcode.get(e.errno or 0) or str(e)[:80]}"}
    if not release:
        return {**out, "status": "busy", "error": "another reader holds this account (the daemon, or fabric-accounts read)"}
    # A fixed working directory: the harness records a project per cwd even
    # with --no-session-persistence (an empty one, measured), so a fresh
    # temporary cwd per read would leave one more entry every 4 hours.
    cwd = os.path.join(directory, "work")
    # --verbose: on 2.1.286 the json output is only the final result object, whose text is the report and which
    # carries no usage_report; with it the output is again the event array
    # (docs/live-checks/2026-10-24-account-metadata-from-api.md). The child's stdin is /dev/null (run_bounded's
    # default): a harness with an open stdin waits 3 s for it.
    # --strict-mcp-config: a claude the fabric starts for anything but a session starts no MCP server (the channel plugin's bridge could win the endpoint lease).
    cmd = [bin, "-p", "/usage", "--output-format", "json", "--verbose", "--no-session-persistence",
           "--strict-mcp-config"]
    try:
        os.makedirs(cwd, mode=0o700, exist_ok=True)   # inside the try: a failure here must still release the lock
        env = {"HOME": home, "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"), "CLAUDE_CONFIG_DIR": directory,
               "LANG": "C.UTF-8"}
        r = run(cmd, cwd=cwd, env=env, timeout=timeout_ms / 1000, max_bytes=ACCOUNTS_MAX_BYTES)
        return {**out, **parse_usage_report(util.decode(r.stdout))}
    except (subprocess.SubprocessError, OSError) as e:
        return {**out, "status": "timeout" if isinstance(e, subprocess.TimeoutExpired) else "failed",
                "error": util.node_error(e, cmd)[:200]}
    finally:
        release()


def accounts(home: str | None = None, directory: str | None = None, **opts: Any) -> dict:
    """Every observed account, one at a time: two harness runs on one config
    directory race for its refresh lock."""
    home = os.path.expanduser("~") if home is None else home
    directory = accounts_dir(home) if directory is None else directory
    slugs = account_slugs(directory)
    if not slugs:
        return {"status": "none", "dir": directory}
    return {"status": "ok", "accounts": [read_account(os.path.join(directory, s), home=home, **opts) for s in slugs]}


# THE TOKENS. The usage windows (`usage`) are the Claude account's, one
# number for every login signed into it; which login consumed what is
# nowhere but in each login's own session records, where every assistant
# message carries the model and its usage (input, cache creation, cache
# read, output). Summed here per model over a window, deduplicated by
# request — the harness writes one record per content block, all with
# the same usage — for the session transcripts and the subagent
# transcripts beside them (a dispatched agent spends the same account).
# A file older than the window holds nothing in it; a record is in the
# window by its own timestamp. `equiv` is the sum in input-token
# equivalents at the API's own ratios — cache write 1.25×, cache read
# 0.1×, output 5× — a proxy for what the subscription meter weighs, not
# its figure: the meter's weighting is unpublished, one model tier is
# not priced here against another, and what the same account spends
# outside this host (the web app, a phone) is invisible. Read back
# 2026-09-19: this login's session, 155 requests, 22.5M cache reads,
# 68k output. Counts only; nothing of the text leaves.
TOKEN_RATIOS = {"input": 1, "cache_write": 1.25, "cache_read": 0.1, "output": 5}

TOKENS_DAYS = 7

_COUNTS = ("requests", "input", "cache_write", "cache_read", "output")


def equivalent(u: Mapping[str, float], ratios: Mapping[str, float] = TOKEN_RATIOS) -> int:
    return util.js_round(u["input"] * ratios["input"] + u["cache_write"] * ratios["cache_write"]
                         + u["cache_read"] * ratios["cache_read"] + u["output"] * ratios["output"])


def cache_hit(u: Mapping[str, float]) -> float | None:
    # The share of the prompt tokens served from the prompt cache. A session
    # that switches accounts, or a launch whose prompt prefix changed, reads
    # nothing and writes it all again: it shows here as a low hit rate
    # (ADR-052 measured a switch costing cache_read 0 / cache_creation
    # 34,616). A record may split its write by lifetime (days_series counts that split); the hit rate stays
    # one number, not a per-lifetime one.
    total = u["input"] + u["cache_write"] + u["cache_read"]
    return round(u["cache_read"] / total, 3) if total else None


AccountAt = Callable[[float], str]
UNKNOWN_ACCOUNT = "unknown"
_CACHE_COUNTS = ("cache_write_5m", "cache_write_1h", "cache_write_unsplit", "cold_requests")
TIER_COUNTS = ("requests", "input", "output", "cache_read", "cache_write_5m", "cache_write_1h", "cache_write_unsplit")
MAX_TIER_MODELS = 64
MAX_TIER_EDGES = 8


def clean_tiers(asked: Any) -> dict[str, list[float]]:
    """The price-tier thresholds a caller asked the counts to be split at, {model: [prompt tokens, ascending]}. The prices are
    the caller's (a price change must not need an upgrade of every account): this only splits. What is not a model name with
    one to MAX_TIER_EDGES strictly ascending positive finite numbers is left out, so that model is answered unsplit and the
    caller, finding no split, says unpriced; never a guess at what was meant."""
    if not isinstance(asked, dict):
        return {}
    out: dict[str, list[float]] = {}
    for model, edges in asked.items():
        ok = (isinstance(model, str) and model and len(out) < MAX_TIER_MODELS and isinstance(edges, list) and 1 <= len(edges) <= MAX_TIER_EDGES
              and all(isinstance(e, (int, float)) and not isinstance(e, bool) and math.isfinite(e) and e > 0 for e in edges)
              and all(a < b for a, b in zip(edges, edges[1:])))
        if ok:
            out[model] = list(edges)
    return out


def cache_write_split(cc: Any, total: float | int) -> tuple[float | int, float | int, float | int]:
    """A request's cache write as (5-minute, 1-hour, unsplit). The split is the record's own
    usage.cache_creation.ephemeral_{5m,1h}_input_tokens; a record without both numbers, or whose two do not
    add up to the total it reports, counts whole to `unsplit` — never guessed into either lifetime."""
    if isinstance(cc, dict):
        a, b = cc.get("ephemeral_5m_input_tokens"), cc.get("ephemeral_1h_input_tokens")
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0 for x in (a, b)) and a + b == total:
            return util.whole(a), util.whole(b), 0
    return 0, 0, total


class Series:
    """The per-day series of the transcript read: counts per UTC day, per account the login was signed in to when
    the request was made (`account_at(ts)`; `unknown` where nothing says), per model, with the cache's use beside
    the counts; and, apart from the account, when the login worked (the hours it made a request in, its peak in
    one minute). Counts only."""

    def __init__(self, account_at: AccountAt | None, tiers: Mapping[str, list[float]] | None = None) -> None:
        self.account_at = account_at or (lambda ts: UNKNOWN_ACCOUNT)
        self.tiers = tiers or {}
        self.cells: dict[tuple[str, str, str], dict[str, Any]] = {}
        self.hours: set[str] = set()
        self.minutes: dict[str, int] = {}

    def add(self, ts: float, model: str, req: Mapping[str, float], split: tuple[float, float, float]) -> None:
        stamp = util.iso_ms(ts)
        account = self.account_at(ts)
        c = self.cells.setdefault((stamp[:10], account, model),
                                  {**{k: 0 for k in _COUNTS}, **{k: 0 for k in _CACHE_COUNTS}, "_cold": {k: 0 for k in req}})
        c["requests"] += 1
        for k, v in req.items():
            c[k] += v
        if model in self.tiers:
            self._tier_add(c, model, req, split)
        c["cache_write_5m"], c["cache_write_1h"], c["cache_write_unsplit"] = (
            c["cache_write_5m"] + split[0], c["cache_write_1h"] + split[1], c["cache_write_unsplit"] + split[2])
        if not req["cache_read"]:
            c["cold_requests"] += 1
            for k, v in req.items():
                c["_cold"][k] += v
        self.hours.add(stamp[:13])
        self.minutes[stamp[:16]] = self.minutes.get(stamp[:16], 0) + 1

    def _tier_add(self, c: dict[str, Any], model: str, req: Mapping[str, float], split: tuple[float, float, float]) -> None:
        # The price tier is decided per request, from its whole prompt (what the model read: fresh input, cache write and cache
        # read), so a day's sums cannot say which tier a request fell in: the counts are kept apart per tier, the one the
        # caller's thresholds name. A prompt equal to a threshold is in that threshold's tier ("up to 100K").
        edges = self.tiers[model]
        buckets = c.setdefault("_tiers", [{k: 0 for k in TIER_COUNTS} for _ in range(len(edges) + 1)])
        b = buckets[bisect.bisect_left(edges, req["input"] + req["cache_write"] + req["cache_read"])]
        b["requests"] += 1
        for k, v in (("input", req["input"]), ("output", req["output"]), ("cache_read", req["cache_read"]),
                     ("cache_write_5m", split[0]), ("cache_write_1h", split[1]), ("cache_write_unsplit", split[2])):
            b[k] += v

    @staticmethod
    def _finish(c: Mapping[str, Any]) -> dict[str, Any]:
        out = {k: v for k, v in c.items() if k not in ("_cold", "_tiers")}
        if "_tiers" in c:
            out["tiers"] = c["_tiers"]
        out["equiv"] = equivalent(out)
        out["cache_hit"] = cache_hit(out)
        out["cold_equiv"] = equivalent(c["_cold"])
        return out

    def days(self, since: float, now: float) -> list[dict[str, Any]]:
        """One entry per (UTC day, account) holding any request, and an account-less empty entry for a day of the
        window with none, so a quiet day is a zero a reader can see; each with the claude and broker paths apart,
        and under each its models."""
        grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
        for (day, account, model), c in self.cells.items():
            grouped.setdefault((day, account), {})[model] = c
        out = []
        day_ms = 86400000
        day = first_day = int(since // day_ms)
        last = int(now // day_ms)
        while day <= last:
            name = util.iso_ms(day * day_ms)[:10]
            held = sorted(a for d, a in grouped if d == name)
            for account in held or [None]:
                entry: dict[str, Any] = {"day": name, "account": account}
                if day == first_day and since % day_ms:
                    entry["partial_from"] = util.iso_ms(since)   # the window starts inside this day: its sums are the rest of it
                for path in ("claude", "broker"):
                    mine = {m: c for m, c in grouped.get((name, account), {}).items() if ("/" in m) == (path == "broker")}
                    total = {**{k: 0 for k in _COUNTS}, **{k: 0 for k in _CACHE_COUNTS}, "_cold": {k: 0 for k in ("input", "cache_write", "cache_read", "output")}}
                    for c in mine.values():
                        for k in (*_COUNTS, *_CACHE_COUNTS):
                            total[k] += c[k]
                        for k, v in c["_cold"].items():
                            total["_cold"][k] += v
                    entry[path] = {**self._finish(total), "models": {m: self._finish(c) for m, c in sorted(mine.items())}}
                out.append(entry)
            day += 1
        return out

    def concurrency(self) -> dict[str, Any]:
        """The hours (UTC, `YYYY-MM-DDTHH`) the login made a request in, and its peak requests in any one minute."""
        return {"hours": sorted(self.hours), "peak_per_minute": max(self.minutes.values(), default=0)}


def transcripts(root: str) -> list[tuple[str, str]] | None:
    """Every session transcript under ~/.claude/projects and the subagent
    transcripts beside each, as (path, "session"|"subagent"); None when the
    directory cannot be listed."""
    files: list[tuple[str, str]] = []
    try:
        dirs = sorted(os.listdir(root))
    except OSError:
        return None
    for d in dirs:
        directory = os.path.join(root, d)
        try:
            names = sorted(os.listdir(directory))
        except OSError:
            continue
        for n in names:
            if n.endswith(".jsonl"):
                files.append((os.path.join(directory, n), "session"))
                continue
            sub = os.path.join(directory, n, "subagents")
            try:
                subs = sorted(os.listdir(sub))
            except OSError:
                continue
            files.extend((os.path.join(sub, a), "subagent") for a in subs if re.fullmatch(r"agent-.*\.jsonl", a))
    return files


COUNT_CEILING = 2.0 ** 63


def _num0(v: Any) -> float | int:
    try:
        n = js.number(v) if not isinstance(v, (dict, list)) else float("nan")
    except OverflowError:
        return 0   # an integer past a double: Infinity to the Node, and not finite is 0 here
    # No token count reaches 2**63; a finite value past it (1.7e308) is a damaged line, and two of them summed overflow equivalent().
    return util.whole(n) if n == n and abs(n) < COUNT_CEILING else 0


ENGINE_NAME = re.compile(r"[a-z][a-z0-9-]{0,31}")


def ledger_tokens(file: str, since: float, now: float, codex: codex_stats.Tally | None = None) -> dict:
    """The dispatch ledger's rows (tools/fabric/ledger.py, row v1) in input-token
    equivalents, as the models above:

    by_purpose  {purpose: {engine: {rows, unknown, input, cache_write, cache_read, output, equiv}}} — the
                rows INSIDE THE WINDOW by the row's purpose (the dispatch header's, else other-subagent)
                and the engine that ran
    by_pr       {owner/name: {"<pr>": {purpose: {engine: equiv}}}} — every row that names a repository
                and a pull request, in or out of the window: a PR's cost is its own rows, and its
                reviews happened before it merged, possibly before any window began
    unknown_by_pr  {owner/name: {"<pr>": n}} — rows of that PR whose cost is unknown, left out of by_pr
    ledger      {status, rows, unknown, skipped, undated}: "ok" or "unreadable" (nothing else then);
                rows counted in the window; rows whose input or output the run did not report (a
                timed-out Codex run emits no usage), counted here and added to no equivalent, since
                unknown is not 0; lines that were not a v1 row, or held a count that is not a number,
                or a purpose or engine that is not a name; rows with no usable completed_at/started_at
                (left out of by_purpose only)

    With `codex` (a codex_stats.Tally) every Codex row in the window is also added to it, by the row's `account`
    (absent on a row written before the field: unknown), its day and its model.

    A null cache count is 0 (a Codex row has no cache write); a count that is something else is skipped.
    A row is in the window by its completed_at, else its started_at."""
    try:
        rows, skipped = ledger.rows(file)
    except OSError as e:
        return {"ledger": {"status": "unreadable", "error": errno.errorcode.get(e.errno or 0) or "OSError"}}
    by_purpose: dict[str, dict[str, dict[str, int]]] = {}
    by_pr: dict[str, dict[str, dict[str, dict[str, int]]]] = {}
    unknown_by_pr: dict[str, dict[str, int]] = {}
    counted = unknown = undated = 0
    for row in rows:
        purpose, engine = row.get("purpose"), row.get("engine")
        counts = {k: row.get(k) for k in ("input", "cache_write", "cache_read", "output")}
        if not (isinstance(purpose, str) and ledger.IDENT.fullmatch(purpose) and isinstance(engine, str)
                and ENGINE_NAME.fullmatch(engine)) \
                or any(v is not None and ledger.count(v) is None for v in counts.values()):
            skipped += 1
            if codex is not None and engine == "codex":
                codex.skipped += 1   # a Codex run in the ledger that this block cannot count says so, never "no records"
            continue
        known = counts["input"] is not None and counts["output"] is not None
        c = {k: v or 0 for k, v in counts.items()}
        eq = equivalent(c)
        repo, pr = row.get("repository"), ledger.count(row.get("pr"))
        if isinstance(repo, str) and pr is not None:
            if known:
                cell = by_pr.setdefault(repo, {}).setdefault(str(pr), {}).setdefault(purpose, {})
                cell[engine] = cell.get(engine, 0) + eq
            else:
                unknown_by_pr.setdefault(repo, {})[str(pr)] = unknown_by_pr.get(repo, {}).get(str(pr), 0) + 1
        at = row.get("completed_at") if isinstance(row.get("completed_at"), str) else row.get("started_at")
        ts = util.date_parse_ms(at) if isinstance(at, str) else None
        if ts is None:
            undated += 1
            if codex is not None and engine == "codex":
                codex.skipped += 1   # a run with no usable date cannot be placed in a day: said, not "no records"
            continue
        if not since <= ts <= now:
            continue
        if codex is not None and engine == "codex":
            codex.add("ledger", row.get("account"), ts, row.get("model"), c if known else None)
        t = by_purpose.setdefault(purpose, {}).setdefault(engine, {"rows": 0, "unknown": 0, **{k: 0 for k in c}, "equiv": 0})
        t["rows"] += 1
        counted += 1
        if not known:
            t["unknown"] += 1
            unknown += 1
            continue
        for k, v in c.items():
            t[k] += v
        t["equiv"] += eq
    return {"by_purpose": by_purpose, "by_pr": by_pr, "unknown_by_pr": unknown_by_pr,
            "ledger": {"status": "ok", "rows": counted, "unknown": unknown, "skipped": skipped, "undated": undated}}


# The relay refuses a message over 128 KiB and a reply travels as a JSON string inside one, so the answer is kept well under it: past this
# a 90-day window of a login that worked most hours on a few models (150 KB) would lose every field with it, the old ones too.
REPLY_BUDGET = 96 * 1024
TOO_LARGE = "too-large"


def fit(result: dict[str, Any]) -> None:
    """Keep the reply inside REPLY_BUDGET: first the per-model detail of each day (only `--usd` reads it, and then says unknown), then, if that
    is not enough, the day series and the hours, which then read `too-large`: said, never absent, so a caller does not take a
    login that worked for one that did nothing. What the op answered before the series is never what is dropped."""
    def size() -> int:
        # As it is sent: a reply is a JSON string inside the message, so every quote and backslash a model name holds is escaped again.
        return len(json.dumps(json.dumps(result, separators=(",", ":"))))
    if size() <= REPLY_BUDGET or not isinstance(result.get("days_series"), list):
        return
    for entry in result["days_series"]:
        for path in ("claude", "broker"):
            entry[path].pop("models", None)
    result["days_series_models"] = "omitted"
    if size() > REPLY_BUDGET:
        result["days_series"] = TOO_LARGE
        result["concurrency"] = TOO_LARGE


def tokens(home: str | None = None, days: float = TOKENS_DAYS, now: float | None = None, state: str | None = None,
           tiers: Mapping[str, list[float]] | None = None) -> dict:
    """The models' tokens from the session transcripts and, with `state` (the login's state directory), the
    dispatch ledger's beside them (ledger_tokens). Without `state` the ledger is not read: a caller that names
    no state directory is not handed whatever the account running it has. `codex` is the Codex provider's own
    path (codex_stats.py): the ledger's Codex rows (with `state`) and the login's Codex session logs, per ChatGPT
    account, UTC day and model; always present, `no-records` when there is nothing."""
    entries = account_log.read(state) if state is not None else None
    result = _transcript_tokens(home, days, now, account_log.account_at(entries), tiers)
    if result.get("status") == "ok":
        # What the per-day split rests on; `entries` None is a log that could not be read (every day `unknown`), [] none yet.
        result["account_log"] = {"status": "unreadable" if state is not None and entries is None else "ok" if state is not None else "not-read",
                                 "entries": len(entries or []), "since": util.iso_ms(min(t for t, _ in entries)) if entries else None}
    home = os.path.expanduser("~") if home is None else home
    now = time.time() * 1000 if now is None else now
    since = now - days * 86400000
    tally = codex_stats.Tally()
    if state is not None:
        try:
            result.update(ledger_tokens(os.path.join(state, ledger.FILE), since, now, tally))
        except (ValueError, OverflowError, RecursionError) as e:
            # Whatever a ledger line holds never costs the transcript answer above.
            result["ledger"] = {"status": "unreadable", "error": type(e).__name__}
    try:
        windows = codex_stats.read_session_logs(tally, home, since, now)
    except (ValueError, OverflowError, RecursionError, OSError) as e:
        windows = {"status": "unreadable", "error": type(e).__name__}
    result["codex"] = tally.result(days)
    if windows is not None:
        # Per account, as the session's sign-in names it (unknown when it names none): the windows are that account's.
        result["codex"]["usage"] = {windows.get("account") or codex_stats.UNKNOWN: {k: v for k, v in windows.items() if k != "account"}}
    fit(result)
    return result


def _transcript_tokens(home: str | None, days: float, now: float | None, account_at: AccountAt | None = None,
                       tiers: Mapping[str, list[float]] | None = None) -> dict:
    home = os.path.expanduser("~") if home is None else home
    now = time.time() * 1000 if now is None else now
    since = now - days * 86400000
    files = transcripts(os.path.join(home, ".claude", "projects"))
    if files is None:
        return {"status": "no-records", "days": days}
    models: dict[str, dict[str, Any]] = {}
    series = Series(account_at, tiers)
    kinds = {"session": 0, "subagent": 0}
    seen: set[str] = set()
    read = 0
    first: float | None = None
    last: float | None = None
    for f, kind in files:
        try:
            if os.stat(f).st_mtime * 1000 < since:
                continue
            with open(f, encoding="utf-8", errors="replace") as fh:
                body = fh.read()
        except OSError:
            continue
        read += 1
        for line in body.split("\n"):
            if '"assistant"' not in line or '"usage"' not in line:
                continue
            try:
                d = util.loads(line)
            except ValueError:
                continue
            if js.get(d, "type") != "assistant":
                continue
            m = js.get(d, "message")
            u = js.get(m, "usage")
            if not isinstance(u, (dict, list)):
                continue
            ts = util.date_parse_ms(js.get(d, "timestamp"))
            if ts is None or ts < since or ts > now:
                continue
            key = js.coalesce(js.get(d, "requestId"), js.get(m, "id"))
            if not util.truthy(key):
                continue
            key = js.stringify(key)   # a Set holds 1 and "1" apart, as this does
            if key in seen:
                continue
            seen.add(key)
            model = js.get(m, "model")
            if not isinstance(model, str) or model.startswith("<"):
                continue   # <synthetic>: the harness's own, no usage
            t = models.setdefault(model, {k: 0 for k in _COUNTS})
            req = {"input": _num0(js.get(u, "input_tokens")), "cache_write": _num0(js.get(u, "cache_creation_input_tokens")),
                   "cache_read": _num0(js.get(u, "cache_read_input_tokens")), "output": _num0(js.get(u, "output_tokens"))}
            t["requests"] += 1
            for k, v in req.items():
                t[k] += v
            series.add(ts, model, req, cache_write_split(js.get(u, "cache_creation"), req["cache_write"]))
            kinds[kind] += 1
            first = ts if first is None or ts < first else first
            last = ts if last is None or ts > last else last
    if not read or not seen:
        return {"status": "no-records", "days": days}
    # Two paths, two bills: a model id with a vendor prefix (z-ai/glm-5.3,
    # anthropic/claude-opus-5) was served by the broker on the account's
    # OpenRouter key; a bare id (claude-opus-5) by Anthropic directly, on
    # the Claude account's subscription — the one the usage windows meter.
    paths: dict[str, dict[str, Any]] = {"claude": {k: 0 for k in _COUNTS}, "broker": {k: 0 for k in _COUNTS}}
    for model, t in models.items():
        t["equiv"] = equivalent(t)
        t["cache_hit"] = cache_hit(t)
        t["path"] = "broker" if "/" in model else "claude"
        for k in _COUNTS:
            paths[t["path"]][k] += t[k]
    for t in paths.values():
        t["equiv"] = equivalent(t)
        t["cache_hit"] = cache_hit(t)
    ordered = dict(sorted(models.items(), key=lambda kv: -kv[1]["equiv"]))
    return {"status": "ok", "days": days, "files": read, "requests": kinds,
            "first": util.iso_ms(first) if first else None, "last": util.iso_ms(last) if last else None,
            "models": ordered, "claude": paths["claude"], "broker": paths["broker"], "ratios": TOKEN_RATIOS,
            "days_series": series.days(since, now), "concurrency": series.concurrency()}
