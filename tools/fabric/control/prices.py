"""tools/fabric/control/prices.py — `fabric-ctl <login|all> tokens --usd`: what the counts a login's control agent returned cost at the
API's list prices, from the owner's table (routing/model-prices.json).

Priced HERE, in the operator's ctl, and never in agentd: a price change is an edit of the table, not an upgrade of every account. The
agentd only splits its counts where this module asks (`tier_edges`: a model whose price depends on the size of the prompt is
counted apart per tier, because a day's sums cannot say which tier each request fell in).

The accounts are flat-rate plans: the figure is what the same tokens WOULD cost at list price, never a bill, and every place it is
shown says so. What cannot be priced is said, never 0: a model the table lacks is `unpriced`, and a total names what it left out.
A table that cannot be read, or whose shape is not the one this reads, refuses the command before anything is asked: a guessed
price is worse than no figure."""
from __future__ import annotations

import datetime
import json
import math
import os
import re
from decimal import Context, Decimal
from typing import Any, Mapping

FILE = os.path.join("routing", "model-prices.json")
SCHEMA = 1
RATES = ("input", "output", "cache_write_5m", "cache_write_1h", "cache_read")
TIER_COUNTS = ("requests", "input", "output", "cache_read", "cache_write_5m", "cache_write_1h", "cache_write_unsplit")
MILLION = Decimal(1000000)
BASIS = "API list-price equivalent"
# The owner's number (j1631 reply): a table is read as old past this many days, and the output says so under the figures.
STALE_DAYS = 90


# round() of a Decimal works in the default 28 digits and raises past them; a sum of many hostile-sized cells is far past.
_MONEY = Context(prec=80)


def money(d: Decimal) -> float:
    return float(d.quantize(Decimal("0.000001"), context=_MONEY))


class PriceError(Exception):
    """The table cannot be used; the message says which fact is wrong."""


# A rate above this is a typo, not a price (per million tokens), and bounding it bounds every cost summed below.
RATE_CEILING = 1e6
# What the op's clean_tiers keeps (ops.usage.MAX_TIER_*, equal by test): a table past either would be silently left unsplit there.
MAX_TIER_MODELS = 64
MAX_TIER_EDGES = 8
# No token count reaches this; the op caps a request's counts at the same figure (ops.usage.COUNT_CEILING). A reply that
# carries more is damaged or hostile, and its model is left unpriced rather than priced from it.
COUNT_CEILING = 2.0 ** 63


def _finite(v: Any) -> bool:
    """A real number that is not a bool and is finite. An integer too large for a float is not finite here (isfinite raises)."""
    try:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    except OverflowError:
        return False


def _num(v: Any) -> bool:
    return _finite(v) and 0 <= v <= RATE_CEILING


def _rates(spec: Any, where: str) -> dict[str, Decimal]:
    if not isinstance(spec, dict):
        raise PriceError(f"{where}: not an object")
    bad = [k for k in RATES if not _num(spec.get(k))]
    if bad:
        raise PriceError(f"{where}: {', '.join(bad)} is not a number from 0 to {RATE_CEILING:g} (USD per million tokens)")
    return {k: Decimal(str(spec[k])) for k in RATES}


