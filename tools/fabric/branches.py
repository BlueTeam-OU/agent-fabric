#!/usr/bin/env python3
"""tools/fabric/branches.py — local branch hygiene (ADR-022; ADR-040 Wave 3;
bin/fabric-branches is its shim).

CONTRACT, frozen from the bash (ADR-040 §5 rule 3):
  argv      [--sweep [--all | --worktrees] | --json | -h | --help]; only the first argument
            is read (and `--all` or `--worktrees` as the second of `--sweep`), an empty one
            is none, and what else follows is ignored. `--sweep --worktrees` deletes no
            branch: the worktrees and the session scratch only (what `fabric-jobs switch`
            runs, since a queued job's branch may sit at the default branch's tip). The plain report and sweep also keep the branch of a
            queued, active, paused, blocked or handing-over job of this login, which is "safe to delete" only once its job is finished (j1349). --json is
            the control agent's read (`fabric-ctl <login> branches`): one JSON
            object on stdout, no fetch, nothing changed
  env       AGENT_FABRIC_BRANCHES_KEEP (absolute worktree paths, one per line,
            that a sweep keeps as "in use": the control agent names the
            worktrees a live process of this login stands in), then
            AGENT_FABRIC_STATE_DIR / XDG_STATE_HOME (through
            runtime/identity.py: where the sweep is recorded), PATH (git,
            gh); the working copy is the git toplevel of the current
            directory, which this changes into
  stdin     not read
  stdout    the report; --help
  stderr    every refusal, prefixed `fabric-branches: `; what git or gh
            said when a deletion they were asked for failed
  exit      0 reported, or swept; 3 (--json only) a working copy it cannot
            count: no default branch of origin known, or no origin/<default>
            here; 2 refused — an unknown argument, not in a
            git working copy, uncommitted changes with --sweep, a failed
            fetch, no default branch known (origin/HEAD unset and none in
            projects/registry.json) or none on origin, or a git call whose answer could not be
            read; 1 a sweep that deleted what it was to but could not record
            itself (or whose closing `git branch` failed), or one whose delete of a branch on origin was refused

A sweep deletes local branches and worktrees, and on origin only this login's own merged branches (below);
only what a fresh count and a fresh status still call safe at the moment of deletion.

On origin (the owner, 2026-10-28: a project had 256 merged branches there, 234 of them `for/` supply branches folded
into other lanes' pull requests, which delete-on-merge never removes): after the fetch, every branch of origin under
`<host>/<login>/` (this login's prefix, never another's) whose tip `git ls-remote` gives now and is an ancestor of
origin/<default>, and that heads no OPEN pull request (`gh pr list --head <b> --state open`; a merged or closed one heads
none). The plain report lists them, "on origin, on main, would delete"; `--sweep` deletes them, one `git push origin
--delete` each, leased to the tip it judged, so a push since is kept. A branch with a commit off the default branch is
never touched, unless it has landed by another road (below). gh missing, unauthenticated or not answering ends the step, said,
and the rest of the sweep goes on as before: an unknown PR state is never none. A refused delete is named, the rest
go on, and the status is 1. Not with `--sweep --worktrees`, which deletes no branch.

Landed by another road (the owner, 2026-12-03: 23 branches and 4 worktrees, all squash-merged or cherry-picked onto the default
branch, stayed for ever): besides ancestry a commit counts as on the default branch when (a) every commit of the branch has a
`git patch-id --verbatim` among those of the default branch's commits since the merge base and the range holds no merge commit, or (b) the tip is the head
commit (headRefOid) of a MERGED pull request into the default branch, found by `gh pr list --state merged --search <sha>`
(a list that reached its limit is not read as complete). That holds for a local branch, for a clean worktree whose commits are
on no remote (the other checks stand), and for this login's own branches of origin. A failed git or gh read keeps the branch
and says why; the first failed gh read ends the pull-request rule for the run. The sweep names the rule on a line of its own
after each deletion (`  because ...`), never on the `deleted <b> (<sha>)` line the control agent parses.

What a sweep removes, and why (the owner, 2026-10-19: pushed drains, job checkouts and review-head
checkouts piled up, 39 and 530 MB on one login in a day):
  - a linked worktree that is clean (no changes, no untracked file) and whose HEAD is reachable from a
    remote-tracking ref of a branch the remote still has (`git ls-remote`: a fetch without --prune keeps the ref
    of a branch the host deleted, and that is no proof), attached or detached: its commits live on the remote, so
    removing the directory loses nothing. Before this it also had to be on the default branch. Ignored files keep it, except Python
    bytecode (`__pycache__/`, `*.pyc`), which any run regenerates; a lock keeps it; so does the worktree the
    sweep runs in and any the caller names in use. The branch checked out in it is not touched;
  - with `--sweep --all`, that over every working copy of this login in the projects directory (the
    directories beside this one that have a `.git` directory of their own), each with its own fetch. One that
    cannot be fetched, or refuses, is named and skipped, never guessed: the rest are swept and the status is 1;
  - an ended Claude Code session's scratch under this login's claude-tmp cache ($CLAUDE_CODE_TMPDIR/claude-<uid> when set,
    and ${TMPDIR:-/tmp}/claude-<uid>, each swept)/…/<session id>), unless the harness of this login's registry (~/.claude/sessions/<pid>.json) names it for a harness
    that is live by plan_hold's rule for its own markers, or it is the session running the command, or a process of this uid
    (/proc) has its cwd or an open file under it or its command line names the id (after /clear the harness's process goes
    on writing its tasks' output under the old id; /proc that cannot be listed keeps the scratch, said). A registry that
    cannot be read or understood calls no session ended, and is said: no worktree is then removed, each is kept with the
    reason "session registry unreadable". A worktree a live session stands in is in use otherwise, and so is one that any
    process of this uid has as its cwd (/proc), or whose `fabric-in-use` file in its own git directory (first line: a pid)
    names a live process of this uid; a dead pid or no file keeps nothing. /proc that cannot be listed keeps every
    worktree, said. Never another login's path, never a symlink. A worktree that a queued, active, paused, blocked or
    handing-over job of this login names (its record's `worktree`) is kept, "named by job jN (state)": the record points at the
    directory. A delivered, done or dropped job names nothing. A job list that cannot be read, or a record whose
    worktree is not a path, keeps every worktree, "job list unreadable" (unknown is not none).
A branch a queued, active, paused, blocked or handing-over job of this login names (its record's `branch`) is never deleted, by
any rule: ancestry, patch-id, squash or the merged pull request (the owner, 2026-12-09); the report says "the branch of a live job:
kept", the sweep `KEPT <b> — the branch of a live job`; the same on origin, for this login's branch a live job names
(`  KEPT origin/<b> — the branch of a live job`, indented: the control agent's KEPT parser reads only local rows). A job list that
cannot be read keeps every branch, local or on origin, that would be deleted only because it is landed, `KEPT <b> — the job list
cannot be read` (origin: `  KEPT origin/<b> — the job list cannot be read`), and stderr says so; --json gives `deletable` null for such a branch
at 0 (and false for one with commits off the base, which --json never counts as landed: it reads no GitHub).
What a sweep keeps it says with the reason (changes, commits on no remote, ignored files, lock, this one, in use,
live session, session registry unreadable, named by a job, job list unreadable); what it removes, with its size.

What differs from the bash, on purpose — every one a place where bash read a
failed git call as an answer, which for a command that deletes is the one
direction that must not happen:
  - a `git status`, `git worktree list` or `git for-each-ref` that fails is
    a refusal (exit 2), where bash read it as "no changes" / "no worktrees"
    / "no branches";
  - a linked worktree whose directory exists and whose status cannot be read
    is kept, with the reason "status unreadable", where bash called it
    clean and tried to remove it;
  - a branch whose short sha cannot be read is kept, where bash went on to
    delete it with an empty sha in the report; a name that starts with `-`
    is kept without asking git, where git would take it for an option;
  - a branch's commits that cannot be listed are said on stderr, where bash
    printed nothing;
  - the sweep's record that cannot be written is said and exits 1, where
    bash printed a traceback and exited with the last command's status;
  - pull requests are read as JSON (`gh pr list --json number,state`) and
    formatted here, where bash asked gh for a jq program (ADR-040 §5 rule 6);
  - every call is bounded: a call that does not answer is a failure.
Replicated, though odd: a branch whose upstream was pruned shows its
`b@{u}` spec on one line and `-` on the next; a branch whose commits cannot be counted shows `?`
and is kept; the local branch named for the default branch is never
listed; a worktree whose
`HEAD` line is empty is counted as the working copy's own HEAD.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import stat
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import gh  # noqa: E402
import git  # noqa: E402
import workingcopy  # noqa: E402

HELP = """bin/fabric-branches — local branch hygiene: what is left over in this
working copy, and the deletion of what is provably merged (agent-fabric
ADR-022).

  fabric-branches            report every local branch and worktree
  fabric-branches --sweep    report, then delete what shows 0 or has landed (patch-equivalent, or the head of a
                             merged pull request), and this login's such branches on origin
  fabric-branches --sweep --all   the same in every working copy of this login
                             beside this one
  fabric-branches --sweep --worktrees   the worktrees and the sessions' scratch only:
                             no branch is deleted (what fabric-jobs switch runs)
  fabric-branches --json     the same counts as one JSON object, without
                             fetching (what the control agent reads)

