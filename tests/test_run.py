#!/usr/bin/env python3
"""tests/run.py and tests/static.py through their command lines, in scratch trees with fake suites: the section argument,
the run's own TMPDIR and environment, the leak report, the count of failed suites, the exit codes, the end of a run that
is signalled (TERM: exit 143 and nothing left; KILL: the watcher removes the directory), and the static checks'
findings. The oracle for the port of tests/run.sh and tests/static.sh is the contract their headers state and
tests/test_leak_check.py (its run.sh cases, run against a forwarder; the bash test of the same cases is gone). Plain script: ok/FAIL, exit 1 on any
failure."""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(ROOT, "tests")
fails = 0
# Every process this run starts carries this token in its environment (env() sets it; nothing on the way drops it), and
# the cases that look in /proc for their own processes match it: two runs of this file at once on one account (one inside
# a `tests/run.sh python`, one beside it) found each other's sleeps by command line, counted them as survivors and killed
# them — an escaped daemon killed by the other run closed its pipe early and failed the daemon case.
RUN_TOKEN_VARIABLE = "TEST_RUN_PY_TOKEN"
RUN_TOKEN = uuid.uuid4().hex


capture: list | None = None   # a case that judges check()'s own calls sets it: they are recorded, not counted


def check(label: str, good: bool, detail: object = "") -> None:
    global fails
    if capture is not None:
        capture.append((label, good))
        return
    print(f"  {'ok  ' if good else 'FAIL'} {label}", flush=True)
    if not good:
        fails += 1
        if detail != "":
            print("      " + str(detail).replace("\n", "\n      "))


def write(path: str, text: str, mode: int = 0o644) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.chmod(path, mode)


def tree(base: str, files: dict[str, str] | None = None, scripts: dict[str, str] | None = None, lease: bool = False) -> str:
    """A git tree holding the runner, the static checks, the python suites' runner, quiet stand-ins for the corpus lint
    and the routing check, and `files` (tests/test_*.py fakes, or anything) and `scripts` (executable); with `lease`,
    tools/fabric/lease.py, which a full run imports to take its lease (kept out of the others: the static cases count
    and lint what a tree holds)."""
    os.makedirs(os.path.join(base, "tests"))
    for name in ("run.py", "static.py", "run_python_suites.py"):
        shutil.copy(os.path.join(TESTS, name), os.path.join(base, "tests", name))
    # The tree's runtime directory (env()) sits in this suite's TMPDIR, which inside a full run is that run's scratch on
    # the account's runtime tmpfs (10% of RAM), shared with every suite running beside this one. Its free space
    # then fell under run.py's SCRATCH_FLOOR_MB, the nested run took /tmp, and every case that looks for the run's
    # directory under that runtime failed in the full run and passed alone. The floor itself is judged by the short_dir
    # case with an injected free(); here it is none, so these runs never depend on the host's free space.
    copied = os.path.join(base, "tests", "run.py")
    with open(copied, encoding="utf-8") as fh:
        text = fh.read()
    floor = re.compile(r"^SCRATCH_FLOOR_MB = \d+$", re.M)
    if len(floor.findall(text)) != 1:
        raise SystemExit("test_run: run.py's SCRATCH_FLOOR_MB line is not where the fixture lowers it")
    with open(copied, "w", encoding="utf-8") as fh:
        fh.write(floor.sub("SCRATCH_FLOOR_MB = 0", text))
    if lease:
        os.makedirs(os.path.join(base, "tools", "fabric"))
        for name in ("lease.py", "process.py"):   # lease.py imports process.py
            shutil.copy(os.path.join(ROOT, "tools", "fabric", name), os.path.join(base, "tools", "fabric", name))
    write(os.path.join(base, "tools/fabric/lint.py"), "pass\n")
    write(os.path.join(base, "tools/fabric/routing.py"), "pass\n")
    write(os.path.join(base, "runtime/provisioning/github-host-keys.fingerprints"), "")
    for name, text in (files or {}).items():
        write(os.path.join(base, name), text)
    for name, text in (scripts or {}).items():
        write(os.path.join(base, name), text, 0o755)
    for argv in (["init", "-q", "-b", "main"], ["add", "-A"]):
        subprocess.run(["git", "-C", base, *argv], check=True, capture_output=True, env=env(base))
    return base


def env(base: str, **extra: str) -> dict[str, str]:
    """Nothing of the session's: not its TMPDIR, its credentials, its git or its locale."""
    runtime = os.path.join(os.path.dirname(base), "runtime")
    os.makedirs(runtime, exist_ok=True)
    e = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.path.join(os.path.dirname(base), "home"),
         "XDG_RUNTIME_DIR": runtime, "TMPDIR": "/nonexistent-session-tmpdir", "LANG": "C.UTF-8",
         "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
         "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
         "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid", "PYTHONDONTWRITEBYTECODE": "1",
         "AGENT_FABRIC_TEST_JOBS": "2",
         # Without this every full run these cases make would queue for the host's REAL full-suite lease behind the
         # fleet. The lease cases below turn it back on, each in a lease directory of its own.
         "AGENT_FABRIC_SUITE_LEASE": "0",
         # Likewise the cpu slots: the cases that exercise them turn this back on in a lease directory of their own.
         "AGENT_FABRIC_CPU_LEASE": "0", RUN_TOKEN_VARIABLE: RUN_TOKEN}
    e.update(extra)
    return e


def ours(needle: bytes) -> list[int]:
    """This run's live processes (zombies excluded) whose command line holds `needle`. Another account's environment
    cannot be read, and is not ours."""
    mark = f"{RUN_TOKEN_VARIABLE}={RUN_TOKEN}".encode()
    found = []
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open(f"/proc/{name}/cmdline", "rb") as fh:
                if needle not in fh.read():
                    continue
            with open(f"/proc/{name}/environ", "rb") as fh:
                if mark not in fh.read().split(b"\0"):
                    continue
            with open(f"/proc/{name}/stat", "rb") as fh:
                if fh.read().rsplit(b")", 1)[1].split()[0] == b"Z":
                    continue
        except (OSError, IndexError):
            continue
        found.append(int(name))
    return found


def ended(pid: int) -> bool:
    """`pid` has exited or is a zombie. One read, never an exists() then an open(): the process can be reaped between
    the two (FileNotFoundError, seen under load on 2026-11-04)."""
    try:
        with open(f"/proc/{pid}/stat", "rb") as fh:
            return fh.read().rsplit(b")", 1)[1].split()[0] == b"Z"
    except OSError:
        return True


def signal_all(pids: list[int], sig: int) -> list[int]:
    """Signal each pid; the ones already gone are skipped, and returned as the ones that were. A pid listed a moment ago
    can exit before its signal (platform-smoke fedora, run 44967155833): that is not the case's failure."""
    gone = []
    for pid in pids:
        try:
            os.kill(pid, sig)
        except ProcessLookupError:
            gone.append(pid)
    return gone


def cmdline(pid: int) -> str:
    """`pid`'s command line, or "" for a process already gone (the same race as ended())."""
    try:
        with open(f"/proc/{pid}/cmdline") as fh:
            return fh.read()
    except OSError:
        return ""


def run(base: str, *args: str, **extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, os.path.join(base, "tests", "run.py"), *args], cwd=base, env=env(base, **extra),
                          capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)


def runs_left(base: str) -> list[str]:
    return [n for n in os.listdir(os.path.join(os.path.dirname(base), "runtime")) if n.startswith("af-t.")]


def end_run(p: subprocess.Popen, own_group: bool) -> None:
    """Ends a run whose case cannot go on. A run started as a session leader (`own_group`) is a group of its own and is KILLed
    whole, also when its leader has already exited: the group id stays its own while any member lives, so no pid is probed.
    One that shares this test's group is asked to stop (TERM) while it runs, and ends its own tree and removes its directory."""
    try:
        if own_group:
            os.killpg(p.pid, signal.SIGKILL)
        elif p.returncode is None:
            p.terminate()
    except OSError:
        pass
    # Bounded: an orphan that holds the run's pipe would otherwise hold this call too.
    try:
        p.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        p.kill()
        try:
            p.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            pass


def wait_until(p: subprocess.Popen, ready, what: str, timeout: float = 120.0, own_group: bool = False) -> bool:
    """Polls `ready` until it holds, with the run `p` still alive. A case that signals a run must signal it in the state the
    case describes, so the wait has no ceiling a loaded machine reaches (10 s once passed with no suite started: the signal
    then went to a run that had nothing to show, exit 129 and no output). When the state is not reached, because the run
    ended first or the deadline passed, the run is ended and the one failure says so; the caller skips the rest of the case,
    so no assertion reports a behaviour that was never exercised."""
    deadline = time.monotonic() + timeout
    while not ready():
        if p.poll() is not None:
            why = f"the run exited ({p.returncode}) before {what}"
        elif time.monotonic() > deadline:
            why = f"{what} did not happen within {timeout:g} s"
        else:
            time.sleep(0.1)
            continue
        end_run(p, own_group)
        check(f"precondition: {why}", False)
        return False
    return True


def poll_until(ready, timeout: float) -> bool:
    """What a case observes after its signal (no precondition): True once `ready` holds, False at the deadline."""
    deadline = time.monotonic() + timeout
    while not ready():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.1)
    return True


