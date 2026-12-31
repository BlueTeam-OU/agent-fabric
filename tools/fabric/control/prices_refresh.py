"""tools/fabric/control/prices_refresh.py — `fabric-prices refresh [--dry-run]`: routing/model-prices.json rewritten from OpenRouter's
public model list, and the diff against the file it replaces printed. It never commits: the table is the owner's, who reviews and
commits each refresh (j227, addendum 3 of the --usd request).

OpenRouter's body is untrusted data. Only numbers are taken from it, each field type-checked and bounded; one that is not a price
refuses the whole refresh, by model and field name, and the file is left as it was. What the body does not carry is never guessed:
the table's `overrides` block holds the owner's facts for those (cache_write_1h, prompt-size tiers, a model OpenRouter lacks), is
copied through untouched, and a model is written only when all five rates are known. A table without an `overrides` block is
refused rather than read as "none", because the refresh would then drop every model that needs one.

What a `model` entry's `source` says: "openrouter" when the prices OpenRouter carries (input, output, cache_read, cache_write_5m)
came from it; "override" when the model, or one of those, came from the overrides block. A cache_write_1h from the overrides block
does not mark the model: OpenRouter has no such field, so every model would read "override"."""
from __future__ import annotations

import argparse
import datetime
import http.client
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from decimal import Decimal, localcontext
from typing import Any, Callable, Mapping, TextIO

from control import prices

URL = "https://openrouter.ai/api/v1/models"
USER_AGENT = "fabric-prices/1"
TIMEOUT_S = 30
# The list is a few hundred KiB; a body past this is not it.
MAX_BODY = 32 * 1024 * 1024
# OpenRouter's per-token field -> the table's per-million field.
FIELDS = {"prompt": "input", "completion": "output", "input_cache_read": "cache_read", "input_cache_write": "cache_write_5m"}
# Providers whose models our transcripts and ledger carry, and what the id's name part needs to become the id they carry.
PROVIDERS = {"anthropic/": lambda n: n.replace(".", "-"), "openai/": lambda n: n}
NAME = re.compile(r"[a-z0-9][a-z0-9_.-]*", re.ASCII)
# The decimal strings OpenRouter writes per-token prices as ("0.000004", "5e-7"); "-1" (its dynamic-routing marker), "NaN",
# "Infinity", "1_0" and anything else are no price.
PRICE = re.compile(r"\d{1,30}(\.\d{1,30})?([eE][-+]?\d{1,3})?", re.ASCII)
MILLION = Decimal(1000000)
OVERRIDE_KEYS = frozenset(prices.RATES) | {"tiers"}


class RefreshError(Exception):
    """A refresh that is refused; the message names the fact that is wrong."""


def map_id(or_id: str) -> str | None:
    """The id our transcripts carry for an OpenRouter id, None for what the table does not take: another provider, a suffixed
    variant (`:batch`, `:thinking`, `:free`: the same model on other terms, never a price of the model itself), an odd name."""
    for prefix, rename in PROVIDERS.items():
        if or_id.startswith(prefix):
            name = rename(or_id[len(prefix):])
            return name if ":" not in or_id and NAME.fullmatch(name) else None
    return None


def per_million(raw: Any, where: str) -> Decimal:
    """One per-token price string as USD per million tokens; refused by `where` when it is not a price."""
    if not isinstance(raw, str) or not PRICE.fullmatch(raw):
        raise RefreshError(f"{where}: {raw!r:.40} is not a per-token price (a decimal string)")
    try:
        with localcontext() as ctx:
            ctx.prec = 60
            v = Decimal(raw) * MILLION
    except ArithmeticError:
        raise RefreshError(f"{where}: {raw!r:.40} is not a per-token price (a decimal string)") from None
    if v > Decimal(str(prices.RATE_CEILING)):
        raise RefreshError(f"{where}: {raw!r:.40} is above {prices.RATE_CEILING:g} USD per million tokens")
    return v.normalize()


