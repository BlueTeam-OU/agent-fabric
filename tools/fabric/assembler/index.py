"""tools/fabric/assembler/index.py — a role's INDEX.md and crossref.json.
A part of tools/fabric/assemble.py, whose docstring is the contract."""
from __future__ import annotations

import json
import sys
import os
from collections import defaultdict
from typing import Any
from assembler.core import layout, CLASS_FILES, bound_role_ids, normalize_artifact, render_frontmatter, write_unless_stamp_only, files_changed, Run, base_for, in_report, role_id_error
from assembler.intake import REHOME_ROLE, retires_rehomed_copy
from assembler.slices import read_existing_slice
from assembler.writer import described



def bound_roles_with_domain_slices(run: Run) -> set[str]:
    """Every role this project's taxonomy binds whose fabric domain holds a
    slice: the project's INDEX.md is where those slices must be listed
    (lint holds every visible project to it; fabric-coordinator's are the exception, _unlisted_here), so each such role gets an
    index here even when this drain brought it nothing (B5). A taxonomy
    that exists and cannot be read stops the drain, as a broken hygiene
    list does: a skipped one would quietly index nothing."""
    bound = bound_role_ids(run.project)
    if bound is None:
        return set()
    out = set()
    for role in bound:
        directory = layout.domain_dir(role)
        if os.path.isdir(directory) and any(
                n.endswith(".md") for _d, _s, files in os.walk(directory) for n in files):
            out.add(role)
    return out

def roles_with_project_directory(run: Run) -> set[str]:
    """Every role that has a directory under the project's memory root. A
    role keeps its directory after its last bundle here, while a bundle of
    another project can still write that role's domain slices into the
    fabric — and no run of this project would rebuild the index that lists
    them, so lint reported drift until that role drained here again.
    `shared/` is the project's shared slices, not a role. A name that is no
    role id is left alone: it is not ours to index."""
    root = layout.project_memory_root(run.project)
    if not os.path.isdir(root):
        return set()
    return {n for n in os.listdir(root)
            if n != "shared" and role_id_error(n) is None and os.path.isdir(os.path.join(root, n))}


def read_crossref_index(path: str) -> dict[str, Any]:
    """The citation edges a role's crossref.json already holds, {} when the
    file is absent. One that cannot be read stops the drain naming the file:
    every role directory is re-indexed now, so a file the drain brought
    nothing for can break it, and a traceback after slices were written
    would leave a drain with no report."""
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            index = json.load(fh).get("index", {})
        if not isinstance(index, dict):
            raise ValueError("`index` is not an object")
        return index
    except (OSError, ValueError, AttributeError) as exc:
        sys.exit(f"assemble: {path}: the role's crossref.json cannot be read ({exc})")


def _unlisted_here(run: Run, role: str, klass: str) -> bool:
    """fabric-coordinator's `domain` slices (reviews of external tools, learned anywhere) are listed in agent-fabric's own
    INDEX only: in another project's index their cues name projects that repository has nothing to do with (the owner,
    2026-11-14, gateway review F4). Filtered where the INDEX is rendered, because three producers add domain entries
    (written claims, the on-disk sweep, shared rows) and one filter cannot disagree with itself. Another role's domain
    slices and every project-scoped class are listed as before."""
    return (klass == "domain" and role == REHOME_ROLE
            and run.project != layout.FABRIC_PROJECT_ID)


