#!/usr/bin/env python3
"""fabric-ctl <login|all> tokens --usd (control/prices.py): the USD column at the API's list prices, priced in ctl from the owner's table
(routing/model-prices.json) over the counts the op returns. The oracle for "without --usd the output is as before" is the four tables
the command printed before the flag existed, pinned below from the commit that preceded it."""
from __future__ import annotations

import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
os.environ["FABRIC_CONTROL_CARRIER"] = "relay"   # as tests/test_control_ctl.py: an in-process ctl run must not reach the account's real carrier
from control import ctl, prices  # noqa: E402

def placed(*logins, host="h"):
    return [{"login": l, "host": host, "address": f"{host}/{l}"} for l in logins]

def reply(login, op, data):
    return {"kind": "reply", "from": f"h/{login}", "op": op, "data": data}

def cl(requests, inp, out, cr, w5, w1, un, models):
    d = {"requests": requests, "input": inp, "cache_write": w5 + w1 + un, "cache_read": cr, "output": out, "equiv": 123456, "cache_hit": 0.9,
         "cache_write_5m": w5, "cache_write_1h": w1, "cache_write_unsplit": un, "cold_requests": 1, "cold_equiv": 77}
    if models is not None:
        d["models"] = models
    return d

def m(requests, inp, out, cr, w5, w1, un, tiers=None):
    d = cl(requests, inp, out, cr, w5, w1, un, None)
    if tiers is not None:
        d["tiers"] = tiers
    return d

def bucket(requests, inp, out, cr, w5, w1, un):
    return {"requests": requests, "input": inp, "output": out, "cache_read": cr, "cache_write_5m": w5, "cache_write_1h": w1, "cache_write_unsplit": un}

def build():
    opus = m(2, 1000000, 100000, 10000000, 200000, 100000, 50000)
    haiku = m(4, 1200000, 210000, 6000000, 80000, 100000, 0,
              [bucket(3, 1000000, 200000, 5000000, 80000, 0, 0), bucket(1, 200000, 10000, 1000000, 0, 100000, 0)])
    mystery = m(4, 7, 8, 9, 1, 0, 0)
    day1 = {"day": "2026-09-17", "account": "sign-in:aaa",
            "claude": cl(10, 2200007, 310008, 16000009, 281, 200000, 50000, {"claude-opus-5-5": opus, "claude-haiku-5-5": haiku, "claude-mystery-1": mystery}),
            "broker": cl(0, 0, 0, 0, 0, 0, 0, {})}
    day2 = {"day": "2026-09-18", "account": "sign-in:aaa", "claude": cl(1, 500000, 50000, 0, 0, 0, 0, {"claude-opus-5-5": m(1, 500000, 50000, 0, 0, 0, 0)}),
            "broker": cl(0, 0, 0, 0, 0, 0, 0, {})}
    day3 = {"day": "2026-09-18", "account": "sign-in:bbb", "claude": cl(4, 7, 8, 9, 1, 0, 0, {"claude-mystery-1": m(4, 7, 8, 9, 1, 0, 0)}),
            "broker": cl(0, 0, 0, 0, 0, 0, 0, {})}

    def tok(series):
        return {"status": "ok", "days": 7, "files": 1, "requests": {"session": 1, "subagent": 0},
                "models": {"claude-opus-5-5": {"equiv": 5, "requests": 1, "input": 0, "cache_write": 0, "cache_read": 0, "output": 0, "path": "claude"}},
                "claude": cl(11, 1, 1, 1, 1, 1, 1, None), "broker": cl(0, 0, 0, 0, 0, 0, 0, None), "days_series": series,
                "concurrency": {"hours": ["2026-09-17T10"], "peak_per_minute": 3}}

    def tr(login, email, t):
        return reply(login, "tokens", {"identity": {"claude_account": {"email": email}}, "tokens": t})
    return ctl.rows(placed("a", "b"), [tr("a", "x@y.z", tok([day1, day2])), tr("b", "x@y.z", tok([day3]))])


# What the four tables printed at the commit before the flag existed, for build() below.
BEFORE = {
    "plain": """account                status     claude account                  share  claude equiv requests cache read  hit   output  broker equiv requests  top model (7 days)
a                      ok         x@y.z                             50%          123k       11          1  90%        1          123k        0  claude-opus-5-5 5
b                      ok         x@y.z                             50%          123k       11          1  90%        1          123k        0  claude-opus-5-5 5
                                  = x@y.z                          100%          247k       22  2 of 2 answered
fleet                                                                            247k       22                                   247k   2 of 2 answered""",
    "day": """day         account                claude account         requests    input cache wr cache rd   output      hit    equiv broker eq
2026-09-17  a                      sign-in:aaa                  10     2.2M     250k    16.0M     310k      90%     123k      123k
2026-09-18  a                      sign-in:aaa                   1     500k        0        0      50k      90%     123k      123k
2026-09-18  b                      sign-in:bbb                   4        7        1        9        8      90%     123k      123k
2026-09-18  = all                                                5     500k        1        9      50k              247k      247k  2 of 2 answered
days: 2 of 2 answered

account                hours worked peak req/min
a                                 1            3
b                                 1            3
most logins working in one hour: 2 (2026-09-17T10; of 2 of 2 answered)""",
    "account": """claude account (when asked)    logins                 requests    input cache wr cache rd   output      hit    equiv  share
sign-in:aaa                    a                            11     2.7M     250k    16.0M     360k              247k    67%   2 of 2 answered
sign-in:bbb                    b                             4        7        1        9        8              123k    33%   2 of 2 answered
fleet: 370k claude equiv, 2 of 2 answered
codex: 0 of 2 answered""",
    "cache":"""login                  claude account (when asked)  requests      hit cache wr    wr 5m    wr 1h  unsplit cold req  cold eq
a                                                         11      84%     250k      281     200k      50k        2      154
b                                                          4      53%        1        1        0        0        1       77
logins: 2 of 2 answered

claude account (when asked)                         requests      hit cache wr    wr 5m    wr 1h  unsplit cold req  cold eq
sign-in:aaa                                               11      84%     250k      281     200k      50k        2      154  a
sign-in:bbb                                                4      53%        1        1        0        0        1       77  b
accounts: 2 of 2 answered; cold = requests whose cache read was 0, cold eq their equivalents""",
}


