"""tools/fabric/assembler/anchorkeep.py — an anchor that resolves is not replaced by one that does not.
A part of tools/fabric/assemble.py, whose docstring is the contract.

A section is a claim rendered with its anchors (ADR-050 rule 1). A repair of an anchor made in the corpus (the drain of
2026-11-08 turned about thirty `path::text` into `<project>:path::text`) is undone by the next harvest of the memory, which
still writes the old anchor: the claim then differs from the section only by that line, and the same-agent rule or the
owner's supersede replaced the repaired anchor with the one that names nothing. Before the pre-pass judges the claims,
each incoming anchor that does not resolve is replaced by the corpus's anchor of the same file and string that does, and
the report names the one dropped, with its author. An incoming anchor of another file or string that is gone is dropped too, whatever it differs by, when every new anchor of
the claim is gone or unknown and a corpus anchor of the section resolves: the corpus anchor is kept and the report names the
one dropped (anchors_kept; the owner's decision of 2026-12-10, which amends the drain of 2026-11-08's "written as it stands").
Where a new anchor resolves, the author's anchors stand. Where one cannot be looked at, both are written and the report
names the pair (anchors_lost).

A bare `<project>/<path>` that names nothing in the corpus's tree and resolves as `<project>:<path>` is written so first
(prefix_named_anchors; the control plane's own bare `agent-fabric/` anchors are its own), so it pairs with the corpus's named
anchor and a stale one never replaces it.

Judged the way memory_check judges (judge_anchor, in the checkouts the slice's origin names): only an incoming anchor that
is gone (stale-hard) is replaced, and only by a corpus anchor that is there; the one exception is a slash form's standing named
anchor, kept unless it is itself gone, as its project's checkout may be one the drain cannot look at. An anchor that cannot be looked at (no checkout
beside the tree, none given by --working-copy PROJECT=DIR) is unknown, never gone, and stands as the claim wrote it. An anchor of another file or string is another
anchor: the author's new anchor is not replaced by the old one for being older.
"""
from __future__ import annotations

import os
import sys
from typing import Any

import anchors
import memory_check
import roots
from assembler.core import layout, Run
from assembler.slices import anchors_of, claim_heading, read_existing_slice
from assembler.targets import slice_candidates

def named_form(anchor: str) -> str | None:
    """`<project>:<path>` for a bare `<project>/<path>`, or None when the anchor is not of that shape. The slash form is what a
    memory writes when it copies a path from a checkout that sits beside the project's own; it is the named form with the
    colon typed as a slash, and names a path that exists in no tree unless the project has a directory of that name."""
    if anchors.split(anchor)[0] is not None:
        return None
    project, slash, rest = anchor.partition("/")
    if not slash or not rest or not anchors.PROJECT_RE.fullmatch(project):
        return None
    named = project + ":" + rest
    return named if anchors.problem(named) is None else None


def prefix_named_anchors(run: Run, claim: dict[str, Any], history: Any, slice_name: str) -> None:
    """Normalise to `<project>:<path>` each bare `<project>/<path>` of a claim that names nothing in the corpus's own tree and
    resolves as the named form (drain of 2026-11-21: a stale `agent-fabric/<path>` replaced the resolving prefixed one in four
    slices; drain of 2026-12-07: the same for `<project>/Makefile` over `<project>:Makefile`, and for `agent-fabric/<path>` in a
    slice whose corpus is the control plane's own, which the first version left out). The judging is the whole guard: a bare
    anchor that resolves stays as written, one whose named form cannot be looked at is unknown, never rewritten, and one that
    resolves nowhere is left to the pairing and the report. The rewrite is the author's text changed, so it is named like any
    anchor kept over the memory's (anchors_kept): the memory keeps the bare form and every drain rewrites it again until it
    is repaired."""
    if not claim.get("anchors"):
        return
    own_bare = run.project == layout.FABRIC_PROJECT_ID    # the control plane's own bare anchors are its own (decided 2026-11-21)
    path = os.path.join(layout.project_memory_root(run.project), "x")
    out: list[str] = []
    for anchor in claim["anchors"]:
        named = named_form(anchor)
        if named is not None and own_bare and anchor.startswith(layout.FABRIC_PROJECT_ID + "/"):
            named = None
        if named is not None and verdict(run, anchor, path, {}, history) == GONE \
                and verdict(run, named, path, {}, history) in RESOLVES:
            origin = run.origins.get((claim.get("evidence") or [""])[0]) or {}
            run.anchors_kept.append({
                "slice": slice_name, "heading": claim_heading(claim), "dropped": anchor, "kept": named,
                "agent": origin.get("agent") or "unresolved", **({"host": origin["host"]} if origin.get("host") else {}),
                "memory": claim["topic"], "rewritten": True})
            anchor = named
        if anchor not in out:
            out.append(anchor)
    claim["anchors"] = out


