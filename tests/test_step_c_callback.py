#!/usr/bin/env python3
"""docs/split/move-plan.md §3, step C: the import callback and its tree check,
around step D's removal of operator/ (j1318).

The command, the callback and the tree check are read out of the plan itself,
never copied here, so this test follows the document: a change to the callback
is judged by the fixture below, and a change to the wording that stops the
extraction fails the test loudly.

The fixture is a small source repository: operator/ files, a KEEP path at its
old place, a step-B shim symlink at an old path, commits that delete an old
path while adding it under operator/ (one whose old name sorts before
"operator/", one after: git fast-import applies a commit's changes in order,
so only the second lets the delete win over the add), and a last commit
`git rm -r operator/`. Cases:
  1. the tip before the removal: the filtered HEAD^{tree} equals <source>:operator;
  2. the tip after it: the filtered tree is empty and the plan's check cannot pass;
  3. no shim reaches any filtered commit, and the same-commit delete-and-add keeps
     the file in every commit that has it.

Needs `git filter-repo`, which CI pins (ci.yml platform-smoke, stripped-nightly.yml).
Missing under GITHUB_ACTIONS it is a FAIL, since a skip there would hide that the pin
went; elsewhere the suite says so and exits 0 (a skip, never a pass of anything).
stripped_run.py hides GITHUB_* from the test, so the stripped job's workflow step
checks the pin itself.

Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory

scrub_process_env()

PLAN = os.path.join(ROOT, "docs", "split", "move-plan.md")
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # git hash-object -t tree /dev/null
FAILED = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global FAILED
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else (f" — {detail}" if detail else "")))
    if not ok:
        FAILED += 1


def extract_plan() -> tuple[list[str], str, str]:
    """(filter-repo argv up to its callback body, the callback body, the tree check's comment)."""
    text = open(PLAN, encoding="utf-8").read()
    cmd = re.search(r"^(git filter-repo --force --commit-callback \"\$\(cat step-c-callback\.py\)\")$", text, re.M)
    body = re.search(r"with `step-c-callback\.py`[^\n]*:\n\n```python\n(.*?)\n```", text, re.S)
    tree = re.search(r"^git rev-parse HEAD\^\{tree\}\s+# must equal: (git -C <agent-fabric> rev-parse <source sha>:operator)$", text, re.M)
    if not (cmd and body and tree):
        print("FAIL the plan no longer holds the step-C command, callback and tree check in the shape this test reads: "
              f"command={bool(cmd)} callback={bool(body)} tree check={bool(tree)}")
        sys.exit(1)
    argv = shlex.split(cmd.group(1))
    assert argv[-1] == "$(cat step-c-callback.py)", argv
    return argv[:-1], body.group(1), tree.group(1)


def git(repo: str, *args: str, env: dict[str, str], check_rc: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", repo, *args], env=env, text=True, capture_output=True, timeout=120, check=check_rc)


def commit(repo: str, env: dict[str, str], msg: str, files: dict[str, str | tuple[str, str]], remove: tuple[str, ...] = ()) -> None:
    """files: path -> text, or (path -> ("symlink", target))."""
    for p in remove:
        git(repo, "rm", "-q", "-r", "-f", p, env=env)
    for p, v in files.items():
        full = os.path.join(repo, p)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if os.path.lexists(full):
            os.remove(full)
        if isinstance(v, tuple):
            os.symlink(v[1], full)
        else:
            with open(full, "w", encoding="utf-8") as f:
                f.write(v)
        git(repo, "add", "-f", p, env=env)
    git(repo, "commit", "-q", "--allow-empty", "-m", msg, env=env)


def build_source(base: str, env: dict[str, str]) -> str:
    """History up to the tip before step D's removal."""
    src = os.path.join(base, "source")
    subprocess.run(["git", "init", "-q", "-b", "main", src], env=env, check=True)
    commit(src, env, "before step B", {
        "tools/engine.py": "engine\n",                       # never kept
        "identities/roles/a.md": "role a\n",                 # a KEEP path at its old place
        "runtime/hosts/registry.json": "{}\n",               # KEEP; its old name sorts after operator/
        "policies/hygiene.json": "{\"v\": 1}\n",             # KEEP; becomes a shim
        "operator/README.md": "operator\n",
    })
    commit(src, env, "step B: move and shim", {
        "operator/identities/roles/a.md": "role a\n",
        "operator/runtime/hosts/registry.json": "{}\n",
        "operator/policies/hygiene.json": "{\"v\": 1}\n",
        "policies/hygiene.json": ("symlink", "../operator/policies/hygiene.json"),  # the shim
    }, remove=("identities/roles/a.md", "runtime/hosts/registry.json"))
    commit(src, env, "operator edits", {"operator/policies/hygiene.json": "{\"v\": 2}\n", "operator/new.md": "new\n"})
    return src


def import_tip(base: str, name: str, src: str, env: dict[str, str], plan: tuple[list[str], str, str]) -> tuple[str, str]:
    """The plan's clone, filter-repo and tree check; (filtered repository, its HEAD^{tree})."""
    argv, body, _ = plan
    scratch = os.path.join(base, name)
    subprocess.run(["git", "clone", "-q", "--no-local", "--no-tags", "--single-branch", "--branch", "main", src, scratch],
                   env=env, check=True, capture_output=True)
    git(scratch, "remote", "remove", "origin", env=env)
    r = subprocess.run([*argv, body], cwd=scratch, env=env, text=True, capture_output=True, timeout=300)
    if r.returncode != 0:
        print(f"FAIL {name}: filter-repo exited {r.returncode}: {r.stderr.strip()[-300:]}")
        sys.exit(1)
    return scratch, git(scratch, "rev-parse", "HEAD^{tree}", env=env).stdout.strip()


def main() -> int:
    if not shutil.which("git-filter-repo"):
        if os.environ.get("GITHUB_ACTIONS"):
            print("FAIL git filter-repo is not installed, and CI's workflow pins it: nothing was run")
            return 1
        print("SKIP git filter-repo is not installed here; nothing was run")
        return 0
    plan = extract_plan()
    base = tempfile.mkdtemp(prefix="step-c-")
    try:
        home = os.path.join(base, "home")
        os.makedirs(home)
        env = git_env({"PATH": os.environ["PATH"], "HOME": home, "LC_ALL": "C", "TZ": "UTC"})

        src = build_source(base, env)
        rm = subprocess.run(["git", "-C", src, "rev-parse", "HEAD"], env=env, text=True, capture_output=True, check=True).stdout.strip()

        # 1. the tip before the removal: the plan's own check passes
        want = git(src, "rev-parse", f"{rm}:operator", env=env).stdout.strip()
        filtered, tree = import_tip(base, "before", src, env, plan)
        check("before the removal: HEAD^{tree} equals <source>:operator", tree == want, f"{tree} != {want}")
        files = git(filtered, "ls-tree", "-r", "--name-only", "HEAD", env=env).stdout.split()
        check("before the removal: the filtered tree is operator/ at the root",
              sorted(files) == ["README.md", "identities/roles/a.md", "new.md", "policies/hygiene.json", "runtime/hosts/registry.json"], str(files))

        # 3. shim dropped, delete-and-add kept, in every filtered commit
        shims = [ln for c in git(filtered, "rev-list", "HEAD", env=env).stdout.split()
                 for ln in git(filtered, "ls-tree", "-r", c, env=env).stdout.splitlines() if ln.startswith("120000")]
        check("no step-B shim reaches any filtered commit", not shims, str(shims))
        for p in ("identities/roles/a.md", "runtime/hosts/registry.json"):
            r = git(filtered, "cat-file", "-e", f"HEAD:{p}", env=env, check_rc=False)
            check(f"a delete and an add of {p} in one commit keeps the file", r.returncode == 0, r.stderr.strip())
        check("a path never kept (tools/engine.py) is absent from the filtered tip",
              git(filtered, "cat-file", "-e", "HEAD:tools/engine.py", env=env, check_rc=False).returncode != 0)

        # 2. the tip after the removal: the hazard the plan's wording names
        after = os.path.join(base, "after-source")
        subprocess.run(["git", "clone", "-q", "--no-local", src, after], env=env, check=True, capture_output=True)
        git(after, "rm", "-q", "-r", "operator/", env=env)
        git(after, "commit", "-q", "-m", "step D: git rm -r operator/", env=env)
        after_tip = git(after, "rev-parse", "HEAD", env=env).stdout.strip()
        filtered2, tree2 = import_tip(base, "after", after, env, plan)
        check("after the removal: the filtered tree is empty", tree2 == EMPTY_TREE, tree2)
        rr = git(after, "rev-parse", f"{after_tip}:operator", env=env, check_rc=False)
        check("after the removal: the plan's check cannot pass (the source has no operator/)",
              rr.returncode != 0 and tree2 != rr.stdout.strip(), f"rc={rr.returncode} out={rr.stdout.strip()}")
        # The removal is one commit more, kept though its tree is empty: every earlier
        # commit survives the second import, none folded into another.
        count1 = len(git(filtered, "rev-list", "HEAD", env=env).stdout.split())
        count2 = len(git(filtered2, "rev-list", "HEAD", env=env).stdout.split())
        check("after the removal: the filtered history is the earlier one plus the removal",
              count2 == count1 + 1, f"{count2} commits, {count1} before the removal")
        subjects1 = git(filtered, "log", "--format=%s", "HEAD", env=env).stdout.splitlines()
        subjects2 = git(filtered2, "log", "--format=%s", "HEAD", env=env).stdout.splitlines()
        missing = [s for s in subjects1 if s not in subjects2]
        check("after the removal: every commit of the first import is in the second", not missing, str(missing))
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print("FAIL" if FAILED else "ok   all step-C callback cases")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
