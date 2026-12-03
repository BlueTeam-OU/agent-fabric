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
                             (every_deletion_names_its_rule).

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
  *"--search"*) cat "$GH_MERGED_FILE" 2>/dev/null || echo '[]' ;;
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
               "GH_MERGED_FILE": getattr(self, "merged", "")}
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
        self.assertIn("because every commit has a patch-equivalent on origin/main (git cherry)", out)

    def test_one_unmatched_commit_stays(self):
        tip = self.commit("partly", [("a", "1\n"), ("b", "2\n")])
        self.main_gains(self.git("rev-parse", f"{tip}~1"))
        rc, out, err = self.run_cmd("--sweep")
        self.assertEqual(rc, 0, err)
        self.assertIn("partly", self.branches(), out)
        self.assertNotIn("deleted partly", out)

    def test_a_merge_commit_in_the_range_stays(self):
        # A merge's own resolution is not a patch cherry compares: with every other commit matched, it is still unjudged, so kept.
        self.commit("side", [("s", "1\n")])
        tip = self.commit("merged-in", [("a", "1\n")])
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
        tip = self.commit("squashed", [("a", "1\n"), ("b", "2\n")])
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
