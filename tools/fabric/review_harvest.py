#!/usr/bin/env python3
"""tools/fabric/review_harvest.py — the harvester of ADR-066 §5 rule 7's real defects: finds a range that a later
fix's test proves defective, proves it by code, pins it, and prepares its blind review. Standard library only
(git through argument lists, gh through gh.py, test runs through process.run_bounded).

A HARVESTED DEFECT is a range `base..head` of a public managed repository and a fix commit F such that
  - F adds or changes a test, and F is no ancestor of `head`;
  - that test, laid over `head`'s tree, fails, and on F's tree passes (both exit codes recorded);
  - blame at F's parent attributes every old line F changes outside its tests to a commit of base..head.
Anything that does not prove is dropped and its reason counted; a dropped candidate is never a weaker pin.

CONTRACT.
  fabric-review-harvest scan   --repo OWNER/NAME --clone DIR --pr N [--tip REF]
  fabric-review-harvest prove  --repo OWNER/NAME --clone DIR --base SHA --head SHA --fix SHA --origin O --test-cmd J
  fabric-review-harvest pin    (prove's flags) [--defects DIR]
  fabric-review-harvest run    --repo OWNER/NAME --clone DIR --pr N --test-cmd J [--tip REF] [--defects DIR]
  fabric-review-harvest replay ID --clone DIR --out DIR [--defects DIR]

  --clone     a clone of the repository holding the full history (read only: nothing is written into it).
  --origin    `raised` (an Answers: commit of the PR answering a review round: the review raised it before
              merge) or `fixed-after` (a fix on the default branch after the merge: chosen for being missed).
  --test-cmd  a JSON array, the test's argv; the element `{test_files}` expands in place to the test files the fix
              added or changed. Run with a minimal environment in a copy of the tree, never through a shell.
  scan        prints one JSON candidate per line (repo, base, head, fix, origin); proves nothing.
  prove       prints the proof as JSON, or `dropped: <reason>` on stderr and exit 1.
  pin         prove, then writes tests/review-calibration/defects/h-<fix12>/defect.json (refuses to overwrite).
              The repository must be public: a private one's defects are not pinned in a public tree.
  run         scan, then pin every candidate that proves; prints the pinned ids, the ids already pinned by an earlier
              run, and the drop reasons counted (also before it exits 1 on a refusal, so a retry knows where it stands).
              The repository must be in projects/registry.json: rule 7 harvests managed repositories only.
  replay      builds OUT/clone, holding `head` and nothing past it, on a branch `main`, and OUT/request.yaml, a
              review request that names no PR; verifies the clone before it reports success (rule 7: no fix, label,
              earlier review or finding may reach the reviewer). The review is dispatched from a session started in
              OUT/clone, since the review tools read only the session's clone (review_brief's repository check).

EXIT STATUS. 0 done; 1 a refusal or a dropped candidate, named on stderr, one line, no traceback; 2 usage.

KNOWN LIMITS (each a decision of the rule's owner, not of this code): a fix that only adds lines has no old line to
blame and is dropped as `no-blamable-line` (a fix that also rewrites lines is judged by those lines); the tree a test runs in is `git`'s files without history, so a test that
reads history is dropped as a failure on the fix tree; a test that fails on head for a reason other than the defect
(a collection error) proves what the exit code proves and no more, which is why both exit codes are recorded.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import gh  # noqa: E402
import process  # noqa: E402
import review_calibration as rc  # noqa: E402
from github import review_coverage  # noqa: E402

SHA = re.compile(r"[0-9a-f]{40}")
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@")
BLAME_HEADER = re.compile(r"([0-9a-f]{40}) \d+ \d+(?: (\d+))?")
TEST_NAME = re.compile(r"(^|/)(tests?|__tests__)/|(^|/)test_[^/]*$|_tests?\.[A-Za-z0-9]+$|\.(test|spec)\.[A-Za-z0-9]+$")
GIT_TIMEOUT_S = 120
TEST_TIMEOUT_S = 600
DROP_REASONS = ("fix-is-merge", "fix-has-no-test", "fix-no-code-change", "fix-not-after-head", "base-not-ancestor",
                "no-blamable-line", "line-outside-range", "test-passes-on-head", "test-fails-on-fix",
                "test-timeout", "test-command-missing", "no-review-round")
ORIGINS = rc.HARVEST_ORIGINS


class Dropped(Exception):
    """A candidate that does not prove; `reason` is one of DROP_REASONS and is what is counted."""

    def __init__(self, reason: str, detail: str = ""):
        assert reason in DROP_REASONS, reason
        super().__init__(f"{reason}{': ' + detail if detail else ''}")
        self.reason = reason


@dataclasses.dataclass(frozen=True)
class Candidate:
    repo: str
    base: str
    head: str
    fix: str
    origin: str

    def as_json(self) -> dict:
        return dataclasses.asdict(self)


@dataclasses.dataclass(frozen=True)
class Proof:
    test_files: tuple[str, ...]
    head_exit: int
    fix_exit: int
    blamed: dict[str, int]       # commit of the range -> lines of the fix's parent it is blamed for


# ---------------------------------------------------------------- git

def _git_env() -> dict[str, str]:
    # No user or system configuration: blame and diff must read the same on every host.
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C", "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}


def _verb(args: tuple[str, ...]) -> str:
    """The git subcommand in `args`, past leading `-c name=value` pairs: a refusal names it, never `-c`."""
    rest = list(args)
    while len(rest) > 1 and rest[0] == "-c":
        rest = rest[2:]
    return rest[0] if rest else "?"


def git(repo: str, *args: str, env: dict[str, str] | None = None, ok: tuple[int, ...] = (0,),
        want_status: bool = False) -> bytes | int:
    """The command's stdout, or with `want_status` its exit status among `ok`; any other status, a timeout or a
    missing git is a Refused, never a traceback."""
    try:
        done = process.run_bounded(["git", "-C", repo, *args], timeout=GIT_TIMEOUT_S, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**_git_env(), **(env or {})},
                                   label="review-harvest")
    except FileNotFoundError:
        raise rc.Refused("git is not installed") from None
    except subprocess.TimeoutExpired:
        raise rc.Refused(f"git {_verb(args)} did not finish in {GIT_TIMEOUT_S} s") from None
    if done.returncode not in ok:
        raise rc.Refused(f"git {_verb(args)} failed: {done.stderr.decode(errors='replace').strip().splitlines()[-1:] or '?'}")
    return done.returncode if want_status else done.stdout


# The diff and blame settings a clone's own .git/config could change: blame and diff must pick the same lines on every
# host (a blame under patience attributed a line the myers one puts before base).
DIFF_PINS = ("-c", "diff.algorithm=myers", "-c", "diff.indentHeuristic=true", "-c", "diff.interHunkContext=0")


def _path(raw: bytes) -> str:
    return os.fsdecode(raw)


def is_ancestor(repo: str, older: str, newer: str) -> bool:
    return git(repo, "merge-base", "--is-ancestor", older, newer, ok=(0, 1), want_status=True) == 0


def check_sha(name: str, value: str) -> str:
    if not SHA.fullmatch(value):
        raise rc.Refused(f"{name} must be a full 40-hex commit sha, not {value!r}")
    return value


def is_test_path(path: str) -> bool:
    return bool(TEST_NAME.search(path))


def changed_files(repo: str, parent: str, fix: str) -> list[tuple[str, str]]:
    """(status, path) of every file the fix touches, renames shown as a delete and an add so that each old line
    is blamed under the name it had."""
    raw = git(repo, "diff", "--raw", "-z", "--no-renames", "--no-abbrev", parent, fix).split(b"\0")
    out = []
    for meta, path in zip(raw[0::2], raw[1::2]):
        out.append((meta.split()[-1].decode(), _path(path)))
    return out


def old_ranges(repo: str, parent: str, fix: str, path: str) -> list[tuple[int, int]]:
    """The old-side line ranges (first, count) the fix removes or rewrites in one file; a hunk that only adds has none."""
    diff = git(repo, *DIFF_PINS, "diff", "-U0", "--no-renames", "--no-color", "--text", "--no-ext-diff", "--no-textconv",
              parent, fix, "--", path)
    ranges = []
    for line in diff.decode("utf-8", "surrogateescape").split("\n"):
        m = HUNK.match(line)
        if m:
            first, count = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            if count:
                ranges.append((first, count))
    return ranges


def blame_commits(repo: str, parent: str, path: str, first: int, count: int) -> list[str]:
    out = git(repo, *DIFF_PINS, "blame", "--ignore-revs-file=", "--no-textconv", "--porcelain", "-L", f"{first},{first + count - 1}", parent, "--", path)
    # Porcelain gives every line its own `sha orig final` header; only the first line of a run adds the run's length
    # to it. Counting headers, not summing that length, is what keeps a run of N lines at N (a sum answered 2N-1).
    shas = [m.group(1) for line in out.decode("utf-8", "surrogateescape").split("\n") if (m := BLAME_HEADER.fullmatch(line))]
    if len(shas) != count:
        raise rc.Refused(f"blame of {path} lines {first}+{count} at {parent[:12]} answered {len(shas)} lines")
    return shas


# ---------------------------------------------------------------- proof

def attribute(repo: str, cand: Candidate, parent: str, code_files: list[tuple[str, str]]) -> dict[str, int]:
    """Blame at the fix's parent for every old line the fix changes outside the tests; Dropped unless each lies in
    base..head. A line of a commit before `base`, or after `head`, is the evidence that the range did not cause it."""
    in_range = set(git(repo, "rev-list", f"{cand.base}..{cand.head}").decode().split())
    blamed: dict[str, int] = {}
    for status, path in code_files:
        if status == "A":
            continue
        # Rule 7: the lines that count are the lines of head the fix removes or rewrites; a hunk that only adds
        # has none, and a fix with none at all is not harvested (below).
        ranges = old_ranges(repo, parent, cand.fix, path)
        for first, count in ranges:
            for sha in blame_commits(repo, parent, path, first, count):
                if sha not in in_range:
                    raise Dropped("line-outside-range", f"{path}:{first} is blamed on {sha[:12]}")
                blamed[sha] = blamed.get(sha, 0) + 1
    if not blamed:
        raise Dropped("no-blamable-line", "no old line to blame")
    return blamed


def materialize(repo: str, rev: str, dest: str) -> None:
    """`rev`'s files in `dest`, through a throwaway index so the clone's own index and tree stay as found."""
    gitdir = git(repo, "rev-parse", "--absolute-git-dir").decode().strip()
    with tempfile.TemporaryDirectory(prefix="harvest-index-") as scratch:
        env = {"GIT_INDEX_FILE": os.path.join(scratch, "index")}
        git(repo, "read-tree", rev, env=env)
        git(gitdir, "checkout-index", "-a", "-f", f"--prefix={dest.rstrip('/')}/", env={**env, "GIT_WORK_TREE": "."})


def overlay(repo: str, fix: str, tree: str, files: list[str]) -> None:
    for path in files:
        target = os.path.join(tree, path)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.islink(target):
            os.unlink(target)
        with open(target, "wb") as f:
            f.write(git(repo, "show", f"{fix}:{path}"))
        # The head run must execute the test as the fix run does: a script the fix adds with its exec bit and
        # the head tree holds without it would be refused as a command that cannot run, not run and failed.
        mode = git(repo, "ls-tree", fix, "--", path).split(b" ", 1)[0]
        os.chmod(target, 0o755 if mode == b"100755" else 0o644)


def run_test(argv: list[str], tree: str, files: list[str], timeout: float) -> int:
    cmd = [a for item in argv for a in (files if item == "{test_files}" else [item])]
    home = tempfile.mkdtemp(prefix="harvest-home-")
    try:
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": home, "TMPDIR": home, "LC_ALL": "C.UTF-8",
               "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            done = process.run_bounded(cmd, timeout=timeout, cwd=tree, env=env, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, label="review-harvest")
        except FileNotFoundError:
            raise Dropped("test-command-missing", cmd[0]) from None
        except OSError as e:
            # A command that exists but cannot run (a bad interpreter line, not a binary) is the invoker's fault:
            # overlay gives the head tree the fix's own modes, so no candidate's tree explains it.
            raise rc.Refused(f"test command {cmd[0]} cannot be run: {e.strerror or e}") from None
        except subprocess.TimeoutExpired:
            raise Dropped("test-timeout", f"{timeout:g} s") from None
        return done.returncode
    finally:
        shutil.rmtree(home, ignore_errors=True)


def prove(repo: str, cand: Candidate, test_cmd: list[str], timeout: float = TEST_TIMEOUT_S) -> Proof:
    for name in ("base", "head", "fix"):
        check_sha(name, getattr(cand, name))
    parents = git(repo, "rev-list", "--parents", "-n", "1", cand.fix).decode().split()[1:]
    if len(parents) != 1:
        raise Dropped("fix-is-merge", f"{len(parents)} parents")
    parent = parents[0]
    if not is_ancestor(repo, cand.base, cand.head):
        raise Dropped("base-not-ancestor")
    if is_ancestor(repo, cand.fix, cand.head):
        raise Dropped("fix-not-after-head")
    files = changed_files(repo, parent, cand.fix)
    tests = sorted(p for s, p in files if is_test_path(p) and s in ("A", "M"))
    if not tests:
        raise Dropped("fix-has-no-test")
    code = [(s, p) for s, p in files if not is_test_path(p)]
    if not code:
        raise Dropped("fix-no-code-change")
    blamed = attribute(repo, cand, parent, code)
    with tempfile.TemporaryDirectory(prefix="harvest-tree-") as scratch:
        head_tree, fix_tree = os.path.join(scratch, "head"), os.path.join(scratch, "fix")
        materialize(repo, cand.head, head_tree)
        overlay(repo, cand.fix, head_tree, tests)
        materialize(repo, cand.fix, fix_tree)
        fix_exit = run_test(test_cmd, fix_tree, tests, timeout)
        if fix_exit != 0:
            raise Dropped("test-fails-on-fix", f"exit {fix_exit}")
        head_exit = run_test(test_cmd, head_tree, tests, timeout)
        if head_exit == 0:
            raise Dropped("test-passes-on-head")
    return Proof(tuple(tests), head_exit, fix_exit, blamed)


# ---------------------------------------------------------------- pin

def defect_id(fix: str) -> str:
    return rc.HARVEST_PREFIX + fix[:12]


def pin_record(cand: Candidate, proof: Proof, test_cmd: list[str]) -> dict:
    ident = defect_id(cand.fix)
    return {"id": ident, "kind": "harvested", "repo": cand.repo, "base": cand.base, "head": cand.head,
            "fix": cand.fix, "origin": cand.origin, "test_cmd": test_cmd, "test_files": list(proof.test_files),
            "head_exit": proof.head_exit, "fix_exit": proof.fix_exit,
            "blamed": dict(sorted(proof.blamed.items()))}


def read_record(defects: str, ident: str) -> dict:
    path = os.path.join(defects, ident, "defect.json")
    try:
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
    except (OSError, ValueError) as e:
        raise rc.Refused(f"{path} cannot be read: {e}") from None
    if not isinstance(rec, dict):
        raise rc.Refused(f"{path} is not a JSON object")
    return rec


def write_pin(defects: str, rec: dict) -> str:
    directory = os.path.join(defects, rec["id"])
    os.makedirs(defects, exist_ok=True)
    try:
        os.mkdir(directory)
    except FileExistsError:
        raise rc.Refused(f"{directory} exists; a pinned defect is never overwritten") from None
    path = os.path.join(directory, "defect.json")
    with open(path, "x", encoding="utf-8") as f:
        f.write(json.dumps(rec, indent=2, sort_keys=True) + "\n")
    return path


def managed_repos() -> list[str]:
    import results  # lazy: the registry reader pulls in the operator-tree roots
    try:
        return [r.lower() for r in results.registered_repos()]
    except (OSError, ValueError) as e:
        raise rc.Refused(f"the projects registry cannot be read ({e}); a managed repository is unknown, so nothing is pinned") from None


def require_managed(repo: str) -> None:
    if repo not in managed_repos():
        raise rc.Refused(f"{repo} is not a managed repository (projects/registry.json); its defects are not pinned")


def require_public(repo: str) -> None:
    try:
        info = gh.api(f"repos/{repo}")
    except gh.GhError as e:
        raise rc.Refused(f"{repo}: visibility cannot be read, so it is not pinned: {e}") from None
    if not isinstance(info, dict) or info.get("private") is not False:
        raise rc.Refused(f"{repo} is not a public repository; its defects are not pinned in this tree")


# ---------------------------------------------------------------- scan

def _trailer_answers(message: str) -> bool:
    return any(line.startswith("Answers:") for line in message.split("\n"))


def scan(repo: str, clone: str, pr: int, tip: str) -> tuple[list[Candidate], int]:
    """The candidates, and how many `Answers:` commits matched no review round (counted by `run` as `no-review-round`)."""
    view = gh.pr_view(pr, ["headRefOid", "mergeCommit", "commits", "reviews", "state"], repo=repo)
    if view.get("state") != "MERGED" or not (view.get("mergeCommit") or {}).get("oid"):
        raise rc.Refused(f"{repo}#{pr} is not merged: a harvested defect is read from a finished history")
    merged = view["mergeCommit"]["oid"]
    final_head = check_sha("headRefOid", view["headRefOid"])
    base = git(clone, "merge-base", final_head, f"{merged}^1").decode().strip()
    out: list[Candidate] = []
    unmatched = 0
    rounds = []
    for review in view.get("reviews") or []:
        marker = review_coverage.parse_marker(review.get("body") or "")
        if marker is not None and marker.base == base:
            rounds.append(marker.head)
    for commit in view.get("commits") or []:
        message = f"{commit.get('messageHeadline', '')}\n{commit.get('messageBody', '')}"
        if not _trailer_answers(message):
            continue
        fix = commit["oid"]
        before = git(clone, "rev-parse", f"{fix}^").decode().strip()
        seen = [h for h in rounds if is_ancestor(clone, h, before)]
        if seen:
            latest = max(seen, key=lambda h: int(git(clone, "rev-list", "--count", h).decode()))
            out.append(Candidate(repo, base, latest, fix, "raised"))
        else:
            unmatched += 1
    after = git(clone, "rev-list", "--no-merges", "--reverse", f"{merged}..{tip}").decode().split()
    for fix in after:
        out.append(Candidate(repo, base, final_head, fix, "fixed-after"))
    return out, unmatched


# ---------------------------------------------------------------- replay

def verify_replay(clone: str, head: str, fix: str) -> None:
    """Refuse a clone from which the fix, or anything past `head`, can be read: the reviewer's tools resolve any
    revision the clone holds (review_log, review_show), so what is not there cannot reach it."""
    if os.path.exists(os.path.join(clone, ".git", "objects", "info", "alternates")):
        raise rc.Refused("the replay clone borrows objects through alternates")
    if _has_object(clone, fix):
        raise rc.Refused(f"the replay clone holds the fix commit {fix[:12]}")
    refs = git(clone, "for-each-ref", "--format=%(refname) %(objectname)").decode().split("\n")
    refs = [r for r in refs if r]
    if refs != [f"refs/heads/main {head}"]:
        raise rc.Refused(f"the replay clone's refs are {refs}, not the one branch at head")
    if git(clone, "config", "--get-regexp", r"^remote\.", ok=(0, 1)).strip():
        raise rc.Refused("the replay clone has a remote configured")
    allowed = set(git(clone, "rev-list", head).decode().split())
    listing = git(clone, "cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objecttype)").decode()
    for line in listing.split("\n"):
        if line.endswith(" commit") and line.split()[0] not in allowed:
            raise rc.Refused(f"the replay clone holds commit {line.split()[0][:12]}, which is not an ancestor of head")


def _has_object(clone: str, sha: str) -> bool:
    return git(clone, "cat-file", "-e", sha, ok=(0, 1), want_status=True) == 0


REQUEST = """mode: review
repository: {clone}
range: {base}..{head}
objective: Review the change in this range for defects that tests or callers would expose.
"""


def make_replay(source: str, pin: rc.Pin, out: str) -> str:
    """OUT/clone holds `head` and its history and no object past it; OUT/request.yaml is a brief request that names
    no PR, no fix, no label and no earlier review. The request is outside the clone the reviewer reads."""
    # Absolute: git runs in the new clone, where a relative source would name the clone itself.
    source = os.path.realpath(source)
    out = os.path.abspath(out)
    # The request carries the clone's path into the brief: a path that names the pin or the harvest would tell the
    # reviewer what the rule keeps from it.
    leaks = [w for w in (pin.id, (pin.fix or "")[:12], "harvest", "defect") if w and w in out.lower()]
    if leaks:
        raise rc.Refused(f"the replay directory's path holds {leaks[0]!r}, which would reach the reviewer in the brief")
    clone = os.path.join(out, "clone")
    if os.path.exists(out) and os.listdir(out):
        raise rc.Refused(f"{out} is not empty")
    made = not os.path.exists(out)
    os.makedirs(clone, exist_ok=True)
    try:
        git(clone, "init", "--quiet", "--template=")
        git(clone, "-c", "uploadpack.allowAnySHA1InWant=true", "fetch", "--quiet", "--no-tags", source, pin.head)
        git(clone, "update-ref", "refs/heads/main", pin.head)
        git(clone, "symbolic-ref", "HEAD", "refs/heads/main")
        git(clone, "checkout", "--quiet", "--force", "main")
        for leftover in ("FETCH_HEAD", "ORIG_HEAD"):
            try:
                os.unlink(os.path.join(clone, ".git", leftover))
            except FileNotFoundError:
                pass
        shutil.rmtree(os.path.join(clone, ".git", "logs"), ignore_errors=True)
        verify_replay(clone, pin.head, pin.fix)
    except BaseException:
        # A failed replay leaves nothing a retry would refuse as "not empty", and no half-built clone to be read.
        shutil.rmtree(out if made else clone, ignore_errors=True)
        raise
    request = os.path.join(out, "request.yaml")
    with open(request, "w", encoding="utf-8") as f:
        f.write(REQUEST.format(clone=clone, base=pin.base, head=pin.head))
    return request


# ---------------------------------------------------------------- command line

def _test_cmd(text: str) -> list[str]:
    try:
        value = json.loads(text)
    except ValueError:
        raise argparse.ArgumentTypeError("not JSON") from None
    if not (isinstance(value, list) and value and all(isinstance(a, str) and a for a in value)):
        raise argparse.ArgumentTypeError("must be a non-empty JSON array of non-empty strings")
    if "{test_files}" not in value:
        raise argparse.ArgumentTypeError("must hold the element {test_files}, or the test it runs is not the fix's")
    return value


def main(argv: list[str] | None = None, out=None) -> int:
    out = out or sys.stdout
    parser = argparse.ArgumentParser(prog="fabric-review-harvest", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p, fix=True):
        p.add_argument("--repo", required=True)
        p.add_argument("--clone", required=True)
        if fix:
            for name in ("base", "head", "fix"):
                p.add_argument(f"--{name}", required=True)
            p.add_argument("--origin", required=True, choices=ORIGINS)
            p.add_argument("--test-cmd", required=True, type=_test_cmd)
            p.add_argument("--timeout", type=float, default=TEST_TIMEOUT_S)

    p = sub.add_parser("scan")
    common(p, fix=False)
    p.add_argument("--pr", required=True, type=int)
    p.add_argument("--tip", default="origin/main")
    p = sub.add_parser("prove")
    common(p)
    p = sub.add_parser("pin")
    common(p)
    p.add_argument("--defects", default=rc.DEFECTS)
    p = sub.add_parser("run")
    common(p, fix=False)
    p.add_argument("--pr", required=True, type=int)
    p.add_argument("--tip", default="origin/main")
    p.add_argument("--test-cmd", required=True, type=_test_cmd)
    p.add_argument("--timeout", type=float, default=TEST_TIMEOUT_S)
    p.add_argument("--defects", default=rc.DEFECTS)
    p = sub.add_parser("replay")
    p.add_argument("id")
    p.add_argument("--clone", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--defects", default=rc.DEFECTS)
    args = parser.parse_args(argv)
    try:
        if args.command == "replay":
            pin = rc.read_pins(args.defects).get(args.id)
            if pin is None:
                raise rc.Refused(f"no pinned defect {args.id} under {args.defects}")
            if pin.kind != "harvested":
                raise rc.Refused(f"{args.id} is a planted defect; replay builds harvested ones")
            print(make_replay(args.clone, pin, args.out), file=out)
            return 0
        args.repo = args.repo.lower()
        if not rc.REPO.fullmatch(args.repo):
            raise rc.Refused("--repo is lowercase owner/name")
        if args.command == "scan":
            cands, unmatched = scan(args.repo, args.clone, args.pr, args.tip)
            for cand in cands:
                print(json.dumps(cand.as_json(), sort_keys=True), file=out)
            if unmatched:
                print(f"fabric-review-harvest: {unmatched} Answers: commit(s) matched no review round (no-review-round)", file=sys.stderr)
            return 0
        if args.command == "run":
            require_managed(args.repo)
            require_public(args.repo)
            pinned, existing, dropped = [], [], {}
            cands, unmatched = scan(args.repo, args.clone, args.pr, args.tip)
            if unmatched:
                dropped["no-review-round"] = unmatched

            def summary() -> str:
                return json.dumps({"pinned": pinned, "already-pinned": existing,
                                   "dropped": dict(sorted(dropped.items()))}, sort_keys=True)
            for cand in cands:
                try:
                    proof = prove(args.clone, cand, args.test_cmd, args.timeout)
                    rec = pin_record(cand, proof, args.test_cmd)
                    if os.path.exists(os.path.join(args.defects, rec["id"])):
                        # A rerun meets its own earlier pins; what is on disk must be what this proof says.
                        if read_record(args.defects, rec["id"]) != rec:
                            raise rc.Refused(f"{rec['id']} is pinned with a different record; never overwritten")
                        existing.append(rec["id"])
                        continue
                    write_pin(args.defects, rec)
                except Dropped as e:
                    dropped[e.reason] = dropped.get(e.reason, 0) + 1
                    continue
                except rc.Refused as e:
                    # What the run did before it stopped is named, so a retry knows where it stands.
                    print(summary(), file=out)
                    raise e
                pinned.append(rec["id"])
            print(summary(), file=out)
            return 0
        cand = Candidate(args.repo, args.base, args.head, args.fix, args.origin)
        if args.command == "pin":
            require_managed(args.repo)
            require_public(args.repo)
        proof = prove(args.clone, cand, args.test_cmd, args.timeout)
        rec = pin_record(cand, proof, args.test_cmd)
        if args.command == "pin":
            print(write_pin(args.defects, rec), file=out)
        else:
            print(json.dumps(rec, indent=2, sort_keys=True), file=out)
        return 0
    except Dropped as e:
        print(f"fabric-review-harvest: dropped: {e}", file=sys.stderr)
        return 1
    except (rc.Refused, gh.GhError) as e:
        print(f"fabric-review-harvest: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
