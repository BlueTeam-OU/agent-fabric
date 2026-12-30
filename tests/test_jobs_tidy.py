#!/usr/bin/env python3
"""fabric-jobs tidy (j90): the build output of the checkouts under ~/projects that no open job holds. Run in process (jobs.main) with
a scratch HOME holding real git repositories and a hand-written job list; every keep rule has its positive control (the same
tree, the rule lifted, goes)."""
from __future__ import annotations

import contextlib
import fcntl
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
scrub_process_env()
own_instance_tree()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:700]}"))
        fails += not good

    # Outside any home: cargo reads a configuration in every parent of a target, and the fleet's TMPDIR is under the login's home.
    with tempfile.TemporaryDirectory(prefix="jobs-tidy-", dir="/tmp") as raw:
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
        lt = sys.modules["fabric_jobs"].leave_targets
        tidy_mod = sys.modules["fabric_jobs"].tidy

        def git(repo: str, *args: str) -> None:
            subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, env=git_env(), timeout=60)

        def write(path: str, size: int = 2048) -> None:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh:
                fh.write("x" * size)

        n_trees = 0

        def tree(*built: str, ignore: str = "target\nnode_modules\n", sources: tuple[str, ...] = ("Cargo.toml", "package.json")) -> str:
            """A repository under ~/projects with its sources committed and `built` files (paths) left as ignored output."""
            nonlocal n_trees
            n_trees += 1
            path = os.path.join(projects, f"t{n_trees}")
            os.makedirs(path)
            git(path, "init", "-q", "-b", "main")
            for s in sources:
                write(os.path.join(path, s), 10)
            write(os.path.join(path, ".gitignore"), 0)
            with open(os.path.join(path, ".gitignore"), "w") as fh:
                fh.write(ignore)
            git(path, "add", "-A")
            git(path, "commit", "-q", "-m", "sources")
            for b in built:
                write(os.path.join(path, b))
            return path

        def listing(*entries: dict) -> None:
            with open(jobs_file, "w") as fh:
                json.dump({"agent": login, "host": jobs.identity.current_host(), "seq": len(entries), "jobs": list(entries)}, fh)

        def job(n: int, state_: str, **paths: str) -> dict:
            return {"id": f"j{n}", "title": "t", "state": state_, **paths}

        def tidy(*flags: str) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            os.chdir(tmp)
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    rc = jobs.main(["tidy", *flags])
                except SystemExit as e:
                    rc = e.code if isinstance(e.code, int) else 1
            return rc, out.getvalue(), err.getvalue()

        listing()
        print("fabric-jobs tidy: which trees")
        for st in ("active", "queued", "paused", "blocked"):
            t = tree("target/debug/a.o", "node_modules/x/index.js")
            if st != "active":      # a main clone is held by an active job only (j200); a linked worktree is held in every open state unless its head has landed (ADR-010 A 2026-12-15)
                m = t
                t = os.path.join(projects, f"lw-{st}")
                git(m, "worktree", "add", "-q", "-b", f"lw-{st}", t)
                write(os.path.join(t, "target", "debug", "a.o"))
                write(os.path.join(t, "node_modules", "x", "index.js"))
            listing(job(1, st, worktree=t, working_copy=None))
            rc, out, err = tidy()
            check(f"a {st} job's worktree keeps its target and its node_modules, said", rc == 0 and os.path.isdir(os.path.join(t, "target")) and os.path.isdir(os.path.join(t, "node_modules"))
                  and f"kept {t}: it is, holds or lies in a checkout of open job j1" in out, out + err)
            listing()
            tidy()
        t = tree("target/debug/a.o")
        listing(job(1, "active", worktree=None, working_copy=t))
        rc, out, err = tidy()
        check("an open job's working copy is left alone as well", rc == 0 and os.path.isdir(os.path.join(t, "target")), out + err)
        listing(job(1, "active", worktree=os.path.join(projects, "nowhere"), working_copy=os.path.dirname(t)))
        rc, out, err = tidy()
        check("…and so is a tree below a path an open job holds", rc == 0 and os.path.isdir(os.path.join(t, "target")), out + err)

        t_done, t_drop, t_deliv, t_free = (tree("target/debug/a.o") for _ in range(4))
        t_ok = tree("target/debug/a.o")
        listing(job(1, "done", worktree=t_done), job(2, "dropped", worktree=t_drop), job(3, "delivered", worktree=t_deliv), job(4, "active", worktree=t_ok))
        rc, out, err = tidy()
        check("a done, a dropped, a delivered job's and an unrecorded tree's targets go; the open job's stays",
              rc == 0 and not any(os.path.exists(os.path.join(x, "target")) for x in (t_done, t_drop, t_deliv, t_free)) and os.path.isdir(os.path.join(t_ok, "target"))
              and all(f"removed {x}/target (" in out for x in (t_done, t_drop, t_deliv, t_free)), out + err)
        listing()

        print("fabric-jobs tidy: what goes")
        t = tree("target/debug/a.o", "node_modules/x/index.js", "app/target/b", "app/Cargo.toml", "docs/target/c", "ui/node_modules/y", "ui/package.json",
                 "w/x/y/Cargo.toml", "w/x/y/target/z", "w/x/y/z/Cargo.toml", "w/x/y/z/target/z")
        rc, out, err = tidy()
        gone = [p for p in ("target", "node_modules", "app/target", "ui/node_modules", "w/x/y/target") if not os.path.exists(os.path.join(t, p))]
        check("a target beside a Cargo.toml and a node_modules beside a package.json go, at the top and below",
              rc == 0 and gone == ["target", "node_modules", "app/target", "ui/node_modules", "w/x/y/target"] and f"removed {t}/node_modules (" in out and f"removed {t}/ui/node_modules (" in out, out + err)
        check("…one beside no marker stays, one deeper than 4 levels goes (j152); so do the sources stay",
              os.path.isdir(os.path.join(t, "docs", "target")) and not os.path.exists(os.path.join(t, "w/x/y/z/target")) and os.path.isfile(os.path.join(t, "Cargo.toml")) and os.path.isfile(os.path.join(t, "package.json")), out)
        m = re.search(r"^freed: (\d+(\.\d)? \w+)$", out, re.M)
        check("a total closes the run", bool(m) and out.rstrip().splitlines()[-1].startswith("freed: "), out)
        # j152: the two trees a hygiene round left were spikes/spike-004/phase-b/node/target and spikes/spike-009/device/harness/target.
        deep = ("spikes/spike-004/phase-b/node", "spikes/spike-009/device/harness", "a/b/c/d/e/f/g")
        built = tuple(f for d in deep for f in (f"{d}/Cargo.toml", f"{d}/target/debug/a.o"))
        t_deep = tree(*built)
        found_limited, _ = lt.find_targets(t_deep, lt.BUILD_OUTPUT, max_depth=lt.MAX_DEPTH)
        found_all, _ = lt.find_targets(t_deep, lt.BUILD_OUTPUT, max_depth=None)
        check("the depth-limited search misses them (the failing control), the unlimited one finds all three",
              found_limited == [] and sorted(found_all) == sorted(os.path.join(t_deep, d, "target") for d in deep), (found_limited, found_all))
        rc, out, err = tidy("--dry-run")
        check("a dry run lists every deep target and removes none",
              rc == 0 and all(f"{t_deep}/{d}/target" in out and os.path.isdir(os.path.join(t_deep, d, "target")) for d in deep), out + err)
        # A mount cannot be made here: a directory whose st_dev differs stands for it. Review F1: no depth limit must not mean no filesystem limit.
        mnt = os.path.join(t_deep, "a/b/c")
        real_lstat = os.lstat

        def lstat_with_mount(path, *a, **kw):
            st = real_lstat(path, *a, **kw)
            if os.fspath(path) == mnt:
                return os.stat_result((st.st_mode, st.st_ino, st.st_dev + 1, *st[3:]))
            return st
        lt.os.lstat = lstat_with_mount
        mounts: list[str] = []
        try:
            found_mnt, _ = lt.find_targets(t_deep, lt.BUILD_OUTPUT, max_depth=None, mounts=mounts)
            rc, out, err = tidy("--dry-run")
        finally:
            lt.os.lstat = real_lstat
        found_ctl, _ = lt.find_targets(t_deep, lt.BUILD_OUTPUT, max_depth=None)
        check("a directory on another filesystem is not entered, at any depth (the control: the same tree unmounted finds its target)",
              os.path.join(t_deep, "a/b/c/d/e/f/g/target") not in found_mnt and len(found_mnt) == 2 and len(found_ctl) == 3, (found_mnt, found_ctl))
        check("…and it is said, one line, never silence (F3)", mounts == [mnt] and f"kept {mnt}: another filesystem, not entered\n" in out, (mounts, out))
        listing()
        t_mnt_held = tree("m/Cargo.toml", "m/target/debug/a.o")
        mnt_held = os.path.join(t_mnt_held, "m")
        listing(job(9, "active", worktree=t_mnt_held))

        def lstat_held_mount(path, *a, **kw):
            st = real_lstat(path, *a, **kw)
            if os.fspath(path) == mnt_held:
                return os.stat_result((st.st_mode, st.st_ino, st.st_dev + 1, *st[3:]))
            return st
        lt.os.lstat = lstat_held_mount
        try:
            rc, out, err = tidy("--dry-run")
        finally:
            lt.os.lstat = real_lstat
        held_mnt_line = next((l for l in out.splitlines() if l.startswith(f"kept {t_mnt_held}:")), "")
        check("a held tree whose build output is behind a mount says it could not be measured, never nothing (F4)",
              rc == 0 and f"another filesystem at {mnt_held}, not entered" in held_mnt_line, out + err)
        listing()
        t_unseen = tree("q/Cargo.toml", "q/target/debug/a.o")
        os.makedirs(os.path.join(t_unseen, "p/hidden"))
        os.chmod(os.path.join(t_unseen, "p/hidden"), 0)
        try:
            rc, out, err = tidy("--dry-run")
            check("a directory that cannot be listed is said, never read as having no build output (the control: the readable q/target is listed)",
                  rc == 0 and f"warning: {t_unseen}/p/hidden could not be searched for build output" in out and f"{t_unseen}/q/target" in out, out + err)
        finally:
            os.chmod(os.path.join(t_unseen, "p/hidden"), 0o755)
        t_deep_held = tree(*built)
        listing(job(1, "active", worktree=t_deep_held))
        rc, out, err = tidy()
        held_line = next((l for l in out.splitlines() if l.startswith(f"kept {t_deep_held}:")), "")
        check("a held tree keeps its deep targets and measures them (3 targets, 4 KB of blocks each: 12.0 KB)",
              rc == 0 and all(os.path.isdir(os.path.join(t_deep_held, d, "target")) for d in deep) and "its build output is 12.0 KB" in held_line, out + err)
        check("…and the same run removes the unheld tree's deep targets",
              rc == 0 and not any(os.path.exists(os.path.join(t_deep, d, "target")) for d in deep) and all(f"removed {t_deep}/{d}/target (" in out for d in deep), out + err)
        listing()
        t = tree("node_modules/x/package.json", "node_modules/x/node_modules/y/i.js")
        rc, out, err = tidy()
        check("a node_modules is removed whole, not entered: one line, no warning for the one inside it",
              rc == 0 and not os.path.exists(os.path.join(t, "node_modules")) and out.count(f"{t}/") == 1 and "warning" not in out, out + err)
        t = tree()
        with open(os.path.join(t, "target.bin"), "wb") as fh:
            fh.write(b"\0" * (3 << 20))
        os.makedirs(os.path.join(t, "target"))
        os.rename(os.path.join(t, "target.bin"), os.path.join(t, "target", "big"))
        rc, out, err = tidy()
        check("the total is the sum of what was removed", rc == 0 and f"removed {t}/target (3.0 MB)" in out and out.rstrip().endswith("freed: 3.0 MB"), out + err)
        t = tree("node_modules/x/index.js", sources=("Cargo.toml",))
        rc, out, err = tidy()
        check("a node_modules beside no package.json stays (the positive control: with one it went above)", rc == 0 and os.path.isdir(os.path.join(t, "node_modules")), out + err)
        sub = os.path.join(projects, "plain")
        write(os.path.join(sub, "Cargo.toml"), 5)
        write(os.path.join(sub, "target", "x"))
        rc, out, err = tidy()
        check("a directory under ~/projects that is no checkout is not a tree", rc == 0 and os.path.isdir(os.path.join(sub, "target")) and "plain" not in out, out + err)

        print("fabric-jobs tidy: what a held tree keeps, and the disk")
        t = tree()
        write(os.path.join(t, "target", "debug", "big.o"), 3 * 1024 * 1024)
        listing(job(1, "active", worktree=t))
        rc, out, err = tidy()
        held_line = next((l for l in out.splitlines() if l.startswith(f"kept {t}:")), "")
        check("a held tree's line says how much build output it keeps, and the target stays",
              rc == 0 and "open job j1; its build output is 3.0 MB" in held_line and os.path.isdir(os.path.join(t, "target")), out + err)
        t_bare = tree()
        listing(job(2, "active", worktree=t_bare))
        rc, out, err = tidy()
        check("a held tree with no build output says so (the control for the size above)",
              rc == 0 and f"kept {t_bare}: it is, holds or lies in a checkout of open job j2; no build output\n" in out, out)
        t_deaf = tree()
        write(os.path.join(t_deaf, "target", "debug", "big.o"), 3 * 1024 * 1024)
        listing(job(3, "active", worktree=t_deaf))
        os.chmod(os.path.join(t_deaf, "target", "debug"), 0)
        try:
            rc, out, err = tidy()
            deaf_line = next((l for l in out.splitlines() if l.startswith(f"kept {t_deaf}:")), "")
            check("a held tree whose build output cannot be listed says it could not be measured, never a size",
                  rc == 0 and "its build output could not be measured" in deaf_line and "MB" not in deaf_line and " 0 B" not in deaf_line, out + err)
        finally:
            os.chmod(os.path.join(t_deaf, "target", "debug"), 0o755)
        os.chmod(t_deaf, 0o311)      # the tree itself cannot be listed: its targets are not found, which must not read as "none"
        try:
            rc, out, err = tidy()
            deaf_line = next((l for l in out.splitlines() if l.startswith(f"kept {t_deaf}:")), "")
            check("…and so does a held tree that cannot itself be listed (the control: the same tree readable names its size)",
                  rc == 0 and "could not be measured" in deaf_line, out + err)
        finally:
            os.chmod(t_deaf, 0o755)
        rc, out, err = tidy()
        check("…the control: readable again, the size is named", "its build output is 3.0 MB" in next((l for l in out.splitlines() if l.startswith(f"kept {t_deaf}:")), ""), out + err)
        usage = types.SimpleNamespace(total=1000, free=100, used=900)
        real_usage = tidy_mod.shutil.disk_usage
        try:
            tidy_mod.shutil.disk_usage = lambda path: usage
            rc, out, err = tidy("--dry-run")
            check("a filesystem 90% full warns, with what is free; the exit stays 0 and the dry run removes nothing",
                  rc == 0 and "warning: the filesystem under " in out and "is 90% full, 100 B free" in out, out + err)
            usage = types.SimpleNamespace(total=1000, free=200, used=800)
            rc, out, err = tidy("--dry-run")
            check("…and one 80% full does not (the control)", rc == 0 and "% full" not in out, out + err)
            def refuse(path):
                raise OSError("no")
            tidy_mod.shutil.disk_usage = refuse
            rc, out, err = tidy("--dry-run")
            check("…a filesystem that cannot be asked is silent, not a warning of 0%", rc == 0 and "% full" not in out, out + err)
        finally:
            tidy_mod.shutil.disk_usage = real_usage
        listing()

        print("fabric-jobs tidy: dry run")
        t = tree("target/debug/a.o", "node_modules/x/index.js")
        rc, out, err = tidy("--dry-run")
        check("--dry-run removes nothing and says what would go and what it would free", rc == 0 and os.path.isdir(os.path.join(t, "target")) and os.path.isdir(os.path.join(t, "node_modules"))
              and f"would remove {t}/target (" in out and re.search(r"^would free: \d", out, re.M) and "removed" not in out.replace("would remove", ""), out + err)
        rc, out, err = tidy()
        check("…and the run after it removes them", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)

        print("fabric-jobs tidy: what is kept")
        t = tree("target/debug/a.o")
        standing = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=os.path.join(t, "target", "debug"))
        try:
            rc, out, err = tidy()
            held = os.path.isdir(os.path.join(t, "target", "debug"))
        finally:
            standing.kill()
            standing.wait()
        check("a target a process of this uid stands in is kept, said", rc == 0 and held and f"kept {t}/target: a process of this uid stands in it" in out, out + err)
        t2 = tree("node_modules/x/i.js")
        standing = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=os.path.join(t2, "node_modules", "x"))
        try:
            rc, out, err = tidy()
            held = os.path.isdir(os.path.join(t2, "node_modules", "x"))
        finally:
            standing.kill()
            standing.wait()
        check("…a node_modules too", rc == 0 and held and f"kept {t2}/node_modules: a process of this uid stands in it" in out, out + err)
        rc, out, err = tidy()
        check("…the process gone, both go", rc == 0 and not os.path.exists(os.path.join(t, "target")) and not os.path.exists(os.path.join(t2, "node_modules")), out + err)

        t = tree("target/debug/a.o", "target/debug/.cargo-lock")
        fd = os.open(os.path.join(t, "target", "debug", ".cargo-lock"), os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            rc, out, err = tidy()
            kept = os.path.exists(os.path.join(t, "target", "debug", "a.o"))
        finally:
            os.close(fd)
        check("a target whose .cargo-lock is held is kept, a build is running", rc == 0 and kept and f"kept {t}/target: its .cargo-lock is held" in out, out + err)
        rc, out, err = tidy()
        check("…released, it goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)

        t = tree("target/debug/a.o", ".cargo/config.toml")
        with open(os.path.join(t, ".cargo", "config.toml"), "w") as fh:
            fh.write('[build]\ntarget-dir = "../../elsewhere"\n')
        rc, out, err = tidy()
        check("a cargo configuration sending the target directory elsewhere keeps the target, says where",
              rc == 0 and os.path.isdir(os.path.join(t, "target")) and f"kept {t}/target: a cargo configuration sends the target directory to {os.path.join(home, 'elsewhere')}" in out, out + err)
        os.unlink(os.path.join(t, ".cargo", "config.toml"))
        write(os.path.join(t, ".cargo", "config.toml"), 0)
        rc, out, err = tidy()
        check("…an empty configuration does not: the target goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)

        t = tree(sources=("Cargo.toml",))
        write(os.path.join(tmp, "real", "keep.o"))
        os.symlink(os.path.join(tmp, "real"), os.path.join(t, "target"))
        rc, out, err = tidy()
        check("a target that is a link is not followed or removed", rc == 0 and os.path.exists(os.path.join(tmp, "real", "keep.o")) and os.path.islink(os.path.join(t, "target")) and f"kept {t}/target: a link" in out, out + err)
        real_tree = tree("target/debug/a.o")
        os.symlink(real_tree, os.path.join(projects, "linked-tree"))
        os.rename(os.path.join(real_tree, "target"), os.path.join(tmp, "moved-target"))
        rc, out, err = tidy()
        check("a tree that is a link is kept, said", rc == 0 and f"kept {os.path.join(projects, 'linked-tree')}: a link" in out, out + err)
        os.unlink(os.path.join(projects, "linked-tree"))

        t = tree("node_modules/x/i.js")
        git(t, "add", "-f", "node_modules/x/i.js")
        git(t, "commit", "-q", "-m", "vendored")
        rc, out, err = tidy()
        check("a directory with a tracked file under it is kept, whole", rc == 0 and os.path.isfile(os.path.join(t, "node_modules", "x", "i.js")) and f"kept {t}/node_modules: git tracks files under it" in out, out + err)
        t = tree("target/debug/a.o")
        git(t, "add", "-f", "target/debug/a.o")
        git(t, "commit", "-q", "-m", "oops")
        rc, out, err = tidy()
        check("…a target as well", rc == 0 and os.path.isfile(os.path.join(t, "target", "debug", "a.o")) and f"kept {t}/target: git tracks files under it" in out, out + err)

        t = tree("target/debug/a.o")
        os.rename(os.path.join(t, ".git"), os.path.join(t, ".gitx"))
        write(os.path.join(t, ".git"), 3)
        rc, out, err = tidy()
        check("a tree git cannot read is kept: unknown is not 'untracked'", rc == 0 and os.path.isdir(os.path.join(t, "target")) and f"kept {t}/target: git cannot be asked" in out, out + err)
        os.unlink(os.path.join(t, ".git"))
        os.rename(os.path.join(t, ".gitx"), os.path.join(t, ".git"))
        rc, out, err = tidy()
        check("…the repository whole again, it goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)

        t = tree("target/debug/a.o")
        real_lstat = os.lstat

        def foreign(name: str):
            """lstat that shows another uid owning the path called `name` and nothing else."""
            def lstat(path, *a, **kw):
                st = real_lstat(path, *a, **kw)
                if os.path.basename(str(path)) != name:
                    return st
                return types.SimpleNamespace(**{**{k: getattr(st, k) for k in dir(st) if k.startswith("st_")}, "st_uid": st.st_uid + 1})
            return lstat
        os.symlink(os.path.join(t, "target"), os.path.join(t, "target", "debug", "lnk"))      # a link to a directory
        for owned, what in (("a.o", "a file"), ("debug", "a directory"), ("lnk", "a link to a directory"), ("target", "the target itself")):
            os.lstat = foreign(owned)
            try:
                said = lt.judge(os.path.join(t, "target"), t, real_lstat(t).st_dev, [], "")
            finally:
                os.lstat = real_lstat
            check(f"{what} in a target that another uid owns keeps the whole target (the directories around it are ours)",
                  said == (f"kept {t}/target: another account owns files in it", 0) and os.path.isfile(os.path.join(t, "target", "debug", "a.o")), said)
        os.unlink(os.path.join(t, "target", "debug", "lnk"))
        check("…positive control: the same target judged as its owner would go", lt.judge(os.path.join(t, "target"), t, os.lstat(t).st_dev, [], "", True)[0].startswith("would remove "))
        real_uid = os.getuid
        os.getuid = lambda: real_uid() + 1
        try:
            lines, freed = tidy_mod.tidy_tree(t, os.stat(projects).st_dev, {}, {}, [], "", False)
        finally:
            os.getuid = real_uid
        check("a tree another account owns is kept", freed == 0 and lines == [f"kept {t}: owned by another account"] and os.path.isdir(os.path.join(t, "target")), lines)
        lines, freed = tidy_mod.tidy_tree(t, os.stat(projects).st_dev + 1, {}, {}, [], "", False)
        check("a tree on another filesystem than ~/projects is kept", freed == 0 and lines == [f"kept {t}: on another filesystem"] and os.path.isdir(os.path.join(t, "target")), lines)
        check("a target on another filesystem than its tree's is kept whole", lt.judge(os.path.join(t, "target"), t, -1, [], "") == (f"kept {os.path.join(t, 'target')}: another filesystem", 0))
        real_cwds = lt.live_cwds

        def blind() -> list[str]:
            raise lt.Unknown("processes cannot be listed")
        lt.live_cwds = blind
        try:
            rc, out, err = tidy()
        finally:
            lt.live_cwds = real_cwds
        check("a process list that cannot be read keeps everything", rc == 0 and os.path.isdir(os.path.join(t, "target")) and "kept" in out and "cannot be listed" in out, out + err)
        rc, out, err = tidy()
        check("…readable again, it goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)

        print("fabric-jobs tidy: what is refused")
        t = tree("target/debug/a.o")
        with open(jobs_file, "w") as fh:
            fh.write("{ not json")
        rc, out, err = tidy()
        check("a job list that cannot be read removes nothing and says so, exit 1", rc == 1 and os.path.isdir(os.path.join(t, "target")) and "job list cannot be read" in err and "nothing was removed" in err, out + err)
        listing("not a job")
        rc, out, err = tidy()
        check("a list entry that is no job is the same", rc == 1 and os.path.isdir(os.path.join(t, "target")) and "not a job" in err and "nothing was removed" in err, out + err)
        listing(job(1, "somethingelse", worktree=os.path.join(projects, "nowhere")))
        rc, out, err = tidy()
        check("a job with a state the tool does not know is the same: unknown is not closed", rc == 1 and os.path.isdir(os.path.join(t, "target")) and "state" in err and "nothing was removed" in err, out + err)
        listing(job(1, "active", worktree=7))
        rc, out, err = tidy()
        check("a job whose worktree is not a path is the same", rc == 1 and os.path.isdir(os.path.join(t, "target")) and "nothing was removed" in err, out + err)
        listing(job(1, "done", worktree=7))
        rc, out, err = tidy()
        check("…positive control: a closed job's field is not read, the run goes through", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)
        t = tree("target/debug/a.o")
        listing()
        os.chmod(projects, 0)
        try:
            rc, out, err = tidy()
        finally:
            os.chmod(projects, 0o755)
        check("an unreadable ~/projects removes nothing and says so, exit 1", rc == 1 and os.path.isdir(os.path.join(t, "target")) and "cannot be read" in err, out + err)
        rc, out, err = tidy()
        check("…readable again, it goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)
        os.rename(projects, projects + "-away")
        rc, out, err = tidy()
        check("no ~/projects at all is a fact, not a failure: exit 0, nothing to tidy", rc == 0 and "nothing to tidy" in out, out + err)
        os.rename(projects + "-away", projects)
        print("fabric-jobs tidy: a job list that is not there")
        t = tree("target/debug/a.o")
        os.rename(jobs_file, jobs_file + ".away")
        rc, out, err = tidy()
        check("an absent job list with a tree under ~/projects removes nothing, names the path, exit 1",
              rc == 1 and os.path.isdir(os.path.join(t, "target")) and jobs_file in err and "nothing was removed" in err, out + err)
        check("…and the first line says which list was looked in", out.splitlines()[:1] == [f"job list: {jobs_file}"], out)
        os.symlink(os.path.join(tmp, "nowhere.json"), jobs_file)
        rc, out, err = tidy()
        check("…a dangling link in its place is absent as well", rc == 1 and os.path.isdir(os.path.join(t, "target")), out + err)
        os.unlink(jobs_file)
        os.rename(projects, projects + "-away")
        os.makedirs(projects)
        rc, out, err = tidy()
        check("…with no tree to touch, nothing is at stake: exit 0", rc == 0 and "freed" in out, out + err)
        os.rmdir(projects)
        os.rename(projects + "-away", projects)
        listing()
        rc, out, err = tidy()
        check("…positive control: an empty list that is there (a new account) tidies the closed tree, path on the first line",
              rc == 0 and not os.path.exists(os.path.join(t, "target")) and out.splitlines()[0] == f"job list: {jobs_file}", out + err)
        os.unlink(jobs_file + ".away")
        t = tree("target/debug/a.o")
        listing()
        sdir = os.path.dirname(jobs_file)
        os.chmod(sdir, 0)
        try:
            rc, out, err = tidy()
        finally:
            os.chmod(sdir, 0o755)
        check("…a list that cannot be statted is unreadable, not absent: exit 1, said so", rc == 1 and os.path.isdir(os.path.join(t, "target")) and "cannot be read" in err and "does not exist" not in err, out + err)

        print("fabric-jobs tidy: a main clone is held by an active job only (j199)")
        for st in ("queued", "blocked", "paused"):
            t = tree("target/debug/a.o")
            listing(job(1, st, worktree=None, working_copy=t))
            rc, out, err = tidy()
            check(f"a {st} job standing in a main clone, with no worktree of its own, does not hold it: its target goes",
                  rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)
            t = tree("target/debug/a.o")
            listing(job(1, st, worktree=t, working_copy=None))
            rc, out, err = tidy()
            check(f"a {st} job naming a main clone as its worktree field does not hold it either (`pause` records the toplevel there)",
                  rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)
            t = tree("target/debug/a.o")
            listing(job(1, st, worktree=t, working_copy=t), job(2, "active", worktree=None, working_copy=t))
            rc, out, err = tidy()
            check(f"…positive control: an active job naming the same clone keeps it, whatever the {st} job says",
                  rc == 0 and os.path.isdir(os.path.join(t, "target")), out + err)
        main_t = tree()
        linked = os.path.join(projects, "linked-wt")
        git(main_t, "worktree", "add", "-q", "-b", "wt", linked)
        write(os.path.join(linked, "target", "debug", "a.o"))
        listing(job(1, "queued", worktree=None, working_copy=linked))
        rc, out, err = tidy()
        check("a queued job standing in a linked worktree (its `.git` a file) still holds it: it has no remote default branch, so its head cannot have landed",
              rc == 0 and os.path.isdir(os.path.join(linked, "target")) and f"kept {linked}: it is, holds or lies in a checkout of open job j1" in out, out + err)
        listing()
        tidy()
        git(main_t, "worktree", "remove", "--force", linked)
        t = tree("target/debug/a.o")
        listing(job(1, "active", worktree=None, working_copy=t))
        rc, out, err = tidy()
        check("an active job standing in a main clone holds it, said", rc == 0 and os.path.isdir(os.path.join(t, "target"))
              and f"kept {t}: it is, holds or lies in a checkout of open job j1" in out, out + err)
        t = tree("target/debug/a.o")
        listing(job(1, "queued", worktree=None, working_copy=t))
        standing = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=os.path.join(t, "target", "debug"))
        try:
            rc, out, err = tidy()
        finally:
            standing.kill()
            standing.wait()
        check("a process standing in a queued job's main clone still keeps its target, whatever the job", rc == 0 and os.path.isdir(os.path.join(t, "target")), out + err)

        t = tree("target/debug/a.o")
        listing(job(1, "queued", worktree=None, working_copy=t))
        standing = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=t)
        try:
            rc, out, err = tidy()
        finally:
            standing.kill()
            standing.wait()
        check("a process standing at the root of a queued job's main clone keeps its target (no cwd inside target/ needed), the line naming pid and comm",
              rc == 0 and os.path.isdir(os.path.join(t, "target"))
              and re.search(rf"kept {re.escape(t)}: process {standing.pid} \(\S+\) stands in a main clone no active job holds", out) and "open job" not in out, out + err)
        t = tree("target/debug/a.o")
        listing(job(1, "queued", worktree=None, working_copy=t))
        rc, out, err = tidy()
        check("…positive control: with that process gone the same clone's target goes", rc == 0 and not os.path.exists(os.path.join(t, "target")), out + err)

        t = tree("target/debug/a.o")
        listing(job(1, "queued", worktree=None, working_copy=t))
        real_live = lt.live_procs
        def blind():
            raise lt.Unknown("processes cannot be listed")
        lt.live_procs = blind
        try:
            rc, out, err = tidy()
        finally:
            lt.live_procs = real_live
        check("a queued job's main clone is kept when the processes cannot be listed, and the line says so, not the job",
              rc == 0 and os.path.isdir(os.path.join(t, "target")) and f"kept {t}: process table unreadable (processes cannot be listed" in out
              and "unreadable stands" not in out and "open job" not in out, out + err)

        print("fabric-jobs tidy: a target in use is never tidied (j206)")
        # rust-ui-dev-02's case: a build in a subagent's worktree stands at the crate (not in target/) and holds files under target/.
        def sleeper(cwd: str, hold: str | None = None) -> "subprocess.Popen":
            code = "import time\n" + (f"f = open({hold!r}, 'rb')\n" if hold else "") + "print('up', flush=True)\ntime.sleep(60)"
            p = subprocess.Popen([sys.executable, "-c", code], cwd=cwd, stdout=subprocess.PIPE)
            p.stdout.readline()      # the open file is held from here on
            return p

        def stop(p: "subprocess.Popen") -> None:
            p.kill()
            p.wait()
            p.stdout.close()
        t = tree("app/Cargo.toml", "app/target/debug/a.o")
        proc = sleeper(os.path.join(t, "app"))
        try:
            rc, out, err = tidy("--dry-run")
        finally:
            stop(proc)
        check("a process standing at the crate that owns a target (not inside target/) keeps it, the dry run naming pid, comm and why",
              rc == 0 and re.search(rf"kept {re.escape(t)}/app/target: process {proc.pid} \(\S+\) stands in the checkout holding it", out) and "would remove " + t + "/app/target" not in out, out + err)
        t = tree("app/Cargo.toml", "app/target/debug/a.o")
        proc = sleeper(tmp, hold=os.path.join(t, "app", "target", "debug", "a.o"))
        try:
            rc, out, err = tidy()
        finally:
            stop(proc)
        check("a process with an open file under a target (its directory elsewhere) keeps it, said",
              rc == 0 and os.path.isfile(os.path.join(t, "app", "target", "debug", "a.o"))
              and re.search(rf"kept {re.escape(t)}/app/target: process {proc.pid} \(\S+\) has {re.escape(t)}/app/target/debug/a.o open", out), out + err)
        rc, out, err = tidy()
        check("…positive control: with both processes gone the same targets go", rc == 0 and not os.path.exists(os.path.join(t, "app", "target")), out + err)
        t = tree("app/Cargo.toml", "app/target/debug/a.o")
        mapped = os.path.join(t, "app", "target", "debug", "libx.so")
        with open("/proc/self/maps") as maps:      # a library this very process has loaded: one a loader accepts, whatever the distribution
            lib = next((r.split(None, 5)[5].strip() for r in maps if re.search(r"/libm\.so[.\d]*$", r.strip())), None)
        # A libc with no separate libm (musl, a static build) has nothing to copy: said, not a traceback and not a silent pass.
        check("a loadable library to copy is mapped by this interpreter (the mapped-file case below needs one)", lib is not None)
        shutil.copy(os.path.realpath(lib or sys.executable), mapped)
        # dlopen closes its descriptor and keeps the mapping, so only the maps rule can see it (F6, #908).
        code = f"import ctypes\nctypes.CDLL({mapped!r})\nprint('up', flush=True)\nimport time; time.sleep(60)"
        proc = subprocess.Popen([sys.executable, "-c", code], cwd=tmp, stdout=subprocess.PIPE)
        proc.stdout.readline()
        try:
            rc, out, err = tidy()
        finally:
            stop(proc)
        check("a library a process has mapped, its descriptor closed, keeps the target in plain tidy too, naming the process",
              rc == 0 and os.path.isfile(mapped)
              and re.search(rf"kept {re.escape(t)}/app/target: process {proc.pid} \(\S+\) has {re.escape(mapped)} open", out), out + err)
        rc, out, err = tidy()
        check("…positive control: the mapping gone, the target goes", rc == 0 and not os.path.exists(os.path.join(t, "app", "target")), out + err)
        t = tree("target/debug/a.o")
        sub = os.path.join(t, ".claude", "worktrees", "agent-x")
        git(t, "worktree", "add", "-q", "-b", "agent-x", sub)
        write(os.path.join(sub, "target", "debug", "a.o"))
        proc = sleeper(os.path.join(sub, "src") if os.makedirs(os.path.join(sub, "src"), exist_ok=True) is None else sub)
        try:
            rc, out, err = tidy("--dry-run")
        finally:
            stop(proc)
        check("a subagent's worktree inside a tree, a process standing in it: its target is kept, said",
              rc == 0 and re.search(rf"kept {re.escape(sub)}/target: process {proc.pid} \(\S+\) stands in the checkout holding it", out), out + err)
        rc, out, err = tidy("--dry-run")
        check("…positive control: with the process gone the dry run would remove it", rc == 0 and f"would remove {sub}/target (" in out, out + err)
        proc = sleeper(t)
        try:
            rc, out, err = tidy("--dry-run")
        finally:
            stop(proc)
        check("the nearest checkout decides: a process in the outer tree keeps the outer target, not a nested worktree's",
              rc == 0 and re.search(rf"kept {re.escape(t)}/target: process {proc.pid} ", out) and f"would remove {sub}/target (" in out, out + err)
        own = [(os.getpid(), "self", os.path.join(t, "x"))]
        check("a process is not its own user: tidy's own directory and files keep nothing",
              lt.users(os.path.join(t, "target"), t, own, [(os.getpid(), "self", os.path.join(t, "target", "f"))]) is None
              and lt.users(os.path.join(t, "target"), t, [(os.getpid() + 1, "other", os.path.join(t, "x"))], []) is not None)
        real_procs = lt.live_procs
        lt.live_procs = lambda: [(os.getpid(), "self", t)]
        try:
            check("standing(): tidy's own process in a clone is not a process standing there", tidy_mod.standing(os.path.realpath(t)) is None)
            lt.live_procs = lambda: [(os.getpid() + 1, "other", t)]
            check("…positive control: another process in it is named", (tidy_mod.standing(os.path.realpath(t)) or "").startswith(f"process {os.getpid() + 1} (other)"))
        finally:
            lt.live_procs = real_procs
        real_files = lt.live_files

        def blind_files() -> list:
            raise lt.Unknown("open files cannot be listed")
        lt.live_files = blind_files
        try:
            rc, out, err = tidy("--dry-run")
        finally:
            lt.live_files = real_files
        check("open files that cannot be listed keep every target, said", rc == 0 and f"would remove {sub}/target" not in out and "open files cannot be listed" in out, out + err)
        shutil.rmtree(os.path.join(t, "target"), ignore_errors=True)
        shutil.rmtree(os.path.join(sub, "target"), ignore_errors=True)

        print("fabric-jobs tidy: a linked worktree whose head landed is held by an active job only (ADR-010 A 2026-12-15, j1469)")
        bare = os.path.join(tmp, "origin.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", bare], check=True, capture_output=True, env=git_env(), timeout=60)
        main_r = tree()
        git(main_r, "remote", "add", "origin", bare)
        git(main_r, "push", "-q", "origin", "main")
        git(main_r, "fetch", "-q", "origin")      # origin/main only: origin/HEAD is absent, the fallback ref decides
        subprocess.run(["git", "-C", main_r, "remote", "set-head", "origin", "-d"], capture_output=True, env=git_env(), timeout=60)      # git 2.48+ sets it on fetch

        def linked(name: str, ahead: bool = False, repo: str = main_r) -> str:
            w = os.path.join(projects, name)
            git(repo, "worktree", "add", "-q", "-b", name, w)
            if ahead:
                write(os.path.join(w, "new.txt"), 10)
                git(w, "add", "new.txt")
                git(w, "commit", "-q", "-m", "ahead")
            write(os.path.join(w, "target", "debug", "a.o"))
            return w
        w = linked("lw-merged")
        listing(job(1, "queued", worktree=w, working_copy=None))
        rc, out, err = tidy("--dry-run")
        check("(a) a queued job's linked worktree, head on origin's default branch: its target would go, the line says merged head",
              rc == 0 and f"would remove {w}/target" in out and f"released {w}: its head is on the remote default branch" in out and "(merged head)" in out, out + err)
        rc, out, err = tidy()
        check("(a) …and it goes", rc == 0 and not os.path.exists(os.path.join(w, "target")) and os.path.isfile(os.path.join(w, "Cargo.toml")), out + err)
        w = linked("lw-nobuild")
        shutil.rmtree(os.path.join(w, "target"))
        listing(job(1, "queued", worktree=w, working_copy=None))
        rc, out, err = tidy()
        check("(a) a released worktree with no build output says so, beside the merged-head line",
              rc == 0 and f"released {w}: " in out and f"checked {w}: no build output" in out, out + err)
        w = linked("lw-aimed", ahead=True)
        listing(job(1, "queued", worktree=w, working_copy=None))
        os.environ["GIT_DIR"] = os.path.join(main_r, ".git")      # a landed clone's head: git would answer for it if the variable reached git
        try:
            rc, out, err = tidy()
        finally:
            del os.environ["GIT_DIR"]
        check("(b) an inherited GIT_DIR naming a landed clone does not release a worktree that is ahead", rc == 0 and os.path.isdir(os.path.join(w, "target")), out + err)
        w = linked("lw-ahead", ahead=True)
        listing(job(1, "queued", worktree=w, working_copy=None))
        rc, out, err = tidy()
        check("(b) head one commit ahead of origin's default branch: held, its build output measured",
              rc == 0 and os.path.isdir(os.path.join(w, "target")) and f"kept {w}: it is, holds or lies in a checkout of open job j1; its build output is " in out, out + err)
        git(main_r, "remote", "set-head", "origin", "main")
        rc, out, err = tidy()
        check("(b) …also with origin/HEAD set", rc == 0 and os.path.isdir(os.path.join(w, "target")), out + err)
        git(w, "push", "-q", "origin", "lw-ahead")
        git(main_r, "fetch", "-q", "origin")
        git(main_r, "remote", "set-head", "origin", "main")      # a fetch may unset it; this step is the origin/HEAD one
        rc, out, err = tidy()
        check("(b) …a branch pushed but not on the default branch is still held", rc == 0 and os.path.isdir(os.path.join(w, "target")), out + err)
        git(main_r, "update-ref", "refs/remotes/origin/main", subprocess.run(["git", "-C", w, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip())
        rc, out, err = tidy()
        check("(b) …positive control: once origin's default branch has that head (origin/HEAD set), the target goes",
              rc == 0 and not os.path.exists(os.path.join(w, "target")), out + err)
        w = linked("lw-active")
        listing(job(1, "active", worktree=w, working_copy=None))
        rc, out, err = tidy()
        check("(c) an active job holds a landed worktree", rc == 0 and os.path.isdir(os.path.join(w, "target")) and f"kept {w}: it is, holds or lies in a checkout of open job j1" in out, out + err)
        listing(job(1, "queued", worktree=w, working_copy=w), job(2, "active", worktree=None, working_copy=w))
        rc, out, err = tidy()
        check("(c) …a queued and an active job naming it: held wins", rc == 0 and os.path.isdir(os.path.join(w, "target")), out + err)
        listing(job(1, "paused", worktree=w, working_copy=None))
        standing = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=w)
        try:
            rc, out, err = tidy()
        finally:
            standing.kill()
            standing.wait()
        check("(e) a process standing in a released worktree keeps it, the line naming pid and comm",
              rc == 0 and os.path.isdir(os.path.join(w, "target"))
              and re.search(rf"kept {re.escape(w)}: process {standing.pid} \(\S+\) stands in a worktree whose head is on the remote default branch no active job holds", out)
              and "open job" not in out, out + err)
        rc, out, err = tidy()
        check("(e) …positive control: with that process gone the target goes", rc == 0 and not os.path.exists(os.path.join(w, "target")), out + err)
        lone = tree()
        w = linked("lw-noremote", repo=lone)
        listing(job(1, "queued", worktree=w, working_copy=None))
        rc, out, err = tidy()
        check("(d) no remote default ref: held, size measured", rc == 0 and os.path.isdir(os.path.join(w, "target")) and "its build output is " in out, out + err)
        both = linked("lw-both-refs")
        subprocess.run(["git", "-C", main_r, "remote", "set-head", "origin", "-d"], capture_output=True, env=git_env(), timeout=60)      # the (b) step set it
        git(main_r, "update-ref", "refs/remotes/origin/master", "refs/remotes/origin/main")
        listing(job(1, "queued", worktree=both, working_copy=None))
        rc, out, err = tidy()
        check("(d) origin/HEAD absent and both origin/main and origin/master present: ambiguous, held", rc == 0 and os.path.isdir(os.path.join(both, "target")), out + err)
        git(main_r, "update-ref", "refs/remotes/origin/trunk", "refs/remotes/origin/main")
        git(main_r, "update-ref", "-d", "refs/remotes/origin/main")
        git(main_r, "update-ref", "-d", "refs/remotes/origin/master")
        rc, out, err = tidy()
        check("(d) …only a ref that is not origin/main or master, origin/HEAD absent: held", rc == 0 and os.path.isdir(os.path.join(both, "target")), out + err)
        git(main_r, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        rc, out, err = tidy()
        check("…positive control: origin/HEAD naming that ref decides, and the target goes", rc == 0 and not os.path.exists(os.path.join(both, "target")), out + err)

        print("fabric-jobs tidy: what was looked at (j199)")
        listing()
        t_none = tree()
        rc, out, err = tidy("--dry-run")
        first = [l for l in out.splitlines() if l.startswith("looking at ")]
        check("a checkout with no build output is listed as such", rc == 0 and f"checked {t_none}: no build output" in out, out + err)
        n_checkouts = len([n for n in os.listdir(projects) if os.path.lexists(os.path.join(projects, n, ".git"))])
        check("…and a count line says how many checkouts were looked at", first == [f"looking at {n_checkouts} checkout(s) under {projects}"], out)

    print(f"{'FAILED' if fails else 'all ok'}: {fails} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
