"""tools/fabric/control/worktree.py — the `worktree` read op (agent-fabric ADR-029 A 2026-12-13, ADR-046 rule 2).

An operator asks this account about one open job's worktree: is it there, is it
clean, how many paths changed, is the branch ahead of its pushed ref. The deck
shows it; nothing here changes it.

CONTRACT
  worktree(request, home, root, run, git)
      request["args"] = {"job": "j<n>"}   (control/jobs.py check_job_state_args's grammar, `job` only)
      {"status": "ok", "job", "state": "clean" | "dirty" | "missing", "changed": N, "branch", "ahead", "pushed"}
          `changed` is the count of changed paths (0 for clean) and, with `ahead` and `pushed`, is absent for
          `missing`. `pushed`: whether the remote-tracking ref of the job's branch exists here, null when the
          job records no usable branch. `ahead`: the commits HEAD has beyond that ref; where the branch has
          none, beyond the remote's default branch ref; null where neither ref exists. Never a fetch: both
          are as old as the last fetch of the working copy, and say so by being local refs.
      {"status": "refused", "reason"}     a bad argument, no open job of that id, a job with no worktree recorded
      {"status": "failed", "error"}       the list or git could not answer; never `missing` or `clean` for unknown

WHO MAY ASK: an operator only (not in ops.PUBLIC_OPS), unsigned (not an action): the op is a read of this
account's own files, and the path in it is never a field of the request but the `worktree` of this account's own
job list (ADR-046 rule 2), so what the asker names is one open job's id and nothing that reaches a path or a shell.

READ-ONLY, on purpose: `git --no-optional-locks` (status would otherwise refresh the index and take
index.lock, which a session's own git in that worktree would then meet), no fetch, no write. And it runs no program
the worktree's own config names (an account's session writes that config, and the daemon is not the session's
sandbox): `core.fsmonitor=false`, and every `filter.<driver>.clean` and `.process` it holds blanked (an empty filter
command is no filter) for the status that re-hashes a stat-dirty file. The blanks travel as GIT_CONFIG_COUNT/KEY/VALUE, not
`-c key=value`, which splits at the first `=` of a driver's name, and so reach the children git starts. A blanked filter
compares a file's raw bytes with a blob stored after filtering, so where any driver was blanked a status that finds changed
paths is `failed`, not a count that may be wrong; a clean status is still clean. Submodules are not read (status runs with
--ignore-submodules=all, so no status starts inside one whose own config this cannot list), and a worktree with a
.gitmodules is `failed` rather than clean for what it does not read. git is run through process.run_bounded, which ends
the whole tree on a timeout, so a hung filter is not left behind. The worktree is discovered at the recorded path and no
higher (GIT_CEILING_DIRECTORIES), and what git calls its top level must be that path (a `core.worktree` or a nested
directory would otherwise answer for another tree): else it is unknown, never another tree's state.
"""
from __future__ import annotations

import os
import re
import stat
import subprocess
from typing import Callable

import process
from control import jobs as jobs_mod
from control.jobs import JobsError, Runner, check_job_state_args, run_python

GIT_TIMEOUT_S = 10
# ADR-029 rule 12 sums these: the list (jobs.JOBS_TIMEOUT_S), at most seven git calls (the top level, the filter drivers,
# status, the branch's remote ref, the two default refs it may try, one count) and the one stop run_bounded may spend
# ending a timed-out tree: three grace periods (process.stop_tree, then the final communicate).
GIT_CALLS = 7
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


def _git_env(path: str, config: tuple[tuple[str, str], ...] = ()) -> dict:
    # Not the session's: GIT_DIR and friends would point git away from the worktree asked about. The account's own
    # HOME stays, for the user-level config git would read anyway.
    keep = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "LC_ALL") if k in os.environ}
    return {**keep, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CEILING_DIRECTORIES": os.path.dirname(path),
            **({"GIT_CONFIG_COUNT": str(len(config))} if config else {}),
            **{f"GIT_CONFIG_{kind}_{i}": text for i, (k, v) in enumerate(config) for kind, text in (("KEY", k), ("VALUE", v))}}


class _GitFailed(Exception):
    pass


def _git(git: GitRunner, path: str, *argv: str, blank: tuple[tuple[str, str], ...] = ()) -> subprocess.CompletedProcess:
    full = ["--no-optional-locks", "-c", "core.fsmonitor=false", "-C", path, *argv]
    try:
        return git(full, cwd=None, env=_git_env(path, blank), timeout=GIT_TIMEOUT_S)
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


_FILTER_KEY = re.compile(r"filter\.(.+)\.(clean|process)", re.DOTALL)


def _filter_blanks(git: GitRunner, path: str) -> tuple[tuple[str, str], ...]:
    """(`filter.<driver>.clean`, "") and (`.process`, "") for every driver the worktree's config names."""
    r = _git(git, path, "config", "--name-only", "--get-regexp", r"^filter\..*\.(clean|process)$")
    if r.returncode not in (0, 1):   # 1 is "no such key"
        raise _GitFailed(f"git config: exit {r.returncode}")
    drivers = {m.group(1) for line in r.stdout.splitlines() if (m := _FILTER_KEY.fullmatch(line))}
    return tuple((f"filter.{d}.{kind}", "") for d in sorted(drivers) for kind in ("clean", "process"))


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


def _position(git: GitRunner, path: str, branch: object) -> tuple[int | None, bool | None]:
    """(ahead, pushed) from refs this clone already has."""
    base = None
    pushed = None
    if isinstance(branch, str) and _BRANCH.fullmatch(branch) and not branch.startswith(("-", "/")) and ".." not in branch:
        remote = f"refs/remotes/origin/{branch}"
        pushed = _has_ref(git, path, remote)
        if pushed:
            base = remote
    if base is None:
        for ref in ("refs/remotes/origin/HEAD", "refs/remotes/origin/main"):
            if _has_ref(git, path, ref):
                base = ref
                break
    return (_count(git, path, f"{base}..HEAD") if base else None), pushed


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
        path = os.path.realpath(path)   # git's ceiling is matched on the real path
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
        blank = _filter_blanks(git, path)
        r = _git(git, path, "status", "--porcelain=v1", "-z", "--untracked-files=normal", "--ignore-submodules=all", blank=blank)
        if r.returncode != 0:
            # A directory that is no work tree is not a missing one: its state is unknown, and says so.
            return {"status": "failed", "error": f"git status: exit {r.returncode} in the recorded worktree"}
        changed = _changed(r.stdout)
        if changed and blank:
            return {"status": "failed", "error": "a filter is configured: a filtered path's state cannot be read without running it"}
        ahead, pushed = _position(git, path, found.get("branch"))
    except _GitFailed as e:
        return {"status": "failed", "error": str(e)[:200]}
    except ValueError:
        return {"status": "failed", "error": "git rev-list: the count is not a number"}
    return {**out, "state": "dirty" if changed else "clean", "changed": changed, "branch": found.get("branch") if isinstance(found.get("branch"), str) else None,
            "ahead": ahead, "pushed": pushed}
