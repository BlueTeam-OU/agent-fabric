#!/usr/bin/env python3
"""tools/fabric/memory_check.py (bin/fabric-memory-check) — is a curated
slice section still true of its tree? A slice describes a tree as of a date
and loses to the tree (layout.py); this reads each section's anchors and
cited repository paths and says which are gone or have changed since the
section was observed, so the section is corrected where it lives instead of
misleading the next session (ADR-050 rule 2). It judges nothing: it sorts.

    fabric-memory-check [CORPUS] [--tree DIR] [--project ID] [--known-dir NAME]… [--all] [--json]
    fabric-memory-check --flags [--project ID] [--send]     # the drain's flag phase: tools/fabric/memory_flagrun.py

CONTRACT
  CORPUS   a corpus root: the fabric's memory/ (default: the operator's, roots.memory_dir())
           or a working copy's .agent-fabric/memory/, or a project's corpus the
           operator holds (projects/<id>/memory, agent-fabric ADR-075). The tree
           its paths are checked in is the checkout the corpus belongs to: the
           parent of memory/, or of .agent-fabric/, or the project's known working
           copy (layout.corpus_tree); --tree names it for any other root.
  SLICES   every .md file under the corpus, other than README.md, RUBRIC.md and
           INDEX.md, whose front matter has a non-empty `class` other than
           `index`. A SECTION is a `## ` heading and its text, as
           slices.read_existing_slice splits it.
  CITES    a repository path in a section's text, backticked or bare, fenced
           code included: a run of path characters with a `/` whose first
           directory is one the tree has at its top level (or a --known-dir:
           how a directory that no longer exists at all is still recognised
           as a path), with a trailing `/`, `:LINE`, `#Lx` or punctuation
           dropped. Not a citation: a run followed by `*`, `<`, `{`, `$`, `[`
           (a pattern or a placeholder), a URL, an absolute path, `~/…`, a
           word pair like `HELLO/GOODBYE` or `P1/P2` (no such top-level
           directory). `../NAME/rest` is a path into the sibling checkout
           NAME of this tree.
  WHOSE     a slice's paths are relative to the project it came from, not
           always to the tree it is kept in (a domain slice of the fabric's
           memory/ records another project's). Its front matter `origin`
           names each project and working_copy: a path is judged by the corpus's
           own tree and by the checkout `../<working_copy>` of every origin
           project that is not the tree's own (`--project` names it; the
           fabric's memory/ is agent-fabric, a .agent-fabric/memory is its working
           copy). A slice with no origin is judged by the corpus's tree.
  ANCHORS  a section's `*Anchors: `[<project>:]<path>::<symbol or literal>`, …*` line (written by
           the assembler from the memory's `anchors:`, ADR-050 rule 1): the path must
           exist, and when `::` follows, the file must contain that string (a symbol
           name or a literal, matched as plain text). Unlike a cited path, an anchor is
           looked for only in the slice's origin checkouts (the corpus's own tree when
           the slice has none): a same-named file of another project proves nothing. An anchor that
           names a project (`<project>:`, a projects/registry.json id; ADR-050 rule 1) is judged in
           that project's checkout alone, never the slice's origins: the corpus's own tree when it is the
           corpus's project, else the checkout beside the tree that the slice's origin names for it
           (working_copy), else one named for the id. That checkout absent, the anchor is `unchecked`.
           OBSERVED is the date in
           the section's `*Observed YYYY-MM-DD (role)*` tail.
  TWO TREES  when the corpus is the operator's own repository (its parent is the AGENT_FABRIC_OPERATOR tree, which lies
           outside the engine: ADR-045 move-plan step D), a path or anchor is judged in the tree that holds it: an
           operator path (on_move_list) in the operator's tree, every other in the engine's (roots.engine_root()).
           A path that is the engine's is never "gone" for being absent from the operator. Known gap: the operator's
           organisational ADRs (docs/adr/, not yet an item of roots' move list) are judged in the engine until the list names them.
           The other way round, a corpus kept in an engine checkout (its tree holds roots.ENGINE_MARKER and no operator/:
           agent-fabric's own corpus, whose working copy is the engine though the operator holds its files, ADR-075) judges a move-list path or anchor in roots.operator_root(),
           and so does an `agent-fabric:` anchor on a move-list path from any other corpus: the engine keeps no such file,
           and a leftover of one there proves nothing. That tree absent, what it would hold is gone and the finding names
           the missing tree, unless AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE=1: then it is `unchecked` and the run says once
           (`skipped`) that move-list anchors were not judged. An engine keeping its operator/ (before step D), or an
           operator inside the corpus's tree, is one tree, as is every path off the move list: nothing changes there.
  VERDICT  per path: `exists` (in the tree or an origin's checkout), `stale-hard`
           (in none of them, and every origin's checkout was here to look in),
           `unchecked` (absent where it was looked, and an origin's checkout is not
           beside the tree, or a `../NAME/…` sibling is not; unknown, never stale).
           Per anchor, the same within those checkouts, and also `stale-hard` when its file lacks the symbol
           or literal, and `maybe-stale` when its file has a commit after OBSERVED's
           day (git, in the checkout the file is in; the finding names the newest such
           commit). Per section, in this order: stale-hard if any path or anchor is;
           else maybe-stale if any anchor is; else unchecked if any path or anchor is,
           or the section has anchors and no OBSERVED date to judge a change by, or the
           git history is shallow or missing; else fresh if it cites a path or has an
           anchor; else no-anchor. Only stale-hard and maybe-stale are flags (ADR-050
           rule 2). A slice or a directory that cannot be read is `unreadable` with the
           reason, and the rest is still reported; a corpus root that cannot be read is
           a refusal.
  stdout   one line per finding, tab-separated:
             stale-hard  <slice>  <heading>  <path>
             stale-hard  <slice>  <heading>  <path>::<symbol>  <why>
             maybe-stale <slice>  <heading>  <anchor>  <commit> <date> <subject>
             unchecked   <slice>  <heading>  <path or anchor>  <why>
             unreadable  <slice>  <why>
           (--all adds `fresh  <slice>  <heading>  <n> path(s)` and
           `no-anchor  <slice>  <heading>`), then `skipped  <note>` once for
           what was set aside (TWO TREES), then `summary` and the counts.
           <slice> is relative to CORPUS. --json prints one document instead:
           {"corpus", "tree", "sections": [{"slice", "heading", "verdict", "role"?,
           "observed"?, "paths": [{"path", "status", "why"?}], "anchors": [{"anchor",
           "path", "project"?, "status", "why"?, "commit"?, "date"?, "subject"?}], "why"?}],
           "counts": {verdict: n}, "notes"?: [<note>, …]}.
  stderr   `fabric-memory-check: ` and one line on a refusal.
  exit     0 whatever it found: a report, not a gate; 2 usage or an
           unreadable corpus or tree.

WHAT IT DOES NOT DO  no model, no network, nothing written; git is only read (log and
rev-parse, an argument list, a timeout, a minimal environment). It does not
judge a changed file: maybe-stale says the file moved since the section was
written, and the section's holder says whether the section still holds; the
day is the grain (a change on OBSERVED's own day is not seen). It does not see
a path relative to anything but the tree root; a citation whose first
directory is gone and not named by --known-dir is not seen as a path; and
two `## X` sections of one slice count as one, because
slices.read_existing_slice keys a section by its heading; and a path of an
origin whose checkout is not here, with a first directory this tree lacks,
is not recognised as a path at all (a word pair like `a/b` could be anything).
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import anchors as anchor_syntax  # noqa: E402
import layout  # noqa: E402
import roots  # noqa: E402
from assembler import slices  # noqa: E402

# A run of path characters that does not start inside a longer one, a URL
# (after `:`) or an absolute path (after `/`).
CANDIDATE = re.compile(r"(?<![\w./:~@%+-])((?:\./|(?:\.\./)*)\.?[A-Za-z0-9_][A-Za-z0-9_.@+-]*(?:/[A-Za-z0-9_.@+-]+)+/?)")
NOT_A_PATH_NEXT = frozenset("*<>{}$[]|…=")
VERDICTS = ("stale-hard", "maybe-stale", "unchecked", "fresh", "no-anchor", "unreadable")
FLAGS = ("stale-hard", "maybe-stale")
NOT_SLICES = frozenset({"README.md", "RUBRIC.md", "INDEX.md"})
ANCHOR_FILE_MAX = 4 * 1024 * 1024         # a file larger than this is not searched for a symbol: unchecked, not stale
GIT_TIMEOUT_S = 30


class Refused(Exception):
    """One line, exit 2."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):         # argparse prints its own usage block and exits; one line is the contract
        raise Refused(f"usage: fabric-memory-check [CORPUS] [--tree DIR] [--project ID] [--known-dir NAME]... [--all] [--json] ({message})")