# The owner's table, in the shape the owner gave (prices per million tokens; haiku by prompt size, up to 100K and above).
DOC = {"schema": 1, "as_of": "2026-11-03", "currency": "USD", "unit": "per_million_tokens", "source": "list prices",
       "models": {"claude-opus-5-5": {"input": 4.0, "output": 20.0, "cache_write_5m": 5.0, "cache_write_1h": 8.0, "cache_read": 0.2},
                  "claude-haiku-5-5": {"tiers": [
                      {"max_prompt_tokens": 100000, "input": 0.1, "output": 0.5, "cache_write_5m": 0.125, "cache_write_1h": 0.2, "cache_read": 0.01},
                      {"input": 0.5, "output": 2.5, "cache_write_5m": 0.625, "cache_write_1h": 1.0, "cache_read": 0.05}]}}}


def table_with(**over):
    return prices.parse({**DOC, **over})


def annotated(rs=None):
    rs = build() if rs is None else rs
    prices.annotate(table_with(), rs)
    return rs


class WithoutTheFlag(unittest.TestCase):
    def test_the_four_tables_are_what_they_were_before_the_flag_existed(self):
        rs = build()
        for by, text in BEFORE.items():
            self.assertEqual(ctl.table("tokens", rs, None if by == "plain" else by), text, by)
        # Annotated rows but no flag: the figures are on the rows and none reach the table.
        rs = annotated()
        for by, text in BEFORE.items():
            self.assertEqual(ctl.table("tokens", rs, None if by == "plain" else by), text, by)

    def test_the_json_row_has_no_usd_unless_it_was_asked_for(self):
        self.assertNotIn("usd", json.dumps(build()))
        self.assertIn('"usd"', json.dumps(annotated()))

    def test_the_parse_takes_the_flag_with_tokens_only_and_absent_leaves_no_key(self):
        self.assertNotIn("usd", ctl.parse_args(["a", "tokens", "--by", "day"]))
        self.assertIs(ctl.parse_args(["a", "tokens", "--usd", "--by=cache"])["usd"], True)
        with self.assertRaisesRegex(ctl.CtlError, "--usd goes with tokens only"):
            ctl.parse_args(["a", "status", "--usd"])
        with self.assertRaisesRegex(ctl.CtlError, "--usd goes with tokens only"):
            ctl.parse_args(["a", "activity", "--usd"])

    def test_the_request_names_tier_thresholds_only_for_a_usd_run(self):
        cfg = {"ttl_s": 60}
        mk = lambda **a: ctl.build_request({"op": "tokens", "timeout": 60, "days": 3, **a}, id="x", from_="h/u", to="*", cfg=cfg, ts="2026-09-19T00:00:00.000Z")
        self.assertNotIn("args", mk())
        self.assertEqual(mk(usd=table_with())["args"], {"tiers": {"claude-haiku-5-5": [100000]}})
        flat = {**DOC, "models": {"claude-opus-5-5": DOC["models"]["claude-opus-5-5"]}}
        self.assertNotIn("args", mk(usd=prices.parse(flat)), "no tiered model, nothing to split")


