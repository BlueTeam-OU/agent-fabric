#!/usr/bin/env python3
"""fabric-prices refresh (control/prices_refresh.py): routing/model-prices.json rewritten from OpenRouter's public list. The fixture body
carries the four models whose OpenRouter prices equal Anthropic's list prices field for field (the owner read them back on 2026-12-21),
a `:batch` variant of one at another price, an OpenAI model with no cache write, a model of another provider, and ids that are no model."""
from __future__ import annotations

import copy
import datetime
import http.server
import io
import socket
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import prices, prices_refresh as pr  # noqa: E402

NOW = datetime.datetime(2026, 12, 31, 9, 30, tzinfo=datetime.timezone.utc)


def item(or_id, **p):
    return {"id": or_id, "name": "x", "pricing": {"request": "0", "image": "0", **p}}


def body():
    return {"data": [
        item("anthropic/claude-opus-5.5", prompt="0.000004", completion="0.00002", input_cache_read="0.0000002", input_cache_write="0.000005"),
        item("anthropic/claude-opus-5.5:batch", prompt="0.000002", completion="0.00001", input_cache_read="0.0000001", input_cache_write="0.0000025"),
        item("anthropic/claude-sonnet-5.5", prompt="0.000002", completion="0.00001", input_cache_read="0.0000001", input_cache_write="0.0000025"),
        item("anthropic/claude-haiku-5.5", prompt="0.0000001", completion="0.0000005", input_cache_read="0.00000001", input_cache_write="0.000000125"),
        item("anthropic/claude-fable-5.2", prompt="0.000008", completion="0.00004", input_cache_read="0.0000002", input_cache_write="0.00001"),
        item("openai/gpt-9", prompt="0.000001", completion="0.000004", input_cache_read="0.0000001"),
        item("openai/gpt-9:free", prompt="0", completion="0"),
        item("openrouter/auto", prompt="-1", completion="-1"),
        item("meta-llama/llama-9", prompt="not a number"),
    ]}


OVERRIDES = {
    "claude-fable-5-2": {"cache_write_1h": 16},
    "claude-opus-5-5": {"cache_write_1h": 8},
    "claude-sonnet-5-5": {"cache_write_1h": 4},
    "claude-haiku-5-5": {"tiers": [
        {"max_prompt_tokens": 100000, "input": 0.10, "output": 0.50, "cache_write_5m": 0.125, "cache_write_1h": 0.20, "cache_read": 0.01},
        {"max_prompt_tokens": None, "input": 0.50, "output": 2.50, "cache_write_5m": 0.625, "cache_write_1h": 1, "cache_read": 0.05}]},
}