def tree_of(corpus: str) -> str | None:
    """The checkout a corpus root belongs to, or None when the layout does not say. A project's corpus the operator holds
    (agent-fabric ADR-075) belongs to the project's checkout, never to the operator's projects/<id>/: None when this run
    knows no such checkout, so its paths are not judged at all rather than all judged gone."""
    if layout.project_of_corpus(corpus):
        return layout.corpus_tree(corpus)
    corpus = os.path.abspath(corpus)
    if os.path.basename(corpus) != "memory":
        return None
    parent = os.path.dirname(corpus)
    if os.path.basename(parent) == ".agent-fabric":
        return os.path.dirname(parent)
    # An engine checkout from before move-plan step D kept the fabric's memory/ in its operator/: its anchors name
    # engine paths, so the checkout is the tree, not operator/. The operator's own repository is its own tree
    # (engine_of names the engine beside it).
    engine = os.path.dirname(parent)
    if os.path.basename(parent) == "operator" and os.path.isfile(os.path.join(engine, roots.ENGINE_MARKER)):
        return engine
    return parent


def on_move_list(path: str) -> bool:
    """Whether a repository-relative path is operator data, on or under an item of docs/split/move-plan.md's move list,
    as roots says: git_path refuses what stays in the engine. `environ={}` and a base of its own make the answer the
    list's, whatever AGENT_FABRIC_OPERATOR names."""
    try:
        roots.git_path(*path.rstrip("/").split("/"), base=os.curdir, environ={})
    except ValueError:
        return False
    return True


def engine_of(corpus: str, tree: str, environ=None, *, engine: str | None = None) -> str | None:
    """The engine's checkout when `corpus` is the memory/ of the operator's own repository `tree`, outside the engine
    (roots.operator_root(): AGENT_FABRIC_OPERATOR, else the login's clone since step D of docs/split/move-plan.md),
    else None: the tree holds the paths it is asked about. An operator inside the engine (operator/) or the engine
    itself is one tree. `engine` names another engine tree (an assemble run's --fabric, a fixture's copy); without it,
    this code's own: the environment no longer picks it (agent-fabric ADR-045 §5 rule 1, A 2026-12-31)."""
    environ = os.environ if environ is None else environ
    engine = os.path.realpath(roots.engine_root() if engine is None else engine)
    operator = os.path.realpath(tree)
    # The operator's own project memory (<operator>/.agent-fabric/memory) records the operator project's paths, in its own tree.
    if os.path.basename(os.path.abspath(corpus)) != "memory" or os.path.realpath(os.path.dirname(os.path.abspath(corpus))) != operator:
        return None
    if os.path.realpath(roots.operator_root(environ)) != operator or os.path.commonpath([operator, engine]) in (operator, engine):
        return None
    return engine


SKIPPED_WHY = (f"the operator's tree is not here and {roots.ENV_CHECKS_ELSEWHERE}=1: a move-list path is judged by the "
               "operator repository's CI")
SKIPPED_NOTE = (f"move-list anchors and paths of the engine's corpora: the operator's tree is not here and "
                f"{roots.ENV_CHECKS_ELSEWHERE}=1, so they are unchecked; the operator repository's CI judges them")


