#!/usr/bin/env python3
"""fabric-branches: a branch that landed on the default branch by another road than ancestry (j181, the owner 2026-12-03: 23 branches
and 4 worktrees of one login, squash-merged or cherry-picked, stayed for ever). Run as the command in sandboxes of their own, against
a bare origin and a fake gh. Oracles that run unchanged beside it: tests/test_branches.py, test_branches_sweep.py,
test_branches_remote.py, test_fabric_branches_cli.py.

Mutations planted on the source as formatted, each caught by the case named:
  tools/fabric/branches.py   Landing.cherry accepting a `+` row (one_unmatched_commit_stays); the merge-commit check dropped
                             (a_merge_commit_in_the_range_stays); headRefOid not compared (a_merged_pr_with_another_head_stays);
                             baseRefName not compared (a_merged_pr_into_another_base_stays); a failed gh read taken as none and the
                             run going on, or as landed (a_failing_github_read_keeps_the_branch_and_says_why); a full list read as
                             complete (a_search_that_reached_its_limit_is_not_complete); the worktree rule applied to a dirty tree
                             (a_dirty_worktree_stays); the rule not carried to the worktree (a_clean_worktree_of_a_landed_branch_goes);
                             the rule not applied to origin (origin_branches_follow_the_same_rule); the rule line dropped from the sweep
                             (every_deletion_names_its_rule); --verbatim dropped from patch-id
                             (a_commit_that_differs_from_main_only_in_whitespace_stays); the id count not compared with the commit
                             count (an_empty_commit_stays, an_empty_commit_beside_a_landed_one_stays); the main ids read per branch
                             (the_default_branch_is_read_once_per_merge_base); a failed read taken as no
                             (a_failed_git_read_keeps_the_branch_and_says_why); the deletion trusting the earlier rule
                             (the_landing_is_asked_again_at_deletion); the moved-tip check dropped (a_branch_that_moved_while_it_was_judged_stays).

The environment is built from scratch: PATH (a fake gh first, so no case reaches GitHub), HOME, LANG, TMPDIR, the state directory."""
from __future__ import annotations

import json
import os
import pwd
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
CMD = os.environ.get("FABRIC_BRANCHES") or os.path.join(ROOT, "bin", "fabric-branches")
GIT = ("git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false")
HOST = socket.gethostname().split(".")[0]
LOGIN = pwd.getpwuid(os.geteuid()).pw_name
MINE = f"{HOST}/{LOGIN}/"
# `gh pr list --state merged --search <sha>` answers the file $GH_MERGED_FILE (JSON, `[]` when absent), as GitHub does for a sha;
# `--state open --head <b>` answers none; $GH_FAIL fails every call.
FAKE_GH = """#!/bin/sh
[ -n "$GH_FAIL" ] && { echo "gh: HTTP 502 (https://api.github.com/graphql)" >&2; exit 1; }
case "$*" in
  *"--search"*)
    # $GH_ONCE: GitHub answers the first search only, as a head that stopped being the merged one would.
    n=$(cat "$GH_COUNT_FILE" 2>/dev/null || echo 0); echo $((n + 1)) > "$GH_COUNT_FILE"
    # $GH_MOVE_TO: someone moves the branch during the second read, which still answers for the old tip.
    [ -n "$GH_MOVE_TO" ] && [ "$n" -gt 0 ] && git -C "$GH_MOVE_REPO" update-ref "refs/heads/$GH_MOVE_BRANCH" "$GH_MOVE_TO"
    [ -n "$GH_FAIL_AFTER" ] && [ "$n" -ge "$GH_FAIL_AFTER" ] && { echo "gh: HTTP 502 (https://api.github.com/graphql)" >&2; exit 1; }
    if [ -n "$GH_ONCE" ] && [ "$n" -gt 0 ]; then echo '[]'; else cat "$GH_MERGED_FILE" 2>/dev/null || echo '[]'; fi ;;
  *) echo '[]' ;;
esac
"""