OLD = {"schema": 1, "as_of": "2026-12-30", "currency": "USD", "unit": "per_million_tokens", "source": "the Anthropic page",
       "overrides": OVERRIDES,
       "models": {"claude-opus-5-5": {"input": 4, "output": 20, "cache_write_5m": 5, "cache_write_1h": 8, "cache_read": 0.20},
                  "claude-gone-1": {"input": 1, "output": 2, "cache_write_5m": 1, "cache_write_1h": 1, "cache_read": 0.1}}}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "model-prices.json")
        self.put(OLD)

    def put(self, doc):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        os.chmod(self.path, 0o640)

    def run_refresh(self, b=None, dry=False):
        out, err = io.StringIO(), io.StringIO()
        code = pr.main(["refresh", "--table", self.path] + (["--dry-run"] if dry else []), fetcher=lambda url: b if b is not None else body(),
                       clock=lambda: NOW, out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def raw(self):
        with open(self.path, "rb") as fh:
            return fh.read()

    def table(self):
        with open(self.path, encoding="utf-8") as fh:
            return json.load(fh)


class Refresh(Base):
    def test_mapped_converted_and_overrides_kept(self):
        code, out, err = self.run_refresh()
        self.assertEqual(code, 0, err)
        t = self.table()
        self.assertEqual(t["as_of"], "2026-12-31")
        self.assertIn("https://openrouter.ai/api/v1/models", t["source"])
        self.assertEqual(t["overrides"], OVERRIDES)
        self.assertEqual(list(t["models"]), ["claude-opus-5-5", "claude-fable-5-2", "claude-haiku-5-5", "claude-sonnet-5-5"])
        self.assertEqual(t["models"]["claude-opus-5-5"], {"source": "openrouter", "input": 4, "output": 20, "cache_write_5m": 5, "cache_write_1h": 8, "cache_read": 0.2})
        self.assertEqual(t["models"]["claude-fable-5-2"], {"source": "openrouter", "input": 8, "output": 40, "cache_write_5m": 10, "cache_write_1h": 16, "cache_read": 0.2})
        self.assertEqual(t["models"]["claude-sonnet-5-5"]["cache_read"], 0.1)
        self.assertEqual(t["models"]["claude-haiku-5-5"], {"source": "override", "tiers": OVERRIDES["claude-haiku-5-5"]["tiers"]})
        self.assertEqual(oct(os.stat(self.path).st_mode & 0o777), "0o640")

    def test_the_written_table_is_one_the_reader_reads_and_a_second_refresh_changes_nothing(self):
        self.run_refresh()
        table = prices.load(self.path)
        self.assertEqual(table["models"]["claude-fable-5-2"][0][1]["cache_write_1h"], 16)
        self.assertEqual(len(table["models"]["claude-haiku-5-5"]), 2)
        first = self.raw().decode()
        code, out, _ = self.run_refresh()
        self.assertEqual(code, 0)
        self.assertEqual(self.raw().decode(), first)
        self.assertIn("no price changed", out)

    def test_suffixed_variants_and_other_providers_are_skipped(self):
        code, out, err = self.run_refresh()
        t = self.table()
        self.assertEqual(t["models"]["claude-opus-5-5"]["input"], 4)   # not the :batch variant's 2
        self.assertNotIn("claude-opus-5-5:batch", t["models"])
        self.assertNotIn("gpt-9:free", t["models"])
        self.assertNotIn("llama-9", json.dumps(t))   # its malformed price is not read: the model is not one the table takes
        self.assertIn("skipped 2 suffixed", err)
        self.assertIn("gpt-9 (no cache_write_5m, cache_write_1h)", err)

    def test_an_openai_model_enters_with_an_override_that_completes_it(self):
        o = copy.deepcopy(OLD)
        o["overrides"]["gpt-9"] = {"cache_write_5m": 1, "cache_write_1h": 1}
        self.put(o)
        self.run_refresh()
        self.assertEqual(self.table()["models"]["gpt-9"], {"source": "override", "input": 1, "output": 4, "cache_write_5m": 1, "cache_write_1h": 1, "cache_read": 0.1})

    def test_a_malformed_price_field_is_refused_by_name_and_nothing_is_written(self):
        before = self.raw()
        for bad in ("-1", "NaN", "Infinity", "abc", "", "1_0", " 1", "1e400", "99", 4, None, True, ["1"], {"a": 1}):
            with self.subTest(bad=bad):
                b = body()
                b["data"][0]["pricing"]["completion"] = bad
                code, out, err = self.run_refresh(b)
                self.assertEqual(code, 1)
                self.assertIn("anthropic/claude-opus-5.5 pricing.completion", err)
                self.assertIn("nothing written", err)
                self.assertNotIn("Traceback", err)
                self.assertEqual(self.raw(), before)
                self.assertEqual(os.listdir(self.dir.name), ["model-prices.json"])

    def test_a_positive_control_the_same_field_well_formed_is_taken(self):
        b = body()
        b["data"][0]["pricing"]["completion"] = "0.00002"
        self.assertEqual(self.run_refresh(b)[0], 0)

    def test_a_body_that_is_not_the_list_is_refused(self):
        for bad in ([], {"data": {}}, {"data": [1]}, {"data": [{"id": 7}]}, {"data": [{"id": "openai/x", "pricing": []}]}, "x"):
            with self.subTest(bad=bad):
                code, _, err = self.run_refresh(bad)
                self.assertEqual(code, 1)
                self.assertIn("nothing written", err)

    def test_two_ids_for_one_model_are_refused(self):
        b = body()
        b["data"].append(item("anthropic/claude-opus-5-5", prompt="0.000009"))
        code, _, err = self.run_refresh(b)
        self.assertEqual(code, 1)
        self.assertIn("both map to claude-opus-5-5", err)

    def test_a_table_without_an_overrides_block_is_refused_not_read_as_none(self):
        o = copy.deepcopy(OLD)
        del o["overrides"]
        self.put(o)
        code, _, err = self.run_refresh()
        self.assertEqual(code, 1)
        self.assertIn("no `overrides` block", err)
        self.assertEqual(self.table(), o)

    def test_a_bad_override_is_refused_by_name(self):
        for name, o in (("claude-opus-5-5", {"cache_write_1h": "8"}), ("claude-opus-5-5", {"cache_write_1h": 8, "tiers": []}),
                        ("claude-opus-5-5", {"bogus": 1}), ("claude-opus-5-5", {}), ("claude-opus-5-5", {"cache_write_1h": -1})):
            with self.subTest(o=o):
                t = copy.deepcopy(OLD)
                t["overrides"][name] = o
                self.put(t)
                code, _, err = self.run_refresh()
                self.assertEqual(code, 1)
                self.assertIn(f"overrides.{name}", err)

    def test_a_table_the_reader_would_refuse_is_never_written(self):
        t = copy.deepcopy(OLD)
        t["overrides"]["claude-haiku-5-5"]["tiers"].reverse()   # open tier first: not a tier list prices.parse reads
        self.put(t)
        before = self.raw()
        code, _, err = self.run_refresh()
        self.assertEqual(code, 1)
        self.assertIn("would not be readable: claude-haiku-5-5", err)
        self.assertEqual(self.raw(), before)

    def test_a_tiers_override_that_is_not_a_tier_list_is_refused_not_a_traceback(self):
        for tiers in (5, [1], [True], [{"max_prompt_tokens": None, "input": [1]}], [{"max_prompt_tokens": None, "input": "x"}]):
            with self.subTest(tiers=tiers):
                t = copy.deepcopy(OLD)
                t["overrides"]["claude-haiku-5-5"] = {"tiers": tiers}
                self.put(t)
                code, _, err = self.run_refresh()
                self.assertEqual(code, 1)
                self.assertIn("overrides.claude-haiku-5-5.tiers", err)
                self.assertNotIn("Traceback", err)

    def test_a_table_the_refresh_would_rewrite_without_saying_so_is_refused(self):
        for key, val in (("note", "x"), ("schema", 2), ("unit", "per_thousand_tokens"), ("currency", "EUR")):
            with self.subTest(key=key):
                t = copy.deepcopy(OLD)
                t[key] = val
                self.put(t)
                before = self.raw()
                code, _, err = self.run_refresh()
                self.assertEqual(code, 1)
                self.assertIn("nothing written", err)
                self.assertEqual(self.raw(), before)

    def test_a_hostile_id_never_reaches_the_terminal_raw(self):
        b = body()
        b["data"].append(item("anthropic/x\x1b[8m\x07\n"))
        code, out, err = self.run_refresh(b)
        self.assertEqual(code, 0)
        for stream in (out, err):
            self.assertFalse(any(c in stream for c in "\x1b\x07\r"), repr(stream))
        self.assertIn("x\\x1b[8m", err)

    def test_a_write_that_fails_after_the_temp_file_exists_removes_it_and_keeps_the_table(self):
        before = self.raw()
        real = os.replace
        def boom(*a):
            raise OSError(28, "No space left on device")
        pr.os.replace = boom
        self.addCleanup(setattr, pr.os, "replace", real)
        code, _, err = self.run_refresh()
        pr.os.replace = real
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)
        self.assertEqual(self.raw(), before)
        self.assertEqual(os.listdir(self.dir.name), ["model-prices.json"])

    def test_an_override_only_model_that_lacks_a_rate_is_refused(self):
        t = copy.deepcopy(OLD)
        t["overrides"]["claude-new-1"] = {"input": 1}
        self.put(t)
        code, _, err = self.run_refresh()
        self.assertEqual(code, 1)
        self.assertIn("claude-new-1: OpenRouter and overrides.claude-new-1 together lack output", err)

    def test_an_overridden_openrouter_field_marks_the_model_as_override(self):
        t = copy.deepcopy(OLD)
        t["overrides"]["claude-sonnet-5-5"] = {"cache_write_1h": 4, "input": 3}
        self.put(t)
        self.run_refresh()
        m = self.table()["models"]["claude-sonnet-5-5"]
        self.assertEqual((m["source"], m["input"], m["output"]), ("override", 3, 10))

    def test_no_model_left_is_refused(self):
        t = copy.deepcopy(OLD)
        t["overrides"] = {}
        self.put(t)
        code, _, err = self.run_refresh({"data": [item("openai/gpt-9", prompt="0.000001")]})
        self.assertEqual(code, 1)
        self.assertIn("no model would be left", err)

    def test_a_table_that_is_not_json_or_absent_is_refused(self):
        with open(self.path, "w") as fh:
            fh.write("{")
        self.assertEqual(self.run_refresh()[0], 1)
        os.unlink(self.path)
        code, _, err = self.run_refresh()
        self.assertEqual(code, 1)
        self.assertIn("cannot be read", err)

    def test_a_rate_over_the_ceiling_is_refused(self):
        b = body()
        b["data"][0]["pricing"]["prompt"] = "1"   # 1 USD a token is 1e6 a million: at the ceiling, taken
        self.assertEqual(self.run_refresh(b)[0], 0)
        b["data"][0]["pricing"]["prompt"] = "2"
        code, _, err = self.run_refresh(b)
        self.assertEqual(code, 1)
        self.assertIn("pricing.prompt", err)

    @unittest.skipIf(os.geteuid() == 0, "root writes into a read-only directory")
    def test_a_directory_that_cannot_be_written_leaves_the_table_and_no_temp_file(self):
        before = self.raw()
        os.chmod(self.dir.name, 0o555)
        self.addCleanup(os.chmod, self.dir.name, 0o755)
        code, _, err = self.run_refresh()
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)
        self.assertEqual(self.raw(), before)
        self.assertEqual(os.listdir(self.dir.name), ["model-prices.json"])