The number beside a branch is how many of its commits are NOT on the
remote's default branch — origin/HEAD, as the launcher reads it, else
the project's default_branch in projects/registry.json; main where that
is main — after a plain `git fetch origin`: a refspec fetch does not
move it, and a stale one makes merged work look unmerged. 0 means
everything on the branch is already on the default branch, so deleting
it loses nothing. --sweep deletes exactly those, re-counted at
deletion. It keeps the branch and the worktree that a queued, active, paused, blocked or handing-over job of this login
names, whatever the count, and says so. It removes a worktree only when it has no changes, no
ignored files (Python bytecode and tagged cache directories excepted) and no lock, its commit is on a
remote (the default branch, or a pushed branch), it is not the one
this runs in and no live job of this login names it; it also removes the scratch of this login's ended Claude
Code sessions. What it keeps it says, with the reason; what it removes,
with its size. Anything with commits off it that have not
landed (patch-equivalent on the default branch, or the head of a merged pull request) is reported
with its commits and its pull request, and kept: it is work still owed,
or the person's decision. The current branch and the default branch are
never touched.

On origin, --sweep deletes only this login's own branches that are on the default branch (or landed there, below) and head no open
pull request (the report lists them first); no other login's branch, no push of work. A branch tracking another
agent's remote branch is only a local copy, deleted like any other when it shows 0, unless a live job of this login names it
(queued, active, paused, blocked, handing-over): that branch is kept by every rule, on origin too, and an unreadable job list keeps
every branch that would go only for being landed.

Refused (exit 2) outside a git working copy, when the default branch is
unknown (never guessed), when the fetch fails, and for --sweep on a
working copy with uncommitted changes. A sweep of
branches (not --worktrees) that completes is recorded, per working copy, in the agent's state; the
session-start hook says when this working copy's last one is old."""

# A fetch is the one call that scales with the remote, not the clone.
FETCH_TIMEOUT_S = 600
# Removing a worktree deletes its tree.
REMOVE_TIMEOUT_S = 600


class Refused(Exception):
    pass


def say(msg: str) -> None:
    # Flushed first: stdout and stderr to one pipe keep the order they had
    # when the bash echoed each line as it went.
    sys.stdout.flush()
    print(f"fabric-branches: {msg}", file=sys.stderr, flush=True)


def echo(line: str = "") -> None:
    # Flushed per line, as the bash's echo wrote: a reader that went away is
    # found at the next line, so a sweep stops between two deletions, and
    # never discovers it at exit.
    print(line, flush=True)


def read(*args: str, repo: str = ".", **kw) -> str:
    """A git call whose answer is needed: its stdout, or a Refused naming
    the call. A failure is never an empty answer."""
    try:
        return git.run(repo, *args, **kw).stdout
    except git.GitError as e:
        raise Refused(str(e)) from None


def lines_of(text: str) -> list[str]:
    """Lines as the shell counts them: newline-separated, no trailing
    empty one (str.splitlines would also split on form feeds)."""
    return text.rstrip("\n").split("\n") if text.rstrip("\n") else []


def default_branch() -> str | None:
    """The remote's default branch: origin/HEAD, as the launcher and the
    session-start hook read it; else the default_branch projects/
    registry.json gives this working copy's project. None when neither
    says: unknown, never guessed as main (a managed project's default can
    be master)."""
    try:
        r = git.run(".", "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD", check=False)
    except git.GitError:
        r = None
    if r is not None and r.returncode == 0 and r.stdout.strip().startswith("origin/"):
        return r.stdout.strip()[len("origin/"):]
    # The registry's word for this working copy's project: its marker, else
    # its origin remote, matched as tools/fabric/workingcopy.py matches them.
    # The remote is read here, bounded: workingcopy's own git call is not.
    # What cannot be read is a refusal, as every other here (exit 2).
    try:
        registry = workingcopy.load_registry()
    except (OSError, ValueError) as e:
        raise Refused(f"projects/registry.json cannot be read ({e}); the default branch of origin is unknown") from None
    projects = registry.get("projects") if isinstance(registry, dict) else None
    if not isinstance(projects, dict):
        raise Refused("projects/registry.json has no projects map; the default branch of origin is unknown")
    if os.path.isfile(workingcopy.MARKER):
        try:
            with open(workingcopy.MARKER, encoding="utf-8") as fh:
                project = fh.read().strip()
        except (OSError, UnicodeDecodeError) as e:
            raise Refused(f"{workingcopy.MARKER} cannot be read ({e})") from None
        current = workingcopy.canonical_project(project, registry)
        if current is None:
            raise Refused(f"{workingcopy.MARKER} names project {project!r}, which projects/registry.json does "
                          "not know; the default branch of origin is unknown")
        project = current
    else:
        try:
            u = git.run(".", "remote", "get-url", "origin", check=False)
        except git.GitError as e:
            raise Refused(str(e)) from None
        try:
            project = workingcopy.project_for_remote(u.stdout.strip() if u.returncode == 0 else None, registry)
        except (AttributeError, TypeError) as e:
            raise Refused(f"projects/registry.json has a project entry that cannot be read ({e}); the default "
                          "branch of origin is unknown") from None
    entry = projects.get(project or "")
    name = entry.get("default_branch") if isinstance(entry, dict) else None
    return name if isinstance(name, str) and name else None


def ahead(ref: str, base: str) -> str:
    """How many commits of `ref` are not on `base` (origin/<default>); `?`
    when git cannot say, which is never 0."""
    try:
        r = git.run(".", "rev-list", "--count", f"{base}..{ref}", check=False)
    except git.GitError:
        return "?"
    n = r.stdout.strip()
    return n if r.returncode == 0 and re.fullmatch(r"[0-9]+", n) else "?"


def worktrees() -> list[dict]:
    """`git worktree list --porcelain`, each worktree as path, head, branch
    (short name, "" when detached) and locked."""
    found: list[dict] = []
    for line in lines_of(read("worktree", "list", "--porcelain")):
        if line.startswith("worktree "):
            found.append({"path": line[len("worktree "):], "head": "", "branch": "", "locked": False})
        elif not found:
            continue
        elif line.startswith("HEAD "):
            found[-1]["head"] = line.split()[1] if len(line.split()) > 1 else ""
        elif line.startswith("branch "):
            ref = line.split()[1] if len(line.split()) > 1 else ""
            found[-1]["branch"] = ref[len("refs/heads/"):]
        elif line.startswith("locked"):
            found[-1]["locked"] = True
    return found


def status_lines(path: str, *extra: str) -> list[str]:
    """A worktree's porcelain status, or None when git cannot say. A
    worktree whose directory is gone (prunable) has nothing on disk to
    lose: its status is empty."""
    if not os.path.lexists(path):
        return []
    try:
        r = git.run(path, "status", "--porcelain", *extra, check=False)
    except git.GitError:
        return None  # type: ignore[return-value]
    return lines_of(r.stdout) if r.returncode == 0 else None  # type: ignore[return-value]


def pull_requests(head: str) -> str:
    """`#7 OPEN, #9 MERGED` for a head, "" for none, `?` when gh cannot say."""
    try:
        rows = json.loads(gh.run(["pr", "list", "--head", head, "--state", "all", "--json", "number,state"],
                                 what="gh pr list"))
    except (gh.GhError, ValueError):
        return "?"
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        return "?"

    def text(v) -> str:
        return v if isinstance(v, str) else json.dumps(v)
    return ", ".join(f"#{text(r.get('number'))} {text(r.get('state'))}" for r in rows)