class Figures(unittest.TestCase):
    def test_a_priced_model_a_tiered_model_and_an_unsplit_write_by_hand(self):
        rs = annotated()
        day1 = rs[0]["tokens"]["days_series"][0]["claude"]
        # opus: 1M in 4.00 + 100k out 2.00 + 10M read 2.00 + 200k 5m 1.00 + 100k 1h 0.80 + 50k unsplit at the 5m rate 0.25
        self.assertEqual(day1["models"]["claude-opus-5-5"]["usd"], 10.05)
        # haiku, per request: 3 requests up to 100K (0.10 + 0.10 + 0.05 + 0.01), 1 above it (0.10 + 0.025 + 0.05 + 0.10)
        self.assertEqual(day1["models"]["claude-haiku-5-5"]["usd"], 0.535)
        self.assertEqual(day1["models"]["claude-mystery-1"]["usd"], "unpriced")
        self.assertEqual(day1["usd"], {"usd": 10.585, "priced_models": 2, "unsplit_cache_write_tokens": 50000,
                                       "unpriced": {"claude-mystery-1": {"requests": 4, "equiv": 123456, "reason": "not in the price table"}}})
        total = rs[0]["usd"]
        self.assertEqual((total["as_of"], total["currency"], total["basis"]), ("2026-11-03", "USD", "API list-price equivalent"))
        self.assertEqual(total["total"]["usd"], 13.585)

    def test_each_form_adds_the_column_and_says_what_the_figure_is_and_what_it_left_out(self):
        rs = annotated()
        head = r"USD \(API list-price equivalent\)$"
        plain = ctl.table("tokens", rs, None, usd=table_with())
        self.assertRegex(plain, re.compile(r"^account .*broker equiv requests USD \(API list-price equivalent\)  top model", re.M))
        self.assertRegex(plain, re.compile(r"^a\s+ok\s+x@y\.z .* 13\.59!\*  claude-opus-5-5", re.M))
        self.assertRegex(plain, re.compile(r"^b\s+ok\s+x@y\.z .* unpriced  claude-opus-5-5", re.M), "a login whose every model has no price reads unpriced, not 0")
        self.assertRegex(plain, re.compile(r"^fleet .* 13\.59!\*  2 of 2 answered$", re.M))
        day = ctl.table("tokens", rs, "day", usd=table_with())
        self.assertRegex(day, re.compile(r"^day .*broker eq " + head, re.M))
        self.assertRegex(day, re.compile(r"^2026-09-17\s+a .* 10\.59!\*$", re.M))
        self.assertRegex(day, re.compile(r"^2026-09-18\s+a .* 3\.00$", re.M), "a day with nothing left out and no unsplit write has no mark")
        self.assertRegex(day, re.compile(r"^2026-09-18\s+b .* unpriced$", re.M))
        self.assertRegex(day, re.compile(r"^2026-09-18\s+= all .* 3\.00!  2 of 2 answered$", re.M))
        acct = ctl.table("tokens", rs, "account", usd=table_with())
        self.assertRegex(acct, re.compile(r"^sign-in:aaa .* 13\.59!\*   2 of 2 answered$", re.M))
        self.assertIn("fleet usd: 13.59!*", acct)
        cache = ctl.table("tokens", rs, "cache", usd=table_with())
        self.assertRegex(cache, re.compile(r"^a\s+11 .* 13\.59!\*$", re.M))
        self.assertRegex(cache, re.compile(r"^sign-in:aaa\s+11 .* 13\.59!\*  a$", re.M))
        for out in (plain, day, acct, cache):
            self.assertEqual(out.count("usd: API list-price equivalent of the claude path, never a bill (the accounts are flat-rate plans); prices as of 2026-11-03, list prices"), 1)
            self.assertIn("* includes 50k cache-write tokens priced at the 5m rate", out)
            self.assertRegex(out, r"! left out: claude-mystery-1 \(8 requests, not in the price table\)")

    def test_a_tier_is_decided_per_request_so_a_day_of_requests_either_side_prices_each_at_its_own_rate(self):
        # The same 1.3M tokens as one request (above 100K: 0.5/M) and as 13 requests of 100K (up to it: 0.1/M).
        t = table_with()
        one = {"requests": 1, "tiers": [dict(zip(prices.TIER_COUNTS, (0, 0, 0, 0, 0, 0, 0))), dict(zip(prices.TIER_COUNTS, (1, 1300000, 0, 0, 0, 0, 0)))]}
        many = {"requests": 13, "tiers": [dict(zip(prices.TIER_COUNTS, (13, 1300000, 0, 0, 0, 0, 0))), dict(zip(prices.TIER_COUNTS, (0, 0, 0, 0, 0, 0, 0)))]}
        zero = dict(zip(("input", "output", "cache_read", "cache_write_5m", "cache_write_1h", "cache_write_unsplit"), (0,) * 6))
        self.assertEqual(float(prices.price_model(t, "claude-haiku-5-5", {**zero, **one})[0]), 0.65)
        self.assertEqual(float(prices.price_model(t, "claude-haiku-5-5", {**zero, **many})[0]), 0.13)

    def test_what_cannot_be_priced_is_left_out_and_said_never_a_zero(self):
        t = table_with()
        rs = annotated()
        haiku = rs[0]["tokens"]["days_series"][0]["claude"]["models"]["claude-haiku-5-5"]
        # An agentd that predates the split sends no tiers for a tiered model: unpriced, never the cheaper tier's price.
        old = {k: v for k, v in haiku.items() if k != "tiers"}
        self.assertIsNone(prices.price_model(t, "claude-haiku-5-5", old))
        # A tier split that does not add up to the requests is not trusted either.
        bad = {**haiku, "tiers": [{**haiku["tiers"][0], "requests": 9}, haiku["tiers"][1]]}
        self.assertIsNone(prices.price_model(t, "claude-haiku-5-5", bad))
        self.assertIsNone(prices.price_model(t, "claude-haiku-5-5", {**haiku, "tiers": [{**haiku["tiers"][0], "requests": haiku["requests"]}]}),
                          "a split with fewer tiers than the table has, whose requests add up, is still not the table's")
        # A count the entry lacks (no lifetime split at all): unpriced, not 0.
        opus = rs[0]["tokens"]["days_series"][0]["claude"]["models"]["claude-opus-5-5"]
        self.assertIsNone(prices.price_model(t, "claude-opus-5-5", {k: v for k, v in opus.items() if k != "cache_write_1h"}))
        # Per-model detail that fit() dropped: the entry is left out whole, named, and its cell says unknown.
        rs = build()
        for e in rs[0]["tokens"]["days_series"]:
            e["claude"].pop("models")
        prices.annotate(t, rs)
        self.assertEqual(rs[0]["tokens"]["days_series"][0]["claude"]["usd"]["unpriced"], {"(no per-model detail)": {"requests": 10, "equiv": 123456, "reason": "no per-model detail"}})
        self.assertRegex(ctl.table("tokens", rs, "day", usd=table_with()), re.compile(r"^2026-09-17\s+a .* unknown$", re.M))
        # No per-day series at all (an older agentd): the row's total is unknown.
        rs = build()
        rs[0]["tokens"]["days_series"] = "unknown"
        prices.annotate(t, rs)
        self.assertEqual(rs[0]["usd"]["total"], "unknown")
        self.assertRegex(ctl.table("tokens", rs, None, usd=table_with()), re.compile(r"^a\s+ok .* unknown  claude-opus-5-5", re.M))

    def test_the_tables_date_stands_under_the_output_when_no_login_answered_with_records(self):
        rs = ctl.rows(placed("a"), [])
        for by in (None, "day", "account", "cache"):
            out = ctl.table("tokens", rs, by, usd=table_with())
            self.assertIn("prices as of 2026-11-03, list prices", out, by)

    def test_a_quiet_day_is_a_zero_and_a_broker_path_model_is_never_priced(self):
        rs = build()
        e = rs[1]["tokens"]["days_series"][0]
        e["claude"] = {**e["claude"], "requests": 0, "models": {}}
        # The table knows this broker-path name (on purpose: a broker model is not priced at the vendor's list, whatever its name), so
        # pricing e["broker"] would add 4.00 here and the claude figure would not stay 0.
        known = table_with(models={**DOC["models"], "anthropic/claude-opus-5-5": DOC["models"]["claude-opus-5-5"]})
        e["broker"] = {**e["broker"], "requests": 1, "models": {"anthropic/claude-opus-5-5": m(1, 1000000, 0, 0, 0, 0, 0)}}
        prices.annotate(known, rs)
        self.assertEqual(e["claude"]["usd"]["usd"], 0.0)
        self.assertEqual(e["claude"]["usd"]["unpriced"], {})
        self.assertRegex(ctl.table("tokens", rs, "day", usd=known), re.compile(r"^2026-09-18\s+b .* 0\.00$", re.M))