class Diff(Base):
    def test_the_diff_names_each_change(self):
        code, out, _ = self.run_refresh()
        lines = out.splitlines()
        self.assertIn("as_of: 2026-12-30 -> 2026-12-31", lines)
        self.assertIn("~ claude-opus-5-5 source: (none) -> openrouter", lines)
        self.assertIn("- claude-gone-1: input 1, output 2, cache_write_5m 1, cache_write_1h 1, cache_read 0.1", lines)
        self.assertTrue(any(l.startswith("+ claude-fable-5-2: source openrouter, input 8") for l in lines), out)
        self.assertTrue(any(l.startswith("+ claude-haiku-5-5: source override, tiers[0].max_prompt_tokens 100000") for l in lines), out)

    def test_a_changed_price_is_a_line_and_an_unchanged_one_is_not(self):
        b = body()
        b["data"][0]["pricing"]["prompt"] = "0.000005"
        _, out, _ = self.run_refresh(b)
        self.assertIn("~ claude-opus-5-5 input: 4 -> 5", out.splitlines())
        self.assertNotIn("~ claude-opus-5-5 output", out)

    def test_a_trailing_zero_is_not_a_change(self):
        _, out, _ = self.run_refresh()
        self.assertNotIn("cache_read: 0.2 -> 0.2", out)
        self.assertNotIn("~ claude-opus-5-5 cache_read", out)


