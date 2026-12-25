#!/usr/bin/env python3
"""tools/fabric/guards/contributors.py — the contributor carve-out
(agent-fabric ADR-018 §5 rule 8): a role policies/authority.json names under
`contributors` may commit, in agent-fabric itself, the paths its entry lists
and nothing its entry excludes, on a contributor branch of its own; the
coordinator folds that branch into its own pull request, unrebased, and
merges it — unless the entry carries `"merges": true`, when the role
may also open, review and merge its own pull request from a branch
`<host>/<login>/<type>/<what>` (the owner, 2026-10-07).

THE SUPPLY TIER (the owner, 2026-11-07). An entry's `supplies` lists paths
the role commits only as supply to the coordinator: on a branch
`<host>/<login>/for/<holder>/<what>` whose caller is a login
`role_definitions.holders` names, folded into a pull request in which a
commit declares the owner role. They are admitted whatever `paths` and
`excluding` say — supplies are their own tier, so an entry keeps a supply
path excluded from `paths` and names it again here — and `merges` never
reaches them. The tier is what no guard, lint or runner loads or runs;
lint holds each rule to it (lint.py CONTRIBUTOR_SUPPLY).

One decision, three callers. The pre-commit and commit-msg hooks ask it
through `hook` with the staged paths and the live binding; the CI tripwire
(agent_fabric_dir_authority.py) imports `admitted` and asks it per commit
with the declared trailer. Which file CI reads is fabric_authority's
answer, the one place both CI guards ask (move-plan §2 precondition 6). The hooks read authority.json as HEAD has it —
never the working tree or the index, where an uncommitted edit would widen
the entry for the commit it rides with — and CI reads the base's, so a
branch that edits the file is judged by what main says.

  contributors.py hook <fabric-root> <held-role>
    exit 0  every staged path is the held role's, on its own branch (its
            for/ branch, or its own <type>/ branch when it merges; a supply
            path only on for/<holder>/)
    exit 1  the held role is a contributor and this commit is outside its
            entry, or not on its branch; the reason is on stderr
    exit 3  the held role is no contributor (silent: the caller refuses as
            it always did)

WHY THE COMMIT'S BRANCH AT THE KEYBOARD. `<host>/<login>/for/<caller>/<what>`
is the supplier branch the team's rules name. CI cannot hold a commit to the
branch it was made on — once folded, the commit is on the coordinator's
branch — so that shape is checked where the branch is readable, as the
locale carve-out holds the login to its suffix there. What CI does read is
the pull request's head branch (pull_request_problem): a for/ branch opens
no pull request, a contributor-only pull request needs `merges`, and a
supply commit needs an owner-role commit beside it.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import pwd
import subprocess
import sys
from collections.abc import Mapping
from typing import NamedTuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
import roots  # noqa: E402

BRANCH_SEGMENT = "for"


def authority_git_path(top: str, environ: Mapping[str, str] | None = None) -> str:
    """policies/authority.json as `git show <rev>:<path>` in the repository
    at `top` (its toplevel) spells it: the operator's prefix when the
    operator is exported inside that repository (docs/split/move-plan.md
    §2 precondition 5). A symlink shim cannot serve a git-object read.
    An operator outside `top` keeps no tree in this repository, so the
    path is the checkout's own operator tree: the old top-level path is a
    symlink blob since the move, whose content is the link text. When the
    fabric's authority lives in another repository (after step D), the
    guards read it through fabric_authority, never through this path."""
    try:
        return roots.git_path("policies", "authority.json", base=top, environ=environ)
    except ValueError:
        return roots.git_path("policies", "authority.json", base=top, environ={})


PRE_MOVE_AUTHORITY = "policies/authority.json"


def authority_git_path_at(top: str, rev: str, environ: Mapping[str, str] | None = None) -> str:
    """authority_git_path as `rev` stores it. A guard reads the BASE's file,
    and the base can predate the operator tree: main until ADR-045 step B
    lands on it, so the branch that makes the move would otherwise be judged
    by an authority.json "missing" from main and refuse every contributor
    commit it folds (#692). Only a rev with no operator tree at all is read
    at the old place, and only when the file is there; a rev that has the
    tree is read there alone, so a base that moved and then lost the file
    still refuses, never falls back."""
    rel = authority_git_path(top, environ)
    tree = _operator_tree(rel)
    if not tree:
        return rel
    # A rev with neither is named by the operator's path, which is where it is missing now.
    return PRE_MOVE_AUTHORITY if not _has(top, rev, tree) and _has(top, rev, PRE_MOVE_AUTHORITY) else rel


def _operator_tree(rel: str) -> str:
    """The operator's tree in the repository, from the path authority.json has in it; "" when the operator is the
    repository's toplevel (a fixture laid out as the old layout)."""
    return rel[: -len(PRE_MOVE_AUTHORITY)].rstrip("/") if rel.endswith(PRE_MOVE_AUTHORITY) else ""


def _has(top: str, rev: str, path: str) -> bool:
    try:
        return subprocess.run(["git", "-C", top, "cat-file", "-e", f"{rev}:{path}"],
                              capture_output=True, text=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError) as e:
        raise AuthorityUnreadable(f"cannot ask git whether {rev} has {path} ({e})") from None


# The engine's own code at a fixed path: what agent-fabric keeps after move-plan step D, when it holds no operator
# tree, and what no managed project carries. roots.py rather than a guard's own file: it is the module that knows
# the split between engine and operator, so the engine cannot lose it without that split being rewritten.
ENGINE_MARKER = "tools/fabric/roots.py"
ENV_OPERATOR_GIT = "AGENT_FABRIC_OPERATOR_GIT"
ENV_OPERATOR_REF = "AGENT_FABRIC_OPERATOR_REF"
OPERATOR_REF = "origin/main"
# Step C renames operator/ to the operator repository's root, so its file sits at the pre-move spelling.
OPERATOR_REPO_AUTHORITY = PRE_MOVE_AUTHORITY
# The variables a git hook or a suite exports that would point a git call at another repository than the one named.
_REPO_POINTING = ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")


class AuthorityUnreadable(RuntimeError):
    """The fabric's authority could not be read where the base's layout says it is. A guard turns this into its
    refusal: judging without it would narrow the check, never widen it."""


class OperatorUnreadable(AuthorityUnreadable):
    """The base keeps no operator tree and the operator repository could not be read: the one refusal a run whose
    authority gate is elsewhere may set aside (tests/run.py, AGENT_FABRIC_AUTHORITY_GATED_ELSEWHERE)."""


def carries_engine(top: str, base: str) -> bool:
    """Whether the BASE commits the engine (ENGINE_MARKER). The base alone: which repository is agent-fabric
    itself is the base's to say, so a branch that deletes the marker does not narrow the check, and a managed
    project's branch that adds it does not move the project's scope or read (ADR-045 rule 7). Committed, not the
    working tree: a scratch repository that copies the guards in untracked (test_check_charter_authority_cli's
    sandbox) is not the engine, and what the guards judge is commits. A git that cannot answer reads as the
    engine, the stricter scope."""
    try:
        return _has(top, base, ENGINE_MARKER)
    except AuthorityUnreadable:
        return True


# A NamedTuple, not a dataclass: lint and the hooks load this module by path, unregistered in sys.modules,
# where @dataclass fails to read its own module.
class FabricAuthority(NamedTuple):
    text: str | None   # None: the base's own tree was named and holds no readable file
    source: str        # what was read, for a refusal: "<path> at <rev>"


def fabric_authority(top: str, base: str, environ: Mapping[str, str] | None = None) -> FabricAuthority:
    """policies/authority.json as the BASE has it, for the guards that judge a branch by what main says
    (agent_fabric_dir_authority, charter_authority). Where it is read is chosen by the base's layout, never the
    branch's, so a branch that adds or deletes an operator tree cannot move the read:

      the base has the operator's tree in the repository (operator/, or the pre-move path), or the repository
      is no engine: read there, as `<base>:<path>`. A file missing there is text None, and the caller does
      what it always did (a default role, no contributors, a charter refusal).

      the engine, and the base keeps no operator tree (after docs/split/move-plan.md step D): the operator
      repository's committed file, `git -C <repo> show <ref>:policies/authority.json`, with <repo>
      AGENT_FABRIC_OPERATOR_GIT (CI's deploy-key checkout) else the account's clone, roots.operator_clone,
      and <ref> AGENT_FABRIC_OPERATOR_REF else origin/main. A read that fails raises AuthorityUnreadable:
      with nothing to read, the check would otherwise narrow without a word (move-plan §2 precondition 6).

    `environ` is the guard's environment, which names both variables."""
    rel = authority_git_path_at(top, base, environ)
    tree = _operator_tree(rel)
    if _has(top, base, rel) or (tree and _has(top, base, tree)) or not carries_engine(top, base):
        try:
            r = subprocess.run(["git", "-C", top, "show", f"{base}:{rel}"], capture_output=True, text=True,
                               timeout=60, errors="surrogateescape")
        except (OSError, subprocess.SubprocessError) as e:
            raise AuthorityUnreadable(f"cannot read {rel} at {base} ({e})") from None
        return FabricAuthority(r.stdout if r.returncode == 0 else None, f"{rel} at {base}")
    return _operator_authority(base, environ)


def _operator_authority(base: str, environ: Mapping[str, str] | None) -> FabricAuthority:
    env = os.environ if environ is None else environ
    ref = env.get(ENV_OPERATOR_REF) or OPERATOR_REF
    source = f"{OPERATOR_REPO_AUTHORITY} at {ref}"
    repo = env.get(ENV_OPERATOR_GIT)
    try:
        # Unexported, the login's own home from the password database, never $HOME. The documented variables
        # above choose the operator; the session's $HOME does not.
        repo = os.path.abspath(repo or roots.operator_clone(pwd.getpwuid(os.getuid()).pw_dir))
    except KeyError:
        raise OperatorUnreadable(f"cannot read {source}: this login has no home directory to find the "
                                  f"operator's clone in, and {ENV_OPERATOR_GIT} is not set") from None
    git_env = {k: v for k, v in os.environ.items() if k not in _REPO_POINTING}
    # A directory that is no repository would otherwise be answered by whatever checkout encloses it.
    git_env["GIT_CEILING_DIRECTORIES"] = os.path.dirname(repo)
    git_env["GIT_TERMINAL_PROMPT"] = "0"
    why = ""
    try:
        r = subprocess.run(["git", "-C", repo, "show", f"{ref}:{OPERATOR_REPO_AUTHORITY}"], capture_output=True,
                           text=True, timeout=60, env=git_env, errors="surrogateescape")
        if r.returncode == 0:
            return FabricAuthority(r.stdout, f"{source} in {repo}")
        lines = [l for l in r.stderr.strip().splitlines() if l.strip()]
        why = (lines or [f"git exit {r.returncode}"])[-1]
    except (OSError, subprocess.SubprocessError) as e:
        why = str(e)
    raise OperatorUnreadable(
        f"cannot read {source} in the operator repository {repo} ({why}): {base} keeps no operator tree, so the "
        f"fabric's authority is the operator's (set {ENV_OPERATOR_GIT}, or clone it there), and this check refuses "
        "rather than narrow to what it can read")


def contributors_of(text: str) -> dict[str, dict]:
    """role -> entry, from an authority.json's text. An entry is kept only
    when its shape is whole (a role, a non-empty list of path strings, a list
    of exclusion strings, a list of supply strings): a half-written entry
    admits nothing rather than everything."""
    try:
        entries = json.loads(text).get("contributors") or []
    except (ValueError, AttributeError):
        return {}
    out: dict[str, dict] = {}
    if not isinstance(entries, list):
        return out
    for e in entries:
        if not isinstance(e, dict):
            continue
        role, paths, excl = e.get("role"), e.get("paths"), e.get("excluding", [])
        merges, supplies = e.get("merges", False), e.get("supplies", [])
        if not (isinstance(role, str) and role and isinstance(paths, list) and paths
                and all(isinstance(p, str) and p for p in paths)
                and isinstance(excl, list) and all(isinstance(p, str) and p for p in excl)
                and isinstance(supplies, list) and all(isinstance(p, str) and p for p in supplies)
                and isinstance(merges, bool)):
            continue
        out[role] = {"paths": paths, "excluding": excl, "supplies": supplies, "merges": merges}
    return out


def _covers(rule: str, path: str) -> bool:
    # A rule ending in "/" is a directory and everything under it; any other
    # rule is one file. No globs: a pattern is where a widening hides.
    return path.startswith(rule) if rule.endswith("/") else path == rule


# THE IMPORT SHADOW (review of #941, §2 item 1). Within one directory Python's FileFinder takes a regular package
# `<name>/__init__.*` first, then an extension module, then `<name>.py` (extensions are listed before source in
# importlib's loaders), so a path no file rule names can stand in for one that is fenced: tools/fabric/cli/checks/
# __init__.py is what `checks` imports, not the fenced checks.py beside it. Bytecode is the other way in: the source
# loader reads `__pycache__/<stem>.cpython-<tag>.pyc` in place of `<stem>.py`, and an unchecked-hash one (PEP 552) is
# never compared with the source, so a committed cache file runs instead of the fenced module beside it.


def bytecode(path: str) -> bool:
    """Whether `path` is bytecode Python 3 would load, anywhere in the tree: a `.pyc`, as a cache file in
    `__pycache__/` or sourceless beside no source. It is outside every entry, supplies included (see outside()).
    Nothing else: Python 3 never loads a `.pyo`, nor a file in `__pycache__/` that is no `.pyc`."""
    return path.endswith(".pyc")

def _extension_shaped(suffix: str) -> bool:
    """Whether `suffix`, what follows a module's stem, names an extension module. Every `.<tag>.so`, not only this
    interpreter's EXTENSION_SUFFIXES: CI judges with main's python3, while the hooks and lint import on each host's
    pinned one, and a tag the judge lacks still loads where it matches. Nothing else ends a sibling in `.so` (a
    stem's `.json` or `.sh` sibling is no module and stays the entry's: roots_bypass.json, run.sh)."""
    return suffix in importlib.machinery.EXTENSION_SUFFIXES or (suffix.startswith(".") and suffix.endswith(".so"))


def shadows(rule: str, path: str) -> bool:
    """Whether `path` is imported in place of the module file `rule` names (`D/<stem>.py`): anything under
    `D/<stem>/`, which is the package once it holds an `__init__` (the path is all a guard judges, and the
    `__init__` can come in a later commit), or `D/<stem>` with an extension suffix. A directory rule, or a file rule
    that is no `.py`, shadows nothing: the exclusion covers it as it always did."""
    if rule.endswith("/") or not rule.endswith(".py"):
        return False
    stem = rule[: -len(".py")]
    if path.startswith(stem + "/"):
        return True
    rest = path[len(stem):] if path.startswith(stem + ".") else ""
    return "/" not in rest and _extension_shaped(rest)


# The directories fenced code puts ahead of the standard library on sys.path: its `sys.path.insert`s and the script
# directory Python puts first when it runs a fenced script (grep `sys.path.insert|sys.path[` over what lint.py
# CONTRIBUTOR_NEVER covers, j1651). "" is the checkout's top, where .github/workflows/pr-counts.yml runs `python3 -`
# (sys.path[0] is the working directory); tools/fabric/github/ is the same step's insert; runtime/claude-code/managed/
# holds the scripts the managed settings run; tools/ and bin/ are kept although no fenced script imports from them
# today, a directory a fenced runner may yet put first. A package member (control/secrets.py, jobsparts/queue.py) is
# at none of them and never shadows a top-level module.
IMPORT_ROOTS = ("", "bin/", "runtime/", "runtime/claude-code/", "runtime/claude-code/hooks/",
                "runtime/claude-code/managed/", "tests/", "tools/", "tools/fabric/", "tools/fabric/github/",
                "tools/fabric/guards/")


def _module_suffix(suffix: str) -> bool:
    return suffix in importlib.machinery.all_suffixes() or _extension_shaped(suffix)


# The standard library's names, as a module beside this guard rather than only the judging interpreter's
# sys.stdlib_module_names: the judge (CI's runner /usr/bin/python3, a host's hook) and the importer (each host's
# Python, 3.12 to 3.15 across CI's legs) differ, and a name only the importer has (annotationlib in 3.14, _compression
# until 3.13) would pass the judge and then be imported in the library's place. The union of every measured
# interpreter's names (its docstring says which); the running interpreter's names are added, and the suite fails naming
# any of them missing there, so a new Python is listed before it judges. A generated module of its own, not a constant here: it
# is regenerated whole; a .py, not a data file, so it travels wherever this guard's modules are copied (a scratch
# fabric copies only .py, githook_fixtures.copy_fabric_modules); in guards/, which every contributor entry excludes and
# CI's `git archive origin/main tools/fabric` carries. Loaded by path, as lint loads this guard, so no sys.path entry
# decides which file it is. Missing or malformed, it raises: an unreadable list never narrows the fence to the
# judge's own names.
STDLIB_NAMES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stdlib_names.py")
_stdlib_names: frozenset[str] | None = None


class StdlibNamesUnreadable(RuntimeError):
    pass


def stdlib_names() -> frozenset[str]:
    """The committed standard-library names with the running interpreter's; raises StdlibNamesUnreadable."""
    global _stdlib_names
    if _stdlib_names is None:
        try:
            spec = importlib.util.spec_from_file_location("fabric_stdlib_names", STDLIB_NAMES)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            names = module.NAMES
        except Exception as exc:  # any failure to read it is a refusal, never the judge's names alone
            raise StdlibNamesUnreadable(f"{STDLIB_NAMES}: {exc}") from exc
        if not isinstance(names, tuple) or not names or not all(isinstance(n, str) and n for n in names):
            raise StdlibNamesUnreadable(f"{STDLIB_NAMES}: NAMES is no tuple of module names")
        _stdlib_names = frozenset(names) | sys.stdlib_module_names
    return _stdlib_names


def stdlib_shadow(path: str) -> bool:
    """Whether `path` is a top-level module named as a standard-library one at an IMPORT_ROOTS directory, which the
    guards, lint and the hooks would import in place of the library's: `R<name>.py`, `.pyc` (sourceless, a module of
    its own with no `.py` beside it) or an extension, or `R<name>/__init__.*`. A directory without an `__init__` is
    a namespace portion, which loses to the library, so other files under it are not judged here: that keeps an
    operator/ tree (the stdlib's `operator`, ADR-045) at the checkout's top what it was."""
    known = stdlib_names()
    for root in IMPORT_ROOTS:
        if not path.startswith(root):
            continue
        head, sep, tail = path[len(root):].partition("/")
        if sep:
            if head in known and "/" not in tail and tail.startswith("__init__.") \
                    and _module_suffix(tail[len("__init__"):]):
                return True
            continue
        name, dot, _ = head.partition(".")
        if dot and name in known and _module_suffix(head[len(name):]):
            return True
    return False


def shadow_reason(excluding: list[str], path: str) -> str:
    """Why `path` is refused as an import shadow, for a refusal's text; "" when it is none. `excluding` is the
    entry's, whose `.py` rules a package or extension module stands in for."""
    if bytecode(path):
        return "bytecode, which the source loader takes in place of its source"
    if stdlib_shadow(path):
        return "named for a standard library module at an import root"
    for r in excluding:
        if shadows(r, path):
            return f"imported in place of {r}"
    return ""


def shown_with_reasons(excluding: list[str], paths: list[str]) -> str:
    """`paths` for a refusal, each import shadow followed by its reason in parentheses."""
    return " ".join(f"{p} ({why})" if (why := shadow_reason(excluding, p)) else p for p in paths)


def outside(entry: dict, paths: list[str]) -> list[str]:
    """The paths this entry does not admit; every path when there are none
    to judge (an amend or an empty commit is not a contribution). Bytecode
    and a stdlib shadow are outside every entry, its supplies included; a
    shadow of an excluded module is excluded with it, as the module itself
    would be."""
    if not paths:
        return ["(no path staged: an amend or an empty commit)"]
    return [p for p in paths if bytecode(p) or stdlib_shadow(p) or (not supplied(entry, [p])
            and (not any(_covers(r, p) for r in entry["paths"])
                 or any(_covers(r, p) or shadows(r, p) for r in entry["excluding"])))]


def supplied(entry: dict, paths: list[str]) -> list[str]:
    """The paths this entry admits only as supply to the coordinator."""
    return [p for p in paths if any(_covers(r, p) for r in entry.get("supplies", []))]


def supplies_in(authority_text: str, role: str, paths: list[str]) -> list[str]:
    entry = contributors_of(authority_text).get(role)
    return supplied(entry, paths) if entry else []


def holders_of(authority_text: str) -> list[str]:
    """The logins authority.json names as holding the owner role: the only
    callers a supply branch may name. All or nothing, like
    charter_authority.holders_of, and stricter: an empty login spoils the
    list here too, where that one keeps it (review of #501, F4 and F5). Never
    align this one to it by relaxing: a supply branch's caller is matched
    against this list. Not imported from there, since this module is loaded
    alone by path, by lint and the hooks."""
    try:
        holders = (json.loads(authority_text).get("role_definitions") or {}).get("holders") or []
    except (ValueError, AttributeError):
        return []
    whole = isinstance(holders, list) and all(isinstance(h, str) and h for h in holders)
    return holders if whole else []


def admitted(authority_text: str, role: str, paths: list[str]) -> bool:
    entry = contributors_of(authority_text).get(role)
    return bool(entry) and not outside(entry, paths)


def branch_problem(branch: str, login: str, merges: bool = False) -> str | None:
    parts = branch.split("/")
    if len(parts) >= 5 and parts[1] == login and parts[2] == BRANCH_SEGMENT and all(parts):
        return None
    # A role that merges its own work also commits on its own PR branch,
    # four segments like every other agent's.
    if merges and len(parts) >= 4 and parts[1] == login and parts[2] != BRANCH_SEGMENT and all(parts):
        return None
    own = f" or <host>/{login}/<type>/<what>" if merges else ""
    return (f"branch '{branch or '(detached)'}' is not a contributor branch of {login}: "
            f"<host>/{login}/{BRANCH_SEGMENT}/<caller>/<what>{own}")


def supply_branch_problem(branch: str, holders: list[str]) -> str | None:
    """A supply path is committed only for the coordinator to fold: its
    branch's caller segment is a holder of the owner role. Called beside
    branch_problem, which holds the login and the shape."""
    parts = branch.split("/")
    if len(parts) >= 5 and parts[2] == BRANCH_SEGMENT and parts[3] in holders:
        return None
    return (f"branch '{branch or '(detached)'}' is no supply branch: a supply path (the entry's `supplies`) is "
            f"committed only on <host>/<login>/{BRANCH_SEGMENT}/<holder>/<what>, a holder being one of "
            f"{', '.join(holders) or '(none named in policies/authority.json)'}")


def merges_own(authority_text: str, role: str) -> bool:
    entry = contributors_of(authority_text).get(role)
    return bool(entry) and entry["merges"]


def pull_request_problem(authority_text: str, head_ref: str, declared: list[str], owner_role: str,
                         supply: bool = False) -> str | None:
    """CI's half of the pull-request rule. A supply branch
    `<host>/<login>/for/<caller>/<what>` is folded, never opened as a pull
    request. A pull request in which no commit declares the owner role is
    a contributor's own: it passes when a role in it merges its own work
    (the folder), and otherwise each contributor role in it must. Which login holds which role is runtime state, never committed,
    so the commits' declared roles are what is judged: a tripwire, like the
    trailer it reads. `supply`: a commit in it was admitted only through an
    entry's `supplies`, which the owner role alone folds — a role that
    merges its own work folds no supply path."""
    parts = head_ref.split("/")
    if len(parts) >= 5 and parts[2] == BRANCH_SEGMENT:
        return (f"'{head_ref}' is a supply branch: its caller folds it into its own pull request "
                "(ADR-018 §5 rule 8); it opens none")
    if supply and owner_role not in declared:
        return (f"a commit in it is supply (an entry's `supplies`), and no commit declares {owner_role}: "
                f"supply reaches main only folded by {owner_role} into its own pull request (ADR-018 §5 rule 8)")
    if not declared or owner_role in declared:
        return None
    entries = contributors_of(authority_text)
    # A role that merges its own work may fold another contributor's supply
    # into its pull request, as the owner role does: the folder is the one
    # that merges (a project's configs folded into python-dev's #116 were
    # refused when only the owner could fold). Each commit is still held to
    # its own entry by the path check.
    if any(r in entries and entries[r]["merges"] for r in declared):
        return None
    others = sorted({r for r in declared if r in entries and not entries[r]["merges"]})
    if others:
        return (f"no commit declares {owner_role} or a role that merges its own work, and {', '.join(others)} "
                "does not merge its own work (policies/authority.json `merges`): deliver a supply branch for "
                "a caller that merges to fold")
    return None


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, timeout=60)


