#!/usr/bin/env python3
"""Tests for tools/fabric/github/review_coverage.py: the v2 marker and the coverage block, the one parser post-review
and every reader use (agent-fabric ADR-065 §2 C, §5 rule 4). Pure logic first, then git (a real repository in a
scratch directory; no network). Each threat of the request has its case, with the positive control beside it."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
scrub_process_env()

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from github import review_coverage as rc  # noqa: E402

BASE, HEAD, CARD, CONFIG = "1" * 40, "2" * 40, "3" * 40, "4" * 64
MARKER = f"<!-- agent-fabric-review v2 base={BASE} head={HEAD} card={CARD} config={CONFIG} -->"


def block(paths: dict, lenses: dict | None = None, fence: str = "```") -> str:
    return f"{fence}{rc.BLOCK_INFO}\n{json.dumps({'paths': paths, 'lenses': {} if lenses is None else lenses}, indent=1)}\n{fence}"


def read_all(*names: str) -> dict:
    return {n: {"status": "read"} for n in names}


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:600]}"))
        fails += not good

    def refused(text: str) -> str:
        """The refusal parse_block gives a block's JSON, or "" when it reads."""
        try:
            rc.parse_block(text)
            return ""
        except rc.CoverageError as e:
            return str(e)

    print("the marker: the whole first line, four fields")
    m = rc.parse_marker(MARKER + "\nbody")
    check("a v2 first line reads", m == rc.Marker(BASE, HEAD, CARD, CONFIG), m)
    check("and writes back byte for byte", rc.format_marker(BASE, HEAD, CARD, CONFIG) == MARKER and m.line() == MARKER)
    check("CRLF line ends read", rc.parse_marker(MARKER + "\r\nx") == m)
    for label, line in (("a short sha", MARKER.replace(BASE, "1" * 39)), ("uppercase hex", MARKER.replace(CONFIG, "A" * 64)),
                        ("a short config", MARKER.replace(CONFIG, "4" * 63)), ("a v3", MARKER.replace("v2", "v3")),
                        ("trailing text on the line", MARKER + " x"), ("no card", MARKER.replace(f"card={CARD} ", "")),
                        ("fields out of order", f"<!-- agent-fabric-review v2 head={HEAD} base={BASE} card={CARD} config={CONFIG} -->")):
        check(f"{label}: no marker", rc.parse_marker(line + "\nx") is None)
    check("a marker on the second line is not the first line", rc.parse_marker("x\n" + MARKER) is None)
    try:
        rc.format_marker("abc", HEAD, CARD, CONFIG)
        check("a malformed field is not written", False)
    except rc.CoverageError:
        check("a malformed field is not written", True)

    print("the block: JSON by the contract, each key once")
    good = json.dumps({"paths": {"a.py": {"status": "read"}, "b.py": {"status": "not read", "reason": "binary"}},
                       "lenses": {"security": "applied", "perf": "not applied"}})
    cov = rc.parse_block(good)
    check("a block reads: paths with status and reason, lenses", cov.paths == {"a.py": ("read", ""), "b.py": ("not read", "binary")}
          and cov.lenses == {"security": "applied", "perf": "not applied"}, cov)
    check("not_read names the paths", cov.not_read == ["b.py"])
    check("no lenses is a block", refused('{"paths": {}, "lenses": {}}') == "")
    for label, text in (
        ("not JSON", "{"), ("a list", "[]"), ("a key missing", '{"paths": {}}'), ("an extra key", '{"paths": {}, "lenses": {}, "x": 1}'),
        ("paths a list", '{"paths": [], "lenses": {}}'),
        ("a duplicate top-level key", '{"paths": {}, "paths": {}, "lenses": {}}'),
        ("a duplicate path", '{"paths": {"a": {"status": "read"}, "a": {"status": "not read", "reason": "x"}}, "lenses": {}}'),
        ("a duplicate lens", '{"paths": {}, "lenses": {"l": "applied", "l": "not applied"}}'),
        ("a status that is neither", '{"paths": {"a": {"status": "skimmed"}}, "lenses": {}}'),
        ("a status missing", '{"paths": {"a": {"reason": "x"}}, "lenses": {}}'),
        ("an unknown entry key", '{"paths": {"a": {"status": "read", "why": "x"}}, "lenses": {}}'),
        ("not read without a reason", '{"paths": {"a": {"status": "not read"}}, "lenses": {}}'),
        ("not read with a blank reason", '{"paths": {"a": {"status": "not read", "reason": "  "}}, "lenses": {}}'),
        ("a reason that is not a string", '{"paths": {"a": {"status": "not read", "reason": 3}}, "lenses": {}}'),
        ("a lens state that is neither", '{"paths": {}, "lenses": {"l": "maybe"}}'),
        ("NaN", '{"paths": {}, "lenses": {}, "n": NaN}'),
        ("a newline in a path", json.dumps({"paths": {"a\nb": {"status": "read"}}, "lenses": {}})),
        ("a control character in a path", json.dumps({"paths": {"a\x1bb": {"status": "read"}}, "lenses": {}})),
        ("an empty path", '{"paths": {"": {"status": "read"}}, "lenses": {}}'),
        ("a newline in a lens", json.dumps({"paths": {}, "lenses": {"a\nb": "applied"}})),
        ("a huge block", json.dumps({"paths": {f"p{i}": {"status": "read"} for i in range(rc.MAX_BLOCK_CHARS // 10)}, "lenses": {}})),
        ("a huge reason", json.dumps({"paths": {"a": {"status": "not read", "reason": "x" * 1001}}, "lenses": {}})),
        ("a deeply nested value", "[" * 100000 + "]" * 100000),
    ):
        check(f"{label}: refused", refused(text) != "", text[:60])
    check("a path with a backquote run is data, not a fence",
          refused(json.dumps({"paths": {"a```b": {"status": "read"}}, "lenses": {}})) == "")

    print("the one block of a body: exactly one, closed, in a fence of its own")
    body = f"findings\n\n{block(read_all('a.py'))}\n"
    cov, span = rc.read_block(body)
    check("one block reads, with its span", list(cov.paths) == ["a.py"] and span == (2, len(body.split("\n")) - 2), span)
    check("without_block takes it out and keeps the findings", rc.without_block(body, span) == "findings", rc.without_block(body, span))

    def block_refusal(text: str) -> str:
        try:
            rc.read_block(text)
            return ""
        except rc.CoverageError as e:
            return str(e)

    one = block(read_all("a.py"))
    for label, text in (
        ("no block", "findings"),
        ("two blocks", f"{one}\n\n{one}"),
        ("a second block in a longer fence", f"{one}\n\n````text\n{one}\n````"),
        ("a second block behind a quote marker", f"{one}\n\n> {one.replace(chr(10), chr(10) + '> ')}"),
        ("a second block opened in a list item", f"{one}\n\n- {one.splitlines()[0]}\n  {{}}\n  ```"),
        ("a block never closed", one.rsplit("\n", 1)[0]),
        ("a block only inside another fence", f"````text\n{one}\n````"),
        ("tilde fence naming it twice", f"{block(read_all('a'), fence='~~~')}\n{block(read_all('a'), fence='~~~')}"),
        ("another info string", one.replace("v1", "v2")),
    ):
        check(f"{label}: refused", block_refusal(text) != "", text[:50])
    check("tildes and a longer fence read", block_refusal(block(read_all("a"), fence="~~~")) == ""
          and block_refusal(block(read_all("a"), fence="`````")) == "")
    # A closing line of fewer backticks does not close a four-backtick block, so the JSON swallows it and is refused.
    check("…it is part of the JSON, which then does not read",
          block_refusal(f"````{rc.BLOCK_INFO}\n{json.dumps({'paths': {}, 'lenses': {}})}\n```\n````") != "")
    check("a block indented four spaces is code, not a block", block_refusal("    " + one.replace("\n", "\n    ")) != "")

    print("the posted block is the parsed data re-written")
    hostile = rc.Coverage({"a```b.py": ("read", ""), "c d": ("not read", "why `x`")}, {"l": "applied"})
    text = rc.render_block(hostile)
    check("a fence longer than any backtick run of the data", text.startswith("````" + rc.BLOCK_INFO) and text.endswith("\n````"), text)
    check("it reads back to the same data", rc.read_block(text)[0] == hostile)
    check("non-ASCII is escaped, so a separator stays visible", " " not in text and "\\u2028" in text)
    check("one line holds no raw newline of a value", all(rc.parse_block(text.split("\n", 1)[1].rsplit("\n", 1)[0]).paths))
    many = rc.Coverage({f"d/{i:04d}-{'n' * 80}.md": ("read", "") for i in range(400)}, {"security": "applied"})
    rendered = rc.render_block(many)
    check("a rendered block is no larger than the compact JSON of its data", len(rendered) < len(json.dumps(many.as_json(), separators=(",", ":"))) + 100, str(len(rendered)))
    check("400 paths render to a block that parses back to the same coverage and fits", len(rendered) < rc.MAX_BLOCK_CHARS and rc.read_block(rendered)[0] == many, str(len(rendered)))
    check("a plain block uses three backticks", rc.render_block(rc.Coverage({"a": ("read", "")}, {})).startswith("```" + rc.BLOCK_INFO))

    print("what a review reads as (the readers' one question)")
    full = f"{MARKER}\n**Blind review**\n\nfindings\n\n{block(read_all('a.py', 'b.py'))}\n"
    r = rc.read_review(full)
    check("complete: counts, no reason", r.counts and r.why_not == "" and r.marker.head == HEAD, r)
    partial = full.replace('"status": "read"', '"status": "not read", "reason": "too large"', 1)
    r = rc.read_review(partial)
    check("one path not read: does not count, says how many", not r.counts and r.why_not == "partial coverage: 1 path(s) not read", r)
    check("v1, unmarked and other markers are not v2", all(rc.read_review(b) is None for b in (
        "<!-- agent-fabric-review v1 -->\nx", "x", "", "<!-- agent-fabric-engine-unavailable v1 -->", "  " + MARKER)))
    for label, b in (("a marker that does not read", MARKER.replace(BASE, "z" * 40) + "\n" + block(read_all("a"))),
                     ("a v2 prefix and nothing else", "<!-- agent-fabric-review v2 -->\n" + block(read_all("a"))),
                     ("no block", MARKER + "\nfindings"),
                     ("two blocks", MARKER + f"\n{one}\n{one}"),
                     ("a bad block", MARKER + "\n```agent-fabric-coverage v1\n{\n```")):
        r = rc.read_review(b)
        check(f"{label}: read as not counted, never raised", r is not None and not r.counts and r.why_not != "", r)
    check("a marker-like line later in the body does not make a review v2", rc.read_review("findings\n" + MARKER + "\n" + one) is None)
    check("marker_like_lines finds one at any depth, any version",
          rc.marker_like_lines(f"a\n  {MARKER}\n> x\n<!-- agent-fabric-review v1 -->") == [2, 4]
          and rc.marker_like_lines("<!-- something else -->") == [] and rc.marker_like_lines("no") == [])

    print("the paths of a range")
    check("both directions: all named, none extra", rc.check_paths(rc.Coverage({"a": ("read", ""), "b": ("read", "")}, {}), ["a", "b"]) == "")
    check("a path omitted", "omits 1" in rc.check_paths(rc.Coverage({"a": ("read", "")}, {}), ["a", "b"]))
    check("a path outside the range", "outside the range" in rc.check_paths(rc.Coverage({"a": ("read", ""), "z": ("read", "")}, {}), ["a"]))
    check("an empty range with an empty block", rc.check_paths(rc.Coverage({}, {}), []) == "")
    thousand = [f"memory/{i:04d}-{'n' * 80}.md" for i in range(1254)]
    drain = rc.Coverage({}, {}, ("not read", "script"))
    drain_text = rc.render_block(drain)
    check("1254 paths under a default: the block is a few hundred characters and reads back", len(drain_text) < 300
          and rc.read_block(drain_text)[0] == drain, len(drain_text))
    check("  and accounts for every path of the range", rc.check_paths(drain, thousand) == "")
    check("  positive control: without the default the same block omits them", "omits 1254" in rc.check_paths(rc.Coverage({}, {}), thousand))
    check("  a path named outside the range is still refused", "outside the range" in rc.check_paths(rc.Coverage({"z": ("read", "")}, {}, ("read", "")), thousand))
    check("a default 'not read' is not complete, a named 'read' path under it is read",
          not drain.complete and rc.Coverage({"a": ("read", "")}, {}, ("not read", "x")).paths["a"] == ("read", "")
          and not rc.Coverage({"a": ("read", "")}, {}, ("not read", "x")).complete and rc.Coverage({"a": ("read", "")}, {}, ("read", "")).complete)
    check("a default 'read' with a named 'not read' path is not complete", not rc.Coverage({"a": ("not read", "x")}, {}, ("read", "")).complete)
    check("an old-form block (no default) is as complete as before", rc.Coverage({"a": ("read", "")}, {}).complete and rc.Coverage({"a": ("read", "")}, {}).default is None
          and "default" not in rc.Coverage({"a": ("read", "")}, {}).as_json())
    for label, text in (("a default with no reason on not read", '{"paths": {}, "lenses": {}, "default": {"status": "not read"}}'),
                        ("a default with another status", '{"paths": {}, "lenses": {}, "default": {"status": "maybe"}}'),
                        ("a default that is a string", '{"paths": {}, "lenses": {}, "default": "read"}'),
                        ("an unknown top-level key", '{"paths": {}, "lenses": {}, "defaults": {"status": "read"}}')):
        check(f"{label}: refused", refused(text) != "", text)
    check("a path called * is a path, not the default", rc.parse_block('{"paths": {"*": {"status": "read"}}, "lenses": {}}').default is None)
    full_d = f"{MARKER}\n**Blind review**\n\n{rc.render_block(drain)}\n"
    check("a review with a 'not read' default does not count, and says so", not rc.read_review(full_d).counts and "not named" in rc.read_review(full_d).why_not, rc.read_review(full_d))
    try:
        rc.check_paths(rc.Coverage({}, {}), ["a\nb"])
        check("a changed path with a newline is refused, not recorded", False)
    except rc.CoverageError:
        check("a changed path with a newline is refused, not recorded", True)

    print("git: the range's paths and ancestry, in a real repository")
    with tempfile.TemporaryDirectory() as tmp:
        env = git_env()

        def git(*args: str, input: bytes | None = None) -> str:
            r = subprocess.run(["git", "-C", tmp, *args], capture_output=True, env=env, timeout=60, input=input)
            if r.returncode:
                raise RuntimeError(f"git {args}: {r.stderr.decode()}")
            return r.stdout.decode().strip()

        def commit(msg: str, files: dict[str, str | None]) -> str:
            for name, text in files.items():
                path = os.path.join(tmp, name)
                if text is None:
                    os.remove(path)
                    continue
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
            git("add", "-A")
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", msg)
            return git("rev-parse", "HEAD")

        git("init", "-q", "-b", "main")
        c0 = commit("c0", {"a.py": "one\n", "sub/b.py": "two\n"})
        c1 = commit("c1", {"a.py": "one\nmore\n", "sub/c.py": "three\n"})
        odd = "we ird\"name\n.py"
        c2 = commit("c2", {odd: "x\n"})
        git("checkout", "-q", "-b", "other", c0)
        side = commit("side", {"d.py": "d\n"})
        git("checkout", "-q", "main")
        check("the changed paths, NUL-separated, sorted by git", rc.diff_paths(tmp, c0, c1) == ["a.py", "sub/c.py"], rc.diff_paths(tmp, c0, c1))
        check("a path with a newline and a quote is one entry, unquoted", rc.diff_paths(tmp, c1, c2) == [odd], rc.diff_paths(tmp, c1, c2))
        check("an empty range has no paths", rc.diff_paths(tmp, c1, c1) == [])
        # A rename is one path, as the reviewer's `git diff` shows it, whatever the user's diff.renames says.
        before = os.path.join(tmp, "sub", "b.py")
        c3 = commit("rename", {"sub/b2.py": open(before, encoding="utf-8").read(), "sub/b.py": None})
        for setting in ("true", "false"):
            subprocess.run(["git", "-C", tmp, "config", "diff.renames", setting], check=True, env=env, timeout=30)
            check(f"a rename is read the same under diff.renames={setting}", rc.diff_paths(tmp, c2, c3) == ["sub/b2.py"], rc.diff_paths(tmp, c2, c3))
        # The rename's source: not in --name-only, in --name-status, and accepted (never required) by check_paths.
        check("diff_changes: the destination is the path, the source apart", rc.diff_changes(tmp, c2, c3) == (["sub/b2.py"], ["sub/b.py"]), str(rc.diff_changes(tmp, c2, c3)))
        check("diff_changes: no rename, no source", rc.diff_changes(tmp, c0, c1) == (["a.py", "sub/c.py"], []))
        named = rc.Coverage({"sub/b2.py": ("read", "")}, {})
        both = rc.Coverage({"sub/b2.py": ("read", ""), "sub/b.py": ("read", "")}, {})
        check("check_paths: a block naming the source is inside the range", rc.check_paths(both, ["sub/b2.py"], ["sub/b.py"]) == "")
        check("  a block leaving the source out is too", rc.check_paths(named, ["sub/b2.py"], ["sub/b.py"]) == "")
        check("  without the source given it is outside the range (positive control)", "outside the range" in rc.check_paths(both, ["sub/b2.py"]))
        check("  the destination is still owed", "omits 1" in rc.check_paths(rc.Coverage({"sub/b.py": ("read", "")}, {}), ["sub/b2.py"], ["sub/b.py"]))
        try:
            rc.diff_paths(tmp, "9" * 40, c1)
            check("a commit the clone lacks: refused", False)
        except rc.CoverageError:
            check("a commit the clone lacks: refused", True)
        check("an ancestor is one", rc.is_ancestor(tmp, c0, c2) and rc.is_ancestor(tmp, c2, c2))
        check("a descendant, and a side branch, are not", not rc.is_ancestor(tmp, c2, c0) and not rc.is_ancestor(tmp, side, c2))
        try:
            rc.is_ancestor(tmp, "9" * 40, c2)
            check("an object the clone lacks is an error, not 'no'", False)
        except rc.CoverageError:
            check("an object the clone lacks is an error, not 'no'", True)

    print("git in a partial clone: a missing object is refused, never fetched")
    with tempfile.TemporaryDirectory() as scratch:
        env = git_env()

        def run(repo: str, *args: str, extra: dict[str, str] | None = None) -> subprocess.CompletedProcess:
            return subprocess.run(["git", "-C", repo, *args], capture_output=True, env={**env, **(extra or {})}, timeout=120, check=False)

        def out(repo: str, *args: str) -> str:
            r = run(repo, *args)
            if r.returncode:
                raise RuntimeError(f"git {args}: {r.stderr.decode()}")
            return r.stdout.decode().strip()

        src = os.path.join(scratch, "src")
        os.mkdir(src)
        out(src, "init", "-q", "-b", "main")
        out(src, "config", "uploadpack.allowFilter", "true")
        out(src, "config", "uploadpack.allowAnySHA1InWant", "true")
        body = "".join(f"line {i}\n" for i in range(40))
        for i, files in enumerate(({"old.txt": body}, {"old.txt": None, "new.txt": body + "tail\n"}, {"x.txt": "x\n"})):
            for name, text in files.items():
                if text is None:
                    os.remove(os.path.join(src, name))
                else:
                    with open(os.path.join(src, name), "w", encoding="utf-8") as f:
                        f.write(text)
            out(src, "add", "-A")
            out(src, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", f"p{i}")
        p0, p1, p2 = (out(src, "rev-parse", f"HEAD~{n}") for n in (2, 1, 0))
        # blob:none misses the blobs a similarity-detected rename must read; depth 1 on a tree:0 clone misses p0 and p1 as commits.
        made = 0

        def clone(*filters: str) -> str:
            """A fresh partial clone: a lazy fetch fills the clone it runs in, so no two trials may share one."""
            nonlocal made
            made += 1
            dest = os.path.join(scratch, f"clone{made}")
            out(scratch, "clone", "-q", "--no-checkout", *filters, f"file://{src}", dest)
            return dest

        def blobless() -> str:
            return clone("--filter=blob:none")

        def shallow() -> str:
            return clone("--filter=tree:0", "--depth=1")

        trace = os.path.join(scratch, "trace")

        def trace_lines() -> list[str]:
            return open(trace, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(trace) else []

        def fetch_children(lines: list[str]) -> int:
            return sum(1 for ln in lines if "run_command" in ln and " fetch" in ln)

        def traced(repo: str, *args: str) -> list[str]:
            if os.path.exists(trace):
                os.remove(trace)
            run(repo, *args, extra={"GIT_TRACE": trace})
            return trace_lines()

        d = traced(blobless(), "diff", "--name-only", f"{p0}..{p1}")
        check("positive control: plain git diff in the blobless clone starts a fetch child", fetch_children(d) > 0, d[-3:])
        a = traced(shallow(), "merge-base", "--is-ancestor", p0, p2)
        check("positive control: plain git merge-base in the shallow clone starts a fetch child", fetch_children(a) > 0, a[-3:])
        d = traced(blobless(), "--no-lazy-fetch", "diff", "--name-only", f"{p0}..{p1}")
        check("negative control: --no-lazy-fetch makes the same diff start none, with a live trace", bool(d) and fetch_children(d) == 0, d[-3:])

        saved = {k: os.environ.get(k) for k in ("GIT_TRACE", "GIT_NO_LAZY_FETCH")}
        os.environ["GIT_TRACE"] = trace
        os.environ.pop("GIT_NO_LAZY_FETCH", None)
        try:
            for label, call in (("diff_paths", lambda: rc.diff_paths(blobless(), p0, p1)),
                                ("is_ancestor", lambda: rc.is_ancestor(shallow(), p0, p2))):
                if os.path.exists(trace):
                    os.remove(trace)
                try:
                    call()
                    refusal = ""
                except rc.CoverageError as e:
                    refusal = str(e)
                lines = trace_lines()
                check(f"{label}: an object the promisor clone lacks is a named refusal", bool(refusal), "no refusal")
                check(f"{label}: and it starts no fetch child", bool(lines) and fetch_children(lines) == 0,
                      f"{fetch_children(lines)} fetch child(ren) of {len(lines)} trace lines")
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

        # Each switch is proved alone: the argv flag and the environment say it twice so a git that reads only one still refuses.
        bl, sh = blobless(), shallow()
        seen: list[tuple[list[str], dict[str, str]]] = []
        real_run = subprocess.run

        def spy(argv, *a, **kw):
            seen.append((list(argv), dict(kw.get("env") or os.environ)))
            return real_run(argv, *a, **kw)
        rc.subprocess.run = spy
        try:
            for label, call in (("diff_paths", lambda: rc.diff_paths(bl, p0, p1)), ("is_ancestor", lambda: rc.is_ancestor(sh, p0, p2))):
                seen.clear()
                try:
                    call()
                except rc.CoverageError:
                    pass
                check(f"{label}: every git it runs carries --no-lazy-fetch", bool(seen) and all("--no-lazy-fetch" in a for a, _ in seen), seen)
                check(f"{label}: and GIT_NO_LAZY_FETCH=1 in its environment", bool(seen) and all(e.get("GIT_NO_LAZY_FETCH") == "1" for _, e in seen), seen)
        finally:
            rc.subprocess.run = real_run

    print("imported paths count as read (ADR-065 §5 rule 4, A 2026-12-07): a real repository, the one decision function")
    with tempfile.TemporaryDirectory() as imp_tmp:
        ienv = git_env()

        def repo_at(name: str) -> str:
            path = os.path.join(imp_tmp, name)
            os.makedirs(path)
            subprocess.run(["git", "-C", path, "init", "-q", "-b", "main"], env=ienv, check=True, timeout=60)
            return path

        def ig(path: str, *args: str) -> str:
            r = subprocess.run(["git", "-C", path, "-c", "user.name=t", "-c", "user.email=t@t", *args], capture_output=True,
                               env=ienv, timeout=60)
            if r.returncode:
                raise RuntimeError(f"git {args}: {r.stderr.decode()}")
            return r.stdout.decode().strip()

        def icommit(path: str, msg: str, files: dict[str, str | None]) -> str:
            for name, text in files.items():
                full = os.path.join(path, name)
                if text is None:
                    os.remove(full)
                    continue
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w", encoding="utf-8") as f:
                    f.write(text)
            ig(path, "add", "-A")
            ig(path, "commit", "-q", "-m", msg)
            return ig(path, "rev-parse", "HEAD")

        def review(base: str, head: str, paths: dict, default: dict | None = None) -> rc.Review:
            cov = rc.Coverage({p: (e["status"], e.get("reason", "")) for p, e in paths.items()}, {},
                              (default["status"], default["reason"]) if default else None)
            return rc.Review(rc.Marker(base, head, CARD, CONFIG), cov, "")

        NOT_READ_ALL = {"status": "not read", "reason": "imported history"}
        NAMED = {"NOTES.md": {"status": "read"}}

        # blueteam-fabric#2's shape: the base shares no history with the imported tip; the merge adds one file of its own.
        w = repo_at("unrelated")
        base0 = icommit(w, "base", {"own.py": "own\n"})
        ig(w, "checkout", "-q", "--orphan", "src")
        ig(w, "rm", "-rqf", ".")
        tip = icommit(w, "imported", {"lib/a.py": "a\n", "lib/b.py": "b\n", "docs/x.md": "x\n"})
        ig(w, "checkout", "-q", "main")
        ig(w, "merge", "-q", "--allow-unrelated-histories", "--no-commit", tip)
        with open(os.path.join(w, "NOTES.md"), "w", encoding="utf-8") as f:
            f.write("the import\n")
        ig(w, "add", "-A")
        ig(w, "commit", "-q", "-m", "import")
        head = ig(w, "rev-parse", "HEAD")
        check("(shape) the base and the tip share no history", subprocess.run(["git", "-C", w, "merge-base", base0, tip],
              capture_output=True, env=ienv).returncode == 1)
        r_def = review(base0, head, NAMED, NOT_READ_ALL)
        check("(control) with no tips the review does not count, as before", not rc.review_counts(r_def, w, []))
        check("one named read path, a not-read default, the rest imported: counted", rc.review_counts(r_def, w, [tip]))
        check("any listed tip may satisfy it (an unusable tip first)", rc.review_counts(r_def, w, ["f" * 40, tip]))
        check("a review with every path read counts with no clone and no tip", rc.review_counts(
            review(base0, head, {"NOTES.md": {"status": "read"}}, {"status": "read", "reason": ""}), None, []))
        named = review(base0, head, {"NOTES.md": {"status": "read"}, "lib/a.py": {"status": "not read", "reason": "imported"},
                                     "lib/b.py": {"status": "not read", "reason": "imported"},
                                     "docs/x.md": {"status": "not read", "reason": "imported"}})
        check("named not-read paths count the same way", rc.review_counts(named, w, [tip]))
        check("a named not-read path outside the range is never covered", not rc.review_counts(
            review(base0, head, {"NOTES.md": {"status": "read"}, "elsewhere.py": {"status": "not read", "reason": "x"}},
                   NOT_READ_ALL), w, [tip]))
        check("no clone: not counted", not rc.review_counts(r_def, None, [tip]))
        check("a clone that lacks the review's commits: not counted", not rc.review_counts(r_def, repo_at("empty"), [tip]))
        check("a tip the clone lacks: not counted", not rc.review_counts(r_def, w, ["e" * 40]))
        check("a review that does not read (a problem): not counted", not rc.review_counts(rc.Review(None, None, "bad"), w, [tip]))

        ig(w, "checkout", "-q", "-B", "alt", head)
        altered = icommit(w, "alter an imported path", {"lib/a.py": "changed\n"})
        check("a path the merge or a later commit altered against the tip: not counted", not rc.review_counts(
            review(base0, altered, NAMED, NOT_READ_ALL), w, [tip]))
        ig(w, "checkout", "-q", "-B", "mine", head)
        own2 = icommit(w, "own path", {"own2.py": "mine\n"})
        check("an unnamed path no tip brings in: not counted", not rc.review_counts(review(base0, own2, NAMED, NOT_READ_ALL), w, [tip]))
        check("(control) the same path named read: counted", rc.review_counts(
            review(base0, own2, {**NAMED, "own2.py": {"status": "read"}}, NOT_READ_ALL), w, [tip]))
        ig(w, "checkout", "-q", "-B", "stray", base0)
        stray = icommit(w, "side", {"lib/a.py": "a\n", "lib/b.py": "b\n", "docs/x.md": "x\n", "NOTES.md": "the import\n"})
        check("a tip that is not an ancestor of the head: not counted", not rc.review_counts(review(base0, stray, NAMED, NOT_READ_ALL), w, [tip]))
        ig(w, "checkout", "-q", "-B", "gone", head)
        gone = icommit(w, "delete an own path", {"own.py": None})
        check("a path deleted at the head is never covered", not rc.review_counts(review(base0, gone, NAMED, NOT_READ_ALL), w, [tip]))
        ig(w, "checkout", "-q", "main")

        # No shared history, but the base already has a path of its own at the tip's name.
        ig(w, "checkout", "-q", "-B", "ownlib", base0)
        base_lib = icommit(w, "base has its own lib/a.py", {"lib/a.py": "other\n"})
        ig(w, "merge", "-q", "--allow-unrelated-histories", "--no-edit", "-X", "theirs", tip)
        head_lib = ig(w, "rev-parse", "HEAD")
        check("(shape) the merge took the tip's lib/a over the base's", ig(w, "show", f"{head_lib}:lib/a.py") == "a")
        check("a path the base has, with no history shared with the tip: not counted", not rc.review_counts(
            review(base_lib, head_lib, NAMED, NOT_READ_ALL), w, [tip]))
        check("(control) the same review with that path named read: counted", rc.review_counts(
            review(base_lib, head_lib, {**NAMED, "lib/a.py": {"status": "read"}}, NOT_READ_ALL), w, [tip]))
        ig(w, "checkout", "-q", "main")

        # Shared history: the imported tip descends from a commit the base also has.
        h = repo_at("shared")
        ig(h, "config", "uploadpack.allowAnySHA1InWant", "true")
        s0 = icommit(h, "shared", {"lib/x.py": "v1\n", "own.py": "own\n"})
        ig(h, "checkout", "-q", "-b", "src")
        tip_h = icommit(h, "imported", {"lib/x.py": "v2\n", "lib/new.py": "n\n"})
        ig(h, "checkout", "-q", "main")
        base_h = icommit(h, "base moves an own path only", {"own.py": "own2\n"})
        ig(h, "merge", "-q", "--no-ff", "-m", "import", tip_h)
        head_h = ig(h, "rev-parse", "HEAD")
        check("the base unchanged since the shared commit: the tip's paths are counted",
              rc.review_counts(review(base_h, head_h, NAMED, NOT_READ_ALL), h, [tip_h]))
        ig(h, "checkout", "-q", "-B", "main2", s0)
        base_moved = icommit(h, "base changed lib/x since the shared commit", {"lib/x.py": "v3\n"})
        ig(h, "merge", "-q", "--no-ff", "-X", "theirs", "-m", "import", tip_h)
        head_moved = ig(h, "rev-parse", "HEAD")
        check("(shape) the merge took the tip's lib/x", ig(h, "show", f"{head_moved}:lib/x.py") == "v2")
        check("a path the base changed since the shared commit: not counted", not rc.review_counts(
            review(base_moved, head_moved, NAMED, NOT_READ_ALL), h, [tip_h]))
        check("(control) the same review with that path named read: counted",
              rc.review_counts(review(base_moved, head_moved, {**NAMED, "lib/x.py": {"status": "read"}}, NOT_READ_ALL), h, [tip_h]))
        ig(h, "checkout", "-q", "main")
        shallow_dir = os.path.join(imp_tmp, "shallow")
        subprocess.run(["git", "clone", "-q", "--depth", "2", "--no-local", "--branch", "main", h, shallow_dir], env=ienv,
                       check=True, timeout=60, capture_output=True)
        only_new = {"NOTES.md": {"status": "read"}, "lib/x.py": {"status": "read"}}
        check("(shape) the shallow clone reads the shared history as none",
              subprocess.run(["git", "-C", shallow_dir, "merge-base", base_h, tip_h], capture_output=True, env=ienv).returncode == 1)
        check("(control) the full clone counts a review the shallow one would, with 'absent at base' as the only test",
              rc.review_counts(review(base_h, head_h, only_new, NOT_READ_ALL), h, [tip_h]))
        check("a shallow clone is never read as 'no shared history': not counted",
              not rc.review_counts(review(base_h, head_h, only_new, NOT_READ_ALL), shallow_dir, [tip_h]))

        # A deletion no tip made, and a path no commit touches: with shared history only the deletion guard refuses them.
        sd = repo_at("deleted")
        icommit(sd, "shared", {"lib/x.py": "v1\n", "own.py": "own\n"})
        ig(sd, "checkout", "-q", "-b", "src")
        sd_tip = icommit(sd, "imported: deletes lib/x, adds lib/new", {"lib/x.py": None, "lib/new.py": "n\n"})
        ig(sd, "checkout", "-q", "main")
        sd_base = icommit(sd, "base moves an own path", {"own.py": "own2\n"})
        ig(sd, "merge", "-q", "--no-ff", "-m", "import", sd_tip)
        sd_head = ig(sd, "rev-parse", "HEAD")
        check("(shape) the merge deleted lib/x", subprocess.run(["git", "-C", sd, "cat-file", "-e", f"{sd_head}:lib/x.py"], capture_output=True, env=ienv).returncode != 0)
        check("a path the tip's own history deleted, unnamed: the deletion is not covered", not rc.review_counts(
            review(sd_base, sd_head, NAMED, NOT_READ_ALL), sd, [sd_tip]))
        check("(control) the same review naming the deleted path read: counted", rc.review_counts(
            review(sd_base, sd_head, {**NAMED, "lib/x.py": {"status": "read"}}, NOT_READ_ALL), sd, [sd_tip]))
        check("a named not-read path no commit touches (shared history): not covered", not rc.review_counts(
            review(sd_base, sd_head, {**NAMED, "lib/x.py": {"status": "read"}, "elsewhere.py": {"status": "not read", "reason": "x"}},
                   NOT_READ_ALL), sd, [sd_tip]))

        # A rename's source is a deletion the block did not name, whatever diff_paths prints.
        rn = repo_at("renamed")
        guard_text = "".join(f"line {i}\n" for i in range(40)) + "SECURITY CHECK\n"
        rn_base = icommit(rn, "base", {"guard.py": guard_text})
        ig(rn, "checkout", "-q", "--orphan", "src")
        ig(rn, "rm", "-rqf", ".")
        rn_tip = icommit(rn, "imported", {"lib/a.py": guard_text})
        ig(rn, "checkout", "-q", "main")
        ig(rn, "merge", "-q", "--allow-unrelated-histories", "--no-commit", rn_tip)
        ig(rn, "rm", "-q", "guard.py")
        ig(rn, "commit", "-q", "-m", "import, and drop guard.py")
        rn_head = ig(rn, "rev-parse", "HEAD")
        check("(shape) git sees one rename, guard.py to lib/a.py", rc.diff_paths(rn, rn_base, rn_head) == ["lib/a.py"], rc.diff_paths(rn, rn_base, rn_head))
        check("an unread deletion of a base file that git prints as a rename source: not counted", not rc.review_counts(
            review(rn_base, rn_head, NAMED, NOT_READ_ALL), rn, [rn_tip]))
        check("(control) the deletion named read: counted", rc.review_counts(
            review(rn_base, rn_head, {**NAMED, "guard.py": {"status": "read"}}, NOT_READ_ALL), rn, [rn_tip]))

        # Step D: a second import on top of the first.
        d = repo_at("stepd")
        d_base = icommit(d, "base", {"own.py": "own\n"})
        ig(d, "checkout", "-q", "--orphan", "src")
        ig(d, "rm", "-rqf", ".")
        t1 = icommit(d, "tip1", {"lib/a.py": "a\n"})
        t2 = icommit(d, "tip2", {"lib/a.py": "a2\n", "lib/b.py": "b\n"})
        ig(d, "checkout", "-q", "main")
        ig(d, "merge", "-q", "--allow-unrelated-histories", "--no-edit", t1)
        first = ig(d, "rev-parse", "HEAD")
        ig(d, "merge", "-q", "--no-edit", t2)
        second = ig(d, "rev-parse", "HEAD")
        check("a second import over the first, base paths the shared tip's: counted (tips: the new one)",
              rc.review_counts(review(first, second, {}, NOT_READ_ALL), d, [t2]))
        check("(control) only the old tip listed: the new paths are not its, not counted",
              not rc.review_counts(review(first, second, {}, NOT_READ_ALL), d, [t1]))
        check("(control) the first import counts on its own tip", rc.review_counts(review(d_base, first, {}, NOT_READ_ALL), d, [t1]))

        print("a drain's writers file counts as read when its shape passes the check (j360); the reason names the first failing key")
        WF = ".agent-fabric/memory/drain-writers.json"
        SLICE = ".agent-fabric/memory/alpha/solution/one.md"
        good_writer = {"agent": "python-dev-03", "host": "develop-qzapp", "observed": "2026-12-14"}

        def drain_repo(name: str, writers, slice_text: str = "---\nname: one\n---\n## First\n\nText.\n\n## Second\n\nMore.\n",
                       extra: dict | None = None, path: str = WF) -> tuple[str, str, str]:
            """(repo, base, head): the base has the slice, the head adds the writers file `path` (text or a dict) beside the report."""
            r = repo_at(name)
            b = icommit(r, "base", {SLICE: slice_text, "own.py": "own\n"})
            text = writers if isinstance(writers, str) else json.dumps(writers)
            return r, b, icommit(r, "the drain", {path: text, **(extra or {})})

        def writers_review(b: str, h: str, path: str = WF) -> rc.Review:
            """A drain-shaped review: the writers file is the one path the block marks not read (named), the rest read."""
            return review(b, h, {path: {"status": "not read", "reason": "machine-checked writers file"}}, {"status": "read", "reason": ""})

        ok_doc = {f"{SLICE}#First": good_writer, f"{SLICE}#Second": {**good_writer, "agent": "web-dev-01", "observed": "2026-02-28"}}
        dr, db, dh = drain_repo("drain-ok", ok_doc)
        check("(control) with no writers file named for the repository, the review is not counted, as before",
              not rc.review_counts(writers_review(db, dh), dr, []))
        check("a drain-shaped range whose writers file passes the check counts as coverage of the head",
              rc.review_counts(writers_review(db, dh), dr, [], [WF]))
        er, eb, eh = drain_repo("drain-empty3", {})
        check("an empty writers object passes", rc.review_counts(writers_review(eb, eh), er, [], [WF]))
        check("the unnamed variant: a not-read default covers it the same way", rc.review_counts(
            review(db, dh, {}, NOT_READ_ALL), dr, [], [WF]))
        check("a not-read path that is no writers file is not covered by it", not rc.review_counts(
            review(db, dh, {"own.py": {"status": "not read", "reason": "x"}, WF: {"status": "not read", "reason": "x"}}, {"status": "read", "reason": ""}),
            dr, [], [WF]))

        def why_not(repo: str, b: str, h: str, files=(WF,)) -> str:
            return rc.judge_review(writers_review(b, h), repo, [], files)

        r1, b1, h1 = drain_repo("drain-heading", {f"{SLICE}#No such heading": good_writer, f"{SLICE}#First": good_writer})
        why = why_not(r1, b1, h1)
        check("a key whose heading the head lacks: not covered, the reason names the key", "No such heading" in why and why != "", why)
        r2, b2, h2 = drain_repo("drain-outside", {f"{SLICE}#First": good_writer, "operator/memory/domains/x.md#First": good_writer})
        why = why_not(r2, b2, h2)
        check("a key outside the repository's tree: not covered, named", "operator/memory/domains/x.md" in why, why)
        r3, b3, h3 = drain_repo("drain-extra", {f"{SLICE}#First": {**good_writer, "note": "x"}})
        why = why_not(r3, b3, h3)
        check("a value with an extra field: not covered, named", f"{SLICE}#First" in why and "exactly" in why, why)
        r3b, b3b, h3b = drain_repo("drain-missing", {f"{SLICE}#First": {"agent": "python-dev-03"}})
        check("a value with a field missing is not covered either (the closed shape)", "exactly" in why_not(r3b, b3b, h3b), why_not(r3b, b3b, h3b))
        r4, b4, h4 = drain_repo("drain-date", {f"{SLICE}#First": {**good_writer, "observed": "2026-13-40"}})
        why = why_not(r4, b4, h4)
        check("a malformed observed date: not covered, named", "observed" in why and f"{SLICE}#First" in why, why)
        r4b, b4b, h4b = drain_repo("drain-date2", {f"{SLICE}#First": {**good_writer, "observed": "2026-1-4"}})
        check("a date not written YYYY-MM-DD: not covered", "observed" in why_not(r4b, b4b, h4b), why_not(r4b, b4b, h4b))
        r4c, b4c, h4c = drain_repo("drain-agent", {f"{SLICE}#First": {**good_writer, "agent": "Not A Login"}})
        check("an agent that is no login: not covered", "agent" in why_not(r4c, b4c, h4c), why_not(r4c, b4c, h4c))
        r4d, b4d, h4d = drain_repo("drain-host", {f"{SLICE}#First": {**good_writer, "host": "bad host"}})
        check("a host that is no host: not covered", "host" in why_not(r4d, b4d, h4d), why_not(r4d, b4d, h4d))
        r4e, b4e, h4e = drain_repo("drain-host-unknown", {f"{SLICE}#First": {**good_writer, "host": "unknown"}})
        check("the placeholder host the assembler gives an origin that names none matches the host shape and is no writer's host: not covered, named",
              "host" in why_not(r4e, b4e, h4e) and "unknown" in why_not(r4e, b4e, h4e), why_not(r4e, b4e, h4e))
        r5, b5, h5 = drain_repo("drain-nofile", {f"{SLICE}#First": good_writer, f"{SLICE.replace('one', 'gone')}#First": good_writer})
        check("a key whose file is not at the head: not covered, named", "gone.md" in why_not(r5, b5, h5), why_not(r5, b5, h5))
        r6, b6, h6 = drain_repo("drain-badjson", "{ not json")
        check("a writers file that is no JSON: not covered", why_not(r6, b6, h6) != "" and not rc.review_counts(writers_review(b6, h6), r6, [], [WF]))
        r6b, b6b, h6b = drain_repo("drain-dupkey", '{"a.md#H": {}, "a.md#H": {}}')
        check("a key given twice: not covered", why_not(r6b, b6b, h6b) != "")
        r6c, b6c, h6c = drain_repo("drain-list", "[]")
        check("a writers file that is no object: not covered", "object" in why_not(r6c, b6c, h6c), why_not(r6c, b6c, h6c))
        r7, b7, h7 = drain_repo("drain-elsewhere", ok_doc, path="docs/drain-writers.json")
        check("the same basename outside a corpus root: not covered", not rc.review_counts(
            writers_review(b7, h7, "docs/drain-writers.json"), r7, [], [WF]))
        check("(control) the same file at the corpus root the layout names: counted", rc.review_counts(writers_review(db, dh), dr, [], [WF]))
        check("no clone: not covered", not rc.review_counts(writers_review(db, dh), None, [], [WF]))
        check("a clone that lacks the review's commits: not covered", not rc.review_counts(writers_review(db, dh), repo_at("drain-empty-clone"), [], [WF]))
        r8 = repo_at("drain-deleted")
        b8 = icommit(r8, "base", {SLICE: "## First\n\nx\n", WF: json.dumps({f"{SLICE}#First": good_writer})})
        h8 = icommit(r8, "the drain deletes the writers file", {WF: None})
        check("a writers file deleted at the head is never covered", not rc.review_counts(writers_review(b8, h8), r8, [], [WF]))
        r9 = repo_at("drain-symlink")
        b9 = icommit(r9, "base", {SLICE: "## First\n\nx\n", "real.json": json.dumps({f"{SLICE}#First": good_writer})})
        os.makedirs(os.path.join(r9, ".agent-fabric", "memory"), exist_ok=True)
        os.symlink("../../real.json", os.path.join(r9, WF))
        ig(r9, "add", "-A")
        ig(r9, "commit", "-q", "-m", "a link where the file goes")
        h9 = ig(r9, "rev-parse", "HEAD")
        check("a symlink at the writers path is no file at the head: not covered", not rc.review_counts(writers_review(b9, h9), r9, [], [WF]))
        r9b = repo_at("drain-symlink-json")
        b9b = icommit(r9b, "base", {SLICE: "## First\n\nx\n", "own.py": "own\n"})
        os.makedirs(os.path.join(r9b, ".agent-fabric", "memory"), exist_ok=True)
        os.symlink("{}", os.path.join(r9b, WF))   # the link's blob is its target's text: valid JSON, so only the mode refuses it
        ig(r9b, "add", "-A")
        ig(r9b, "commit", "-q", "-m", "a link whose target text is an empty object")
        check("a symlink whose own text reads as an empty writers object is still no file: not covered",
              not rc.review_counts(writers_review(b9b, ig(r9b, "rev-parse", "HEAD")), r9b, [], [WF]))
        LNK = SLICE.replace("one", "lnk")
        r10b = repo_at("drain-slice-link-text")
        b10b = icommit(r10b, "base", {SLICE: "## First\n\nx\n"})
        os.makedirs(os.path.join(r10b, ".agent-fabric", "memory"), exist_ok=True)
        os.symlink("## First", os.path.join(r10b, LNK))   # its blob reads as a slice with the heading
        with open(os.path.join(r10b, WF), "w", encoding="utf-8") as fh:
            json.dump({f"{LNK}#First": good_writer}, fh)
        ig(r10b, "add", "-A")
        ig(r10b, "commit", "-q", "-m", "the link and the writers file")
        h10b = ig(r10b, "rev-parse", "HEAD")
        check("a key naming a symlink whose own text reads as a slice with the heading: not covered",
              not rc.review_counts(writers_review(b10b, h10b), r10b, [], [WF]))
        r10, b10, h10 = drain_repo("drain-slice-link", {f"{SLICE.replace('one', 'lnk')}#First": good_writer})
        os.symlink("one.md", os.path.join(r10, os.path.dirname(SLICE), "lnk.md"))
        ig(r10, "add", "-A")
        ig(r10, "commit", "-q", "-m", "a link as the slice")
        check("a key naming a symlink is no file at the head: not covered", not rc.review_counts(writers_review(b10, ig(r10, "rev-parse", "HEAD")), r10, [], [WF]))
        r11, b11, h11 = drain_repo("drain-two", ok_doc, extra={"lib/a.py": "a\n"})
        two = review(b11, h11, {WF: {"status": "not read", "reason": "x"}, "lib/a.py": {"status": "not read", "reason": "y"}}, {"status": "read", "reason": ""})
        check("the writers file covers only itself: another not-read path keeps the review partial", not rc.review_counts(two, r11, [], [WF]))

        print("the reader entry: the policy is the control plane's, the clone is the PR's repository's")
        op = os.path.join(imp_tmp, "operator")
        os.makedirs(os.path.join(op, "policies"))
        os.makedirs(os.path.join(op, "projects"))
        with open(os.path.join(op, "projects", "registry.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "projects": {}}, f)
        policy_doc = {"default": {"format": "ssh", "since": None}, "repositories": {},
                      "imported": {"acme/widget": [{"tip": tip, "source": "acme/src@" + "c" * 40, "note": "step C"}]}}
        with open(os.path.join(op, "policies", "signing.json"), "w", encoding="utf-8") as f:
            json.dump(policy_doc, f)
        penv = {"AGENT_FABRIC_OPERATOR": op}
        check("the tips are the policy's for that repository", rc.imported_tips_for("acme/widget", penv) == [tip], rc.imported_tips_for("acme/widget", penv))
        check("another repository has none", rc.imported_tips_for("acme/other", penv) == [])
        check("an unreadable policy leaves none", rc.imported_tips_for("acme/widget", {"AGENT_FABRIC_OPERATOR": os.path.join(imp_tmp, "nowhere")}) == [])
        check("no repository, no tips", rc.imported_tips_for(None, penv) == [])
        broken = os.path.join(imp_tmp, "broken")
        os.makedirs(os.path.join(broken, "policies"))
        os.makedirs(os.path.join(broken, "projects"))
        with open(os.path.join(broken, "policies", "signing.json"), "w", encoding="utf-8") as f:
            f.write("{not json")
        with open(os.path.join(broken, "projects", "registry.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "projects": {}}, f)
        check("a policy that does not parse leaves none, never a tip", rc.imported_tips_for("acme/widget", {"AGENT_FABRIC_OPERATOR": broken}) == [])
        check("a clone whose origin is not the repository is no clone of it", rc.clone_for("acme/widget", w) is None)
        ig(w, "remote", "add", "origin", "https://github.com/Acme/Widget.git")
        check("a clone whose origin is the repository (any case) is its clone", rc.clone_for("acme/widget", w) == w)
        check("counts(): clone and policy found, counted", rc.counts(r_def, "acme/widget", w, penv))
        check("counts(): the same review for a repository the policy does not list: not counted", not rc.counts(r_def, "acme/other", w, penv))
        check("counts(): no review, not counted", not rc.counts(None, "acme/widget", w, penv))

        print("the writers files are the control plane's: the registry and the layout name them, never the tree under review")
        opw = os.path.join(imp_tmp, "operator-w")
        os.makedirs(os.path.join(opw, "projects"))
        os.makedirs(os.path.join(opw, "policies"))
        with open(os.path.join(opw, "policies", "signing.json"), "w", encoding="utf-8") as f:
            json.dump({"default": {"format": "ssh", "since": None}, "repositories": {}}, f)
        with open(os.path.join(opw, "projects", "registry.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "projects": {
                "widget": {"remotes": ["https://github.com/acme/drained"], "memory": ".agent-fabric/memory"},
                "blueteam-fabric": {"remotes": ["https://github.com/acme/operator"], "memory": ".agent-fabric/memory"},
                "held": {"remotes": ["https://github.com/acme/held"], "memory": "projects/held/memory"},
                "garbled": {"remotes": ["https://github.com/acme/garbled"], "memory": "operator"}}}, f)
        wenv = {"AGENT_FABRIC_OPERATOR": opw}
        check("a project's repository: the writers file at its corpus root", rc.writers_files_for("acme/drained", wenv) == [WF], rc.writers_files_for("acme/drained", wenv))
        check("(any case)", rc.writers_files_for("Acme/Drained", wenv) == [WF])
        check("the operator's repository: its field corpus too, and the corpus of each project it holds (a misdeclared one has none named, and costs no other)",
              rc.writers_files_for("acme/operator", wenv) == [WF, "memory/drain-writers.json", "projects/held/memory/drain-writers.json"], rc.writers_files_for("acme/operator", wenv))
        check("a project whose corpus the operator holds: no writers file here", rc.writers_files_for("acme/held", wenv) == [], rc.writers_files_for("acme/held", wenv))
        check("a repository the registry does not hold: none", rc.writers_files_for("acme/else", wenv) == [])
        check("no registry: none, never a guess", rc.writers_files_for("acme/drained", {"AGENT_FABRIC_OPERATOR": os.path.join(imp_tmp, "nowhere")}) == [])
        ig(dr, "remote", "add", "origin", "https://github.com/acme/drained.git")
        check("counts(): the registry's writers file, the clone the PR's: counted", rc.counts(writers_review(db, dh), "acme/drained", dr, wenv))
        check("counts(): the same review for a repository the registry does not hold: not counted", not rc.counts(writers_review(db, dh), "acme/else", dr, wenv))
        check("counts(): the clone of another repository is no clone of this one", not rc.counts(writers_review(db, dh), "acme/operator", dr, wenv))
        check("not_counted_because names the first failing key through the reader's entry",
              "No such heading" in rc.not_counted_because(writers_review(b1, h1), "acme/drained", (ig(r1, "remote", "add", "origin", "https://github.com/acme/drained.git"), r1)[1], wenv))
        check("(control) it says nothing for a review that counts", rc.not_counted_because(writers_review(db, dh), "acme/drained", dr, wenv) == "")

        from github.review_status import verdicts as w_verdicts
        w_was_cwd, w_was_op = os.getcwd(), os.environ.get("AGENT_FABRIC_OPERATOR")

        def gate_row(rev: rc.Review) -> dict:
            body = "\n".join([rc.format_marker(rev.marker.base, rev.marker.head, CARD, CONFIG), rc.partial_line(rev.coverage), "", rc.render_block(rev.coverage)])
            return {"body": body, "commit_id": rev.marker.head}
        try:
            os.environ["AGENT_FABRIC_OPERATOR"] = opw
            os.chdir(dr)
            check("the gate (uncounted_v2) counts the drain-shaped review whose writers file passes", w_verdicts.uncounted_v2(gate_row(writers_review(db, dh)), "acme/drained") == "")
            os.chdir(r1)
            check("(control) the same review from a clone whose writers file fails: the gate's reason names the key",
                  "No such heading" in w_verdicts.uncounted_v2(gate_row(writers_review(b1, h1)), "acme/drained"),
                  w_verdicts.uncounted_v2(gate_row(writers_review(b1, h1)), "acme/drained"))
            os.chdir(imp_tmp)
            check("outside a clone of the repository the reason is the plain partial line",
                  w_verdicts.uncounted_v2(gate_row(writers_review(db, dh)), "acme/drained").startswith("partial coverage"))
        finally:
            os.chdir(w_was_cwd)
            if w_was_op is None:
                os.environ.pop("AGENT_FABRIC_OPERATOR", None)
            else:
                os.environ["AGENT_FABRIC_OPERATOR"] = w_was_op

        print("the readers: the same review counts in the clone and not outside it")
        import results
        from github import pr_counts
        from github.review_status import verdicts
        body = "\n".join([rc.format_marker(base0, head, CARD, CONFIG), rc.partial_line(r_def.coverage), "", rc.render_block(r_def.coverage)])
        row = {"body": body, "commit_id": head, "commit": {"oid": head}}
        pr = {"headRefOid": head, "reviews": {"nodes": [row]}}
        was_cwd, was_op = os.getcwd(), os.environ.get("AGENT_FABRIC_OPERATOR")
        try:
            os.environ["AGENT_FABRIC_OPERATOR"] = op
            os.chdir(w)
            check("uncounted_v2 in the clone: counts", verdicts.uncounted_v2(row, "acme/widget") == "", verdicts.uncounted_v2(row, "acme/widget"))
            check("engines_on_head in the clone: an engine on the head", pr_counts.engines_on_head(pr, [], "acme/widget") == {"claude"})
            check("covers_head in the clone: the head's coverage", results.covers_head({**row, "commit": {"oid": head}}, head, "acme/widget"))
            for label, repo_arg in (("no repository named", None), ("a repository the policy lists no tip for", "acme/other")):
                check(f"uncounted_v2, {label}: as before", "partial coverage" in verdicts.uncounted_v2(row, repo_arg), verdicts.uncounted_v2(row, repo_arg))
                check(f"engines_on_head, {label}: none", pr_counts.engines_on_head(pr, [], repo_arg) == set())
                check(f"covers_head, {label}: not the head's", not results.covers_head(row, head, repo_arg))
            os.chdir(imp_tmp)
            check("uncounted_v2 outside a clone: as before", "partial coverage" in verdicts.uncounted_v2(row, "acme/widget"))
            check("engines_on_head outside a clone: none", pr_counts.engines_on_head(pr, [], "acme/widget") == set())
        finally:
            os.chdir(was_cwd)
            if was_op is None:
                os.environ.pop("AGENT_FABRIC_OPERATOR", None)
            else:
                os.environ["AGENT_FABRIC_OPERATOR"] = was_op

    print(f"\ntest_review_coverage: {'OK' if not fails else f'FAILED — {fails} check(s)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