class DryRun(Base):
    def test_dry_run_writes_nothing_and_prints_the_diff(self):
        before = self.raw()
        mtime = os.stat(self.path).st_mtime_ns
        code, out, err = self.run_refresh(dry=True)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.raw(), before)
        self.assertEqual(os.stat(self.path).st_mtime_ns, mtime)
        self.assertEqual(os.listdir(self.dir.name), ["model-prices.json"])
        self.assertIn("as_of: 2026-12-30 -> 2026-12-31", out)
        self.assertIn("dry run: nothing written", out)

    def test_a_real_run_prints_the_same_diff_and_writes(self):
        _, dry, _ = self.run_refresh(dry=True)
        _, real, _ = self.run_refresh()
        self.assertEqual(dry.replace("dry run: nothing written", "").strip(), real.split("wrote ")[0].strip())
        self.assertIn("(not committed: review it)", real)


class Server(http.server.BaseHTTPRequestHandler):
    seen: list = []
    mode = "ok"

    def log_message(self, *a):
        pass

    def do_GET(self):
        Server.seen.append((self.path, {k.lower(): v for k, v in self.headers.items()}))
        if Server.mode == "redirect" and self.path == "/api/v1/models":
            self.send_response(302)
            self.send_header("Location", "/elsewhere")
            self.end_headers()
        elif Server.mode == "500":
            self.send_response(500)
            self.end_headers()
        elif Server.mode == "html":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"<html>")
        else:
            data = json.dumps(body()).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)


