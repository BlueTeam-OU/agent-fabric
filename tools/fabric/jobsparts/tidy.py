"""tools/fabric/jobsparts/tidy.py — `fabric-jobs tidy [--dry-run]`: the build output of every checkout of this login that no open
job holds (the owner, 2026-10-27: /home reached 97%, about 380 GB of Rust `target` directories in four accounts, mostly the
worktrees `switch` never left). A part of tools/fabric/jobs.py, whose docstring is the contract; run daily by a user timer
as the account.

Contract. The trees are the directories directly under ~/projects that have a `.git` (a working copy, a linked worktree, a
session checkout); a link, a tree another uid owns and a tree on another filesystem than ~/projects are kept, said. A tree
that is, holds or lies in the `worktree` or `working copy` of a job that is active, queued, paused or blocked is left alone
whole, except a main clone (its `.git` a directory) named, in either field, only by jobs that are not active: only an active job
holds a main clone (the coordinator's rulings of 2026-12-01: a read-back job queued behind others pinned the project's whole
build output). A linked worktree named only by jobs that are not active is released the same way when the commit checked out in
it is an ancestor of the remote default branch as last fetched (`origin/HEAD`, else the one of `origin/main` and `origin/master`
that exists; ADR-010 amendment 2026-12-15, j1469): its work has landed, so its build output belongs to no job. Nothing is fetched.
A head not on that ref, a ref that cannot be read, and git that cannot be asked keep the worktree held; an active job still holds
any tree, and a tree both a held and a released job name is held. A process of this uid standing in it, an idle shell included, still keeps it, and the kept line names that process
(`process <pid> (<comm>)`) or says `process table unreadable`, never the job. In every other tree, leave_targets' rules apply to a `target` beside a Cargo.toml and to a `node_modules` beside a
package.json, at any depth, where switch stops at 4 levels: kept, with the reason, when a process of this uid stands in it, stands anywhere in the checkout (the nearest directory above it with a `.git`: a build at its crate, a subagent in its worktree) or has a file under it open, mapped (a loaded library) or running (`process <pid> (<comm>) ...`, j206; open files that cannot be listed keep everything), when its `.cargo-lock` is
held, when a cargo configuration points the target elsewhere, a link, another filesystem, git tracks a file under it or cannot be asked, or
anything in it belongs to another uid;
whatever cannot be told is kept. A delivered job is not open here: its work is on a branch, and a build is cheaper than a full
disk. The first line names the job list that decides (its path), so a timer's journal says which one was read. A job list that is
absent while ~/projects holds any tree refuses: nothing removed, exit 1, the path said — read_jobs reads a missing file as "no
jobs", which under a state directory the sessions do not use would free the worktrees of every active job; an empty list that is
there is a new account's and stays valid. One line per directory, then the total. Exit 0 unless the job list is absent (with trees) or cannot be read, or ~/projects cannot be read: then nothing is
removed and the reason is said; a missing ~/projects is a fact, not an unreadable one (an account that has no checkouts).
A tree kept because an open job holds it says how much build output it keeps (measured, never removed; unknown said as unknown; `no build output` where there is none). The run says `looking at N checkout(s) under <projects>`, and a tree with nothing to say gets `checked <tree>: no build output`. The last
line is a warning when the filesystem under ~/projects is 85% full or more. --dry-run says what would go and removes nothing.

`--idle` (j250, the owner 2026-12-18: /home filled five times with 78-167 GB targets that open jobs and standing sessions kept) is the
sweep of build output nobody is using, run every 15 minutes by a user timer. It does not read the job list: an open job keeps nothing.
A build directory goes when no process of this uid has its cwd inside it or a file open, mapped or running under it (a process standing elsewhere
in the checkout, an idle shell or the session itself, keeps nothing), its .cargo-lock is free, git tracks nothing under it, and nothing
under it, a directory included, changed within the quiet threshold: 3 h, or 15 min when the filesystem holding $HOME has less than 10 %
free (control/space.py; a disk that cannot be read is not low, said). The change is checked before the scan and again just before the
removal. `--quiet-minutes N` (N >= 1, else exit 2) replaces the threshold. Same lines, `freed:` and exit codes as above; no job-list refusal."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from fabric_jobs.base import HERE, OPEN, STATES, _load, identity
from fabric_jobs import leave_targets as lt, vcs

HOLDING = tuple(s for s in OPEN if s != "delivered")
# The filesystem under ~/projects warns from here: a disk that is full stops every agent of the host at once (it filled twice, 2026-10-20
# and 2026-11-13, with targets that open jobs held, which tidy rightly keeps), and 85 % leaves a day to act on the line.
WARN_USED_PERCENT = 85


# The idle sweep (j250, the owner 2026-12-18: /home filled five times, each time with 78-167 GB targets in job copies that tidy keeps
# because a job is open or a session stands in the copy). Build output is unused when nothing under it changed for this long; a
# disk below space.LOW_FREE_PERCENT free cuts it, because at that point a rebuild is cheaper than a stopped host.
IDLE_QUIET_S = 3 * 3600
IDLE_QUIET_LOW_DISK_S = 15 * 60
DISK_USAGE = shutil.disk_usage      # the test's seam: the disk reading, never a sleep or a fake clock


class Unreadable(Exception):
    """The job list or ~/projects could not be read: nothing is removed."""


def held_paths() -> tuple[dict[str, str], dict[str, str]] | None:
    """({real path: job id} of every worktree and working copy an open job holds, {real path: job id} of the main clones and the
    landed linked worktrees only a non-active job names); None when there is no job list at all."""
    try:
        os.stat(identity.jobs_path())      # follows a link: a dangling one is absent
    except FileNotFoundError:      # not read_jobs' empty list: absent is unknown, an empty list that is there is a fact
        return None
    except OSError as e:
        raise Unreadable(f"the job list cannot be read ({e.strerror or e})") from None
    try:
        doc = identity.read_jobs()
    except (SystemExit, OSError) as e:      # read_jobs refuses a corrupt list or another host's with SystemExit
        raise Unreadable(f"the job list cannot be read ({e})") from None
    held: dict[str, str] = {}
    released: dict[str, str] = {}
    for job in doc["jobs"]:
        if not isinstance(job, dict) or not isinstance(job.get("id"), str):
            raise Unreadable("the job list holds an entry that is not a job")
        if job.get("state") not in STATES:
            raise Unreadable(f"{job['id']} has a state this tool does not know")      # unknown is not "closed"
        if job.get("state") not in HOLDING:
            continue
        for field in ("worktree", "working_copy"):
            path = job.get(field)
            if path is None:
                continue
            if not isinstance(path, str):
                raise Unreadable(f"{job['id']} has a {field} that is not a path")
            if not path:
                continue
            real = os.path.realpath(path)
            # Only an ACTIVE job holds a main clone, whatever field names it (the coordinator's rulings, 2026-12-01: a read-back
            # job queued behind others pinned the project's whole build output; `pause` records the toplevel it ran in as the
            # worktree). A linked worktree (its `.git` a file) stays held unless its head has landed (head_landed). A process standing in a released tree
            # still keeps it: that is decided per tree, where the line can name the process.
            if job["state"] != "active" and (is_main_clone(real) or head_landed(real)):
                released[real] = job["id"]
                continue
            held[real] = job["id"]
    return held, released      # tidy_tree reads held first, so an active job's hold wins over another job's release of the same clone


def default_ref(real: str) -> str | None:
    """The remote default branch ref of the checkout, as last fetched: origin/HEAD, else the only one of origin/main and
    origin/master that exists. Both existing is ambiguous and None, like an unreadable ref: unknown stays held, never a guess."""
    def ref_exists(ref: str) -> bool:
        return git_ask(real, "rev-parse", "--verify", "-q", ref + "^{commit}").returncode == 0
    p = git_ask(real, "symbolic-ref", "-q", "refs/remotes/origin/HEAD")
    if p.returncode == 0:
        ref = p.stdout.strip()
        return ref if ref.startswith("refs/remotes/origin/") and ref_exists(ref) else None
    if p.returncode != 1:      # 1 is "not a symbolic ref"; anything else is git failing
        return None
    found = [r for r in ("refs/remotes/origin/main", "refs/remotes/origin/master") if ref_exists(r)]
    return found[0] if len(found) == 1 else None


def git_ask(real: str, *args: str) -> subprocess.CompletedProcess:
    """git in `real`, no shell, bounded; a git that is missing or hangs answers as a failure (returncode 127)."""
    # vcs._AIMING stripped: an inherited GIT_DIR would make git answer for another repository, and a worktree that has not landed
    # would read as landed.
    env = {k: v for k, v in os.environ.items() if k not in vcs._AIMING}
    try:
        return subprocess.run(["git", "-C", real, *args], capture_output=True, text=True, timeout=30, check=False, env=env)
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return subprocess.CompletedProcess(args, 127, "", "")


def head_landed(real: str) -> bool:
    """A linked worktree whose checked-out commit is an ancestor of the remote default branch as last fetched. Offline. Not
    landed, or not known to be: False, and the tree stays held."""
    try:
        if not os.path.isfile(os.path.join(real, ".git")) or os.path.islink(os.path.join(real, ".git")):
            return False
    except OSError:
        return False
    ref = default_ref(real)
    if ref is None:
        return False
    head = git_ask(real, "rev-parse", "--verify", "-q", "HEAD^{commit}")
    return head.returncode == 0 and git_ask(real, "merge-base", "--is-ancestor", head.stdout.strip(), ref).returncode == 0


def standing(real: str) -> str | None:
    """Why a released tree is kept after all: "process <pid> (<comm>) stands in <what it keeps>" for a live process of this uid
    with its cwd in it; when the process table cannot be read, that and the cause (unknown stays held, and the line must not claim
    a process that was never seen); None when none stands there."""
    what = "a main clone" if is_main_clone(real) else "a worktree whose head is on the remote default branch"
    me = os.getpid()      # tidy's own directory is the timer unit's, never a process standing in the clone (as in users())
    try:
        for pid, comm, cwd in lt.live_procs():
            if pid != me and (cwd == real or cwd.startswith(real + os.sep)):
                return f"process {pid} ({comm}) stands in {what} no active job holds"
    except lt.Unknown as e:
        return f"process table unreadable ({e}); a process may stand in {what} no active job holds"
    return None


def is_main_clone(real: str) -> bool:
    """A main clone's `.git` is a directory; a linked worktree's is a file naming it. Neither (or unreadable) is not a main clone:
    unknown stays held."""
    try:
        return os.path.isdir(os.path.join(real, ".git")) and not os.path.islink(os.path.join(real, ".git"))
    except OSError:
        return False


def trees(projects: str) -> list[str]:
    try:
        names = sorted(os.listdir(projects))
    except OSError as e:
        raise Unreadable(f"{projects} cannot be read ({e.strerror or e})") from None
    return [os.path.join(projects, n) for n in names if os.path.lexists(os.path.join(projects, n, ".git"))]


def held_output(real: str) -> str:
    """What a tree an open job holds keeps on disk: its build output, measured and not removed. A tree kept whole was never
    measured, so the targets that filled /home were invisible to the sweep that was kept from touching them. A size that cannot
    be read is said as unknown, never as zero."""
    # os.walk says nothing of a directory it cannot list: both walks collect what they could not see, and any of it makes the
    # size unmeasurable, said so, never a smaller number or none.
    errors: list[OSError] = []
    mounts: list[str] = []      # a mount is not entered: what is behind it is unknown, and "none" would say it is clean
    try:
        found, _ = lt.find_targets(real, lt.BUILD_OUTPUT, errors, max_depth=None, mounts=mounts)
        seen: set[tuple[int, int]] = set()
        total = 0
        for target in found:
            for dirpath, _dirs, files in os.walk(target, followlinks=False, onerror=errors.append):
                for name in files:
                    st = os.lstat(os.path.join(dirpath, name))
                    if (st.st_dev, st.st_ino) not in seen:
                        seen.add((st.st_dev, st.st_ino))
                        total += st.st_blocks * 512
    except OSError as e:
        return f"; its build output could not be measured ({e.strerror or e})"
    if errors:
        e = errors[0]
        return f"; its build output could not be measured ({e.strerror or e}: {e.filename})"
    if mounts:
        return f"; its build output could not be measured (another filesystem at {mounts[0]}, not entered)"
    return f"; its build output is {lt.human(total)}" if found else "; no build output"


def disk_line(path: str) -> str | None:
    """A warning line when the filesystem holding `path` is WARN_USED_PERCENT full, None when it is not or cannot be asked."""
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return None
    used = 100 * (usage.total - usage.free) // usage.total if usage.total else 0
    if used < WARN_USED_PERCENT:
        return None
    return f"warning: the filesystem under {path} is {used}% full, {lt.human(usage.free)} free"


def tidy_tree(tree: str, projects_dev: int, held: dict[str, str], released: dict[str, str], cwds: list[str], why_blind: str, dry_run: bool,
              busy: tuple[list[tuple[int, str, str]], list[tuple[int, str, str]]] | None = None, quiet_since: float | None = None,
              resnap=None) -> tuple[list[str], int]:
    if os.path.islink(tree):
        return [f"kept {tree}: a link, not followed"], 0
    real = os.path.realpath(tree)
    for path, job in held.items():
        if lt.overlaps(real, path):
            return [f"kept {tree}: it is, holds or lies in a checkout of open job {job}{held_output(real)}"], 0
    merged = ""
    for path in released:
        if lt.overlaps(real, path):
            if who := standing(path):
                return [f"kept {tree}: {who}{held_output(real)}"], 0
            if not is_main_clone(path):
                merged = f"released {tree}: its head is on the remote default branch and no active job holds it (merged head)"
    st = os.lstat(real)
    if st.st_uid != os.getuid():
        return [f"kept {tree}: owned by another account"], 0
    if st.st_dev != projects_dev:
        return [f"kept {tree}: on another filesystem"], 0
    mounts: list[str] = []
    unseen: list[OSError] = []      # os.walk says nothing of a directory it cannot list: its build output would read as none
    found, links = lt.find_targets(real, lt.BUILD_OUTPUT, unseen, max_depth=None, mounts=mounts)
    lines = ([merged] if merged else []) + [f"kept {t}: a link, not followed" for t in links] + [f"kept {m}: another filesystem, not entered" for m in mounts]
    lines += [f"warning: {e.filename or tree} could not be searched for build output ({e.strerror or e})" for e in unseen]
    freed = 0
    for t in found:
        try:
            line, n = lt.judge(t, real, st.st_dev, cwds, why_blind, dry_run, busy, quiet_since, resnap)
        except Exception as e:      # one directory's failure is its own line: the others are still judged
            line, n = f"warning: {t} not removed: {type(e).__name__}: {e}", 0
        lines.append(line)
        freed += n
    if not found and not links and not mounts and not unseen:
        lines.append(f"checked {tree}: no build output")      # a 0 B run must show what it looked at, or it cannot be checked
    return lines, freed


def idle_threshold(home: str, override_minutes: int | None) -> tuple[int, str]:
    """(quiet seconds, why). The disk reading that cannot be made is not "low": the normal threshold, said."""
    if override_minutes is not None:
        return override_minutes * 60, "set by --quiet-minutes"
    # Loaded here, not at import: every verb of jobs.py imports this part, and a fixture fabric copy without control/ must still run them.
    space = _load("fabric_space", os.path.join(HERE, "control", "space.py"))
    s = space.section(home, DISK_USAGE)
    if s["status"] == "ok" and s["low"]:
        return IDLE_QUIET_LOW_DISK_S, f"the disk is low ({s['free_percent']}% free)"
    if s["status"] != "ok":
        return IDLE_QUIET_S, f"the disk could not be read ({s['reason']})"
    return IDLE_QUIET_S, f"the disk has {s['free_percent']}% free"


def idle(args) -> int:
    """`fabric-jobs tidy --idle`: tidy's judge with the job list left out. An open job is no reason to keep build output; a process
    that stands in the target or holds a file under it, a held cargo lock, and any change under it newer than the threshold are.
    A process that merely stands elsewhere in the checkout (an idle shell, the session itself) is not: that kept 110 GB for hours."""
    if args.quiet_minutes is not None and args.quiet_minutes < 1:
        # 0 or less puts the cutoff at or after now: every target would read as quiet, the gate silently off.
        print("fabric-jobs: tidy --idle: --quiet-minutes must be at least 1; nothing was removed", file=sys.stderr)
        return 2
    home = os.path.realpath(os.path.expanduser("~"))
    projects = os.path.join(home, "projects")
    quiet_s, why = idle_threshold(home, args.quiet_minutes)
    print(f"idle sweep: build output unused for {quiet_s // 60} min goes ({why}); open jobs do not keep it")
    if not os.path.lexists(projects):
        print(f"nothing to sweep: {projects} does not exist")
        return 0
    try:
        found = trees(projects)
        projects_dev = os.stat(projects).st_dev
    except (Unreadable, OSError) as e:
        print(f"fabric-jobs: tidy --idle: {e}; nothing was removed", file=sys.stderr)
        return 1
    try:
        # The first snapshot serves the cheap early checks of every target; each target is judged again on a fresh one before its removal (resnap).
        cwds, why_blind = lt.live_cwds(), ""
        busy = ([], lt.live_files())      # no process list: only a file held under the target counts, not a cwd elsewhere in the checkout
    except lt.Unknown as e:
        cwds, why_blind, busy = [], str(e), None
    cutoff = time.time() - quiet_s

    def resnap():
        # Per target, just before its removal: the walk of the others takes minutes. An unreadable /proc raises Unknown: kept.
        return lt.live_cwds(), ([], lt.live_files())
    total = 0
    print(f"looking at {len(found)} checkout(s) under {projects}")
    for tree in found:
        try:
            lines, freed = tidy_tree(tree, projects_dev, {}, {}, cwds, why_blind, args.dry_run, busy, cutoff, resnap)
        except Exception as e:      # one tree's failure is its own line
            lines, freed = [f"warning: {tree} not swept: {type(e).__name__}: {e}"], 0
        for line in lines:
            print(line)
        total += freed
    print(f"{'would free' if args.dry_run else 'freed'}: {lt.human(total)}")
    warning = disk_line(projects)
    if warning:
        print(warning)
    return 0


def tidy(args) -> int:
    if args.idle:
        return idle(args)
    if args.quiet_minutes is not None:
        print("fabric-jobs: tidy: --quiet-minutes belongs to --idle", file=sys.stderr)
        return 2
    projects = os.path.join(os.path.realpath(os.path.expanduser("~")), "projects")
    print(f"job list: {identity.jobs_path()}")
    try:
        both = held_paths()
        held, released = both if both is not None else (None, {})
        if not os.path.lexists(projects):
            print(f"nothing to tidy: {projects} does not exist")
            return 0
        found = trees(projects)
        projects_dev = os.stat(projects).st_dev
        if held is None and found:
            raise Unreadable(f"the job list {identity.jobs_path()} does not exist, so no open job's worktree can be told from a closed one")
    except (Unreadable, OSError) as e:
        print(f"fabric-jobs: tidy: {e}; nothing was removed", file=sys.stderr)
        return 1
    busy = None
    try:
        cwds, why_blind = lt.live_cwds(), ""
        # j206: a build is a process at its crate with files open in target/, which no directory check sees; the same run reads both.
        busy = (lt.live_procs(), lt.live_files())
    except lt.Unknown as e:
        cwds, why_blind = [], str(e)
    total = 0
    print(f"looking at {len(found)} checkout(s) under {projects}")
    for tree in found:
        try:
            lines, freed = tidy_tree(tree, projects_dev, held, released, cwds, why_blind, args.dry_run, busy)
        except Exception as e:      # one tree's failure is its own line
            lines, freed = [f"warning: {tree} not tidied: {type(e).__name__}: {e}"], 0
        for line in lines:
            print(line)
        total += freed
    print(f"{'would free' if args.dry_run else 'freed'}: {lt.human(total)}")
    warning = disk_line(projects)
    if warning:
        print(warning)
    return 0
