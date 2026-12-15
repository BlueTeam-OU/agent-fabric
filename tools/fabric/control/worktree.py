"""tools/fabric/control/worktree.py — the `worktree` read op (agent-fabric ADR-029 A 2026-12-13, ADR-046 rule 2).

An operator asks this account about one open job's worktree: is it there, is it
clean, how many paths changed, is the branch ahead of its pushed ref. The deck
shows it; nothing here changes it.

CONTRACT
  worktree(request, home, root, run, git)
      request["args"] = {"job": "j<n>"}   (control/jobs.py check_job_state_args's grammar, `job` only)
      {"status": "ok", "job", "state": "clean" | "dirty" | "missing", "changed": N, "branch", "ahead", "pushed", "fetched"}
          `changed` is the count of changed paths (0 for clean) and, with `ahead` and `pushed`, is absent for
          `missing`. `pushed`: whether the remote-tracking ref of the job's branch exists here, null when the
          job records no usable branch. `ahead`: the commits HEAD has beyond that ref; where the branch has
          none, beyond the remote's default branch ref; null where neither ref exists. Never a fetch: both
          are as old as the last fetch of the working copy, and say so by being local refs. `fetched` says how old: when
          the ref `ahead` counts from last moved, from that ref's own log (the default branch's ref, never origin/HEAD's
          own log), ISO 8601 UTC to the second; where that ref has no log, the `clone:` entry of origin/HEAD's. It can be
          older than the last fetch (a fetch that moves nothing writes no entry), never newer. null where `ahead` has no
          ref or neither log exists; a log that cannot be read fails the op.
      {"status": "refused", "reason"}     a bad argument, no open job of that id, a job with no worktree recorded
      {"status": "failed", "error"}       the list or git could not answer; never `missing` or `clean` for unknown

WHO MAY ASK: an operator only (not in ops.PUBLIC_OPS), unsigned (not an action): the op is a read of this
account's own files, and the path in it is never a field of the request but the `worktree` of this account's own
job list (ADR-046 rule 2), so what the asker names is one open job's id and nothing that reaches a path or a shell.

READ-ONLY, on purpose: `git --no-optional-locks` (status would otherwise refresh the index and take
index.lock, which a session's own git in that worktree would then meet), no fetch, no write. And it runs no program
the worktree's own config names (an account's session writes that config, and the daemon is not the session's
sandbox). `core.fsmonitor=false` stops the one a status names outright. A clean or process filter would run for a
tracked file whose stat differs from the index, so before any status the worktree is asked which tracked paths name a
`filter` driver (`ls-files` with the `attr` pathspec: from .gitattributes anywhere, info/attributes and the
user's attributes file; only `filter=<name>` names one, since an unset or bare `filter` runs none); any one makes the state `failed`, never a count, because it could not be
read without running the filter and a driver's name is whatever bytes the config holds. Where none does, no filter can
be applied to a tracked path and the config's drivers are never consulted. Submodules are not read (status runs with
--ignore-submodules=all, so none starts inside one), and a worktree with a .gitmodules is `failed` rather than clean for
what it does not read. git is run through process.run_bounded, which ends the whole tree on a timeout. The worktree is
discovered upward from the recorded path, so what git calls its top level must be that path (a directory nested in
another repository, or a `core.worktree`, would otherwise answer for another tree): else it is unknown, never another
tree's state.
"""
from __future__ import annotations

import os
import re
import stat
import subprocess
from datetime import datetime, timezone
from typing import Callable

import process
from control import jobs as jobs_mod
from control.jobs import JobsError, Runner, check_job_state_args, run_python

GIT_TIMEOUT_S = 10
# ADR-029 rule 12 sums these: the list (jobs.JOBS_TIMEOUT_S), at most ten git calls (the top level, the filtered paths,
# status, the branch's remote ref, origin/HEAD, the count, its symref target, then for the target's log and origin/HEAD's a
# `reflog exists` each and a `log -g` for the second: the longest path) and the one stop run_bounded may spend
# ending a timed-out tree: three grace periods (process.stop_tree, then the final communicate).
GIT_CALLS = 10
BUDGET_S = jobs_mod.JOBS_TIMEOUT_S + GIT_CALLS * GIT_TIMEOUT_S + 3 * process.STOP_GRACE_S + 5

# A branch name that is safe to put into a ref path as one revision; anything else is not looked up.
_BRANCH = re.compile(r"[A-Za-z0-9._+/-]+", re.ASCII)

GitRunner = Callable[..., subprocess.CompletedProcess]


def run_git(argv: list[str], *, cwd: str | None, env: dict, timeout: float) -> subprocess.CompletedProcess:
    # run_bounded ends the whole tree on a timeout: a filter or hook git started is not left running past the bound.
    return process.run_bounded(["git", *argv], timeout=timeout, label="worktree", stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               encoding="utf-8", errors="replace", cwd=cwd, env=env, stdin=subprocess.DEVNULL)


