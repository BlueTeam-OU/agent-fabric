#!/usr/bin/env python3
"""review_mcp observation stamp (server.py) and github/review_observations.py (REQUEST 01a250dc): every review_* result opens with
`OBS: obs-<n>` and leaves one log line; the validator names a finding with no citation, a malformed id, an unlogged call, a failed call.
Plain script: prints ok/FAIL, exit 1 on any failure. Environment of its own: a scratch HOME, nothing of the session's."""
from __future__ import annotations

import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tests"))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from instance_fixtures import own_instance_tree  # noqa: E402

own_instance_tree()

from review_mcp import server as srv  # noqa: E402
import errors  # noqa: E402
from github import review_coverage, review_observations as obs  # noqa: E402

BIN = os.path.join(HERE, "bin", "fabric-review-mcp")
fails = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global fails
    print(("  ok    " if ok else "  FAIL  ") + label + ("" if ok else f"\n        {detail[:600]}"))
    fails += 0 if ok else 1


BASE = "b" * 40
MID = "c" * 40
HEAD = "d" * 40
RANGE = {BASE, MID, HEAD}


def finding(label: str, path: str = "tools/x.py") -> str:
    return f"Finding: {label} | P2 | certain | {path} | a defect, see [[obs-9]] in prose"


def report(*lines: str) -> str:
    return "\n".join(lines) + "\n"


def row(n: int, tool: str, ok: bool = True, resolved: dict | None = None, **args) -> dict:
    return {"id": f"obs-{n}", "tool": tool, "args": args, "ok": ok, "bytes": 3, "resolved": {"head": HEAD} if resolved is None else resolved}


def log(*rows: dict) -> list[str]:
    return ["".join(json.dumps(r) + "\n" for r in rows)]


def probs(text: str, rows: list[str]) -> list[str]:
    return obs.problems(text, rows, BASE, HEAD, RANGE)


SHOW = row(1, "review_show", rev=HEAD, path="tools/x.py", resolved={"rev": HEAD})
FAILED = row(2, "review_show", ok=False, rev=HEAD, path="tools/x.py", resolved={"rev": HEAD})
OTHER = row(3, "review_show", rev=HEAD, path="tools/y.py", resolved={"rev": HEAD})
GOOD = report(finding("F1"), "Evidence: F1 | obs-1")