def operator_tree(environ=None) -> tuple[str | None, str | None]:
    """(the operator's tree a move-list path the engine no longer keeps is judged in, why that path is not judged):
    roots.operator_root(), there or not. An absent tree is still the answer, so what it would hold is gone and the
    finding names that tree; only the marker (roots.operator_checks_elsewhere) sets it aside as unchecked. (None, None)
    when the login has no home to name a clone in: the corpus's tree judges, as it did."""
    environ = os.environ if environ is None else environ
    try:
        root = os.path.abspath(roots.operator_root(environ))
    except ValueError:
        return None, None
    return root, (SKIPPED_WHY if roots.operator_checks_elsewhere(environ, root=root) else None)


def engine_operator(tree: str, engine: str | None, operator: str | None) -> str | None:
    """`operator` when the corpus's own `tree` is an engine checkout that keeps no operator: its move-list paths are
    then the operator's (ADR-045 step D), else None. An engine with an operator/ (before step D) still serves them
    through its shims, and an operator inside the tree or equal to it is the one tree; an operator corpus apart from the
    engine (`engine` set) is engine_of's case."""
    if engine or not operator or not os.path.isfile(os.path.join(tree, roots.ENGINE_MARKER)):
        return None
    if os.path.isdir(os.path.join(tree, "operator")):
        return None
    top, real = os.path.realpath(tree), os.path.realpath(operator)
    return None if os.path.commonpath([top, real]) == top else operator


def nested_layout_gone(tree: str, engine: str | None) -> bool:
    """True when a citation of `operator/…` in this corpus names the nested layout ADR-045 step D removed: a corpus kept
    in an engine checkout with no operator/ (engine_operator's own condition, apart from where the operator is), or the
    operator's own corpus apart from an engine (`engine` set) that has none either. A tree that holds operator/ (before
    step D) keeps judging the path in itself."""
    if os.path.isdir(os.path.join(tree, "operator")):
        return False
    if engine:
        return not os.path.isdir(os.path.join(engine, "operator"))
    return os.path.isfile(os.path.join(tree, roots.ENGINE_MARKER))


def operator_left(path: str, operator: str | None) -> str | None:
    """Why `path`, when it starts at operator/, is gone: the engine no longer keeps it, whatever the operator holds.
    The reason says where the file is only when it is there; else what was found instead. None for any other path."""
    head, _, rest = path.partition("/")
    if head != "operator" or not rest:
        return None
    if not operator:
        where = f"; it would be {rest} in the operator repository"
    elif os.path.lexists(os.path.join(operator, rest)):
        where = f"; the file is {os.path.join(operator, rest)}"
    elif not os.path.isdir(operator):
        where = f"; no operator tree at {operator} to say where {rest} went"
    else:
        where = f"; {rest} is not in the operator's tree at {operator} either"
    return f"the path is gone: operator/ left the engine at ADR-045 step D{where}"


def holder_of(path: str, tree: str, engine: str | None, operator: str | None = None) -> str:
    """The tree that holds a repository-relative `path` of a corpus whose own tree is `tree`: the engine's checkout (engine_of)
    for what is not operator data, the operator's (engine_operator) for what is when the tree is an engine, the corpus's
    tree for the rest, and for a path that leaves it (`../`)."""
    if path.startswith("../"):
        return tree
    if engine and not on_move_list(path):
        return engine
    if operator and on_move_list(path):
        return operator
    return tree


def held_in_trees(path: str, where: list[str], tree: str, engine: str | None, project: str | None = None,
                  own_project: str | None = None, operator: str | None = None) -> list[str]:
    """`where` with the corpus's tree read as the tree that holds `path`. An anchor that names a project other than the
    corpus's own (`blueteam-fabric:tools/…`) is that project's claim: its checkout may be the very tree of the corpus, and the
    engine holding the file does not make the claim true, so it is judged where it says and never re-routed here
    (check() sends an `agent-fabric:` one on the move list to the operator, the tree that now holds it)."""
    if project and _current(project) != _current(own_project):
        return list(where)
    return [holder_of(path, tree, engine, operator) if t_ == tree else t_ for t_ in where]


def judged_trees(path: str, where: list[str], missing: list[str], tree: str, engine: str | None, own_project: str | None,
                 project: str | None = None, operator: tuple[str | None, str | None] | None = None) -> tuple[list[str], list[str], bool]:
    """(the trees `path` is looked for in, why one that should have been is not here, whether it was set aside under the
    marker) for a corpus whose own tree is `tree`, given `where` and `missing` as the slice's origins (or named_trees, for
    an anchor naming `project`) give them. `operator` is operator_tree()'s answer, asked of the environment when None.
    check() and memory_hint both ask here, so a hint diffs the file in the tree the verdict read."""
    op_root, op_skip = None, None
    if not path.startswith("../") and on_move_list(path):
        op_root, op_skip = operator_tree() if operator is None else operator
    routed = engine_operator(tree, engine, op_root)
    named_other = bool(project) and _current(project) != _current(own_project)
    if op_root and named_other and _current(project) == layout.FABRIC_PROJECT_ID:
        # `agent-fabric:policies/…` from another project's corpus: the engine checkout beside it keeps no such file
        # since step D (a leftover proves nothing), so the claim is the operator's, wherever the corpus is.
        where, missing = [op_root], []
    elif routed and not named_other:
        where = held_in_trees(path, where, tree, engine, project, own_project, routed)
    else:
        return held_in_trees(path, where, tree, engine, project, own_project), missing, False
    if op_skip:
        return [], [op_skip], True
    return where, missing, False


def own_project_of(corpus: str, given: str | None) -> str | None:
    """The project the corpus's own tree is. The fabric's memory/ is agent-fabric's; a
    working copy's .agent-fabric/memory is that working copy's whatever it is called, and
    None says so: every origin of its slices is the tree. A project's corpus the operator
    holds is that project's working copy's alike."""
    if given:
        return _current(given)
    corpus = os.path.abspath(corpus)
    if layout.project_of_corpus(corpus):
        return None
    return None if os.path.basename(os.path.dirname(corpus)) == ".agent-fabric" else layout.FABRIC_PROJECT_ID