def read_models(body: Any) -> tuple[dict[str, dict[str, Decimal]], list[str]]:
    """{table id: {rate: Decimal}} for every model of the body the table takes, and the ids left out as unmapped. Only the four
    fields of FIELDS are read, whichever of them a model carries; two OpenRouter ids that map to one are refused."""
    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, list):
        raise RefreshError("the body is not {\"data\": [...]}")
    found: dict[str, dict[str, Decimal]] = {}
    origin: dict[str, str] = {}
    unmapped: list[str] = []
    for i, item in enumerate(data):
        or_id = item.get("id") if isinstance(item, dict) else None
        if not isinstance(or_id, str):
            raise RefreshError(f"data[{i}] has no id string")
        if not or_id.startswith(tuple(PROVIDERS)):
            continue
        name = map_id(or_id)
        if name is None:
            unmapped.append(or_id[:80])
            continue
        if name in origin:
            raise RefreshError(f"{origin[name]} and {or_id[:80]} both map to {name}")
        origin[name] = or_id[:80]
        pricing = item.get("pricing")
        if not isinstance(pricing, dict):
            raise RefreshError(f"{or_id[:80]}: pricing is not an object")
        found[name] = {field: per_million(pricing[src], f"{or_id[:80]} pricing.{src}") for src, field in FIELDS.items() if src in pricing}
    return found, unmapped


def _scalar(v: Any) -> str:
    if v is None or isinstance(v, str):
        return json.dumps(v)
    return format(Decimal(str(v)).normalize(), "f")


def _inline(entry: Mapping[str, Any]) -> str:
    return "{" + ", ".join(f"{json.dumps(k)}: {_scalar(v)}" for k, v in entry.items()) + "}"


def _entry(entry: Mapping[str, Any]) -> str:
    """One model or override on one line, a tiered one with a line to each tier (the layout the committed table has)."""
    if "tiers" not in entry:
        return _inline(entry)
    head = "".join(f"{json.dumps(k)}: {_scalar(v)}, " for k, v in entry.items() if k != "tiers")
    return "{" + head + '"tiers": [\n' + ",\n".join("      " + _inline(t) for t in entry["tiers"]) + "\n    ]}"


def render(doc: Mapping[str, Any]) -> str:
    def block(name: str, entries: Mapping[str, Any]) -> str:
        return f'  "{name}": {{\n' + ",\n".join(f"    {json.dumps(k)}: {_entry(v)}" for k, v in entries.items()) + "\n  }"
    head = "".join(f'  "{k}": {_scalar(doc[k])},\n' for k in ("schema", "as_of", "currency", "unit", "source"))
    return "{\n" + head + block("overrides", doc["overrides"]) + ",\n" + block("models", doc["models"]) + "\n}\n"