# memory_check.judge_anchor's verdicts: an anchor that resolves, and one that names something that is gone.
RESOLVES = ("exists", "maybe-stale")
GONE = "stale-hard"
UNKNOWN = ("unchecked",)


def corpus_path(run: Run, path: str) -> str:
    project_root = os.path.abspath(layout.project_memory_root(run.project))
    if os.path.abspath(path).startswith(project_root + os.sep):
        return project_root
    return os.path.abspath(roots.memory_dir())


def corpus_of(run: Run, path: str) -> tuple[str | None, str | None]:
    """(the tree a slice's paths are relative to, the project that tree is or None) for a slice file. With the operator's
    memory/ outside the engine that tree is the operator's repository, and what it does not hold is the engine's (verdict).
    No tree for a corpus the operator holds whose project's checkout is not here: the engine's tree would judge the
    project's anchors in the wrong repository."""
    corpus = corpus_path(run, path)
    own = memory_check.own_project_of(corpus, None)
    # The assembler's own layout knows the run's working copies (--working-copy); memory_check's does not.
    if layout.project_of_corpus(corpus):
        return layout.corpus_tree(corpus), own
    return memory_check.tree_of(corpus) or layout.FABRIC_ROOT, own


def verdict(run: Run, anchor: str, path: str, meta: dict[str, Any], history: Any) -> str:
    tree, own = corpus_of(run, path)
    if tree is None:
        return UNKNOWN[0]
    # The run's own engine (--fabric names it and exports no AGENT_FABRIC_ROOT), not the checkout the code runs from.
    engine = memory_check.engine_of(corpus_path(run, path), tree, {**os.environ, "AGENT_FABRIC_ROOT": layout.FABRIC_ROOT})
    project, anchor_path, _ = anchors.split(anchor)
    # A bare anchor is the corpus's own project's (a project corpus has no other origin to look in), so only a named one
    # can be in a checkout the caller was told of: --working-copy PROJECT=DIR, as lint is told.
    given = getattr(run.args, "checkouts", None) or {}
    trees, missing = (memory_check.named_trees(project, meta, tree, own, given) if project
                      else memory_check.origin_trees(meta, tree, own))
    trees = memory_check.held_in_trees(anchor_path, trees, tree, engine, project, own)
    return memory_check.judge_anchor(anchor, trees, missing, None, history)["status"]


