"""tools/fabric/lint_rules/corpus.py — where each project's memory corpus is declared to be, held to the trees
(agent-fabric ADR-075 §5 rules 1-3 and 5; rule 2's move, a warning): the registry's `memory` value, the in-tree
pointer, and what each tree holds. A part of tools/fabric/lint.py, the entry point."""
from __future__ import annotations

import json
import os

from .base import layout, roots, workingcopy
from .docs import OPERATOR_PROJECT_ID
from .prompts import WARNINGS

corpus_place = layout.corpus_place


def pointer_findings(trees: dict[str, str]) -> list[str]:
    """A file at .agent-fabric/memory in any of `trees` ({label: checkout}) that is no pointer. Needs no registry, so it
    holds in a run with no operator (the engine's own CI, judging its own tree)."""
    findings = []
    for label, tree in sorted(trees.items()):
        try:
            corpus_place.read_pointer(tree)
        except corpus_place.Misdeclared as exc:
            findings.append(f"{label}: {exc}")
    return findings


def _slice_files(tree: str) -> list[str]:
    root = corpus_place.pointer_file(tree)
    if not os.path.isdir(root):
        return []
    return sorted(os.path.relpath(os.path.join(d, f), tree) for d, _dirs, fs in os.walk(root) for f in fs)


def operator_projects(registry: dict) -> list[str]:
    """The ids the operator's own tree may go by: the project its checkout resolves to, then OPERATOR_PROJECT_ID."""
    try:
        pid = workingcopy.resolve(roots.operator_root(), registry).get("project")
    except (Exception, SystemExit):  # noqa: BLE001 — a bad marker in the operator's tree is said by its own rule
        pid = None
    return [c for c in (pid, OPERATOR_PROJECT_ID) if c]


def operator_client(registry: dict) -> tuple[str | None, str]:
    """(the operator's own client, how it was found): the `client` of the project the operator's tree is a checkout of,
    else of the registry's OPERATOR_PROJECT_ID entry. None when neither names one."""
    projects = registry.get("projects") or {}
    for candidate in operator_projects(registry):
        client = (projects.get(candidate) or {}).get("client")
        if isinstance(client, str) and client:
            return client, f"the client of project {candidate!r}, the operator's own"
    return None, "no project of the operator's own tree names a client"


def registry_findings(named: dict[str, str], own_checkout: tuple[str, str] | None = None) -> list[str]:
    """With the operator's registry readable: every `memory` value is one of the two forms (rule 1); the operator form only
    for a project of the operator's own client (rule 2; ADR-045 §5 rule 6); no corpus in the operator for a project that
    declares the default (a corpus nothing reads); and, for each working copy NAMED to this run (`named`, project ->
    checkout), the tree agrees with the registry (rules 3 and 5). A sibling the run only found beside the engine is not
    judged on its tree: an account's clone is as old as its last pull, and the state "registry says operator, slices still
    in the tree" is every clone's between the copy into the operator and the deletion in the project.

    `own_checkout` (project, tree) is the checkout lint itself judges, which is never stale. It is held to the registry
    on the pointer alone: a pointer beside a registry default, or naming another project. Slices still in it, or no
    pointer yet, are its state on `main` between the operator's copy and the deletion, which every pull request would
    otherwise be red for; the operator's CI judges it named once the deletion has landed (ADR-075, the migration's order)."""
    path = roots.projects_registry()
    try:
        with open(path, encoding="utf-8") as fh:
            registry = json.load(fh)
    except (OSError, ValueError):
        return []
    projects = registry.get("projects") or {}
    findings: list[str] = []
    forms: dict[str, str] = {}
    for pid, entry in sorted(projects.items()):
        try:
            forms[pid] = corpus_place.registry_form(entry, pid)
        except corpus_place.Misdeclared as exc:
            findings.append(f"projects/registry.json: {exc}")
    held = [pid for pid, form in forms.items() if form == corpus_place.OPERATOR]
    own, how = operator_client(registry)
    if held:
        for pid in held:
            client = (projects.get(pid) or {}).get("client")
            if own is None or client != own:
                findings.append(f"projects/registry.json: project {pid!r} keeps its corpus in the operator, but its client "
                                f"{client!r} is not the operator's own ({own!r}: {how}); a client's project knowledge stays "
                                "in that client's repositories (agent-fabric ADR-075 §5 rule 2, ADR-045 §5 rule 6)")
    # Rule 2's other half, a warning while the move is made project by project: a project of the operator's own client
    # still on the default. The operator's own tree is the operator, so its default is where the operator form would be.
    if own is not None:
        exempt = set(operator_projects(registry))
        for pid, form in sorted(forms.items()):
            if form != corpus_place.OPERATOR and pid not in exempt and (projects.get(pid) or {}).get("client") == own:
                WARNINGS.append(f"projects/registry.json: project {pid!r} is of the operator's own client ({own!r}) and "
                                "keeps its corpus in its working copy; it moves to the operator (\"memory\": "
                                f"\"{corpus_place.operator_value(pid)}\", agent-fabric ADR-075 §5 rule 2)")
    # Every corpus directory in the operator, not only the registry's ids: one left under an id that was renamed away is
    # as unread as one whose project declares the default.
    base = roots.projects_dir()
    for pid in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if os.path.isdir(roots.project_memory(pid)) and forms.get(pid) != corpus_place.OPERATOR:
            said = (f"keeps {pid!r}'s in its working copy" if pid in forms else f"has no project {pid!r} in that form")
            findings.append(f"projects/{pid}/memory: a corpus in the operator, and projects/registry.json {said}: nothing "
                            f"reads it (declare \"memory\": \"{corpus_place.operator_value(pid)}\" in the commit that adds "
                            "it, or move it with the rename; agent-fabric ADR-075)")
    judged = [(pid, tree, True) for pid, tree in sorted(named.items())]
    if own_checkout and own_checkout[0] not in named:
        judged.append((*own_checkout, False))
    for pid, tree, whole in judged:
        pid = layout.current_project(pid) or pid
        form = forms.get(pid)
        if form is None:
            continue
        label = f"{pid}:{corpus_place.POINTER_PATH}"
        try:
            pointer = corpus_place.read_pointer(tree)
        except corpus_place.Misdeclared:
            continue   # pointer_findings says it
        if form == corpus_place.OPERATOR and not whole:
            if pointer is not None and pointer != pid:
                findings.append(f"{label}: the pointer names project {pointer!r}'s corpus, not {pid!r}'s")
        elif form == corpus_place.OPERATOR:
            stale = _slice_files(tree)
            if stale:
                findings.append(f"{label}: the registry keeps {pid!r}'s corpus in the operator, and this working copy still "
                                f"holds {len(stale)} file(s) under it ({stale[0]}…): delete them and commit the pointer "
                                f"`{corpus_place.pointer_line(pid)}` in their place (agent-fabric ADR-075 §5 rule 5)")
            elif pointer is None:
                findings.append(f"{label}: the registry keeps {pid!r}'s corpus in the operator, and this working copy has no "
                                f"pointer: commit the one line `{corpus_place.pointer_line(pid)}` there (ADR-075 §5 rule 3)")
            elif pointer != pid:
                findings.append(f"{label}: the pointer names project {pointer!r}'s corpus, not {pid!r}'s")
        elif pointer is not None:
            findings.append(f"{label}: a pointer to the operator's {corpus_place.operator_value(pointer)}, and the registry "
                            f"keeps {pid!r}'s corpus in the working copy: one of the two is wrong (agent-fabric ADR-075 §5 rule 5)")
    return findings