def _merge_heads() -> list[str]:
    path = _git("rev-parse", "--git-path", "MERGE_HEAD").stdout.strip()
    try:
        with open(path, encoding="utf-8") as f:
            return [line.split()[0] for line in f if line.strip()]
    except OSError:
        return []


def _changed_against(rev: str | None) -> set[str]:
    r = _git("diff", "--cached", "--name-only", "--no-renames", *([rev] if rev else []))
    if r.returncode != 0:
        raise RuntimeError(f"git diff --cached failed: {r.stderr.strip()}")
    return {p for p in r.stdout.splitlines() if p}


def staged_paths() -> list[str]:
    """What this commit adds of its own. --no-renames, so a move out of a
    path the entry excludes shows its source as a deletion. In a merge, what
    the result changes over EVERY parent: a path equal to one parent's came
    from that parent whole, and that commit was judged when it was made.
    Judged over the merged-in side alone, a contributor branch that had
    folded main and then merged an older branch of its own carried main's
    changes as the contributor's, and was refused (python-dev-01, seq 10894)."""
    merges = _merge_heads()
    if not merges:
        return sorted(_changed_against(None))
    own = _changed_against("HEAD")
    for rev in merges:
        own &= _changed_against(rev)
    return sorted(own)


def committed_authority() -> str:
    """policies/authority.json as HEAD has it, "" when HEAD has none. Never
    the working tree or the index: an unstaged edit widening the entry would
    admit the very commit it rides along with (review of #75). HEAD's copy
    can still differ from main's — a fold-only merge of a wider ref is not
    judged here — so this is the keyboard's fence; CI reads the base's.

    Read through fabric_authority with HEAD as the base, so the keyboard and
    CI find the file in the same place: HEAD's operator tree while the engine
    has one, the operator repository's main once it does not (move-plan step
    D). There, a git show of HEAD would answer "" and every contributor commit
    would be refused as "not a contributor" without a word; an operator that
    cannot be read raises OperatorUnreadable instead, which main() says."""
    top = _git("rev-parse", "--show-toplevel").stdout.strip()
    if not top:
        return ""
    return fabric_authority(top, "HEAD").text or ""


