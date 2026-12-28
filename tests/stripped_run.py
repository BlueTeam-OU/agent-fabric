#!/usr/bin/env python3
"""tests/stripped_run.py <tree> [--skip-list <file>] <test file>... — run test files on a copy of
a fabric tree with its instance data removed (agent-fabric ADR-045 §5 rule
3: tests read instance fixtures, never the checkout's live instance files).

tests/test_tests_read_fixtures.py scans test SOURCE, so it cannot see a test
that reaches the live data through a tool it runs (the tool resolves the
checkout's projects/registry.json itself): seven such files went unseen
until the suite was run on a stripped copy (fabric-coordinator's request
01a11d15, its acceptance). This is that run, made repeatable.

The copy is the tree's files as git lists them, tracked and untracked but
not ignored, so uncommitted work is what is run; instance_fixtures.
strip_instance removes the instance data; the copy is made a git repository
whose HEAD is one commit of those files and whose objects hold the tree's
history, as a checkout's do (a port's test reads the old script from it);
its refs/remotes/origin/main is that one commit, unrelated to the tree's own
origin/main, so a reader of origin's default branch finds one.
Old commits still hold the instance data: a test that reads it through
`git show` passes here, and no test may. A test file is named by its path in the tree
(relative, or absolute inside it) and runs from the COPY: one outside the
tree, or not in the copy (an ignored file), is refused, never run where it
lies, which would read the live data and pass.

Each file runs with the caller's environment less what CI does not have
(AGENT_FABRIC_*, GITHUB_*, CLAUDE*, ANTHROPIC_*), plus the one marker the copy
needs (AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE=1: it holds no operator tree, so a
case that reads operator data skips with its reason, said under the file's "ok"), and less every inherited
GIT_* (a hook's GIT_INDEX_FILE or GIT_WORK_TREE would aim git at the
caller's repository; tests/git_env.py), then through tests/run.py's
run_environment, so it carries every pin the suite does (the control
carrier, signing off, the managed etc); its cwd the copy, its TMPDIR a directory beside it,
in a process group of its own, under a timeout. The group is killed when
the file ends or times out, and SIGTERM or SIGHUP end the run as an exit
does, held while cleanup runs, so the copy and what the tests left are
removed however it ends. Not reached: a daemon that leaves the group by
setsid (a test's gpg-agent) outlives a run killed before the test's own
cleanup stops it; nothing short of a /proc sweep finds it, and the copy
it lived in is gone.

stdout: a line per file, "<file>: ok" or "<file>: FAILED (exit <n>)"
followed by its failing lines; an "ok" file that printed SKIP lines (a case
skipped for want of operator data) is followed by each of them, indented:
instance_fixtures.live()'s "SKIP <reason>", and a hand runner's
"SKIP <case>: <reason>". A file in KNOWN_RED reads the operator's own
data on purpose (tests/test_tests_read_fixtures.py STRIPPED_RED says why):
red on a stripped copy, if it is, is said as "<file>: red, deliberate — <why>"
and not counted; the same file passing is "ok" (its operator-data cases skip where the run has
no operator tree, the login's clone included; with one they read it). Exit 0 all passed, 1 any
failed, 2 the run could not be made or not cleaned up (no tree, not a git
work tree, a file not in it, a copy that could not be removed).

--skip-list <file> is the nightly run's list of files known red, each with
the job that owns it: one "<path> <job or reason>" per line, blank lines and
"#" lines ignored. A listed file that is red is said as "<file>: red, listed
— <reason>" and not counted; a red file NOT on the list fails as without a
list, and so does a listed file that now PASSES ("<file>: FAILED (listed in
the skip list, but it passes: remove its line)"), so the list only shrinks.
The list is refused, exit 2, when a line has no reason, a path repeats, a
path is not a file in the tree (a deleted test must leave the list) or is
in KNOWN_RED (a deliberate red has its answer already, and a second one
would say two things about one file). A listed file the run was not asked to
run is not checked: the list may cover more than one run.
"""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import git_env  # noqa: E402
import instance_fixtures  # noqa: E402
import run as suite_run  # noqa: E402 — tests/run.py: imported, its pins are the suite's

TIMEOUT_S = 900
KNOWN_RED: dict[str, str] = {}
try:
    from test_tests_read_fixtures import STRIPPED_RED as KNOWN_RED  # noqa: E402,F811
except ImportError:
    pass          # a tree without the guard: every red is a failure
NOT_CI = re.compile(r"(AGENT_FABRIC_|GITHUB_|CLAUDE|ANTHROPIC_)")
# tests/run.sh's: no sandbox signs or starts git's automatic housekeeping, whatever the caller's git config says.
NO_SIGNING = {"GIT_CONFIG_COUNT": "4", "GIT_CONFIG_KEY_0": "commit.gpgsign", "GIT_CONFIG_VALUE_0": "false",
              "GIT_CONFIG_KEY_1": "tag.gpgsign", "GIT_CONFIG_VALUE_1": "false",
              "GIT_CONFIG_KEY_2": "gc.auto", "GIT_CONFIG_VALUE_2": "0",
              "GIT_CONFIG_KEY_3": "maintenance.auto", "GIT_CONFIG_VALUE_3": "false"}


