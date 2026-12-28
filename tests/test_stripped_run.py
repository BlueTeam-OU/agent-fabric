#!/usr/bin/env python3
"""tests/stripped_run.py on a tree this test builds: a test that reads the
tree's live instance data fails on the stripped copy, one that reads its own
fixture passes, and both pass on the tree itself (the control). A file is
run from the copy or refused, never where it lies; the git environment of
a hook reaches neither git nor the tests; a timeout or a SIGTERM leaves no
copy and no process behind."""
from __future__ import annotations

import io
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import git_env  # noqa: E402
import run as suite_run  # noqa: E402
import stripped_run  # noqa: E402
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()

READS_HISTORY = """import subprocess
kind = subprocess.run(["git", "cat-file", "-t", "{sha}"], capture_output=True, text=True, timeout=60)
assert kind.stdout.strip() == "commit", ("the tree's old commit is unreadable", kind.stderr)
head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=60).stdout.strip()
assert head, "no HEAD"
"""

READS_ORIGIN = """import subprocess
head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=60).stdout.strip()
tip = subprocess.run(["git", "rev-parse", "--verify", "-q", "refs/remotes/origin/main"], capture_output=True, text=True, timeout=60)
assert tip.returncode == 0 and tip.stdout.strip() == head, ("the copy has no origin/main at its commit", tip.stdout, tip.stderr)
"""

READS_LIVE = """import json, os
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(root, "projects", "registry.json")) as fh:
    assert "live-only" in json.load(fh)["projects"]
print("ok")
"""
READS_OPERATOR = """import os
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
assert os.path.isfile(os.path.join(root, "operator", "projects", "registry.json")), "no operator/ in this tree"
print("ok")
"""
READS_ENV = """import os
assert os.environ.get("FABRIC_CONTROL_CARRIER") == "relay", os.environ.get("FABRIC_CONTROL_CARRIER")
assert os.environ.get("AGENT_FABRIC_SUITE_RUN") == "1", "run.py's suite marker missing"
print("ok")
"""
READS_FIXTURE = """import json, os, sys, tempfile
open(os.path.join(tempfile.gettempdir(), "left-by-the-test"), "w").close()
PINS = __PINS__   # tests/run.py's run_environment, not the session's
assert not any(k.startswith(("AGENT_FABRIC_", "GITHUB_", "CLAUDE", "ANTHROPIC_")) and k not in PINS for k in os.environ), "a session variable reached the test"
assert not [k for k in os.environ if k.startswith("GIT_") and not k.startswith("GIT_CONFIG_")], [k for k in os.environ if k.startswith("GIT_")]
assert os.environ.get("GIT_CONFIG_KEY_0") == "commit.gpgsign" and os.environ.get("GIT_CONFIG_VALUE_0") == "false", "signing not pinned off"
assert os.path.isdir(".git"), "the copy is not a git repository"
with tempfile.TemporaryDirectory() as d:
    with open(os.path.join(d, "registry.json"), "w") as fh:
        json.dump({"projects": {"fixture": {}}}, fh)
print("ok")
"""
# Starts a grandchild that would outlive it, records its pid, then hangs.
HANGS = """import os, subprocess, time
p = subprocess.Popen(["sleep", "300"])
with open(os.path.join({marks!r}, "grandchild"), "w") as fh:
    fh.write(str(p.pid))
time.sleep(300)
"""


def gone(pid: int, within: float = 5) -> bool:
    """The process is dead (gone, or a zombie waiting for init) within `within` s."""
    end = time.monotonic() + within
    while time.monotonic() < end:
        try:
            with open(f"/proc/{pid}/stat") as fh:
                if fh.read().rsplit(")", 1)[1].split()[0] == "Z":
                    return True
        except FileNotFoundError:
            return True
        time.sleep(0.05)
    return False


