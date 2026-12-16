"""tests/test_control_worktree.py — the `worktree` read op (control/worktree.py; ADR-029 A 2026-12-13, j143).

Real git on scratch repositories, a faked job list (the account's own list is what the op reads). The environment
is the test's own: nothing here reads the session's PATH-less git config, GIT_* or a real worktree of the fleet.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from types import SimpleNamespace

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
from control import agentd, ctl, worktree as wt  # noqa: E402
from control import ops  # noqa: E402

GIT_ENV = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
OPERATOR = "develop-qzapp/user"
ME = {"login": "me", "host": "develop-qzapp", "address": "develop-qzapp/me"}


def git(cwd: str, *argv: str) -> str:
    r = subprocess.run(["git", *argv], cwd=cwd, env=GIT_ENV, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, (argv, r.stderr)
    return r.stdout


def listing(*jobs: dict):
    """The job list as fabric-jobs gives it, and the argv it was asked with."""
    asked: list = []

    def run(argv, **kw):
        asked.append(argv)
        return SimpleNamespace(stdout=json.dumps(list(jobs)), stderr="", returncode=0)
    run.asked = asked
    return run


class Spy:
    """Every git call the op makes, answered by the real git (the op's own environment)."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, argv, **kw):
        self.calls.append(list(argv))
        return wt.run_git(argv, **kw)


class Repo(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="wt-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.origin = os.path.join(self.tmp, "origin.git")
        git(self.tmp, "init", "-q", "--bare", "-b", "main", self.origin)
        self.wc = os.path.join(self.tmp, "wc")
        git(self.tmp, "clone", "-q", self.origin, self.wc)
        git(self.wc, "checkout", "-q", "-b", "main")
        self.write("a.txt", "one\n")
        git(self.wc, "add", ".")
        git(self.wc, "commit", "-q", "-m", "first")
        git(self.wc, "push", "-q", "-u", "origin", "main")
        git(self.wc, "remote", "set-head", "origin", "main")
        git(self.wc, "checkout", "-q", "-b", "feat/x")

    def write(self, name: str, text: str) -> None:
        with open(os.path.join(self.wc, name), "w") as fh:
            fh.write(text)

    def ask(self, job: str = "j1", *, spy: Spy | None = None, listed=None, **record) -> dict:
        rec = {"id": job, "state": "active", "worktree": self.wc, "branch": "feat/x", **record}
        spy = spy or Spy()
        return wt.worktree({"from": OPERATOR, "args": {"job": job}}, home=self.tmp, root=HERE,
                           run=listed or listing(rec), git=spy)


class Arguments(unittest.TestCase):
    def test_one_open_job_id_and_nothing_else(self) -> None:
        for bad in (None, [], "j1", {}, {"job": "x1"}, {"job": 1}, {"job": "j0"}, {"job": "j1", "worktree": "/etc"},
                    {"request": "01a26e11-7309-76d0-8ded-11ddb795bf2c"}, {"job": "j1\n"}, {"job": "j1", "request": "x"}):
            self.assertIsNotNone(wt.check_worktree_args(bad), bad)
        self.assertIsNone(wt.check_worktree_args({"job": "j320"}))

    def test_a_refused_argument_runs_nothing(self) -> None:
        spy, run = Spy(), listing()
        r = wt.worktree({"from": OPERATOR, "args": {"job": "../x"}}, home="/nonexistent", root=HERE, run=run, git=spy)
        self.assertEqual(r["status"], "refused")
        self.assertEqual((run.asked, spy.calls), ([], []))


class Reads(Repo):
    def test_a_clean_tree(self) -> None:
        r = self.ask()
        self.assertEqual({k: r[k] for k in ("status", "job", "state", "changed")}, {"status": "ok", "job": "j1", "state": "clean", "changed": 0})

    def test_a_dirty_tree_counts_its_changed_paths(self) -> None:
        self.write("a.txt", "two\n")
        self.write("new.txt", "x\n")
        self.write("other.txt", "y\n")
        r = self.ask()
        self.assertEqual((r["state"], r["changed"]), ("dirty", 3))

    def test_a_rename_is_one_path(self) -> None:
        git(self.wc, "mv", "a.txt", "b.txt")
        r = self.ask()
        self.assertEqual((r["state"], r["changed"]), ("dirty", 1))

    def test_a_missing_worktree_says_missing_and_nothing_else_of_it(self) -> None:
        spy = Spy()
        r = self.ask(spy=spy, worktree=os.path.join(self.tmp, "gone"))
        self.assertEqual(r, {"status": "ok", "job": "j1", "state": "missing"})
        self.assertEqual(spy.calls, [])

    def test_a_directory_that_is_no_work_tree_is_unknown_not_missing_or_clean(self) -> None:
        plain = os.path.join(self.tmp, "plain")
        os.mkdir(plain)
        r = self.ask(worktree=plain)
        self.assertEqual(r["status"], "failed", r)
        self.assertNotIn("state", r)

    def test_a_status_that_fails_is_unknown_even_when_later_calls_would_answer(self) -> None:
        def status_fails(argv, **kw):
            if "status" in argv:
                return SimpleNamespace(stdout="", stderr="fatal", returncode=128)
            return wt.run_git(argv, **kw)
        r = self.ask(spy=status_fails)
        self.assertEqual(r["status"], "failed", r)
        self.assertNotIn("state", r)

    def test_a_directory_inside_another_repository_is_unknown_not_that_repositorys_state(self) -> None:
        inner = os.path.join(self.wc, "leftover")
        os.mkdir(inner)
        r = self.ask(worktree=inner)
        self.assertEqual(r["status"], "failed", r)
        self.assertNotIn("state", r)
        # positive control: the repository above is clean and plain git, asked from there, says so
        self.assertEqual(git(inner, "status", "--porcelain"), "")

    def test_a_path_that_cannot_be_looked_at_or_is_no_directory_is_unknown_never_missing(self) -> None:
        plain = os.path.join(self.tmp, "afile")
        with open(plain, "w") as fh:
            fh.write("x")
        self.assertEqual(self.ask(worktree=plain)["status"], "failed")
        if os.geteuid() == 0:
            self.skipTest("root looks at everything")
        shut = os.path.join(self.tmp, "shut")
        os.mkdir(shut)
        os.mkdir(os.path.join(shut, "wt"))
        os.chmod(shut, 0)
        self.addCleanup(os.chmod, shut, 0o700)
        r = self.ask(worktree=os.path.join(shut, "wt"))
        self.assertEqual(r["status"], "failed", r)
        os.chmod(shut, 0o700)
        os.rmdir(os.path.join(shut, "wt"))
        self.assertEqual(self.ask(worktree=os.path.join(shut, "wt"))["state"], "missing")   # control: a plain absence is still missing

    def test_unknown_job_and_a_job_with_no_worktree_are_refused(self) -> None:
        r = self.ask("j2", listed=listing({"id": "j1", "worktree": self.wc}))
        self.assertEqual((r["status"], r["reason"]), ("refused", "no open job j2"))
        for rec in ({"id": "j1"}, {"id": "j1", "worktree": None}, {"id": "j1", "worktree": "rel/path"}, {"id": "j1", "worktree": 5}):
            r = self.ask(listed=listing(rec))
            self.assertEqual((r["status"], r["reason"]), ("refused", "j1 records no worktree"), rec)

    def test_a_closed_job_is_not_asked_for_it_is_not_on_the_open_list(self) -> None:
        run = listing()   # fabric-jobs lists open jobs unless given --all, which the op never gives
        r = self.ask(listed=run)
        self.assertEqual(r["status"], "refused")
        self.assertNotIn("--all", run.asked[0])
        self.assertIn("--stored", run.asked[0])

    def test_a_list_that_cannot_be_read_is_a_failure_never_absent(self) -> None:
        def boom(argv, **kw):
            raise subprocess.TimeoutExpired(argv, 15)
        r = wt.worktree({"from": OPERATOR, "args": {"job": "j1"}}, home=self.tmp, root=HERE, run=boom, git=Spy())
        self.assertEqual(r["status"], "failed")

    def test_the_path_is_the_lists_never_the_requests(self) -> None:
        elsewhere = os.path.join(self.tmp, "elsewhere")
        git(self.tmp, "clone", "-q", self.origin, elsewhere)
        with open(os.path.join(elsewhere, "dirt"), "w") as fh:
            fh.write("x")
        r = wt.worktree({"from": OPERATOR, "worktree": elsewhere, "path": elsewhere, "args": {"job": "j1"}}, home=self.tmp, root=HERE,
                        run=listing({"id": "j1", "worktree": self.wc, "branch": "feat/x"}), git=Spy())
        self.assertEqual((r["state"], r["changed"]), ("clean", 0))


class Position(Repo):
    def test_ahead_and_pushed_from_local_refs(self) -> None:
        r = self.ask()
        self.assertEqual((r["pushed"], r["ahead"]), (False, 0))   # not pushed: counted against the remote default
        self.write("b.txt", "b\n")
        git(self.wc, "add", ".")
        git(self.wc, "commit", "-q", "-m", "b")
        git(self.wc, "push", "-q", "-u", "origin", "feat/x")
        r = self.ask()
        self.assertEqual((r["pushed"], r["ahead"], r["state"]), (True, 0, "clean"))
        self.write("c.txt", "c\n")
        git(self.wc, "add", ".")
        git(self.wc, "commit", "-q", "-m", "c")
        r = self.ask()
        self.assertEqual((r["pushed"], r["ahead"]), (True, 1))

    def test_an_unpushed_branch_is_ahead_of_the_default(self) -> None:
        for n in ("1", "2"):
            self.write(f"n{n}.txt", n)
            git(self.wc, "add", ".")
            git(self.wc, "commit", "-q", "-m", n)
        r = self.ask()
        self.assertEqual((r["pushed"], r["ahead"]), (False, 2))

    def test_no_remote_refs_at_all_is_unknown_ahead_not_zero(self) -> None:
        git(self.wc, "remote", "remove", "origin")
        r = self.ask()
        self.assertEqual((r["ahead"], r["pushed"]), (None, False))

    def test_a_job_with_no_usable_branch_has_unknown_pushed(self) -> None:
        for branch in (None, "", "-x", "a..b", "a b", "a;b"):
            r = self.ask(branch=branch)
            self.assertIsNone(r["pushed"], branch)
            self.assertEqual(r["ahead"], 0, branch)   # still counted against the default


def at(when: int):
    """A git call made at a given second: the reflog entry takes the committer date."""
    def run(cwd: str, *argv: str) -> str:
        env = {**GIT_ENV, "GIT_COMMITTER_DATE": f"{when} +0000"}
        r = subprocess.run(["git", *argv], cwd=cwd, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        assert r.returncode == 0, (argv, r.stderr)
        return r.stdout
    return run


def iso(when: int) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when))


T0, T1, T2, T3, T4 = 1_700_000_000, 1_700_100_000, 1_700_200_000, 1_700_300_000, 1_700_400_000


class Fetched(Repo):
    """`fetched`: when the ref `ahead` counts from last moved, from its own log; older than known, never newer."""

    def setUp(self) -> None:
        super().setUp()
        # A second clone moves origin's main; self.wc learns of it by fetching at a time the test chooses.
        self.other = os.path.join(self.tmp, "other")
        git(self.tmp, "clone", "-q", self.origin, self.other)
        git(self.other, "checkout", "-q", "main")

    def advance_main(self, name: str) -> None:
        with open(os.path.join(self.other, name), "w") as fh:
            fh.write(name)
        git(self.other, "add", ".")
        git(self.other, "commit", "-q", "-m", name)
        git(self.other, "push", "-q", "origin", "main")

    def test_a_pushed_branch_is_the_time_its_own_ref_last_moved(self) -> None:
        at(T1)(self.wc, "push", "-q", "-u", "origin", "feat/x")
        self.advance_main("m1")
        at(T2)(self.wc, "fetch", "-q", "origin")   # moves origin/main, not origin/feat/x
        r = self.ask()
        self.assertEqual((r["pushed"], r["fetched"]), (True, iso(T1)))

    def test_an_unpushed_branch_is_the_time_the_default_branchs_ref_last_moved(self) -> None:
        self.advance_main("m1")
        at(T2)(self.wc, "fetch", "-q", "origin")
        r = self.ask()
        self.assertEqual((r["pushed"], r["fetched"]), (False, iso(T2)))

    def test_a_fetch_of_another_ref_leaves_it_unchanged_though_fetch_head_is_newer(self) -> None:
        self.advance_main("m1")
        at(T2)(self.wc, "fetch", "-q", "origin")
        git(self.other, "push", "-q", "origin", "HEAD:refs/pull/1/head")
        at(T3)(self.wc, "fetch", "-q", "origin", "refs/pull/1/head")
        at(T4)(self.wc, "fetch", "-q", "origin")   # nothing moves: no entry either
        self.assertGreater(os.stat(os.path.join(self.wc, ".git", "FETCH_HEAD")).st_mtime, T3)
        self.assertEqual(self.ask()["fetched"], iso(T2))

    def test_a_fresh_clone_has_the_clone_entrys_time_a_set_head_does_not_move_it_a_fetch_does(self) -> None:
        wc2 = os.path.join(self.tmp, "wc2")
        at(T1)(self.tmp, "clone", "-q", self.origin, wc2)
        at(T1)(wc2, "checkout", "-q", "-b", "feat/x")
        r = self.ask(worktree=wc2)
        self.assertEqual((r["pushed"], r["fetched"]), (False, iso(T1)))
        at(T2)(wc2, "remote", "set-head", "origin", "-a")
        at(T3)(wc2, "remote", "set-head", "origin", "main")
        self.assertEqual(self.ask(worktree=wc2)["fetched"], iso(T1))
        self.advance_main("m1")
        at(T4)(wc2, "fetch", "-q", "origin")
        self.assertEqual(self.ask(worktree=wc2)["fetched"], iso(T4))

    def test_the_newest_entry_is_the_time_not_the_first_or_last_in_name_order(self) -> None:
        self.advance_main("m1")
        at(T2)(self.wc, "fetch", "-q", "origin")
        self.advance_main("m2")
        at(T3)(self.wc, "fetch", "-q", "origin")
        self.assertEqual(self.ask()["fetched"], iso(T3))

    def test_a_set_head_alone_never_moves_it_where_the_default_ref_has_a_log(self) -> None:
        self.advance_main("m1")
        at(T1)(self.wc, "fetch", "-q", "origin")
        at(T3)(self.wc, "remote", "set-head", "origin", "main")
        self.assertEqual(self.ask()["fetched"], iso(T1))

    def test_a_ref_with_no_log_and_no_clone_entry_is_null_not_a_time(self) -> None:
        shutil.rmtree(os.path.join(self.wc, ".git", "logs", "refs", "remotes"))
        r = self.ask()
        self.assertEqual((r["status"], r["fetched"], r["ahead"]), ("ok", None, 0))

    def test_no_ref_to_count_from_is_null(self) -> None:
        git(self.wc, "remote", "remove", "origin")
        r = self.ask()
        self.assertEqual((r["ahead"], r["fetched"]), (None, None))

    def test_a_log_that_cannot_be_read_fails_the_op_never_null(self) -> None:
        if os.geteuid() == 0:
            self.skipTest("root reads any file")
        log = os.path.join(self.wc, ".git", "logs", "refs", "remotes", "origin", "main")
        self.assertTrue(os.path.exists(log))   # positive control: the log is there to be read
        os.chmod(log, 0)
        self.addCleanup(os.chmod, log, 0o644)
        r = self.ask()
        self.assertEqual(r["status"], "failed", r)
        self.assertNotIn("fetched", r)
        os.chmod(log, 0o644)   # control: the same tree, readable, answers
        self.assertEqual(self.ask()["status"], "ok")

    def test_an_expired_log_is_no_entry_not_a_failure(self) -> None:
        wc2 = os.path.join(self.tmp, "wc2")
        at(T1)(self.tmp, "clone", "-q", self.origin, wc2)
        at(T1)(wc2, "checkout", "-q", "-b", "feat/x")
        self.advance_main("m1")
        at(T2)(wc2, "fetch", "-q", "origin")
        self.assertEqual(self.ask(worktree=wc2)["fetched"], iso(T2))
        git(wc2, "reflog", "expire", "--expire=now", "refs/remotes/origin/main")
        log = os.path.join(wc2, ".git", "logs", "refs", "remotes", "origin", "main")
        self.assertEqual(os.stat(log).st_size, 0)   # control: the log is there and empty, as gc leaves it
        r = self.ask(worktree=wc2)
        self.assertEqual((r["status"], r["fetched"]), ("ok", iso(T1)))   # the clone entry of origin/HEAD's log
        git(wc2, "reflog", "expire", "--expire=now", "--all")
        r = self.ask(worktree=wc2)
        self.assertEqual((r["status"], r["fetched"]), ("ok", None))

    def test_an_unsearchable_log_directory_fails_the_op_never_null(self) -> None:
        if os.geteuid() == 0:
            self.skipTest("root reads any file")
        d = os.path.join(self.wc, ".git", "logs", "refs", "remotes", "origin")
        os.chmod(d, 0o644)
        self.addCleanup(os.chmod, d, 0o755)
        r = self.ask()
        self.assertEqual(r["status"], "failed", r)

    def test_a_log_that_is_a_fifo_or_a_symlink_fails_without_waiting(self) -> None:
        log = os.path.join(self.wc, ".git", "logs", "refs", "remotes", "origin", "main")
        for make in (lambda: os.mkfifo(log), lambda: os.symlink(os.path.join(self.tmp, "elsewhere"), log)):
            os.remove(log)
            make()
            t0 = time.monotonic()
            r = self.ask()
            self.assertEqual(r["status"], "failed", r)
            self.assertLess(time.monotonic() - t0, 5)

    def test_a_log_line_that_is_no_entry_fails_the_op(self) -> None:
        log = os.path.join(self.wc, ".git", "logs", "refs", "remotes", "origin", "main")
        with open(log, "a") as fh:
            fh.write("garbage\n")
        self.assertEqual(self.ask()["status"], "failed")

    def test_reftable_storage_is_unknown_not_null(self) -> None:
        os.mkdir(os.path.join(self.wc, ".git", "reftable"))
        self.assertEqual(self.ask()["status"], "failed")

    def test_a_default_branch_outside_the_ascii_grammar_still_answers(self) -> None:
        o2 = os.path.join(self.tmp, "o2.git")
        git(self.tmp, "init", "-q", "--bare", "-b", "d\u00e9v", o2)
        seed = os.path.join(self.tmp, "seed")
        git(self.tmp, "clone", "-q", o2, seed)
        git(seed, "checkout", "-q", "-b", "d\u00e9v")
        git(seed, "commit", "-q", "--allow-empty", "-m", "s")
        git(seed, "push", "-q", "origin", "d\u00e9v")
        wc2 = os.path.join(self.tmp, "wc3")
        at(T1)(self.tmp, "clone", "-q", o2, wc2)
        git(wc2, "checkout", "-q", "-b", "feat/x")
        r = self.ask(worktree=wc2)
        self.assertEqual((r["status"], r["pushed"], r["fetched"]), ("ok", False, iso(T1)), r)

    def test_a_tab_in_a_committer_name_is_still_an_entry(self) -> None:
        self.advance_main("m1")
        at(T2)(self.wc, "fetch", "-q", "origin")
        env = {**GIT_ENV, "GIT_COMMITTER_NAME": "A\tB", "GIT_COMMITTER_DATE": f"{T3} +0000"}
        r = subprocess.run(["git", "update-ref", "-m", "m", "refs/remotes/origin/main", "HEAD"], cwd=self.wc, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.ask()["fetched"], iso(T3))

    def test_a_remote_rename_after_the_fetch_moved_nothing_and_is_not_the_time(self) -> None:
        self.advance_main("m1")
        at(T2)(self.wc, "fetch", "-q", "origin")
        at(T3)(self.wc, "remote", "rename", "origin", "up")
        at(T3)(self.wc, "remote", "rename", "up", "origin")
        with open(os.path.join(self.wc, ".git", "logs", "refs", "remotes", "origin", "main")) as fh:
            log = fh.read()
        self.assertIn("remote: renamed", log)   # control: the entries are there, and are the file's newest
        self.assertEqual(self.ask()["fetched"], iso(T2))

    def test_a_default_branch_that_is_not_utf8_fails_rather_than_reading_as_no_log(self) -> None:
        name = os.fsencode("refs/remotes/origin/d") + b"\xe9v"
        env = {**GIT_ENV}
        for argv in (["update-ref", name, "HEAD"], ["symbolic-ref", b"refs/remotes/origin/HEAD", name]):
            r = subprocess.run([b"git", *argv], cwd=self.wc, env=env, capture_output=True, stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.ask(branch="feat/unpushed")["status"], "failed")

    def test_a_git_dir_that_is_not_utf8_fails_rather_than_reading_as_no_log(self) -> None:
        main = os.path.join(os.fsencode(self.tmp), b"w\xe9c")
        os.rename(os.fsencode(self.wc), main)
        linked = os.path.join(self.tmp, "linked")
        git(main, "worktree", "add", "-q", "-b", "feat/z", linked)
        r = self.ask(worktree=linked, branch="feat/z")
        self.assertEqual(r["status"], "failed", r)

    def test_the_logs_are_read_from_the_common_dir_of_a_linked_worktree(self) -> None:
        linked = os.path.join(self.tmp, "linked")
        git(self.wc, "worktree", "add", "-q", "-b", "feat/y", linked)
        self.advance_main("m1")
        at(T2)(linked, "fetch", "-q", "origin")   # the log is the main clone's, not under the linked git dir
        self.assertNotEqual(git(linked, "rev-parse", "--git-dir").strip(), git(linked, "rev-parse", "--git-common-dir").strip())
        r = self.ask(worktree=linked, branch="feat/y")
        self.assertEqual((r["status"], r["fetched"]), ("ok", iso(T2)), r)

    def test_a_symlinked_log_directory_is_refused_not_followed(self) -> None:
        d = os.path.join(self.wc, ".git", "logs", "refs", "remotes")
        elsewhere = os.path.join(self.tmp, "else")
        shutil.move(d, elsewhere)
        os.symlink(elsewhere, d)
        r = self.ask()
        self.assertEqual(r["status"], "failed", r)
        os.remove(d)
        shutil.move(elsewhere, d)   # control: the same tree, put back, answers
        self.assertEqual(self.ask()["status"], "ok")

    def test_origin_head_that_is_no_symref_is_the_base_and_its_own_log_the_time(self) -> None:
        head = git(self.wc, "rev-parse", "HEAD").strip()
        git(self.wc, "symbolic-ref", "--delete", "refs/remotes/origin/HEAD")
        at(T3)(self.wc, "update-ref", "-m", "m", "refs/remotes/origin/HEAD", head)
        r = self.ask()
        self.assertEqual((r["status"], r["fetched"]), ("ok", iso(T3)), r)

    def test_a_log_over_the_size_cap_fails_the_op(self) -> None:
        with mock.patch.object(wt, "LOG_MAX_BYTES", 10):
            self.assertEqual(self.ask()["status"], "failed")
        self.assertEqual(self.ask()["status"], "ok")   # control: the same tree under the real cap

    def test_a_missing_worktree_carries_no_fetched(self) -> None:
        self.assertNotIn("fetched", self.ask(worktree=os.path.join(self.tmp, "gone")))


class ReadOnly(Repo):
    def test_no_fetch_every_git_call_takes_no_optional_locks_and_never_a_shell(self) -> None:
        spy = Spy()
        self.ask(spy=spy)
        self.assertTrue(spy.calls)
        for argv in spy.calls:
            self.assertEqual(argv[:3], ["--no-optional-locks", "-c", "core.fsmonitor=false"], argv)
            self.assertFalse({"fetch", "pull", "push", "gc", "add", "checkout", "reset"} & set(argv), argv)

    def index_bytes(self) -> bytes:
        with open(os.path.join(self.wc, ".git", "index"), "rb") as fh:
            return fh.read()

    def _stale_index(self) -> None:
        # A tracked file touched without a change: a plain `git status` refreshes the index for it, which is a write.
        os.utime(os.path.join(self.wc, "a.txt"), (1, 1))
        self.before = self.index_bytes()

    def test_the_read_writes_neither_the_index_nor_a_lock(self) -> None:
        self._stale_index()
        locks = []
        spy = Spy()

        def watching(argv, **kw):
            r = spy(argv, **kw)
            locks.extend(f for f in os.listdir(os.path.join(self.wc, ".git")) if f.endswith(".lock"))
            return r
        self.ask(spy=watching)
        self.assertEqual(locks, [])
        self.assertEqual(self.index_bytes(), self.before)

    def test_positive_control_a_plain_status_does_refresh_the_index(self) -> None:
        self._stale_index()
        git(self.wc, "status", "--porcelain")
        self.assertNotEqual(self.index_bytes(), self.before, "the stale-index setup does not make a plain status write")

    def test_a_worktree_config_cannot_make_status_run_a_program(self) -> None:
        sentinel = os.path.join(self.tmp, "ran")
        hook = os.path.join(self.tmp, "hook.sh")
        with open(hook, "w") as fh:
            fh.write(f"#!/bin/sh\ntouch {sentinel}\nprintf '\\0'\n")
        os.chmod(hook, 0o755)
        git(self.wc, "config", "core.fsmonitor", hook)
        self.ask()
        self.assertFalse(os.path.exists(sentinel), "status ran the repository's fsmonitor program")
        git(self.wc, "status", "--porcelain")
        self.assertTrue(os.path.exists(sentinel), "positive control: a plain status runs it, so the test could have failed")

    def _filtered_file(self, key: str, driver: str = "x") -> str:
        """A tracked file under `filter=<driver>`, whose driver `key` is a program that leaves a sentinel; stat-dirty."""
        sentinel = os.path.join(self.tmp, f"ran-{key}")
        self.write(".gitattributes", f"f.txt filter={driver}\n")
        self.write("f.txt", "hi\n")
        git(self.wc, "add", ".")
        git(self.wc, "commit", "-q", "-m", "f")
        git(self.wc, "config", f"filter.{driver}.{key}", f"sh -c 'touch {sentinel}; cat'")
        os.utime(os.path.join(self.wc, "f.txt"), (1, 1))   # stat differs from the index: status re-hashes it
        return sentinel

    def test_a_worktree_configs_clean_filter_is_not_run_by_the_read(self) -> None:
        sentinel = self._filtered_file("clean")
        r = self.ask()
        self.assertEqual(r["status"], "failed", r)
        self.assertNotIn("state", r)
        self.assertFalse(os.path.exists(sentinel), "status ran the repository's clean filter")
        git(self.wc, "status", "--porcelain")
        self.assertTrue(os.path.exists(sentinel), "positive control: a plain status runs it, so the test could have failed")

    def test_a_process_filter_is_not_started_either(self) -> None:
        sentinel = self._filtered_file("process")
        self.ask()
        self.assertFalse(os.path.exists(sentinel), "status started the repository's process filter")
        subprocess.run(["git", "status", "--porcelain"], cwd=self.wc, env=GIT_ENV, capture_output=True, stdin=subprocess.DEVNULL)
        self.assertTrue(os.path.exists(sentinel), "positive control: a plain status starts it")

    def test_an_unset_or_bare_filter_attribute_names_no_driver_and_is_counted(self) -> None:
        # `-filter` and a bare `filter` run no driver, so the read has nothing to refuse: it answers, as for a tree with no attribute.
        for spelling in ("-filter", "filter"):
            with self.subTest(spelling=spelling):
                self.setUp()
                self.write(".gitattributes", f"f.txt {spelling}\n")
                self.write("f.txt", "hi\n")
                git(self.wc, "add", ".")
                git(self.wc, "commit", "-q", "-m", "f")
                self.write("f.txt", "changed\n")
                os.utime(os.path.join(self.wc, "f.txt"), (1, 1))
                r = self.ask()
                self.assertEqual({k: r.get(k) for k in ("status", "state", "changed")}, {"status": "ok", "state": "dirty", "changed": 1})
                self.assertEqual(git(self.wc, "--no-optional-locks", "status", "--porcelain"), " M f.txt\n", "positive control: git too counts one change")
                self.write(".gitattributes", f"f.txt {spelling}\ng.txt filter=x\n")   # a named driver beside it is still refused
                self.write("g.txt", "g\n")
                git(self.wc, "-c", "filter.x.clean=cat", "add", ".")
                self.assertEqual(self.ask()["status"], "failed")

    def test_the_read_never_fetches_a_missing_object(self) -> None:
        with mock.patch.dict(os.environ, {"GIT_NO_LAZY_FETCH": "0"}):
            self.assertEqual(wt._git_env()["GIT_NO_LAZY_FETCH"], "1")

    def test_a_driver_is_never_run_whatever_bytes_its_name_holds(self) -> None:
        # The check names no driver, so no name can slip past it: `=` (which -c splits at), the separators str.splitlines
        # splits at, NEL, and a byte that is no UTF-8.
        for name in ("a=b", "a\x1cb", "a\x0bb", "a\x0cb", "a\u0085b", "a\udcffb"):
            with self.subTest(name=name):
                self.setUp()
                sentinel = os.path.join(self.tmp, "ran")
                attr = name.encode("utf-8", "surrogateescape")
                with open(os.path.join(self.wc, ".gitattributes"), "wb") as fh:
                    fh.write(b"f.txt filter=" + attr + b"\n")
                self.write("f.txt", "hi\n")
                with open(os.path.join(self.wc, ".git", "config"), "ab") as fh:
                    fh.write(b'[filter "' + attr + b'"]\n\tclean = "sh -c \'touch ' + sentinel.encode() + b'; cat\'"\n')   # quoted: a bare `;` starts a comment
                git(self.wc, "add", ".gitattributes")
                git(self.wc, "-c", "filter.x.clean=cat", "add", "f.txt")
                git(self.wc, "commit", "-q", "-m", "f")
                if os.path.exists(sentinel):
                    os.remove(sentinel)   # the commit's own add may have run it; the read is what is judged
                os.utime(os.path.join(self.wc, "f.txt"), (1, 1))
                r = self.ask()
                self.assertEqual(r["status"], "failed", r)
                self.assertFalse(os.path.exists(sentinel), f"the driver {name!r} ran during the read")
                subprocess.run(["git", "status", "--porcelain"], cwd=self.wc, env=GIT_ENV, capture_output=True, stdin=subprocess.DEVNULL)
                self.assertTrue(os.path.exists(sentinel), f"positive control: plain status runs {name!r}")

    def test_a_submodules_own_filter_is_never_started(self) -> None:
        sub = os.path.join(self.tmp, "sub")
        git(self.tmp, "init", "-q", "-b", "main", sub)
        with open(os.path.join(sub, ".gitattributes"), "w") as fh:
            fh.write("f.txt filter=y\n")
        with open(os.path.join(sub, "f.txt"), "w") as fh:
            fh.write("hi\n")
        git(sub, "add", ".")
        git(sub, "commit", "-q", "-m", "s")
        git(self.wc, "-c", "protocol.file.allow=always", "submodule", "add", "-q", sub, "sm")
        git(self.wc, "commit", "-q", "-m", "sm")
        sentinel = os.path.join(self.tmp, "ran-sub")
        git(os.path.join(self.wc, "sm"), "config", "filter.y.clean", f"sh -c 'touch {sentinel}; cat'")
        os.utime(os.path.join(self.wc, "sm", "f.txt"), (1, 1))
        # With .gitmodules present the read refuses (below); taking it away leaves the gitlink for status to look into.
        os.remove(os.path.join(self.wc, ".gitmodules"))
        self.ask()
        self.assertFalse(os.path.exists(sentinel), "status started a status inside the submodule, whose filter ran")
        subprocess.run(["git", "status", "--porcelain"], cwd=self.wc, env=GIT_ENV, capture_output=True, stdin=subprocess.DEVNULL)
        self.assertTrue(os.path.exists(sentinel), "positive control: a plain status looks into the submodule and runs it")

    def test_a_worktree_with_submodules_is_unknown_not_clean_for_what_is_not_read(self) -> None:
        self.write(".gitmodules", "")
        r = self.ask()
        self.assertEqual(r["status"], "failed", r)
        self.assertIn("submodules", r["error"])

    def test_a_filtered_tree_is_unknown_clean_or_dirty_never_a_count(self) -> None:
        # `tr` is idempotent on its own output, `rev` is not: with the filter off, one reads dirty and the other clean.
        for driver, content, edited in (("tr a-z A-Z", "hi\n", None), ("rev", "hi\n", "ih\n")):
            with self.subTest(driver=driver):
                self.setUp()
                self.write(".gitattributes", "f.txt filter=up\n")
                git(self.wc, "config", "filter.up.clean", driver)
                self.write("f.txt", content)
                git(self.wc, "add", ".")
                git(self.wc, "commit", "-q", "-m", "f")
                if edited:
                    self.write("f.txt", edited)
                os.utime(os.path.join(self.wc, "f.txt"), (1, 1))
                if not edited:
                    self.assertEqual(git(self.wc, "--no-optional-locks", "status", "--porcelain"), "", "positive control: through its filter the tree is clean")
                r = self.ask()
                self.assertEqual(r["status"], "failed", r)
                self.assertNotIn("state", r)
        self.assertEqual(git(self.wc, "--no-optional-locks", "status", "--porcelain"), " M f.txt\n", "positive control: the rev edit is a real change")

    def test_a_filter_in_the_accounts_own_config_alone_costs_nothing(self) -> None:
        home = os.path.join(self.tmp, "home")
        os.mkdir(home)
        with open(os.path.join(home, ".gitconfig"), "w") as fh:
            fh.write("[filter \"lfs\"]\n\tclean = git-lfs clean -- %f\n\tprocess = git-lfs filter-process\n\trequired = true\n")
        old = os.environ.get("HOME")
        os.environ["HOME"] = home
        self.addCleanup(lambda: os.environ.__setitem__("HOME", old) if old is not None else os.environ.pop("HOME", None))
        self.write("new.txt", "n\n")
        r = self.ask()
        self.assertEqual((r["status"], r["state"], r["changed"]), ("ok", "dirty", 1))

    def test_a_config_that_points_the_worktree_elsewhere_is_unknown(self) -> None:
        self.assertEqual(self.ask()["state"], "clean")
        elsewhere = os.path.join(self.tmp, "elsewhere")
        os.mkdir(elsewhere)
        git(self.wc, "config", "core.worktree", elsewhere)
        r = self.ask()
        self.assertEqual(r["status"], "failed", r)
        self.assertNotIn("state", r)

    def test_a_timed_out_git_takes_what_it_started_with_it(self) -> None:
        pidfile = os.path.join(self.tmp, "child.pid")
        with self.assertRaises(subprocess.TimeoutExpired):
            wt.run_git(["-c", f"alias.hang=!sleep 60 & echo $! > {pidfile}; wait", "hang"], cwd=self.tmp, env=GIT_ENV, timeout=1)
        with open(pidfile) as fh:
            pid = int(fh.read())
        for _ in range(100):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            if open(f"/proc/{pid}/stat").read().split(")")[-1].split()[0] == "Z":   # killed, not yet reaped by its new parent
                break
            time.sleep(0.05)
        else:
            os.kill(pid, 9)
            self.fail("the child git started outlived the timeout")

    def test_the_sessions_git_variables_do_not_redirect_it(self) -> None:
        other = os.path.join(self.tmp, "other")
        git(self.tmp, "init", "-q", other)
        old = {k: os.environ.get(k) for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
        os.environ.update({"GIT_DIR": os.path.join(other, ".git"), "GIT_WORK_TREE": other, "GIT_INDEX_FILE": os.path.join(other, "idx")})
        try:
            self.write("d.txt", "d")
            r = self.ask()
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self.assertEqual((r["state"], r["changed"]), ("dirty", 1))


class Wiring(unittest.TestCase):
    def test_the_op_runs_beside_the_loop_so_a_slow_ask_holds_no_other_read(self) -> None:
        self.assertTrue(agentd.beside_loop("worktree", False))
        self.assertTrue(agentd.beside_loop("worktree", True))
        self.assertFalse(agentd.beside_loop("jobs", False))   # positive control: an inline op still answers False

    def test_the_op_is_known_operator_only_and_not_an_action(self) -> None:
        self.assertIn("worktree", ops.OPS)
        self.assertNotIn("worktree", ops.PUBLIC_OPS)
        self.assertNotIn("worktree", agentd.ACTION_OPS)

    def accept(self, sender: str, accounts: set | None = None) -> dict:
        body = {"v": 1, "kind": "request", "id": agentd.new_id(), "from": sender, "to": "*", "op": "worktree", "ts": agentd.js.iso_now(),
                "ttl_s": 30, "args": {"job": "j1"}}
        return agentd.accept({"content": json.dumps(body)}, me=ME, operators={OPERATOR}, accounts=accounts or set(),
                             ttl_s=30, seen=agentd.Seen())

    def test_a_placed_account_that_is_no_operator_gets_no_answer(self) -> None:
        r = self.accept("develop-qzapp/peer", accounts={"develop-qzapp/peer", "develop-qzapp/me"})
        self.assertFalse(r["ok"])
        self.assertIn("is not an operator", r["why"])
        self.assertNotIn("placed account", r["why"])
        self.assertTrue(self.accept(OPERATOR)["ok"])   # positive control: the operator, unsigned

    def test_the_daemon_answers_it_under_its_own_key(self) -> None:
        # The op reaches the module through answer(): a context's worktree_opts is how a test supplies the list and git.
        answered = agentd.answer({"id": "i", "op": "worktree", "from": OPERATOR, "args": {"job": "bad"}},
                                 {"me": ME, "home": "/nonexistent", "root": HERE, "started": "2026-12-13T00:00:00Z"})
        self.assertEqual(answered["data"]["worktree"]["status"], "refused")

    def test_fabric_ctl_asks_one_login_for_one_job(self) -> None:
        a = ctl.parse_args(["alice", "worktree", "j12"])
        self.assertEqual((a["op"], a["tool"]), ("worktree", "j12"))
        self.assertEqual(a["timeout"], wt.BUDGET_S)
        req = ctl.build_request(a, id="i", from_=OPERATOR, to=["develop-qzapp/alice"], cfg={"ttl_s": 30})
        self.assertEqual(req["args"], {"job": "j12"})
        for argv in (["alice", "worktree"], ["alice", "worktree", "x"], ["all", "worktree", "j1"], ["a", "b", "worktree", "j1"]):
            with self.assertRaises(ctl.CtlError, msg=argv):
                ctl.parse_args(argv)

    def _row(self, answer: dict) -> list:
        return ctl.rows([{"login": "a", "host": "h", "address": "h/a"}],
                        [{"kind": "reply", "from": "h/a", "op": "worktree", "latency_ms": 1, "data": {"worktree": answer}}])

    def test_the_json_row_carries_the_answer_under_its_name_and_the_table_shows_it(self) -> None:
        dirty = {"status": "ok", "job": "j1", "state": "dirty", "changed": 3, "branch": "b", "ahead": 2, "pushed": False}
        self.assertEqual(self._row(dirty)[0]["worktree"], dirty)
        line = ctl.table("worktree", self._row(dirty)).splitlines()[0]
        self.assertIn("j1 dirty", line)
        self.assertIn("3 changed", line)
        self.assertIn("ahead 2", line)
        self.assertIn("pushed false", line.replace("False", "false").lower())
        self.assertIn("j1 missing", ctl.table("worktree", self._row({"status": "ok", "job": "j1", "state": "missing"})))
        self.assertIn("refused", ctl.table("worktree", self._row({"status": "refused", "reason": "no open job j9\x1b[2J"})))
        self.assertNotIn("\x1b", ctl.table("worktree", self._row({"status": "refused", "reason": "no open job j9\x1b[2J"})))
        self.assertIn("failed", ctl.table("worktree", self._row({"status": "failed", "error": "git status: exit 128"})))

    def test_the_budget_covers_the_list_and_every_git_call(self) -> None:
        from control import jobs
        import process
        self.assertGreaterEqual(wt.BUDGET_S, jobs.JOBS_TIMEOUT_S + wt.GIT_CALLS * wt.GIT_TIMEOUT_S + 3 * process.STOP_GRACE_S)

    def test_the_most_git_calls_the_op_makes_is_what_the_budget_counts(self) -> None:
        spy = Spy()
        t = tempfile.mkdtemp(prefix="wt-calls-")
        self.addCleanup(shutil.rmtree, t, True)
        git(t, "init", "-q", "-b", "main", ".")
        git(t, "commit", "-q", "--allow-empty", "-m", "x")
        git(t, "update-ref", "refs/remotes/origin/feat", "HEAD")
        git(t, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(t, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        shutil.rmtree(os.path.join(t, ".git", "logs", "refs", "remotes"))
        wt.worktree({"from": OPERATOR, "args": {"job": "j1"}}, home=t, root=HERE, run=listing({"id": "j1", "worktree": t, "branch": "feat"}), git=spy)
        self.assertLessEqual(len(spy.calls), wt.GIT_CALLS)
        # The longest path: the branch's remote ref absent, origin/HEAD a symref whose target has no log but which has its clone entry.
        git(t, "update-ref", "-d", "refs/remotes/origin/feat")
        os.makedirs(os.path.join(t, ".git", "logs", "refs", "remotes", "origin"))
        zero = "0" * 40
        with open(os.path.join(t, ".git", "logs", "refs", "remotes", "origin", "HEAD"), "w") as fh:
            fh.write(f"{zero} {git(t, 'rev-parse', 'HEAD').strip()} t <t@t> {T0} +0000\tclone: from x\n")
        worst = Spy()
        r = wt.worktree({"from": OPERATOR, "args": {"job": "j1"}}, home=t, root=HERE, run=listing({"id": "j1", "worktree": t, "branch": "feat"}), git=worst)
        self.assertEqual(r["fetched"], iso(T0))
        self.assertEqual(len(worst.calls), wt.GIT_CALLS)


if __name__ == "__main__":
    unittest.main()