def pr_head(branch: str) -> str:
    """A pull request's head is the remote branch, which a local branch
    may track under another name. Read from the branch's configuration,
    which outlives a pruned remote branch (a merged PR's, deleted by
    GitHub); @{u} fails once the remote-tracking ref is gone."""
    def config(key: str) -> str:
        try:
            r = git.run(".", "config", key, check=False)
        except git.GitError:
            return ""
        return r.stdout.rstrip("\n") if r.returncode == 0 else ""
    head = branch
    if config(f"branch.{branch}.remote") == "origin":
        merge = config(f"branch.{branch}.merge")
        if merge.startswith("refs/heads/"):
            head = merge[len("refs/heads/"):]
    return head


def load_identity():
    spec = importlib.util.spec_from_file_location("fabric_identity", os.path.join(ROOT, "runtime", "identity.py"))
    identity = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(identity)  # type: ignore[union-attr]
    return identity


def record_sweep(top: str) -> None:
    """Per-agent state is written through runtime/identity.py (ADR-003): the
    record is a read-modify-write, and two sweeps of one login would
    otherwise lose one working copy's date."""
    identity = load_identity()
    with identity.agent_lock():
        path = os.path.join(identity.agent_state_dir(), "branch-sweep.json")
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
            doc = doc if isinstance(doc, dict) else {}
        except (OSError, ValueError):
            doc = {}
        doc[top] = identity.now_iso()
        identity.atomic_write(path, json.dumps(doc, indent=2, sort_keys=True) + "\n")


# The directories live Claude Code sessions of this login stand in (their registry's cwd), filled by a sweep: a worktree one of
# them is in is in use, whichever session runs the sweep.
LIVE_CWDS: list[str] = []
# Whether the registry could not be read at all. Unknown is not "no session stands anywhere": the worktrees go the way the scratch
# does, kept, because a removed cwd is pulled from under a session and nothing says whose.
REGISTRY_UNREADABLE = False
# The worktrees a live job of this login names (its record's "worktree"), real path to "job jN (state)": the record points at
# the directory, so removing it leaves the job pointing at nothing. A delivered, done or dropped job names nothing that is
# still wanted. Unknown is not "none" either: a list that cannot be read keeps every worktree.
JOB_WORKTREES: dict[str, str] = {}
JOBS_UNREADABLE = False
WANTED_STATES = ("queued", "active", "paused", "blocked", "handing-over")
# Every state fabric-jobs writes (jobsparts/base.py STATES; tests/test_branches_sweep.py holds the two equal). One outside it is a
# record this sweep does not understand, so it is unknown, never "finished".
KNOWN_STATES = WANTED_STATES + ("delivered", "done", "dropped")


