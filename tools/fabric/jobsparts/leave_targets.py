"""tools/fabric/jobsparts/leave_targets.py — the cargo targets `switch` clears from the worktree of the job it leaves (j75, the owner
2026-10-21: /home filled twice in a day, one project's target is 60 to 75 GB and every job worktree builds its own), and the judge
`tidy` (tidy.py, j90) applies to those and to `node_modules`. A part of tools/fabric/jobs.py, whose docstring is the contract.

Contract. Only the old job's `worktree` field is read: never its `working copy` or another job's (a main checkout other jobs share:
a field at, above or below one is refused), only a linked worktree, nothing outside the login's home, nothing when the field is unset or the directory is
gone. In it, each directory named `target` beside a Cargo.toml, at most 4 levels below the worktree, is removed — links are
never followed (a `target` that is one is kept), and a filesystem boundary is never crossed (a `target` holding another mount
is kept whole). One is kept, with the reason, when a process of this uid stands in it or anywhere in the checkout around it, or holds a file under it open or mapped (a loaded library; j210, as tidy; not the
session that runs `switch` nor its parents; a process of that session's own tree standing there without a file under it open or mapped does not keep it
either, j212), when its `.cargo-lock` is held (a build
is running), when a cargo configuration at or above it points the target directory outside the worktree, when git tracks a file
under it or cannot be asked, or when a file in it belongs to another uid. Whatever cannot
be told is kept: unknown is never "free to remove". One line per directory; a failure is a warning line, never a refusal:
the job's settlement already happened. One shared CARGO_TARGET_DIR per login is not an alternative (binaries bake in
CARGO_MANIFEST_DIR, so a build shared between worktrees runs stale paths)."""
from __future__ import annotations

import fcntl
import os
import shutil
import time
from typing import Callable
from fabric_jobs import vcs
from fabric_jobs.base import session_proc

MAX_DEPTH = 4
CARGO = (("target", "Cargo.toml"),)
# What `tidy` clears besides: a directory is build output only beside the file that makes it one.
BUILD_OUTPUT = CARGO + (("node_modules", "package.json"),)
TRACKED_TIMEOUT_S = 30
CONFIGS = (os.path.join(".cargo", "config.toml"), os.path.join(".cargo", "config"))
LOCK_DEPTH = 3      # target/<triple>/<profile>/.cargo-lock is the deepest place cargo puts it


class Unknown(Exception):
    """A fact about a target that could not be read: the target is kept."""