class NotRunnable(Exception):
    """The run cannot be made as asked: said, exit 2."""


def ci_env(environ: dict[str, str]) -> dict[str, str]:
    env = {k: v for k, v in environ.items() if not NOT_CI.match(k) and not k.startswith("GIT_")}
    # The copy has no instance data by design, and NOT_CI strips every AGENT_FABRIC_* the workflow could export, so the
    # marker is set here: a case reading the operator's committed data (tests/instance_fixtures.py live()) skips as
    # OperatorAbsent where the runner has no operator tree, and still fails where one exists without the file (j343:
    # the banner case read red from 2026-12-23 on a runner with no operator clone).
    return {**env, **NO_SIGNING, "AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE": "1"}


def file_env(environ: dict[str, str], tmp: str) -> dict[str, str]:
    """A file's environment: CI's less what CI lacks, then every pin tests/run.py sets. Taken from run_environment, not
    copied from it: a pin run.py gains later (the committed control carrier, #583 F1, once let a case dial the running
    account's live agentd socket) reaches this run with no second edit."""
    return suite_run.run_environment(ci_env(environ), tmp)


def in_tree(top: str, f: str) -> str:
    """`f` as a path relative to `top`, or NotRunnable when it is not in it."""
    p = os.path.realpath(f if os.path.isabs(f) else os.path.join(top, f))
    if os.path.commonpath([p, top]) != top or not os.path.isfile(p):
        raise NotRunnable(f"not a file in {top}: {f}")
    return os.path.relpath(p, top)


def read_skip_list(top: str, path: str) -> dict[str, str]:
    """The skip list's `{path in the tree: reason}`, or NotRunnable naming the line."""
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except (OSError, UnicodeDecodeError) as e:
        raise NotRunnable(f"skip list {path} unreadable: {e}") from e
    skip: dict[str, str] = {}
    for n, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split(None, 1)
        name, reason = parts[0], (parts[1] if len(parts) > 1 else "")
        if not reason.strip():
            raise NotRunnable(f"{path}:{n}: {name} has no job or reason")
        try:
            rel = in_tree(top, name)
        except NotRunnable as e:
            raise NotRunnable(f"{path}:{n}: {e}") from e
        if rel in skip:
            raise NotRunnable(f"{path}:{n}: {rel} is listed twice")
        if rel in KNOWN_RED:
            raise NotRunnable(f"{path}:{n}: {rel} is in KNOWN_RED, a deliberate red: not a skip-list entry")
        skip[rel] = reason.strip()
    return skip


def copy_tree(tree: str, dest: str) -> None:
    listed = subprocess.run(["git", "-C", tree, "ls-files", "-z", "-co", "--exclude-standard"],
                            env=git_env.git_env(ci_env(dict(os.environ))), capture_output=True, timeout=120, check=True).stdout
    for rel in (p.decode("utf-8", "surrogateescape") for p in listed.split(b"\0") if p):
        src = os.path.join(tree, rel)
        if not os.path.lexists(src):
            continue                      # listed but deleted in the work tree: not part of it
        dst = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.islink(src):
            os.symlink(os.readlink(src), dst)
        else:
            shutil.copy2(src, dst)


def make_repo(dest: str, tree: str) -> None:
    env = git_env.git_env(ci_env(dict(os.environ)))
    subprocess.run(["git", "init", "-q"], cwd=dest, env=env, capture_output=True, timeout=120, check=True)
    # A checkout has its history; a test may read an old commit's file (the
    # oracle of a port). The tree's commits are fetched, not checked out: the
    # copy's own HEAD is one commit of the stripped files. A tree with no commit yet has none to fetch.
    has_head = subprocess.run(["git", "-C", tree, "rev-parse", "--verify", "-q", "HEAD"], env=env, capture_output=True, timeout=120)
    if has_head.returncode == 0:
        subprocess.run(["git", "fetch", "-q", "--no-tags", tree, "HEAD"], cwd=dest, env=env, capture_output=True, timeout=600, check=True)
    for argv in (["git", "add", "-A"], ["git", "commit", "-q", "--no-verify", "-m", "stripped"]):
        subprocess.run(argv, cwd=dest, env=env, capture_output=True, timeout=120, check=True)
    # A clone of the default branch has origin's, and a review engine rooted here is checked against it
    # (ADR-065 §5 rule 8, review_brief.engine_problem): the copy's one commit stands as that branch's tip.
    subprocess.run(["git", "update-ref", "refs/remotes/origin/main", "HEAD"], cwd=dest, env=env, capture_output=True,
                   timeout=120, check=True)


def _kill_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass                              # the group is already gone


_ENDING = {signal.SIGTERM, signal.SIGHUP}


class _Held:
    """SIGTERM and SIGHUP held while cleanup runs, delivered after it: a
    second signal never cuts a kill or a removal short. Never held around
    Popen: a child inherits the blocked mask through exec."""

    def __enter__(self):
        self.old = signal.pthread_sigmask(signal.SIG_BLOCK, _ENDING)

    def __exit__(self, *exc):
        signal.pthread_sigmask(signal.SIG_SETMASK, self.old)