def live_job_worktrees() -> dict[str, str] | None:
    """The worktrees named by this login's jobs that are still wanted, or None when the job list cannot be read or a
    record cannot be understood (fabric-jobs reads the same file through identity.read_jobs)."""
    try:
        doc = load_identity().read_jobs()
        found: dict[str, str] = {}
        for job in doc["jobs"]:
            state, path = job["state"], job.get("worktree")
            if state not in KNOWN_STATES:
                return None
            if state not in WANTED_STATES:
                continue
            if path is None:
                continue
            if not isinstance(path, str) or not path:
                return None
            found[os.path.realpath(path)] = f"job {job['id']} ({state})"
        return found
    except (SystemExit, OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return None


def live_job_branches() -> set[str] | None:
    """The branches of this login's jobs that are still wanted (a queued job's branch may sit at the default branch's tip
    and is meant to stay); None when the job list cannot be read, which is not "no job"."""
    try:
        found: set[str] = set()
        for job in load_identity().read_jobs()["jobs"]:
            if job["state"] not in KNOWN_STATES:
                return None
            branch = job.get("branch")
            if job["state"] in WANTED_STATES and branch is not None:
                if not isinstance(branch, str) or not branch:
                    return None
                found.add(branch)
        return found
    except (SystemExit, OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return None


def load_jobs() -> dict[str, str] | None:
    """Fill JOB_WORKTREES (and JOBS_UNREADABLE) for this run."""
    global JOBS_UNREADABLE
    found = live_job_worktrees()
    JOBS_UNREADABLE = found is None
    JOB_WORKTREES.clear()
    JOB_WORKTREES.update(found or {})
    return found


def keep_paths() -> set[str]:
    """Worktrees the caller says a live process stands in (AGENT_FABRIC_BRANCHES_KEEP, one absolute path per
    line): removing one would pull the directory from under that process."""
    return {p for p in os.environ.get("AGENT_FABRIC_BRANCHES_KEEP", "").split("\n") if p}


# The dispatcher that pins a review worktree (review_brief.py, written on its side) names its own session in this file of the
# worktree's own git directory (first line: a pid), so the sweep finds it in use before any process has stood in it. Not in the tree: a reviewer would read it as part of the head, and
# git worktree remove takes it away with the rest of the administrative directory.
IN_USE_MARKER = "fabric-in-use"


def process_cwds() -> list[tuple[int, str]] | None:
    """(pid, cwd) of every process of this uid, from /proc; None when /proc cannot be listed, which is not "no process stands
    anywhere". A process that ends, or whose cwd cannot be read, between the listing and the read is skipped: it is gone or
    not ours to ask."""
    try:
        names = os.listdir("/proc")
    except OSError:
        return None
    me = os.getuid()
    found: list[tuple[int, str]] = []
    for name in names:
        if not name.isdigit():
            continue
        try:
            if os.stat(f"/proc/{name}").st_uid != me:
                continue
            found.append((int(name), os.readlink(f"/proc/{name}/cwd")))
        except OSError:
            continue
    return found


def marker_pid(path: str) -> int | None:
    """The pid in the worktree's in-use marker when it is alive and this uid's, else None. A marker that is a link, not a
    regular file, empty, not a number or of a dead or foreign process keeps nothing. Liveness is /proc, not kill(2): a pid of
    0 would signal a group, and a process of another uid answers "alive" to a permission error."""
    try:
        git_dir = git.run(path, "rev-parse", "--absolute-git-dir", check=False)
        if git_dir.returncode != 0:
            return None
        marker = os.path.join(git_dir.stdout.strip(), IN_USE_MARKER)
        # Opened without following a link or blocking, then judged by the descriptor: a same-uid writer could swap the file for a
        # FIFO between a path check and the open, and the sweep would hang on it.
        fd = os.open(marker, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return None
            first = os.read(fd, 32).split(b"\n", 1)[0].decode("ascii", "replace").strip()
        finally:
            os.close(fd)
        if not re.fullmatch(r"[0-9]+", first):
            return None
        pid = int(first)
        return pid if os.stat(f"/proc/{pid}").st_uid == os.getuid() else None
    except (OSError, ValueError, git.GitError):
        return None


def in_use_by(path: str) -> str:
    """Why a process holds the worktree ("" when none does): a process of this uid has its cwd at or under it, or its marker
    names a live process of this uid. The cwd is compared both as git lists it and with links resolved, as /proc gives it."""
    roots = {path, os.path.realpath(path)}
    cwds = process_cwds()
    if cwds is None:
        return "process list unreadable"
    for pid, cwd in cwds:
        if any(cwd == r or cwd.startswith(r + "/") for r in roots):
            return f"process {pid} stands in it"
    pid = marker_pid(path)
    return f"{IN_USE_MARKER} names live process {pid}" if pid is not None else ""


def is_bytecode(path: str) -> bool:
    """An ignored path that is Python bytecode: any run regenerates it, so it never keeps a worktree
    (a `__pycache__/` directory is listed as one path, with its trailing slash)."""
    name = path.rstrip("/").rsplit("/", 1)[-1]
    return name == "__pycache__" or name.endswith(".pyc")


CACHEDIR_TAG = "CACHEDIR.TAG"
CACHEDIR_SIGNATURE = b"Signature: 8a477f597d28d172789f06886806bc55"   # Cache Directory Tagging Specification


def is_tagged_cache(root: str, directory: str, memo: dict[str, bool]) -> bool:
    """Whether `root/directory` carries a CACHEDIR.TAG that begins with the specification's signature: the tool that
    wrote the directory (ruff, cargo, pytest) says it can be regenerated. The tag must be a regular file inside the tree:
    a symlinked directory or tag is read as not tagged, since it may name something the worktree does not own."""
    if directory in memo:
        return memo[directory]
    tagged = False
    d = os.path.join(root, directory)
    try:
        if os.path.realpath(d) == os.path.join(os.path.realpath(root), directory):
            # Not blocking, judged by the descriptor: a FIFO named CACHEDIR.TAG (git lists the files beside it, not it) would
            # hang the sweep on open, as marker_pid's marker could.
            fd = os.open(os.path.join(d, CACHEDIR_TAG), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                tagged = stat.S_ISREG(os.fstat(fd).st_mode) and os.read(fd, len(CACHEDIR_SIGNATURE)) == CACHEDIR_SIGNATURE
            finally:
                os.close(fd)
    except OSError:
        tagged = False
    memo[directory] = tagged
    return tagged


def is_regenerable(root: str, path: str, memo: dict[str, bool]) -> bool:
    """An ignored path (relative to the worktree `root`, as `git status` prints it) that never keeps a worktree:
    bytecode, or anything under a directory its tool tagged as a cache. A path git printed quoted is not read: kept."""
    if is_bytecode(path):
        return True
    if path.startswith('"'):
        return False
    parts = path.rstrip("/").split("/")
    last = len(parts) if path.endswith("/") else len(parts) - 1
    return any(is_tagged_cache(root, "/".join(parts[:i]), memo) for i in range(1, last + 1))


def remote_refs(base: str) -> list[str] | None:
    """The remote-tracking refs of origin that the remote still has: `git ls-remote` against the local copies, because a
    fetch without --prune leaves the ref of a branch the host deleted, and a commit held only by that ref is not on the
    remote. When the remote cannot be asked, only `base` (just fetched, so proven) counts. None in `--json`, which does
    not touch the network and counts as the plain report always did."""
    try:
        r = git.run(".", "ls-remote", "--heads", "origin", check=False, timeout=FETCH_TIMEOUT_S)
        have = git.run(".", "for-each-ref", "--format=%(refname) %(objectname)", "refs/remotes/origin/", check=False)
    except git.GitError:
        return [base]
    if r.returncode != 0 or have.returncode != 0:
        return [base]
    # By name and by sha: a branch force-pushed since the fetch is no longer the commit the local ref holds.
    live = {f"refs/remotes/origin/{l.split(chr(9), 1)[1][len('refs/heads/'):]} {l.split(chr(9), 1)[0]}" for l in lines_of(r.stdout)
            if chr(9) in l and l.split(chr(9), 1)[1].startswith("refs/heads/")}
    # `base` always counts: it was fetched a moment ago, and a push to it since is not a reason to call its old tip unpushed.
    return sorted({l.split(" ", 1)[0] for l in lines_of(have.stdout) if l in live} | {base})


def unpushed(head: str, refs: list[str] | None = None) -> str:
    """How many commits of `head` are on none of `refs` (the remote's branches, remote_refs), or `?` when git cannot say,
    which is never 0: a worktree is removable when all its commits live on the remote. With no list, any remote-tracking
    ref counts (the report that does not fetch)."""
    try:
        if refs is None:
            r = git.run(".", "rev-list", "--count", head, "--not", "--remotes", check=False)
        else:
            r = git.run(".", "rev-list", "--count", "--stdin", check=False,
                        input=f"{head}\n" + "".join(f"^{ref}\n" for ref in refs))
    except git.GitError:
        return "?"
    n = r.stdout.strip()
    return n if r.returncode == 0 and re.fullmatch(r"[0-9]+", n) else "?"


def worktree_state(wt: dict, base: str, top: str, refs: list[str] | None = None,
                   landing: Landing | None = None) -> tuple[str, str]:
    """(commits not on base, why it is kept or "") for a linked worktree: kept whatever its count when it has
    changes, ignored files other than bytecode and what lies under a tagged cache directory (a .env, an untagged build)
    that removal deletes, commits on no remote, a
    lock (someone is using it), when it is the one this runs in, or when the caller names it in use."""
    path = wt["path"]
    changes = status_lines(path)
    ignored = status_lines(path, "--ignored", "-uall")   # each file: a package directory holding only bytecode is one `!! pkg/` without it
    n = ahead(wt["head"], base)
    why = ""
    if changes is None or ignored is None:
        why = "status unreadable"
    else:
        if changes:
            why = f"{len(changes)} uncommitted change(s)"
        memo: dict[str, bool] = {}
        n_ignored = sum(1 for l in ignored if l.startswith("!!") and not is_regenerable(path, l[3:], memo))
        if n_ignored:
            why = f"{why + ', ' if why else ''}{n_ignored} ignored path(s)"
    loose = unpushed(wt["head"], refs)
    if loose not in ("0", "?") and landing is not None and not changes and changes is not None:
        # Its commits are on no remote but have landed on the default branch by another road than ancestry: removing the
        # directory loses nothing. Asked only of a clean tree, so that a dirty one costs no GitHub read.
        landed = landing.rule(wt["head"], wt["branch"] or wt["path"])
        if landed:
            landing.worktree_rules[path] = landed
            loose = "0"
    if loose != "0":
        why = f"{why + ', ' if why else ''}{'commits on no remote unreadable' if loose == '?' else f'{loose} commit(s) on no remote'}"
    if wt["locked"]:
        why = f"{why + ', ' if why else ''}locked"
    if path == top:
        why = f"{why + ', ' if why else ''}this one"
    if path in keep_paths() or any(c == path or c.startswith(path + "/") for c in LIVE_CWDS):
        why = f"{why + ', ' if why else ''}in use"
    held = in_use_by(path)
    if held:
        # One "in use": the live-session clause above already said it when the same process is also the one found here.
        earlier = why[:-len("in use")].rstrip(", ") if why.endswith("in use") else why
        why = f"{earlier + ', ' if earlier else ''}in use: {held}"
    named = JOB_WORKTREES.get(os.path.realpath(path))
    if named:
        why = f"{why + ', ' if why else ''}named by {named}"
    if not why and REGISTRY_UNREADABLE:
        why = "session registry unreadable"
    if not why and JOBS_UNREADABLE:
        why = "job list unreadable"
    return n, why


def tree_bytes(path: str) -> int:
    """The bytes a directory holds, links counted as themselves and never followed."""
    total = 0
    for dirpath, dirnames, filenames in os.walk(path, onerror=lambda _e: None):
        # Files and links only: a directory's own size is the filesystem's block, not what is freed.
        for name in filenames + [d for d in dirnames if os.path.islink(os.path.join(dirpath, d))]:
            try:
                total += os.lstat(os.path.join(dirpath, name)).st_size
            except OSError:
                pass
    return total


def human(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"


SESSION_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def sessions_dir() -> str:
    """Where the harness of this login registers its sessions: under its configuration directory."""
    return os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude"), "sessions")


def live_sessions(registry: str | None = None) -> tuple[set[str], list[str]] | None:
    """(the ids of the sessions a live harness of this login runs, the directories they stand in), or None when that is not
    known: no registry, a file of it that cannot be read or understood. Unknown is never none; no session is then called ended.
    The harness writes ~/.claude/sessions/<pid>.json (pid, sessionId, procStart, cwd) for each session it runs; it is live by
    plan_hold's rule for its markers - the pid answers as this login and started when procStart says. The harness's own
    environment does not carry the id (only its children's does), so a scan of /proc would miss an idle session."""
    import plan_hold
    directory = registry or sessions_dir()
    try:
        names = sorted(n for n in os.listdir(directory) if n.endswith(".json"))
    except OSError:
        return None
    ids: set[str] = set()
    cwds: list[str] = []
    for name in names:
        try:
            with open(os.path.join(directory, name), encoding="utf-8") as fh:
                doc = json.load(fh)
        except FileNotFoundError:
            continue                      # the harness ended between the listing and the read
        except (OSError, ValueError):
            return None
        pid, sid = (doc.get("pid"), doc.get("sessionId")) if isinstance(doc, dict) else (None, None)
        if not isinstance(pid, int) or not isinstance(sid, str):
            return None
        if plan_hold.alive(str(pid), str(doc.get("procStart") or "")):
            ids.add(sid)
            if isinstance(doc.get("cwd"), str):
                cwds.append(doc["cwd"])
    return ids, cwds


def claude_tmp_roots() -> list[str]:
    """This login's claude-tmp caches: the harness writes a session's scratch under $CLAUDE_CODE_TMPDIR/claude-<uid> when
    that is set, else under $TMPDIR/claude-<uid>. Both are swept when both are set (and differ): a session launched before
    the variable was set, or without it, left its scratch in the other, and the registry's "ended" test is the same for a
    session id wherever its directory is. The variables are the launcher's (the account's own), so no other login's
    directory is ever named."""
    name = f"claude-{os.geteuid()}"
    roots: list[str] = []
    seen: set[str] = set()
    for base in (os.environ.get("CLAUDE_CODE_TMPDIR"), os.environ.get("TMPDIR") or "/tmp"):
        if not base:
            continue
        root = os.path.join(base, name)
        if os.path.realpath(root) in seen:
            continue
        roots.append(root)
        # Only a root session_dirs will look in counts as seen: a link is never followed, so one that points at the other
        # variable's cache must not hide that cache.
        if not os.path.islink(root):
            seen.add(os.path.realpath(root))
    return roots


def session_dirs(root: str) -> list[str]:
    """The `<session id>` directories under the cache: at its top, or one level down (the harness groups them by
    project). Only a real directory of this login whose name is a session id; a link or another login's is skipped."""
    out: list[str] = []
    uid = os.geteuid()

    def mine(path: str) -> bool:
        try:
            info = os.lstat(path)
        except OSError:
            return False
        return stat.S_ISDIR(info.st_mode) and info.st_uid == uid
    if not mine(root):
        return out
    for top in sorted(os.listdir(root)):
        path = os.path.join(root, top)
        if not mine(path):
            continue
        if SESSION_ID.fullmatch(top):
            out.append(path)
            continue
        for name in sorted(os.listdir(path)):
            inner = os.path.join(path, name)
            if SESSION_ID.fullmatch(name) and mine(inner):
                out.append(inner)
    return out


def process_touches() -> list[tuple[int, list[str], str]] | None:
    """(pid, the paths its cwd and open files name, its command line) of every process of this uid but this one, from /proc;
    None when /proc cannot be listed. A process that ends, or whose descriptors cannot be read, between the listing and the
    read is skipped: it is gone or not ours to ask."""
    try:
        names = os.listdir("/proc")
    except OSError:
        return None
    me, mine = os.getuid(), os.getpid()
    found: list[tuple[int, list[str], str]] = []
    for name in names:
        if not name.isdigit() or int(name) == mine:
            continue
        base = f"/proc/{name}"
        try:
            if os.stat(base).st_uid != me:
                continue
            paths = [os.readlink(f"{base}/cwd")]
            for fd in os.listdir(f"{base}/fd"):
                try:
                    paths.append(os.readlink(f"{base}/fd/{fd}"))
                except OSError:
                    continue
            with open(f"{base}/cmdline", "rb") as fh:
                cmdline = fh.read().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        found.append((int(name), paths, cmdline))
    return found


def scratch_holder(path: str, touches: list[tuple[int, list[str], str]]) -> str:
    """Why a live process uses a session's scratch ("" when none does): after /clear the harness's process takes a new session
    id and goes on writing its background tasks' output under the old id's directory, so the registry calling the old id ended
    says nothing about its directory. A process holds it when its cwd or an open file is at or under it, or its command line
    names the session id."""
    roots = {path, os.path.realpath(path)}
    sid = os.path.basename(path)
    for pid, paths, cmdline in touches:
        if any(p == r or p.startswith(r + "/") for p in paths for r in roots):
            return f"process {pid} stands in it or writes under it"
        if sid in cmdline:
            return f"process {pid} names the session id"
    return ""


def sweep_sessions() -> None:
    """Remove the scratch of this login's ended sessions, and say what is removed (with its size) and what is
    kept (with why). A scratch directory is removed whole, never through a link."""
    # Listed first: a session that starts after the listing has no directory in it, and one that started before is live below.
    found = [path for root in claude_tmp_roots() for path in session_dirs(root)]
    registry = live_sessions()
    live = registry[0] if registry is not None else None
    mine = os.environ.get("CLAUDE_CODE_SESSION_ID", "")     # the session running this command, whatever the registry says
    touches = process_touches() if live is not None else None
    for path in found:
        sid = os.path.basename(path)
        if live is None:
            echo(f"kept session scratch {path} — the sessions of this login cannot be listed: no session is called ended")
        elif sid in live or sid == mine:
            echo(f"kept session scratch {path} — live session")
        elif touches is None:
            echo(f"kept session scratch {path} — the processes of this login cannot be listed: no scratch is called unused")
        elif holder := scratch_holder(path, touches):
            echo(f"kept session scratch {path} — {holder}")
        else:
            size = tree_bytes(path)
            shutil.rmtree(path, ignore_errors=True)
            echo(f"removed session scratch {path} ({human(size)})" if not os.path.lexists(path)
                 else f"kept session scratch {path} — could not be removed")


def last_sweep(top: str) -> str | None:
    """When this working copy was last swept, from the record a sweep writes (record_sweep); None for never
    or for a record that cannot be read."""
    try:
        with open(os.path.join(load_identity().agent_state_dir(), "branch-sweep.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        return None
    stamp = doc.get(top) if isinstance(doc, dict) else None
    return stamp if isinstance(stamp, str) else None


def fetched_at(top: str) -> float | None:
    """The modification time of the last fetch's FETCH_HEAD, as seconds: how old the counts' base is."""
    try:
        gitdir = read("rev-parse", "--absolute-git-dir").strip()
        return os.stat(os.path.join(gitdir, "FETCH_HEAD")).st_mtime
    except (Refused, OSError):
        return None


def report_json(top: str, current: str, dirty: int) -> int:
    """The counts of a plain report as one JSON object, for the control agent: no fetch (what it counts against
    is as old as `fetched_at` says), nothing changed. A count git could not give is null, never 0."""
    default = default_branch()
    if not default:
        say("the default branch of origin is unknown: origin/HEAD is unset and projects/registry.json names "
            "none for this working copy — nothing counted")
        return 3
    base = f"origin/{default}"
    if git.run(".", "rev-parse", "-q", "--verify", base, check=False).returncode != 0:
        say(f"no {base} here")
        return 3

    def count(n: str):
        return int(n) if n.isdigit() else None
    # No Landing here (no GitHub read, nothing fetched), so a worktree or branch that only landed by cherry-pick or squash is not
    # counted removable although a sweep would remove it: this undercounts. Apart from that, the count of what a sweep would
    # remove is the sweep's own by the registry rule: every worktree is kept when the registry cannot be read, and the
    # control agent reads this object to say how many are removable.
    global REGISTRY_UNREADABLE
    REGISTRY_UNREADABLE = live_sessions() is None
    load_jobs()
    listing = worktrees()
    main_wt = listing[0]["path"] if listing else ""
    wts = []
    for wt in listing:
        if wt["path"] == main_wt:
            continue
        n, why = worktree_state(wt, base, top)
        wts.append({"path": wt["path"], "branch": wt["branch"] or None, "ahead": count(n), "kept_because": why or None})
    # What the plain report would delete of the branches counted 0: not the current one, not one checked out in a worktree
    # that stays, not a wanted job's. A job list that cannot be read keeps every branch (null), never "none kept".
    staying = {wt["branch"] for wt, w in zip((x for x in listing if x["path"] != main_wt), wts) if w["kept_because"] and wt["branch"]}
    staying |= {x["branch"] for x in listing if x["path"] == main_wt and x["branch"]}
    job_branches = live_job_branches()
    branches = []
    for b in lines_of(read("for-each-ref", "--format=%(refname:short)", "refs/heads/")):
        if b == default:
            continue
        n = count(ahead(b, base))
        # Only a branch at 0 depends on the job list: one with commits off the base is known not deletable.
        deletable = (None if n is None else False if n != 0 else None if job_branches is None else
                     b != current and b not in staying and b not in job_branches)
        branches.append({"name": b, "ahead": n, "current": b == current, "deletable": deletable})
    print(json.dumps({"working_copy": top, "current": current, "dirty": dirty, "default": default, "base": base,
                      "fetched_at": fetched_at(top), "last_sweep": last_sweep(top), "branches": branches,
                      "worktrees": wts}, sort_keys=True), flush=True)
    return 0


def sweep_one(b: str, checked_out: set[str], base: str, landing: Landing | None = None) -> str:
    """Delete branch `b` if, counted again now, it is wholly on `base` or has landed there by another road (Landing),
    and say what was done in the report's words. Anything else — a count that cannot be had, a branch that is neither,
    a sha that cannot be read, a name git would take for an option, a branch that moved while it was judged, a
    refusal by git — is KEPT."""
    if b in checked_out:
        return f"KEPT {b} — checked out in a worktree that stays"
    sha = full = ""
    if not b.startswith("-"):
        try:
            s = git.run(".", "rev-parse", "--short", b, check=False)
            sha = s.stdout.strip() if s.returncode == 0 else ""
            f = git.run(".", "rev-parse", "--verify", f"refs/heads/{b}^{{commit}}", check=False)
            full = f.stdout.strip() if f.returncode == 0 else ""
        except git.GitError:
            sha = full = ""
    if not sha or not full:
        return f"KEPT {b}"
    # Counted again now, by the rule that said so before: ancestry, else the landing rules (the branch may have moved).
    n = ahead(b, base)
    rule = f"on {base} (ancestry)" if n == "0" else (landing.rule(full, b) if landing and n != "?" else None)
    if not rule:
        if not landing or n in ("0", "?"):
            return f"KEPT {b}"
        # A read that failed is "not known", said on stderr; only an answered "no" is "no longer landed".
        return f"KEPT {b} — its landing is not known (see stderr)" if landing.unknown else f"KEPT {b} — no longer landed when asked again"
    # The landing rules can wait on GitHub: a branch moved meanwhile was not judged.
    again = git.run(".", "rev-parse", "--verify", f"refs/heads/{b}^{{commit}}", check=False)
    if again.returncode != 0 or again.stdout.strip() != full:
        return f"KEPT {b} — it moved while it was judged ({full[:7]} -> {again.stdout.strip()[:7] or 'gone'})"
    try:
        d = git.run(".", "branch", "-q", "-D", b, check=False)
    except git.GitError as e:
        say(str(e))
        return f"KEPT {b}"
    if d.returncode != 0:
        if d.stderr:
            sys.stdout.flush()
            print(d.stderr, end="", file=sys.stderr, flush=True)
        return f"KEPT {b}"
    # The rule on its own line: the control agent's parser reads `deleted <b> (<sha>)` whole (control/branches_op.py).
    return f"deleted {b} ({sha})\n  because {rule}"


def remote_merged(base: str, mine: str, default: str, landing: Landing) -> list[tuple[str, str, str]]:
    """(branch, tip, rule) of every branch of origin under `mine` that `git ls-remote` has now and whose tip is an
    ancestor of `base`, or has landed by another road (Landing). The tip is the remote's, not the fetched ref's (a fetch without --prune keeps a ref the
    host deleted, and a push since the fetch moved the branch): a tip this clone does not have is not on `base`.
    An ls-remote that fails, or an ancestry git cannot answer, is said and drops the branch: unknown is not merged."""
    try:
        r = git.run(".", "ls-remote", "--heads", "origin", check=False, timeout=FETCH_TIMEOUT_S)
    except git.GitError as e:
        say(f"origin's branches cannot be listed ({e}); none removed there")
        return []
    if r.returncode != 0:
        say(f"origin's branches cannot be listed (git ls-remote exit {r.returncode}); none removed there")
        return []
    found: list[tuple[str, str, str]] = []
    for line in lines_of(r.stdout):
        sha, _, ref = line.partition("\t")
        name = ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else ""
        if not name.startswith(mine) or name == default or not re.fullmatch(r"[0-9a-f]{40,64}", sha):
            continue
        try:
            a = git.run(".", "merge-base", "--is-ancestor", sha, base, check=False)
        except git.GitError as e:
            say(f"could not tell whether {name} is on {base}: {e.reason}")
            continue
        if a.returncode == 0:
            found.append((name, sha, f"on {base} (ancestry)"))
        elif a.returncode in (1, 128):  # 128: the tip is not in this clone, so not on base by ancestry
            rule = landing.rule(sha, name)
            if rule:
                found.append((name, sha, rule))
        else:
            say(f"could not tell whether {name} is on {base}: exit {a.returncode}")
    return sorted(found)


def open_pull_request(branch: str) -> bool:
    """Whether an OPEN pull request has `branch` as its head; a GhError is the caller's (unknown is not none)."""
    rows = json.loads(gh.run(["pr", "list", "--head", branch, "--state", "open", "--json", "number"],
                             what="gh pr list"))
    if not isinstance(rows, list):
        raise ValueError("not a list")
    return bool(rows)


class Landing:
    """Whether a commit reached the default branch other than by ancestry (the owner, 2026-12-03: a squash or a
    cherry-pick leaves the branch's own commits off the default branch, and 23 such branches and 4 worktrees of one
    login stayed for ever). Two rules, each a fact and never a guess:
      cherry  the range base..tip has no merge commit (its resolution is no patch) and every commit's `git patch-id --verbatim`
              is among those of base's non-merge commits since the merge base (ADR-022 §5 rule 11, 2026-12-05). Verbatim keeps
              the whitespace that makes an indentation-only twin another program; no merge is simulated, because main may have
              changed the same code since the patch landed;
      pull    the tip is the head commit of a MERGED pull request into the default branch (gh pr list, searched by the
              sha and compared on headRefOid, never read from a list that may have been cut at its limit).
    Unknown is not landed: a git or GitHub read that fails says why and the commit stays. A GitHub read that failed
    ends the pull rule for the rest of the run, as the open-pull-request check does for origin."""

    SEARCH_LIMIT = 100

    def __init__(self, base: str, default: str):
        self.base, self.default = base, default
        self.gh_down = False
        # merge base -> verbatim patch-ids of the default branch's commits since it.
        self.base_id_sets: dict[str, set[str]] = {}
        # Whether the last rule() call met a read it could not make: its None is then "not known", never "no".
        self.unknown = False
        # worktree path -> the rule that let its unpushed commits go, for the removal line.
        self.worktree_rules: dict[str, str] = {}

    # git patch-id's default ignores whitespace, which for Python makes an indentation-only twin another program; --verbatim keeps it.
    # The patch carries its `index` line, so two binary changes with different blobs differ without --binary.
    PATCH_LOG = ("log", "-p", "--no-merges", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames")

    def patch_ids(self, *revs: str) -> list[str] | None:
        """The `patch-id --verbatim` of each non-merge commit in the range `revs` (git log's own revision arguments); a commit with no
        patch has none and is absent. None when git failed."""
        log = git.run(".", *self.PATCH_LOG, *revs, check=False)
        if log.returncode != 0:
            return None
        ids = git.run(".", "patch-id", "--verbatim", check=False, input=log.stdout)
        if ids.returncode != 0:
            return None
        return [row.split()[0] for row in lines_of(ids.stdout)]

    def base_ids(self, merge_base: str) -> set[str] | None:
        """The ids of the default branch's non-merge commits since `merge_base`, read once per merge base for the run: a branch is
        judged against them, never against one `git log -p` of its own."""
        if merge_base not in self.base_id_sets:
            ids = self.patch_ids(self.base, f"^{merge_base}")
            if ids is None:
                return None
            self.base_id_sets[merge_base] = set(ids)
        return self.base_id_sets[merge_base]

    def cherry(self, sha: str, name: str) -> str | None:
        try:
            if git.run(".", "cat-file", "-e", f"{sha}^{{commit}}", check=False).returncode != 0:
                return None  # not in this clone: nothing to compare, and not a failure to say
            merges = git.run(".", "rev-list", "--merges", "--count", f"{self.base}..{sha}", check=False)
            commits = git.run(".", "rev-list", "--no-merges", "--count", f"{self.base}..{sha}", check=False)
            mb = git.run(".", "merge-base", self.base, sha, check=False)
            counted = merges.returncode == 0 and commits.returncode == 0
            if counted and mb.returncode == 1:
                return None  # unrelated histories: an answer, not a failure
            if counted and mb.returncode == 0 and merges.stdout.strip() != "0":
                return None  # a merge's own resolution is no patch to compare
            mine = theirs = None
            if counted and mb.returncode == 0:
                mine = self.patch_ids(f"{self.base}..{sha}")
                theirs = self.base_ids(mb.stdout.strip())
        except git.GitError as e:
            say(f"could not tell whether {name} is patch-equivalent on {self.base}: {e.reason}")
            self.unknown = True
            return None
        if not counted or mb.returncode != 0:
            say(f"could not tell whether {name} is patch-equivalent on {self.base}: git read failed")
            self.unknown = True
            return None
        if mine is None or theirs is None:
            say(f"could not tell whether {name} is patch-equivalent on {self.base}: git patch-id failed")
            self.unknown = True
            return None
        # An empty commit has no id, so fewer ids than commits keeps the branch: nothing of it is on base to match.
        if not mine or len(mine) != int(commits.stdout.strip()) or not all(i in theirs for i in mine):
            return None
        return f"every commit has the same patch-id (git patch-id --verbatim) as a commit on {self.base} since the merge base"

    def merged_pull_request(self, sha: str, name: str) -> str | None:
        if self.gh_down:
            self.unknown = True
            return None
        try:
            rows = json.loads(gh.run(["pr", "list", "--state", "merged", "--search", sha, "--limit", str(self.SEARCH_LIMIT),
                                      "--json", "number,headRefOid,baseRefName"], what="gh pr list"))
            if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                raise ValueError("not a list of objects")
        except (gh.GhError, ValueError) as e:
            self.gh_down = True
            say(f"merged pull requests cannot be read ({e}); no branch is judged landed by its pull request, "
                f"and {name} is kept")
            self.unknown = True
            return None
        for r in rows:
            if r.get("headRefOid") == sha and r.get("baseRefName") == self.default and isinstance(r.get("number"), int):
                return f"its tip is the head of merged pull request #{r['number']} (squash-landed)"
        if len(rows) >= self.SEARCH_LIMIT:
            say(f"{self.SEARCH_LIMIT} pull requests answered the search for {name}: the list may be cut, so it is kept")
            self.unknown = True
        return None

    def rule(self, sha: str, name: str) -> str | None:
        """The rule that calls `sha` landed, or None; `sha` is a full commit id."""
        self.unknown = False
        if not re.fullmatch(r"[0-9a-f]{40,64}", sha or ""):
            return None
        return self.cherry(sha, name) or self.merged_pull_request(sha, name)


def remote_sweep(base: str, mine: str, default: str, delete: bool, landing: Landing, job_branches: set[str] | None) -> int:
    """The section "on origin, on main": this login's branches of origin that are on `base` or have landed there (Landing) and head no open
    pull request, listed, and with `delete` removed. Returns how many deletions were refused. Nothing is printed
    when there is none; gh failing ends the step, said, with nothing deleted past that point. A branch a live job names is kept,
    and every candidate is when the job list is unreadable (`job_branches` None), as for the local branches: origin's copy of a
    job's branch is the job's work, and a squash-landed one may still be its working branch."""
    candidates = remote_merged(base, mine, default, landing)
    if not candidates:
        return 0
    echo()
    echo(f"on origin, on {default}, would delete:" if not delete else f"on origin, on {default}, deleting:")
    refused = 0
    for name, sha, rule in candidates:
        # Indented, so control/branches_op.py KEPT_BRANCH (anchored at the line start) does not read it as a local branch.
        if job_branches is None:
            echo(f"  KEPT origin/{name} — the job list cannot be read")
            continue
        if name in job_branches:
            echo(f"  KEPT origin/{name} — the branch of a live job")
            continue
        try:
            if open_pull_request(name):
                echo(f"  KEPT origin/{name} — heads an open pull request")
                continue
        except (gh.GhError, ValueError) as e:
            echo(f"  skipped: pull requests cannot be read ({e}); no further branch of origin is judged")
            return refused
        if not delete:
            echo(f"  {name}")
            echo(f"    because {rule}")
            continue
        try:
            d = git.run(".", "push", "-q", "origin", f"--force-with-lease=refs/heads/{name}:{sha}",
                        "--delete", name, check=False, timeout=FETCH_TIMEOUT_S)
            ok = d.returncode == 0
            why = d.stderr.strip().splitlines()[-1] if d.stderr.strip() else f"exit {d.returncode}"
        except git.GitError as e:
            ok, why = False, e.reason
        if ok:
            echo(f"  deleted origin/{name} ({sha[:7]})")
            echo(f"    because {rule}")
        else:
            refused += 1
            echo(f"  KEPT origin/{name} — the delete was refused ({why})")
            say(f"origin/{name} not deleted: {why}")
    return refused


def git_top() -> str:
    try:
        top = git.toplevel(".")
    except git.GitError:
        top = None
    if not top:
        raise Refused("not in a git working copy")
    return top


def working_copies(top: str) -> list[str]:
    """Every working copy of this login in the projects directory (the one above this checkout): a directory of
    its own `.git` (a linked worktree has a `.git` file, and is swept through its main copy) that this login owns."""
    workspace = os.path.dirname(os.path.realpath(top))
    found = []
    for name in sorted(os.listdir(workspace)):
        path = os.path.join(workspace, name)
        try:
            if os.path.isdir(os.path.join(path, ".git")) and not os.path.islink(path) and os.stat(path).st_uid == os.geteuid():
                found.append(path)
        except OSError:
            continue
    return found


def sweep_all(top: str) -> int:
    """`--sweep` in every working copy, each with its own fetch. One that refuses (no fetch, changes, no default
    branch) is named and skipped, and the rest are swept: the status is 1 when any was skipped."""
    skipped: list[str] = []
    # Run from a linked worktree, the sweep of its main copy would not know it is the one standing here.
    here = [top, os.path.realpath(top)]
    os.environ["AGENT_FABRIC_BRANCHES_KEEP"] = "\n".join([*here, os.environ.get("AGENT_FABRIC_BRANCHES_KEEP", "")])
    for copy in working_copies(top):
        echo()
        echo(f"== {copy}")
        try:
            os.chdir(copy)
            rc = run(["--sweep"], scratch=False)
        except (Refused, git.GitError) as e:
            say(str(e))
            rc = 2
        if rc != 0:
            skipped.append(f"{copy} (exit {rc})")
    echo()
    echo("session scratch:")
    sweep_sessions()
    if skipped:
        # Exit 1 is also a completed, recorded sweep whose delete of a branch on origin was refused: said, not left to read as unswept.
        note = " — exit 1 also means a delete on origin was refused (the copy was swept)" if any(x.endswith("(exit 1)") for x in skipped) else ""
        echo(f"skipped, not swept or not recorded: {', '.join(skipped)}{note}")
        return 1
    return 0


def run(argv: list[str], scratch: bool = True) -> int:
    first = argv[0] if argv else ""
    sweep = False
    branches = True
    if first == "":
        pass
    elif first == "--sweep":
        sweep = True
        if len(argv) > 1 and argv[1] == "--all":
            return sweep_all(git_top())
        if len(argv) > 1 and argv[1] not in ("--worktrees",):
            say(f"unknown argument '{argv[1]}' (--sweep takes --all or --worktrees)")
            return 2
        branches = not (len(argv) > 1 and argv[1] == "--worktrees")
    elif first == "--json":
        pass
    elif first in ("-h", "--help"):
        print(HELP, flush=True)
        return 0
    else:
        say(f"unknown argument '{first}' (--sweep)")
        return 2

    try:
        top = git.toplevel(".")
    except git.GitError:
        top = None
    if not top:
        say("not in a git working copy")
        return 2
    os.chdir(top)
    r = git.run(".", "symbolic-ref", "-q", "--short", "HEAD", check=False)
    current = r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else "(detached)"
    dirty = len(lines_of(read("status", "--porcelain")))

    if first == "--json":
        return report_json(top, current, dirty)
    echo(f"working copy: {top}")
    echo(f"on: {current}{f'  — {dirty} uncommitted change(s)' if dirty else ''}")
    if sweep and dirty:
        say("uncommitted changes here; commit or stash them first — nothing deleted")
        return 2

    # Fetched first: git 2.48 and later set a missing origin/HEAD on fetch,
    # so the default branch is read from what the fetch left. What it names
    # before the fetch is only for the failure's message.
    try:
        pre = git.run(".", "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD", check=False)
        stale = pre.stdout.strip() if pre.returncode == 0 and pre.stdout.strip() else "default branch"
    except git.GitError:
        stale = "default branch"
    try:
        fetched = git.run(".", "fetch", "-q", "origin", check=False, timeout=FETCH_TIMEOUT_S)
        failed = fetched.returncode != 0
        err = (fetched.stdout + fetched.stderr).split("\n", 1)[0] if failed else ""
    except git.GitError as e:
        failed, err = True, e.reason
    if failed:
        say(f"git fetch origin failed ({err}); counting against a stale {stale} would call merged work "
            "unmerged — nothing done")
        return 2
    default = default_branch()
    if not default:
        say("the default branch of origin is unknown: origin/HEAD is unset (the fetch did not set it; git remote "
            "set-head origin --auto does) and projects/registry.json names none for this working copy — "
            "nothing counted")
        return 2
    base = f"origin/{default}"
    if git.run(".", "rev-parse", "-q", "--verify", base, check=False).returncode != 0:
        say(f"no {base} here")
        return 2
    refs = remote_refs(f"refs/remotes/{base}")
    landing = Landing(base, default)
    registry = live_sessions()
    LIVE_CWDS[:] = registry[1] if registry is not None else []
    global REGISTRY_UNREADABLE
    REGISTRY_UNREADABLE = registry is None
    # A live job's branch is never deleted, whichever rule says it landed (a queued job's branch sits at the default branch's tip
    # and is meant to stay; a squash-landed one may still be the job's working branch). A list that cannot be read keeps every
    # branch that would go only because it is landed: a branch a live job names cannot be told from another.
    job_branches = live_job_branches()
    if load_jobs() is None:
        say("the job list of this login cannot be read: no worktree is removed, because a worktree a live job names "
            "cannot be told from another")
    if job_branches is None:
        say("the job list of this login cannot be read: no branch is deleted for being landed, because a branch a live job "
            "names cannot be told from another")
    if registry is None:
        say(f"the sessions of this login cannot be listed ({sessions_dir()}): no worktree is removed, because the "
            "directory a live session stands in cannot be told from another (branches are still deleted)")

    identity = load_identity()
    host, login = identity.current_host(), identity.current_agent()
    mine = f"{host}/{login}/"

    # Worktrees first: a branch checked out in one cannot be deleted until
    # the worktree is gone.
    listing = worktrees()
    echo()
    echo("worktrees:")
    wt_remove: list[str] = []
    wt_count = 0
    main_wt = listing[0]["path"] if listing else ""
    # Kept whatever its count: the worktree this runs in (run from a linked
    # one, it is the session's own cwd), a locked one (someone is using it),
    # and one holding ignored files (a .env, a build its tool did not tag as a cache) that removal deletes.
    for wt in listing:
        path = wt["path"]
        if path == main_wt:
            continue
        wt_count += 1
        n, why = worktree_state(wt, base, top, refs, landing)
        echo(f"  {n:<3} {path}  {wt['branch'] or '(detached)'}  {why or 'clean'}")
        if not why:
            wt_remove.append(path)
    if not wt_count:
        echo("  (none besides the main one)")

    echo()
    echo(f"branches (commits not on {base}):")
    zero: list[str] = []
    held: list[str] = []
    unknown: list[str] = []
    landed: dict[str, str] = {}
    kept: list[str] = []
    for b in lines_of(read("for-each-ref", "--format=%(refname:short)", "refs/heads/")):
        if b == default:
            continue
        n = ahead(b, base)
        try:
            u = git.run(".", "rev-parse", "--abbrev-ref", f"{b}@{{u}}", check=False)
            # Replicated from the bash: a failed `rev-parse --abbrev-ref`
            # (the remote-tracking ref pruned, the configured upstream
            # still naming it) printed the spec itself before it failed, and
            # `|| echo -` then added its own line, so the report shows
            # "b@{u}" over "-". A parser downstream of this output reads
            # that shape; fixing it is its own change.
            up = (u.stdout if u.returncode == 0 else u.stdout + "-\n").rstrip("\n")
        except git.GitError:
            up = "-"
        owner = ""
        if up.startswith("origin/"):
            rest = up[len("origin/"):]
            if not rest.startswith(mine) and rest.count("/") >= 2:
                owner = "  (tracks another agent's branch: never delete or push to the remote)"
        if b == current:
            owner += "  (current)"
        echo(f"  {n:<3} {b}  upstream={up}{owner}")
        rule = None
        if n == "0" and b != current:
            rule = f"on {base} (ancestry)"
        elif n != "0" and n != "?" and b != current and not b.startswith("-"):
            tip = git.run(".", "rev-parse", "--verify", "-q", f"refs/heads/{b}^{{commit}}", check=False)
            rule = landing.rule(tip.stdout.strip(), b) if tip.returncode == 0 else None
        if rule is None:
            if n != "0":
                kept.append(b)
        elif job_branches is None:
            echo("      (the job list cannot be read: kept)")
            unknown.append(b)
        elif b in job_branches:
            echo("      (the branch of a live job: kept)")
            held.append(b)
        elif n == "0":
            zero.append(b)
        else:
            landed[b] = rule

    if landed:
        echo()
        echo(f"landed on {default} without being on it (squash or cherry-pick), "
             f"{'deleting' if sweep else 'would delete'}:")
        for b, rule in landed.items():
            echo(f"  {b} — {rule}")

    for b in kept:
        echo()
        pr = pull_requests(pr_head(b))
        echo(f"  {b} — pull request: {pr or 'none'}")
        # A merged PR whose commits are not on the default branch was
        # squashed, or its history rewritten: the count cannot prove it
        # merged, the person can.
        if "MERGED" in pr:
            echo(f"      (merged, but these commits are not on {default}: squashed or rewritten — the person's decision)")
        try:
            log = git.run(".", "log", "--oneline", f"{base}..{b}", check=False)
            if log.returncode != 0:
                say(f"could not list the commits of {b}: {log.stderr.strip().splitlines()[-1] if log.stderr.strip() else f'exit {log.returncode}'}")
            for line in lines_of(log.stdout):
                echo(f"      {line}")
        except git.GitError as e:
            say(f"could not list the commits of {b}: {e.reason}")

    remote_refused = remote_sweep(base, mine, default, False, landing, job_branches) if branches and not sweep else 0
    if not sweep:
        echo()
        if unknown:
            echo(f"kept, the job list cannot be read: {' '.join(unknown)}")
        echo(f"safe to delete (0): {' '.join(zero) or 'none'}; worktrees: {' '.join(wt_remove) or 'none'}. "
             "fabric-branches --sweep deletes exactly those, the landed ones above, and the list of origin above.")
        return 0

    echo()
    for p in wt_remove:
        removed = False
        # Counted again now: a worktree that changed since the report is kept, with what changed.
        fresh = [w for w in worktrees() if w["path"] == p]
        why = worktree_state(fresh[0], base, top, refs, landing)[1] if fresh else "gone"
        size = tree_bytes(p) if not why else 0
        if not why:
            try:
                rm = git.run(".", "worktree", "remove", p, check=False, timeout=REMOVE_TIMEOUT_S)
                removed = rm.returncode == 0
                if not removed and rm.stderr:
                    sys.stdout.flush()
                    print(rm.stderr, end="", file=sys.stderr, flush=True)
            except git.GitError as e:
                say(str(e))
        # The line the control agent parses (control/branches_op.py REMOVED_WORKTREE) stays as it was; the size follows.
        if removed:
            echo(f"removed worktree {p}")
            echo(f"  freed {human(size)}")
            if p in landing.worktree_rules:
                echo(f"  because its commits are on no remote but have landed: {landing.worktree_rules[p]}")
        else:
            echo(f"KEPT worktree {p}")
            if why:
                echo(f"  because {why}")
    pr_ = git.run(".", "worktree", "prune", check=False)
    if pr_.stderr:
        sys.stdout.flush()
        print(pr_.stderr, end="", file=sys.stderr, flush=True)
    # A branch checked out in a worktree that stays cannot be deleted; it is
    # kept with the reason rather than handed to git to refuse.
    try:
        checked_out = {w["branch"] for w in worktrees() if w["branch"]}
    except Refused as e:
        say(f"{e}: no branch was deleted")
        return 2
    for b in [*zero, *landed] if branches else []:
        echo(sweep_one(b, checked_out, base, landing))
    # In the line the control agent parses (control/branches_op.py KEPT_BRANCH), so its row lists what the sweep chose to keep.
    for b in held if branches else []:
        echo(f"KEPT {b} — the branch of a live job")
    for b in unknown if branches else []:
        echo(f"KEPT {b} — the job list cannot be read")
    if branches:
        remote_refused = remote_sweep(base, mine, default, True, landing, job_branches)
    if kept:
        echo(f"kept, with commits off {default}: {' '.join(kept)} — work still owed, or the person's decision")
    if scratch:
        echo()
        echo("session scratch:")
        sweep_sessions()

    rc = 1 if remote_refused else 0
    try:
        # Only a sweep that judged branches is "last swept": `--sweep --worktrees` (what fabric-jobs switch runs) deletes
        # none, and stamping it made every copy read as swept while its merged branches piled up (j1349).
        if branches:
            record_sweep(top)
    except Exception as e:  # noqa: BLE001
        say(f"the sweep could not be recorded ({type(e).__name__}: {e}); the session-start hook will ask for another")
        rc = 1
    echo()
    try:
        listing_out = git.run(".", "branch", check=False)
    except git.GitError as e:
        say(str(e))
        return 1
    sys.stdout.write(listing_out.stdout)
    sys.stdout.flush()
    if listing_out.returncode != 0:
        say(f"git branch failed ({listing_out.stderr.strip() or listing_out.returncode})")
        rc = 1
    return rc


def main() -> int:
    # SIGPIPE stays ignored, as Python leaves it: a closed stdout raises
    # BrokenPipeError and the sweep stops where it is, between two
    # deletions, never in the middle of one.
    sys.stdout.reconfigure(errors="surrogateescape")
    sys.stderr.reconfigure(errors="surrogateescape")
    try:
        return run(sys.argv[1:])
    except Refused as e:
        say(str(e))
        return 2
    except git.GitError as e:
        say(str(e))
        return 2
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 141


if __name__ == "__main__":
    sys.exit(main())