def write_crossref(run: Run, role: str, proj_dir: str) -> None:
    """The role's crossref.json: the citation edges of this run's claims merged into the ones the file already holds."""
    buckets = run.per_role.get(role, {})
    # crossref: artifact -> where it was learned and where it landed,
    # keyed by a reference that still RESOLVES later (see
    # normalize_artifact).
    crossref: dict[str, dict[str, dict[str, list[str]]]] = defaultdict(
        lambda: defaultdict(lambda: {"observations": [], "slices": []})
    )
    # SHARED CLAIMS COUNT AS THIS ROLE'S, and they are not in `buckets`.
    #
    # A claim owned by two or more roles is routed out of `per_role` and
    # into `shared` so it is stored once. The graph iterated `buckets`
    # alone, so every observation, ADR, PR and migration edge behind
    # shared knowledge was missing from BOTH owners' crossref.json — the
    # INDEX pointed at the shared slice correctly, which is exactly what
    # made the omission invisible: only a citation-graph query could see
    # it, and it silently under-reported.
    graph_sources: list[tuple[str, str, list[dict[str, Any]]]] = [
        (klass, f"{klass}:{topic}", claims)
        for (klass, topic), claims in sorted(buckets.items())
    ]
    graph_sources += [
        (klass, f"shared:{klass}:{topic}", claims)
        for (klass, topic), claims in sorted(run.shared.items())
        if role in run.shared_owners[(klass, topic)]
    ]

    for _klass, slice_name, claims in graph_sources:
        for claim in claims:
            for h in claim.get("evidence", []):
                for kind, values in (run.references.get(h) or {}).items():
                    for value in values:
                        node = crossref[kind][normalize_artifact(kind, value)]
                        if h not in node["observations"]:
                            node["observations"].append(h)
                        if slice_name not in node["slices"]:
                            node["slices"].append(slice_name)
    # Carried sections keep their citation edges. Rebuilding the graph from
    # this drain alone would drop every ADR, PR and migration edge belonging
    # to knowledge that is still sitting in the role base.
    old = read_crossref_index(os.path.join(proj_dir, "crossref.json"))
    if old:
        for kind, values in old.items():
            for value, node in values.items():
                # Normalized on the way IN as well, so a run also
                # repairs legacy keys already sitting in the file.
                target = crossref[kind][normalize_artifact(kind, value)]
                for h in node.get("observations", []):
                    if h not in target["observations"]:
                        target["observations"].append(h)
                for sl in node.get("slices", []):
                    if (role, sl) in run.emptied_slices:
                        continue
                    if sl not in target["slices"]:
                        target["slices"].append(sl)

    crossref_doc = {
        "role": role,
        "generated_at": run.args.stamp,
        "index": {
            kind: {
                value: {
                    "observations": sorted(node["observations"]),
                    "slices": sorted(node["slices"]),
                }
                for value, node in sorted(values.items())
            }
            for kind, values in sorted(crossref.items())
        },
    }
    # Never listed in run.written (it never was); a crossref whose only change is `generated_at` is not written, even beside
    # an INDEX that moved (j1258).
    write_unless_stamp_only(run, os.path.join(proj_dir, "crossref.json"),
                            json.dumps(crossref_doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    if not crossref_doc["index"]:
        run.empty_crossrefs.append(in_report(run, os.path.join(proj_dir, "crossref.json")))


def index_role(run: Run, role: str) -> None:
    proj_dir = layout.project_dir(run.project, role)
    for entry in run.shared_index.get(role, []):
        run.index_entries[role].append(
            {"path": entry["path"], "description": entry["description"] + " (shared)",
             "class": entry["class"]}
        )
    # ...and every shared slice ON DISK this role owns and this run did
    # not write — the same sweep the role's own directories get. A
    # shared slice untouched by a drain (nothing new for it, or its only
    # incoming claim dropped by the owner) vanished from its owners'
    # indexes, and the index is the only thing a session reads.
    listed_shared = {e["path"] for e in run.index_entries[role]}
    for klass in CLASS_FILES:
        try:
            shared_dir = layout.shared_home(klass, run.project)
        except ValueError:
            continue
        if not os.path.isdir(shared_dir):
            continue
        for name in sorted(os.listdir(shared_dir)):
            if not name.startswith(f"{klass}-") or not name.endswith(".md"):
                continue
            path = os.path.join(shared_dir, name)
            meta, _sections = read_existing_slice(path)
            owners = meta.get("shared_with") or []
            if role not in owners:
                continue
            rel = layout.link_rel(path, run.project)
            if rel in listed_shared:
                continue
            run.index_entries[role].append(
                {"path": rel, "description": described(path, name) + " (shared)", "class": klass}
            )
            listed_shared.add(rel)

    # Authored files (charter, recall) are not distilled from claims, but
    # they are part of the role and the index must account for them — an
    # index that lists only what this tool wrote would read as complete
    # while omitting the first thing a session should open.
    for filename, klass in (("charter.md", "charter"), ("brief.md", "brief"), ("recall.md", "recall")):
        path = os.path.join(layout.role_dir(role), filename)
        if not os.path.exists(path):
            continue
        run.index_entries[role].append(
            {"path": layout.link_rel(path, run.project), "description": described(path, filename),
             "class": klass}
        )

    # Every slice ON DISK, not merely the ones this run wrote. Merge mode
    # rewrites only the slices a claim touched, so from cycle two onward a
    # role's untouched slices would vanish from its own index — and the
    # index is the ONLY thing a session reads before deciding what to load,
    # so losing an entry silently retires the knowledge behind it. On the
    # first drain every slice was written and this could not be seen; the
    # second drain dropped 101 entries across ten roles.
    listed = {e["path"] for e in run.index_entries[role]}
    for klass, subdir in CLASS_FILES.items():
        base = base_for(run, role, klass)
        candidates = (
            sorted(os.path.join(base, subdir, n)
                   for n in os.listdir(os.path.join(base, subdir)) if n.endswith(".md"))
            if os.path.isdir(os.path.join(base, subdir)) else []
        ) + ([os.path.join(base, f"{subdir}.md")]
             if os.path.exists(os.path.join(base, f"{subdir}.md")) else [])
        for path in candidates:
            rel = layout.link_rel(path, run.project)
            if rel in listed:
                continue
            run.index_entries[role].append(
                {"path": rel, "description": described(path, rel), "class": klass}
            )
            listed.add(rel)

    if not run.args.index_only:
        write_crossref(run, role, proj_dir)

    # INDEX.md is generated, never hand-maintained: it is the only thing a
    # session sees before choosing what to load, so it must not drift.
    # Paths are relative to the project's working copy, because that is
    # where a session stands; the slices a role knows live in three
    # places (its identity and its domain in the fabric, this project
    # here), and the fabric ones are reached through the sibling checkout
    # that holds them (layout.link_rel) so a reader never reconstructs `../../..`.
    lines = [
        render_frontmatter({
            "role": role,
            "class": "index",
            "description": f"What {role} knows and where it lives.",
            "tier": 1,
            "distilled_at": run.args.stamp,
        }),
        "",
        f"# {role} — knowledge index",
        "",
        # The banner says what a session is actually given, and no more:
        # it once said the session-start hook gave every `workflow` slice,
        # which no hook did (ADR-013). Loading them was measured and
        # rejected — 45–140 KB of workflow slices per role, on every
        # session of every login — so a workflow slice is cued like the
        # rest, and the banner tells the reader to read the matching ones
        # BEFORE the work they govern, not after it has gone wrong.
        "A session is given the charter and brief (in the launch prompt),",
        "and the project's remit with a pointer to this index (from the",
        "session-start hook) — nothing below. Open a slice when its cue",
        "matches what you are doing; a `workflow` slice says how a kind of",
        "work is done here, so read the matching ones before that work.",
        "Paths are relative to this working copy; `../agent-fabric/` is the",
        "control plane checked out beside it, and `../blueteam-fabric/` the",
        "operator's repository beside that, which holds the roles, the",
        "domain and shared memory and the other instance data.",
        "",
    ]
    by_class_index: dict[str, list[dict[str, str]]] = defaultdict(list)
    for entry in run.index_entries[role]:
        if _unlisted_here(run, role, entry["class"]):
            continue
        by_class_index[entry["class"]].append(entry)
    for klass in ("charter", "brief", "domain", "solution", "intersection", "rationale",
                  "workflow", "threads", "recall"):
        entries = by_class_index.get(klass)
        if not entries:
            continue
        lines.append(f"## {klass}")
        lines.append("")
        for entry in sorted(entries, key=lambda e: e["path"]):
            lines.append(f"- [`{entry['path']}`]({entry['path']}) — {entry['description']}")
        lines.append("")
    # Judged before it joins run.written: write_unless_stamp_only keeps a path already there listed.
    write_unless_stamp_only(run, os.path.join(proj_dir, "INDEX.md"), "\n".join(lines).rstrip() + "\n")
    run.written.append(os.path.join(proj_dir, "INDEX.md"))


def index_only(run: Run) -> int:
    """--index-only: the INDEX.md of every role the project binds whose domain holds slices, and of every role directory it already keeps, and nothing else. A drain half held
    whole (its tree not landed) leaves the project's index without the domain slices the other half brought to the operator
    tree, and lint calls that drift; this lands those lines alone, with no claim, report, crossref or slice, and no INDEX whose
    only change is its stamp (write_unless_stamp_only)."""
    # The roles a drain re-indexes too (assemble_project): a directory the project keeps outside its taxonomy drifts the same way,
    # and lint judges it whether or not the taxonomy binds it. A copy a drain would retire is not re-indexed.
    due = bound_roles_with_domain_slices(run)
    left: list[str] = []
    for role in roles_with_project_directory(run):
        if role == REHOME_ROLE and retires_rehomed_copy(run):
            left.append(in_report(run, layout.project_dir(run.project, role)))
        else:
            due.add(role)
    for role in sorted(due):
        os.makedirs(layout.project_dir(run.project, role), exist_ok=True)
        index_role(run, role)
    changed = files_changed(run)
    for path in changed:
        print(in_report(run, path))
    # Said, never skipped silently: lint still judges a copy a drain would retire, so "current" would claim more than was looked at.
    for path in left:
        print(f"assemble --index-only: {path} is left as it is: a drain retires this copy of {REHOME_ROLE}'s directory", file=sys.stderr)
    if not changed:
        print(f"assemble --index-only: every INDEX.md of {run.project}{' a drain would keep' if left else ''} is current; nothing written")
    return 0
