"""tools/fabric/control/usage_resets.py — agentd records each account's weekly usage reset in the coordinator's store.

Owner 2026-10-24: an account's weekly reset (weekday, UTC hour, the next reset time) is account metadata, read from the
account's template (docs/live-checks/2026-10-24-account-metadata-from-api.md); the observer sign-ins are not its source
(owner 2026-12-03: one of three accounts had a sign-in, and it read no-report).

Contract
  input   none from the caller. The store's templates (account_observe.store_tokens: every CLAUDE_ACCOUNT_<slug>), each
          read with the template probe (ops/usage.py probe_account, the read account_observe makes), one inference call
          per template per record. A template whose probe gives no seven_day reset is unknown, whatever the sign-in says.
  reads   settings/accounts/<slug>.json of the store, on the remote's head (account_observe._locked).
  writes  ONE key under ONE key: usage_resets.weekly in that slug's file; every other byte of the file, and of
          usage_resets (five_hour, measured_on, source, …), kept (account_observe.set_nested_key). A file without
          usage_resets gets {"weekly": …}; one that does not exist is created with "account" and "usage_resets" only; a
          usage_resets that is not an object is refused by name. All changed files go in one settings-put commit; a
          file whose weekly is already what the probe says is not touched, so the store gains one commit per account
          per weekly reset, not one per read.
  value   {"weekday": "thursday", "time_utc": "12:00", "next": "2026-12-10T12:00Z"}. "next" is the reset rounded to the
          minute (the report ends windows at 15:59:59, the headers at 16:00:00, and the header's sub-second varies
          between reads) written YYYY-MM-DDTHH:MMZ; equality is judged on it. The weekday is lower case.
  unknown a template with no token, a probe that read nothing, or a reset that does not parse leaves the field as it was:
          unknown is not a reset of nothing. A probe that raised or read nothing is one line naming the slug and, when
          known, the HTTP status; never the exception's text. A file the key cannot be spliced into is refused by name and left alone.
  none    an account with no store, or whose store names no template, records nothing: no lock, no probe, no line.
  failure never raised into the keeper: a store that moved or refused is one stderr line, the reads go on.
  secrets the tokens go to the probe's one header and nowhere else; no value of theirs is in a say() line or the file.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from typing import Any, Callable, Mapping

if sys.path and os.path.realpath(sys.path[0] or ".") == os.path.dirname(os.path.realpath(__file__)):
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
else:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
import control.account_observe as observe  # noqa: E402

KEY = "usage_resets"
FIELD = "weekly"


def weekly_of(reading: Any) -> dict | None:
    """The weekly reset one template probe gives, or None where it gives none."""
    seven = reading.get("seven_day") if isinstance(reading, dict) and reading.get("status") == "ok" else None
    at = seven.get("resets_at") if isinstance(seven, dict) else None
    ms = observe.util.date_parse_ms(at) if isinstance(at, str) else None
    reset = observe.weekly_reset({"resets_at": at}) if ms is not None else None
    if reset is None:
        return None
    try:
        nxt = datetime.fromtimestamp(int(round(ms / 60000)) * 60, timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    except (OverflowError, OSError, ValueError):
        return None
    return {**reset, "next": nxt}


def _no_reading(slug: str, reading: Any) -> str:
    """The line for a probe that gave no reading. Fixed text and the HTTP status only: an exception's or a body's text
    may quote the token."""
    http = reading.get("http") if isinstance(reading, dict) else None
    status = f" (HTTP {http})" if isinstance(http, int) and not isinstance(http, bool) else ""
    return f"agentd: usage resets: {slug}: the probe gave no reading{status}"


def read_templates(tokens: Mapping[str, str | None], probe: Callable[..., dict],
                   say: Callable[[str], None] = lambda m: None) -> dict[str, dict]:
    """slug → {"weekly": …} for each template whose probe carries a reset. A probe that raised or read nothing is said,
    one line per template: every token revoked must not look like a week with no reset to record."""
    out: dict[str, dict] = {}
    for slug, tok in sorted(tokens.items()):
        if not tok or not observe.usage.ACCOUNT_SLUG.fullmatch(slug):
            continue
        try:
            r = probe(tok)
        except Exception:  # noqa: BLE001 — one template's failed probe is its own unknown; the exception may quote the token
            say(_no_reading(slug, None))
            continue
        if not (isinstance(r, dict) and r.get("status") == "ok"):
            say(_no_reading(slug, r))
            continue
        w = weekly_of(r)
        if w is not None:
            out[slug] = w
    return out


def _current(text: str | None) -> Any:
    try:
        v = json.loads(text) if text is not None else None
    except (ValueError, RecursionError):
        return None   # set_nested_key refuses the file by name; here only "not equal"
    ur = v.get(KEY) if isinstance(v, dict) else None
    return ur.get(FIELD) if isinstance(ur, dict) else None


def _push_ahead() -> None:
    from secretstore.core import store_dir
    from secretstore.entries import _push_if_ahead
    _push_if_ahead(store_dir())


def _templates_present() -> bool:
    """Whether the store holds any template, from its entry names alone. Every agent account has a store (ADR-038),
    and the write lock fetches and rebases it from its remote: an account with no template must not pay that, nor
    print a line when its remote is away, for a record that has nothing to write."""
    from secretstore import entries
    return any(n.startswith(observe.TEMPLATE_PREFIX) for n in entries.names())


def record(*, tokens: Callable[[], dict[str, str | None]] = observe.store_tokens, probe: Callable[..., dict] = observe.usage.probe_account,
           path_of: Callable[[str], str] = observe.account_path, put: Callable[..., dict] = observe.store_put,
           locked: Callable[[], Any] = observe._locked, push_ahead: Callable[[], None] = lambda: _push_ahead(),
           present: Callable[[], bool] = _templates_present,
           say: Callable[[str], None] = lambda m: print(m, file=sys.stderr, flush=True)) -> dict[str, str]:
    """Probe every template and write what the probes say; returns slug → "created" | "updated" | "unchanged" |
    "refused: why". Never raises. An account with no store, or a store with no template, has nothing to record: it
    takes no lock, probes nothing and says nothing."""
    result: dict[str, str] = {}
    try:
        if not present():
            return {}
        # The lock is let go for the network probes (as `fabric-accounts observe --write` does): a stalled probe must
        # not hold the store. The write below pins the head it is made on; a token rotated in between only means the
        # probe read the account through its old token, and the reset is the account's, not the token's.
        with locked():
            held = tokens()
        want = read_templates(held, probe, say)
        if not want:
            return {}
        with locked() as head, tempfile.TemporaryDirectory(prefix="usage-resets-") as tree:
            os.makedirs(os.path.join(tree, "accounts"), mode=0o700)
            for slug, weekly in sorted(want.items()):
                try:
                    text = observe.read_text(path_of(slug))
                    if _current(text) == weekly:
                        result[slug] = "unchanged"
                        continue
                    body = json.dumps({"account": slug, KEY: {FIELD: weekly}}, indent=2, ensure_ascii=False, allow_nan=False) + "\n" \
                        if text is None else observe.set_nested_key(text, KEY, FIELD, weekly)
                except observe.FileRefused as e:
                    result[slug] = f"refused: {e}"
                    continue
                with open(os.path.join(tree, "accounts", f"{slug}.json"), "w", encoding="utf-8") as fh:
                    fh.write(body)
                result[slug] = "created" if text is None else "updated"
            if any(v in ("created", "updated") for v in result.values()):
                put(tree, expect_head=head)
            else:
                push_ahead()   # a commit an earlier failed push left is not "unchanged" for the remote
    except Exception as e:  # noqa: BLE001 — a store refusal is one line; the keeper's reads go on
        text = str(e)[:160]
        say(f"agentd: usage resets: the store refused or failed: {text}" + ("" if "nothing written" in text else " (a commit may be made but not pushed)"))
        return {}
    for slug, what in sorted(result.items()):
        if what.startswith("refused"):
            say(f"agentd: usage resets: {slug}: {what}")
    return result