class Landed(unittest.TestCase):
    def setUp(self):
        self.t = os.path.realpath(tempfile.mkdtemp(prefix="landed-"))
        self.addCleanup(shutil.rmtree, self.t, True)
        self.bin = os.path.join(self.t, "bin")
        os.makedirs(self.bin)
        with open(os.path.join(self.bin, "gh"), "w", encoding="utf-8") as fh:
            fh.write(FAKE_GH)
        os.chmod(os.path.join(self.bin, "gh"), 0o755)
        self.merged = os.path.join(self.t, "merged.json")
        self.cfg = os.path.join(self.t, "claude-config")
        os.makedirs(os.path.join(self.cfg, "sessions"))
        self.tmp = os.path.join(self.t, "tmp")
        os.makedirs(self.tmp)
        self.origin = os.path.join(self.t, "origin.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.origin], env=self.env(), check=True, timeout=30)
        self.wc = os.path.join(self.t, "wc")
        subprocess.run(["git", "clone", "-q", self.origin, self.wc], env=self.env(), check=True, timeout=30, stderr=subprocess.DEVNULL)
        self.git("commit", "-q", "--allow-empty", "-m", "base")
        self.git("push", "-q", "origin", "HEAD:main")
        self.git("remote", "set-head", "origin", "main")
        self.git("checkout", "-q", "--detach")   # the working copy stands on no branch a case makes or deletes

    def env(self, **extra) -> dict:
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": self.t, "LANG": "C.UTF-8", "TMPDIR": self.tmp,
               "AGENT_FABRIC_STATE_DIR": os.path.join(self.t, "state"), "GH_REPO": "o/r", "GIT_CONFIG_GLOBAL": os.devnull,
               "PYTHONDONTWRITEBYTECODE": "1", "CLAUDE_CONFIG_DIR": self.cfg, "CLAUDE_CODE_TMPDIR": self.tmp,
               "GH_MERGED_FILE": getattr(self, "merged", ""), "GH_COUNT_FILE": os.path.join(self.t, "count") if hasattr(self, "t") else ""}
        env.update(extra)
        return env

    def git(self, *args, cwd=None) -> str:
        r = subprocess.run([*GIT, "-C", cwd or self.wc, *args], env=self.env(), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, f"git {args}: {r.stderr}")
        return r.stdout.strip()

    def run_cmd(self, *args, **extra):
        r = subprocess.run([CMD, *args], cwd=self.wc, env=self.env(**extra), capture_output=True, text=True, timeout=300)
        return r.returncode, r.stdout, r.stderr

    def branches(self) -> set[str]:
        return set(self.git("for-each-ref", "--format=%(refname:short)", "refs/heads/").split())

    def on_origin(self) -> set[str]:
        return set(self.git("for-each-ref", "--format=%(refname:short)", "refs/heads/", cwd=self.origin).split())

    def commit(self, name: str, files: list[tuple[str, str]], base: str = "origin/main") -> str:
        """Branch `name` from `base` with one commit per (file, text); its tip."""
        self.git("checkout", "-q", "-B", name, base)
        for f, text in files:
            with open(os.path.join(self.wc, f), "w", encoding="utf-8") as fh:
                fh.write(text)
            self.git("add", f)
            self.git("commit", "-q", "-m", f"{name}: {f}")
        tip = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "--detach")
        return tip

    def main_gains(self, *commits: str, squash_of: str | None = None) -> None:
        """origin/main takes the commits by cherry-pick (a new sha each, the same patch), or the whole of branch `squash_of` as one commit."""
        self.git("checkout", "-q", "--detach", "origin/main")
        # Main moves first, so a pick is a new sha: picked onto an unmoved main within one second it would be the very commit.
        self.git("commit", "-q", "--allow-empty", "-m", "main moves")
        if squash_of:
            self.git("merge", "-q", "--squash", squash_of)
            self.git("commit", "-q", "-m", f"squash {squash_of}")
        for c in commits:
            self.git("cherry-pick", c)
        self.git("push", "-q", "origin", "HEAD:main")

    def merged_pr(self, sha: str, number: int = 5, base: str = "main", oid: str | None = None) -> None:
        with open(self.merged, "w", encoding="utf-8") as fh:
            json.dump([{"number": number, "headRefOid": oid or sha, "baseRefName": base}], fh)

    # j227 (the owner, 2026-12-09): a live job's branch is kept by every landed rule; an unreadable job list keeps every landed one.
    def jobs(self, *jobs, raw=None) -> None:
        directory = os.path.join(self.t, "state", "agents", LOGIN)
        os.makedirs(directory, exist_ok=True)
        with open(os.path.join(directory, "jobs.json"), "w", encoding="utf-8") as fh:
            fh.write(raw if raw is not None else json.dumps({"seq": 1, "jobs": list(jobs)}))

    @staticmethod
    def job(state: str, branch: str) -> dict:
        return {"id": "j7", "title": "t", "state": state, "worktree": None, "branch": branch, "project": None,
                "working_copy": None, "topic": None, "source": {}, "artifacts": [], "created": "x", "updated": "x", "log": []}

    def landed_branch(self, how: str) -> None:
        """Branch `job`, landed on origin/main by squash (a merged pull request) or by cherry-pick; files unique per call."""
        self.landed = getattr(self, "landed", 0) + 1
        files = [(f"f{self.landed}-{i}", "x\n") for i in range(2)]
        if how == "squash":
            self.merged_pr(self.commit("job", files))
            self.main_gains(squash_of="job")
        else:
            self.main_gains(self.commit("job", files[:1]))

    def test_a_live_jobs_landed_branch_is_kept_by_the_report_and_the_sweep_and_a_finished_ones_goes(self):
        for how in ("squash", "patch-id"):
            for state in ("queued", "active", "paused", "blocked", "handing-over"):
                with self.subTest(how=how, state=state):
                    self.landed_branch(how)
                    self.jobs(self.job(state, "job"))
                    rc, out, err = self.run_cmd()
                    self.assertEqual(rc, 0, err)
                    self.assertIn("the branch of a live job: kept", out)
                    self.assertNotIn("would delete:\n  job", out)
                    rc, out, err = self.run_cmd("--sweep")
                    self.assertEqual(rc, 0, err)
                    self.assertIn("job", self.branches(), out)
                    self.assertIn("KEPT job — the branch of a live job", out)
                    self.git("branch", "-q", "-D", "job")
            with self.subTest(how=how, state="done"):          # the positive control: the same branch, its job finished
                self.landed_branch(how)
                self.jobs(self.job("done", "job"))
                rc, out, err = self.run_cmd("--sweep")
                self.assertEqual(rc, 0, err)
                self.assertNotIn("job", self.branches(), out)

    def test_a_live_job_at_0_ahead_is_not_safe_to_delete(self):
        # Landed branches are ahead, so only a branch at the default branch's tip (a queued job's) reaches the `zero` list.
        self.commit("job", [])
        self.jobs(self.job("queued", "job"))
        rc, out, err = self.run_cmd()
        self.assertEqual(rc, 0, err)
        self.assertNotRegex(out, r"safe to delete \(0\):[^\n]*\bjob\b")
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertIn("job", self.branches(), out)

    def test_a_live_jobs_landed_branch_on_origin_is_kept_by_the_report_and_the_sweep(self):
        name = f"{MINE}feat/j7"
        for how in ("squash", "patch-id"):
            for state in ("queued", "active", "paused", "blocked", "handing-over"):
                with self.subTest(how=how, state=state):
                    self.landed_branch(how)
                    self.git("branch", "-q", "-m", "job", name)
                    self.git("push", "-q", "origin", f"{name}:refs/heads/{name}")
                    self.jobs(self.job(state, name))
                    rc, out, err = self.run_cmd()
                    self.assertEqual(rc, 0, err)
                    self.assertIn(f"  KEPT origin/{name} — the branch of a live job", out.splitlines())
                    self.assertNotIn(f"  {name}", out.splitlines())
                    rc, out, err = self.run_cmd("--sweep")
                    self.assertEqual(rc, 0, err)
                    self.assertIn(name, self.on_origin(), out)
                    self.assertIn(f"  KEPT origin/{name} — the branch of a live job", out.splitlines())
                    self.assertNotIn(f"deleted origin/{name}", out)
                    self.git("branch", "-q", "-D", name)
                    self.git("push", "-q", "origin", "--delete", name)
            with self.subTest(how=how, state="done"):          # the positive control: the same branch, its job finished
                self.landed_branch(how)
                self.git("branch", "-q", "-m", "job", name)
                self.git("push", "-q", "origin", f"{name}:refs/heads/{name}")
                self.jobs(self.job("done", name))
                rc, out, err = self.run_cmd("--sweep")
                self.assertEqual(rc, 0, err)
                self.assertNotIn(name, self.on_origin(), out)

    def test_an_unreadable_job_list_keeps_every_landed_branch_on_origin_and_says_so(self):
        name = f"{MINE}anc"
        self.commit(name, [])
        self.git("push", "-q", "origin", f"{name}:refs/heads/{name}")
        for raw in ("{not json", "[" * 100000):
            with self.subTest(raw[:6]):
                self.jobs(raw=raw)
                rc, out, err = self.run_cmd("--sweep")
                self.assertEqual(rc, 0, err)
                self.assertIn(name, self.on_origin(), out)
                self.assertIn(f"  KEPT origin/{name} — the job list cannot be read", out.splitlines())
                self.assertIn("no branch is deleted for being landed", err)
        self.jobs()                                            # the positive control: a readable, empty list deletes it
        rc, out, err = self.run_cmd("--sweep")
        self.assertNotIn(name, self.on_origin(), out)

    def test_an_unreadable_job_list_keeps_every_landed_branch_and_says_so(self):
        self.landed_branch("squash")
        self.commit("ancestor", [])
        self.main_gains(self.commit("picked", [("p", "1\n")]))
        for raw in ("{not json", "[" * 100000):
            with self.subTest(raw[:6]):
                self.jobs(raw=raw)
                rc, out, err = self.run_cmd()
                self.assertEqual(rc, 0, err)
                self.assertIn("kept, the job list cannot be read: ", out)
                rc, out, err = self.run_cmd("--sweep")
                self.assertEqual(rc, 0, err)
                self.assertTrue({"job", "picked", "ancestor"} <= self.branches(), out)
                self.assertIn("KEPT job — the job list cannot be read", out)
                self.assertIn("no branch is deleted for being landed", err)
        self.jobs()                                            # the positive control: a readable, empty list deletes them
        rc, out, err = self.run_cmd("--sweep")
        self.assertFalse({"job", "picked", "ancestor"} & self.branches(), out)

    def test_json_counts_a_landed_branch_of_an_unreadable_job_list_unknown_and_a_live_jobs_not_deletable(self):
        self.commit("ancestor", [])
        def deletable():
            rc, out, err = self.run_cmd("--json")
            self.assertEqual(rc, 0, err)
            return {b["name"]: b["deletable"] for b in json.loads(out)["branches"]}["ancestor"]
        self.jobs()
        self.assertIs(deletable(), True)
        self.jobs(self.job("active", "ancestor"))
        self.assertIs(deletable(), False)
        self.jobs(raw="{")
        self.assertIsNone(deletable())

    def test_ancestry_is_still_the_first_rule(self):
        self.commit("done", [("a", "1\n")])
        self.git("checkout", "-q", "--detach", "origin/main")
        self.git("merge", "-q", "--ff-only", "done")
        self.git("push", "-q", "origin", "HEAD:main")
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("done", self.branches())
        self.assertIn("because on origin/main (ancestry)", out)

    def test_every_commit_cherry_equivalent_is_deleted(self):
        tip = self.commit("picked", [("a", "1\n"), ("b", "2\n")])
        first = self.git("rev-parse", f"{tip}~1")
        self.main_gains(first, tip)
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("picked", self.branches(), out)
        self.assertIn("deleted picked (", out)
        self.assertIn("because every commit has the same patch-id (git patch-id --verbatim) as a commit on origin/main since the merge base", out)

    def test_one_unmatched_commit_stays(self):
        tip = self.commit("partly", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(self.git("rev-parse", f"{tip}~1"))
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertIn("partly", self.branches(), out)
        self.assertNotIn("deleted partly", out)

    def test_a_commit_that_differs_from_main_only_in_whitespace_stays(self):
        # git cherry marks it `-`: its patch-id ignores whitespace. A positive control is test_every_commit_cherry_equivalent_is_deleted.
        self.commit("indent", [("a.py", "def f():\n    return 2\n")])
        self.git("checkout", "-q", "--detach", "origin/main")
        with open(os.path.join(self.wc, "a.py"), "w", encoding="utf-8") as fh:
            fh.write("def f():\nreturn 2\n")
        self.git("add", "a.py")
        self.git("commit", "-q", "-m", "main's own spelling")
        self.git("push", "-q", "origin", "HEAD:main")
        self.assertTrue(self.git("cherry", "origin/main", "indent").startswith("-"), "the premise: cherry calls it equivalent")
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertIn("indent", self.branches(), out)

    def test_the_landing_is_asked_again_at_deletion(self):
        tip = self.commit("squashed", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(squash_of="squashed")
        self.merged_pr(tip)
        rc, out, err = self.run_cmd("--sweep", GH_ONCE="1")
        self.assertEqual(rc, 0, err)
        self.assertIn("squashed", self.branches(), out)
        self.assertIn("KEPT squashed", out)

    def test_a_branch_that_moved_while_it_was_judged_stays(self):
        tip = self.commit("squashed", [("a", "1\n"), ("b", "2\n")])
        other = self.commit("elsewhere", [("z", "9\n")])
        self.git("branch", "-q", "-D", "elsewhere")   # a branch of its own would be judged first and take the fake's one move
        self.main_gains(squash_of="squashed")
        self.merged_pr(tip)
        rc, out, err = self.run_cmd("--sweep", GH_MOVE_TO=other, GH_MOVE_REPO=self.wc, GH_MOVE_BRANCH="squashed")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.git("rev-parse", "squashed"), other, "the moved branch is not deleted, nor changed")
        self.assertIn("KEPT squashed — it moved while it was judged", out)

    def test_a_landing_that_could_not_be_read_is_not_known_never_no_longer_landed(self):
        tip = self.commit("squashed", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(squash_of="squashed")
        self.merged_pr(tip)
        # The first search answers (the report lists it); the second fails: GH_FAIL_AFTER is the fake's count at which it starts to fail.
        rc, out, err = self.run_cmd("--sweep", GH_FAIL_AFTER="1")
        self.assertEqual(rc, 0, err)
        self.assertIn("KEPT squashed — its landing is not known (see stderr)", out)
        self.assertNotIn("no longer landed", out)
        self.assertIn("merged pull requests cannot be read", err)

    def test_a_landing_that_is_answered_no_at_deletion_says_so(self):
        tip = self.commit("squashed", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(squash_of="squashed")
        self.merged_pr(tip)
        rc, out, err = self.run_cmd("--sweep", GH_ONCE="1")
        self.assertEqual(rc, 0, err)
        self.assertIn("KEPT squashed — no longer landed when asked again", out)

    def landing(self):
        """A Landing run in-process against the working copy, for the reads a sandboxed command cannot be made to fail."""
        sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
        import branches
        here = os.getcwd()
        os.chdir(self.wc)
        self.addCleanup(os.chdir, here)
        return branches, branches.Landing("origin/main", "main")

    def test_a_cherry_pick_whose_file_main_later_edits_in_conflict_is_deleted(self):
        # The case merge-tree called a conflict and kept (the owner's read-back of #776: 8 of 9 landed branches stayed).
        tip = self.commit("picked", [("a", "line\n")])
        self.main_gains(tip)
        self.git("checkout", "-q", "--detach", "origin/main")
        with open(os.path.join(self.wc, "a"), "w", encoding="utf-8") as fh:
            fh.write("main rewrote it\n")
        self.git("commit", "-q", "-am", "main edits the same line")
        self.git("push", "-q", "origin", "HEAD:main")
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("picked", self.branches(), out)

    def test_binary_twins_with_different_blobs_stay_and_the_same_blob_goes(self):
        def put(name: str, data: bytes) -> str:
            self.git("checkout", "-q", "-B", name, "origin/main")
            with open(os.path.join(self.wc, "b.bin"), "wb") as fh:
                fh.write(data)
            self.git("add", "b.bin")
            self.git("commit", "-q", "-m", name)
            sha = self.git("rev-parse", "HEAD")
            self.git("checkout", "-q", "--detach")
            return sha
        same = put("same-blob", b"\x00\x01\x02")
        other = put("other-blob", b"\x00\x01\x03")
        self.main_gains(same)
        self.git("checkout", "-q", "--detach", "origin/main")
        self.git("reset", "-q", "--hard", "origin/main")
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("same-blob", self.branches(), "the control: the same blob landed")
        # The twin differs from the landed commit by its blob alone, which the diff shows as the same "Binary files differ" line.
        self.assertIn("other-blob", self.branches(), out)
        self.assertNotEqual(other, same)

    def test_an_empty_commit_stays(self):
        self.git("checkout", "-q", "-B", "empty", "origin/main")
        self.git("commit", "-q", "--allow-empty", "-m", "nothing")
        self.git("checkout", "-q", "--detach")
        self.git("checkout", "-q", "--detach", "origin/main")
        self.git("commit", "-q", "--allow-empty", "-m", "main has one too")
        self.git("push", "-q", "origin", "HEAD:main")
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertIn("empty", self.branches(), out)

    def test_an_empty_commit_beside_a_landed_one_stays(self):
        tip = self.commit("mixed", [("a", "1\n")])
        self.git("checkout", "-q", "mixed")
        self.git("commit", "-q", "--allow-empty", "-m", "nothing")
        self.git("checkout", "-q", "--detach")
        self.main_gains(tip)
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertIn("mixed", self.branches(), out)

    def test_a_failed_git_read_keeps_the_branch_and_says_why(self):
        import contextlib
        import io
        import unittest.mock
        tip = self.commit("picked", [("a", "1\n")])
        self.main_gains(tip)
        branches, landing = self.landing()
        self.assertIsNotNone(landing.cherry(tip, "picked"), "the control: the real reads call it landed")
        real = branches.git.run
        for failing in ("patch-id", "merge-base", "rev-list"):
            def run(repo, *args, _f=failing, **kw):
                if args[:1] == (_f,):
                    return subprocess.CompletedProcess(args, 128, stdout="", stderr="fatal")
                return real(repo, *args, **kw)
            fresh = branches.Landing("origin/main", "main")
            said = io.StringIO()
            with unittest.mock.patch.object(branches.git, "run", run), contextlib.redirect_stderr(said):
                self.assertIsNone(fresh.cherry(tip, "picked"), failing)
            self.assertIn("could not tell whether picked is patch-equivalent on origin/main", said.getvalue(), failing)
            self.assertTrue(fresh.unknown, failing)
        # "Not known" belongs to one call: the next call that gets an answer, here a plain no, is not tainted by it.
        other = self.commit("unmatched", [("u", "1\n")])
        with unittest.mock.patch.object(branches.gh, "run", lambda *a, **k: "[]"):
            self.assertIsNone(landing.rule(other, "unmatched"))
        self.assertFalse(landing.unknown)

    def test_the_default_branch_is_read_once_per_merge_base(self):
        import unittest.mock
        one = self.commit("one", [("a", "1\n")])
        two = self.commit("two", [("b", "2\n")])
        self.main_gains(one, two)
        branches, landing = self.landing()
        real = branches.git.run
        reads = []

        def run(repo, *args, **kw):
            if args[:1] == ("log",):
                reads.append(args)
            return real(repo, *args, **kw)
        with unittest.mock.patch.object(branches.git, "run", run):
            self.assertIsNotNone(landing.cherry(one, "one"))
            self.assertIsNotNone(landing.cherry(two, "two"))
        self.assertEqual(len(reads), 3, "one log of the branches' commits each, and one of main for the shared merge base")

    def test_a_merge_commit_in_the_range_stays(self):
        # A merge's own resolution is not a patch cherry compares: with every other commit matched, it is still unjudged, so kept.
        self.commit("side", [("s", "1\n")])
        self.commit("merged-in", [("a", "1\n")])
        self.git("checkout", "-q", "merged-in")
        self.git("merge", "-q", "--no-ff", "-m", "merge side", "side")
        self.git("checkout", "-q", "--detach")
        picks = self.git("rev-list", "--reverse", "--no-merges", "origin/main..merged-in").split()
        self.main_gains(*picks)
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertIn("merged-in", self.branches(), out)

    def test_a_squash_merged_pull_request_head_is_deleted(self):
        tip = self.commit("squashed", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(squash_of="squashed")
        self.merged_pr(tip)
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("squashed", self.branches(), out)
        self.assertIn("because its tip is the head of merged pull request #5 (squash-landed)", out)

    def test_an_unmerged_or_closed_pull_request_head_stays(self):
        # The positive control is the case above: the same branch shape, deleted when GitHub says merged. Here GitHub lists no merged PR.
        self.commit("closed", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(squash_of="closed")
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertIn("closed", self.branches(), out)

    def test_a_merged_pr_with_another_head_stays(self):
        tip = self.commit("moved", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(squash_of="moved")
        self.merged_pr(tip, oid="0" * 40)           # the PR merged an earlier head: the branch has work past it
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertIn("moved", self.branches(), out)

    def test_a_merged_pr_into_another_base_stays(self):
        tip = self.commit("stacked", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(squash_of="stacked")
        self.merged_pr(tip, base="feature")
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertIn("stacked", self.branches(), out)

    def test_a_failing_github_read_keeps_the_branch_and_says_why(self):
        tip = self.commit("squashed", [("a", "1\n"), ("b", "2\n")])
        self.commit("ancestor", [])
        self.main_gains(squash_of="squashed")
        self.merged_pr(tip)
        rc, out, err = self.run_cmd("--sweep", GH_FAIL="1")
        self.assertIn("squashed", self.branches(), out)
        self.assertIn("merged pull requests cannot be read", err)
        self.assertIn("squashed is kept", err)
        self.assertNotIn("ancestor", self.branches(), "the sweep ran: a branch at main's tip goes without GitHub")
        rc, out, err = self.run_cmd("--sweep")
        self.assertNotIn("squashed", self.branches(), "the same state with GitHub answering is deleted")

    def test_a_search_that_reached_its_limit_is_not_complete(self):
        self.commit("squashed", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(squash_of="squashed")
        with open(self.merged, "w", encoding="utf-8") as fh:
            json.dump([{"number": n, "headRefOid": "1" * 40, "baseRefName": "main"} for n in range(100)], fh)
        rc, out, err = self.run_cmd("--sweep")
        self.assertIn("squashed", self.branches(), out)
        self.assertIn("may be cut", err)

    def test_a_clean_worktree_of_a_landed_branch_goes_and_a_dirty_one_stays(self):
        clean = self.commit("wt-clean", [("a", "1\n"), ("b", "2\n")])
        dirty = self.commit("wt-dirty", [("c", "1\n"), ("d", "2\n")])
        self.main_gains(squash_of="wt-clean")
        self.main_gains(squash_of="wt-dirty")
        paths = {n: os.path.join(self.t, n) for n in ("wt-clean", "wt-dirty")}
        for n, p in paths.items():
            self.git("worktree", "add", "-q", p, n)
        with open(os.path.join(paths["wt-dirty"], "scratch"), "w", encoding="utf-8") as fh:
            fh.write("unsaved\n")
        with open(self.merged, "w", encoding="utf-8") as fh:
            json.dump([{"number": 5, "headRefOid": clean, "baseRefName": "main"},
                       {"number": 6, "headRefOid": dirty, "baseRefName": "main"}], fh)
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertFalse(os.path.exists(paths["wt-clean"]), out)
        self.assertIn(f"removed worktree {paths['wt-clean']}", out)
        self.assertIn("because its commits are on no remote but have landed", out)
        self.assertTrue(os.path.isdir(paths["wt-dirty"]), out)
        self.assertIn(f"  2   {paths['wt-dirty']}  wt-dirty  1 uncommitted change(s), 2 commit(s) on no remote", out)
        self.assertIn("wt-dirty", self.branches(), "its branch is checked out in the worktree that stays")
        self.assertNotIn("wt-clean", self.branches())

    def test_origin_branches_follow_the_same_rule(self):
        tip = self.commit("sq", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(squash_of="sq")
        ch = self.commit("ch", [("x", "1\n")])
        self.main_gains(ch)
        keep = self.commit("keep", [("y", "1\n")])
        for n, t in ((f"{MINE}for/sq", tip), (f"{MINE}for/ch", ch), (f"{MINE}for/keep", keep)):
            self.git("push", "-q", "origin", f"{t}:refs/heads/{n}")
        self.merged_pr(tip)
        rc, out, err = self.run_cmd()
        self.assertEqual(rc, 0, err)
        self.assertIn(f"  {MINE}for/sq", out.splitlines())
        self.assertIn(f"  {MINE}for/ch", out.splitlines())
        self.assertNotIn(f"  {MINE}for/keep", out.splitlines())
        self.assertEqual(len(self.on_origin()), 4, "the report deletes nothing")
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.on_origin(), {"main", f"{MINE}for/keep"}, out)
        self.assertIn("because its tip is the head of merged pull request #5", out)

    def test_every_deletion_names_its_rule(self):
        # One of each road, and the count of rule lines is the count of deletions.
        tip = self.commit("sq", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(squash_of="sq")
        ch = self.commit("ch", [("x", "1\n")])
        self.main_gains(ch)
        self.merged_pr(tip)
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        lines = out.splitlines()
        for i, l in enumerate(lines):
            if l.startswith("deleted "):
                self.assertTrue(lines[i + 1].startswith("  because "), (l, lines[i + 1]))
        self.assertEqual(sum(1 for l in lines if l.startswith("deleted ")), 2, out)


if __name__ == "__main__":
    unittest.main()