class HostileInput(unittest.TestCase):
    def test_a_huge_count_in_one_reply_leaves_that_model_unpriced_and_the_run_goes_on(self):
        for huge in (10 ** 31, 1.7e308, 2 ** 63, 10 ** 400):
            rs = build()
            rs[0]["tokens"]["days_series"][0]["claude"]["models"]["claude-opus-5-5"]["input"] = huge
            prices.annotate(table_with(), rs)
            day = rs[0]["tokens"]["days_series"][0]["claude"]
            self.assertEqual(day["models"]["claude-opus-5-5"]["usd"], "unpriced", huge)
            self.assertIn("claude-opus-5-5", day["usd"]["unpriced"], huge)
            self.assertEqual(day["models"]["claude-haiku-5-5"]["usd"], 0.535, "the other models of the same entry are priced")
            self.assertIsInstance(rs[1]["usd"]["total"], dict, "and the other logins")
            self.assertIn("claude-opus-5-5", ctl.table("tokens", rs, "day", usd=table_with()))
        rs = build()
        rs[0]["tokens"]["days_series"][0]["claude"]["models"]["claude-opus-5-5"]["input"] = 2 ** 63 - 1025
        many = rs[0]["tokens"]["days_series"][:1] * 40
        rs[0]["tokens"]["days_series"] = many
        prices.annotate(table_with(), rs)   # a count just under the ceiling is priced, and forty of them sum
        one = rs[0]["tokens"]["days_series"][0]["claude"]["usd"]["usd"]
        self.assertGreater(one, 3e13)
        self.assertAlmostEqual(rs[0]["usd"]["total"]["usd"], 40 * one, delta=1)

    def test_a_sum_of_hostile_sized_cells_past_28_digits_is_still_a_number(self):
        # 400 models at the highest rate the table accepts, each just under the count ceiling: 2e22, where round() of a Decimal in the
        # default context raises. Only the 80-digit context of money() carries it.
        top = {k: 1e6 for k in prices.RATES}
        table = prices.parse({**DOC, "models": {f"m{i}": top for i in range(400)}})
        big = 2 ** 63 - 1025
        entry = {"day": "d", "account": None, "claude": {"requests": 400, "models": {f"m{i}": {"requests": 1, "input": big, "output": big, "cache_read": big,
                 "cache_write_5m": big, "cache_write_1h": big, "cache_write_unsplit": 0} for i in range(400)}}}
        self.assertGreater(prices.summarize(table, [entry])["usd"], 1e22)

    def test_the_count_ceiling_is_the_ops(self):
        import control.ops.usage  # noqa: F401 — the package re-exports a function of the same name, so the module comes from sys.modules
        self.assertEqual(prices.COUNT_CEILING, sys.modules["control.ops.usage"].COUNT_CEILING)

    def test_a_price_table_nested_past_the_parsers_stack_is_refused_naming_the_table(self):
        d = tempfile_dir(self)
        path = os.path.join(d, "deep.json")
        with open(path, "w") as fh:
            fh.write("[" * 200000)
        with self.assertRaisesRegex(prices.PriceError, "deep.json is not JSON"):
            prices.load(path)

    def test_a_price_table_with_a_number_too_large_to_read_refuses_naming_the_table(self):
        d = tempfile_dir(self)
        for label, reason, mutate in (("rate", "input is not a number from 0 to 1e\\+06", lambda doc: doc["models"]["claude-opus-5-5"].__setitem__("input", 10 ** 400)),
                              ("edge", "max_prompt_tokens must be positive numbers", lambda doc: doc["models"]["claude-haiku-5-5"]["tiers"][0].__setitem__("max_prompt_tokens", 10 ** 400)),
                              ("a rate past any price", "input is not a number from 0 to 1e\\+06", lambda doc: doc["models"]["claude-opus-5-5"].__setitem__("input", 1e9))):
            doc = json.loads(json.dumps(DOC))
            mutate(doc)
            path = os.path.join(d, f"{label}.json".replace(" ", "-"))
            with open(path, "w") as fh:
                fh.write(json.dumps(doc))
            with self.assertRaisesRegex(prices.PriceError, reason, msg=label):
                prices.load(path)
        path = os.path.join(d, "digits.json")
        with open(path, "w") as fh:
            fh.write('{"schema": 1, "as_of": "x", "currency": "USD", "unit": "per_million_tokens", "models": {"m": {"input": ' + "9" * 400
                     + ', "output": 1, "cache_write_5m": 1, "cache_write_1h": 1, "cache_read": 1}}}')
        with self.assertRaisesRegex(prices.PriceError, "digits.json"):
            prices.load(path)
        seen: list[str] = []
        self.assertEqual(ctl.main(["a", "tokens", "--usd"], prices_path=path, out=seen.append, err=seen.append), 2)
        self.assertRegex(seen[0], "price table")


