"""tools/fabric/control/account_observe.py — what each Claude account tells the fabric about itself, written into the
coordinator's account files (`fabric-accounts observe [--write]`; docs/live-checks/2026-10-24-account-metadata-from-api.md).

Contract
  who     run by the coordinator: its store holds the templates (CLAUDE_ACCOUNT_<SLUG>) and the owner's account files
          (settings/accounts/<slug>.json).
  reads   for every template, one inference probe on its setup-token (ops/usage.py probe_account: both windows,
          the organization and workspace ids, the overage state); and, where an observer sign-in exists under
          <state>/accounts/<slug>/, its oauthAccount and its /usage report (ops/usage.py read_account).
  writes  ONE key, "observed", in that slug's file; every other byte of the file is kept (the key is spliced into the
          text, the file is not re-serialised). A file that does not exist is created with "account" and "observed"
          only. All files go in one settings-put commit. Without --write nothing is written and the verb prints what
          it would set.
  observed  read_at, status ("ok", or "read-failed" / "no-token" with "error" — a failed read carries no figures,
          unknown is not 0); organization_id, workspace_id; five_hour and seven_day {utilization, resets_at, status};
          weekly_reset {weekday, time_utc} from seven_day; overage {status, disabled_reason}. From a sign-in only:
          organization_type, rate_limit_tier, billing_type, subscription_created_at, extra_usage_enabled and
          model_weekly [{model, percent, resets_at}]; a sign-in whose /usage did not read is {"signin": {status, error}}.
          A figure a source did not give is null.
  exit    0 every template read ok and every file written (or, dry, would be); 1 a read failed or a file was
          refused (a failed read is still written under --write); 2 usage.
  secrets a token is held in a variable and put in one header (ops/usage.py); every error text that reaches the
          output is scrubbed of every token this run holds.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import stat
import sys
import tempfile
import time
from typing import Any, Callable, Mapping, Sequence

if sys.path and os.path.realpath(sys.path[0] or ".") == os.path.dirname(os.path.realpath(__file__)):
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
else:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
import control.ops.usage  # noqa: E402,F401
import control.ops.util  # noqa: E402,F401

# The package re-exports a function named `usage` and one named `util`'s members; the modules are taken by name.
usage, util = sys.modules["control.ops.usage"], sys.modules["control.ops.util"]

USAGE = "usage: fabric-accounts observe [--write]"
KEY = "observed"
TEMPLATE_PREFIX = "CLAUDE_ACCOUNT_"
_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def weekly_reset(seven_day: Mapping[str, Any] | None) -> dict | None:
    """The weekday and UTC time of the weekly window's end. The /usage report
    ends its windows at 15:59:59, the headers at 16:00:00: the minute nearest."""
    at = util.date_parse_ms((seven_day or {}).get("resets_at"))
    if at is None:
        return None
    minute = int(round(at / 60000))
    day, rem = divmod(minute, 1440)
    return {"weekday": _DAYS[(day + 3) % 7], "time_utc": f"{rem // 60:02d}:{rem % 60:02d}"}   # day 0 of the epoch was a Thursday


def _window(w: Mapping[str, Any] | None) -> dict | None:
    if not w:
        return None
    return {"utilization": w.get("utilization"), "resets_at": w.get("resets_at"), "status": w.get("status")}


def _str(v: Any) -> str | None:
    # A lone surrogate in the sign-in's file cannot be written as UTF-8: unknown, not a failed run.
    if not isinstance(v, str) or not v:
        return None
    try:
        v.encode("utf-8")
    except UnicodeEncodeError:
        return None
    return v


def _word(v: Any) -> str | None:
    return v if isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", v) else None


def _percent(v: Any) -> Any:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf") else None


def _instant(v: Any) -> str | None:
    return v if isinstance(v, str) and util.date_parse_ms(v) is not None else None


def signin_profile(directory: str) -> dict:
    """The sign-in's account facts, from its .claude.json; None where absent or not of the field's type."""
    p = util.read_json(os.path.join(directory, ".claude.json"))
    acct = p.get("oauthAccount") if isinstance(p, dict) else None
    acct = acct if isinstance(acct, dict) else {}
    extra = acct.get("hasExtraUsageEnabled")
    return {"organization_type": _word(acct.get("organizationType")), "rate_limit_tier": _word(acct.get("organizationRateLimitTier")),
            "billing_type": _word(acct.get("billingType")), "subscription_created_at": _instant(acct.get("subscriptionCreatedAt")),
            "extra_usage_enabled": extra if isinstance(extra, bool) else None}


def build_observed(slug: str, token: str | None, directory: str, *, probe: Callable[..., dict], read_signin: Callable[..., dict],
                   now: Callable[[], float]) -> dict:
    out: dict[str, Any] = {"read_at": util.iso_ms(now())}
    if not token:
        out.update(status="no-token", error="the template holds no CLAUDE_CODE_OAUTH_TOKEN")
    else:
        p = probe(token)
        if p.get("status") != "ok":
            out.update(status="read-failed", error=f"the inference probe gave no reading{' (HTTP ' + str(p['http']) + ')' if p.get('http') else ''}")
        else:
            out.update(status="ok", organization_id=p.get("organization_id"), workspace_id=p.get("workspace_id"),
                       five_hour=_window(p.get("five_hour")), seven_day=_window(p.get("seven_day")),
                       weekly_reset=weekly_reset(p.get("seven_day")),
                       overage=p.get("overage") or {"status": None, "disabled_reason": None})
    # A failed read carries its status and error and nothing else: the sign-in's plan and meters are not added
    # beside it, or the file would hold figures next to "read-failed".
    # A link is no sign-in, as `fabric-accounts read` treats it (usage.account_slugs): it could be another account's.
    if out["status"] == "ok" and os.path.isdir(directory) and not os.path.islink(directory) \
            and os.path.exists(os.path.join(directory, ".credentials.json")):
        out.update(signin_profile(directory))
        r = read_signin(directory)
        if r.get("status") == "ok":
            out["model_weekly"] = [{"model": _str(lim.get("model")), "percent": _percent(lim.get("percent")),
                                    "resets_at": _instant(lim.get("resets_at"))}
                                   for lim in r.get("limits") or [] if lim.get("kind") == "weekly_scoped"]
        else:
            # Fixed text, not the harness's: its error is free text cut at 200 characters, which can leave the front
            # of a token that scrub() (which matches whole tokens) would not recognise.
            out["signin"] = {"status": r.get("status"), "error": "the sign-in's /usage read did not give a report"}
    return out


# ── the file: one key spliced in, the rest untouched ───────────────────────────────────────────

class FileRefused(Exception):
    """The existing file cannot take the key without being rewritten; the message names why, never a value."""


def _no_constant(name: str) -> Any:
    raise ValueError(name)


_DECODER = json.JSONDecoder(parse_constant=_no_constant)
_WS = " \t\r\n"


def _members(text: str) -> tuple[int, int, list[tuple[str, int, int]]]:
    """(index of the opening brace, index of the first key or the closing brace, [(key, start of value, end of value)])."""
    def skip(i: int) -> int:
        while i < len(text) and text[i] in _WS:
            i += 1
        return i

    try:
        i = skip(0)
        if i >= len(text) or text[i] != "{":
            raise FileRefused("not a JSON object")
        open_at, i = i, skip(i + 1)
        members: list[tuple[str, int, int]] = []
        first_key_at = i
        while i < len(text) and text[i] != "}":
            if members:
                if text[i] != ",":
                    raise FileRefused("not valid JSON")
                i = skip(i + 1)
            k, i = _DECODER.raw_decode(text, i)
            i = skip(i)
            if not isinstance(k, str) or i >= len(text) or text[i] != ":":
                raise FileRefused("not valid JSON")
            vs = skip(i + 1)
            _, ve = _DECODER.raw_decode(text, vs)
            members.append((k, vs, ve))
            i = skip(ve)
        if i >= len(text) or text[i:].strip(_WS) != "}":
            raise FileRefused("not valid JSON")
    except (ValueError, RecursionError):   # a document nested past the decoder's stack is a bad document
        raise FileRefused("not valid JSON") from None
    return open_at, first_key_at, members


def set_key(text: str, key: str, value: Any) -> str:
    """`text` (a JSON object) with `key` set to `value`, every other byte as it was."""
    open_at, first_key_at, members = _members(text)
    same = [m for m in members if m[0] == key]
    if len(same) > 1:
        raise FileRefused(f"the key {key!r} is there twice")
    gap = text[open_at + 1:first_key_at]
    pretty = "\n" in gap or not members
    indent = gap[gap.rindex("\n") + 1:] if "\n" in gap else "  "
    body = json.dumps(value, ensure_ascii=False, allow_nan=False, **({"indent": indent or "  "} if pretty else {}))
    body = body.replace("\n", "\n" + indent) if pretty else body
    if same:
        _, vs, ve = same[0]
        return text[:vs] + body + text[ve:]
    member = f"{json.dumps(key)}: {body}"
    if not members:
        return text[:open_at + 1] + "\n" + indent + member + "\n" + text[open_at + 1:]
    end = members[-1][2]
    return text[:end] + "," + ("\n" + indent if pretty else " ") + member + text[end:]


def set_nested_key(text: str, key: str, subkey: str, value: Any) -> str:
    """`text` with `key`'s object holding `subkey` = `value`, every other byte of the file and of that object as it was.
    A file without `key` gets {subkey: value}; a `key` that is not an object is refused, not replaced."""
    _, _, members = _members(text)
    same = [m for m in members if m[0] == key]
    if len(same) != 1:
        return set_key(text, key, {subkey: value})   # absent, or twice (set_key refuses it by name)
    _, vs, ve = same[0]
    inner = text[vs:ve]
    if not inner.startswith("{"):
        raise FileRefused(f"the key {key!r} is not an object")
    return text[:vs] + set_key(inner, subkey, value) + text[ve:]


def new_file(slug: str, value: Any) -> str:
    return json.dumps({"account": slug, KEY: value}, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


# ── the store ───────────────────────────────────────────────────────────────────────────────

def store_tokens() -> dict[str, str | None]:
    """Every template by slug, its token or None. In-process; decrypts the template entries and nothing else."""
    from secretstore import entries
    named = [n for n in entries.names() if n.startswith(TEMPLATE_PREFIX)]
    vals = entries.values(only=named)
    return {n[len(TEMPLATE_PREFIX):].lower().replace("_", "-"): vals.get(n) or None for n in named}


def account_path(slug: str) -> str:
    from secretstore.core import store_dir
    return os.path.join(store_dir(), "settings", "accounts", f"{slug}.json")


def read_text(path: str) -> str | None:
    """The file's text; None if absent. Never through a link (settings-put refuses one too)."""
    try:
        # O_NONBLOCK: a FIFO with no writer would hold this open, and the store's write lock with it.
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except OSError as e:
        raise FileRefused(e.strerror or "unreadable") from None
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise FileRefused("not a plain file")
        try:
            return fh.read().decode("utf-8")
        except UnicodeDecodeError:
            raise FileRefused("not UTF-8") from None
        except OSError as e:
            raise FileRefused(e.strerror or "unreadable") from None