def _current(project):
    # A slice's origin and an anchor keep the id of the day they were written; after a rename (`renamed_from`) the old id
    # is the same project as the tree's own, never a sibling checkout of that name. Anything not a string is passed on as is.
    return layout.current_project(project) if isinstance(project, str) else project


def readable_dir(path: str) -> bool:
    return os.path.isdir(path) and os.access(path, os.R_OK | os.X_OK)


def read_corpus(corpus: str) -> list[dict]:
    """Every slice of the corpus as {path, rel, meta, sections} or, where it could not be
    read, {path, rel, why}: an unreadable directory or file is a row, never silence. A corpus
    root that cannot be read at all is a refusal."""
    try:
        os.listdir(corpus)
    except OSError as e:
        raise Refused(f"cannot read the corpus {corpus}: {e.strerror or e}") from None
    out: list[dict] = []
    stumbles: list[tuple[str, str]] = []
    walk = os.walk(corpus, onerror=lambda e: stumbles.append((e.filename, e.strerror or str(e))))
    for directory, dirs, files in walk:
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(".md") or name in NOT_SLICES:
                continue
            path = os.path.join(directory, name)
            try:
                os.stat(path)                 # a dangling link: read_existing_slice would call it an empty slice
                meta, sections = slices.read_existing_slice(path)
            except (OSError, UnicodeDecodeError) as e:
                out.append({"path": path, "rel": os.path.relpath(path, corpus), "why": f"cannot read it: {getattr(e, 'strerror', None) or e}"})
                continue
            klass = meta.get("class")
            if isinstance(klass, str) and klass and klass != "index":
                out.append({"path": path, "rel": os.path.relpath(path, corpus), "meta": meta, "sections": sections})
    for filename, why in stumbles:
        out.append({"path": filename, "rel": os.path.relpath(filename, corpus), "why": f"cannot read the directory: {why}"})
    return sorted(out, key=lambda s: s["rel"])


def known_dirs(tree: str) -> set[str]:
    """The tree's top directories a citation may start with. Never `.git`: what is
    under it is git's own state of one checkout (a lock, a hook), not a path of the
    repository, and a worktree's `.git` is a file, so it would be judged in a clone
    and passed over in a worktree of the same commit. cited() drops a `.git`
    component anywhere else (a sibling's `../NAME/.git/...`) for the same reason."""
    try:
        return {e for e in os.listdir(tree) if e != ".git" and os.path.isdir(os.path.join(tree, e))}
    except OSError as e:
        raise Refused(f"cannot read the tree {tree}: {e.strerror or e}") from None


def origin_trees(meta: dict, tree: str, own_project: str | None) -> tuple[list[str], list[str]]:
    """(the trees this slice's paths may belong to that are here, why each other is not).
    A slice says where it came from (front matter `origin`: project and working_copy):
    the tree's own project's paths are the tree's, another project's are in the checkout
    beside the tree that working_copy names, if there is one. No origin: the tree."""
    origins = [o for o in (meta.get("origin") or []) if isinstance(o, dict)]
    if not origins:
        return [tree], []
    here: list[str] = []
    missing: list[str] = []
    own_project = _current(own_project)
    for o in origins:
        project, wc = _current(o.get("project")), o.get("working_copy")
        if own_project is None or project is None or project == own_project:
            found = tree
        else:
            found = None
            if isinstance(wc, str) and wc and "/" not in wc and wc not in (".", ".."):
                beside = os.path.normpath(os.path.join(tree, "..", wc))
                found = beside if readable_dir(beside) else None
            if found is None:
                missing.append(f"origin {project}: no checkout {wc!r} beside the tree" if isinstance(wc, str) and wc
                               else f"origin {project}: names no working_copy to look in")
                continue
        if found not in here:
            here.append(found)
    return here, sorted(set(missing))


def named_trees(project: str, meta: dict, tree: str, own_project: str | None,
                checkouts: dict[str, str] | None = None) -> tuple[list[str], list[str]]:
    """(the checkout a named anchor `<project>:…` is judged in if it is here, why not). The corpus's own project
    is the tree; another is the checkout beside the tree named by the slice's origin working_copy for that project,
    else by the project id itself. Absent, the answer is "unknown": the caller reads it as unchecked, never gone.
    An old id (`renamed_from`) on either side is the project it became; a checkout not renamed with it is still looked
    for under the id the anchor names."""
    named, project = project, _current(project)
    if project == _current(own_project):
        return [tree], []
    given = (checkouts or {}).get(named) or next((d for k, d in (checkouts or {}).items() if _current(k) == project), None)
    if given and readable_dir(given):
        return [given], []
    names = list(dict.fromkeys((project, named)))
    for o in meta.get("origin") or []:
        if isinstance(o, dict) and _current(o.get("project")) == project and isinstance(o.get("working_copy"), str) and o["working_copy"]:
            names = [o["working_copy"]]
            break
    for wc in names:
        if "/" in wc or wc in (".", ".."):
            return [], [f"project {project}: names no working_copy to look in"]
        beside = os.path.normpath(os.path.join(tree, "..", wc))
        if readable_dir(beside):
            return [beside], []
    return [], [f"project {project}: no checkout {names[0]!r} beside the tree"]


def cited(text: str, known: set[str]) -> list[str]:
    """The repository paths a section cites, in order of appearance, once each."""
    found: dict[str, None] = {}
    for m in CANDIDATE.finditer(text):
        raw, end = m.group(1), m.end()
        if text[end:end + 1] in NOT_A_PATH_NEXT or (text[end:end + 1] == "/" and text[end + 1:end + 2] in NOT_A_PATH_NEXT):
            continue                          # a pattern or a placeholder, not a path
        # The run stops at `:` and `#`, so `file.py:12` and `file.py#L3` are `file.py` already;
        # what is left to drop is a sentence's own dots, slashes, commas and dashes (`dir/.`).
        path = re.sub(r"[./,;:!?)-]+$", "", raw.removeprefix("./"))
        parts = path.split("/")
        lead = 0
        while parts[lead:lead + 1] == [".."]:
            lead += 1
        rest = parts[lead:]
        if len(rest) < 2 and not lead:
            continue
        if lead == 0 and rest[0] not in known:
            continue                          # `HELLO/GOODBYE`, `P1/P2`, `origin/main`: not a directory of the tree
        if ".git" in rest:
            continue                          # git's own state of one checkout, here or a sibling's (known_dirs says why)
        if ".." in rest or (lead and (lead != 1 or len(rest) < 2)):
            continue                          # only a leading `../NAME/rest` is a path; a `..` inside one is not one we resolve
        found.setdefault(path, None)
    return list(found)