def suite(body: str) -> str:
    return "import os, sys\n" + body


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="test_run.") as sandbox:
        n = 0

        def fresh(**kw) -> str:
            nonlocal n
            n += 1
            return tree(os.path.join(sandbox, f"t{n}", "repo"), **kw)

        print("the section argument")
        base = fresh(files={"tests/test_a.py": suite("print('RAN-A')\n")})
        for args in (["bogus"], ["all", "extra"], ["--static"]):
            r = run(base, *args)
            check(f"{args}: exit 2, said on stderr, nothing run and no directory made",
                  r.returncode == 2 and "no section" in r.stderr and "(all, static, python, bash, live)" in r.stderr
                  and "RAN-A" not in r.stdout and not runs_left(base), (r.returncode, r.stderr, r.stdout))

        print("the live section: the files that read the operator, selected by syntax")
        import importlib.util
        spec = importlib.util.spec_from_file_location("run_under_test", os.path.join(TESTS, "run.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        reads = mod.reads_the_operator
        for label, src in (("live(p)", "x = live(p)\n"), ("live_json(p)", "import json\nx = live_json(p)\n"),
                           ("live_glob(d, 'x')", "x = live_glob(d, 'x')\n"),
                           ("instance_fixtures.OPERATOR", "import instance_fixtures\nx = instance_fixtures.OPERATOR\n"),
                           ("instance_fixtures.live_json(p)", "import instance_fixtures\ninstance_fixtures.live_json(p)\n"),
                           ("from instance_fixtures import OPERATOR, live", "from instance_fixtures import OPERATOR, live\n"),
                           ("a reader inside a function", "def f():\n    return live_json(1)\n")):
            check(f"selected: {label}", reads(src) is True, src)
        for label, src in (("alive(p)", "alive(p)\n"), ("self.live(p)", "self.live(p)\n"),
                           ("a comment", "# live(p) and instance_fixtures.OPERATOR\nx = 1\n"),
                           ("a string", "x = 'live(p) instance_fixtures.OPERATOR'\n"),
                           ("other names of instance_fixtures", "from instance_fixtures import FIXTURE_ID, tree\n"
                            "import instance_fixtures\ninstance_fixtures.tree()\n")):
            check(f"not selected: {label}", reads(src) is False, src)
        check("selected: source that does not parse, so it runs and goes red", reads("def (:\n") is True)
        real = mod.live_suites(ROOT)
        check("the real tree: operator_data and adr are read in, this file is not",
              "tests/test_operator_data.py" in real and "tests/test_adr.py" in real and "tests/test_run.py" not in real
              and real == sorted(real), real)
        base = fresh(files={"tests/test_plain.py": suite("print('RAN-PLAIN')\n")})
        r = run(base, "live")
        check("an empty selection is a failure, never a pass: exit 1, the broken-selection line, nothing run",
              r.returncode == 1 and "tests/run.py: live: no engine test reads the operator" in r.stdout
              and "the selection is broken" in r.stdout and "RAN-PLAIN" not in r.stdout and "1 suite(s) FAILED" in r.stdout,
              (r.returncode, r.stdout, r.stderr))
        base = fresh(files={"tests/test_reads.py": suite("print('RAN-READS')\nif 0:\n    from instance_fixtures import OPERATOR\n"),
                            "tests/test_plain.py": suite("print('RAN-PLAIN')\n")})
        r = run(base, "live", AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE="1")
        check("with the checks-elsewhere variable set: exit 1, its line, nothing run",
              r.returncode == 1 and "AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE is set" in r.stdout and "skip" in r.stdout
              and "RAN-READS" not in r.stdout and "RAN-PLAIN" not in r.stdout, (r.returncode, r.stdout, r.stderr))
        r = run(base, "live")
        check("a selection runs only the files that read, says how many, and adds no lint or routing check",
              r.returncode == 0 and "tests/run.py: live: 1 test file(s) read the operator's data" in r.stdout
              and "== tests/test_reads.py" in r.stdout and "RAN-READS" in r.stdout and "RAN-PLAIN" not in r.stdout
              and "== corpus lint" not in r.stdout and r.stdout.rstrip().endswith("all suites passed"),
              (r.returncode, r.stdout, r.stderr))
        r = subprocess.run([sys.executable, "-I", "-c", "import sys\nsys.path[:0] = sys.argv[1:]\nimport run\nimport roots\n"
                            "print(run.CHECKS_ELSEWHERE_VARIABLE == roots.ENV_CHECKS_ELSEWHERE, 'live' in run.SECTIONS)",
                            TESTS, os.path.join(ROOT, "tools", "fabric")], capture_output=True, text=True, timeout=60)
        check("run.py's CHECKS_ELSEWHERE_VARIABLE is roots.py's own, and live is a section",
              r.stdout.split() == ["True", "True"], (r.stdout, r.stderr))

        print("the python section: the suites' count, the lint and the routing check")
        base = fresh(files={"tests/test_ok.py": suite("print('fine')\n"),
                            "tests/test_bad.py": suite("print('broken')\nsys.exit(3)\n")})
        r = run(base, "python")
        check("one failing suite among passing: exit 1, FAILED_SUITES=1 from the runner, the run counts it",
              r.returncode == 1 and "FAILED_SUITES=1" in r.stdout and "tests/run.py: 1 suite(s) FAILED" in r.stdout
              and "== tests/test_bad.py" in r.stdout and "== corpus lint" in r.stdout and "== routing check" in r.stdout,
              (r.returncode, r.stdout, r.stderr))
        check("…the last line is the count of failed suites", r.stdout.rstrip().rsplit("\n", 1)[-1] == "tests/run.py: 1 suite(s) FAILED",
              r.stdout[-200:])
        base = fresh(files={"tests/test_ok.py": suite("print('fine')\n")})
        r = run(base, "python")
        check("all passing: exit 0, FAILED_SUITES=0, no failure line, and the run says so last",
              r.returncode == 0 and "FAILED_SUITES=0" in r.stdout and "FAILED" not in r.stdout.replace("FAILED_SUITES", "")
              and r.stdout.rstrip().rsplit("\n", 1)[-1] == "tests/run.py: all suites passed",
              (r.returncode, r.stdout))
        base = fresh(files={"tests/test_ok.py": suite("print('fine')\n")})
        write(os.path.join(base, "tools/fabric/lint.py"), "import sys\nprint('lint finding')\nsys.exit(1)\n")
        r = run(base, "python")
        check("the corpus lint failing counts as a failed suite, though every python suite passed",
              r.returncode == 1 and "tests/run.py: 1 suite(s) FAILED" in r.stdout and "lint finding" in r.stdout, r.stdout)
        base = fresh(files={"tests/test_ok.py": suite("print('fine')\n")})
        os.remove(os.path.join(base, "tools/fabric/routing.py"))
        r = run(base, "python")
        check("a check whose file is missing is a failed suite, never skipped", r.returncode == 1
              and "tests/run.py: 1 suite(s) FAILED" in r.stdout, (r.returncode, r.stdout, r.stderr))

        print("the python runner measures its suites, starts the longest first and runs the lint in its pool")
        four = {f"tests/test_{x}.py": suite(f"print('{x}')\n") for x in "abcd"}

        def headers(r: subprocess.CompletedProcess) -> list[str]:
            return [ln[len("== tests/test_"):-3] for ln in r.stdout.splitlines() if ln.startswith("== tests/test_")]
        # One slot, so the order of the headers is the order of the starts.
        base = fresh(files=four)
        write(os.path.join(base, "tests/suite_durations.json"), '{"test_a": 5, "test_b": 50, "test_c": 20}\n')
        r = run(base, "python", AGENT_FABRIC_TEST_JOBS="1")
        check("a known file: the longest first, and a suite it does not know before all of them",
              headers(r) == ["d", "b", "c", "a"], (headers(r), r.stderr))
        base = fresh(files=four)
        write(os.path.join(base, "tests/suite_durations.json"),
              '{"test_a": {"wall_s": 5, "exit_to_pipe_s": 0, "status": 0}, "test_b": {"wall_s": 50}, "test_c": {"wall_s": 20}}\n')
        r = run(base, "python", AGENT_FABRIC_TEST_JOBS="1")
        check("a run's own durations file, as CI uploads it, orders by its wall seconds",
              headers(r) == ["d", "b", "c", "a"], (headers(r), r.stderr))
        base = fresh(files=four)
        r = run(base, "python", AGENT_FABRIC_TEST_JOBS="1")
        check("no file: the alphabetical order", headers(r) == ["a", "b", "c", "d"], headers(r))
        base = fresh(files=four)
        write(os.path.join(base, "tests/suite_durations.json"), "{not json")
        r = run(base, "python", AGENT_FABRIC_TEST_JOBS="1")
        check("an unreadable file: the alphabetical order, the run unharmed", headers(r) == ["a", "b", "c", "d"] and r.returncode == 0,
              (headers(r), r.returncode))

        print("the python runner's shards: AGENT_FABRIC_TEST_SHARD=<i>/<n>")
        sys.path.insert(0, TESTS)
        import run_python_suites as pool_runner
        real = pool_runner.known_durations()
        real_stems = [os.path.basename(f)[:-3] for f in sorted(os.listdir(TESTS)) if f.startswith("test_") and f.endswith(".py")]
        # The real corpus with some suites unknown to the file, so the round-robin path is in the partition too.
        weights = {stem: real.get(stem) for stem in real_stems}
        for stem in real_stems[:7]:
            weights[stem] = None
        pool_entries = {"corpus lint": 60.0, "routing check": 60.0}
        for count in (1, 2, 3):
            shards = pool_runner.shard_plan(weights, pool_entries, count)
            members = [m for shard in shards for m in shard]
            check(f"n={count}: the shards' union is every suite and entry, each in exactly one (catches: a suite no leg runs)",
                  len(shards) == count and sorted(members) == sorted([*weights, *pool_entries]), (len(members), len(set(members))))
        check("the split is the same on a second computation (the legs of a platform agree without talking)",
              pool_runner.shard_plan(weights, pool_entries, 3) == pool_runner.shard_plan(dict(reversed(list(weights.items()))), pool_entries, 3))
        totals = [sum(shard.values()) for shard in pool_runner.shard_plan(weights, pool_entries, 3)]
        check("the three shards' known seconds are within a tenth of each other (catches: a split that is no balance)",
              max(totals) - min(totals) <= 0.1 * max(totals), totals)
        check("the entries land in different shards when the suites leave room",
              len({name for name, shard in enumerate(pool_runner.shard_plan(weights, pool_entries, 3)) for m in shard if m in pool_entries}) == 2)
        for bad in ("0/3", "4/3", "1/0", "a/3", "1", "1/", "/3", "-1/3", "1/3/3", "١/3"):
            check(f"{bad!r} is not a shard", pool_runner.parse_shard(bad) is None)
        check("'2/3' is shard 2 of 3", pool_runner.parse_shard("2/3") == (2, 3))

        base = fresh(files=four)
        write(os.path.join(base, "tests/suite_durations.json"), '{"test_a": 5, "test_b": 50, "test_c": 20}\n')
        # One slot, so the headers' order is the starts' order; the lint and the routing check are 60 s each by assumption:
        # LPT puts b (50) alone in 1, then c (20) in 2, a (5) in 3, d (unknown) round-robin to 1, the entries to the lightest.
        seen: list[list[str]] = []
        entry_seen: list[list[str]] = []
        for i in (1, 2, 3):
            r = run(base, "python", AGENT_FABRIC_TEST_JOBS="1", AGENT_FABRIC_TEST_SHARD=f"{i}/3")
            seen.append(headers(r))
            entry_seen.append([x for x in ("corpus lint", "routing check") if f"== {x}" in r.stdout])
            check(f"shard {i}/3: exit 0, its own line first, and FAILED_SUITES=0",
                  r.returncode == 0 and r.stdout.startswith(f"shard {i}/3: ") and " seconds by the durations file" in r.stdout.splitlines()[0]
                  and "FAILED_SUITES=0" in r.stdout, (r.returncode, r.stdout[:200], r.stderr))
        check("the shards' suites are the four suites, disjoint (the headers show only that shard's suites)",
              sorted(x for part in seen for x in part) == ["a", "b", "c", "d"], seen)
        check("the corpus lint and the routing check each run in exactly one shard",
              sorted(x for part in entry_seen for x in part) == ["corpus lint", "routing check"], entry_seen)
        r = run(base, "python", AGENT_FABRIC_TEST_JOBS="1", AGENT_FABRIC_TEST_SHARD="1/1")
        check("1/1 is the whole section", sorted(headers(r)) == ["a", "b", "c", "d"] and "== corpus lint" in r.stdout
              and "== routing check" in r.stdout, headers(r))
        r = run(base, "python", AGENT_FABRIC_TEST_JOBS="1")
        check("no variable: every suite, both entries and no shard line",
              sorted(headers(r)) == ["a", "b", "c", "d"] and "== corpus lint" in r.stdout and "== routing check" in r.stdout
              and "shard " not in r.stdout, (headers(r), r.stdout[:200]))
        for bad in ("4/3", "x", "0/1"):
            r = run(base, "python", AGENT_FABRIC_TEST_SHARD=bad)
            check(f"AGENT_FABRIC_TEST_SHARD={bad!r}: the runner's exit 2 is the run's failure, with its stderr line and no suite run",
                  r.returncode == 1 and "AGENT_FABRIC_TEST_SHARD" in r.stderr and "== tests/test_" not in r.stdout, (r.returncode, r.stderr))

        lingering = suite("import subprocess\nsubprocess.Popen(['sleep', '2'])\nprint('left a child')\n")
        base = fresh(files={"tests/test_quick.py": suite("print('q')\n"), "tests/test_linger.py": lingering,
                            "tests/test_bad.py": suite("sys.exit(1)\n")})
        out = os.path.join(sandbox, "durations.json")
        direct = subprocess.run([sys.executable, os.path.join(base, "tests", "run_python_suites.py"), "--entries",
                                 json.dumps([["corpus lint", [sys.executable, "tools/fabric/lint.py"]]])], cwd=base,
                                env=env(base, AGENT_FABRIC_TEST_DURATIONS=out), capture_output=True, text=True, timeout=120,
                                stdin=subprocess.DEVNULL)
        try:
            with open(out, encoding="utf-8") as fh:
                records = json.load(fh)
        except (OSError, ValueError):
            records = {}
        check("the durations file holds one record per suite and entry, with wall, pipe gap and status",
              set(records) == {"test_quick", "test_linger", "test_bad", "corpus lint"}
              and all(set(v) == {"wall_s", "exit_to_pipe_s", "status"} for v in records.values())
              and records.get("test_bad", {}).get("status") == 1 and records.get("test_quick", {}).get("status") == 0,
              (records, direct.stderr))
        gap = records.get("test_linger", {}).get("exit_to_pipe_s")
        check("a child that outlives its suite shows as the gap between the exit and the end of the pipe",
              gap is not None and gap > 0.8 and records["test_quick"]["exit_to_pipe_s"] < gap, records)
        lines = direct.stdout.splitlines()
        slow_at = [i for i, ln in enumerate(lines) if ln.startswith("slowest ")]
        check("the slowest list comes before the count, which is still the last line",
              lines[-1] == "FAILED_SUITES=1" and len(slow_at) == 1 and slow_at[0] < len(lines) - 1, direct.stdout)
        slow_rows = [ln for ln in lines if ln.startswith("  ") and "(pipe " in ln]
        check("…and names the slowest suite first", bool(slow_rows) and "test_linger" in slow_rows[0], slow_rows)

        base = fresh(files={"tests/test_ok.py": suite("print('fine')\n")})
        write(os.path.join(base, "tools/fabric/lint.py"), "import sys\nprint('lint finding')\nsys.exit(1)\n")
        r = run(base, "python")
        check("a failing lint in the pool: exit 1, FAILED_SUITES=1 (counted once), its output once under its header",
              r.returncode == 1 and "FAILED_SUITES=1" in r.stdout and r.stdout.count("lint finding") == 1
              and r.stdout.index("== corpus lint") < r.stdout.index("lint finding") < r.stdout.index("FAILED_SUITES="),
              (r.returncode, r.stdout))

        # A stop ends the lint like a suite: its process is gone and the run exits 128+signal with no count.
        pidfile = os.path.join(sandbox, "lint.pid")
        base = fresh(files={"tests/test_ok.py": suite("import time\ntime.sleep(30)\n")})
        write(os.path.join(base, "tools/fabric/lint.py"),
              "import os, time\nopen(os.environ['LINTPID'], 'w').write(str(os.getpid()))\ntime.sleep(60)\n")
        p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "python"], cwd=base, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, env=env(base, LINTPID=pidfile))
        if wait_until(p, lambda: os.path.exists(pidfile) and open(pidfile).read().isdigit(), "the lint started in the pool"):
            lint_pid = int(open(pidfile).read())
            p.send_signal(signal.SIGTERM)
            try:
                rc = p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                p.kill()
                rc = None
            check("TERM: the run exits 143 and the lint's process is ended", rc == 143 and poll_until(lambda: ended(lint_pid), 10),
                  (rc, lint_pid))

        print("through the forwarders tests/run.sh and tests/static.sh, which CI and every habit call")

        def via(base: str, script: str, *args: str, **extra: str) -> subprocess.CompletedProcess:
            # Copied in untracked, so the tree's count of bash scripts stays what the cases above state.
            shutil.copy(os.path.join(TESTS, script), os.path.join(base, "tests", script))
            return subprocess.run(["bash", os.path.join(base, "tests", script), *args], cwd=base, env=env(base, **extra),
                                  capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)

        base = fresh(files={"tests/test_ok.py": suite("print('RAN', os.environ.get('AGENT_FABRIC_RUNNER'))\n")})
        r = via(base, "run.sh", "python")
        check("run.sh python: the run says so last under run.sh's own name, exit 0, and no suite sees the variable",
              r.returncode == 0 and r.stdout.rstrip().rsplit("\n", 1)[-1] == "tests/run.sh: all suites passed" and "RAN None" in r.stdout,
              (r.returncode, r.stdout[-300:], r.stderr))
        base = fresh(files={"tests/test_bad.py": suite("sys.exit(3)\n")})
        r = via(base, "run.sh", "python")
        check("…a failing suite: exit 1 and `tests/run.sh: 1 suite(s) FAILED` last",
              r.returncode == 1 and r.stdout.rstrip().rsplit("\n", 1)[-1] == "tests/run.sh: 1 suite(s) FAILED", (r.returncode, r.stdout[-300:]))
        r = via(base, "run.sh", "bogus")
        check("…a misspelt section: exit 2 and run.sh says so on stderr, nothing made",
              r.returncode == 2 and r.stderr.startswith("tests/run.sh: no section 'bogus'") and not runs_left(base), (r.returncode, r.stderr))
        r = run(base, "bogus", AGENT_FABRIC_RUNNER="something else")
        check("run.py itself keeps its own name, and a runner name that is not the forwarder's is ignored",
              r.returncode == 2 and r.stderr.startswith("tests/run.py: no section"), r.stderr)
        base = fresh(scripts={"good.sh": "#!/usr/bin/env bash\necho fine\n"})
        r = via(base, "static.sh")
        check("static.sh: the static checks' own output and exit status", r.returncode == 0 and "static: 1 bash script(s)\n" in r.stdout
              and r.stdout.rstrip().rsplit("\n", 1)[-1].startswith(("static: all bash scripts parse", "static: passed, but NOT run here")),
              (r.returncode, r.stdout, r.stderr))

        print("the run's own environment and directory")
        base = fresh(files={"tests/test_env.py": suite(
            "import json\n"
            "keys = ['TMPDIR', 'PYTHONUNBUFFERED', 'GZCOORD_DEFAULT_LOCALE_ONLY', 'GIT_CONFIG_COUNT', 'GIT_CONFIG_KEY_0',\n"
            "        'GIT_CONFIG_VALUE_0', 'GIT_CONFIG_KEY_1', 'GIT_CONFIG_VALUE_1', 'GIT_CONFIG_KEY_2', 'GIT_CONFIG_VALUE_2',\n"
            "        'GIT_CONFIG_KEY_3', 'GIT_CONFIG_VALUE_3', 'AGENT_FABRIC_SUITE_RUN']\n"
            "print('ENV ' + json.dumps({k: os.environ.get(k) for k in keys}))\n"
            "print('TMPDIR-EXISTS ' + str(os.path.isdir(os.environ['TMPDIR'])))\n")})
        r = run(base, "python")
        line = next((ln for ln in r.stdout.splitlines() if ln.startswith("ENV ")), "ENV {}")
        got = json.loads(line[4:])
        runtime = os.path.join(os.path.dirname(base), "runtime")
        check("TMPDIR is a fresh af-t.* directory under XDG_RUNTIME_DIR, not the session's",
              (got.get("TMPDIR") or "").startswith(os.path.join(runtime, "af-t.")), got)
        check("…it existed while the suite ran", "TMPDIR-EXISTS True" in r.stdout, r.stdout)
        check("…and is gone when the run ends", not runs_left(base), os.listdir(runtime))
        check("unbuffered output, the default locale pinned, git signing and automatic housekeeping off in the environment",
              got.get("PYTHONUNBUFFERED") == "1" and got.get("GZCOORD_DEFAULT_LOCALE_ONLY") == "1"
              and got.get("GIT_CONFIG_COUNT") == "4" and (got.get("GIT_CONFIG_KEY_0"), got.get("GIT_CONFIG_VALUE_0")) == ("commit.gpgsign", "false")
              and (got.get("GIT_CONFIG_KEY_1"), got.get("GIT_CONFIG_VALUE_1")) == ("tag.gpgsign", "false")
              and (got.get("GIT_CONFIG_KEY_2"), got.get("GIT_CONFIG_VALUE_2")) == ("gc.auto", "0")
              and (got.get("GIT_CONFIG_KEY_3"), got.get("GIT_CONFIG_VALUE_3")) == ("maintenance.auto", "false"), got)
        # env() starts from nothing of the session's, so the marker seen here is the run's own, not inherited.
        check("the suite marker is set, so resume reads no live routing/profiles.json (j556)",
              got.get("AGENT_FABRIC_SUITE_RUN") == "1", got)
        # j323: a suite that strips AGENT_FABRIC_* and keeps XDG_STATE_HOME (test_arm_cli) must not reach the caller's
        # state root. The hostile values are the account's own; the suite writes where runtime/identity.py state_root()
        # would, from what is left of its environment.
        hostile = os.path.join(sandbox, "account-state")
        sbase = fresh(files={"tests/test_state.py": suite(
            "stripped = {k: v for k, v in os.environ.items() if not k.startswith('AGENT_FABRIC_')}\n"
            "root = os.path.join(stripped['XDG_STATE_HOME'], 'agent-fabric', 'agents', 'x')\n"
            "os.makedirs(os.path.join(root, 'arming-cache'))\n"
            "open(os.path.join(root, 'arming-cache', 'gzapp.json'), 'w').close()\n"
            "print('STATE ' + stripped['XDG_STATE_HOME'] + ' ' + os.environ['AGENT_FABRIC_STATE_DIR'] + ' ' + os.environ['TMPDIR'])\n")})
        r = run(sbase, "python", XDG_STATE_HOME=hostile, AGENT_FABRIC_STATE_DIR=hostile)
        line = next((ln for ln in r.stdout.splitlines() if ln.startswith("STATE ")), "STATE")
        _, xdg_home, state_dir, tmpdir = (line.split(" ") + ["", "", ""])[:4]
        check("the suite's state root is the run's own, under its scratch, however the caller's is set, and one root whichever variable names it",
              r.returncode == 0 and state_dir == os.path.join(xdg_home, "agent-fabric") and os.path.dirname(xdg_home) == tmpdir and xdg_home != hostile,
              (r.returncode, line, r.stdout[-300:]))
        check("…what it wrote there is not the caller's, is not named as scratch left behind, and is gone with the run",
              not os.path.exists(hostile) and "scratch left behind" not in r.stdout and not runs_left(sbase),
              (os.path.exists(hostile), r.stdout[-300:]))
        r = subprocess.run([sys.executable, os.path.join(base, "tests", "run.py"), "python"], cwd=base, capture_output=True, text=True,
                           env=env(base, XDG_RUNTIME_DIR="/nonexistent-runtime"), timeout=120)
        line = next((ln for ln in r.stdout.splitlines() if ln.startswith("ENV ")), "ENV {}")
        check("no usable XDG_RUNTIME_DIR: /tmp is the fallback", (json.loads(line[4:]).get("TMPDIR") or "").startswith("/tmp/af-t."), line)

        print("a suite that leaves something behind is a failure, named")
        base = fresh(files={
            "tests/test_leaves.py": suite("for name in ('a b', 'star*.py', 'plain'):\n"
                                          "    open(os.path.join(os.environ['TMPDIR'], name), 'w').close()\n"),
            "tests/test_tidy.py": suite("import tempfile\n"
                                        "with tempfile.TemporaryDirectory() as d:\n    open(os.path.join(d, 'x'), 'w').close()\n")})
        r = run(base, "python")
        check("the report names each entry whole, indented, and the run fails",
              r.returncode == 1 and "== scratch left behind under " in r.stdout
              and "\n   a b\n" in r.stdout and "\n   star*.py\n" in r.stdout and "\n   plain\n" in r.stdout
              and "tests/run.py: 1 suite(s) FAILED" in r.stdout, (r.returncode, r.stdout))
        check("…the leaked directory is removed anyway", not runs_left(base), os.listdir(runtime))
        base = fresh(files={"tests/test_tidy.py": suite("import tempfile\n"
                                                        "with tempfile.TemporaryDirectory() as d:\n    open(os.path.join(d, 'x'), 'w').close()\n")})
        r = run(base, "python")
        check("positive control: a suite that cleans up after itself is no leak", r.returncode == 0 and "scratch left behind" not in r.stdout,
              (r.returncode, r.stdout))

        print("the static section")
        base = fresh(scripts={"good.sh": "#!/usr/bin/env bash\necho fine\n", "tool": "#!/bin/bash\necho fine\n"})
        r = run(base, "static")
        check("clean scripts: exit 0, the header and the count of bash scripts", r.returncode == 0
              and "== static (bash -n, shellcheck, ruff)" in r.stdout and "static: 2 bash script(s)" in r.stdout, (r.returncode, r.stdout, r.stderr))
        base = fresh(scripts={"bad.sh": "#!/usr/bin/env bash\nif then fi (\n"})
        r = run(base, "static")
        check("a script that does not parse: ✗ bash -n <file>, static: FAILED, exit 1",
              r.returncode == 1 and "✗ bash -n bad.sh" in r.stdout and "static: FAILED" in r.stdout
              and "tests/run.py: 1 suite(s) FAILED" in r.stdout, (r.returncode, r.stdout, r.stderr))
        base = fresh(scripts={"dash.sh": "#!/bin/sh\necho x\n"})
        r = run(base, "static")
        check("a #!/bin/sh script is refused, named", r.returncode == 1 and "dash.sh" in r.stdout
              and "the repository's scripts are bash" in r.stdout, r.stdout)
        base = fresh(files={"broken.py": "def f(:\n"})
        r = run(base, "static")
        check("a Python file that does not compile is named", r.returncode == 1 and "✗ py_compile broken.py" in r.stdout, r.stdout)
        check("…and compiling it wrote no bytecode into the tree",
              not os.path.isdir(os.path.join(base, "__pycache__")), os.listdir(base))
        base = fresh(files={"runtime/provisioning/x.sh": "#!/usr/bin/env bash\nssh-keyscan github.com\n"})
        r = run(base, "static")
        check("ssh-keyscan in provisioning is refused", r.returncode == 1 and "ssh-keyscan in provisioning" in r.stdout, r.stdout)
        base = fresh(files={"runtime/provisioning/y.sh": "#!/usr/bin/env bash\n# never ssh-keyscan\n"})
        r = run(base, "static")
        check("positive control: a comment that names it is no finding", r.returncode == 0, r.stdout)
        base = fresh(files={"m.mjs": "const u = new URL('./a', import.meta.url);\nconst p = u.pathname;\n"})
        r = run(base, "static")
        check("a module URL reaching the filesystem as .pathname is refused",
              r.returncode == 1 and "m.mjs:2:" in r.stdout and "fileURLToPath" in r.stdout, r.stdout)
        fake = os.path.join(sandbox, "fakebin")
        write(os.path.join(fake, "shellcheck"), "#!/usr/bin/env bash\necho 'fake shellcheck finding'\nexit 1\n", 0o755)
        base = fresh(scripts={"good.sh": "#!/usr/bin/env bash\necho fine\n"})
        r = subprocess.run([sys.executable, os.path.join(base, "tests", "run.py"), "static"], cwd=base, capture_output=True, text=True,
                           env=env(base, PATH=f"{fake}:{os.environ.get('PATH', '')}"), timeout=120)
        check("shellcheck's findings fail the run", r.returncode == 1 and "fake shellcheck finding" in r.stdout, (r.returncode, r.stdout))
        minbin = os.path.join(sandbox, "minbin")
        os.makedirs(minbin)
        for tool_name in ("bash", "git"):
            os.symlink(shutil.which(tool_name) or f"/usr/bin/{tool_name}", os.path.join(minbin, tool_name))
        r = subprocess.run([sys.executable, os.path.join(base, "tests", "static.py")], cwd=base, capture_output=True, text=True,
                           env=env(base, PATH=minbin), timeout=120)
        check("a missing tool is said, and the last line names what did not run on this host",
              r.returncode == 0 and "shellcheck not installed" in r.stdout
              and r.stdout.rstrip().rsplit("\n", 1)[-1] == "static: passed, but NOT run here: shellcheck ruff (CI runs it)", (r.returncode, r.stdout))

        print("the bash section: the table, each suite's own environment, a command that cannot start")
        base = fresh(files={"tests/placeholder": ""})
        script = (
            "import sys\nsys.path.insert(0, 'tests')\nimport run\n"
            "run.BASH_SUITES[:] = [('first', {}, ['true']), ('second', {'PROBE': '7'}, ['sh', '-c', 'test \"$PROBE\" = 7 && echo SAW-PROBE']),\n"
            "                      ('third', {}, ['false']), ('fourth', {}, ['/nonexistent/command'])]\n"
            "sys.exit(run.main(['bash']))\n")
        r = subprocess.run([sys.executable, "-c", script], cwd=base, env=env(base), capture_output=True, text=True, timeout=60)
        check("the suites run in order under their labels, each with its own extra environment",
              r.stdout.index("== first") < r.stdout.index("== second") < r.stdout.index("== third") and "SAW-PROBE" in r.stdout, r.stdout)
        check("a failing and an unstartable command are both counted, the unstartable one named on stderr",
              r.returncode == 1 and "tests/run.py: 2 suite(s) FAILED" in r.stdout and "/nonexistent/command could not be started" in r.stderr,
              (r.returncode, r.stdout, r.stderr))

        print("the authority guards past move-plan step D: an unreadable operator is NOT ENFORCED only where the gate is elsewhere")
        # The guards say why they refused by status: 4 an unreadable operator (common.OPERATOR_UNREADABLE), 2 any other
        # refusal, 1 a verdict. Stand-ins exit each; the guards' own tests pin which refusal gets which.
        r = subprocess.run([sys.executable, "-I", "-c", "import sys\nsys.path[:0] = sys.argv[1:]\nimport run\nfrom guards import common\n"
                            "print(run.OPERATOR_UNREADABLE, common.OPERATOR_UNREADABLE)", TESTS, os.path.join(ROOT, "tools", "fabric")],
                           capture_output=True, text=True, timeout=60)
        check("run.py's OPERATOR_UNREADABLE is the guards' own, 4", r.stdout.split() == ["4", "4"], (r.stdout, r.stderr))
        base = fresh(files={"tests/placeholder": ""})
        gated = {"AGENT_FABRIC_AUTHORITY_GATED_ELSEWHERE": "1"}

        def authority_run(entries: str, **extra: str) -> subprocess.CompletedProcess:
            script = ("import sys\nsys.path.insert(0, 'tests')\nimport run\nA, B = run.AUTHORITY_GUARDS\n"
                      f"run.BASH_SUITES[:] = {entries}\nsys.exit(run.main(['bash']))\n")
            return subprocess.run([sys.executable, "-c", script], cwd=base, env=env(base, **extra), capture_output=True,
                                  text=True, timeout=120)

        both_unreadable = "[(A, run.AUTHORITY_BASE, ['sh', '-c', 'exit 4']), (B, run.AUTHORITY_BASE, ['sh', '-c', 'exit 4'])]"
        r = authority_run(both_unreadable, **gated)
        check("gated elsewhere, each guard's exit 4 is one NOT ENFORCED line naming the status, and the run passes",
              r.returncode == 0 and r.stdout.count("NOT ENFORCED") == 2 and "the operator is unreadable (exit 4" in r.stdout
              and "tests/run.py: all suites passed" in r.stdout, (r.returncode, r.stdout, r.stderr))
        r = authority_run(both_unreadable)
        check("without the variable the same exit 4 fails the run: a local run stays loud",
              r.returncode == 1 and "tests/run.py: 2 suite(s) FAILED" in r.stdout and "NOT ENFORCED" not in r.stdout,
              (r.returncode, r.stdout, r.stderr))
        r = authority_run("[(A, run.AUTHORITY_BASE, ['sh', '-c', 'exit 2']), (B, run.AUTHORITY_BASE, ['sh', '-c', 'exit 2'])]", **gated)
        check("gated elsewhere, a guard's exit 2 (any other refusal, a diff that failed) counts",
              r.returncode == 1 and "tests/run.py: 2 suite(s) FAILED" in r.stdout and "NOT ENFORCED" not in r.stdout,
              (r.returncode, r.stdout, r.stderr))
        r = authority_run("[(A, run.AUTHORITY_BASE, ['sh', '-c', 'exit 1']), ('another guard', run.AUTHORITY_BASE, ['sh', '-c', 'exit 4'])]",
                          **gated)
        check("gated elsewhere: a guard's verdict (exit 1) and another entry's exit 4 still count",
              r.returncode == 1 and "tests/run.py: 2 suite(s) FAILED" in r.stdout and "NOT ENFORCED" not in r.stdout,
              (r.returncode, r.stdout, r.stderr))
        # j1432: the signing checker reads the same operator and is judged in the same CI step. Its exit 4 is "no
        # operator named and none in the engine" (tests/test_signing_rule5.py pins which refusal gets 4); its exit 1,
        # a named operator without signing.json included, is CI's gate refusing and always counts.
        r = subprocess.run([sys.executable, "-I", "-c", "import sys\nsys.path[:0] = sys.argv[1:]\nimport run\n"
                            "print([c[-1] for l, _, c in run.BASH_SUITES if l == run.SIGNING_CHECK])", TESTS],
                           capture_output=True, text=True, timeout=60)
        check("the label run.py spares is the table's ban_unsigned_commits.py entry",
              r.stdout.strip() == "['tools/fabric/guards/ban_unsigned_commits.py']", (r.stdout, r.stderr))
        signing = "[(run.SIGNING_CHECK, {}, ['sh', '-c', 'exit 4'])]"
        r = authority_run(signing, **gated)
        check("gated elsewhere, the signing checker's exit 4 is one NOT ENFORCED line, and the run passes",
              r.returncode == 0 and r.stdout.count("NOT ENFORCED") == 1 and "the operator is unreadable (exit 4" in r.stdout
              and "tests/run.py: all suites passed" in r.stdout, (r.returncode, r.stdout, r.stderr))
        r = authority_run(signing)
        check("without the variable the signing checker's exit 4 fails the run",
              r.returncode == 1 and "tests/run.py: 1 suite(s) FAILED" in r.stdout and "NOT ENFORCED" not in r.stdout,
              (r.returncode, r.stdout, r.stderr))
        r = authority_run("[(run.SIGNING_CHECK, {}, ['sh', '-c', 'exit 1']), (run.SIGNING_CHECK, {}, ['sh', '-c', 'exit 2'])]", **gated)
        check("gated elsewhere, the signing checker's exit 1 (a refusal, a named operator without its policy) and 2 count",
              r.returncode == 1 and "tests/run.py: 2 suite(s) FAILED" in r.stdout and "NOT ENFORCED" not in r.stdout,
              (r.returncode, r.stdout, r.stderr))

        print("a case whose run never reaches the state it signals in reports that, once, and ends the run")
        # wait_until reports through check(), which would fail this file: its calls are captured here, and judged below.
        global capture
        seen: list = []
        capture = seen
        try:
            gone_at = subprocess.Popen([sys.executable, "-c", "pass"], stdin=subprocess.DEVNULL)
            began = time.monotonic()
            r_exit = wait_until(gone_at, lambda: False, "its suites started", timeout=60.0)
            took_exit = time.monotonic() - began
            seen_exit, seen[:] = list(seen), []
            results = []
            childpid = os.path.join(sandbox, "hung-child.pid")
            for new_session in (False, True):
                # A shell holding a child of its own: ended with its group when it leads one, so the child goes with it.
                hung = subprocess.Popen(["sh", "-c", f"sleep 60 & echo $! > {childpid}; wait"], stdin=subprocess.DEVNULL,
                                        start_new_session=new_session)
                poll_until(lambda: os.path.exists(childpid) and open(childpid).read().strip() != "", 30.0)
                child = int(open(childpid).read())
                results.append((wait_until(hung, lambda: False, "its suites started", timeout=1.0, own_group=new_session), list(seen), hung.poll()))
                seen[:] = []
                # Not "alive": a killed child stays a zombie until its parent is reaped.
                dead = poll_until(lambda: ended(child), 10.0)
                results[-1] += (dead if new_session else True,)
                if not new_session:
                    signal_all([child], signal.SIGKILL)     # the shell was only asked to stop; its child holds this file's stdout
                os.unlink(childpid)
            alive = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdin=subprocess.DEVNULL)
            ok_state = wait_until(alive, lambda: True, "its suites started")
            seen_ok, seen[:] = list(seen), []
            left_running = alive.poll() is None
            alive.kill()
            alive.wait()
        finally:
            capture = None
        # Kills: dropping the p.poll() test (the run that has already exited would be waited on for the whole 60 s, then
        # reported as a deadline) and reporting through the behaviour's own label.
        check("a run that exited before the state: reported at once as an exit, once, not after the deadline",
              r_exit is False and took_exit < 30 and len(seen_exit) == 1
              and seen_exit[0][0].startswith("precondition: the run exited (0) before its suites started") and seen_exit[0][1] is False,
              (r_exit, round(took_exit, 1), seen_exit))
        # Kills: dropping end_run() (the run would be left running), the group KILL for a run that leads its own session (its
        # child would outlive it) and the deadline test.
        check("a run that never reaches the state: reported once as a deadline, and ended (own session or not)",
              all(r is False and len(sn) == 1 and sn[0][0] == "precondition: its suites started did not happen within 1 s"
                  and rc is not None and child_gone for r, sn, rc, child_gone in results), results)
        # Positive control: the same helper, with the state reached, says nothing and leaves the run alone.
        check("a state that is reached: True, nothing reported, the run left running", ok_state is True and seen_ok == [] and left_running, (ok_state, seen_ok, left_running))

        print("a run that is signalled ends, and its directory goes with it")
        write(os.path.join(sandbox, "slowbin", "shellcheck"), "#!/usr/bin/env bash\nsleep 60 &\necho $! > \"$GRANDCHILD\"\nsleep 60\n", 0o755)
        for sig, name in ((signal.SIGTERM, "TERM"), (signal.SIGINT, "INT"), (signal.SIGHUP, "HUP")):
            base = fresh(scripts={"good.sh": "#!/usr/bin/env bash\necho fine\n"})
            grandchild = os.path.join(sandbox, f"gc-{name}")
            p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "static"], cwd=base, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL,
                                 env=env(base, PATH=f"{sandbox}/slowbin:{os.environ.get('PATH', '')}", GRANDCHILD=grandchild))
            if not wait_until(p, lambda: os.path.exists(grandchild) and runs_left(base), f"{name}: the run made its directory and the suite its grandchild"):
                continue
            made = bool(runs_left(base))
            gc = int(open(grandchild).read()) if os.path.exists(grandchild) else 0
            p.send_signal(sig)
            try:
                rc = p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.kill()
                rc = None
            time.sleep(0.3)
            want = 128 + int(sig)
            check(f"{name}: the run made its directory, then exits {want} within the bound", made and rc == want, (made, rc))
            check(f"{name}: the directory is gone and the suite's grandchild is ended", not runs_left(base)
                  and (gc == 0 or ended(gc)),
                  (runs_left(base), gc))
        # More suites than slots: the runner starts the next one the moment a slot frees, and a stop frees them all. The
        # runner prints a suite's output when the suite ends, so a stop that kills it instead of asking loses what the
        # running suites said (round 2 of #265).
        suites = {f"tests/test_q{i}.py": suite("print('MARK%d' % " + str(i) + ", flush=True)\n"
                                              "open(os.path.join(os.environ['STARTED'], 'q%d' % " + str(i) + "), 'w').close()\n"
                                              "import time; time.sleep(30)\n") for i in range(8)}
        for sig, name in ((signal.SIGTERM, "TERM"), (signal.SIGINT, "INT"), (signal.SIGHUP, "HUP")):
            base = fresh(files=suites)
            started = os.path.join(sandbox, f"started-{name}")
            os.makedirs(started)
            p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "python"], cwd=base, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, env=env(base, STARTED=started))
            if not wait_until(p, lambda: len(os.listdir(started)) >= 2, "the python section's first two suites started"):
                continue
            time.sleep(0.5)       # the suites' MARK lines are written; the runner holds them until the suites end
            before = sorted(os.listdir(started))
            p.send_signal(sig)
            try:
                out, _ = p.communicate(timeout=30)
                rc = p.returncode
            except subprocess.TimeoutExpired:
                p.kill()
                out, rc = p.communicate()[0], None
            time.sleep(0.5)
            after = sorted(os.listdir(started))
            shown = sorted(set(re.findall(r"MARK\d", out)))
            check(f"{name} during the python section: no queued suite starts, the exit is {128 + int(sig)}",
                  len(before) == 2 and after == before and rc == 128 + int(sig), (before, after, rc))
            check(f"{name} during the python section: what the two running suites had printed still reaches stdout, and no count of failures",
                  len(shown) == 2 and "FAILED_SUITES" not in out, (shown, out[-300:]))
        # The cases above signal run.py's pid alone, and their suites die on the first TERM: so they cannot tell a runner that
        # takes only TERM from one that takes INT and HUP, nor one that never KILLs a suite that ignores TERM (round 3 of
        # #265, F2). Here the whole process group is signalled, as a terminal's ^C or a closing terminal does; and a suite
        # that ignores TERM must be ended after the grace, its line kept.
        sys.path.insert(0, TESTS)
        import run_python_suites
        for sig, name in ((signal.SIGINT, "INT"), (signal.SIGHUP, "HUP")):
            base = fresh(files=suites)
            started = os.path.join(sandbox, f"started-group-{name}")
            os.makedirs(started)
            p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "python"], cwd=base, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, start_new_session=True,
                                 env=env(base, STARTED=started))
            if not wait_until(p, lambda: len(os.listdir(started)) >= 2, "the python section's first two suites started", own_group=True):
                continue
            time.sleep(0.5)
            began = time.monotonic()
            os.killpg(p.pid, sig)
            try:
                out, err = p.communicate(timeout=30)
                rc = p.returncode
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                (out, err), rc = p.communicate(), None
            # The seconds to the exit are in the detail because one red had the right exit and an empty stdout (j863): past
            # run.py's KILL_WAIT_S they say run.py KILLed the runner, which its stderr line then names.
            took = round(time.monotonic() - began, 1)
            shown = sorted(set(re.findall(r"MARK\d", out)))
            check(f"a group {name} during the python section: the exit is {128 + int(sig)} and both running suites' lines reach stdout",
                  rc == 128 + int(sig) and len(shown) == 2, (rc, took, shown, out[-300:], err[-600:]))
        # signal_all: a listed pid that exited and was reaped before its signal is skipped; a live one is still signalled.
        gone_child = subprocess.Popen([sys.executable, "-c", "pass"])
        gone_child.wait()
        live_child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            skipped = signal_all([gone_child.pid, live_child.pid], signal.SIGKILL)
            live_child.wait(timeout=10)
            check("a listed pid already gone is skipped and the live one after it is still signalled (control: it died of KILL)",
                  skipped == [gone_child.pid] and live_child.returncode == -signal.SIGKILL, (skipped, live_child.returncode))
        finally:
            live_child.kill()
            live_child.wait()
        # A group INT also reaches run.py, which asks the runner to stop by TERM: that alone ends the run and hides a runner
        # that takes no INT of its own. So INT goes to the runner and its suites only, as a terminal would send it to a
        # foreground group run.py is not in.
        base = fresh(files=suites)
        started = os.path.join(sandbox, "started-runner-INT")
        os.makedirs(started)
        p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "python"], cwd=base, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, env=env(base, STARTED=started))
        if wait_until(p, lambda: len(os.listdir(started)) >= 2, "the python section's first two suites started"):
            time.sleep(0.5)

            def children(pid: int) -> list[int]:
                r = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True)
                return [int(x) for x in r.stdout.split()]
            runner = next((c for c in children(p.pid) if "run_python_suites" in cmdline(c)), 0)
            signal_all([runner, *children(runner)] if runner else [], signal.SIGINT)
            try:
                out, _ = p.communicate(timeout=40)
            except subprocess.TimeoutExpired:
                # Not killpg: run.py shares this test's group. The runner and its suites are ended by pid.
                for pid in [runner, *children(runner)] if runner else []:
                    with contextlib.suppress(OSError):
                        os.kill(pid, signal.SIGKILL)
                p.kill()
                out = p.communicate()[0]
            shown = sorted(set(re.findall(r"MARK\d", out)))
            check("INT to the runner and its suites alone: no queued suite starts and both running suites' lines reach stdout",
                  runner != 0 and len(shown) == 2 and len(os.listdir(started)) == 2, (runner, shown, sorted(os.listdir(started)), out[-300:]))
        deaf = {"tests/test_deaf.py": suite("import signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                                            "print('MARK-DEAF', flush=True)\nopen(os.environ['STARTED'], 'w').close()\ntime.sleep(60)\n")}
        base = fresh(files=deaf)
        started = os.path.join(sandbox, "started-deaf")
        p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "python"], cwd=base, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, env=env(base, STARTED=started))
        if wait_until(p, lambda: os.path.exists(started), "the suite that ignores TERM started"):
            time.sleep(0.3)
            began = time.monotonic()
            p.send_signal(signal.SIGTERM)
            try:
                out, err = p.communicate(timeout=30)
                rc = p.returncode
            except subprocess.TimeoutExpired:
                p.kill()
                (out, err), rc = p.communicate(), None
            took = time.monotonic() - began
            # The kept line is the proof that the runner KILLed the suite itself after its grace: a runner that does not is still
            # waiting on the suite when run.py stops waiting for it, and run.py's KILL loses everything it had buffered. A
            # stopwatch adds nothing to that and fails under load (7.4 s against a 7 s bound once in twenty runs).
            check(f"a suite that ignores TERM: the runner ends it after its {run_python_suites.STOP_GRACE_S:g} s grace, exit 143, its line kept",
                  rc == 143 and "MARK-DEAF" in out, (rc, round(took, 1), out[-300:], err[-600:]))
            time.sleep(0.3)
            check("…and no process of that suite is left", not runs_left(base)
                  and subprocess.run(["pgrep", "-f", os.path.join(base, "tests", "test_deaf.py")], capture_output=True).returncode == 1)
        # A group INT reaches the runner, and run.py's TERM follows at once: one red had the TERM handler run nested inside
        # the INT handler's stopping.set(), which holds the Event's lock, and the runner hung until run.py KILLed it (j863).
        # The race is microseconds wide, so the nesting is forced here: set() raises TERM while it holds the lock.
        nest = os.path.join(sandbox, "nest.py")
        write(nest, (
            "import signal, sys, threading\n"
            "sys.dont_write_bytecode = True\n"
            f"sys.path.insert(0, {TESTS!r})\n"
            "import run_python_suites as r\n"
            "nested = []\n"
            "class Nesting(threading.Event):\n"
            "    def set(self):\n"
            "        with self._cond:\n"
            "            if not nested:\n"
            "                nested.append(1)\n"
            "                signal.raise_signal(signal.SIGTERM)\n"
            "            self._flag = True\n"
            "            self._cond.notify_all()\n"
            "r.stopping = Nesting()\n"
            "terms = []\n"
            "r.end_trees = lambda procs, sig: terms.append(sig)\n"
            "timers = []\n"
            "Timer = threading.Timer\n"
            "r.threading.Timer = lambda *a, **k: timers.append(1) or Timer(3600, lambda: None)\n"
            "for s in (signal.SIGINT, signal.SIGTERM):\n"
            "    signal.signal(s, r.on_stop)\n"
            "r.on_stop(signal.SIGINT, None)\n"
            "print(len(nested), r.stop_signal, r.stopping.is_set(), terms.count(signal.SIGTERM), len(timers), flush=True)\n"
            "import os; os._exit(0)\n"))
        try:
            # subprocess.run's timeout KILLs: a hung handler ignores TERM, which is the defect.
            r = subprocess.run([sys.executable, nest], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
            got = (r.returncode, r.stdout.split(), r.stderr[-300:])
        except subprocess.TimeoutExpired:
            got = ("hung", [], "")
        check("TERM nested inside the INT handler's stopping.set(): the handler returns, the stop is INT's, the suites get TERM "
              "once and one killer is started (control: the nested TERM was raised)",
              got[0] == 0 and got[1] == ["1", str(int(signal.SIGINT)), "True", "1", "1"], got)
        base = fresh(scripts={"good.sh": "#!/usr/bin/env bash\necho fine\n"})
        grandchild = os.path.join(sandbox, "gc-KILL")
        p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "static"], cwd=base, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True,
                             env=env(base, PATH=f"{sandbox}/slowbin:{os.environ.get('PATH', '')}", GRANDCHILD=grandchild))
        if wait_until(p, lambda: os.path.exists(grandchild) and runs_left(base), "KILL: the run made its directory and the suite its grandchild", own_group=True):
            made = bool(runs_left(base))
            os.killpg(p.pid, signal.SIGKILL)       # a group KILL: no cleanup runs, the suite's processes die with it
            p.wait(timeout=20)
            gone = poll_until(lambda: not runs_left(base), 30.0)
            check("KILL to the run's group: the watcher removes the directory", made and gone, (made, runs_left(base)))

        print("a signal to the run's pid alone, while a suite keeps starting children")
        base = fresh()
        probe = os.path.join(sandbox, "probe.py")
        write(probe, (
            "import os, signal, subprocess, sys, threading, time\n"
            "sys.dont_write_bytecode = True\n"
            f"sys.path.insert(0, {TESTS!r})\n"
            "import run\n"
            "def stop(n, f):\n    raise run.Signalled(n)\n"
            "for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):\n    signal.signal(s, stop)\n"
            "mode = sys.argv[1]\n"
            "body = {'spawner': 'for i in 1 2 3 4; do sleep 37.123; done',\n"
            "        'deaf': 'trap \"\" TERM; sleep 37.456; true'}[mode]\n"
            "def hit(delay, sig):\n    threading.Timer(delay, os.kill, (os.getpid(), sig)).start()\n"
            "hit(1.0, signal.SIGTERM)\n"
            "if mode == 'deaf':\n    hit(2.0, signal.SIGINT)      # a second signal while cleanup waits out the grace\n"
            "try:\n    run.invoke(None, ['bash', '-c', body], dict(os.environ), '/')\nexcept run.Signalled:\n    print('SIGNALLED')\n"))
        for mode, needle in (("spawner", b"sleep\x0037.123"), ("deaf", b"sleep\x0037.456")):
            # Output goes to a file, not a pipe: an orphan that survives holds a pipe open and run() would wait it out.
            outfile = os.path.join(sandbox, f"probe-{mode}.out")
            with open(outfile, "w") as out:
                rc = subprocess.run([sys.executable, probe, mode], env=env(base), stdout=out, stderr=out, timeout=60).returncode
            r = subprocess.CompletedProcess([], rc, open(outfile).read(), "")
            time.sleep(0.5)
            survivors = ours(needle)
            for pid in survivors:
                with contextlib.suppress(OSError):
                    os.kill(pid, signal.SIGKILL)
            check(f"{mode}: the signal is raised through invoke and no process of the suite outlives it",
                  "SIGNALLED" in r.stdout and not survivors, (r.stdout, r.stderr, survivors))

        print("the python runner's budget per suite and its bound by memory")
        gcfile = os.path.join(sandbox, "gc-budget")
        base = fresh(files={"tests/test_hang.py": suite("import subprocess\n"
                                                        "g = subprocess.Popen(['sleep', '60'])\n"
                                                        f"open({gcfile!r}, 'w').write(str(g.pid))\n"
                                                        "print('STARTED')\nsys.stdout.flush()\nimport time\ntime.sleep(60)\n"),
                            "tests/test_ok.py": suite("print('fine')\n")})
        t0 = time.monotonic()
        r = run(base, "python", AGENT_FABRIC_TEST_SUITE_TIMEOUT_S="2")
        gc = int(open(gcfile).read()) if os.path.exists(gcfile) else 0
        time.sleep(0.3)
        check("a suite past its budget is ended within about that time and counted: FAILED_SUITES=1, exit 1, what it printed kept",
              r.returncode == 1 and time.monotonic() - t0 < 30 and "FAILED_SUITES=1" in r.stdout and "STARTED" in r.stdout
              and "still running after its 2 s budget" in r.stdout, (r.returncode, time.monotonic() - t0, r.stdout, r.stderr))
        check("…the suite's own child is ended with it", gc != 0 and ended(gc), gc)
        check("…the other suite still ran and passed", "fine" in r.stdout)
        # A descendant that left the suite's tree (double fork, reparented to init) and still holds its stdout pipe.
        base = fresh(files={"tests/test_daemon.py": suite(
            "import subprocess\n"
            "subprocess.Popen(['sh', '-c', '(sleep 29.789 &) ; exit 0'], stdout=sys.stdout)\n"
            "import time\ntime.sleep(60)\n")})
        t0 = time.monotonic()
        r = run(base, "python", AGENT_FABRIC_TEST_SUITE_TIMEOUT_S="1")
        for pid in ours(b"sleep\x0029.789"):
            with contextlib.suppress(OSError):
                os.kill(pid, signal.SIGKILL)
        check("a process that escaped the suite's tree and holds its pipe cannot hang the runner past its budget",
              r.returncode == 1 and time.monotonic() - t0 < 40 and "FAILED_SUITES=1" in r.stdout and "rest of its output is lost" in r.stdout and "== tests/test_daemon.py" in r.stdout,
              (r.returncode, time.monotonic() - t0, r.stdout, r.stderr))
        for bad in ("0", "-5", "soon", "nan", "inf"):
            r = run(base, "python", AGENT_FABRIC_TEST_SUITE_TIMEOUT_S=bad)
            check(f"a budget of {bad!r} is refused: exit 1 from the run, the runner's exit 2 said, no suite started",
                  "AGENT_FABRIC_TEST_SUITE_TIMEOUT_S" in r.stderr and "STARTED" not in r.stdout and r.returncode == 1, (r.returncode, r.stderr))
        sys.path.insert(0, TESTS)
        sys.dont_write_bytecode = True
        import run_python_suites as rps
        meminfo = os.path.join(sandbox, "meminfo")
        write(meminfo, f"MemTotal:  99999999 kB\nMemAvailable:  {5 * rps.SUITE_MEM_MIB * 1024 + 7} kB\n")
        check("memory_bound: MemAvailable over the assumed peak per suite, rounded down", rps.memory_bound(meminfo) == 5, rps.memory_bound(meminfo))
        write(meminfo, "MemAvailable:  1 kB\n")
        check("…never below one job", rps.memory_bound(meminfo) == 1)
        check("…memory the kernel does not state bounds nothing (None, not a guess)",
              rps.memory_bound(os.path.join(sandbox, "absent")) is None and rps.memory_bound(os.path.join(sandbox, "meminfo-less")) is None)
        write(meminfo, "MemTotal: 1 kB\n")
        check("…a file with no MemAvailable line likewise", rps.memory_bound(meminfo) is None)
        base = fresh(files={"tests/test_ok.py": suite("print('fine')\n")})
        r = run(base, "python", AGENT_FABRIC_TEST_JOBS="1000000")
        # MemAvailable moves between the test's read and the runner's, so the exact count is not asserted (it is, against a
        # fixed file, by the cases above): the line must say the request was lowered to a positive number below it.
        said = re.search(r"1000000 jobs would not fit the memory available .*: running (\d+)", r.stderr)
        check("a job count beyond what the memory allows is lowered, said on stderr, and the run goes on",
              r.returncode == 0 and (rps.memory_bound() is None or (said is not None and 1 <= int(said.group(1)) < 1000000)),
              (r.returncode, r.stderr))

        print("the helpers")
        import run as runner
        check("invoke: a command that cannot start is 127, said", runner.invoke(None, ["/nonexistent/x"], dict(os.environ), "/") == 127)
        d = os.path.join(sandbox, "leak")
        os.makedirs(d)
        before = runner.leak_snapshot(d)
        check("leak_report: nothing added is silent and false", runner.leak_report(d, before) is False)
        open(os.path.join(d, "added"), "w").close()
        with contextlib.redirect_stdout(io.StringIO()) as shown:     # the report is for a person; here it is the thing checked
            reported = runner.leak_report(d, before)
        check("leak_report: an added entry is true, and named", reported is True and "   added" in shown.getvalue(), shown.getvalue())
        # What the bash cases held before #267 retired leak-check.sh: an entry already there is never named, a name with a
        # space or a glob character is one whole line, and the count is exact.
        d2 = os.path.join(sandbox, "leak2")
        os.makedirs(os.path.join(d2, "existing"))
        before2 = runner.leak_snapshot(d2)
        for name in ("a b", "star*.py"):
            os.makedirs(os.path.join(d2, name))
        with contextlib.redirect_stdout(io.StringIO()) as shown2:
            runner.leak_report(d2, before2)
        lines = [l for l in shown2.getvalue().splitlines() if l.startswith("   ")]
        check("leak_report: exactly the added entries, whole, and never one that was there before",
              lines == ["   a b", "   star*.py"], shown2.getvalue())
        # A graceful root that outlives its wait is KILLed with what it buffered: that must be said, or an empty stdout with the
        # right exit is all a red shows (j863). A root that answers TERM is ended silently.
        for deaf, said in ((True, True), (False, False)):
            body = ("import signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\n" if deaf else "import time\n") + \
                "print('up', flush=True)\ntime.sleep(30)\n"
            root = subprocess.Popen([sys.executable, "-c", body], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
            root.stdout.readline()          # its handler is in place before TERM is sent
            with contextlib.redirect_stderr(io.StringIO()) as err:
                runner.end_tree(root.pid, kill_wait=0.5, graceful=True)
            root.wait(timeout=10)
            root.stdout.close()
            check(f"end_tree: a graceful root {'deaf to' if deaf else 'that answers'} TERM is "
                  f"{'KILLed, said on stderr' if deaf else 'ended, nothing said'}",
                  ("KILLing it" in err.getvalue()) == said and root.returncode == (-signal.SIGKILL if deaf else -signal.SIGTERM),
                  (root.returncode, err.getvalue()))
        roomy = lambda _p: runner.SCRATCH_FLOOR_MB
        check("short_dir: the runtime directory when it is a writable directory with room, else /tmp",
              runner.short_dir({"XDG_RUNTIME_DIR": d}, free=roomy) == d
              and runner.short_dir({"XDG_RUNTIME_DIR": os.path.join(d, "added")}, free=roomy) == "/tmp"
              and runner.short_dir({}, free=roomy) == "/tmp")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            small = runner.short_dir({"XDG_RUNTIME_DIR": d}, free=lambda _p: 768)
        check("short_dir: a runtime directory under the floor (fabric-h2's 768 MB tmpfs) sends the run to /tmp, said on stderr",
              small == "/tmp" and "768 MB free" in err.getvalue() and d in err.getvalue(), (small, err.getvalue()))

        print("a full run takes the host's full-suite lease (j298); a partial run, CI and the opt-out do not")
        leasebin = os.path.join(sandbox, "leasebin")
        # The real lease.py behind a PATH shim, for the other holder and the probes: the real flock semantics, and no
        # dependence on the host having the fleet's pinned python (bin/fabric-lease), which CI has not.
        write(os.path.join(leasebin, "fabric-lease"),
              f"#!{sys.executable}\nimport sys\nsys.path.insert(0, {os.path.join(ROOT, 'tools', 'fabric')!r})\n"
              "import lease\nsys.exit(lease.main())\n", 0o755)
        leased_count = 0
        host_path = os.environ.get("PATH", "/usr/bin:/bin")

        def lease_world() -> tuple[str, dict[str, str]]:
            nonlocal leased_count
            leased_count += 1
            leases = os.path.join(sandbox, f"leases{leased_count}")
            os.makedirs(leases)
            return leases, {"PATH": f"{leasebin}:{host_path}", "AGENT_FABRIC_LEASES": leases, "AGENT_FABRIC_SUITE_LEASE": "1"}

        def who(leases: str) -> str:
            return subprocess.run([os.path.join(leasebin, "fabric-lease"), "full-suite", "--who"], capture_output=True, text=True,
                                  env={"PATH": host_path, "AGENT_FABRIC_LEASES": leases, "PYTHONDONTWRITEBYTECODE": "1"}).stdout

        def hold(leases: str) -> subprocess.Popen:
            h = subprocess.Popen([os.path.join(leasebin, "fabric-lease"), "full-suite", "--label", "other", "--", "sleep", "60"],
                                 env={"PATH": host_path, "AGENT_FABRIC_LEASES": leases, "PYTHONDONTWRITEBYTECODE": "1"},
                                 stdin=subprocess.DEVNULL)
            for _ in range(100):
                if who(leases).startswith("held:"):
                    break
                time.sleep(0.1)
            return h

        def marker_suite(name: str) -> str:
            return suite(f"open({os.path.join(sandbox, name)!r}, 'w').close()\n")

        # held while the run goes on, free after a FAILING one
        leases, extra = lease_world()
        base = fresh(lease=True)
        seen = os.path.join(sandbox, "seen-during")
        write(os.path.join(base, "tests/test_probe.py"), suite(
            "import subprocess\n"
            f"open({seen!r}, 'w').write(subprocess.run(['fabric-lease', 'full-suite', '--who'], capture_output=True, text=True).stdout)"
            "\nsys.exit(3)\n"))
        r = run(base, **extra)
        during = open(seen).read() if os.path.exists(seen) else ""
        check("a full run holds the lease while its suites run, recorded as tests-run (catches: a run that never takes it)",
              during.startswith("held: ") and "(tests-run)" in during, (during, r.stderr))
        check("the lease is free after a failing run (catches: a lease that outlives a failure)",
              r.returncode == 1 and who(leases).startswith("free:"), (r.returncode, who(leases)))

        # a second full run waits for the first, and says who holds it
        leases, extra = lease_world()
        holder_proc = hold(leases)
        base = fresh(lease=True, files={"tests/test_mark.py": marker_suite("ran-second")})
        second = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py")], cwd=base, env=env(base, **extra),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL)
        time.sleep(3)
        waited = second.poll() is None and not os.path.exists(os.path.join(sandbox, "ran-second"))
        holder_proc.terminate()
        holder_proc.wait()
        try:
            _, said = second.communicate(timeout=120)
        except subprocess.TimeoutExpired:
            second.kill()
            _, said = second.communicate()
        check("a second full run waits while the first holds the lease, saying who holds it, then runs once it is released "
              "(catches: no lease, or a lease refused instead of waited for)",
              waited and "full-suite is held by" in said and "(other)" in said and os.path.exists(os.path.join(sandbox, "ran-second")),
              (waited, said))
        check("the waiting run's lease is free again once it ends", who(leases).startswith("free:"), who(leases))

        # TERM releases
        leases, extra = lease_world()
        flag = os.path.join(sandbox, "slow-started")
        base = fresh(lease=True, files={"tests/test_slow.py": suite(f"import time\nopen({flag!r}, 'w').close()\ntime.sleep(60)\n")})
        p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "all"], cwd=base, env=env(base, **extra),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        for _ in range(300):
            if os.path.exists(flag) and who(leases).startswith("held:"):
                break
            time.sleep(0.1)
        was_held = who(leases).startswith("held:")
        p.send_signal(signal.SIGTERM)
        try:
            code = p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p.kill()
            code = None
        check("a TERMed full run was holding the lease, exits 143, and leaves it free (catches: a lease that outlives the signal)",
              was_held and code == 143 and who(leases).startswith("free:"), (was_held, code, who(leases)))

        # a group KILL: the lease goes with the run, and only with it (review of #323, F1: under a wrapper that ran the
        # run in a group of its own, the KILL ended the wrapper, freed the lease, and the suites ran on unleased)
        leases, extra = lease_world()
        flag = os.path.join(sandbox, "killed-suite-pid")
        base = fresh(lease=True, files={"tests/test_slow.py": suite(f"import time\nopen({flag!r}, 'w').write(str(os.getpid()))\n"
                                                        "time.sleep(60)\n")})
        p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "all"], cwd=base, env=env(base, **extra),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                             start_new_session=True)
        for _ in range(300):
            if os.path.exists(flag) and open(flag).read() and who(leases).startswith("held:"):
                break
            time.sleep(0.1)
        was_held = who(leases).startswith("held:")
        suite_pid = int(open(flag).read() or 0) if os.path.exists(flag) else 0
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()
        for _ in range(100):
            if not ours(b"test_slow.py"):
                break
            time.sleep(0.1)
        left = ours(b"test_slow.py")
        free = who(leases).startswith("free:")
        signal_all(left, signal.SIGKILL)
        check("a group KILL of a full run ends its suites and frees the lease with them, never before (catches: the lease "
              "held by a process outside the caller's group)",
              was_held and suite_pid > 0 and not left and free, (was_held, suite_pid, left, free))

        # a group KILL while the run waits for the lease leaves no directory (review of #323, N1: the watcher started
        # after the wait, so nothing removed what mkdtemp had made)
        leases, extra = lease_world()
        holder_proc = hold(leases)
        base = fresh(lease=True, files={"tests/test_mark.py": marker_suite("ran-while-held")})
        p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "all"], cwd=base, env=env(base, **extra),
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True,
                             start_new_session=True)
        said = ""
        for _ in range(300):
            line = p.stderr.readline()
            said += line
            if "waiting up to" in line or not line:
                break
        made = bool(runs_left(base))
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()
        p.stderr.close()
        for _ in range(100):
            if not runs_left(base):
                break
            time.sleep(0.1)
        holder_proc.terminate()
        holder_proc.wait()
        check("a group KILL of a run waiting for the lease leaves no directory behind (catches: the watcher started "
              "after the wait)",
              "waiting up to" in said and made and not runs_left(base)
              and not os.path.exists(os.path.join(sandbox, "ran-while-held")), (said, made, runs_left(base)))

        # a wait that ends with the lease still held is 75, fabric-lease's EX_TEMPFAIL
        leases, extra = lease_world()
        holder_proc = hold(leases)
        waited_s, runner.LEASE_WAIT_S = runner.LEASE_WAIT_S, 1
        try:
            with contextlib.redirect_stderr(io.StringIO()) as said:
                runner.take_lease("all", {"AGENT_FABRIC_LEASES": leases})
            outcome = "taken"
        except runner.LeaseTimeout:
            outcome = "timeout"
        finally:
            runner.LEASE_WAIT_S = waited_s
        holder_proc.terminate()
        holder_proc.wait()
        check("a wait that ends with another holder still on the lease raises LeaseTimeout, having said who holds it "
              "(catches: a run that goes on unleased after its wait)",
              outcome == "timeout" and "still held by" in said.getvalue() and "(other)" in said.getvalue(),
              (outcome, said.getvalue()))
        base = fresh(lease=True, files={"tests/test_mark.py": marker_suite("ran-after-timeout")})
        rc = subprocess.run([sys.executable, "-c", "import sys\nsys.path.insert(0, 'tests')\nimport run\n"
                             "def late(what, environ):\n    raise run.LeaseTimeout\nrun.take_lease = late\n"
                             "sys.exit(run.main(['all']))\n"], cwd=base, env=env(base, **extra), capture_output=True,
                            text=True, timeout=120)
        check("…and main() exits 75 for it, running no suite and leaving no directory",
              rc.returncode == 75 and not os.path.exists(os.path.join(sandbox, "ran-after-timeout")) and not runs_left(base),
              (rc.returncode, rc.stderr))

        # not taken, though another holds it
        leases, extra = lease_world()
        holder_proc = hold(leases)
        for label, args, more in (("a partial run (python)", ["python"], {}),
                                  ("a run in CI (GITHUB_ACTIONS set)", [], {"GITHUB_ACTIONS": "true"}),
                                  ("a run with AGENT_FABRIC_SUITE_LEASE=0", [], {"AGENT_FABRIC_SUITE_LEASE": "0"}),
                                  ("a run on a host with no lease directory", [],
                                   {"AGENT_FABRIC_LEASES": os.path.join(sandbox, "no-such-leases")})):
            base = fresh(lease=True, files={"tests/test_mark.py": marker_suite("ran-unleased")})
            if os.path.exists(os.path.join(sandbox, "ran-unleased")):
                os.remove(os.path.join(sandbox, "ran-unleased"))
            try:
                r = run(base, *args, **{**extra, **more})
                text = (r.returncode, r.stderr)
            except subprocess.TimeoutExpired:
                text = "waited for the lease"
            check(f"{label} does not wait for a held lease (catches: the lease taken without that exemption)",
                  os.path.exists(os.path.join(sandbox, "ran-unleased")) and "is held by" not in str(text), text)
        holder_proc.terminate()
        holder_proc.wait()

        # a lease the host cannot give
        leases, extra = lease_world()
        write(os.path.join(leases, "full-suite"), "", 0)     # made by hand, unreadable: the lock cannot be taken on it
        base = fresh(lease=True, files={"tests/test_mark.py": marker_suite("ran-broken")})
        r = run(base, **extra)
        check("a lease file that cannot be opened is said on stderr and the run goes on unleased (catches: a run failed by "
              "a lease the host cannot give)",
              os.path.exists(os.path.join(sandbox, "ran-broken")) and "no host lease" in r.stderr, (r.returncode, r.stderr))

        print("every section holds one cpu slot, after full-suite (ADR-010 A 2026-10-28)")
        import socket
        host = socket.gethostname().split(".")[0]
        nproc = len(os.sched_getaffinity(0))
        policy = os.path.join(sandbox, "host-load.json")
        write(policy, json.dumps({"cores_per_slot": 4, "wait_s": 1500, "hosts": {host: {"cpu_slots": 1}}}))
        budget = str(nproc)                        # one slot: the whole machine is the slot's share

        def cpu_world() -> tuple[str, dict[str, str]]:
            leases, extra = lease_world()
            extra.update(AGENT_FABRIC_SUITE_LEASE="0", AGENT_FABRIC_CPU_LEASE="1", AGENT_FABRIC_HOST_LOAD=policy,
                         AGENT_FABRIC_CPU_WAIT="2")
            return leases, extra

        def cpu_who(leases: str) -> str:
            return subprocess.run([os.path.join(leasebin, "fabric-lease"), "cpu", "--who"], capture_output=True, text=True,
                                  env={"PATH": host_path, "AGENT_FABRIC_LEASES": leases, "AGENT_FABRIC_HOST_LOAD": policy,
                                       "PYTHONDONTWRITEBYTECODE": "1"}).stdout

        def probe(name: str) -> str:
            return suite("import json, subprocess\n"
                         "who = subprocess.run(['fabric-lease', 'cpu', '--who'], capture_output=True, text=True).stdout\n"
                         "keys = ('AGENT_FABRIC_TEST_JOBS', 'FABRIC_CPU_SLOT', 'CARGO_BUILD_JOBS')\n"
                         f"open({os.path.join(sandbox, name)!r}, 'w').write(json.dumps([who, {{k: os.environ.get(k) for k in keys}}]))\n")

        def seen_by_suite(name: str) -> tuple[str, dict]:
            path = os.path.join(sandbox, name)
            return tuple(json.load(open(path))) if os.path.exists(path) else ("", {})  # type: ignore[return-value]

        for section in ("all", "python"):
            leases, extra = cpu_world()
            extra["AGENT_FABRIC_TEST_JOBS"] = "9999"      # higher than the budget: lowered, with a line
            if section == "all":
                extra["AGENT_FABRIC_SUITE_LEASE"] = "1"
            base = fresh(lease=True, files={"tests/test_probe.py": probe(f"cpu-{section}")})
            before = cpu_who(leases)
            r = run(base, section, **extra)
            who_during, saw = seen_by_suite(f"cpu-{section}")
            check(f"a `{section}` run holds a cpu slot while its suites run, recorded as tests-run {section}, and frees it after "
                  "(catches: a section that takes none; a slot that outlives the run)",
                  before.startswith("free:") and f"(tests-run {section})" in who_during and cpu_who(leases).startswith("free:"),
                  (before, who_during, cpu_who(leases), r.stderr))
            check(f"…the `{section}` suites get the slot's budget and its marker (catches: a suite on the whole machine)",
                  saw.get("AGENT_FABRIC_TEST_JOBS") == budget and saw.get("FABRIC_CPU_SLOT") == "1/1"
                  and saw.get("CARGO_BUILD_JOBS") == budget and "lowered" in r.stderr, (saw, budget, r.stderr))

        # a slot the run cannot get: 75 and no suite (control: the same run on a free directory ran its suite, above)
        leases, extra = cpu_world()
        # `fabric-lease cpu -- cmd` is not a command: the slot is taken by lease.py's own function, as the run takes it
        other = subprocess.Popen([sys.executable, "-c", "import sys, time\nsys.path.insert(0, sys.argv[1])\nimport lease\n"
                                  "lease.acquire_cpu(sys.argv[2], lease.cpu_policy(sys.argv[3]), 'other', 0)\n"
                                  "print('held', flush=True)\ntime.sleep(60)\n",
                                  os.path.join(ROOT, "tools", "fabric"), leases, policy],
                                 stdout=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL)
        other.stdout.readline()
        base = fresh(lease=True, files={"tests/test_mark.py": marker_suite("ran-cpu-held")})
        r = run(base, "python", **extra)
        other.terminate()
        other.wait()
        other.stdout.close()
        check("with every cpu slot held by another process the run exits 75, says who holds it, runs no suite and leaves no "
              "directory (catches: a run that goes on after its wait)",
              r.returncode == 75 and " other " in r.stderr and not os.path.exists(os.path.join(sandbox, "ran-cpu-held"))
              and not runs_left(base), (r.returncode, r.stderr))

        # the order: full-suite first, then the slot. Taken the other way round, a run holding a slot would wait on
        # full-suite while the run holding full-suite waits on that slot (review of #425, F3).
        leases, extra = cpu_world()
        extra.update(AGENT_FABRIC_SUITE_LEASE="1", AGENT_FABRIC_CPU_WAIT="30")
        other = subprocess.Popen([sys.executable, "-c", "import sys, time\nsys.path.insert(0, sys.argv[1])\nimport lease\n"
                                  "lease.acquire_cpu(sys.argv[2], lease.cpu_policy(sys.argv[3]), 'other', 0)\n"
                                  "print('held', flush=True)\ntime.sleep(60)\n",
                                  os.path.join(ROOT, "tools", "fabric"), leases, policy],
                                 stdout=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL)
        other.stdout.readline()
        base = fresh(lease=True, files={"tests/test_mark.py": marker_suite("ran-order")})
        p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "all"], cwd=base, env=env(base, **extra),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        took_suite = poll_until(lambda: who(leases).startswith("held:"), 20)
        slot_still_other = "(other)" in cpu_who(leases)
        p.send_signal(signal.SIGTERM)
        try:
            p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        other.terminate()
        other.wait()
        other.stdout.close()
        check("waiting for a cpu slot, an `all` run already holds full-suite (catches: the slot taken first, which deadlocks "
              "two runs; control: the slot is still the other process's)",
              took_suite and slot_still_other and not os.path.exists(os.path.join(sandbox, "ran-order")),
              (took_suite, slot_still_other, who(leases), cpu_who(leases)))

        # not taken: the probe sees a free directory while its suite runs
        for key, label, more, said in (("nested", "FABRIC_CPU_SLOT set (nested in a slot)", {"FABRIC_CPU_SLOT": "1/2"}, ""),
                                       ("optout", "AGENT_FABRIC_CPU_LEASE=0", {"AGENT_FABRIC_CPU_LEASE": "0"}, "AGENT_FABRIC_CPU_LEASE=0"),
                                       ("gha", "GITHUB_ACTIONS set", {"GITHUB_ACTIONS": "true"}, ""),
                                       ("ci", "CI set", {"CI": "true"}, "")):
            leases, extra = cpu_world()
            base = fresh(lease=True, files={"tests/test_probe.py": probe(f"cpu-off-{key}")})
            r = run(base, "python", **{**extra, **more})
            who_during, saw = seen_by_suite(f"cpu-off-{key}")
            check(f"{label} takes no cpu slot (catches: the exemption missing; control: the cases above hold one)",
                  r.returncode == 0 and who_during.startswith("free:") and "no cpu slot" not in r.stderr
                  and (r.stderr.count(said) == 1 if said else True), (r.returncode, who_during, r.stderr))
        nested = seen_by_suite("cpu-off-nested")[1]
        check("…nested in a slot the suites keep the caller's marker and a thread bound that is not a fresh budget",
              nested.get("FABRIC_CPU_SLOT") == "1/2" and nested.get("AGENT_FABRIC_TEST_JOBS") == "2"
              and nested.get("CARGO_BUILD_JOBS") is None, nested)

        # a lease directory or policy the host cannot give: said, and the run goes on without a slot
        for label, more in (("a policy that cannot be read", {"AGENT_FABRIC_HOST_LOAD": os.path.join(sandbox, "no-policy.json")}),
                            ("a host with no lease directory", {"AGENT_FABRIC_LEASES": os.path.join(sandbox, "no-such-leases")})):
            leases, extra = cpu_world()
            base = fresh(lease=True, files={"tests/test_mark.py": marker_suite("ran-no-cpu")})
            if os.path.exists(os.path.join(sandbox, "ran-no-cpu")):
                os.remove(os.path.join(sandbox, "ran-no-cpu"))
            r = run(base, "python", **{**extra, **more})
            check(f"{label}: one `no cpu slot` line on stderr and the run goes on (catches: a run failed by a policy the host "
                  "cannot give)",
                  os.path.exists(os.path.join(sandbox, "ran-no-cpu")) and r.stderr.count("no cpu slot (") == 1, (r.returncode, r.stderr))

        # a TERM releases the slot, as it does full-suite
        leases, extra = cpu_world()
        flag = os.path.join(sandbox, "cpu-slow-started")
        base = fresh(lease=True, files={"tests/test_slow.py": suite(f"import time\nopen({flag!r}, 'w').close()\ntime.sleep(60)\n")})
        p = subprocess.Popen([sys.executable, os.path.join(base, "tests", "run.py"), "python"], cwd=base, env=env(base, **extra),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        poll_until(lambda: os.path.exists(flag) and cpu_who(leases).startswith("held:"), 30)
        was_held = cpu_who(leases).startswith("held:")
        p.send_signal(signal.SIGTERM)
        try:
            code = p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p.kill()
            code = None
        check("a TERMed run was holding a cpu slot, exits 143, and leaves it free (catches: a slot that outlives the signal)",
              was_held and code == 143 and cpu_who(leases).startswith("free:"), (was_held, code, cpu_who(leases)))

    print(f"\ntest_run: {'OK' if not fails else f'{fails} FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