class WhatIsLeftOutSaysWhy(unittest.TestCase):
    def test_each_left_out_model_gives_its_own_reason(self):
        rs = annotated()
        e = rs[0]["tokens"]["days_series"][0]["claude"]["models"]
        del e["claude-opus-5-5"]["cache_write_1h"]            # a priced, single-tier model whose count is missing
        del e["claude-haiku-5-5"]["tiers"]                    # a tiered model the agentd did not split
        prices.annotate(table_with(), rs)
        out = ctl.table("tokens", rs, "day", usd=table_with())
        self.assertIn("claude-opus-5-5 (2 requests, a count missing or out of range)", out)
        self.assertIn("claude-haiku-5-5 (4 requests, no tier split from its agentd)", out)
        self.assertIn("claude-mystery-1 (8 requests, not in the price table)", out)
        # A tier split whose buckets are all whole but do not add up to the requests: its own reason, not a missing count.
        rs = annotated()
        rs[0]["tokens"]["days_series"][0]["claude"]["models"]["claude-haiku-5-5"]["tiers"][0]["requests"] = 2
        prices.annotate(table_with(), rs)
        self.assertIn("claude-haiku-5-5 (4 requests, its tier split does not add up to its requests)", ctl.table("tokens", rs, "day", usd=table_with()))
        # The model's own request count is the missing one: that is the reason, not a split that cannot add up to nothing.
        rs = annotated()
        m = rs[0]["tokens"]["days_series"][0]["claude"]["models"]["claude-haiku-5-5"]
        del m["requests"]
        prices.annotate(table_with(), rs)
        out = ctl.table("tokens", rs, "day", usd=table_with())
        self.assertIn("claude-haiku-5-5 (unknown requests, a count missing or out of range)", out)
        self.assertNotIn("does not add up", out)

    def test_a_day_entry_that_is_no_object_is_left_out_by_name_never_dropped_from_a_total(self):
        for label, spoil in (("claude is None", lambda e: e.update(claude=None)), ("claude is a string", lambda e: e.update(claude="x")),
                             ("claude has requests and no models", lambda e: e["claude"].update(models={}))):
            rs = build()
            spoil(rs[1]["tokens"]["days_series"][0])      # login b's only day: its whole figure is what is spoiled
            prices.annotate(table_with(), rs)
            plain = ctl.table("tokens", rs, None, usd=table_with())
            b_row = next(line for line in plain.splitlines() if line.startswith("b "))
            self.assertNotRegex(b_row, r"\s0\.00\s+claude-", label)   # the cell is followed by the top model, never at the line's end
            self.assertRegex(b_row, r"unknown|unpriced|!", label)
            if label != "claude has requests and no models":
                self.assertIn("(no per-model detail)", plain, label)
            total = rs[1]["usd"]["total"]
            self.assertTrue(total["unpriced"], f"the total names what it left out: {label}")
        # Positive control: the same row unspoiled prices.
        rs = annotated()
        self.assertEqual(rs[1]["usd"]["total"]["unpriced"].keys(), {"claude-mystery-1"})

    def test_one_entry_without_a_figure_keeps_the_legends_its_other_rows_still_mark(self):
        for by in ("day", "account", "cache"):
            rs = build()
            rs[0]["tokens"]["days_series"].append({"day": "2026-09-19", "account": "sign-in:aaa", "claude": None})
            prices.annotate(table_with(), rs)
            out = ctl.table("tokens", rs, by, usd=table_with())
            self.assertIn("* includes 50k cache-write tokens", out, by)
            self.assertIn("claude-mystery-1 (8 requests", out, by)