def status(path: str, tree: str, trees: list[str], missing: list[str]) -> tuple[str, str | None]:
    """(status, why-unchecked) of one cited path."""
    if path.startswith("../"):                # a sibling checkout of the corpus's tree, by name
        beside = os.path.normpath(os.path.join(tree, "..", path.split("/")[1]))
        if not readable_dir(beside):
            return "unchecked", f"no checkout {path.split('/')[1]!r} beside the tree"
        return ("exists" if os.path.lexists(os.path.normpath(os.path.join(tree, path))) else "stale-hard"), None
    if any(os.path.lexists(os.path.normpath(os.path.join(t, path))) for t in [tree, *trees]):
        return "exists", None                 # it is there, in the corpus's tree or in an origin's
    if missing:
        return "unchecked", "; ".join(missing)
    return "stale-hard", _no_tree([tree, *trees])


def _no_tree(trees: list[str]) -> str | None:
    """Why a path is gone when a tree it was looked for in is not there at all (the operator's clone of a login that has
    none): the finding names the tree, so it reads as the missing clone it is rather than as a section gone wrong."""
    gone = [t for t in dict.fromkeys(trees) if not os.path.isdir(t)]
    return f"there is no tree at {', '.join(gone)}" if gone else None


class NoHistory(Exception):
    """The git history that would answer cannot be read here: unknown, never stale. `why` is one line."""

    def __init__(self, why: str):
        super().__init__(why)
        self.why = why


class History:
    """What git says of a tree, read-only and asked once. A subprocess has an argument list, a timeout and
    a minimal environment (no GIT_DIR of the caller's, no pager, no system or user config); `run` is
    subprocess.run's own signature so a test can hand in a fake of it."""

    def __init__(self, run=subprocess.run):
        self.run = run
        self._ready: dict[str, str | None] = {}

    def _git(self, tree: str, *args: str) -> subprocess.CompletedProcess:
        env = {"PATH": os.environ.get("PATH") or "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
               "GIT_TERMINAL_PROMPT": "0", "GIT_PAGER": "cat"}
        try:
            return self.run(["git", "-C", tree, *args], capture_output=True, text=True, timeout=GIT_TIMEOUT_S, env=env, check=False,
                            stdin=subprocess.DEVNULL, errors="replace")
        except FileNotFoundError:
            raise NoHistory("git is not installed") from None
        except subprocess.TimeoutExpired:
            raise NoHistory(f"git did not answer within {GIT_TIMEOUT_S} s") from None
        except OSError as e:
            raise NoHistory(f"git could not run ({e.strerror or e})") from None

    def ready(self, tree: str) -> None:
        """Raises NoHistory unless `tree` is a repository whose history is whole."""
        if tree not in self._ready:
            r = self._git(tree, "rev-parse", "--is-shallow-repository")
            if r.returncode != 0:
                self._ready[tree] = "no git history: " + ((r.stderr or "").strip().split("\n")[0][:120] or f"git exited {r.returncode}")
            elif r.stdout.strip() != "false":
                self._ready[tree] = "the git history is shallow: a change since the section was written may be missing from it"
            else:
                self._ready[tree] = None
        if self._ready[tree]:
            raise NoHistory(self._ready[tree])

    def stored_path(self, tree: str, path: str) -> str:
        """`path` as git in `tree` records its history. An anchor names a file where a reader finds it, which
        for the engine's moved instance data (ADR-045 step B) is a symlink shim: the history of that name is
        only the shim's, and the file's commits are under operator/. A same-named path in a project's checkout
        is no shim (it resolves to itself), so it is left alone, and so is every path of a tree whose HEAD
        keeps no operator tree (the engine after move-plan step D, the operator repository itself): there the
        name is its own history in that tree, and roots.operator_git says so."""
        parts = [p for p in path.split("/") if p]
        at = self.__dict__.setdefault("_operator_git", {})
        if tree not in at:
            # `{}`: where this checkout's git stores the file, not where an exported operator would read it;
            # with one outside the checkout the shim's own history was judged instead (#692 F13). Asked once
            # per tree. `home`: only whether the answer is this repository matters, never which clone it is.
            at[tree] = roots.operator_git(tree, "HEAD", {}, home=tree)
        og = at[tree]
        if og.foreign or not og.prefix:
            return path
        try:
            stored = og.path(*parts)
        except ValueError:
            # Not on roots' move list, yet moved all the same (identities/agents is a shim, the list names its README):
            # where the link leads is where git stores it, so long as that is the checkout's operator/.
            rel = os.path.relpath(os.path.realpath(os.path.join(tree, *parts)), os.path.realpath(tree)).replace(os.sep, "/")
            return rel if rel.startswith("operator/") else path
        full, real = os.path.join(tree, *parts), os.path.join(tree, *stored.split("/"))
        if os.path.lexists(real) and os.path.realpath(full) == os.path.realpath(real):
            return stored
        return path

    def _since(self, day: str) -> str:
        end = datetime.datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc) + datetime.timedelta(days=1)
        return f"--since={int(end.timestamp())} +0000"

    def _blob(self, tree: str, rev: str, paths: tuple[str, ...]) -> str | None:
        """The object the first of `paths` names at `rev` that is a file or a directory there, or None: a blob for
        a file anchor, a tree for a directory anchor, whose id changes with any add, edit or rename inside it
        (#692 F20). A symlink shim is mode 120000 and is never the anchor's content. Cached per revision: a
        commit's object is its child's parent object (#692 F22)."""
        key = (tree, rev, paths)
        cache = self.__dict__.setdefault("_objects", {})
        if key in cache:
            return cache[key]
        found = None
        for p in paths:
            r = self._git(tree, "ls-tree", "--full-tree", rev, "--", p.rstrip("/"))
            fields = r.stdout.split() if r.returncode == 0 else []
            if len(fields) >= 3 and fields[0] != "120000" and fields[1] in ("blob", "tree"):
                found = fields[2]
                break
        cache[key] = found
        return found

    def _changes(self, tree: str, path: str, day: str):
        """(commit, date, subject) of the commits after the end of `day` that changed the anchor's file, newest
        first, yielded as found. An anchor that did not move is one `git log` asked as before. At a moved path
        (ADR-045 step B) the history is asked under both names, and a commit is a change only when the file's
        object differs from every parent's: the commit that only moved it is none, nor a merge that brought in
        what one parent already held (#692 F23). Judged by object, not by git's rename and break detection, whose
        answer for a file turned into a symlink shim beside its copy differed between the git releases CI runs."""
        stored = self.stored_path(tree, path)
        if stored == path:
            r = self._git(tree, "log", "--format=%h%x09%cs%x09%s", self._since(day), "--", path)
            if r.returncode != 0:
                raise NoHistory("git log failed: " + ((r.stderr or "").strip().split("\n")[0][:120] or f"exit {r.returncode}"))
            for line in r.stdout.splitlines():
                commit, date, subject = (line.split("\t", 2) + ["", ""])[:3]
                yield commit, date, subject
            return
        names = (stored, path)
        r = self._git(tree, "log", "--format=%h%x09%p%x09%cs%x09%s", self._since(day), "--", *names)
        if r.returncode != 0:
            raise NoHistory("git log failed: " + ((r.stderr or "").strip().split("\n")[0][:120] or f"exit {r.returncode}"))
        for line in r.stdout.splitlines():
            commit, parents, date, subject = (line.split("\t", 3) + ["", "", ""])[:4]
            now = self._blob(tree, commit, names)
            if parents.split() and now in {self._blob(tree, p, names) for p in parents.split()}:
                continue
            yield commit, date, subject

    def changing_commits(self, tree: str, path: str, day: str) -> list[tuple[str, str, str]]:
        """Every commit `_changes` counts, newest first."""
        return list(self._changes(tree, path, day))

    def changed_after(self, tree: str, path: str, day: str) -> dict | None:
        """The newest commit that touched `path` after the end of `day` (YYYY-MM-DD, UTC), or None. Stops at the
        first change it finds: only the newest is asked for."""
        self.ready(tree)
        first = next(self._changes(tree, path, day), None)
        if first is None:
            return None
        commit, date, subject = first
        return {"commit": commit, "date": date, "subject": subject[:100]}

    def diff_since(self, tree: str, path: str, day: str, limit: int) -> str:
        """What git shows of `path` in the commits after the end of `day` (YYYY-MM-DD, UTC): each commit's line and
        its patch, oldest first, cut to `limit` characters (a cut says so). Read-only, like the rest. Raises
        NoHistory when git cannot say."""
        self.ready(tree)
        stored = self.stored_path(tree, path)
        names = (path,) if stored == path else (stored, path)
        parts = []
        for commit, _, _ in reversed(self.changing_commits(tree, path, day)):
            r = self._git(tree, "show", "-p", "--no-color", "--no-ext-diff", "--format=commit %h %cs %s", commit, "--", *names)
            if r.returncode != 0:
                raise NoHistory("git show failed: " + ((r.stderr or "").strip().split("\n")[0][:120] or f"exit {r.returncode}"))
            parts.append(r.stdout)
        out = "".join(parts)
        return out if len(out) <= limit else out[:limit] + f"\n[the diff is cut here: {len(out) - limit} more characters]"


