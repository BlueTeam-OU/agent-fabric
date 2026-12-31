"""tests/engine_copy.py — a fixture engine is a copy of the code, run from that copy.

agent-fabric ADR-045 §5 rule 1 (A 2026-12-31): roots.engine_root() is the checkout the code runs from and never
AGENT_FABRIC_ROOT, so a test that wants another engine tree cannot point the variable at a scratch directory any more;
it runs the code of a copy of this checkout, in whose tree `engine_root()` then answers.

    from engine_copy import engine_copy
    fab = engine_copy(os.path.join(tmp, "fabric"))                    # the whole tree, tracked and untracked
    fab = engine_copy(os.path.join(tmp, "fabric"), only=("tools/", "bin/", "runtime/", "routing/"))
    fab = engine_copy(os.path.join(tmp, "fabric"), git=True)           # and a repository of one commit on `main`
    subprocess.run([os.path.join(fab, "bin", "fabric-x")], ...)        # the copy's own command, not this tree's

Files are COPIED, never linked: a test writes into its engine (routing/profiles.json, a local override) and a hard link
would write through to the tree the suite runs from. An in-process test imports this tree's modules, whose
`engine_root()` is this tree: it passes the helper's explicit engine (`engine=`, `root=`) or patches the module
constant instead of copying anything.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Iterable

from git_env import git_env

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def engine_copy(dest: str, only: Iterable[str] | None = None, git: bool = False) -> str:
    """`dest` filled with this checkout as it stands — tracked and untracked files, not what .gitignore keeps out
    (so uncommitted work is what the copy runs, as a suite run before the commit expects). `only` names the directories or
    files to copy ("tools/fabric/", "bin/fabric-x"): git lists just those, so a small copy costs a fraction of the whole tree's. `git` makes `dest` a repository with one commit on
    `main`, for a reader that asks git about the engine. Returns `dest`."""
    prefixes = tuple(only) if only is not None else None
    listed = subprocess.run(["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard", "-z", "--", *(prefixes or ())],
                            capture_output=True, check=True, timeout=60, env=git_env()).stdout
    os.makedirs(dest, exist_ok=True)
    for rel in filter(None, listed.decode("utf-8", "surrogateescape").split("\0")):
        if prefixes is not None and not rel.startswith(prefixes):
            continue
        src, dst = os.path.join(ROOT, rel), os.path.join(dest, rel)
        if not os.path.lexists(src):
            continue                                    # deleted in the tree, not yet in the index
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.islink(src):
            os.symlink(os.readlink(src), dst)
        else:
            shutil.copy2(src, dst)
    if git:
        for args in (["init", "-q", "-b", "main"], ["add", "-A"],
                     ["-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "fixture"]):
            subprocess.run(["git", "-C", dest, *args], check=True, env=git_env(), timeout=120, stdout=subprocess.DEVNULL)
    return dest