class ForgedFigures(unittest.TestCase):
    def forged(self, summary):
        rs = build()
        t = rs[1]["tokens"]
        t["status"] = "partial"   # not ok: annotate prices nothing in this reply, and the --by tables still read its series
        t["days_series"][0]["claude"]["usd"] = summary
        t["days_series"][0]["claude"]["models"] = {"x": {"usd": 1e9}}
        prices.annotate(table_with(), rs)
        return rs

    def test_a_usd_a_reply_carries_is_never_shown_nor_does_it_break_the_tables(self):
        whole = {"usd": 123456789.0, "unpriced": {}, "priced_models": 1, "unsplit_cache_write_tokens": 0}
        for summary in ({"usd": 1e9, "unpriced": {"x": {}}}, whole, "x", 5, None):
            rs = self.forged(summary)
            self.assertNotIn("usd", rs[1]["tokens"]["days_series"][0]["claude"], "removed, not kept")
            for by in ("day", "account", "cache"):
                out = ctl.table("tokens", rs, by, usd=table_with())
                self.assertNotIn("123,456", out, (by, summary))
                self.assertNotIn("1,000,000,000", out)

    def test_every_usd_a_reply_carries_is_removed_from_the_json_too(self):
        rs = build()
        t = rs[0]["tokens"]
        t["usd"] = 999
        t["models"]["claude-opus-5-5"]["usd"] = 999
        t["days_series"][0]["broker"]["usd"] = 999
        t["days_series"][0]["broker"]["models"] = {"z/m": {"usd": 999}}
        prices.annotate(table_with(), rs)
        self.assertNotIn("999", json.dumps(rs[0]["tokens"]))

    def test_a_summary_missing_a_key_reads_unknown(self):
        self.assertEqual(ctl._usd_cell({"usd": 1.0, "unpriced": {}}), "unknown")
        self.assertEqual(ctl._usd_cell({"usd": 1.0, "unpriced": {"m": {"requests": 1}}, "priced_models": 1, "unsplit_cache_write_tokens": 0}), "unknown")
        self.assertEqual(ctl._usd_cell({"usd": 1.0, "unpriced": {}, "priced_models": 1, "unsplit_cache_write_tokens": 0}), "1.00")