def parse(doc: Any) -> dict[str, Any]:
    """The table as {as_of, source, models: {name: [(max_prompt_tokens | None, {rate: Decimal})...]}}: one tier for a model with
    one price. Refuses what it does not read: another schema, currency or unit, a tier list that is not ascending and open at the end."""
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        raise PriceError(f"schema is not {SCHEMA}")
    if doc.get("currency") != "USD" or doc.get("unit") != "per_million_tokens":
        raise PriceError("currency and unit are not USD per_million_tokens")
    as_of, models = doc.get("as_of"), doc.get("models")
    if not isinstance(as_of, str) or not as_of or not isinstance(models, dict):
        raise PriceError("as_of or models missing")
    out: dict[str, list[tuple[float | None, dict[str, Decimal]]]] = {}
    tiered = 0
    for name, spec in models.items():
        if isinstance(spec, dict) and "tiers" in spec:
            tiers = spec["tiers"]
            if not isinstance(tiers, list) or not tiers or any(not isinstance(t, dict) for t in tiers):
                raise PriceError(f"{name}: tiers is not a list of objects")
            edges = [t.get("max_prompt_tokens") for t in tiers]
            if edges[-1] is not None or any(not (_finite(e) and e > 0) for e in edges[:-1]) \
                    or any(a >= b for a, b in zip(edges[:-2], edges[1:-1])):
                raise PriceError(f"{name}: max_prompt_tokens must be positive numbers in ascending order, and the last tier names none")
            if len(tiers) > MAX_TIER_EDGES + 1:
                raise PriceError(f"{name}: {len(tiers)} tiers; at most {MAX_TIER_EDGES + 1} a model are read")
            # Only a model of two tiers or more is sent to the op (tier_edges); one open tier is a flat price written long.
            tiered += len(tiers) > 1
            if tiered > MAX_TIER_MODELS:
                raise PriceError(f"{name}: more than {MAX_TIER_MODELS} models priced by prompt size are read")
            out[name] = [(t.get("max_prompt_tokens"), _rates(t, f"{name} tier {i + 1}")) for i, t in enumerate(tiers)]
        else:
            out[name] = [(None, _rates(spec, name))]
    return {"as_of": as_of, "source": doc.get("source") if isinstance(doc.get("source"), str) else None, "models": out}


def age_days(as_of: str, now: float) -> int | None:
    """Whole days from the table's date to `now` (epoch seconds, UTC), or None when `as_of` is no date: an unreadable date is an
    age not known, never 0 and never fresh. A date after today is a negative age, which no warning treats as old."""
    # fromisoformat also takes 20261230 and 2026-W52-3 (3.11+), which the table's schema does not: those are no date here.
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of):
        return None
    try:
        then = datetime.date.fromisoformat(as_of)
    except ValueError:
        return None
    return (datetime.datetime.fromtimestamp(now, datetime.timezone.utc).date() - then).days


def load(path: str) -> dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        return parse(doc)
    except PriceError as e:
        raise PriceError(f"{path}: {e}") from e
    except OSError as e:
        raise PriceError(f"{path} cannot be read ({e.strerror or type(e).__name__})") from e
    except (ValueError, RecursionError) as e:   # a table nested deeper than the parser's stack is no table
        raise PriceError(f"{path} is not JSON ({type(e).__name__})" if isinstance(e, RecursionError) else f"{path} is not JSON ({e})") from e


def tier_edges(table: Mapping[str, Any]) -> dict[str, list[float]]:
    """{model: thresholds} for each model the table prices by prompt size: what the op is asked to split the counts at."""
    return {m: [e for e, _ in tiers[:-1]] for m, tiers in table["models"].items() if len(tiers) > 1}  # type: ignore[misc]


def _count(v: Any) -> Decimal | None:
    return Decimal(str(v)) if _finite(v) and 0 <= v < COUNT_CEILING else None