def main() -> int:
    scratch = os.path.realpath(tempfile.mkdtemp(prefix="test_review_observations."))
    atexit.register(shutil.rmtree, scratch, True)
    home = os.path.join(scratch, "home")
    clone = os.path.join(home, "clone")
    os.makedirs(clone)
    env = {"PATH": "/usr/bin:/bin", "HOME": home, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}
    for argv in (["git", "init", "-q", "-b", "main", clone], ["git", "-C", clone, "commit", "-q", "--allow-empty", "-m", "base"]):
        subprocess.run(argv, env=env, check=True, capture_output=True, timeout=60)
    head = subprocess.run(["git", "-C", clone, "rev-parse", "HEAD"], env=env, check=True, capture_output=True, text=True).stdout.strip()
    os.environ.clear()
    os.environ.update({"PATH": "/usr/bin:/bin", "HOME": home, "LANG": "C.UTF-8", "CLAUDE_PROJECT_DIR": clone})

    print("-- the validator")
    rows = log(SHOW, FAILED, OTHER)
    check("a valid report passes", probs(GOOD, rows) == [], str(probs(GOOD, rows)))
    check("`Finding: none` needs no Evidence", probs("Finding: none\n", rows) == [])
    p = probs(report(finding("F1")), rows)
    check("a finding with no Evidence line", p == ["finding F1 has no Evidence line"], str(p))
    p = probs(report(finding("F1").replace("[[obs-9]]", "[[obs-1]]")), rows)
    check("[[obs-1]] in the summary is no citation", p == ["finding F1 has no Evidence line"], str(p))
    for bad in ("F1 | obs-0", "F1 | obs-01", "F1 | OBS-1", "F1 | obs-1x", "F1 | obs 1", "F1 | ", "F1 | obs-1,", "F1 | obs-1, obs-1", "obs-1", "F1 | obs-1 | x"):
        p = probs(report(finding("F1"), "Evidence: " + bad), rows)
        check(f"malformed `Evidence: {bad}`", any("does not fit" in x for x in p) and any("no Evidence line" in x for x in p), str(p))
    p = probs(report(finding("F1"), "Evidence: F1 | obs-1", "Evidence: F1 | obs-3"), rows)
    check("a label with two Evidence lines", len(p) == 1 and "repeated label" in p[0], str(p))
    p = probs(report(finding("F1"), "Evidence: F1 | obs-1", "Evidence: F7 | obs-1"), rows)
    check("an Evidence line naming no finding", p == ["Evidence line names F7, which is no finding of the report"], str(p))
    p = probs(report(finding("F1"), "Evidence: F1 | obs-7"), rows)
    check("an id with no call", len(p) == 1 and "no such call" in p[0], str(p))
    p = probs(report(finding("F1"), "Evidence: F1 | obs-2"), rows)
    check("a failed call", len(p) == 1 and "failed" in p[0] and "review_show" in p[0], str(p))
    p = probs(report(finding("F1"), "Evidence: F1 | obs-1, obs-2"), rows)
    check("one good call among a failed one: the failed one is still named", len(p) == 1 and "obs-2" in p[0], str(p))
    p = probs(report(finding("F1"), "Evidence: F1 | obs-3"), rows)
    check("a call that read another path covers nothing", len(p) == 1 and "covers tools/x.py" in p[0], str(p))
    check("a finding with path - has none to cover", probs(report(finding("F1", "-"), "Evidence: F1 | obs-3"), rows) == [])
    check("path:line is the path", probs(report(finding("F1", "tools/x.py:12"), "Evidence: F1 | obs-1"), rows) == [])
    p = probs(GOOD, log(SHOW, {**SHOW, "tool": "review_blame"}))
    check("an id logged twice in the range is ambiguous", len(p) == 1 and "two servers" in p[0], str(p))
    other_review = {**SHOW, "resolved": {"rev": "e" * 40}}
    check("control: the same id of another review's range is not counted", probs(GOOD, log(SHOW, other_review)) == [])
    p = probs(GOOD, log(other_review))
    check("a log of another range is one 'no observation log', not a dangling id",
          len(p) == 1 and p[0].startswith("no observation log"), str(p))
    check("no log at all is the same one problem", probs(GOOD, []) == p and probs(GOOD, [""]) == p)
    p = probs(GOOD, ["not json\n"] + log(SHOW, {"id": "obs-3"}, {**SHOW, "id": "obs-4", "resolved": {"rev": ["x"]}}))
    check("a log line that is no call record, a non-string commit included, is a problem and no traceback",
          sum("not a call record" in x for x in p) == 3, str(p))
    check("a row naming no commit is in no range", probs(GOOD, log(row(1, "review_show", resolved={}, path="tools/x.py")))[0].startswith("no observation log"))
    print("-- what covers a path")
    for label, r, want in (
            ("review_blame of it", row(1, "review_blame", rev=HEAD, path="tools/x.py", line_start=1, resolved={"rev": HEAD}), True),
            ("review_grep with a directory pathspec", row(1, "review_grep", rev=HEAD, pattern="a", pathspec="tools/"), True),
            ("review_grep with a glob list", row(1, "review_grep", rev=HEAD, pattern="a", pathspec=["z", "tools/*.py"]), True),
            ("review_grep with no pathspec", row(1, "review_grep", rev=HEAD, pattern="a"), False),
            ("review_grep of another directory", row(1, "review_grep", rev=HEAD, pattern="a", pathspec="tests/"), False),
            ("review_diff of exactly the range", row(1, "review_diff", base=BASE, head=HEAD, resolved={"base": BASE, "head": HEAD}), True),
            ("review_diff of a sub-range, no pathspec", row(1, "review_diff", base=MID, head=HEAD, resolved={"base": MID, "head": HEAD}), False),
            ("review_diff of a sub-range with the pathspec", row(1, "review_diff", base=MID, head=HEAD, pathspec=["tools/x.py"], resolved={"base": MID, "head": HEAD}), True),
            ("review_diff of the range, names only", row(1, "review_diff", base=BASE, head=HEAD, output="name-only", resolved={"base": BASE, "head": HEAD}), False),
            ("review_log of the path", row(1, "review_log", head=HEAD, path="tools/x.py"), False),
            ("review_check", row(1, "review_check", head=HEAD, argv=["cat", "tools/x.py"]), False)):
        p = probs(GOOD, log(r))
        check(f"{label} {'covers' if want else 'does not cover'} it", (p == []) if want else (len(p) == 1 and "covers" in p[0]), str(p))

    print("-- the validator's command line and its reader")
    rev, _bad = errors.read_evidence("Evidence: F1 | obs-1, obs-2\nEvidence: F1 | obs-3\nEvidence: nonsense\n")
    check("errors.read_evidence: ids in order, a repeated label and a misfit both named", rev == [("F1", ["obs-1", "obs-2"])] and len(_bad) == 2, str((rev, _bad)))
    gate = errors.parse_machine_lines("Finding: F1 | P2 | certain | a.py | s\nJudgement: F2 | fixed | why\nEvidence: F1 | obs-1\n")
    odd = errors.parse_machine_lines("Finding: F1 | P2 | certain | a.py | s\nJudgement: F2 | fixed | why\nEvidence: F1 | obs-0\nEvidence: junk\nEvidence: F9 | obs-1\n")
    check("a report with a bad or dangling Evidence line parses for the gates exactly as without it",
          odd is not None and not odd.unparsed and (odd.findings, odd.judgements) == (gate.findings, gate.judgements)
          and (odd.findings, odd.judgements) == ([("F1", "P2")], [("F2", "fixed", "why")]), str(odd))
    marker = review_coverage.format_marker(BASE, HEAD, "a" * 40, "f" * 64)
    repo = os.path.join(scratch, "rg")
    os.makedirs(repo)
    shas = []
    for i in range(3):
        subprocess.run(["git", "-C", repo, "init", "-q", "-b", "main"] if i == 0 else ["true"], env=env, check=True, capture_output=True, timeout=60)
        subprocess.run(["git", "-C", repo, "commit", "-q", "--allow-empty", "-m", str(i)], env=env, check=True, capture_output=True, timeout=60)
        shas.append(subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], env=env, check=True, capture_output=True, text=True).stdout.strip())
    check("range_commits: full ids of base and head, and what lies between",
          obs.range_commits(repo, shas[0], shas[2]) == (shas[0], shas[2], set(shas)))
    check("range_commits: a short id and a symbolic name resolve to the same",
          obs.range_commits(repo, shas[0][:12], "HEAD") == (shas[0], shas[2], set(shas)))
    rep = os.path.join(scratch, "r.md")
    logdir = os.path.join(scratch, "logs")
    os.makedirs(logdir)
    with open(rep, "w", encoding="utf-8") as fh:
        fh.write(report(finding("F1")))
    with open(os.path.join(logdir, "a.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(log({**SHOW, "resolved": {"rev": shas[1]}})[0])
    cli = [sys.executable, "-I", "-B", os.path.join(HERE, "tools", "fabric", "github", "review_observations.py")]
    run = lambda *a: subprocess.run(cli + list(a), capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"}, timeout=60)  # noqa: E731
    r = run(rep, logdir, "--repo", repo, "--range", shas[0][:12], "HEAD")
    check("a short base and a symbolic head are resolved before rows are matched (no 'no observation log')",
          r.returncode == 1 and r.stdout == "finding F1 has no Evidence line\n", r.stdout + r.stderr)
    r = run(rep, logdir, "--repo", repo, "--range", shas[0], shas[2])
    check("a problem is a line on stdout and exit 1; the log directory is read", r.returncode == 1 and r.stdout == "finding F1 has no Evidence line\n", r.stdout + r.stderr)
    with open(rep, "w", encoding="utf-8") as fh:
        fh.write(report(finding("F1"), "Evidence: F1 | obs-1"))
    r = run(rep, logdir, "--repo", repo, "--range", shas[0], shas[2])
    check("control: a cited, covering, in-range call is exit 0", r.returncode == 0 and r.stdout == "", r.stdout + r.stderr)
    r = run(rep, os.path.join(scratch, "no-such-log"), "--repo", repo, "--range", shas[0], shas[2])
    check("a missing log is 'no observation log' and exit 1, not unreadable", r.returncode == 1 and r.stdout.startswith("no observation log"), r.stdout + r.stderr)
    with open(rep, "w", encoding="utf-8") as fh:
        fh.write(marker + "\n" + report(finding("F1")))
    r = run(rep, logdir, "--repo", repo)
    check("the range is the report's marker when --range is absent: here it is not in the repository, so exit 2, no traceback",
          r.returncode == 2 and "Traceback" not in r.stderr, r.stdout + r.stderr)
    r = run(os.path.join(scratch, "no-such-report"), logdir)
    check("an unreadable report is exit 2", r.returncode == 2 and "Traceback" not in r.stderr, r.stdout + r.stderr)

    print("-- the server's stamp and log")
    state = os.path.join(scratch, "state")
    os.environ["AGENT_FABRIC_STATE_DIR"] = state
    server = srv.Server()
    first = server.call("review_log", {"head": head, "max_count": 1})
    text = first["content"][0]["text"]
    check("a call opens with OBS: obs-1 and keeps its content after it",
          not first["isError"] and text.startswith("OBS: obs-1\n") and head in text, text)
    refused = server.call("review_show", {"rev": "-x"})
    check("a ToolError is stamped obs-2 and is still an error", refused["isError"] and refused["content"][0]["text"].startswith("OBS: obs-2\n"))
    unknown = server.call("review_nothing", {})
    check("an unknown tool and non-object arguments are stamped too",
          unknown["content"][0]["text"].startswith("OBS: obs-3\n")
          and server.call("review_log", [])["content"][0]["text"].startswith("OBS: obs-4\n"))
    os.environ["FABRIC_REVIEW_OBS_LOG"] = os.path.join(scratch, "second.jsonl")   # two servers in one process would share a pid-named file
    check("a second server counts from 1 again", srv.Server().call("review_log", {"head": head})["content"][0]["text"].startswith("OBS: obs-1\n"))
    del os.environ["FABRIC_REVIEW_OBS_LOG"]
    logdir = os.path.dirname(server.log_path)
    check("the default log is under the agent's state directory", logdir.startswith(state + os.sep) and logdir.endswith("review-observations"), logdir)
    files = sorted(os.listdir(logdir))
    rows = [json.loads(ln) for ln in open(server.log_path, encoding="utf-8")]
    check("one log file per server process, none inside the clone", len(files) == 1 and not os.path.exists(os.path.join(clone, "review-observations")), str(files))
    check("the log has one line per call: id, tool, args, ok, bytes",
          [(r["id"], r["tool"], r["ok"]) for r in rows] == [("obs-1", "review_log", True), ("obs-2", "review_show", False),
                                                           ("obs-3", "review_nothing", False), ("obs-4", "review_log", False)]
          and rows[0]["args"] == {"head": head, "max_count": 1} and rows[0]["bytes"] == len(text.split("\n", 1)[1].encode()) and rows[3]["args"] is None, str(rows))
    mode = os.stat(os.path.join(logdir, files[0])).st_mode & 0o777
    check("the log is private to its account", mode == 0o600, oct(mode))
    check("the log names the commits a call read, as git resolved them", rows[0]["resolved"] == {"head": head} and rows[1]["resolved"] == {}, str(rows))
    short = server.call("review_log", {"head": "HEAD"})
    check("a name is logged as its commit id", json.loads(open(server.log_path, encoding="utf-8").readlines()[-1])["resolved"] == {"head": head} and not short["isError"])
    with open(server.log_path, encoding="utf-8") as fh:
        logged = fh.read()
    with open(os.path.join(clone, "f.txt"), "w", encoding="utf-8") as fh:
        fh.write("x\n")
    subprocess.run(["git", "-C", clone, "add", "f.txt"], env=env, check=True, capture_output=True, timeout=60)
    subprocess.run(["git", "-C", clone, "commit", "-q", "-m", "f"], env=env, check=True, capture_output=True, timeout=60)
    head2 = subprocess.run(["git", "-C", clone, "rev-parse", "HEAD"], env=env, check=True, capture_output=True, text=True).stdout.strip()
    server.call("review_show", {"rev": head2, "path": "f.txt"})
    with open(server.log_path, encoding="utf-8") as fh:
        logged = fh.read()
    n = len(logged.splitlines())
    check("the real log is read by the validator: the call that read f.txt covers it, the earlier log call does not",
          obs.problems(report(finding("F1", "f.txt"), f"Evidence: F1 | obs-{n}"), [logged], head2, head2, {head2}) == []
          and len(obs.problems(report(finding("F1", "f.txt"), "Evidence: F1 | obs-1"), [logged], head2, head2, {head, head2})) == 1)
    odd = server.call("review_log", {"head": "\ud800"})
    after = server.call("review_log", {"head": head})
    check("a lone surrogate in an argument is an error result, logged, and the next call is answered",
          odd["isError"] and odd["content"][0]["text"].startswith("OBS: obs-") and not after["isError"]
          and json.loads(open(server.log_path, encoding="utf-8").readlines()[-2])["args"] == {"head": "\ud800"})

    inside = os.path.join(clone, "obs.jsonl")
    os.environ["FABRIC_REVIEW_OBS_LOG"] = inside
    s2 = srv.Server()
    r = s2.call("review_log", {"head": head})
    check("a log path inside the clone is refused: nothing written, the call still answered and stamped",
          not os.path.exists(inside) and r["content"][0]["text"].startswith("OBS: obs-1\n") and not r["isError"])
    wt = os.path.join(scratch, "wt")
    subprocess.run(["git", "-C", clone, "worktree", "add", "-q", "--detach", wt, head], env=env, check=True, capture_output=True, timeout=60)
    os.environ["FABRIC_REVIEW_OBS_LOG"] = os.path.join(wt, "obs.jsonl")
    srv.Server().call("review_log", {"head": head})
    check("a log path inside a worktree of the clone (outside the clone's directory) is refused too", not os.path.exists(os.path.join(wt, "obs.jsonl")))
    os.environ["FABRIC_REVIEW_OBS_LOG"] = os.path.join(scratch, "unknown-repo.jsonl")
    del os.environ["CLAUDE_PROJECT_DIR"]
    s3 = srv.Server()
    s3.call("review_log", {"head": head})
    os.environ["CLAUDE_PROJECT_DIR"] = clone
    check("where the repository cannot be named nothing is known to be outside it: nothing is written", not os.path.exists(os.path.join(scratch, "unknown-repo.jsonl")))
    s3.call("review_log", {"head": head})
    check("that refusal is of one row, not of the server: the next call, the clone named again, is logged",
          [json.loads(ln)["id"] for ln in open(os.path.join(scratch, "unknown-repo.jsonl"), encoding="utf-8")] == ["obs-2"])
    real_append = srv.identity.append_line
    srv.identity.append_line = lambda *a, **k: (_ for _ in ()).throw(ValueError("encode"))
    try:
        os.environ["FABRIC_REVIEW_OBS_LOG"] = os.path.join(scratch, "valueerror.jsonl")
        r = srv.Server().call("review_log", {"head": head})
    finally:
        srv.identity.append_line = real_append
    check("a ValueError from the log write never fails the call", not r["isError"] and r["content"][0]["text"].startswith("OBS: obs-1\n"))
    os.environ["FABRIC_REVIEW_OBS_LOG"] = os.path.join(scratch, "elsewhere", "o.jsonl")
    srv.Server().call("review_log", {"head": head})
    check("FABRIC_REVIEW_OBS_LOG names the file, its directory made", os.path.isfile(os.path.join(scratch, "elsewhere", "o.jsonl")))
    blocker = os.path.join(scratch, "blocker")
    open(blocker, "w").close()
    os.environ["FABRIC_REVIEW_OBS_LOG"] = os.path.join(blocker, "o.jsonl")
    r = srv.Server().call("review_log", {"head": head})
    check("an unwritable log never fails the call", not r["isError"] and r["content"][0]["text"].startswith("OBS: obs-1\n"))

    print("-- over stdio, as Claude Code runs it")
    shared = os.path.join(scratch, "stdio.jsonl")
    msgs = [{"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": "review_log", "arguments": {"head": head}}} for i in (1, 2)]
    r = subprocess.run([BIN], input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, text=True, timeout=60,
                       env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": clone, "HOME": home, "AGENT_FABRIC_PYTHON": sys.executable,
                            "FABRIC_REVIEW_OBS_LOG": shared})
    got = [json.loads(ln)["result"]["content"][0]["text"].split("\n", 1)[0] for ln in r.stdout.splitlines()]
    check("the installed command stamps obs-1, obs-2 and logs both", got == ["OBS: obs-1", "OBS: obs-2"]
          and [json.loads(ln)["id"] for ln in open(shared, encoding="utf-8")] == ["obs-1", "obs-2"], r.stdout + r.stderr)
    print(f"{fails} failed" if fails else "all passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