class TheTable(unittest.TestCase):
    def test_a_table_the_op_would_leave_unsplit_is_refused_and_one_it_keeps_is_not(self):
        tier = DOC["models"]["claude-haiku-5-5"]["tiers"]

        def tiers(n):   # n tiers: n - 1 ascending thresholds and the open one
            return [{**tier[0], "max_prompt_tokens": 1000 * (i + 1)} for i in range(n - 1)] + [tier[1]]
        top = prices.MAX_TIER_EDGES + 1
        prices.parse({**DOC, "models": {"m": {"tiers": tiers(top)}}})   # the most the op keeps: 8 thresholds, 9 tiers
        with self.assertRaisesRegex(prices.PriceError, f"{top + 1} tiers; at most {top}"):
            prices.parse({**DOC, "models": {"m": {"tiers": tiers(top + 1)}}})
        prices.parse({**DOC, "models": {f"m{i}": {"tiers": tier} for i in range(prices.MAX_TIER_MODELS)}})
        with self.assertRaisesRegex(prices.PriceError, "more than 64 models"):
            prices.parse({**DOC, "models": {f"m{i}": {"tiers": tier} for i in range(prices.MAX_TIER_MODELS + 1)}})
        # A model of one open tier is a flat price written long: it is not sent to the op and does not count against its limit.
        one = {"tiers": [tier[1]]}
        t = prices.parse({**DOC, "models": {**{f"m{i}": {"tiers": tier} for i in range(prices.MAX_TIER_MODELS)}, "single": one}})
        self.assertEqual(len(prices.tier_edges(t)), prices.MAX_TIER_MODELS)

    def test_the_tier_limits_are_the_ops(self):
        import control.ops.usage  # noqa: F401 — the package re-exports a function of the same name, so the module comes from sys.modules
        usage = sys.modules["control.ops.usage"]
        self.assertEqual((prices.MAX_TIER_EDGES, prices.MAX_TIER_MODELS), (usage.MAX_TIER_EDGES, usage.MAX_TIER_MODELS))


    def test_a_table_this_does_not_read_is_refused_with_the_fact_that_is_wrong(self):
        for label, doc, why in (("schema", {**DOC, "schema": 2}, "schema"), ("currency", {**DOC, "currency": "EUR"}, "currency"),
                                ("unit", {**DOC, "unit": "per_token"}, "currency"), ("as_of", {**DOC, "as_of": None}, "as_of"),
                                ("a missing rate", {**DOC, "models": {"m": {"input": 1}}}, "output"),
                                ("a negative rate", {**DOC, "models": {"m": {**DOC["models"]["claude-opus-5-5"], "input": -1}}}, "input"),
                                ("a string rate", {**DOC, "models": {"m": {**DOC["models"]["claude-opus-5-5"], "output": "5"}}}, "output"),
                                ("a bool rate", {**DOC, "models": {"m": {**DOC["models"]["claude-opus-5-5"], "output": True}}}, "output")):
            with self.assertRaisesRegex(prices.PriceError, why, msg=label):
                prices.parse(doc)
        t0, t1 = DOC["models"]["claude-haiku-5-5"]["tiers"]
        for label, tiers in (("open tier first", [t1, t0]), ("last tier capped", [t0, t0]), ("descending", [{**t0, "max_prompt_tokens": 200000}, {**t0, "max_prompt_tokens": 100000}, t1]),
                             ("empty", [])):
            with self.assertRaises(prices.PriceError, msg=label):
                prices.parse({**DOC, "models": {"claude-haiku-5-5": {"tiers": tiers}}})

    def test_the_command_refuses_before_sending_when_the_table_cannot_be_read(self):
        d = tempfile_dir(self)
        bad = os.path.join(d, "bad.json")
        with open(bad, "w") as fh:
            fh.write("{ not json")
        for path, why in ((os.path.join(d, "absent.json"), "cannot be read"), (d, "cannot be read"), (bad, "is not JSON")):
            seen: list[str] = []
            rc = ctl.main(["a", "tokens", "--usd"], prices_path=path, out=seen.append, err=seen.append)
            self.assertEqual(rc, 2, path)
            self.assertEqual(len(seen), 1, f"it ends there, and sends nothing: {seen}")
            self.assertRegex(seen[0], rf"^fabric-ctl: --usd: the price table .*{why}.*; nothing sent$")
        good = os.path.join(d, "good.json")
        with open(good, "w") as fh:
            json.dump(DOC, fh)
        self.assertEqual(prices.load(good)["as_of"], "2026-11-03")

    def test_the_committed_table_prices_its_four_models_and_splits_haiku_at_100000(self):
        # No skip: a deleted file, a dropped model or a lost tier must fail here, not read as "the owner has not supplied it".
        committed = prices.load(os.path.join(HERE, prices.FILE))
        self.assertEqual(sorted(committed["models"]), ["claude-fable-5-2", "claude-haiku-5-5", "claude-opus-5-5", "claude-sonnet-5-5"])
        self.assertEqual(prices.tier_edges(committed), {"claude-haiku-5-5": [100000]})
        one = lambda: m(1, 1000000, 1000000, 1000000, 1000000, 1000000, 0)
        low, high = bucket(1, 1000000, 1000000, 1000000, 1000000, 1000000, 0), bucket(1, 1000000, 1000000, 1000000, 1000000, 1000000, 0)
        haiku = m(2, 2000000, 2000000, 2000000, 2000000, 2000000, 0, [low, high])
        models = {"claude-fable-5-2": one(), "claude-opus-5-5": one(), "claude-sonnet-5-5": one(), "claude-haiku-5-5": haiku}
        day = {"day": "2026-12-30", "account": "sign-in:aaa", "claude": cl(5, 5000000, 5000000, 5000000, 5000000, 5000000, 0, models),
               "broker": cl(0, 0, 0, 0, 0, 0, 0, {})}
        rs = build()
        for r in rs:
            r["tokens"]["days_series"] = [day]
        prices.annotate(committed, rs)
        got = rs[0]["tokens"]["days_series"][0]["claude"]["models"]
        # input + output + cache_read + 5m write + 1h write, per million tokens, from the owner's list (2026-12-30).
        for name, want in (("claude-fable-5-2", 74.2), ("claude-opus-5-5", 37.2), ("claude-sonnet-5-5", 18.6), ("claude-haiku-5-5", 0.935 + 4.675)):
            self.assertAlmostEqual(got[name]["usd"], want, 6, name)
        self.assertAlmostEqual(rs[0]["tokens"]["days_series"][0]["claude"]["usd"]["usd"], 135.61, 6)


class TheTableAge(unittest.TestCase):
    def test_the_age_is_in_whole_utc_days_and_a_non_date_is_none(self):
        import datetime
        at = lambda iso: datetime.datetime.fromisoformat(iso).timestamp()
        self.assertEqual(prices.age_days("2026-11-03", at("2027-02-01T23:59:59+00:00")), 90)
        self.assertEqual(prices.age_days("2026-11-03", at("2027-02-02T00:00:01+00:00")), 91)
        self.assertEqual(prices.age_days("2026-11-03", at("2026-11-02T12:00:00+00:00")), -1, "a date after today is not old")
        for bad in ("", "x", "2026-13-40", "last spring", "20261230", "2026-W52-3", "2026-1-5"):
            self.assertIsNone(prices.age_days(bad, at("2027-02-01T00:00:00+00:00")), bad)


    def test_the_json_row_carries_the_age_main_set_and_not_one_it_did_not(self):
        rs = build()
        prices.annotate({**table_with(), "age_days": 91}, rs)
        self.assertEqual(rs[0]["usd"]["age_days"], 91)
        self.assertNotIn("age_days", annotated()[0]["usd"], "no age was computed, so none is claimed")