def build(current: Any, found: Mapping[str, Mapping[str, Decimal]], today: str, source: str) -> tuple[dict[str, Any], list[str]]:
    """The refreshed table from the current one (whose `overrides` and model order it keeps) and what the body carried, and the
    notes of what was left out. Refused when the result is not a table prices.parse reads, or holds no model."""
    if not isinstance(current, dict):
        raise RefreshError("the table is not an object")
    # What a refresh writes by itself is these five; another value or key would be rewritten or dropped without a diff line.
    if (current.get("schema"), current.get("currency"), current.get("unit")) != (prices.SCHEMA, "USD", "per_million_tokens"):
        raise RefreshError("the table's schema, currency and unit are not 1, USD, per_million_tokens: the refresh writes only those")
    extra = sorted(set(current) - {"schema", "as_of", "currency", "unit", "source", "overrides", "models"})
    if extra:
        raise RefreshError(f"the table has top-level keys the refresh would drop: {', '.join(ascii(k) for k in extra)}")
    overrides = current.get("overrides")
    if not isinstance(overrides, dict):
        raise RefreshError("the table has no `overrides` block (an object, {} for none); the refresh will not guess what OpenRouter lacks")
    for name, o in overrides.items():
        if not isinstance(o, dict) or not o or not set(o) <= OVERRIDE_KEYS or ("tiers" in o and len(o) > 1):
            raise RefreshError(f"overrides.{name}: an object of rates ({', '.join(prices.RATES)}), or of `tiers` alone")
        for k in o.keys() - {"tiers"}:
            if not prices._num(o[k]):
                raise RefreshError(f"overrides.{name}.{k}: not a number from 0 to {prices.RATE_CEILING:g}")
        tiers = o.get("tiers", [])
        if not isinstance(tiers, list) or not all(isinstance(t, dict) for t in tiers):
            raise RefreshError(f"overrides.{name}.tiers: not a list of objects")
        for i, t in enumerate(tiers):
            for k, v in t.items():
                if k == "max_prompt_tokens":
                    ok = v is None or prices._finite(v)
                else:
                    ok = k in prices.RATES and prices._num(v)
                if not ok:
                    raise RefreshError(f"overrides.{name}.tiers[{i}].{ascii(k)}: not a rate (0 to {prices.RATE_CEILING:g}) or a max_prompt_tokens")
    old = current.get("models")
    order = [n for n in (old if isinstance(old, dict) else {}) if n in found or n in overrides]
    order += sorted((found.keys() | overrides.keys()) - set(order))
    models: dict[str, Any] = {}
    incomplete: list[str] = []
    for name in order:
        o = overrides.get(name, {})
        if "tiers" in o:
            models[name] = {"source": "override", "tiers": o["tiers"]}
            continue
        rates: dict[str, Any] = {**found.get(name, {}), **o}
        marks = name not in found or any(k in o for k in FIELDS.values())
        missing = [k for k in prices.RATES if k not in rates]
        if missing:
            if name in overrides:
                raise RefreshError(f"{name}: OpenRouter and overrides.{name} together lack {', '.join(missing)}")
            incomplete.append(f"{name} (no {', '.join(missing)})")
            continue
        models[name] = {"source": "override" if marks else "openrouter", **{k: rates[k] for k in prices.RATES}}
    if not models:
        raise RefreshError("no model would be left in the table")
    doc = {"schema": prices.SCHEMA, "as_of": today, "currency": "USD", "unit": "per_million_tokens", "source": source,
           "overrides": overrides, "models": models}
    try:
        prices.parse(json.loads(render(doc)))
    except prices.PriceError as e:
        raise RefreshError(f"the refreshed table would not be readable: {e}") from e
    except (TypeError, AttributeError, ArithmeticError, ValueError) as e:   # an override whose tiers are not objects of numbers cannot be rendered
        raise RefreshError(f"the refreshed table would not be readable: an override is malformed ({type(e).__name__})") from e
    notes = []
    if incomplete:
        shown = ", ".join(incomplete[:8]) + (", …" if len(incomplete) > 8 else "")
        notes.append(f"left out {len(incomplete)} model(s) OpenRouter carries without all five rates and the overrides do not complete: {shown}")
    return doc, notes


def _flat(doc: Any) -> dict[str, dict[str, Any]]:
    """{model: {field: value}} of a table's models, tiers as `tiers[i].field`; numbers as Decimal so 0.20 and 0.2 are one price."""
    out: dict[str, dict[str, Any]] = {}
    models = doc.get("models") if isinstance(doc, dict) else None
    for name, spec in (models if isinstance(models, dict) else {}).items():
        flat: dict[str, Any] = {}
        for k, v in (spec.items() if isinstance(spec, dict) else []):
            if k == "tiers" and isinstance(v, list):
                for i, t in enumerate(v):
                    flat.update({f"tiers[{i}].{tk}": tv for tk, tv in (t.items() if isinstance(t, dict) else [])})
            else:
                flat[k] = v
        out[name] = {k: Decimal(str(v)) if isinstance(v, (int, float)) and not isinstance(v, bool) else v for k, v in flat.items()}
    return out


def _show(v: Any) -> str:
    return "(none)" if v is None else format(v.normalize(), "f") if isinstance(v, Decimal) else str(v)