def run_one(argv: list[str], cwd: str, env: dict[str, str]) -> tuple[int | str, str]:
    proc = None
    try:
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", start_new_session=True)
        out, _ = proc.communicate(timeout=TIMEOUT_S)
        return proc.returncode, out
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        out, _ = proc.communicate()
        return "timeout", (out or "") + f"\nno answer within {TIMEOUT_S} s"
    finally:
        # A grandchild the file left running holds the copy: never past here.
        if proc is not None:
            with _Held():
                _kill_group(proc)
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()


def failing_lines(text: str, limit: int = 40) -> list[str]:
    """The lines that say what failed: any with FAIL or Error, and the lines
    indented deeper than a FAIL line, which are the check's detail (the values
    it compared). Without them a red nightly says which check failed and
    never why, as the flaky birth-time check of test_store_enroll_cli did."""
    kept: list[str] = []
    fail_indent: int | None = None
    for ln in text.splitlines():
        if not ln.strip():
            continue    # a blank line inside a check's detail (a captured output) does not end it
        indent = len(ln) - len(ln.lstrip())
        if fail_indent is not None and indent > fail_indent:
            kept.append(ln)     # also a FAIL line of a nested run: it is detail, not a new check
        elif "FAIL" in ln:
            fail_indent = indent
            kept.append(ln)
        else:
            fail_indent = None
            if "Error" in ln:
                kept.append(ln)
    return kept[:limit]


def run(tree: str, files: list[str], out=print, skip: dict[str, str] | None = None) -> int:
    # Resolved once: the in-copy check compares resolved paths, and a TMPDIR
    # reached through a link (macOS's /var) would refuse every file.
    base = os.path.realpath(tempfile.mkdtemp(prefix="stripped."))
    try:
        d, tmp = os.path.join(base, "tree"), os.path.join(base, "tmp")
        os.makedirs(d)
        os.makedirs(tmp)
        copy_tree(tree, d)
        instance_fixtures.strip_instance(d)
        absent = [f for f in files
                  if os.path.commonpath([os.path.realpath(os.path.join(d, f)), d]) != d or not os.path.isfile(os.path.join(d, f))]
        if absent:
            raise NotRunnable(f"not in the copy (ignored by git, or instance data): {', '.join(absent)}")
        make_repo(d, tree)
        env = file_env(dict(os.environ), tmp)
        failed = 0
        skip = skip or {}
        for f in files:
            code, text = run_one([sys.executable, "-B", f], d, env)
            if code == 0 and f in skip:
                failed += 1
                out(f"{f}: FAILED (listed in the skip list, but it passes: remove its line)")
            elif code == 0:
                out(f"{f}: ok")
                # A case live() skipped (OperatorAbsent, the marker ci_env sets) prints its reason and the file still
                # exits 0: without these lines a skipped operator-data check reads as one that ran and passed.
                for line in text.splitlines():
                    if line.lstrip().startswith("SKIP "):
                        out(f"    {line.strip()}")
            elif f in skip:
                out(f"{f}: red, listed — {skip[f]}")
            elif f in KNOWN_RED:
                out(f"{f}: red, deliberate — {KNOWN_RED[f]}")
            else:
                failed += 1
                out(f"{f}: FAILED (exit {code})")
                for line in failing_lines(text) or text.splitlines()[-5:]:
                    out(f"    {line}")
        return 1 if failed else 0
    finally:
        with _Held():
            shutil.rmtree(base)


def _as_exit(signum, _frame):
    raise SystemExit(128 + signum)


def main(argv: list[str]) -> int:
    skip_path = None
    rest = argv[1:]
    if "--skip-list" in rest:
        i = rest.index("--skip-list")
        if i + 1 >= len(rest):
            skip_path, rest = "", []
        else:
            skip_path = rest[i + 1]
            rest = rest[:i] + rest[i + 2:]
    if not argv or not rest or skip_path == "":
        print("usage: stripped_run.py <tree> [--skip-list <file>] <test file>...", file=sys.stderr)
        return 2
    tree = os.path.abspath(argv[0])
    try:
        top = os.path.realpath(subprocess.run(["git", "-C", tree, "rev-parse", "--show-toplevel"], capture_output=True,
                                              text=True, env=git_env.git_env(ci_env(dict(os.environ))),
                                              timeout=30, check=True).stdout.strip())
    except (OSError, subprocess.SubprocessError):
        print(f"stripped_run: {tree} is not a git work tree", file=sys.stderr)
        return 2
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, _as_exit)
    try:
        skip = read_skip_list(top, skip_path) if skip_path else None
        return run(top, [in_tree(top, f) for f in rest], skip=skip)
    except NotRunnable as e:
        print(f"stripped_run: {e}", file=sys.stderr)
        return 2
    except (OSError, subprocess.SubprocessError) as e:
        print(f"stripped_run: the stripped copy could not be made or removed: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