class TheCommand(unittest.TestCase):
    """main() with a table: what is sent, and what is printed from what came back (the rendering tests above call annotate and table
    directly, so only this one fails when main stops annotating or stops passing the table to the printer)."""

    def run_main(self, argv, path=None, today="2026-12-30"):
        import datetime
        import time
        import test_control_ctl as base
        # main's clock also bounds its wait for answers, so it moves from `today` at real speed; a frozen one would never time out.
        start = time.time()
        noon = datetime.datetime.fromisoformat(today + "T12:00:00+00:00").timestamp()
        rows: list[dict] = []
        posts: list[dict] = []
        reg = base.registry_file(self)
        data = {"identity": {"claude_account": {"email": "x@y.z"}}, "tokens": build()[0]["tokens"]}

        def call(url, method="GET", body=None, **_kw):
            if method == "POST":
                posted = json.loads(body)
                req = json.loads(posted["content"])
                posts.append(req)
                rows.append({"seq": 1, "id": "id-1", "sender": posted["sender"], "timestamp": "T", "content": posted["content"]})
                rows.append({"seq": 2, "id": "id-2", "sender": f"{base.H}/db-admin", "timestamp": "T",
                             "content": json.dumps({"v": 1, "kind": "reply", "id": "r-1", "in_reply_to": req["id"], "from": f"{base.H}/db-admin",
                                                    "op": "tokens", "ok": True, "data": data})})
                return {"seq": 1, "id": "id-1"}
            since = re.search(r"since_id=([^&]+)", url)
            ids = [r["id"] for r in rows]
            return {"messages": rows[ids.index(since.group(1)) + 1:] if since and since.group(1) in ids else list(rows)}
        said: list[str] = []
        errs: list[str] = []
        rc = ctl.main(argv, registry=reg, call=call, out=said.append, err=errs.append, sleep=lambda _s: None,
                      now=lambda: noon + (time.time() - start),
                      who={"host": base.H, "agent": base.ME["agent"], "project": "agent-fabric"}, token="t", prices_path=path)
        return rc, posts, "\n".join(said), errs

    def good_table(self, **over):
        path = os.path.join(tempfile_dir(self), "prices.json")
        with open(path, "w") as fh:
            json.dump({**DOC, **over}, fh)
        return path

    def test_a_table_past_ninety_days_says_so_and_at_ninety_it_does_not(self):
        # DOC is as of 2026-11-03: 2027-02-01 is its 90th day, 2027-02-02 its 91st.
        _rc, _posts, at_90, _errs = self.run_main(["db-admin", "tokens", "--usd", "--timeout", "3"], self.good_table(), today="2027-02-01")
        self.assertIn("prices as of 2026-11-03", at_90, "the control: the table's date line is there in both runs")
        self.assertNotIn("days old", at_90)
        rc, _posts, at_91, errs = self.run_main(["db-admin", "tokens", "--usd", "--timeout", "3"], self.good_table(), today="2027-02-02")
        self.assertEqual((rc, errs), (0, []), at_91)
        self.assertIn("warning: the prices are 91 days old (over 90)", at_91)

    def test_a_table_date_that_is_no_date_says_its_age_is_not_known(self):
        rc, _posts, out, errs = self.run_main(["db-admin", "tokens", "--usd", "--timeout", "3"], self.good_table(as_of="last spring"))
        self.assertEqual((rc, errs), (0, []), out)
        self.assertIn("as_of is not a YYYY-MM-DD date, so how old its prices are is not known", out)
        self.assertNotIn("days old", out)

    def test_without_the_flag_an_old_table_is_not_even_read(self):
        _rc, _posts, out, _errs = self.run_main(["db-admin", "tokens", "--timeout", "3"], self.good_table(), today="2027-06-01")
        self.assertNotIn("days old", out)
        self.assertNotIn("warning", out)

    def test_it_sends_the_thresholds_and_prints_the_column_and_the_date(self):
        rc, posts, out, errs = self.run_main(["db-admin", "tokens", "--usd", "--timeout", "3"], self.good_table())
        self.assertEqual((rc, errs), (0, []), out)
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0].get("args"), {"tiers": {"claude-haiku-5-5": [100000]}})
        self.assertIn("USD (API list-price equivalent)", out)
        self.assertIn("prices as of 2026-11-03", out)
        self.assertRegex(out, r"(?m)^db-admin .* 13\.59!\*  ", "the row carries the figure ctl priced from what came back")
        self.assertIn("! left out: claude-mystery-1 (4 requests, not in the price table)", out)

    def test_without_the_flag_it_sends_no_argument_and_prints_no_column(self):
        rc, posts, out, errs = self.run_main(["db-admin", "tokens", "--timeout", "3"], self.good_table())
        self.assertEqual((rc, errs), (0, []), out)
        self.assertNotIn("args", posts[0])
        self.assertNotIn("USD", out)
        self.assertNotIn("prices as of", out)



def tempfile_dir(case: unittest.TestCase) -> str:
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix="ctl-usd-")
    case.addCleanup(lambda: shutil.rmtree(d, ignore_errors=True))
    return d


if __name__ == "__main__":
    unittest.main()