def _cost(rates: Mapping[str, Decimal], c: Mapping[str, Any]) -> tuple[Decimal, Decimal] | None:
    """(usd, unsplit cache-write tokens) of one set of counts; None when a count is missing or is no number. A write whose
    lifetime the record did not give is priced at the 5-minute rate, the cheaper of the two, and counted so it can be said."""
    n = {k: _count(c.get(k)) for k in ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h", "cache_write_unsplit")}
    if any(v is None for v in n.values()):
        return None
    usd = (n["input"] * rates["input"] + n["output"] * rates["output"] + n["cache_read"] * rates["cache_read"]  # type: ignore[operator]
           + n["cache_write_5m"] * rates["cache_write_5m"] + n["cache_write_1h"] * rates["cache_write_1h"]  # type: ignore[operator]
           + n["cache_write_unsplit"] * rates["cache_write_5m"]) / MILLION  # type: ignore[operator]
    return usd, n["cache_write_unsplit"]  # type: ignore[return-value]


def price_model(table: Mapping[str, Any], model: str, entry: Any) -> tuple[Decimal, Decimal] | None:
    """What one model's counts of one entry cost, None when they cannot be priced: the model is not in the table, or the entry
    lacks what the price needs (a split an older agentd did not make, a tier split that does not add up to its requests)."""
    tiers = table["models"].get(model)
    if tiers is None or not isinstance(entry, dict):
        return None
    if len(tiers) == 1:
        return _cost(tiers[0][1], entry)
    split = entry.get("tiers")
    if not isinstance(split, list) or len(split) != len(tiers) or any(not isinstance(b, dict) for b in split):
        return None
    parts = [_cost(rates, b) for (_, rates), b in zip(tiers, split)]
    asked = [_count(b.get("requests")) for b in split]
    if any(p is None for p in parts) or None in asked or sum(asked, Decimal(0)) != _count(entry.get("requests")):  # type: ignore[arg-type]
        return None
    return sum((p[0] for p in parts), Decimal(0)), sum((p[1] for p in parts), Decimal(0))  # type: ignore[index]


NO_PRICE, NO_SPLIT, BAD_COUNTS, NO_DETAIL = "not in the price table", "no tier split from its agentd", "a count missing or out of range", "no per-model detail"
NO_SUM = "its tier split does not add up to its requests"


def reason(table: Mapping[str, Any], model: str, entry: Any) -> str:
    """Why price_model gave None, for the note that names what a total left out: said as it is, never one reason for all."""
    tiers = table["models"].get(model)
    if tiers is None:
        return NO_PRICE
    if len(tiers) > 1 and not (isinstance(entry, dict) and isinstance(entry.get("tiers"), list) and len(entry["tiers"]) == len(tiers)):
        return NO_SPLIT
    if len(tiers) > 1:
        split = entry["tiers"]
        counted = [_count(b.get("requests")) if isinstance(b, dict) else None for b in split]
        whole = all(isinstance(b, dict) and _cost(rates, b) is not None for (_, rates), b in zip(tiers, split)) and None not in counted
        total = _count(entry.get("requests"))
        if whole and total is not None and sum(counted, Decimal(0)) != total:  # type: ignore[arg-type]
            return NO_SUM
    return BAD_COUNTS


def summarize(table: Mapping[str, Any], entries: list) -> dict[str, Any]:
    """The claude path of day entries priced: {usd, priced_models, unsplit_cache_write_tokens, unpriced: {model: {requests, equiv, reason}}}.
    `usd` is the sum of what could be priced; `unpriced` is what was left out of it. An entry that carries no per-model detail
    (the reply was too large for it, or an agentd that predates it) is left out whole under `(no per-model detail)`."""
    usd, unsplit, priced = Decimal(0), Decimal(0), 0
    left: dict[str, dict[str, Any]] = {}

    def leave(model: str, requests: Any, equiv: Any, why: str) -> None:
        cell = left.setdefault(model, {"requests": 0, "equiv": 0, "reason": why})
        if cell["reason"] != why:
            cell["reason"] = "several reasons"
        for k, v in (("requests", requests), ("equiv", equiv)):
            cell[k] = cell[k] + v if _finite(v) and isinstance(cell[k], (int, float)) else "unknown"
    for e in entries:
        c = e.get("claude") if isinstance(e, dict) else None
        if not isinstance(c, dict):
            leave("(no per-model detail)", "unknown", "unknown", NO_DETAIL)
            continue
        models = c.get("models")
        # An agentd writes `{}` only beside 0 requests (and `fit` drops the key), so `{}` beside requests is a reply that does not add up:
        # no detail, never a login that cost nothing.
        if not isinstance(models, dict) or (not models and c.get("requests") != 0):
            if c.get("requests") != 0:
                leave("(no per-model detail)", c.get("requests"), c.get("equiv"), NO_DETAIL)
            continue
        for model, m in models.items():
            got = price_model(table, model, m)
            if got is None:
                leave(model, m.get("requests") if isinstance(m, dict) else "unknown", m.get("equiv") if isinstance(m, dict) else "unknown",
                      reason(table, model, m))
            else:
                usd, unsplit, priced = usd + got[0], unsplit + got[1], priced + 1
    return {"usd": money(usd), "priced_models": priced, "unsplit_cache_write_tokens": int(unsplit), "unpriced": left}


def valid(s: Any) -> bool:
    """A summary this module made, whole: what a reply could forge is read only through this."""
    return (isinstance(s, dict) and _finite(s.get("usd")) and isinstance(s.get("priced_models"), int) and not isinstance(s.get("priced_models"), bool)
            and isinstance(s.get("unsplit_cache_write_tokens"), int) and not isinstance(s.get("unsplit_cache_write_tokens"), bool)
            and isinstance(s.get("unpriced"), dict)
            and all(isinstance(c, dict) and {"requests", "equiv", "reason"} <= c.keys() for c in s["unpriced"].values()))


def merge(parts: list[Mapping[str, Any]]) -> dict[str, Any]:
    """The sum of summaries, for a login's total, an account's, the fleet's."""
    left: dict[str, dict[str, Any]] = {}
    for p in parts:
        for model, cell in p["unpriced"].items():
            into = left.setdefault(model, {"requests": 0, "equiv": 0, "reason": cell["reason"]})
            if into["reason"] != cell["reason"]:
                into["reason"] = "several reasons"
            for k in ("requests", "equiv"):
                v = cell[k]
                into[k] = into[k] + v if isinstance(v, (int, float)) and isinstance(into[k], (int, float)) else "unknown"
    return {"usd": money(sum((Decimal(str(p["usd"])) for p in parts), Decimal(0))),
            "priced_models": sum(p["priced_models"] for p in parts),
            "unsplit_cache_write_tokens": sum(p["unsplit_cache_write_tokens"] for p in parts), "unpriced": left}


def _scrub(t: Any) -> None:
    """Remove every `usd` a reply carries where a figure of ctl's own would stand or be read next to one: on the tokens section, on its
    models, and on each day entry's claude and broker paths and their models. A figure is ctl's own or absent: a row this run does not
    price (its tokens section is not ok) is still read by the --by tables when it holds a series, and would otherwise show what its
    sender wrote."""
    def clean(node: Any) -> None:
        if isinstance(node, dict):
            node.pop("usd", None)
            for m in node["models"].values() if isinstance(node.get("models"), dict) else []:
                if isinstance(m, dict):
                    m.pop("usd", None)
    clean(t)
    series = t.get("days_series") if isinstance(t, dict) else None
    for e in series if isinstance(series, list) else []:
        for path in ("claude", "broker"):
            clean(e.get(path) if isinstance(e, dict) else None)


def annotate(table: Mapping[str, Any], rs: list) -> None:
    """Add what the table says to every answered row, in place and only when asked for: `usd` on each day entry's claude path, on
    each of its models (the number, or "unpriced"), and a row total with the table's date; "unknown" on a row whose answer has no
    per-day series (an older agentd, or one too large), never 0."""
    meta = {"as_of": table["as_of"], "source": table["source"], "basis": BASIS, "currency": "USD"}
    if "age_days" in table:
        # ctl's clock, set by main; None is an as_of that is no date. A JSON reader sees the age the table notes print.
        meta["age_days"] = table["age_days"]
    for r in rs:
        t = r.get("tokens")
        _scrub(t)
        if not (r.get("status") == "ok" and isinstance(t, dict) and t.get("status") == "ok"):
            continue
        series = t.get("days_series")
        if not isinstance(series, list):
            r["usd"] = {**meta, "total": "unknown"}
            continue
        parts = []
        for e in series:
            # An entry that is no object is still part of the total: it is summarized, so it is named left out and not dropped
            # from a sum that would then read as whole.
            figure = summarize(table, [e])
            parts.append(figure)
            c = e.get("claude") if isinstance(e, dict) else None
            if not isinstance(c, dict):
                continue
            c["usd"] = figure
            for model, m in (c.get("models") or {}).items() if isinstance(c.get("models"), dict) else []:
                got = price_model(table, model, m)
                if isinstance(m, dict):
                    m["usd"] = "unpriced" if got is None else money(got[0])
        r["usd"] = {**meta, "total": merge(parts)}
