#!/usr/bin/env python3
"""fabric-jobs tidy --idle (j250): build output nobody is using, open job or not. Run in process (jobs.main) with a scratch HOME holding
real git repositories and a hand-written job list; every keep rule has its positive control (the same tree, the rule lifted, goes).
Time is an input: file ages are set with os.utime and the disk reading is the module's DISK_USAGE seam; nothing sleeps."""
from __future__ import annotations

import collections
import shutil
import contextlib
import fcntl
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
scrub_process_env()
own_instance_tree()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOUR = 3600
Usage = collections.namedtuple("Usage", "total used free")


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:700]}"))
        fails += not good

    # Outside any home: cargo reads a configuration in every parent of a target, and the fleet's TMPDIR is under the login's home.
    with tempfile.TemporaryDirectory(prefix="jobs-idle-", dir="/tmp") as raw:
        tmp = os.path.realpath(raw)
        home = os.path.join(tmp, "home")
        projects = os.path.join(home, "projects")
        os.makedirs(projects)
        store = os.path.join(tmp, "store")
        os.makedirs(store)
        with open(os.path.join(store, ".agent-id"), "w") as fh:
            fh.write("01a0f782-7e06-7dee-811f-0a860ed93bf3\n")
        state = os.path.join(tmp, "state")
        os.environ.pop("CARGO_HOME", None)
        os.environ.update(HOME=home, AGENT_FABRIC_ROOT=ROOT, AGENT_FABRIC_STATE_DIR=state, AGENT_FABRIC_SECRET_STORE=store)
        spec = importlib.util.spec_from_file_location("jobs_under_test", os.path.join(ROOT, "tools", "fabric", "jobs.py"))
        jobs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(jobs)
        login = subprocess.run(["id", "-un"], capture_output=True, text=True, check=True).stdout.strip()
        jobs_file = os.path.join(state, "agents", login, "jobs.json")
        os.makedirs(os.path.dirname(jobs_file))
        tidy_mod = sys.modules["fabric_jobs"].tidy
        lt = sys.modules["fabric_jobs"].leave_targets

        def git(repo: str, *args: str) -> None:
            subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, env=git_env(), timeout=60)

        n_trees = 0

        def tree(age_s: float = 5 * HOUR, with_target: bool = True) -> str:
            """A repository under ~/projects with its sources committed and a cargo target whose every entry is `age_s` old."""
            nonlocal n_trees
            n_trees += 1
            path = os.path.join(projects, f"t{n_trees}")
            os.makedirs(path)
            git(path, "init", "-q", "-b", "main")
            for name, text in (("Cargo.toml", "[package]\n"), (".gitignore", "target\n"), ("src.rs", "fn main() {}\n")):
                with open(os.path.join(path, name), "w") as fh:
                    fh.write(text)
            git(path, "add", "-A")
            git(path, "commit", "-q", "-m", "sources")
            if with_target:
                os.makedirs(os.path.join(path, "target", "debug"))
                with open(os.path.join(path, "target", "debug", "a.o"), "w") as fh:
                    fh.write("x" * 4096)
                age(os.path.join(path, "target"), age_s)
            return path

        def age(path: str, seconds: float) -> None:
            """Every entry under `path` (itself last: a directory's mtime moves with its children) modified `seconds` ago."""
            when = time.time() - seconds
            for dirpath, dirnames, filenames in os.walk(path, topdown=False):
                for name in dirnames + filenames:
                    os.utime(os.path.join(dirpath, name), (when, when), follow_symlinks=False)
            os.utime(path, (when, when))

        def listing(*entries: dict) -> None:
            with open(jobs_file, "w") as fh:
                json.dump({"agent": login, "host": jobs.identity.current_host(), "seq": len(entries), "jobs": list(entries)}, fh)

        def run(*flags: str) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            os.chdir(tmp)
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    rc = jobs.main(["tidy", "--idle", *flags])
                except SystemExit as e:
                    rc = e.code if isinstance(e.code, int) else 1
            return rc, out.getvalue(), err.getvalue()

        def holder(cwd: str, hold: str | None = None) -> "subprocess.Popen":
            code = "import time\n" + (f"f = open({hold!r}, 'rb')\n" if hold else "") + "print('up', flush=True)\ntime.sleep(60)"
            p = subprocess.Popen([sys.executable, "-c", code], cwd=cwd, stdout=subprocess.PIPE)
            p.stdout.readline()
            return p

        def stop(p: "subprocess.Popen") -> None:
            p.kill()
            p.wait()
            p.stdout.close()

        def disk(free_percent: float | None):
            """The DISK_USAGE seam: a disk with this much free, or one that cannot be asked."""
            def usage(_path: str):
                if free_percent is None:
                    raise OSError(5, "Input/output error")
                total = 1000 * 1024 ** 3
                free = int(total * free_percent / 100)
                return Usage(total, total - free, free)
            return usage

        tidy_mod.DISK_USAGE = disk(50)
        listing()

        print("fabric-jobs tidy --idle: an idle target goes, an open job does not keep it")
        t = tree()
        listing({"id": "j1", "title": "t", "state": "active", "worktree": t, "working_copy": t})
        rc, out, err = run()
        check("an idle target in an active job's own copy is removed", rc == 0 and not os.path.exists(os.path.join(t, "target")) and f"removed {t}/target (" in out, out + err)
        check("…the sources, the git state and the job list are untouched", all(os.path.exists(os.path.join(t, p)) for p in ("Cargo.toml", "src.rs", ".gitignore", ".git/HEAD")) and os.path.exists(jobs_file))
        check("…and the run says what it freed and why the threshold is 3 h", re.search(r"^freed: \d", out, re.M) and "unused for 180 min goes (the disk has 50.0% free)" in out, out)
        t = tree()
        listing({"id": "j1", "title": "t", "state": "active", "worktree": t})
        rc, out, err = run("--dry-run")
        check("a dry run says the same decision and removes nothing", rc == 0 and f"would remove {t}/target (" in out and os.path.isdir(os.path.join(t, "target")) and "would free: " in out, out + err)
        listing()

        print("fabric-jobs tidy --idle: an active build is kept")
        t = tree()
        proc = holder(t)
        try:
            rc, out, err = run()
        finally:
            stop(proc)
        check("a session's idle shell standing in the checkout, not in target/, does not keep an idle target", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)
        t = tree()
        proc = holder(os.path.join(t, "target", "debug"))
        try:
            rc, out, err = run()
        finally:
            stop(proc)
        check("a process standing inside target/ keeps it, whatever its files' age", rc == 0 and os.path.isdir(os.path.join(t, "target")) and f"kept {t}/target: a process of this uid stands in it" in out, out + err)
        rc, out, err = run()
        check("…positive control: the process gone, the target goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)
        t = tree()
        proc = holder(t, hold=os.path.join(t, "target", "debug", "a.o"))
        try:
            rc, out, err = run()
        finally:
            stop(proc)
        check("a process holding a file under target/ keeps it, naming pid and file",
              rc == 0 and os.path.isdir(os.path.join(t, "target")) and re.search(rf"kept {re.escape(t)}/target: process {proc.pid} \(\S+\) has {re.escape(t)}/target/debug/a.o open", out), out + err)
        rc, out, err = run()
        check("…positive control: the file closed, the target goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)
        t = tree()
        lock = os.path.join(t, "target", "debug", ".cargo-lock")
        with open(lock, "w") as fh:
            fh.write("")
        age(os.path.join(t, "target"), 5 * HOUR)
        fd = os.open(lock, os.O_RDONLY)
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            rc, out, err = run()
        finally:
            os.close(fd)
        check("a held .cargo-lock keeps an idle-looking target", rc == 0 and os.path.isdir(os.path.join(t, "target")) and "its .cargo-lock is held" in out, out + err)
        rc, out, err = run()
        check("…positive control: the lock released, the target goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)

        print("fabric-jobs tidy --idle: the quiet threshold")
        t = tree(age_s=HOUR)
        rc, out, err = run()
        check("a target changed an hour ago is kept at 3 h, the line says how long ago", rc == 0 and os.path.isdir(os.path.join(t, "target")) and re.search(rf"kept {re.escape(t)}/target: something in it changed within the last 1 h \d+ min", out), out + err)
        age(os.path.join(t, "target", "debug"), 10)      # one fresh file deep inside, the rest old
        age(os.path.join(t, "target", "debug", "a.o"), 10)
        rc, out, err = run("--quiet-minutes", "1")
        check("a change deep in the tree keeps it, whatever the rest's age", rc == 0 and os.path.isdir(os.path.join(t, "target")), out + err)
        os.utime(os.path.join(t, "target", "debug", "a.o"), (time.time() - 5 * HOUR,) * 2)
        os.utime(os.path.join(t, "target", "debug"), (time.time() - 10,) * 2)
        rc, out, err = run("--quiet-minutes", "1")
        check("a directory changed alone (a file removed or renamed) keeps it too", rc == 0 and os.path.isdir(os.path.join(t, "target")), out + err)
        age(os.path.join(t, "target"), 5 * HOUR)
        rc, out, err = run("--quiet-minutes", "1")
        check("…positive control: everything older than the threshold, it goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)
        t = tree(age_s=HOUR)
        tidy_mod.DISK_USAGE = disk(10.0)
        rc, out, err = run()
        check("exactly 10% free is not low (space.py's rule): the 3 h threshold holds", rc == 0 and os.path.isdir(os.path.join(t, "target")) and "unused for 180 min" in out, out + err)
        tidy_mod.DISK_USAGE = disk(9.9)
        rc, out, err = run("--dry-run")
        check("below 10% free the threshold is 15 min: the same target would go, the line says the disk is low",
              rc == 0 and f"would remove {t}/target (" in out and "unused for 15 min goes (the disk is low (9.9% free))" in out and os.path.isdir(os.path.join(t, "target")), out + err)
        rc, out, err = run()
        check("…and is removed", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)
        t = tree(age_s=5 * 60)
        rc, out, err = run()
        check("…while a target changed 5 min ago is still kept on a low disk", rc == 0 and os.path.isdir(os.path.join(t, "target")), out + err)
        tidy_mod.DISK_USAGE = disk(None)
        t2 = tree(age_s=HOUR)
        rc, out, err = run()
        check("a disk that cannot be read is not low: the 3 h threshold, said", rc == 0 and os.path.isdir(os.path.join(t2, "target")) and "unused for 180 min goes (the disk could not be read" in out, out + err)
        tidy_mod.DISK_USAGE = disk(50)

        print("fabric-jobs tidy --idle: what it never touches")
        t = tree()
        git(t, "add", "-f", "target/debug/a.o")
        git(t, "commit", "-q", "-m", "tracked")
        rc, out, err = run()
        check("a target with a file git tracks is kept", rc == 0 and os.path.isdir(os.path.join(t, "target")) and "git tracks files under it" in out, out + err)
        t = tree()
        os.symlink(t, os.path.join(projects, "link-to-tree"))
        rc, out, err = run()
        check("a link to a checkout is not followed", rc == 0 and f"kept {os.path.join(projects, 'link-to-tree')}: a link, not followed" in out, out + err)
        os.unlink(os.path.join(projects, "link-to-tree"))
        t = tree()
        os.makedirs(os.path.join(t, "docs", "target"))      # a `target` with no Cargo.toml beside it is not build output
        age(os.path.join(t, "docs"), 5 * HOUR)
        rc, out, err = run()
        check("a directory called target with no Cargo.toml beside it stays; the real one goes", rc == 0 and os.path.isdir(os.path.join(t, "docs", "target")) and not os.path.exists(os.path.join(t, "target")), out + err)
        err_io = io.StringIO()
        with contextlib.redirect_stderr(err_io), contextlib.redirect_stdout(io.StringIO()):
            rc = jobs.main(["tidy", "--quiet-minutes", "5"])
        check("--quiet-minutes without --idle is refused: exit 2, nothing removed", rc == 2 and "belongs to --idle" in err_io.getvalue(), err_io.getvalue())
        t = tree()
        listing({"id": "j1", "title": "t", "state": "active", "worktree": t, "working_copy": t})
        out_io = io.StringIO()
        with contextlib.redirect_stdout(out_io):
            rc = jobs.main(["tidy", "--dry-run"])
        listing()
        check("tidy without --idle still reads the job list and keeps an open job's target", rc == 0 and out_io.getvalue().startswith("job list: ")
              and f"kept {t}: it is, holds or lies in a checkout of open job j1" in out_io.getvalue(), out_io.getvalue())
        for bad in ("0", "-5"):
            err_io = io.StringIO()
            tq = tree()
            with contextlib.redirect_stderr(err_io), contextlib.redirect_stdout(io.StringIO()):
                rc = jobs.main(["tidy", "--idle", "--quiet-minutes", bad])
            check(f"--quiet-minutes {bad} is refused, exit 2, nothing removed", rc == 2 and "at least 1" in err_io.getvalue() and os.path.isdir(os.path.join(tq, "target")), err_io.getvalue())

        print("fabric-jobs tidy --idle: mapped files, a stale snapshot, a fresh file under old directories (review of #908 round 1)")
        t = tree()
        mapped = os.path.join(t, "target", "debug", "libx.so")
        # dlopen closes its descriptor and keeps the mapping (Python's own mmap would keep a duplicate descriptor open, proving nothing).
        with open("/proc/self/maps") as maps:      # a shared library this very process has loaded: one a loader accepts, whatever the distribution
            lib = next(r.split(None, 5)[5].strip() for r in maps if re.search(r"/libm\.so[.\d]*$", r.strip()))
        shutil.copy(os.path.realpath(lib), mapped)
        age(os.path.join(t, "target"), 5 * HOUR)
        code = f"import ctypes\nctypes.CDLL({mapped!r})\nprint('up', flush=True)\nimport time; time.sleep(60)"
        proc = subprocess.Popen([sys.executable, "-c", code], cwd=t, stdout=subprocess.PIPE)
        proc.stdout.readline()
        try:
            rc, out, err = run()
        finally:
            stop(proc)
        check("a file a process has mapped, its descriptor closed, keeps the target, naming the process",
              rc == 0 and os.path.isdir(os.path.join(t, "target")) and re.search(rf"kept {re.escape(t)}/target: process {proc.pid} \(\S+\) has {re.escape(mapped)} open", out), out + err)
        rc, out, err = run()
        check("…positive control: the mapping gone, the target goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)
        t = tree()
        proc = holder(t, hold=os.path.join(t, "target", "debug", "a.o"))
        real_files, real_cwds = lt.live_files, lt.live_cwds
        taken = []

        def stale_first(real_fn):
            def fn():
                taken.append(1)
                return [] if len(taken) <= 2 else real_fn()      # the snapshot of the start of the run knows no such process; later ones do
            return fn
        lt.live_files, lt.live_cwds = stale_first(real_files), stale_first(real_cwds)
        try:
            rc, out, err = run()
        finally:
            lt.live_files, lt.live_cwds = real_files, real_cwds
            stop(proc)
        check("a process the first snapshot did not see keeps the target: it is read again before the removal", rc == 0 and os.path.isdir(os.path.join(t, "target")) and "has" in out and "open" in out, out + err)
        t = tree()
        os.utime(os.path.join(t, "target", "debug", "a.o"), (time.time() - 10,) * 2)      # only the file is fresh: its directories stay old
        for d in ("debug", ""):
            os.utime(os.path.join(t, "target", d), (time.time() - 5 * HOUR,) * 2)
        rc, out, err = run("--quiet-minutes", "1")
        check("a file rewritten in place under old directories keeps the target (a directory's mtime does not move)", rc == 0 and os.path.isdir(os.path.join(t, "target")), out + err)

        print("fabric-jobs tidy --idle: a change after the first check, and a mount (review of #908)")
        t = tree()
        real_newest = lt.first_change_after
        calls = []

        def build_starts(target: str, cutoff: float, dev: int):
            if target != os.path.join(t, "target"):
                return real_newest(target, cutoff, dev)
            calls.append(target)
            if len(calls) == 2:      # the second look, just before the removal: a build wrote a file since the first
                return time.time()
            return real_newest(target, cutoff, dev)
        lt.first_change_after = build_starts
        try:
            rc, out, err = run()
        finally:
            lt.first_change_after = real_newest
        check("a file that appears between the first check and the removal keeps the target", rc == 0 and os.path.isdir(os.path.join(t, "target")) and len(calls) == 2
              and "inside the quiet threshold" in out, out + err)
        rc, out, err = run()
        check("…positive control: no change after the first check, it goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)
        t = tree()
        try:
            lt.first_change_after(os.path.join(t, "target"), time.time(), os.lstat(t).st_dev + 1)
            walked_mount = True
        except lt.Unknown:
            walked_mount = False
        check("an entry on another filesystem than the target's makes the quiet check Unknown, never a walk through it", not walked_mount)

    print(f"{'FAILED' if fails else 'all ok'}: {fails} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