def check_worktree_args(args) -> str | None:
    if not isinstance(args, dict) or list(args) != ["job"]:
        return "worktree takes { job }"
    return check_job_state_args(args)


def _git_env() -> dict:
    # Not the session's: GIT_DIR and friends would point git away from the worktree asked about. The account's own
    # HOME stays, for the user-level config git would read anyway.
    keep = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "LC_ALL") if k in os.environ}
    return {**keep, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_NO_LAZY_FETCH": "1"}   # a partial clone's status must not fetch a missing blob from the remote


class _GitFailed(Exception):
    pass


def _git(git: GitRunner, path: str, *argv: str) -> subprocess.CompletedProcess:
    full = ["--no-optional-locks", "-c", "core.fsmonitor=false", "-C", path, *argv]
    try:
        return git(full, cwd=None, env=_git_env(), timeout=GIT_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        raise _GitFailed(f"git {argv[0]}: no answer within {GIT_TIMEOUT_S} s") from None
    except OSError as e:
        raise _GitFailed(f"git {argv[0]}: {e.strerror or e}") from None


def _changed(porcelain: str) -> int:
    """Paths in `status --porcelain=v1 -z`: an entry per path, and a rename or copy carries its source as the
    entry after it, which is no further path."""
    parts = porcelain.split("\0")
    n, i = 0, 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if not entry:
            continue
        n += 1
        if entry[0] in "RC" or entry[1:2] in ("R", "C"):
            i += 1
    return n


def _has_filtered_paths(git: GitRunner, path: str) -> bool:
    """Whether any tracked path has a `filter` driver to run: `filter=<name>`. Unspecified, unset (`-filter`) and bare
    (`filter`, set with no value) name no driver, so git runs none and they are no reason to answer unknown."""
    r = _git(git, path, "ls-files", "-z", "--", ".", ":(exclude,attr:!filter)", ":(exclude,attr:-filter)", ":(exclude,attr:filter)")
    if r.returncode != 0:
        raise _GitFailed(f"git ls-files: exit {r.returncode}")
    return bool(r.stdout)


def _is_toplevel(git: GitRunner, path: str) -> bool:
    r = _git(git, path, "rev-parse", "--show-toplevel")
    if r.returncode != 0:
        raise _GitFailed(f"git rev-parse --show-toplevel: exit {r.returncode}")
    return os.path.realpath(r.stdout.strip()) == path


def _count(git: GitRunner, path: str, spec: str) -> int | None:
    r = _git(git, path, "rev-list", "--count", spec, "--")
    if r.returncode != 0:
        raise _GitFailed(f"git rev-list: exit {r.returncode}")
    return int(r.stdout.strip())


def _has_ref(git: GitRunner, path: str, ref: str) -> bool:
    r = _git(git, path, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if r.returncode not in (0, 1):
        raise _GitFailed(f"git rev-parse: exit {r.returncode}")
    return r.returncode == 0


def _log_time(git: GitRunner, path: str, ref: str, *, clone: bool) -> str | None:
    """The time of `ref`'s newest reflog entry, or with `clone` of its newest `clone:` entry, as ISO 8601 UTC; None where
    there is no such entry (core.logAllRefUpdates off, entries expired, a ref written by update-ref, a clone that wrote no
    log). git answers a log it cannot read as an empty one, so the log's existence is asked first: a log that exists and
    yields nothing is unknown, never None."""
    r = _git(git, path, "reflog", "exists", ref)
    if r.returncode == 1:
        return None
    if r.returncode != 0:
        raise _GitFailed(f"git reflog exists: exit {r.returncode}")
    r = _git(git, path, "log", "-g", "--date=unix", "--format=%gd%x09%gs", ref, "--")
    if r.returncode != 0:
        raise _GitFailed(f"git log -g: exit {r.returncode}")
    if not r.stdout.strip():
        raise _GitFailed("git log -g: the log exists and could not be read")
    for line in r.stdout.splitlines():   # newest first
        when, _, subject = line.partition("\t")
        if clone and not subject.startswith("clone:"):
            continue
        m = re.search(r"@\{([0-9]{1,15})\}\Z", when, re.ASCII)
        if m is None:
            raise _GitFailed("git log -g: no time in the answer")
        try:
            return datetime.fromtimestamp(int(m.group(1)), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except (OverflowError, OSError, ValueError):
            raise _GitFailed("git log -g: a time out of range") from None
    return None


def _moved(git: GitRunner, path: str, base: str, head_exists: bool | None) -> str | None:
    """When the ref `ahead` counts from last moved: the time of its newest log entry. A fetch that leaves a ref where it
    was writes no entry, and one that fetches another ref writes none for this one, so the time can be older than what is
    known and never newer, which FETCH_HEAD's mtime is not. The log of origin/HEAD is never the answer, for the default
    branch's ref is the one a fetch moves: origin/HEAD's own log records only writes through it (`remote set-head`).
    A clone writes a log for origin/HEAD alone, so where the ref has none yet the `clone:` entry of origin/HEAD's log is the
    time: the clone read the remote then. None where neither exists; a failed read is unknown, never None."""
    ref = base
    if base == "refs/remotes/origin/HEAD":
        r = _git(git, path, "symbolic-ref", "-q", base)
        if r.returncode not in (0, 1):
            raise _GitFailed(f"git symbolic-ref: exit {r.returncode}")
        target = r.stdout.strip()
        if r.returncode == 0:
            if not (target.startswith("refs/remotes/origin/") and _BRANCH.fullmatch(target) and ".." not in target):
                raise _GitFailed("git symbolic-ref: an unexpected target")
            ref = target
    if ref == base and base == "refs/remotes/origin/HEAD":
        # A HEAD that is no symref has only its own log, and it is the base: nothing newer to prefer.
        return _log_time(git, path, base, clone=False)
    moved = _log_time(git, path, ref, clone=False)
    if moved is not None:
        return moved
    if head_exists is None:
        head_exists = _has_ref(git, path, "refs/remotes/origin/HEAD")
    return _log_time(git, path, "refs/remotes/origin/HEAD", clone=True) if head_exists else None


def _position(git: GitRunner, path: str, branch: object) -> tuple[int | None, bool | None, str | None, bool | None]:
    """(ahead, pushed, the ref ahead counts from, whether origin/HEAD exists: None where not looked at) from refs this clone already has."""
    base = None
    pushed = None
    head_exists = None
    if isinstance(branch, str) and _BRANCH.fullmatch(branch) and not branch.startswith(("-", "/")) and ".." not in branch:
        remote = f"refs/remotes/origin/{branch}"
        pushed = _has_ref(git, path, remote)
        if pushed:
            base = remote
    if base is None:
        head_exists = _has_ref(git, path, "refs/remotes/origin/HEAD")
        if head_exists:
            base = "refs/remotes/origin/HEAD"
        elif _has_ref(git, path, "refs/remotes/origin/main"):
            base = "refs/remotes/origin/main"
    return (_count(git, path, f"{base}..HEAD") if base else None), pushed, base, head_exists


def worktree(request: dict, home: str | None = None, root: str | None = None, run: Runner = run_python,
             git: GitRunner = run_git) -> dict:
    home = os.path.expanduser("~") if home is None else home
    root = jobs_mod._default_root(home) if root is None else root
    args = request.get("args")
    bad = check_worktree_args(args)
    if bad:
        return {"status": "refused", "reason": bad}
    try:
        listed = jobs_mod._listed(root, run)   # open jobs only: a closed job's worktree is nobody's question
    except JobsError as e:
        return {"status": "failed", "error": str(e)[:200]}
    found = next((j for j in listed if j.get("id") == args["job"]), None)
    if found is None:
        return {"status": "refused", "reason": f"no open job {args['job']}"}
    path = found.get("worktree")
    if not isinstance(path, str) or not os.path.isabs(path):
        return {"status": "refused", "reason": f"{args['job']} records no worktree"}
    out = {"status": "ok", "job": args["job"]}
    try:
        path = os.path.realpath(path)   # the top level git reports is a real path
        if not stat.S_ISDIR(os.stat(path).st_mode):
            return {"status": "failed", "error": "the recorded worktree is not a directory"}
    except (FileNotFoundError, NotADirectoryError):
        return {**out, "state": "missing"}
    except OSError as e:
        # A path this account cannot look at is unknown, not absent.
        return {"status": "failed", "error": f"the recorded worktree cannot be read: {e.strerror or e}"[:200]}
    if os.path.lexists(os.path.join(path, ".gitmodules")):
        return {"status": "failed", "error": "the recorded worktree has submodules, which this read does not look into"}
    try:
        if not _is_toplevel(git, path):
            return {"status": "failed", "error": "the recorded directory is not a work tree of its own"}
        if _has_filtered_paths(git, path):
            return {"status": "failed", "error": "a tracked path names a filter driver: its state cannot be read without running the filter"}
        r = _git(git, path, "status", "--porcelain=v1", "-z", "--untracked-files=normal", "--ignore-submodules=all")
        if r.returncode != 0:
            # A directory that is no work tree is not a missing one: its state is unknown, and says so.
            return {"status": "failed", "error": f"git status: exit {r.returncode} in the recorded worktree"}
        changed = _changed(r.stdout)
        ahead, pushed, base, head_exists = _position(git, path, found.get("branch"))
        fetched = _moved(git, path, base, head_exists) if base else None
    except _GitFailed as e:
        return {"status": "failed", "error": str(e)[:200]}
    except ValueError:
        return {"status": "failed", "error": "git rev-list: the count is not a number"}
    return {**out, "state": "dirty" if changed else "clean", "changed": changed, "branch": found.get("branch") if isinstance(found.get("branch"), str) else None,
            "ahead": ahead, "pushed": pushed, "fetched": fetched}