def _in_tree(root: str, path: str) -> str:
    """"ok", "absent" or "escape": whether `path` exists under `root` and, once links are followed, stays inside it.
    An anchor is text from a slice; what it names is opened only inside the tree it belongs to."""
    full = os.path.normpath(os.path.join(root, path))
    if not os.path.lexists(full):
        return "absent"
    real, top = os.path.realpath(full), os.path.realpath(root)
    return "ok" if real == top or real.startswith(top + os.sep) else "escape"


def judge_anchor(anchor: str, trees: list[str], missing: list[str], observed: str | None, history: History) -> dict:
    """One anchor `<path>[::<symbol or literal>]` of a section (the path already the named project's when the
    anchor names one: `trees` and `missing` are that project's), sorted: stale-hard when its path or its string is
    gone, maybe-stale when its file has a commit after the section's Observed day, unchecked when that cannot be
    looked at, exists otherwise. It is judged where the slice's origin says it lives, in `trees` (the checkouts the
    slice's origin names, the corpus's own tree when it names none): a file of the same name in another project's
    tree says nothing, and a checkout that is not here makes what it would have held unknown, never gone."""
    project, path, symbol = anchor_syntax.split(anchor)
    row: dict = {"anchor": anchor, "path": path, **({"project": project} if project else {})}
    found = {t: _in_tree(t, path) for t in trees}
    present = [t for t in trees if found[t] == "ok"]
    if not present:
        if any(v == "escape" for v in found.values()):
            return {**row, "status": "unchecked", "why": "the path leaves its tree through a link"}
        if missing:
            return {**row, "status": "unchecked", "why": "; ".join(missing)}
        absent = _no_tree(trees)
        return {**row, "status": "stale-hard", "why": "the path is gone" + (f": {absent}" if absent else "")}
    where = present[0]
    if symbol:
        unknown: list[str] = []
        holders: list[str] = []
        for t in present:
            full = os.path.normpath(os.path.join(t, path))
            if not os.path.isfile(full):
                continue
            try:
                with open(full, "rb") as fh:
                    data = fh.read(ANCHOR_FILE_MAX + 1)
            except OSError as e:
                unknown.append(f"cannot read the file: {e.strerror or e}")
                continue
            if len(data) > ANCHOR_FILE_MAX:
                unknown.append(f"the file is larger than {ANCHOR_FILE_MAX} bytes")
            elif symbol in data.decode("utf-8", errors="replace"):
                holders.append(t)
        if holders:
            where = holders[0]
        elif unknown:
            return {**row, "status": "unchecked", "why": unknown[0]}
        elif missing:
            return {**row, "status": "unchecked", "why": "the file lacks it here, and " + "; ".join(missing)}
        elif not any(os.path.isfile(os.path.normpath(os.path.join(t, path))) for t in present):
            return {**row, "status": "stale-hard", "why": "the path is not a file, so it holds no symbol"}
        else:
            return {**row, "status": "stale-hard", "why": f"the file no longer holds {symbol!r}"}
    if observed is None:
        return {**row, "status": "exists"}
    try:
        changed = history.changed_after(where, path, observed)
    except NoHistory as e:
        return {**row, "status": "unchecked", "why": e.why}
    return {**row, "status": "maybe-stale", **changed} if changed else {**row, "status": "exists"}


