"""tools/fabric/guards/corpus_guard.py — the hooks' part of agent-fabric ADR-075 §5 rule 5: no slice is committed or pushed
into a tree whose project keeps its memory corpus in the operator. One predicate, `refusals`, for pre-commit (the staged
tree against HEAD) and pre-push (each pushed commit against its first parent), so the two cannot judge a change apart.

A tree is in the operator form when its old side holds the pointer FILE at .agent-fabric/memory, or when the registry the
hook reads keeps the project's corpus in the operator: the pointer needs no operator, the registry needs no pointer, and
either one refuses (rule 3). Removing the pointer is admitted only where a readable registry says the default: a
project that passes to another client returns to it that way (ADR-075 §7), and an unreadable registry is no such word. In the
operator repository itself a corpus under projects/<id>/memory/ is admitted only for a project its own new registry
declares in the operator form: a corpus nothing reads is a copy waiting to drift.

Live repository visibility is never an input (rule 5): a hook must judge offline.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
import corpus_place  # noqa: E402
import roots  # noqa: E402

POINTER = corpus_place.POINTER_PATH
CORPUS_PREFIX = POINTER + "/"
OPERATOR_CORPUS = re.compile(r"projects/([^/]+)/memory/")
GIT_TIMEOUT_S = 120


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="surrogateescape",
                          timeout=GIT_TIMEOUT_S, stdin=subprocess.DEVNULL)


class CannotJudge(Exception):
    """A question git would not answer: the hook refuses rather than read silence as no corpus."""


def refusals(changes: list[tuple[str, str]], pointer_before: bool, pointer_after: bool, form: str | None,
             project: str | None, operator_forms: dict[str, str] | None = None) -> list[str]:
    """Why a change is refused, one line each; empty when admitted. `changes` are (status letter, path) of the change;
    `pointer_before`/`pointer_after` whether the old and new trees hold the pointer file; `form` the registry's word on
    this repository's project (corpus_place.OPERATOR, WORKING_COPY, or None when unread or unknown); `operator_forms`, in
    the operator repository only, the form of each project its new registry names."""
    out: list[str] = []
    held = pointer_before or form == corpus_place.OPERATOR
    added = sorted(p for s, p in changes if s[:1] in "ACMRT" and p.startswith(CORPUS_PREFIX))
    if held and added:
        why = (f"the tree's {POINTER} is the pointer to the operator's corpus" if pointer_before else
               f"the operator's registry keeps {project!r}'s corpus in the operator repository")
        out.append(f"this change writes {len(added)} file(s) under {CORPUS_PREFIX} ({', '.join(added[:3])}"
                   f"{'…' if len(added) > 3 else ''}), and {why}: a slice of this project is committed there, never "
                   "here (agent-fabric ADR-075 §5 rules 2 and 5)")
    if pointer_before and not pointer_after and form != corpus_place.WORKING_COPY:
        said = ("does not say where the corpus is (unread, or no entry)" if form is None
                else "keeps it in the operator")
        out.append(f"this change removes the pointer {POINTER}, and the operator's registry {said}: the pointer goes only "
                   "when the registry returns the project to the default (agent-fabric ADR-075 §5 rule 5, §7)")
    if operator_forms is not None:
        orphan = sorted({m.group(1) for s, p in changes if s[:1] in "ACMRT" for m in [OPERATOR_CORPUS.match(p)] if m
                         and operator_forms.get(m.group(1)) != corpus_place.OPERATOR})
        for pid in orphan:
            out.append(f"this change writes projects/{pid}/memory/, and its projects/registry.json does not declare "
                       f"\"memory\": \"{corpus_place.operator_value(pid)}\" for {pid!r}: a corpus nothing reads "
                       "(declare it in the same commit; agent-fabric ADR-075)")
    return out


def registry_forms(doc: object) -> dict[str, str]:
    """Each project's form in a registry document; a misdeclared value is no form (lint names it)."""
    projects = (doc.get("projects") if isinstance(doc, dict) else None) or {}
    forms = {}
    for pid, entry in projects.items():
        try:
            forms[pid] = corpus_place.registry_form(entry, pid)
        except corpus_place.Misdeclared:
            continue
    return forms


