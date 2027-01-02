#!/usr/bin/env python3
"""The SessionStart hook that drains the GZCoord inbox (the command naming
bin/gzcoord-inbox), in the workspace template and in this repository's own
.claude/settings.json.

The line's last words are what a session believes about its inbox, so
each outcome of the drain ends in the one verdict line that is true:
  1. stdout only, exit 0             -> "is a snapshot", no notes heading
  2. stdout and stderr, exit 0       -> the stderr shown as notes, still a
     snapshot ("relay started" is not a failure)
  3. stderr only, exit 0 (a refusal: no pinned Python, no token; entry.py
     exits 0 when nothing can start) -> "did not run", never "snapshot"
     or "nothing new"
  4. any non-zero exit, with or without output -> "FAILED (exit N)"
  5. nothing at all, exit 0           -> "found nothing new"
  6. mktemp failing                   -> the mixed output and a line
     saying so, never "nothing new"
  7. the drain missing                -> "NO inbox drain ran"
A harness shows a hook's stdout at exit 0, so a verdict said only on
stderr is silence, which reads as "nothing new" (j190).

Method: the command is read from each file and run by bash with the
file's root variable pointing at a sandbox whose bin/gzcoord-inbox is a
/bin/sh stub printing $STUB_OUT / $STUB_ERR and exiting $STUB_RC.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
# Each file names the fabric through its own variable: the template's is
# substituted at render, this repository's is the harness's project dir.
FILES = (("runtime/claude-code/workspace/settings.json", "AGENT_FABRIC_ROOT"),
         (".claude/settings.json", "CLAUDE_PROJECT_DIR"))
BASH = shutil.which("bash")  # absolute: case 6 runs on a PATH without it

STUB = """#!/bin/sh
[ -n "$STUB_OUT" ] && printf '%s\\n' "$STUB_OUT"
[ -n "$STUB_ERR" ] && printf '%s\\n' "$STUB_ERR" >&2
exit "${STUB_RC:-0}"
"""

SNAPSHOT = "gzcoord: the drain above is a snapshot."
NOTHING = "gzcoord: the inbox drain found nothing new."
DID_NOT_RUN = "gzcoord: the inbox drain did not run; the lines above say why."
NOTES = "gzcoord: notes from the drain, not errors:"
VERDICTS = ("is a snapshot", "found nothing new", "did not run", "FAILED", "mktemp failed", "NO inbox drain")


def drain_command(path: str) -> str:
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        settings = json.load(f)
    found = [h["command"] for group in settings["hooks"]["SessionStart"]
             for h in group["hooks"] if "bin/gzcoord-inbox" in h["command"]]
    if len(found) != 1:
        raise SystemExit(f"{path}: expected one SessionStart hook naming bin/gzcoord-inbox, found {len(found)}")
    return found[0]


def main() -> int:
    fails = 0

    def check(label, rc, out, want, absent=(), only=None):
        nonlocal fails
        problems = []
        if rc != 0:
            problems.append(f"hook exited {rc}")
        lines = out.splitlines()
        if not lines or not any(v in lines[-1] for v in VERDICTS):
            problems.append(f"last line is no verdict: {lines[-1:]!r}")
        problems += [f"missing {w!r}" for w in want if w not in out]
        problems += [f"unexpected {a!r}" for a in absent if a in out]
        if only:
            got = [v for v in VERDICTS if v in out]
            if got != [only]:
                problems.append(f"verdicts {got!r}, want only {only!r}")
        good = not problems
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {'; '.join(problems)}\n{out}"))
        fails += not good

    for path, var in FILES:
        cmd = drain_command(path)
        with tempfile.TemporaryDirectory(prefix="test_session_start_drain.") as sandbox:
            fabric = os.path.join(sandbox, "fabric")
            os.makedirs(os.path.join(fabric, "bin"))
            stub = os.path.join(fabric, "bin", "gzcoord-inbox")
            with open(stub, "w") as fh:
                fh.write(STUB)
            os.chmod(stub, 0o755)

            def run(extra, path_env=None):
                env = {"PATH": path_env or os.environ["PATH"], "HOME": sandbox, var: fabric, **extra}
                p = subprocess.run([BASH, "-c", cmd], env=env, stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, timeout=60)
                return p.returncode, p.stdout

            t = f"{path}:"
            check(f"{t} 1 stdout only", *run({"STUB_OUT": "MSG one"}), ["MSG one", SNAPSHOT], [NOTES], "is a snapshot")
            rc, out = run({"STUB_OUT": "MSG one", "STUB_ERR": "relay started"})
            check(f"{t} 2 stdout+stderr", rc, out, ["MSG one", NOTES, "relay started", SNAPSHOT], (), "is a snapshot")
            check(f"{t} 2 notes follow their heading", 0, out if out.find(NOTES) < out.find("relay started") else "",
                  [SNAPSHOT])
            check(f"{t} 3 refusal at exit 0", *run({"STUB_ERR": "gzcoord inbox: no token"}),
                  ["no token", DID_NOT_RUN], (), "did not run")
            check(f"{t} 4a failure with stderr", *run({"STUB_ERR": "Traceback boom", "STUB_RC": "3"}),
                  ["Traceback boom", "FAILED (exit 3)"], (), "FAILED")
            check(f"{t} 4b silent failure", *run({"STUB_RC": "1"}), ["FAILED (exit 1)"], (), "FAILED")
            check(f"{t} 4c output then failure", *run({"STUB_OUT": "MSG half", "STUB_RC": "2"}),
                  ["MSG half", "FAILED (exit 2)"], (), "FAILED")
            check(f"{t} 5 nothing", *run({}), [NOTHING], (), "found nothing new")

            # 6: a PATH whose mktemp fails; cat and rm stay real.
            tools = os.path.join(sandbox, "tools")
            os.makedirs(tools)
            for name in ("cat", "rm"):
                os.symlink(shutil.which(name), os.path.join(tools, name))
            with open(os.path.join(tools, "mktemp"), "w") as fh:
                fh.write("#!/bin/sh\nexit 1\n")
            os.chmod(os.path.join(tools, "mktemp"), 0o755)
            check(f"{t} 6a mktemp fails, refusal", *run({"STUB_ERR": "no token"}, tools),
                  ["mktemp failed", "no token", "(exit 0)"], (), "mktemp failed")
            check(f"{t} 6b mktemp fails, nothing", *run({}, tools), ["mktemp failed", "(exit 0)"], (), "mktemp failed")
            check(f"{t} 6c mktemp fails, failure", *run({"STUB_RC": "4"}, tools),
                  ["mktemp failed", "(exit 4)"], (), "mktemp failed")

            os.remove(stub)
            check(f"{t} 7 drain missing", *run({}), ["NO inbox drain ran"], (), "NO inbox drain")

    print(f"test_session_start_drain: {fails} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
