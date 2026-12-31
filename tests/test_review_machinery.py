#!/usr/bin/env python3
"""review_brief.REVIEW_MACHINERY and the engine a brief records (agent-fabric ADR-065 §5 rule 8): the path set
covers every module that renders, posts or counts a review, and engine_state / engine_problem read a control plane's
commit as the brief, post-review and gate 4d rely on. Plain script: prints ok/FAIL, exit 1 on any failure.

The rule leaves .gitattributes, .gitignore and .gitmodules out of the set because the review server's git ignores
them: tests/test_review_mcp.py holds that (`--attr-source` at the empty tree, `core.attributesFile` and
`core.excludesFile` at /dev/null, in gittools.git_argv), so it is not held a second time here."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile

from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
scrub_process_env()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric", "guards"))
import arm_closure_boundary as closure_guard  # noqa: E402 — the closure CI's authority step computes too
import review_brief as rb  # noqa: E402
from github import review_coverage  # noqa: E402

FABRIC = "tools/fabric/"
# Where a module that decides a review lives by its name: what the set must hold whatever is added there.
REVIEW_DIRS = (FABRIC + "review_mcp/", FABRIC + "github/review_status/")

# REVIEW_MACHINERY as ADR-065 §5 rule 8 decides it, written out: the closure check below finds only modules named
# review*, so post_review, arm*, pr_gate*, pr_review_status, gh, evidence and roots are held by this list alone.
EXPECTED = (
    "bin/fabric-review",
    "bin/fabric-review-mcp",
    FABRIC + "review_brief.py",
    FABRIC + "review_card.py",
    FABRIC + "review_cli.py",
    FABRIC + "review_codex.py",
    FABRIC + "review_gateway.py",
    FABRIC + "review_lines.py",
    FABRIC + "review_rounds.py",
    FABRIC + "review_mcp/",
    "runtime/claude-code/agents/code-review.md",
    "runtime/claude-code/review/",
    "runtime/claude-code/hooks/review-bash-guard.py",
    FABRIC + "install_agent_files.py",
    "runtime/mcp/fabric-review/",
    "runtime/mcp/stdio_entry.py",
    FABRIC + "github/post_review.py",
    FABRIC + "github/review_checkpoint.py",
    FABRIC + "github/review_coverage.py",
    FABRIC + "github/review_observations.py",
    FABRIC + "github/review_posters.py",
    FABRIC + "github/arm_findings.py",
    FABRIC + "github/arm.py",
    FABRIC + "github/arm_policy.py",
    FABRIC + "github/arm_rules.py",
    FABRIC + "github/pr_gate.py",
    FABRIC + "github/pr_gate_base.py",
    FABRIC + "github/pr_review_status.py",
    FABRIC + "github/review_status/",
    FABRIC + "errors.py",
    FABRIC + "gh.py",
    FABRIC + "github/evidence.py",
    FABRIC + "roots.py",
)


def deciding(closure: set[str]) -> list[str]:
    """The modules of `closure` that render, post or count a review by where they live: under tools/fabric/, a name
    starting with review, or a module of review_mcp/ or review_status/."""
    return sorted(f for f in closure if f.startswith(FABRIC) and (os.path.basename(f).startswith("review")
                                                                  or f.startswith(REVIEW_DIRS)))


def uncovered(closure: set[str], machinery: tuple[str, ...]) -> list[str]:
    saved = rb.REVIEW_MACHINERY
    rb.REVIEW_MACHINERY = machinery
    try:
        return [f for f in deciding(closure) if not rb.touches_machinery([f])]
    finally:
        rb.REVIEW_MACHINERY = saved


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + str(detail).replace("\n", "\n      "))
        fails += not good

    print("every path of the set is in the tree, a directory where it ends in /")
    for m in rb.REVIEW_MACHINERY:
        path = os.path.join(ROOT, m)
        check(m, os.path.isdir(path) if m.endswith("/") else os.path.isfile(path))

    print("the set is the one this test names: a path dropped from it, or added, is a decision made here too")
    check("REVIEW_MACHINERY is EXPECTED, in order", rb.REVIEW_MACHINERY == EXPECTED,
          {"missing": [m for m in EXPECTED if m not in rb.REVIEW_MACHINERY],
           "added": [m for m in rb.REVIEW_MACHINERY if m not in EXPECTED]})

    print("the set holds every module that renders, posts or counts a review")
    closure = closure_guard.closure(ROOT)
    # arm.py's closure holds post_review's and review_brief's, since arm imports both: one walk, the guard's.
    for entry in (FABRIC + "github/post_review.py", FABRIC + "review_brief.py", FABRIC + "github/arm.py"):
        check(f"{entry} is in arm.py's import closure", entry in closure)
    found = deciding(closure)
    check("the closure has review modules to judge", len(found) >= 10, found)
    missing = uncovered(closure, rb.REVIEW_MACHINERY)
    check("each is in REVIEW_MACHINERY", not missing, missing)
    narrowed = tuple(m for m in rb.REVIEW_MACHINERY if m != FABRIC + "review_mcp/")
    check("control: the set without review_mcp/ leaves its modules out",
          any(f.startswith(FABRIC + "review_mcp/") for f in uncovered(closure, narrowed)), uncovered(closure, narrowed))

    print("touches_machinery")
    for label, paths, want in (
        ("an exact file", ["docs/x.md", "tools/fabric/github/arm.py"], True),
        ("a file under a directory entry", ["runtime/claude-code/review/lenses/general.md"], True),
        ("the server's registration", ["runtime/mcp/fabric-review/install.py"], True),
        ("no path", [], False),
        ("a sibling whose name starts like an entry", ["bin/fabric-review-calibration"], False),
        ("a directory whose name starts like one", ["tools/fabric/review_mcpx/a.py"], False),
        ("a module of the same name elsewhere", ["vendor/tools/fabric/errors.py"], False),
        ("a None from an unrenamed file's previous name", [None, "README.md"], False),
    ):
        check(f"{label}: {want}", rb.touches_machinery(paths) is want)

    print("the marker's engine= takes what the brief writes")
    sha = "a" * 40
    for value in (sha, sha + rb.DIRTY, rb.ENGINE_UNKNOWN, None):
        line = review_coverage.format_marker("b" * 40, "c" * 40, "d" * 40, "e" * 64, value)
        got = review_coverage.parse_marker(line + "\nbody")
        check(f"{value}: written and read back", got is not None and got.engine == value
              and (value is None or rb.ENGINE_RE.fullmatch(value)), line)
    old = f"<!-- agent-fabric-review v2 base={'b' * 40} head={'c' * 40} card={'d' * 40} config={'e' * 64} -->"
    check("a marker without engine= reads, engine None, and is written back byte for byte",
          review_coverage.parse_marker(old) is not None and review_coverage.parse_marker(old).line() == old)
    for bad in ("a" * 12, sha + "-clean", "UNKNOWN", ""):
        try:
            review_coverage.format_marker("b" * 40, "c" * 40, "d" * 40, "e" * 64, bad)
            check(f"{bad!r}: refused", False)
        except review_coverage.CoverageError:
            check(f"{bad!r}: refused", not rb.ENGINE_RE.fullmatch(bad))

    with tempfile.TemporaryDirectory() as tmp:
        env = git_env()

        def git(repo: str, *args: str) -> str:
            return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True, env=env,
                                  timeout=60).stdout.strip()

        def write(repo: str, rel: str, text: str) -> None:
            os.makedirs(os.path.dirname(os.path.join(repo, rel)), exist_ok=True)
            with open(os.path.join(repo, rel), "w", encoding="utf-8") as fh:
                fh.write(text)

        print("engine_state: the root's commit, -dirty when a machinery path differs, unknown when git cannot say")

        def state(r: str) -> str:
            """engine_state of a scratch root as the code running from it would stamp it."""
            return rb.engine_state(r, code_root=r)

        origin = os.path.join(tmp, "origin")
        os.makedirs(origin)
        git(origin, "init", "-q", "-b", "main")
        for rel in ("tools/fabric/review_brief.py", "tools/fabric/review_mcp/server.py", "README.md"):
            write(origin, rel, "x\n")
        git(origin, "add", "-A")
        git(origin, "commit", "-q", "-m", "c0")
        c0 = git(origin, "rev-parse", "HEAD")
        root = os.path.join(tmp, "root")
        git(tmp, "clone", "-q", origin, root)
        check("a clean root: its HEAD", state(root) == c0, state(root))
        write(root, "README.md", "y\n")
        write(root, "notes/new.txt", "n\n")
        check("a change outside the set: still clean", state(root) == c0, state(root))
        write(root, "tools/fabric/review_brief.py", "edited\n")
        check("an edited machinery file: dirty", state(root) == c0 + rb.DIRTY, state(root))
        git(root, "add", "tools/fabric/review_brief.py")
        check("the same change staged: dirty", state(root) == c0 + rb.DIRTY)
        git(root, "checkout", "-q", "HEAD", "--", "tools/fabric/review_brief.py")
        check("restored: clean again", state(root) == c0, state(root))
        write(root, "tools/fabric/review_mcp/extra.py", "planted\n")
        check("an untracked file under a machinery directory: dirty", state(root) == c0 + rb.DIRTY)
        os.remove(os.path.join(root, "tools/fabric/review_mcp/extra.py"))
        check("a clean root that is not the running code: unknown", rb.engine_state(root) == rb.ENGINE_UNKNOWN,
              rb.engine_state(root))
        check("…nor when named as another code root", rb.engine_state(root, code_root=ROOT) == rb.ENGINE_UNKNOWN)
        check("not a git checkout: unknown", state(os.path.join(tmp, "nowhere")) == rb.ENGINE_UNKNOWN)
        check("a directory inside a checkout, not its top: unknown",
              state(os.path.join(root, "tools")) == rb.ENGINE_UNKNOWN)

        print("engine_problem: a clean commit that the engine root's origin default branch contains, and nothing else")
        check("the commit on origin/main: no problem", rb.engine_problem(c0, root=root) == "",
              rb.engine_problem(c0, root=root))
        git(root, "commit", "-q", "-am", "local")
        c1 = git(root, "rev-parse", "HEAD")
        p = rb.engine_problem(c1, root=root)
        check("a commit on a local main that origin has not: not an ancestor of origin/main, naming the engine root",
              f"not an ancestor of origin/main in {root}" in p, p)
        for label, value, says in (("no engine", None, "names no engine"), ("unknown", rb.ENGINE_UNKNOWN, "unknown"),
                                   ("dirty", c0 + rb.DIRTY, "dirty"), ("not a sha", "main", "not a commit"),
                                   ("a sha this clone lacks", "f" * 40, "not an ancestor")):
            p = rb.engine_problem(value, root=root)
            check(f"{label}: refused, saying {says!r}", says in p, p)
        lone = os.path.join(tmp, "lone")
        os.makedirs(lone)
        git(lone, "init", "-q", "-b", "main")
        write(lone, "a", "a\n")
        git(lone, "add", "-A")
        git(lone, "commit", "-q", "-m", "a")
        p = rb.engine_problem(git(lone, "rev-parse", "HEAD"), root=lone)
        check("an engine root with no origin, no fallback: its local main does not stand in", "cannot be found" in p, p)
        check("…the engine's commit, checked in the engine root whatever the PR's clone (another repository's)",
              rb.engine_problem(c0, fallback=lone, root=root) == "", rb.engine_problem(c0, fallback=lone, root=root))
        # A PR clone of another repository has an origin/main of its own, which never holds the engine: were it asked
        # before the engine root, this would refuse. `lone` above has no origin, so it cannot tell the order.
        other = os.path.join(tmp, "other-origin")
        os.makedirs(other)
        git(other, "init", "-q", "-b", "main")
        write(other, "b", "b\n")
        git(other, "add", "-A")
        git(other, "commit", "-q", "-m", "b")
        other_clone = os.path.join(tmp, "other-clone")
        git(tmp, "clone", "-q", other, other_clone)
        p = rb.engine_problem(c0, fallback=other_clone, root=root)
        check("…the engine root answers before a PR clone that has a default branch of its own", p == "", p)
        check("…a refusal the engine root gives names the engine root, not the PR's clone",
              f"in {root}" in rb.engine_problem(c1, fallback=lone, root=root))
        check("an engine root whose default branch cannot be found: the PR's clone answers",
              rb.engine_problem(c0, fallback=root, root=lone) == "", rb.engine_problem(c0, fallback=root, root=lone))
        p = rb.engine_problem(c1, fallback=root, root=lone)
        check("…and a refusal names that clone", f"not an ancestor of origin/main in {root}" in p, p)
        p = rb.engine_problem(c0, fallback=lone, root=lone)
        check("neither has it: unknown, never passed, naming both", "cannot be found in the engine root" in p
              and f"nor in the PR's clone {lone}" in p, p)
        saved_git = rb._git

        def failing_merge_base(repo: str, *args: str):
            if args[:1] == ("merge-base",):
                raise OSError("git vanished")
            return saved_git(repo, *args)

        rb._git = failing_merge_base
        try:
            p = rb.engine_problem(c0, root=root)
        finally:
            rb._git = saved_git
        check("git failing on the ancestry question: refused, saying git could not say, and where",
              f"git could not say in {root} whether its engine {c0[:12]} is on origin/main" in p, p)
        p = rb.engine_problem(c0, root=os.path.join(tmp, "nowhere"))
        check("an engine root that is no directory, no fallback: unknown, never passed", "cannot be found" in p, p)

    print("FAILED" if fails else "all ok")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