def hook(fabric_root: str, held: str) -> int:
    # fabric_root is where the hooks live; the entry is the repository's own
    # committed one, which in agent-fabric itself is the same file.
    del fabric_root
    entry = contributors_of(committed_authority()).get(held)
    if not held or entry is None:
        return 3
    login = subprocess.run(["id", "-un"], capture_output=True, text=True, timeout=10).stdout.strip()
    branch = _git("symbolic-ref", "--short", "-q", "HEAD").stdout.strip()
    problems = []
    b = branch_problem(branch, login, entry["merges"])
    if b:
        problems.append(b)
    staged = staged_paths()
    if supplied(entry, staged) and not b:
        b = supply_branch_problem(branch, holders_of(committed_authority()))
        if b:
            problems.append(b)
    # A merge that adds nothing of its own (a clean fold) brings only
    # commits already judged; an empty list is otherwise an amend.
    bad = [] if not staged and _merge_heads() else outside(entry, staged)
    if bad:
        shown = shown_with_reasons(entry["excluding"], bad[:8]) + (f" … ({len(bad)} paths)" if len(bad) > 8 else "")
        problems.append(f"outside what {held} commits here: {shown}")
    if not problems:
        return 0
    print(f"{held} contributes to agent-fabric only on its own branch, "
          "within its entry in policies/authority.json:", file=sys.stderr)
    for p in problems:
        print(f"  {p}", file=sys.stderr)
    print("  Anything else is proposed to fabric-coordinator (policies/AUTHORITY.md).", file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[0] != "hook":
        print("usage: contributors.py hook <fabric-root> <held-role>", file=sys.stderr)
        return 2
    try:
        return hook(argv[1], argv[2])
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        # A hook that cannot read what is staged refuses: exit 1, said.
        print(f"contributors: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
