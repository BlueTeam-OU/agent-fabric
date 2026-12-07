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
from github import review_observations as obs  # noqa: E402

BIN = os.path.join(HERE, "bin", "fabric-review-mcp")
fails = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global fails
    print(("  ok    " if ok else "  FAIL  ") + label + ("" if ok else f"\n        {detail[:600]}"))
    fails += 0 if ok else 1


def finding(label: str, cite: str = "") -> str:
    return f"Finding: {label} | P2 | high | tools/x.py | a defect {cite}".rstrip()


def report(*lines: str) -> str:
    return "\n".join(lines) + "\n"


def log(*rows: dict) -> str:
    return "".join(json.dumps(r) + "\n" for r in rows)


GOOD = {"id": "obs-1", "tool": "review_show", "args": {}, "ok": True, "bytes": 3}
BAD = {"id": "obs-2", "tool": "review_show", "args": {}, "ok": False, "bytes": 3}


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
    two = log(GOOD, BAD)
    check("a valid report passes", obs.problems(report(finding("F1", "[[obs-1]]")), two) == [])
    check("two findings, one citing two calls, pass", obs.problems(report(finding("F1", "[[obs-1]] [[obs-1]]"), finding("F2", "[[obs-1]]")), two) == [])
    check("`Finding: none` needs no citation", obs.problems(report("Finding: none"), "") == [])
    p = obs.problems(report(finding("F1"), finding("F2", "[[obs-1]]")), two)
    check("a finding that cites nothing is named, the citing one is not", len(p) == 1 and "F1" in p[0] and "cites no" in p[0], str(p))
    for bad in ("[[obs-]]", "[[obs-0]]", "[[obs-01]]", "[[OBS-1]]", "[[obs-1x]]", "[[obs 1]]", "[[obs]]"):
        p = obs.problems(report(finding("F1", bad)), two)
        check(f"malformed {bad}", len(p) == 1 and "not an observation id" in p[0], str(p))
    check("control: the same finding with a well-formed id passes", obs.problems(report(finding("F1", "[[obs-1]]")), two) == [])
    p = obs.problems(report(finding("F1", "[[obs-9]]")), two)
    check("an id the log has no call for", len(p) == 1 and "no such call" in p[0], str(p))
    p = obs.problems(report(finding("F1", "[[obs-1]]")), "")
    check("an empty log is no call at all, never a pass", len(p) == 1 and "no such call" in p[0], str(p))
    p = obs.problems(report(finding("F1", "[[obs-2]]")), two)
    check("a failed call", len(p) == 1 and "failed" in p[0] and "review_show" in p[0], str(p))
    p = obs.problems(report(finding("F1", "[[obs-1]]")), "not json\n" + log(GOOD, {"id": "obs-3"}))
    check("a log line that is no call record is a problem", sum("not a call record" in x for x in p) == 2, str(p))
    p = obs.problems(report(finding("F1", "[[obs-1]]")), log(GOOD, GOOD))
    check("an id logged twice is a problem", len(p) == 1 and "twice" in p[0], str(p))
    check("a report with no Finding line has nothing to check", obs.problems("Verdict: ok\n", two) == [])

    print("-- the validator's command line")
    rep, lg = os.path.join(scratch, "r.md"), os.path.join(scratch, "l.jsonl")
    for path, text in ((rep, report(finding("F1"))), (lg, two)):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    r = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "tools", "fabric", "github", "review_observations.py"), rep, lg],
                       capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"}, timeout=60)
    check("a problem is a line on stdout and exit 1", r.returncode == 1 and "F1 cites no" in r.stdout, r.stdout + r.stderr)
    r = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "tools", "fabric", "github", "review_observations.py"), rep, lg + ".none"],
                       capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"}, timeout=60)
    check("an unreadable log is exit 2, no traceback", r.returncode == 2 and "Traceback" not in r.stderr, r.stdout + r.stderr)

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
    # the pieces together: the report cites what the log says
    with open(os.path.join(logdir, files[0]), encoding="utf-8") as fh:
        logged = fh.read()
    check("a report citing the good call passes against the real log, the refused one does not",
          obs.problems(report(finding("F1", "[[obs-1]]")), logged) == [] and len(obs.problems(report(finding("F1", "[[obs-2]]")), logged)) == 1)

    inside = os.path.join(clone, "obs.jsonl")
    os.environ["FABRIC_REVIEW_OBS_LOG"] = inside
    s2 = srv.Server()
    r = s2.call("review_log", {"head": head})
    check("a log path inside the clone is refused: nothing written, the call still answered and stamped",
          not os.path.exists(inside) and r["content"][0]["text"].startswith("OBS: obs-1\n") and not r["isError"])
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