def verdict_of(paths: list[dict], anchors: list[dict] | None = None, observed: str | None = None) -> str:
    anchors = anchors or []
    states = {p["status"] for p in paths} | {a["status"] for a in anchors}
    if "stale-hard" in states:
        return "stale-hard"
    if "maybe-stale" in states:
        return "maybe-stale"
    if "unchecked" in states or (anchors and observed is None):
        return "unchecked"                  # a change since the section was written cannot be judged without its date
    return "fresh" if paths or anchors else "no-anchor"


_FROM_ENVIRONMENT = object()


def check(corpus: str, tree: str, extra_dirs: list[str] | None = None, project: str | None = None,
          history: History | None = None, engine=_FROM_ENVIRONMENT, notes: list[str] | None = None) -> list[dict]:
    """`engine`: the engine's checkout when `tree` is the operator's repository apart from it (engine_of; the default
    asks the environment), whose paths are then judged there, each in the tree that holds it; None for one tree.
    A move-list path the engine no longer keeps is judged in the operator's tree (TWO TREES). `notes` gets SKIPPED_NOTE,
    once however many corpora share the list, when such paths were set aside under the marker."""
    if not os.path.isdir(corpus):
        raise Refused(f"no corpus at {corpus}")
    history = history or History()
    own = own_project_of(corpus, project)
    if engine is _FROM_ENVIRONMENT:
        engine = engine_of(corpus, tree)
    operator, operator_skipped = operator_tree()
    routed = engine_operator(tree, engine, operator)
    skipped = False
    nest_gone = nested_layout_gone(tree, engine)
    # where operator/<rest> went: the corpus's own tree when it is the operator's, else the operator this run reads
    nest_root = tree if engine else operator

    def holder(path: str) -> str:
        return holder_of(path, tree, engine, routed)

    def judged_in(path: str, where: list[str], missing: list[str], project: str | None = None) -> tuple[list[str], list[str]]:
        nonlocal skipped
        where, missing, set_aside = judged_trees(path, where, missing, tree, engine, own, project, (operator, operator_skipped))
        skipped = skipped or set_aside
        return where, missing

    rows = []
    tops: dict[str, set[str]] = {tree: known_dirs(tree)}      # a tree that cannot be read is a refusal, slices or none
    if engine:
        tops[engine] = known_dirs(engine)
    for sl in read_corpus(corpus):
        if "why" in sl:
            rows.append({"slice": sl["rel"], "heading": "", "verdict": "unreadable", "paths": [], "why": sl["why"]})
            continue
        trees, missing = origin_trees(sl["meta"], tree, own)
        usable = []
        for t_ in trees:
            if t_ not in tops:
                try:
                    tops[t_] = known_dirs(t_)
                except Refused:
                    tops[t_] = None           # found by readable_dir, then not listable (a race, an ACL): unknown
            if tops[t_] is None:
                missing = [*missing, f"origin checkout {os.path.basename(t_)!r}: cannot read it"]
            else:
                usable.append(t_)
        trees = usable
        # What is a path is what any tree the slice may belong to has at its top level.
        known = set(extra_dirs or []).union(tops[tree], *(tops[t_] for t_ in trees), *([tops[engine]] if engine else []))
        # A slice of another corpus whose origin is an engine with no operator/ (a managed project's slice written from
        # agent-fabric) cites the removed layout the same way, unless a tree it may belong to holds an operator/ of its own.
        # Trees only: a --known-dir name is no tree that holds an operator/ (round 12 F8).
        held = set().union(tops[tree], *(tops[t_] for t_ in trees))
        slice_gone = nest_gone or ("operator" not in held and any(nested_layout_gone(t_, None) for t_ in trees if t_ != tree))
        slice_root = nest_root if nest_gone else operator
        if slice_gone:
            known.add("operator")             # no longer a directory of the tree, but a citation of it is still a path
        for heading, text in sl["sections"].items():
            paths = []
            for p in cited(text, known):
                gone = operator_left(p, slice_root) if slice_gone else None
                if gone:
                    paths.append({"path": p, "status": "stale-hard", "why": gone})
                    continue
                where, why_not = judged_in(p, trees, missing)
                state, why = status(p, tree if p.startswith("../") else holder(p), where, why_not)
                paths.append({"path": p, "status": state, **({"why": why} if why else {})})
            observed, role = observed_of(text)
            anchors = []
            for a in slices.anchors_of(text):
                project, path, _symbol = anchor_syntax.split(a)
                gone = operator_left(path, slice_root) if slice_gone and (not project or _current(project) == own) else None
                where, why = named_trees(project, sl["meta"], tree, own) if project else (trees, missing)
                if not gone and project and any(nested_layout_gone(w, None) for w in where):
                    gone = operator_left(path, operator)      # `agent-fabric:operator/…` from another project's corpus
                if gone:
                    anchors.append({"anchor": a, "path": path, **({"project": project} if project else {}), "status": "stale-hard", "why": gone})
                    continue
                anchors.append(judge_anchor(a, *judged_in(path, where, why, project), observed, history))
            row = {"slice": sl["rel"], "heading": heading, "verdict": verdict_of(paths, anchors, observed), "paths": paths, "anchors": anchors,
                   **({"observed": observed} if observed else {}), **({"role": role} if role else {})}
            if anchors and observed is None and row["verdict"] == "unchecked" and not any(a["status"] == "unchecked" for a in anchors):
                row["why"] = "the section has anchors and no Observed date, so a change since it was written cannot be judged"
            rows.append(row)
    if skipped and notes is not None and SKIPPED_NOTE not in notes:
        notes.append(SKIPPED_NOTE)
    return rows