def diff(old: Any, new: Mapping[str, Any]) -> list[str]:
    """What the refresh changes, by model and field. Prices compare as numbers; the overrides block is copied, never changed."""
    lines = [f"{k}: {old.get(k) if isinstance(old, dict) else None} -> {new[k]}" for k in ("as_of", "source")
             if not isinstance(old, dict) or old.get(k) != new[k]]
    was, now = _flat(old), _flat(new)
    for name in sorted(now.keys() - was.keys()):
        lines.append(f"+ {name}: " + ", ".join(f"{k} {_show(v)}" for k, v in now[name].items()))
    for name in sorted(was.keys() - now.keys()):
        lines.append(f"- {name}: " + ", ".join(f"{k} {_show(v)}" for k, v in was[name].items()))
    for name in sorted(now.keys() & was.keys()):
        for k in sorted(now[name].keys() | was[name].keys()):
            if now[name].get(k) != was[name].get(k):
                lines.append(f"~ {name} {k}: {_show(was[name].get(k))} -> {_show(now[name].get(k))}")
    lines.append("no price changed" if not (now.keys() ^ was.keys() or any(now[n] != was[n] for n in now)) else "")
    return [x for x in lines if x]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a: Any, **k: Any) -> None:   # the list is at one address; a redirect is not it
        return None


def fetch(url: str) -> Any:
    """The body at `url` as parsed JSON: no key, no header beyond a generic user agent, no redirect followed, a bounded read."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in ("127.0.0.1", "localhost", "::1")):
        raise RefreshError(f"{url}: not an https address")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=TIMEOUT_S) as resp:
            raw = resp.read(MAX_BODY + 1)
    except urllib.error.HTTPError as e:
        e.close()
        raise RefreshError(f"{url}: HTTP {e.code}") from None
    except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
        # The peer's own words (a bad status line) are shown escaped: a terminal acts on them raw.
        raise RefreshError(f"{url}: cannot be fetched ({ascii(str(getattr(e, 'reason', e)))[:200]})") from None
    if len(raw) > MAX_BODY:
        raise RefreshError(f"{url}: the body is over {MAX_BODY} bytes")
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        raise RefreshError(f"{url}: the body is not JSON") from None


def _write(path: str, text: str) -> None:
    """Replace the table whole or not at all; the file keeps its mode."""
    d = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(prefix=".model-prices.", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, os.stat(path).st_mode & 0o7777)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def refresh(path: str, body: Any, now: datetime.datetime, dry_run: bool, out: TextIO, err: TextIO, url: str = URL) -> None:
    try:
        with open(path, encoding="utf-8") as fh:
            current = json.load(fh)
    except OSError as e:
        raise RefreshError(f"{path} cannot be read ({e.strerror or type(e).__name__})") from e
    except (ValueError, RecursionError) as e:
        raise RefreshError(f"{path} is not JSON ({type(e).__name__})") from e
    found, unmapped = read_models(body)
    today = now.astimezone(datetime.timezone.utc).date().isoformat()
    doc, notes = build(current, found, today, f"{url} (OpenRouter's public model list), read {today}")
    if unmapped:
        notes.append(f"skipped {len(unmapped)} suffixed or oddly named id(s): {', '.join(ascii(u) for u in unmapped[:5])}" + (", …" if len(unmapped) > 5 else ""))
    for n in notes:
        print(f"fabric-prices: {n}", file=err)
    for line in diff(current, doc):
        print(line, file=out)
    if dry_run:
        print("dry run: nothing written", file=out)
        return
    _write(path, render(doc))
    print(f"wrote {path} (not committed: review it)", file=out)


def main(argv: list[str], fetcher: Callable[[str], Any] = fetch, clock: Callable[[], datetime.datetime] | None = None,
         out: TextIO | None = None, err: TextIO | None = None) -> int:
    out, err = out or sys.stdout, err or sys.stderr
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))
    ap = argparse.ArgumentParser(prog="fabric-prices", description="The USD price table (routing/model-prices.json) for fabric-ctl tokens --usd.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("refresh", help="rewrite the table from OpenRouter's public model list and print the diff; never commits")
    r.add_argument("--dry-run", action="store_true", help="print the diff and write nothing")
    r.add_argument("--table", default=os.path.join(root, prices.FILE), help=argparse.SUPPRESS)
    r.add_argument("--url", default=URL, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    try:
        refresh(args.table, fetcher(args.url), (clock or (lambda: datetime.datetime.now(datetime.timezone.utc)))(), args.dry_run, out, err, args.url)
    except RefreshError as e:
        print(f"fabric-prices: refresh refused, nothing written: {e}", file=err)
        return 1
    except OSError as e:
        print(f"fabric-prices: {e.strerror or type(e).__name__}: {e.filename or ''}", file=err)
        return 1
    return 0