def form_of(registry_path: str, top: str) -> tuple[str | None, str | None]:
    """(the registry's form for the project the checkout `top` is, that project) from the registry file at `registry_path`;
    (None, project-or-None) when it cannot be read or does not hold the project."""
    import workingcopy
    try:
        with open(registry_path, encoding="utf-8") as fh:
            registry = json.load(fh)
    except (OSError, ValueError):
        return None, None
    try:
        project = workingcopy.resolve(top, registry).get("project")
    except SystemExit:
        return None, None
    if not project:
        return None, None
    try:
        return corpus_place.registry_form((registry.get("projects") or {}).get(project), project), project
    except corpus_place.Misdeclared:
        return None, project


def is_operator_checkout(top: str, operator: str) -> bool:
    """Whether the checkout `top` is a checkout of the operator repository whose clone is `operator`: the same project by
    remote or marker, so a drain's own clone of it (assemble --operator) counts, not only `operator` and its worktrees."""
    import workingcopy
    if not (top and os.path.isdir(operator)):
        return False
    try:
        registry = workingcopy.load_registry(roots.projects_registry(root=operator))
        mine = workingcopy.resolve(operator, registry).get("project")
        return bool(mine) and workingcopy.resolve(top, registry).get("project") == mine
    except (OSError, ValueError, SystemExit):
        return False


def is_pointer(spec: str) -> bool:
    """Whether `<rev>:<path>` (or `:<path>`, the index) is a blob: the pointer, where a corpus is a tree."""
    r = _git("cat-file", "-t", spec)
    return r.returncode == 0 and r.stdout.strip() == "blob"


def has_commit(spec: str) -> bool:
    return _git("rev-parse", "-q", "--verify", f"{spec}^{{commit}}").returncode == 0


def name_status(*args: str) -> list[tuple[str, str]]:
    """(status, path) pairs of a `-z --name-status` diff."""
    r = _git(*args, "--name-status", "--no-renames", "-z")
    if r.returncode != 0:
        raise CannotJudge(f"git {' '.join(args[:2])} failed: {(r.stderr or r.stdout).strip()}")
    fields = r.stdout.split("\0")
    return [(s, p) for s, p in zip(fields[0::2], fields[1::2]) if s]


HEX_TREE = re.compile(r"[0-9a-f]{40,64}")


def own_changes(parents: list[str], new: str) -> tuple[list[tuple[str, str]], str]:
    """(what a merge into the tree-ish `new` changes of its own, the tree-ish its old side is) for a merge of `parents`:
    against the clean three-way merge when git can make one, as commit_hooks.guarded_change judges a merge, else what
    differs from every parent. Diffed against its first parent alone, a fold of main across a drain commit, made after the
    registry moved the corpus and before the pointer landed, would read as this merge writing those slices."""
    if len(parents) == 2:
        r = _git("merge-tree", "--write-tree", parents[0], parents[1])
        first = r.stdout.split("\n", 1)[0]
        if r.returncode in (0, 1) and HEX_TREE.fullmatch(first):
            return name_status("diff-tree", "-r", first, new), first
    per_parent = [{p: s for s, p in name_status("diff-tree", "-r", parent, new)} for parent in parents]
    common = set(per_parent[0]).intersection(*per_parent[1:])
    return [(per_parent[0][p], p) for p in sorted(common)], parents[0]


def staged_registry_forms() -> dict[str, str]:
    r = _git("show", ":projects/registry.json")
    try:
        return registry_forms(json.loads(r.stdout)) if r.returncode == 0 else {}
    except ValueError:
        return {}


def commit_registry_forms(commit: str) -> dict[str, str]:
    r = _git("show", f"{commit}:projects/registry.json")
    try:
        return registry_forms(json.loads(r.stdout)) if r.returncode == 0 else {}
    except ValueError:
        return {}
