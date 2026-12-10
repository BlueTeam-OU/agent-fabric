"""tools/fabric/control/account_usage.py — how much each Claude account has left, and who runs on it
(`fabric-accounts usage [--json]`).

Contract
  who     run by the coordinator, whose store holds the templates (CLAUDE_ACCOUNT_<SLUG>), as `observe` is.
  reads   exactly what `observe` and `fabric-ctl all status` already read, and nothing new: every template's token
          into one inference probe (ops/usage.py probe_account — the weekly window), and each login's `status` row
          (its setup-token fingerprint). No /login, no sign-in directory, no credential beyond the templates'.
  joins   a login to an account by setup-token fingerprint (sha256 of the token, 12 hex) — the same value
          `fabric-accounts templates` prints. Nothing is written, in the store or anywhere.
  rows    one per template that `observe` would read, unused ones included. An account that cannot be read is a row
          saying so (status "no-token", "unreadable" or "no-weekly"), never omitted, and never a 0%: unknown stays null.
          A login whose fingerprint matches no template, or that gave none (no answer, a sign-in of its own), is
          listed apart with the reason, never dropped. When fabric-ctl answered nothing at all the logins are unknown
          (null, in the accounts and in unmatched_logins) and both outputs say so, instead of showing accounts without logins.
  output  a table, or with --json one document. A fingerprint is shown by its first PREFIX characters only; no token.
  exit    0 every account read and the logins known; 1 an account unreadable or the logins unknown; 2 usage.
          Logins on no known account are information, not failure.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from typing import Any, Callable, Mapping, Sequence

if sys.path and os.path.realpath(sys.path[0] or ".") == os.path.dirname(os.path.realpath(__file__)):
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
else:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
from control import account_observe, account_switch  # noqa: E402
from control import opsutil as util  # noqa: E402
import roots  # noqa: E402
import control.ops.usage  # noqa: E402,F401

usage = sys.modules["control.ops.usage"]   # the package re-exports a function named `usage`; the module is taken by name

USAGE = "usage: fabric-accounts usage [--json]"
PREFIX = 6
FINGERPRINT = re.compile(r"setup-token ([0-9a-f]{12})")
_DAY, _HOUR = 86400, 3600


def left_text(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    if seconds <= 0:
        return "passed"
    days, rem = divmod(int(seconds), _DAY)
    hours, rem = divmod(rem, _HOUR)
    return f"{days}d {hours:02d}h" if days else f"{hours}h {rem // 60:02d}m"


def weekly(seven_day: Mapping[str, Any] | None, now_ms: float) -> dict | None:
    """The weekly window as used/left/reset/time left; each figure None where the reply did not give it."""
    if not seven_day:
        return None
    used = account_observe._percent(seven_day.get("utilization"))
    at = util.date_parse_ms(seven_day.get("resets_at"))
    return {"used_percent": used,
            "left_percent": None if used is None else max(0.0, round(100 - used, 1)),
            "resets_at": None if at is None else util.iso_ms(at),
            "seconds_left": None if at is None else max(0, int((at - now_ms) // 1000))}


def read_account(slug: str, token: str | None, probe: Callable[..., dict], now_ms: float) -> dict:
    row: dict[str, Any] = {"account": slug, "weekly": None}
    if not token:
        return {**row, "status": "no-token", "error": "the template holds no CLAUDE_CODE_OAUTH_TOKEN"}
    try:
        p = probe(token)
    except Exception:  # noqa: BLE001 — a probe's own error text may carry the request; fixed words only
        p = {}
    if p.get("status") != "ok":
        return {**row, "status": "unreadable", "error": "the inference probe gave no reading"}
    w = weekly(p.get("seven_day"), now_ms)
    if w is None or w["used_percent"] is None:
        return {**row, "status": "no-weekly", "error": "the reply carried no weekly window", "weekly": w}
    return {**row, "status": "ok", "error": None, "weekly": w}


def classify_logins(rows: Sequence[Mapping[str, Any]], by_fp: Mapping[str, Sequence[str]]) -> tuple[dict[str, list[str]], list[dict]]:
    """(logins per account slug, logins on no account with the reason) from `fabric-ctl all status --json` rows."""
    on: dict[str, list[str]] = {}
    apart: list[dict] = []
    for r in rows:
        login = r.get("account")
        if not isinstance(login, str):
            continue
        if r.get("status") != "ok":
            apart.append({"login": login, "fingerprint_prefix": None, "reason": f"no status: {str(r.get('status'))[:40]}"})
            continue
        m = FINGERPRINT.fullmatch(str(r.get("email") or ""))
        if not m:
            apart.append({"login": login, "fingerprint_prefix": None, "reason": "not on a template's setup-token"})
        elif m.group(1) in by_fp:
            for slug in by_fp[m.group(1)]:
                on.setdefault(slug, []).append(login)
        else:
            apart.append({"login": login, "fingerprint_prefix": m.group(1)[:PREFIX], "reason": "its fingerprint matches no template"})
    return {k: sorted(v) for k, v in on.items()}, sorted(apart, key=lambda a: a["login"])


def build(held: Mapping[str, str | None], status_rows: Sequence[Mapping[str, Any]], *, probe: Callable[..., dict], now_ms: float) -> dict:
    # Two templates holding one token share a fingerprint: the login is on both rows, not on whichever sorted last.
    by_fp: dict[str, list[str]] = {}
    for s, t in held.items():
        if t:
            by_fp.setdefault(util.sha12(t), []).append(s)
    on, apart = classify_logins(status_rows, by_fp)
    logins_known = bool(status_rows)
    accounts = []
    for slug in sorted(held):
        row = read_account(slug, held[slug], probe, now_ms)
        t = held[slug]
        accounts.append({**row, "fingerprint_prefix": util.sha12(t)[:PREFIX] if t else None,
                         "logins": on.get(slug, []) if logins_known else None})
    return {"generated_at": util.iso_ms(now_ms), "logins_known": logins_known, "accounts": accounts, "unmatched_logins": apart if logins_known else None}


def _pct(v: float | None) -> str:
    return "-" if v is None else f"{v:g}%"


def table(doc: Mapping[str, Any]) -> list[str]:
    cols = ("ACCOUNT", "TOKEN", "WEEKLY USED", "LEFT", "RESETS (UTC)", "TIME LEFT", "LOGINS")
    body = []
    for a in doc["accounts"]:
        w = a["weekly"] or {}
        logins = "(unknown: fabric-ctl answered nothing)" if a["logins"] is None else (", ".join(a["logins"]) or "(none)")
        resets = (w.get("resets_at") or "-").replace("T", " ")[:16] + (" UTC" if w.get("resets_at") else "")
        note = "" if a["status"] == "ok" else f"  [{a['status']}: {a['error']}]"
        body.append((a["account"], a["fingerprint_prefix"] or "-", _pct(w.get("used_percent")), _pct(w.get("left_percent")),
                     resets, left_text(w.get("seconds_left")), logins + note))
    widths = [max(len(c), *(len(r[i]) for r in body)) for i, c in enumerate(cols[:-1])]
    lines = ["  ".join(c.ljust(w) for c, w in zip(cols[:-1], widths)) + "  " + cols[-1]]
    lines += ["  ".join(c.ljust(w) for c, w in zip(r[:-1], widths)) + "  " + r[-1] for r in body]
    if doc["unmatched_logins"]:   # None (unknown) prints nothing here; main says so on stderr
        lines += ["", "logins on no known account:"]
        lines += [f"  {a['login']:<22} {(a['fingerprint_prefix'] or '-'):<8} {a['reason']}" for a in doc["unmatched_logins"]]
    return lines


def main(argv: Sequence[str] | None = None, *, root: str | None = None, run: Callable[..., Any] = subprocess.run,
         tokens: Callable[[], dict[str, str | None]] = account_observe.store_tokens,
         probe: Callable[..., dict] = usage.probe_account, ctl: Callable[[list[str]], list[dict]] | None = None,
         now: Callable[[], float] = lambda: time.time() * 1000,
         say: Callable[[str], None] = lambda m: print(m, file=sys.stderr)) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv not in ([], ["--json"]):
        say(USAGE)
        return 2
    try:
        held = tokens()
    except Exception as e:  # noqa: BLE001 — the store's errors are its own one-liners; a value is never in them
        say(f"fabric-accounts: the templates could not be read: {str(e)[:160]}")
        return 1
    if not held:
        say("fabric-accounts: no template in this store (fabric-secrets store template-set <slug>)")
        return 1
    ask = ctl or account_switch.ctl_path(root or roots.engine_root(), run)
    doc = build(held, ask(["all", "status"]), probe=probe, now_ms=now())
    secrets = [t for t in held.values() if t]
    doc = account_observe.scrub(doc, secrets)
    if argv:
        print(json.dumps(doc, indent=2, ensure_ascii=False))
    else:
        print("\n".join(table(doc)))
    if not doc["logins_known"]:
        say("fabric-accounts: fabric-ctl all status answered nothing: the logins are unknown, not none")
    return 0 if doc["logins_known"] and all(a["status"] == "ok" for a in doc["accounts"]) else 1


if __name__ == "__main__":
    sys.exit(main())