def settle_topic(run: Run, role: str | None, label: str, klass: str, topic: str, group: list[dict[str, Any]],
                 history: Any) -> None:
    if klass not in anchors.ANCHOR_CLASSES or not any(c.get("anchors") for c in group):
        return
    held: dict[str, tuple[str, dict[str, Any], str]] = {}     # heading -> (file, its meta, the section as it stands)
    for path in slice_candidates(run, role, klass, topic):
        meta, sections = read_existing_slice(path)
        for heading, text in sections.items():
            held[heading] = (path, meta, text)
    for claim in group:
        prefix_named_anchors(run, claim, history, f"{label}/{klass}:{topic}")
        wanted = claim.get("anchors")
        target = (claim.get("merge_target") or "").strip()
        heading = target if target in held else claim_heading(claim)
        if not wanted or heading not in held:
            continue
        path, meta, text = held[heading]
        standing = {(anchors.split(a)[1], anchors.split(a)[2]): a for a in anchors_of(text)}
        settled: list[str] = []
        for anchor in wanted:
            same = standing.get((anchors.split(anchor)[1], anchors.split(anchor)[2]))
            # The slash form of a project's path pairs with the standing anchor that names the project, and that one is kept
            # unless it is itself gone: the slash form names nothing in this tree, and a project whose checkout cannot be
            # looked at (unknown) was curated by someone who could (drain of 2026-12-07: the review's `<project>:Makefile::…` and
            # `agent-fabric:tools/…` went back to the slash form).
            slash = named_form(anchor)
            via_slash = False
            if same is None and slash is not None:
                same = standing.get((anchors.split(slash)[1], anchors.split(slash)[2]))
                via_slash = same is not None and anchors.split(same)[0] == anchors.split(slash)[0]
                same = same if via_slash else None
            if same and same != anchor and verdict(run, anchor, path, meta, history) == GONE \
                    and verdict(run, same, path, meta, history) in (RESOLVES if not via_slash else RESOLVES + UNKNOWN):
                origin = run.origins.get((claim.get("evidence") or [""])[0]) or {}
                run.anchors_kept.append({
                    "slice": f"{label}/{klass}:{topic}", "heading": heading, "dropped": anchor, "kept": same,
                    "agent": origin.get("agent") or "unresolved", **({"host": origin["host"]} if origin.get("host") else {}),
                    "memory": claim["topic"]})
                anchor = same
            if anchor not in settled:
                settled.append(anchor)
        # A standing anchor that resolves is kept over a replacement that names nothing, whatever the replacement differs by
        # (another file, a quoted or lengthened string: drain of 2026-12-07, seven rows in one project), and the dropped one is
        # named like any other (anchors_kept). When the author's anchors resolve they win, as they do when no anchor stood; one
        # that cannot be looked at (no checkout) is unknown, so both are written and the report names the pair (anchors_lost).
        origin = run.origins.get((claim.get("evidence") or [""])[0]) or {}
        who = {"agent": origin.get("agent") or "unresolved", **({"host": origin["host"]} if origin.get("host") else {})}
        was = anchors_of(text)
        lost = [a for a in was if a not in settled and verdict(run, a, path, meta, history) in RESOLVES]
        new = {a: verdict(run, a, path, meta, history) for a in settled if a not in was}
        gone = [a for a, v in new.items() if v == GONE]
        if lost and new and not any(v in RESOLVES for v in new.values()):
            # In the section's order, so a kept claim reads as the section does and neither rewrites it nor collides with it.
            settled = [a for a in was if a in settled or a in lost] + [a for a in settled if a not in was and a not in gone]
            for anchor in gone:
                run.anchors_kept.append({
                    "slice": f"{label}/{klass}:{topic}", "heading": heading, "dropped": anchor, "kept": ", ".join(lost), **who,
                    "memory": claim["topic"]})
            if len(gone) < len(new):          # an anchor nothing could look at: its author may be right, so both stand
                for anchor in lost:
                    run.anchors_lost.append({
                        "slice": f"{label}/{klass}:{topic}", "heading": heading, "lost": anchor,
                        "gained": ", ".join(a for a in new if a not in gone), **who, "memory": claim["topic"]})
        claim["anchors"] = settled


def keep_resolving_anchors(run: Run) -> None:
    history = memory_check.History()
    for role, topics in run.per_role.items():
        for (klass, topic), group in topics.items():
            settle_topic(run, role, role, klass, topic, group, history)
    for (klass, topic), group in run.shared.items():
        settle_topic(run, None, "shared", klass, topic, group, history)
    if run.anchors_lost:
        print("ANCHORS LOST (the corpus's anchor resolves, the memory's new one cannot be looked at; both written — "
              "fix the memory):", file=sys.stderr)
        for row in run.anchors_lost:
            print(f"  {row['slice']}#{row['heading']} ({row['agent']}, memory {row['memory']}): {row['lost']} -> {row['gained']}",
                  file=sys.stderr)
    rewritten = [r for r in run.anchors_kept if r.get("rewritten")]
    if rewritten:
        print("ANCHORS REWRITTEN (the memory's bare <project>/<path> names nothing in this tree and resolves as <project>:<path>; "
              "written <project>:<path> — fix the memory so the next harvest needs none):", file=sys.stderr)
        for row in rewritten:
            print(f"  {row['slice']}#{row['heading']} ({row['agent']}, memory {row['memory']}): "
                  f"{row['dropped']} -> {row['kept']}", file=sys.stderr)
    kept = [r for r in run.anchors_kept if not r.get("rewritten")]
    if kept:
        print("ANCHORS KEPT (the corpus's anchor resolves, the memory's does not; the memory's was dropped — "
              "fix the memory so the next harvest needs none):", file=sys.stderr)
        for row in kept:
            print(f"  {row['slice']}#{row['heading']} ({row['agent']}, memory {row['memory']}): "
                  f"{row['dropped']} -> {row['kept']}", file=sys.stderr)