def store_put(tree: str, expect_head: str | None = None) -> dict:
    from secretstore.settings import settings_put
    return settings_put(tree, expect_head=expect_head)


def store_head() -> str:
    from secretstore.core import store_dir
    from secretstore.settings import remote_tip
    return remote_tip(store_dir())


def _locked() -> Any:
    from secretstore.core import store_dir
    from secretstore.entries import _before_write
    from secretstore.lock import write_lock
    @contextlib.contextmanager
    def cm():
        s = store_dir()
        with write_lock(s):
            _before_write(s)   # the files are read on the remote's head: whole-file replacement must not lose a newer edit
            yield store_head()   # settings-put refuses if the store moves past it before the write
    return cm()


def status_text(o: Mapping[str, Any]) -> str:
    return o["status"] + (f"; sign-in {o['signin']['status']}" if "signin" in o else "")


PIECE = 8   # a whole value this long that sits inside a token is the token's
FRAGMENT = 12   # a run of this many characters of a token is the token's, whatever the rest of the string is


def _holds_fragment(v: str, secret: str) -> bool:
    return len(secret) >= FRAGMENT and any(secret[i:i + FRAGMENT] in v for i in range(len(secret) - FRAGMENT + 1))


def scrub(v: Any, secrets: Sequence[str]) -> Any:
    if isinstance(v, str):
        # A lone surrogate (from the harness's output) cannot be written as UTF-8 and would fail every account's write.
        v = v.encode("utf-8", "replace").decode("utf-8")
        for s in secrets:
            v = v.replace(s, "[token]")
        # Not only the whole token: a string a reply made out of part of one (an id, a cut-off error) is dropped whole,
        # and so is a short value that is itself a piece of one (no field of ours is a run of a token's characters).
        return "[token]" if any(_holds_fragment(v, s) or (len(v) >= PIECE and v in s) for s in secrets) else v
    if isinstance(v, dict):
        return {k: scrub(x, secrets) for k, x in v.items()}
    if isinstance(v, list):
        return [scrub(x, secrets) for x in v]
    return v