def human(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"


def human_age(seconds: float) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 3600} h {seconds % 3600 // 60} min" if seconds >= 3600 else f"{seconds // 60} min"


def inside(path: str, root: str) -> bool:
    return path != root and path.startswith(root.rstrip(os.sep) + os.sep)


def same_device(path: str, dev: int, errors: list | None, mounts: list | None) -> bool:
    """A mount inside a checkout is not entered: with no depth limit a network mount would be walked whole, with no timeout, and
    its bytes counted as the checkout's. What is not entered is appended to `mounts` and what cannot be statted to `errors`, where the
    caller collects them: a build tree that stays unseen must be said (one line per directory)."""
    try:
        if os.lstat(path).st_dev == dev:
            return True
        if mounts is not None:
            mounts.append(path)
        return False
    except OSError as e:
        if errors is not None:
            errors.append(e)
        return False


def find_targets(worktree: str, kinds: tuple[tuple[str, str], ...] = CARGO,
                 errors: list | None = None, max_depth: int | None = MAX_DEPTH,
                 mounts: list | None = None) -> tuple[list[str], list[str]]:
    """(the build-output directories beside their marker file, the links of that name beside one), below the worktree and not
    below another. A kind's directory is not entered: what a `node_modules` holds is its own packages' business. A directory
    that cannot be listed is appended to `errors` when one is given: os.walk says nothing of it otherwise, and a target below
    it is then "not there" to a caller that must say what it could not see (tidy's measurement of a held tree). `max_depth` is the
    levels below the worktree that are searched; None is no limit (tidy: a spike's `spikes/<x>/<y>/node/target` is 5 deep, and a
    limit that is not said in the line is a build tree that stays and fills the disk unseen)."""
    found: list[str] = []
    links: list[str] = []
    skip = {".git"} | {name for name, _ in kinds}
    base = worktree.rstrip(os.sep).count(os.sep)
    dev = os.lstat(worktree).st_dev
    for dirpath, dirnames, filenames in os.walk(worktree, followlinks=False, onerror=errors.append if errors is not None else None):
        depth = dirpath.count(os.sep) - base
        dirnames[:] = [d for d in dirnames if d not in skip and not os.path.islink(os.path.join(dirpath, d)) and same_device(os.path.join(dirpath, d), dev, errors, mounts)] if max_depth is None or depth < max_depth - 1 else []
        for name, marker in kinds:
            if marker in filenames:
                t = os.path.join(dirpath, name)
                if os.path.islink(t):
                    links.append(t)
                elif os.path.isdir(t):
                    found.append(t)
    return found, links


def live_procs() -> list[tuple[int, str, str]]:
    """(pid, comm, cwd) of the processes of this uid. A /proc that cannot be listed is Unknown, not "nobody"."""
    uid = os.getuid()
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError as e:
        raise Unknown(f"processes cannot be listed ({e.strerror or e})") from None
    procs = []
    for pid in pids:
        try:
            if os.stat(f"/proc/{pid}").st_uid != uid:
                continue
            cwd = os.readlink(f"/proc/{pid}/cwd").removesuffix(" (deleted)")
        except OSError:
            continue      # gone since the listing, or a kernel thread: not a process standing anywhere
        try:
            with open(f"/proc/{pid}/comm", encoding="utf-8", errors="replace") as f:
                comm = f.read().strip() or "unnamed"
        except OSError:
            comm = "unnamed"      # it stands there all the same: the name is only for the line
        procs.append((int(pid), comm, cwd))
    if not procs:
        raise Unknown("no process of this uid shows its directory, not even this one")
    return procs


def ancestors() -> set[int]:
    """This process and its parents up to the top of its pid namespace, from /proc/<pid>/stat; the chain stops, unchanged so far,
    where a stat cannot be read."""
    chain = {os.getpid()}
    pid = os.getppid()
    # `> 0`, not `> 1`: in a pid namespace (bwrap, a container) the session's parent can be pid 1, standing in the worktree
    # being left, and it is no more a user of the build output than any other parent. A ppid of 0 is the top (parent outside
    # the namespace, or none).
    while pid > 0 and pid not in chain:
        chain.add(pid)
        try:
            with open(f"/proc/{pid}/stat", "rb") as f:
                # comm may hold spaces and parentheses: the fields after its last ")" are state, ppid, ...
                pid = int(f.read().rsplit(b")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return chain


def session_tree(pids: list[int]) -> set[int]:
    """Those of `pids` that are the harness session running `switch` or descend from it: its MCP servers, an inbox watch, a
    shell standing in the worktree. Empty when no session is found above this process or /proc shows a break in the chain:
    unknown exempts nothing beyond ancestors(), so any other process of the session standing in the checkout keeps it."""
    session = session_proc.nearest_session(os.getppid())
    if session is None:
        # nearest_session never answers pid 1 (fabric-fresh signals what it finds). A harness that is itself pid 1 of its
        # namespace (docker run, unshare -p -f) is the session all the same: pid 1 with no parent in this /proc.
        # Only when this process descends from it: a `switch` entered from outside (docker exec, nsenter) has ppid 0, and
        # the harness there is no session of its own.
        top = session_proc.read_stat(1)
        if 1 not in ancestors() or top is None or top[1] != 0 or not session_proc.is_session(1, top[0]):
            return set()
        session = 1
    inside_tree, outside = {session}, set()
    for start in pids:
        path, pid = [], start
        for _ in range(session_proc.MAX_HOPS):
            if pid in inside_tree or pid in outside or pid <= 1:
                break
            stat = session_proc.read_stat(pid)
            path.append(pid)
            if stat is None:
                pid = 0      # gone since the listing: not shown to descend from the session
                break
            pid = stat[1]
        (inside_tree if pid in inside_tree else outside).update(path)
    return inside_tree


def live_cwds() -> list[str]:
    """The directories processes of this uid stand in."""
    return [cwd for _pid, _comm, cwd in live_procs()]


def live_files() -> list[tuple[int, str, str]]:
    """(pid, comm, path) of every file a process of this uid has open, has mapped (each path in `/proc/<pid>/maps`: a library it loaded) or is running, below
    `/proc/<pid>/fd`, `maps` and `exe`; plain `tidy`, `switch` and `tidy --idle` alike keep what these name. A build holds
    its outputs open and stands at its crate, not inside `target`, so the directory alone (live_cwds) says nothing of it (j206).
    A process whose fd directory cannot be read is skipped, as live_procs skips one whose cwd cannot be, and a `maps` that cannot be read adds nothing; a /proc that cannot be
    listed is Unknown."""
    uid = os.getuid()
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError as e:
        raise Unknown(f"processes cannot be listed ({e.strerror or e})") from None
    files: list[tuple[int, str, str]] = []
    seen_any = False
    for pid in pids:
        try:
            if os.stat(f"/proc/{pid}").st_uid != uid:
                continue
            names = os.listdir(f"/proc/{pid}/fd")
        except OSError:
            continue      # gone, or not readable by us (a non-dumpable agent): not a process whose files can be told
        seen_any = True
        try:
            with open(f"/proc/{pid}/comm", encoding="utf-8", errors="replace") as f:
                comm = f.read().strip() or "unnamed"
        except OSError:
            comm = "unnamed"
        links = [f"/proc/{pid}/fd/{n}" for n in names] + [f"/proc/{pid}/exe"]
        # A library dlopen'd from a build directory is held by its mapping, its descriptor long closed (a node addon, a proc-macro server).
        try:
            with open(f"/proc/{pid}/maps", encoding="utf-8", errors="replace") as maps:
                for row in maps:
                    parts = row.rstrip("\n").split(None, 5)
                    if len(parts) == 6 and parts[5].startswith(os.sep):
                        files.append((int(pid), comm, parts[5].removesuffix(" (deleted)")))
        except OSError:
            pass      # as an unreadable fd directory: skipped, the process's other files still count
        for link in links:
            try:
                path = os.readlink(link).removesuffix(" (deleted)")
            except OSError:
                continue      # closed since the listing, or a kernel thread's exe
            if path.startswith(os.sep):      # a socket or a pipe reads "socket:[n]"
                files.append((int(pid), comm, path))
    if not seen_any:
        raise Unknown("no process of this uid shows its open files, not even this one")
    return files


def users(target: str, root: str, procs: list[tuple[int, str, str]], files: list[tuple[int, str, str]]) -> str | None:
    """Why `target` is in use, naming the process, else None: a process standing anywhere in the checkout that holds it (the
    nearest directory above it with a `.git`, `root` at the highest; a build stands at its crate and a subagent in its worktree,
    neither inside `target`), or one with a file under `target` open, mapped or running from it."""
    checkout = os.path.dirname(target)
    while checkout != root and not os.path.lexists(os.path.join(checkout, ".git")) and os.path.dirname(checkout) != checkout:
        checkout = os.path.dirname(checkout)
    me = os.getpid()      # tidy's own directory is the timer unit's, not a build standing over anything
    for pid, comm, cwd in procs:
        if pid != me and (cwd == checkout or inside(cwd, checkout)):
            return f"process {pid} ({comm}) stands in the checkout holding it"
    for pid, comm, path in files:
        if pid != me and (path == target or inside(path, target)):
            return f"process {pid} ({comm}) has {path} open"
    return None


def scan(target: str, dev: int) -> tuple[int, list[str]]:
    """(the bytes the tree holds, the `.cargo-lock` files in it); Unknown when another filesystem is mounted in it, a file, link or
    directory in it (the target itself too) belongs to another uid, or a directory cannot be read."""
    total = 0
    seen: set[tuple[int, int]] = set()      # cargo hard-links its artifacts out of deps/: one inode is freed once
    locks: list[str] = []
    errors: list[OSError] = []
    base = target.rstrip(os.sep).count(os.sep)
    uid = os.getuid()
    if os.lstat(target).st_uid != uid:      # os.walk shows only its children
        raise Unknown("another account owns files in it")
    for dirpath, dirnames, filenames in os.walk(target, followlinks=False, onerror=errors.append):
        for name in filenames:
            path = os.path.join(dirpath, name)
            try:
                st = os.lstat(path)
            except OSError:
                continue
            # Unix lets whoever may write a directory unlink what is in it: a root-owned file left by a container build is
            # not this account's to remove, whatever owns the directory around it.
            if st.st_uid != uid:
                raise Unknown("another account owns files in it")
            if (st.st_dev, st.st_ino) not in seen:
                seen.add((st.st_dev, st.st_ino))
                total += st.st_blocks * 512
            if name == ".cargo-lock" and dirpath.count(os.sep) - base <= LOCK_DEPTH:
                locks.append(path)
        for d in dirnames:
            path = os.path.join(dirpath, d)
            st = os.lstat(path)
            if st.st_uid != uid:      # a link too: it is unlinked with the rest
                raise Unknown("another account owns files in it")
            if os.path.islink(path):
                continue
            if st.st_dev != dev:
                raise Unknown("another filesystem is mounted in it")
    if errors:
        raise Unknown(f"{errors[0].filename} cannot be read ({errors[0].strerror})")
    return total, locks


def config_dirs(target: str, worktree: str) -> list[str]:
    """The directories whose `.cargo/` cargo reads for a build in `target`'s directory: it and every parent up to the root (above
    the worktree too), then $CARGO_HOME, whose files are `config.toml` directly."""
    dirs = []
    here = os.path.dirname(target)
    while True:
        dirs.append(here)
        up = os.path.dirname(here)
        if up == here:
            break
        here = up
    return dirs


def config_files(target: str, worktree: str) -> list[tuple[str, str]]:
    """(file, directory its relative paths are taken from), nearest first."""
    files = [(os.path.join(d, name), d) for d in config_dirs(target, worktree) for name in CONFIGS]
    home = os.environ.get("CARGO_HOME") or os.path.join(os.path.expanduser("~"), ".cargo")
    files += [(os.path.join(home, name), os.path.dirname(home)) for name in ("config.toml", "config")]
    return files


def outside_config(target: str, worktree: str) -> str | None:
    """The path a cargo configuration that applies to `target` sends the target directory to when that is outside the worktree,
    else None. A configuration that exists and cannot be read is Unknown: only a file that is not there is absent."""
    for conf, base in config_files(target, worktree):
        try:
            os.lstat(conf)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as e:
            raise Unknown(f"{conf} cannot be looked at ({e.strerror})") from None
        try:
            import tomllib      # only a path that reads a cargo configuration pays for the TOML parser
            with open(conf, "rb") as fh:
                doc = tomllib.load(fh)
        except (OSError, ValueError) as e:      # a TOML error and bytes that are not UTF-8 are both ValueErrors
            raise Unknown(f"{conf} cannot be read ({type(e).__name__})") from None
        named = []
        build = doc.get("build")
        if isinstance(build, dict) and isinstance(build.get("target-dir"), str):
            named.append(os.path.join(base, build["target-dir"]))      # relative to the directory holding .cargo
        env = doc.get("env")
        if isinstance(env, dict) and "CARGO_TARGET_DIR" in env:
            v = env["CARGO_TARGET_DIR"]
            value = v.get("value") if isinstance(v, dict) else v
            if not isinstance(value, str):
                raise Unknown(f"{conf} has a CARGO_TARGET_DIR that is not a path")
            relative = isinstance(v, dict) and v.get("relative") is True
            named.append(os.path.join(base, value) if relative else value)
        for p in named:
            p = os.path.expanduser(p)
            p = os.path.realpath(p if os.path.isabs(p) else os.path.join(worktree, p))
            if not (p == worktree or inside(p, worktree)):
                return p
    return None


def lock_held(locks: list[str]) -> tuple[bool, list[int]]:
    """Whether any of the lock files is held by a build (a non-blocking flock refused), and the descriptors that took the rest:
    they stay open through the removal, so a build cannot start under it. Unknown on a lock that can be neither opened nor tried."""
    fds: list[int] = []
    try:
        for path in locks:
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            except OSError as e:
                raise Unknown(f"{path} cannot be opened ({e.strerror})") from None
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                return True, fds
            except OSError as e:
                os.close(fd)
                raise Unknown(f"{path} cannot be tried ({e.strerror})") from None
            fds.append(fd)
    except BaseException:
        for fd in fds:
            os.close(fd)
        raise
    return False, fds


def tracked(path: str) -> None:
    """Unknown when git tracks a file under `path`, or cannot say: build output is ignored output, so a tracked file is source
    that happens to live under that name."""
    try:
        r = vcs.run(os.path.dirname(path), "ls-files", "-z", "--", os.path.basename(path), check=False, timeout=TRACKED_TIMEOUT_S)
    except vcs.VcsError as e:
        raise Unknown(f"git cannot be asked what it tracks ({e})") from None
    if r.returncode != 0:
        raise Unknown(f"git cannot be asked what it tracks (exit {r.returncode})")
    if r.stdout:
        raise Unknown("git tracks files under it")


def overlaps(path: str, root: str) -> bool:
    """Whether `path` is the root, inside it or above it: a checkout that is any of these is not the job's to clear."""
    return path == root or inside(path, root) or inside(root, path)


def clean_targets(worktree: str | None, working_copy: str | None, others: tuple[str | None, ...] = ()) -> list[str]:
    """The lines the clearing says: one per `target`, removed or kept with the reason; a warning, not an exception, on a failure.
    `others` are the working copies and worktrees of the other jobs of the list: a worktree at, above or below one is shared."""
    if not worktree:
        return []
    lines: list[str] = []
    try:
        home = os.path.realpath(os.path.expanduser("~"))
        if not os.path.isdir(worktree):
            return []
        root = os.path.realpath(worktree)
        if not inside(root, home):
            return [f"cargo targets: {worktree} is not under {home}; left alone"]
        # A linked worktree has a `.git` file; a main checkout a directory. Whatever else the field names (a parent of several
        # checkouts, a directory inside one) is not the job's own worktree.
        if not os.path.isfile(os.path.join(root, ".git")):
            return [f"cargo targets: {worktree} is not a linked worktree; left alone"]
        # A working copy that is the worktree itself is the job's record naming its worktree twice (j474), not a checkout of
        # another: only a different one, or another job's, makes the worktree shared.
        mine = working_copy if working_copy and os.path.realpath(working_copy) != root else None
        for c in (mine, *others):
            if c and os.path.lexists(c) and overlaps(os.path.realpath(c), root):
                return [f"cargo targets: {worktree} is, holds or lies in a checkout of this or another job ({c}); left alone"]
        mounts: list[str] = []
        found, links = find_targets(root, mounts=mounts)
        lines = [f"kept {t}: a link, not followed" for t in links] + [f"kept {m}: another filesystem, not entered" for m in mounts]
        if not found:
            return lines
        dev = os.lstat(root).st_dev
        busy = None
        try:
            # Read once per run, as tidy does (j206): a subagent building in the left worktree stands at its crate, not in target/.
            cwds, why_blind = live_cwds(), ""
            # The session that runs `switch` is leaving the job and stands in its worktree (ADR-022 rule 12): it and its parents
            # (shell, harness) do not use the build output, or no switch would ever clear anything. Its other children keep
            # the target only by standing inside it, by a file under it open, mapped or running from it (a subagent's build) or by
            # its lock; one that only stands elsewhere in the checkout does not (session_tree, below). An ancestry that cannot be read further leaves out the chain read so far (this process and at least its parent).
            gone = ancestors()
            procs, files = live_procs(), live_files()
            # A process of the session's own tree that merely stands in the checkout (an MCP server, the inbox watch, an idle
            # shell) does not keep the target; one of them with a file under it open, mapped or running from it, still does: that is
            # a build the session started (j211/j212). The lock and the scan of target/ stay as they were.
            mine = session_tree([p[0] for p in procs])
            busy = ([p for p in procs if p[0] not in gone and p[0] not in mine], [f for f in files if f[0] not in gone])
        except Unknown as e:
            cwds, why_blind = [], str(e)      # unknown keeps everything, as in tidy
        for t in found:
            try:
                lines.append(one(t, root, dev, cwds, why_blind, busy))
            except Exception as e:      # one target's failure is its own line: the others are still judged
                lines.append(f"warning: {t} not cleared: {type(e).__name__}: {e}")
        return lines
    except Exception as e:      # the settlement already happened: nothing here refuses the switch
        return lines + [f"warning: cargo targets of {worktree} not cleared: {type(e).__name__}: {e}"]


def one(target: str, root: str, dev: int, cwds: list[str], why_blind: str,
        busy: tuple[list[tuple[int, str, str]], list[tuple[int, str, str]]] | None = None) -> str:
    return judge(target, root, dev, cwds, why_blind, busy=busy)[0]


def first_change_after(target: str, cutoff: float, dev: int) -> float | None:
    """The mtime of the first thing found under `target` (itself included) that is newer than `cutoff`, else None; stops there, so it is
    not the newest: the age it gives is an upper bound of the newest change's age.
    Directories count: a build that only deletes or renames changes a directory and no file. Unknown on anything that cannot be
    statted or listed, and on another filesystem mounted in it, which is never entered: a tree that could not be read through is not
    shown to be quiet."""
    errors: list[OSError] = []
    newest = os.lstat(target).st_mtime
    if newest > cutoff:
        return newest
    for dirpath, dirnames, filenames in os.walk(target, followlinks=False, onerror=errors.append):
        for name in dirnames + filenames:
            try:
                st = os.lstat(os.path.join(dirpath, name))
            except OSError as e:
                raise Unknown(f"{os.path.join(dirpath, name)} cannot be looked at ({e.strerror})") from None
            if st.st_dev != dev:      # os.walk would descend into a mount: a hung network mount would stall the sweep before scan() refuses
                raise Unknown("another filesystem is mounted in it")
            if st.st_mtime > cutoff:
                return st.st_mtime
    if errors:
        raise Unknown(f"{errors[0].filename} cannot be read ({errors[0].strerror})")
    return None


def recently_changed(target: str, cutoff: float, dev: int) -> str | None:
    changed = first_change_after(target, cutoff, dev)
    return None if changed is None else f"something in it changed within the last {human_age(time.time() - changed)}, inside the quiet threshold"


def judge(target: str, root: str, dev: int, cwds: list[str], why_blind: str, dry_run: bool = False,
          busy: tuple[list[tuple[int, str, str]], list[tuple[int, str, str]]] | None = None, quiet_since: float | None = None,
          resnap: Callable[[], tuple[list[str], tuple[list[tuple[int, str, str]], list[tuple[int, str, str]]]]] | None = None) -> tuple[str, int]:
    """(the line for one build-output directory, the bytes freed). A dry run says "would remove" after every check a removal
    makes, the lock included. `busy` is (the processes' directories, the files they hold) as tidy reads them: with it a process
    in the checkout around the target or holding a file under it keeps the target, named in the line (users). `quiet_since` (the idle
    sweep, j250) keeps a target that something under it changed after that time (epoch seconds), before the scan and again just before the removal."""
    fds: list[int] = []
    cargo = os.path.basename(target) == "target"

    def kept(why: str) -> tuple[str, int]:
        return f"kept {target}: {why}", 0
    try:
        if why_blind:
            raise Unknown(why_blind)
        if os.lstat(target).st_dev != dev:
            raise Unknown("another filesystem")
        real = os.path.realpath(target)
        if any(c == real or inside(c, real) for c in cwds):
            return kept("a process of this uid stands in it")
        tracked(target)
        if cargo:
            outside = outside_config(target, root)
            if outside:
                return kept(f"a cargo configuration sends the target directory to {outside}")
        if quiet_since is not None and (why := recently_changed(target, quiet_since, dev)):
            return kept(why)
        # Before the scan: a target in use stops at its first new file, where the scan sizes all of 100 GB to keep it.
        size, locks = scan(target, dev)
        if cargo:
            held, fds = lock_held(locks)
            if held:
                return kept("its .cargo-lock is held, a build is running")
        # After the lock: a build holds the lock file open too, and the line that names the lock is the older, specific one.
        if busy is not None and (why := users(real, root, *busy)):
            return kept(why)
        if resnap is not None:
            # A process reading or running from the target writes nothing and takes no lock: the snapshot of the start of the run,
            # minutes old after the walk of many checkouts, cannot see one that began since.
            cwds, busy = resnap()
            if any(c == real or inside(c, real) for c in cwds):
                return kept("a process of this uid stands in it")
            if why := users(real, root, *busy):
                return kept(why)
        # Again, with the locks held and nothing left to wait for: a build that started during the scan above (a new profile
        # directory has no lock in `locks`, a node_modules has none at all) is in neither the process snapshot nor the first check.
        if quiet_since is not None and (why := recently_changed(target, quiet_since, dev)):
            return kept(why)
        if dry_run:
            return f"would remove {target} ({human(size)})", size
        shutil.rmtree(target)
        return f"removed {target} ({human(size)})", size
    except Unknown as e:
        return kept(str(e))
    except OSError as e:
        return f"warning: {target} not removed: {e.strerror or e} ({e.filename})", 0
    finally:
        for fd in fds:
            os.close(fd)