def resolve_section_id(ident: str, corpora: dict[str, str]) -> tuple[str, str, str] | None:
    """(corpus label, slice relative to its corpus, heading) of a mark's section id `f:<path>#<n>` or
    `p:<path>#<n>`, n counted from 1 in the slice's file order (memory_index.section_id), or None when the id
    names no section of a corpus given. `corpora` maps `f` and `p` to the corpus root's directory."""
    m = re.fullmatch(r"([fp]):([A-Za-z0-9._/-]+)#([0-9]+)", ident)
    if not m or m.group(1) not in corpora or m.group(2).startswith("/") or ".." in m.group(2).split("/"):
        return None
    rel = m.group(2) + ".md"
    path = os.path.join(corpora[m.group(1)], rel)
    top = os.path.realpath(corpora[m.group(1)])
    if not os.path.realpath(path).startswith(top + os.sep):
        return None           # an id is text a reader wrote: it names a slice of the corpus or nothing
    try:
        _meta, sections = slices.read_existing_slice(path)
    except (OSError, UnicodeDecodeError):
        return None
    headings = list(sections)
    n = int(m.group(3))
    if not 1 <= n <= len(headings):
        return None
    return m.group(1), rel, headings[n - 1]


def observed_of(text: str) -> tuple[str | None, str | None]:
    """(date, role) of a section's `*Observed YYYY-MM-DD (role)*` tail, either None when absent."""
    m = slices.OBSERVED_RE.search(text)
    return (m.group(1), m.group(2)) if m else (None, None)


def counts(rows: list[dict]) -> dict[str, int]:
    return {v: sum(1 for r in rows if r["verdict"] == v) for v in VERDICTS}


def lines(rows: list[dict], show_all: bool, notes: list[str] | None = None) -> list[str]:
    out = []
    for r in rows:
        if r["verdict"] == "unreadable":
            out.append("\t".join(("unreadable", r["slice"], r["why"])))
        for p in r["paths"]:
            if p["status"] == "stale-hard":
                out.append("\t".join((p["status"], r["slice"], r["heading"], p["path"])))
            elif p["status"] == "unchecked":
                out.append("\t".join((p["status"], r["slice"], r["heading"], p["path"], p["why"])))
        for a in r.get("anchors", []):
            if a["status"] == "stale-hard":
                out.append("\t".join((a["status"], r["slice"], r["heading"], a["anchor"], a["why"])) if "why" in a
                           else "\t".join((a["status"], r["slice"], r["heading"], a["anchor"])))
            elif a["status"] == "maybe-stale":
                out.append("\t".join((a["status"], r["slice"], r["heading"], a["anchor"], f"{a['commit']} {a['date']} {a['subject']}")))
            elif a["status"] == "unchecked":
                out.append("\t".join((a["status"], r["slice"], r["heading"], a["anchor"], a["why"])))
        if r["verdict"] == "unchecked" and r.get("why"):
            out.append("\t".join(("unchecked", r["slice"], r["heading"], "-", r["why"])))
        if show_all and r["verdict"] == "fresh":
            out.append("\t".join(("fresh", r["slice"], r["heading"], f"{len(r['paths'])} path(s)")))
        elif show_all and r["verdict"] == "no-anchor":
            out.append("\t".join(("no-anchor", r["slice"], r["heading"])))
    c = counts(rows)
    stale_slices = len({r["slice"] for r in rows if r["verdict"] == "stale-hard"})
    out.extend(f"skipped\t{n}" for n in notes or [])
    out.append("summary\t" + ", ".join(f"{c[v]} {v}" for v in VERDICTS) + f"; {stale_slices} slice(s) cite a path that is gone")
    return out


def main(argv: list[str]) -> int:
    if "--flags" in argv:
        # The drain's flag phase (ADR-050 rules 3 and 6): it sends, which the check itself never does, so it is a
        # mode of its own with its own options, loaded only when asked for.
        import memory_flagrun
        return memory_flagrun.main(argv)
    ap = _Parser(prog="fabric-memory-check", add_help=False)
    ap.add_argument("corpus", nargs="?")
    ap.add_argument("--tree")
    ap.add_argument("--project")
    ap.add_argument("--known-dir", action="append", default=[])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-h", "--help", action="store_true")
    try:
        a = ap.parse_args(argv)
    except Refused as e:
        print(f"fabric-memory-check: {e}", file=sys.stderr)
        return 2
    if a.help:
        print(__doc__.split("CONTRACT")[0].rstrip())
        return 0
    try:
        corpus = os.path.abspath(a.corpus or roots.memory_dir())
        tree = os.path.abspath(a.tree) if a.tree else tree_of(corpus)
        if tree is None and layout.project_of_corpus(corpus):
            raise Refused(f"{corpus} is project {layout.project_of_corpus(corpus)!r}'s corpus, kept in the operator, and no "
                          "checkout of that project is known: name it with --tree")
        if tree is None:
            raise Refused(f"{corpus} is not a memory/ directory: name the tree its paths belong to with --tree")
        # --tree says where the paths are: one tree, however the environment names the operator (but a tree that is an
        # engine checkout still judges its move-list paths in the operator's, which the engine no longer keeps).
        notes: list[str] = []
        rows = check(corpus, tree, a.known_dir, layout.current_project(a.project), notes=notes, **({"engine": None} if a.tree else {}))
    except Refused as e:
        print(f"fabric-memory-check: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps({"corpus": corpus, "tree": tree, "sections": rows, "counts": counts(rows), **({"notes": notes} if notes else {})}, ensure_ascii=False))
    else:
        print("\n".join(lines(rows, a.all, notes)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