def main(argv: Sequence[str] | None = None, *, home: str | None = None, env: Mapping[str, str] | None = None,
         tokens: Callable[[], dict[str, str | None]] = store_tokens, path_of: Callable[[str], str] = account_path,
         put: Callable[..., dict] = store_put, locked: Callable[[], Any] = _locked,
         probe: Callable[..., dict] = usage.probe_account, read_signin: Callable[..., dict] = usage.read_account,
         now: Callable[[], float] = lambda: time.time() * 1000,
         say: Callable[[str], None] = lambda m: print(m, file=sys.stderr)) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv not in ([], ["--write"]):
        say(USAGE)
        return 2
    write = bool(argv)
    home = os.path.expanduser("~") if home is None else home
    directory = usage.accounts_dir(home, env)
    try:
        if write:
            # The templates are read on the remote's head, not on a local copy that may be behind it (a rotated token
            # or a new template). The lock is let go for the network probes, and taken again to write: the head must
            # be the same then, or what was probed is not what the store holds.
            with locked() as head0:
                held = tokens()
        else:
            head0, held = None, tokens()   # a dry run reads the local copy and says nothing of the remote
    except Exception as e:  # noqa: BLE001 — the store's errors are its own one-liners; a value is never in them
        say(f"fabric-accounts: the templates could not be read: {str(e)[:160]}")
        return 1
    if not held:
        say("fabric-accounts: no template in this store (fabric-secrets store template-set <slug>)")
        return 1
    secrets = [t for t in held.values() if t]
    failed = False
    observed: dict[str, dict] = {}
    for slug in sorted(held):
        o = build_observed(slug, held[slug], os.path.join(directory, slug), probe=probe,
                           read_signin=lambda d: read_signin(d, home=home), now=now)
        observed[slug] = scrub(o, secrets)
        # A sign-in that was there and did not read is a lost read too: the per-model meter stops being collected.
        failed = failed or o["status"] != "ok" or "signin" in o
    texts: dict[str, str | None] = {}
    result: dict[str, str] = {}

    def render(slug: str) -> str:
        t = texts[slug]
        return new_file(slug, observed[slug]) if t is None else set_key(t, KEY, observed[slug])

    def gather() -> None:
        nonlocal failed
        for slug in observed:
            try:
                texts[slug] = read_text(path_of(slug))
                render(slug)
                result[slug] = "create" if texts[slug] is None else "update"
            except FileRefused as e:
                result[slug] = f"refused: {e}"
                failed = True

    if not write:
        gather()
        for slug in observed:
            print(f"{slug}: {status_text(observed[slug])}; would {result[slug]} settings/accounts/{slug}.json" if not result[slug].startswith("refused")
                  else f"{slug}: {result[slug]}")
            print(json.dumps({KEY: observed[slug]}, indent=2, ensure_ascii=False))
        return 1 if failed else 0
    try:
        with locked() as head, tempfile.TemporaryDirectory(prefix="observe-") as tree:
            if head != head0:
                raise RuntimeError("the store moved while the accounts were being read (a newer commit arrived); nothing written; run it again")
            gather()
            os.makedirs(os.path.join(tree, "accounts"), mode=0o700)
            for slug in observed:
                if result[slug].startswith("refused"):
                    continue
                with open(os.path.join(tree, "accounts", f"{slug}.json"), "w", encoding="utf-8") as fh:
                    fh.write(render(slug))
            r = put(tree, expect_head=head) if any(not v.startswith("refused") for v in result.values()) else {"changed": False}
    except Exception as e:  # noqa: BLE001 — a store refusal is one line, never a traceback
        # When the push is what failed, the commit already exists locally and the next settings-put pushes it.
        text = str(scrub(str(e), secrets))[:200]
        # The store's own refusals say whether a commit stands; one that says "nothing written" needs no hedge.
        say(f"fabric-accounts: the store refused or failed: {text}" + ("" if "nothing written" in text else " (a commit may be made but not pushed)"))
        return 1
    for slug in observed:
        print(f"{slug}: {status_text(observed[slug])}; {result[slug]}{'' if result[slug].startswith('refused') else 'd'}")
    print(f"settings: {'committed ' + str(r.get('commit')) if r.get('changed') else 'unchanged'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
