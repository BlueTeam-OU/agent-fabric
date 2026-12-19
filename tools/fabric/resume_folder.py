"""tools/fabric/resume_folder.py — the folder a resume starts in, decided once for the launcher and for fabric-resume.

The launcher (launcher/session.py launch_folder) and `fabric-resume` (resume.py plan) both choose from the folders a session's
transcript names, and must not disagree (ADR-009 §5 rule 4, A 2026-12-15, j1420), so the rule is this module's and neither
reimplements it. It is standard library only. The launcher loads it by path, as the code it runs (a fixture fabric on sys.path cannot answer for it);
fabric-resume imports it from its own directory.

A folder counts when it is under ~/projects or inside a git working copy (a .git file or directory at it or an ancestor), and
under no scratch root. Claude Code has never been asked to trust a session's scratchpad: a resume started there stopped at the
folder-trust prompt (language-culture-en, 2026-12-10), and the deaf alarm restarted it into the same prompt twice.
"""
from __future__ import annotations

import json
import os
from typing import Callable

# The tail of a long transcript is its newest part: its first lines are its oldest.
TAIL_BYTES = 1 << 20
GONE = "is gone or not this account's"
OUTSIDE = "is neither under ~/projects nor in a git working copy"


def cwds_in(path: str) -> list[str]:
    """The absolute "cwd"s of a transcript file's tail, newest first and without repeats. OSError: the caller skips the file."""
    with open(path, "rb") as fh:
        size = fh.seek(0, os.SEEK_END)
        fh.seek(max(0, size - TAIL_BYTES))
        lines = fh.read().splitlines()
    found: list[str] = []
    for line in reversed(lines):
        try:
            cwd = json.loads(line).get("cwd")
        except (ValueError, AttributeError, RecursionError):
            continue    # a torn first line of the tail, a record that is not an object, or nested past the parser
        if isinstance(cwd, str) and os.path.isabs(cwd) and cwd not in found:
            found.append(cwd)
    return found


def within(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def scratch_roots(home: str) -> list[str]:
    """The folders a session's scratch lives in, resolved: the launcher's TMPDIR (~/agent-fabric-tmp), $TMPDIR,
    $CLAUDE_CODE_TMPDIR and the harness's claude-<uid> caches under the last two (tools/fabric/branches.py claude_tmp_roots
    names the same; a test compares them). A relative value is no root (it would resolve against the launcher's cwd), and one
    that is $HOME or holds ~/projects is dropped: a TMPDIR of $HOME would otherwise put every folder of the account under
    scratch, and rejecting everything is no rule."""
    projects = os.path.realpath(os.path.join(home, "projects"))
    uid_dir = f"claude-{os.geteuid()}"
    claude_code, tmpdir = os.environ.get("CLAUDE_CODE_TMPDIR"), os.environ.get("TMPDIR")
    candidates = [os.path.join(home, "agent-fabric-tmp"), claude_code, tmpdir,
                  os.path.join(claude_code, uid_dir) if claude_code else None, os.path.join(tmpdir or "/tmp", uid_dir)]
    roots: list[str] = []
    for candidate in candidates:
        if not candidate or not os.path.isabs(candidate):
            continue
        root = os.path.realpath(candidate)
        if root in (os.path.realpath(home), os.sep) or within(projects, root):
            continue
        if root not in roots:
            roots.append(root)
    return roots


def folder_counts(path: str, home: str) -> tuple[bool, str]:
    """(counts, scratch): `scratch` names the scratch root a folder was refused under, "" when it counts or was refused
    for another reason."""
    real = os.path.realpath(path)
    for root in scratch_roots(home):
        if within(real, root):
            return False, root
    if within(real, os.path.realpath(os.path.join(home, "projects"))):
        return True, ""
    probe = real
    while True:
        if os.path.lexists(os.path.join(probe, ".git")):
            return True, ""
        parent = os.path.dirname(probe)
        if parent == probe:
            return False, ""
        probe = parent


def pick(names: list[str], home: str, own_dir: Callable[[str], bool]) -> tuple[str | None, list[str], bool]:
    """(folder, passed, by_rule): the newest of `names` (newest first) that counts and `own_dir` accepts, else None; `passed`
    says each folder passed over, newest first, for the line that tells a person where the session went; `by_rule` is whether
    any was passed over for the rule (scratch, or outside ~/projects and no git copy) rather than for being gone. A gone or
    not-ours folder is said wherever it stands: the line is how a person learns where the session went, and a gone folder
    behind the newest, skipped unsaid, left a resume in an older folder unexplained."""
    passed: list[str] = []
    by_rule = False
    for name in names:
        counts, scratch = folder_counts(name, home)
        if counts and own_dir(name):
            return name, passed, by_rule
        if scratch:
            passed.append(f"the scratch folder {name} skipped")
            by_rule = True
        elif not counts and os.path.isdir(name):
            passed.append(f"{name}, {OUTSIDE}")
            by_rule = True
        else:
            passed.append(f"{name}, {GONE}")
    return None, passed, by_rule