class Fetch(Base):
    def setUp(self):
        super().setUp()
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), Server)
        self.addCleanup(self.srv.server_close)
        t = threading.Thread(target=self.srv.serve_forever, daemon=True)
        t.start()
        self.addCleanup(t.join)
        self.addCleanup(self.srv.shutdown)
        self.url = f"http://127.0.0.1:{self.srv.server_port}/api/v1/models"
        Server.seen, Server.mode = [], "ok"

    def test_a_get_with_no_key_and_only_a_generic_agent(self):
        self.assertEqual(pr.fetch(self.url)["data"][0]["id"], "anthropic/claude-opus-5.5")
        (path, headers), = Server.seen
        self.assertEqual(path, "/api/v1/models")
        self.assertEqual(headers["user-agent"], "fabric-prices/1")
        self.assertEqual(set(headers) - {"host", "user-agent", "accept", "accept-encoding", "connection"}, set())

    def test_a_redirect_a_server_error_and_a_non_json_body_are_refused(self):
        for mode, want in (("redirect", "HTTP 302"), ("500", "HTTP 500"), ("html", "not JSON")):
            with self.subTest(mode=mode):
                Server.mode = mode
                with self.assertRaises(pr.RefreshError) as cm:
                    pr.fetch(self.url)
                self.assertIn(want, str(cm.exception))
        self.assertNotIn("/elsewhere", [p for p, _ in Server.seen])

    def test_an_address_that_is_not_https_or_loopback_is_refused(self):
        for url in ("http://openrouter.ai/api/v1/models", "file:///etc/passwd", "ftp://x/y"):
            with self.assertRaises(pr.RefreshError) as cm:
                pr.fetch(url)
            self.assertIn("not an https address", str(cm.exception))

    def test_a_peers_bad_status_line_is_shown_escaped(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        self.addCleanup(srv.close)
        def serve():
            c, _ = srv.accept()
            c.recv(4096)
            c.sendall(b"\x1b[8mHIDDEN \x1b]0;t\x07\r\n")
            c.close()
        t = threading.Thread(target=serve, daemon=True)
        t.start()
        self.addCleanup(t.join)
        with self.assertRaises(pr.RefreshError) as cm:
            pr.fetch(f"http://127.0.0.1:{srv.getsockname()[1]}/")
        self.assertFalse(any(c in str(cm.exception) for c in "\x1b\x07\r\n"), repr(str(cm.exception)))
        self.assertIn("HIDDEN", str(cm.exception))

    def test_an_unreachable_host_is_one_line(self):
        self.srv.shutdown()
        self.srv.server_close()
        code = pr.main(["refresh", "--table", self.path, "--url", self.url], out=io.StringIO(), err=(err := io.StringIO()))
        self.assertEqual(code, 1)
        self.assertIn("cannot be fetched", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())
        self.addCleanup(lambda: None)

    def test_the_installed_command_end_to_end(self):
        env = {"PATH": "/usr/bin:/bin", "HOME": self.dir.name, "AGENT_FABRIC_PYTHON": sys.executable}
        cmd = [os.path.join(HERE, "bin", "fabric-prices"), "refresh", "--table", self.path, "--url", self.url]
        p = subprocess.run(cmd + ["--dry-run"], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual((p.returncode, p.stderr.count("Traceback")), (0, 0), p.stderr)
        self.assertIn("(OpenRouter's public model list)", p.stdout)
        self.assertEqual(self.table(), OLD)
        p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.table()["models"]["claude-fable-5-2"]["input"], 8)
        p = subprocess.run([cmd[0], "bogus"], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 2)
        self.assertIn("usage:", p.stderr)


if __name__ == "__main__":
    unittest.main()