def write(tree: str, rel: str, text: str) -> None:
    os.makedirs(os.path.dirname(os.path.join(tree, rel)), exist_ok=True)
    with open(os.path.join(tree, rel), "w", encoding="utf-8") as fh:
        fh.write(text)


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    # A private temp dir for the run's copies: what is left there is this
    # run's, whatever else runs beside it.
    private = tempfile.mkdtemp(prefix="test-stripped-run.")
    saved_tmpdir = os.environ.get("TMPDIR")
    try:
        tempfile.tempdir = private
        os.environ["TMPDIR"] = private       # what a child inherits, were the tool to pass it on
        tree = os.path.join(private, "tree")
        marks = os.path.join(private, "marks")
        sig_tmp = os.path.join(private, "sig")
        os.makedirs(marks)
        os.makedirs(sig_tmp)
        for rel, text in (("projects/registry.json", '{"projects": {"live-only": {}}}'), ("policies/x.json", "{}"),
                          ("operator/projects/registry.json", "{}"), ("tests/test_reads_operator.py", READS_OPERATOR),
                          ("tests/test_reads_live.py", READS_LIVE), (".gitignore", "tests/test_ignored.py\n")):
            write(tree, rel, text)
        env = git_env.git_env()          # the test's own: never the tool's ci_env, which is under test
        for argv in (["git", "init", "-q"], ["git", "add", "-A"],
                     ["git", "commit", "-q", "--no-verify", "-m", "t"]):
            subprocess.run(argv, cwd=tree, env=env, capture_output=True, timeout=60, check=True)
        first = subprocess.run(["git", "rev-parse", "HEAD"], cwd=tree, env=env, capture_output=True, text=True, timeout=60,
                               check=True).stdout.strip()
        write(tree, "tests/test_reads_history.py", READS_HISTORY.format(sha=first))
        # Untracked, not ignored: uncommitted work is what is run.
        # The pin names come from run_environment itself: a pin it gains later is not a session variable, with no second edit here.
        write(tree, "tests/test_reads_fixture.py", READS_FIXTURE.replace("__PINS__", repr(set(stripped_run.file_env({}, "x")))))
        write(tree, "tests/test_hangs.py", HANGS.format(marks=marks))
        write(tree, "tests/test_ignored.py", "print('ok')\n")
        write(tree, "tests/test_skips.py", "print('  SKIP the case: operator data not read: x')\nprint('SKIPPED nothing, not a skip line')\n")

        r = subprocess.run([sys.executable, "-B", "tests/test_reads_live.py"], cwd=tree, capture_output=True, text=True, timeout=60)
        check("control: tests/test_reads_live.py passes on the tree itself", r.returncode == 0, r.stderr[-300:])

        os.environ["AGENT_FABRIC_ROOT"] = "/hostile"
        try:
            lines: list[str] = []
            code = stripped_run.run(tree, ["tests/test_reads_live.py", "tests/test_reads_fixture.py"], out=lines.append)
        finally:
            del os.environ["AGENT_FABRIC_ROOT"]
        r = subprocess.run([sys.executable, "-B", "tests/test_reads_history.py"], cwd=tree, capture_output=True, text=True, timeout=60)
        check("control: a test that reads an old commit passes on the tree itself", r.returncode == 0, r.stderr[-300:])
        history: list[str] = []
        stripped_run.run(tree, ["tests/test_reads_history.py"], out=history.append)
        check("the copy keeps the tree's history: an old commit is readable from it",
              history == ["tests/test_reads_history.py: ok"], history)
        # A real clone has origin's default branch; the review engine's ancestry check reads it (ADR-065 rule 8).
        write(tree, "tests/test_reads_origin.py", READS_ORIGIN)
        origin: list[str] = []
        stripped_run.run(tree, ["tests/test_reads_origin.py"], out=origin.append)
        check("the copy carries origin's default branch at its own commit, as a clone does",
              origin == ["tests/test_reads_origin.py: ok"], origin)
        # The per-file environment carries run.py's pins whatever the caller exports; a file that reads them is the proof.
        write(tree, "tests/test_reads_env.py", READS_ENV)
        os.environ["FABRIC_CONTROL_CARRIER"] = "interweave"
        try:
            pinned: list[str] = []
            stripped_run.run(tree, ["tests/test_reads_env.py"], out=pinned.append)
            fenv = stripped_run.file_env(dict(os.environ), "/scratch")
        finally:
            del os.environ["FABRIC_CONTROL_CARRIER"]
        check("a file's environment pins the relay carrier over the caller's, as run.py does", pinned == ["tests/test_reads_env.py: ok"], pinned)
        want = suite_run.run_environment(stripped_run.ci_env(dict(os.environ)), "/scratch")
        check("...and equals run_environment of the CI-stripped environment, no key more or less",
              fenv["FABRIC_CONTROL_CARRIER"] == "relay" and fenv == want, fenv)
        skipped: list[str] = []
        stripped_run.run(tree, ["tests/test_skips.py"], out=skipped.append)
        check("a file that exits 0 after a skipped case is ok and says the skip with its reason, only the SKIP line",
              skipped == ["tests/test_skips.py: ok", "    SKIP the case: operator data not read: x"], skipped)
        hostile = {**os.environ, "AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE": "0"}
        check("a file's environment says the operator's checks run elsewhere, whatever the caller exported",
              stripped_run.file_env(hostile, "/scratch")["AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE"] == "1")
        check("a test that reads the live registry fails on the stripped copy", "tests/test_reads_live.py: FAILED (exit 1)" in lines, lines)
        check("...said with its failing line", any("AssertionError" in ln or "FileNotFoundError" in ln for ln in lines), lines)
        r = subprocess.run([sys.executable, "-B", "tests/test_reads_operator.py"], cwd=tree, capture_output=True, text=True, timeout=60)
        check("control: a test that reads operator/ passes on the tree itself", r.returncode == 0, r.stderr[-300:])
        op_lines: list[str] = []
        stripped_run.run(tree, ["tests/test_reads_operator.py"], out=op_lines.append)
        check("a test that reads operator/ (ADR-045 step B: where the instance data sits) fails on the stripped copy",
              "tests/test_reads_operator.py: FAILED (exit 1)" in op_lines, op_lines)
        sample = "  ok   fine\n      not detail of anything\n  FAIL x\n      a vs b\n      second\n  ok   next\n      stray\nValueError: boom\n"
        nested = "  FAIL y\n      rc=1\n\n      after a blank\n        sub/x.py: FAILED (exit 1)\n      after the nested run\n  ok   z\n"
        check("a blank line or a nested FAIL line in a check's detail does not end it",
              stripped_run.failing_lines(nested) == ["  FAIL y", "      rc=1", "      after a blank", "        sub/x.py: FAILED (exit 1)",
                                                     "      after the nested run"],
              stripped_run.failing_lines(nested))
        check("a failing check's detail lines are kept, and only those",
              stripped_run.failing_lines(sample) == ["  FAIL x", "      a vs b", "      second", "ValueError: boom"],
              stripped_run.failing_lines(sample))
        check("an untracked test that builds its own fixture passes, no session or git variable reaching it, signing off",
              "tests/test_reads_fixture.py: ok" in lines, lines)
        check("any failure is exit 1", code == 1, code)
        # A file listed as deliberate: its red is its answer, said, not counted. The same
        # failing file unlisted (above) is a failure, so the list is what changes the verdict.
        saved_red, stripped_run.KNOWN_RED = stripped_run.KNOWN_RED, {"tests/test_reads_live.py": "reads the registry on purpose"}
        try:
            known: list[str] = []
            known_code = stripped_run.run(tree, ["tests/test_reads_live.py"], out=known.append)
        finally:
            stripped_run.KNOWN_RED = saved_red
        check("a deliberate file that is red: said as deliberate with its reason, exit 0",
              known_code == 0 and known == ["tests/test_reads_live.py: red, deliberate — reads the registry on purpose"], (known_code, known))
        check("the shipped list names only files that exist", all(os.path.isfile(os.path.join(os.path.dirname(HERE), f)) for f in stripped_run.KNOWN_RED),
              [f for f in stripped_run.KNOWN_RED if not os.path.isfile(os.path.join(os.path.dirname(HERE), f))])
        check("all passing is exit 0", stripped_run.run(tree, ["tests/test_reads_fixture.py"], out=lambda s: None) == 0)
        check("the tree itself is untouched", os.path.isfile(os.path.join(tree, "projects", "registry.json")))

        # --skip-list: the live reader is red on the copy, the fixture reader green; the list's
        # verdict is what changes, so each case has its opposite above or beside it.
        live, fixture = "tests/test_reads_live.py", "tests/test_reads_fixture.py"
        listed: list[str] = []
        listed_code = stripped_run.run(tree, [live, fixture], out=listed.append, skip={live: "j99 reads the registry"})
        check("a listed red file is said as listed with its reason, an unlisted green one ok: exit 0",
              listed_code == 0 and listed == [f"{live}: red, listed — j99 reads the registry", f"{fixture}: ok"], (listed_code, listed))
        unlisted: list[str] = []
        unlisted_code = stripped_run.run(tree, [live, fixture], out=unlisted.append, skip={fixture + "x": "j1"})
        check("an unlisted red file fails with a list in force: exit 1", unlisted_code == 1 and f"{live}: FAILED (exit 1)" in unlisted,
              (unlisted_code, unlisted))
        stale: list[str] = []
        stale_code = stripped_run.run(tree, [live, fixture], out=stale.append, skip={live: "j99", fixture: "j98"})
        check("a listed file that now passes fails, so the list only shrinks: exit 1",
              stale_code == 1 and any(ln.startswith(f"{fixture}: FAILED (listed in the skip list, but it passes") for ln in stale)
              and f"{live}: red, listed — j99" in stale, (stale_code, stale))

        def main_with(listing: str | None, *argv: str) -> tuple[int, str, str]:
            """stripped_run.main over `tree` with the list text written beside it; (exit, stdout, stderr)."""
            args = [tree, *argv]
            if listing is not None:
                path = os.path.join(private, "skip.txt")
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(listing)
                args = [tree, "--skip-list", path, *argv]
            out_, err_, saved_ = io.StringIO(), io.StringIO(), (sys.stdout, sys.stderr)
            sys.stdout, sys.stderr = out_, err_
            try:
                rc = stripped_run.main(args)
            finally:
                sys.stdout, sys.stderr = saved_
            return rc, out_.getvalue(), err_.getvalue()

        rc, so, se = main_with(f"# the nightly list\n\n{live} j99 reads the registry\n", live, fixture)
        check("main: a list with a comment and a blank line, a listed red and an unlisted green: exit 0, one line each",
              rc == 0 and so.splitlines() == [f"{live}: red, listed — j99 reads the registry", f"{fixture}: ok"], (rc, so, se))
        rc, so, se = main_with(f"{fixture} j98\n", live, fixture)
        check("main: the list is read from where --skip-list names it, files after it: the unlisted red and the listed green both fail",
              rc == 1 and f"{live}: FAILED (exit 1)" in so and "but it passes" in so, (rc, so, se))
        with open(os.path.join(private, "skip.txt"), "w", encoding="utf-8") as fh:
            fh.write(f"{live} j99\n")
        args_after = [tree, live, "--skip-list", os.path.join(private, "skip.txt")]
        out_, saved_out = io.StringIO(), sys.stdout
        sys.stdout = out_
        try:
            rc = stripped_run.main(args_after)
        finally:
            sys.stdout = saved_out
        check("main: --skip-list after a file is read the same: the list there clears the red file",
              rc == 0 and out_.getvalue() == f"{live}: red, listed — j99\n", (rc, out_.getvalue()))
        rc, so, se = main_with(f"{live} j99\n", fixture)
        check("main: a listed file the run was not asked to run is not checked: exit 0", rc == 0 and so == f"{fixture}: ok\n", (rc, so, se))
        # A file that exists outside the tree, so only the containment test can refuse it, not the isfile one.
        outside = os.path.join(marks, "outside.py")
        write(marks, "outside.py", "")
        for label, listing, needle in (
                ("a line with no job or reason", f"{live}\n", "no job or reason"),
                ("a path listed twice", f"{live} j1\n{live} j2\n", "listed twice"),
                ("a path that is no file in the tree", "tests/test_gone.py j1\n", "skip.txt:1: not a file"),
                ("a tab-separated line is split at the tab, not read as a path", f"{live}\tj1\n{live}\tj2\n", "listed twice"),
                ("a path outside the tree", "../marks/outside.py j1\n", "../marks/outside.py")):
            rc, so, se = main_with(listing, fixture)
            check(f"main: {label} is exit 2, said, nothing run", rc == 2 and needle in se and so == "", (rc, so, se))
        os.remove(outside)
        saved_red, stripped_run.KNOWN_RED = stripped_run.KNOWN_RED, {live: "reads the registry on purpose"}
        try:
            rc, so, se = main_with(f"{live} j1\n", fixture)
        finally:
            stripped_run.KNOWN_RED = saved_red
        check("main: a deliberate (KNOWN_RED) file on the list is exit 2, said", rc == 2 and "KNOWN_RED" in se and so == "", (rc, so, se))
        rc, so, se = main_with(None, "--skip-list")
        check("main: --skip-list with no value is the usage, exit 2", rc == 2 and "usage" in se, (rc, se))
        rc, so, se = main_with(None, "--skip-list", os.path.join(private, "no-such-list"), fixture)
        check("main: a list that cannot be read is exit 2, said", rc == 2 and "unreadable" in se and so == "", (rc, so, se))
        os.remove(os.path.join(private, "skip.txt"))

        # A hook's git environment never reaches the copy's git, nor the caller's repository.
        hostile = os.path.join(private, "hostile-index")
        os.environ.update(GIT_INDEX_FILE=hostile, GIT_WORK_TREE=tree)
        try:
            code = stripped_run.run(tree, ["tests/test_reads_fixture.py"], out=lambda s: None)
        finally:
            del os.environ["GIT_INDEX_FILE"], os.environ["GIT_WORK_TREE"]
        check("a hook's GIT_INDEX_FILE and GIT_WORK_TREE reach neither git nor the tests", code == 0 and not os.path.exists(hostile), code)

        # A TMPDIR reached through a link: the copy is still where its files are found.
        os.makedirs(os.path.join(private, "real"))
        os.symlink(os.path.join(private, "real"), os.path.join(private, "link"))
        tempfile.tempdir = os.path.join(private, "link")
        try:
            lines = []
            try:
                code = stripped_run.run(tree, ["tests/test_reads_fixture.py"], out=lines.append)
            except stripped_run.NotRunnable as e:
                code = f"refused: {e}"
        finally:
            tempfile.tempdir = private
        check("a TMPDIR reached through a link: the file runs from the copy, ok", code == 0 and lines == ["tests/test_reads_fixture.py: ok"],
              (code, lines))
        os.remove(os.path.join(private, "link"))
        os.rmdir(os.path.join(private, "real"))

        # 10 s: the file has to start a grandchild and mark it first, under a loaded suite too.
        saved_timeout, stripped_run.TIMEOUT_S = stripped_run.TIMEOUT_S, 10
        try:
            lines = []
            code = stripped_run.run(tree, ["tests/test_hangs.py"], out=lines.append)
        finally:
            stripped_run.TIMEOUT_S = saved_timeout
        mark = os.path.join(marks, "grandchild")
        pid = int(open(mark).read()) if os.path.exists(mark) else -1
        check("a file past its timeout is FAILED (exit timeout), exit 1", code == 1 and "tests/test_hangs.py: FAILED (exit timeout)" in lines, lines)
        check("...and the grandchild it left running is killed with it", pid > 0 and gone(pid), pid)
        if os.path.exists(mark):
            os.remove(mark)

        # SIGTERM to the run: its copy and its tests' processes go, as on an exit.
        proc = subprocess.Popen([sys.executable, "-B", os.path.join(HERE, "stripped_run.py"), tree, "tests/test_hangs.py"],
                                env={**os.environ, "TMPDIR": sig_tmp}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.monotonic() + 60
        while not os.path.exists(mark) and time.monotonic() < end and proc.poll() is None:
            time.sleep(0.05)
        proc.send_signal(signal.SIGTERM)
        rc = proc.wait(timeout=60)
        pid = int(open(mark).read()) if os.path.exists(mark) else -1
        check("SIGTERM ends the run as an exit: 143, no copy left in its TMPDIR", rc == 128 + signal.SIGTERM and os.listdir(sig_tmp) == [],
              (rc, os.listdir(sig_tmp)))
        check("...and no process of its tests left running", pid > 0 and gone(pid), pid)

        err = io.StringIO()
        sys.stderr, saved = err, sys.stderr
        try:
            missing = stripped_run.main([tree, "tests/test_nope.py"])
            absolute = stripped_run.main([tree, os.path.join(HERE, "test_stripped_run.py")])
            escapes = stripped_run.main([tree, "../marks/grandchild"])
            live_abs = stripped_run.main([tree, os.path.join(tree, "tests", "test_reads_live.py")])
            ignored = stripped_run.main([tree, "tests/test_ignored.py"])
            no_args = stripped_run.main([])
            with tempfile.TemporaryDirectory() as plain:
                no_repo = stripped_run.main([plain, "x.py"])
        finally:
            sys.stderr = saved
        said = err.getvalue()
        check("a file not in the tree is exit 2, said", missing == 2 and "test_nope.py" in said, said)
        check("a file outside the tree, by absolute path, is refused: exit 2, never run where it lies",
              absolute == 2 and "test_stripped_run.py" in said, (absolute, said))
        check("...and one by a relative path out of it", escapes == 2 and "../marks/grandchild" in said, (escapes, said))
        check("a file inside the tree by absolute path runs from the copy: the live reader fails there", live_abs == 1, live_abs)
        check("a test file git ignores is not in the copy: exit 2, said, never FAILED", ignored == 2 and "not in the copy" in said, said)
        check("no arguments is exit 2", no_args == 2)
        check("a directory that is no git work tree is exit 2, said", no_repo == 2 and "not a git work tree" in said, said)

        shutil.rmtree(tree)
        if os.path.exists(mark):
            os.remove(mark)
        os.rmdir(marks)
        os.rmdir(sig_tmp)
        # j1636 item 3: test_assemble's summary counts the case live() skipped as skipped, never as passed (the ci_env marker, no tree).
        env_skip = {"PATH": os.environ.get("PATH", ""), "AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE": "1",
                    "AGENT_FABRIC_OPERATOR": os.path.join(private, "no-operator"), "TMPDIR": private}
        r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "test_assemble.py")], cwd=private, env=env_skip,
                           capture_output=True, text=True, timeout=600)
        last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
        check("test_assemble.py counts the skipped banner case as skipped, not passed",
              r.returncode == 0 and last.endswith(", 1 skipped") and "  SKIP test_committed_indexes_carry_the_banner" in r.stdout,
              (r.returncode, last, r.stderr[-200:]))
        left = os.listdir(private)
        check("the run leaves nothing behind, a file a test left in its TMPDIR included", left == [], left)
    finally:
        tempfile.tempdir = None
        if saved_tmpdir is None:
            os.environ.pop("TMPDIR", None)
        else:
            os.environ["TMPDIR"] = saved_tmpdir
        shutil.rmtree(private, ignore_errors=True)   # however the checks went, the run leaves nothing
    print(f"\n{'FAILED' if fails else 'all passed'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
