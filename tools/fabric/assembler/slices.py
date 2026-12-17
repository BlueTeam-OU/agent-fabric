"""tools/fabric/assembler/slices.py — a slice file read, its sections edited, the corpus's collisions and the drain report merged.
A part of tools/fabric/assemble.py, whose docstring is the contract."""
from __future__ import annotations

import json
import os
import re
from typing import Callable, Any
import anchors
from corrections import demote_headings  # noqa: F401 — the one rule, shared with the harvest (ADR-050 rule 10)
from assembler.core import layout, yaml_scalar, oversized_note


REPORT_LISTS = ("files", "hygiene_problems", "rejected_hygiene", "redactions", "retired_in_siblings",
                "oversized_claims", "oversized_claim_details", "clipped_descriptions", "migrated", "merge_target_unresolved", "superseded_harvests", "reharvested_replaced", "held_back", "rehomed", "rehomed_files", "retired_copies", "anchors_kept", "anchors_lost", "titles_one_lined", "assembled_without_hygiene")


def drop_held(report: dict[str, Any], keys: list[str], paths: set[str]) -> None:
    """--hold, after the merge: what an earlier run of this stamp said of a
    held slice goes, so a held-back slice is neither counted nor reported
    as this drain's. A list item names its file first ("<path>: ..."), a
    decision its slice ("<role>/<class>:<topic>#<heading>"). `paths` are
    the held files this run did not itself write."""
    # A note names its slice either by file ("<path>: ...") or by claim
    # ("<role>/<class>:<topic> body: ...", "shared/..." for a shared one):
    # the held key itself, exactly.
    slice_names = [re.compile(re.escape(k) + r"[ :#]") for k in keys]

    def names_held(item: Any) -> bool:
        if isinstance(item, dict):   # a record names its slice under "slice", exactly the held key (no trailing text for the patterns below)
            return item.get("slice") in keys
        return isinstance(item, str) and (any(item == p or item.startswith(p + ":") for p in paths)
                                          or any(n.match(item) for n in slice_names))
    for key in REPORT_LISTS:
        if key != "held_back":
            report[key] = [x for x in report.get(key) or [] if not names_held(x)]
    report["files_written"] = len(report["files"])
    held_shared = {k.partition("/")[2] for k in keys if k.startswith("shared/")}
    report["shared_topics"] = [t for t in report.get("shared_topics") or [] if t not in held_shared]
    report["shared_slices"] = len(report["shared_topics"])
    report["collision_decisions"] = [d for d in report.get("collision_decisions") or []
                                     if not any(str(d.get("key", "")).startswith(k + "#") for k in keys)]
    report["retitles"] = [r for r in report.get("retitles") or []
                          if not any(str(r.get("key", "")).startswith(k + "#") for k in keys)]


def claim_identity(item: dict[str, Any]) -> tuple:
    return (item.get("slice"), item.get("memory"), item.get("heading"), tuple(item.get("origins") or ()))


def merge_reports(previous: dict[str, Any], current: dict[str, Any],
                  exists: Callable[[str], bool] = lambda _path: True,
                  holds: Callable[[str, str], bool] = lambda _path, _heading: True,
                  canonical: Callable[[str], str] = lambda path: path) -> dict[str, Any]:
    """The drain report this run leaves, given the one already on disk.

    A drain across accounts is one run per bundle into the same working
    copy, and each run rewrote the report whole: the committed report
    described the last bundle alone, every earlier run's decisions, roles,
    moves and files gone, and an index-only run (no claims) wrote empty
    watermarks (a drain's blind review, 2026-09-25). A report of the SAME
    stamp is therefore the same drain and is merged into: roles and
    shared topics unioned, the lists appended without repeats, one
    decision per key (the later run's, as the tree now reflects it, in the place the first run gave it), the
    telemetry kept per source (agent@host) so re-running a bundle
    replaces its counts instead of adding them twice. A report of another
    stamp is an earlier drain, replaced — except its watermarks: each says
    where one account's store (agent@host) was read up to. A run replaces
    only the marks of the stores it harvested, with what that harvest
    says — lower too, since the harvester holds a mark below a memory it
    could not render yet, so the memory is read again — and a run that
    harvested nothing changes none. `title_collisions` is read from the tree,
    which already holds every run's result.

    The harvest record is kept per source too (`harvest_sources`), since
    each bundle read its own host's store; `harvest` stays the latest
    run's, for a reader of one. `files` keeps only what `exists` finds:
    a later run of the stamp may retire or move a file an earlier run
    wrote, and a report naming it counted it in `files_written` (a
    drain's blind review, 2026-09-26).

    `canonical` names the path a ledger path really lives at (see report_canonical): a slice that moved leaves its old path
    resolving through a compatibility symlink, so an old key passed `exists` and stood beside the new one (memory/domains ->
    operator/memory/domains, 2026-12-07). The three ledgers are re-keyed to the canonical path; where both are recorded, the
    canonical key's entry is the one the drain wrote there."""
    marks = {h: v for h, v in (previous.get("watermarks") or {}).items() if isinstance(v, (int, float))}
    for host, mark in (current.get("watermarks") or {}).items():
        marks[host] = mark
    # Who last wrote each section accumulates across drains (ADR-050 rule 3): a section written by an earlier drain
    # keeps its writer until it is written again, and a slice that is gone takes its sections' writers with it.
    def rekey(key: str) -> str:
        path, hash_, heading = key.partition("#")
        return f"{canonical(path)}#{heading}" if hash_ else key
    # The hand-offs name paths as the run spelled them, and a --fabric run spells a moved slice through its alias: re-keyed as the
    # keys are, or a move of the run never matches the key it moves and the section's writer is dropped with its old file.
    gone = {rekey(k) for k in current.get("section_writers_gone") or []}
    moves = {canonical(k): canonical(v) for k, v in (current.get("section_moves") or {}).items()}

    def moved(key: str) -> str:
        path, hash_, heading = key.partition("#")
        return f"{moves[path]}#{heading}" if hash_ and path in moves else key
    old_writers = {k: v for k, v in (previous.get("section_writers") or {}).items() if isinstance(v, dict)}
    writers: dict[str, Any] = {}
    # The aliases first: a canonical key's own entry replaces what the alias said.
    for k in sorted(old_writers, key=lambda key: rekey(key) == key):
        writers[moved(rekey(k))] = old_writers[k]
    # ADR-050 rule 3, one writer per section THAT EXISTS: a key whose file is gone, or whose heading the file no longer holds
    # (a section removed outside the assembler), goes too.
    writers = {k: v for k, v in writers.items()
               if k not in gone and exists(k.partition("#")[0]) and holds(k.partition("#")[0], k.partition("#")[2])}
    # This run's keys too: a drain run with --fabric names a slice through the alias (report_rel keys the abspath), and left as
    # written its entry would sit beside the real key, to be overwritten by the older writer at the next merge.
    writers.update({rekey(k): v for k, v in (current.get("section_writers") or {}).items()})
    assembled = {claim_identity(c) for c in current.get("claims_assembled") or [] if isinstance(c, dict)}
    current = {k: v for k, v in current.items() if k not in ("section_writers_gone", "section_moves", "claims_assembled")}   # hand-offs to this merge, not a record
    # ADR-050 rule 10: every correction the drain applied, kept while the slice it corrected exists (the harvest reads them to
    # skip an applied correction and to name a superseded original), each once.
    applied: dict[tuple, dict[str, Any]] = {}
    for entry in [*(previous.get("applied_corrections") or []), *(current.get("applied_corrections") or [])]:
        if isinstance(entry, dict) and isinstance(entry.get("slice"), str):
            entry = dict(entry, slice=canonical(entry["slice"]))
            if not exists(entry["slice"]):
                continue
            applied[(entry["slice"], entry.get("heading"), entry.get("applied_key"))] = entry
    # j82: the texts replacements took out, across drains too — a later pass over an old bundle must not write them back.
    replaced: dict[tuple, dict[str, Any]] = {}
    for entry in [*(previous.get("replaced_sections") or []), *(current.get("replaced_sections") or [])]:
        if isinstance(entry, dict) and all(isinstance(entry.get(k), str) for k in ("home", "heading", "key")):
            entry = dict(entry, home=canonical(entry["home"]))
            replaced[(entry["home"], entry["heading"], entry["key"])] = entry
    current = dict(current, replaced_sections=list(replaced.values()))
    if previous.get("stamp") != current["stamp"]:
        merged = dict(current, watermarks=marks, section_writers=writers, applied_corrections=list(applied.values()))
        merged["files"] = [f for f in current["files"] if exists(f)]
        merged["files_written"] = len(merged["files"])
        return merged
    merged = dict(current, watermarks=marks, section_writers=writers, applied_corrections=list(applied.values()))
    merged["roles"] = sorted(set(previous.get("roles") or []) | set(current["roles"]))
    merged["shared_topics"] = sorted(set(previous.get("shared_topics") or []) | set(current["shared_topics"]))
    merged["shared_slices"] = len(merged["shared_topics"])
    # A run of the stamp that wrote a claim is the truth for its oversized entry: the earlier run's count for that very claim goes
    # (a rewrite under budget lists nothing, one still over lists its new count). Any other entry stands, as does one with no
    # recorded heading: what an entry does not say about its claim is unknown, never matched by guess.
    all_old = [d for d in previous.get("oversized_claim_details") or [] if isinstance(d, dict)]
    previous = dict(previous, oversized_claim_details=[
        d for d in previous.get("oversized_claim_details") or []
        if not (isinstance(d, dict) and isinstance(d.get("heading"), str) and claim_identity(d) in assembled)])
    for key in REPORT_LISTS:
        seen = list(previous.get(key) or [])
        seen += [item for item in current.get(key) or [] if item not in seen]
        merged[key] = seen
    # The notes are the details' text, so they follow them by construction: deduplicating notes as strings left one note for two
    # claims of equal size, and dropping a replaced claim's note by position or by slice dropped its neighbour's. A note no earlier
    # detail renders (a report from before the details were written, 2026-11-05) names a claim nothing here can identify: carried.
    def renders(d: Any) -> bool:
        return all(isinstance(d, dict) and isinstance(d.get(k), t) for k, t in (("budget", int), ("tokens", int), ("slice", str)))
    rendered = [oversized_note(d) for d in merged["oversized_claim_details"] if renders(d)]
    known = {oversized_note(d) for d in all_old if renders(d)}
    carried = [n for n in previous.get("oversized_claims") or [] if n not in known and n not in rendered]
    merged["oversized_claims"] = [*carried, *rendered]
    merged["files"] = [f for f in merged["files"] if exists(f)]
    merged["files_written"] = len(merged["files"])
    decisions = {d.get("key"): d for d in previous.get("collision_decisions") or [] if isinstance(d, dict)}
    # An entry a rerun states again keeps its place in the list: moving it to the end made a second pass over one drain's bundles
    # reorder the report (j82; a collision decision of the 2026-10-31 drain).
    for d in current["collision_decisions"]:
        decisions[d["key"]] = d
    merged["collision_decisions"] = list(decisions.values())
    # A later run of the stamp finds the old section gone and lists nothing, so the earlier run's entries are carried.
    merged["retitles"] = [*(previous.get("retitles") or []), *current["retitles"]]
    sources = dict(previous.get("telemetry_sources") or {})
    sources.update(current["telemetry_sources"])
    merged["telemetry_sources"] = sources
    telemetry: dict[str, dict[str, Any]] = {}
    for per_role in sources.values():
        for role, counts in (per_role or {}).items():
            into = telemetry.setdefault(role, {})
            for name, value in (counts or {}).items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    into[name] = into.get(name, 0) + value
                else:
                    into.setdefault(name, value)
    merged["telemetry"] = telemetry
    if current.get("harvest") is None:
        merged["harvest"] = previous.get("harvest")
    harvests = dict(previous.get("harvest_sources") or {})
    harvests.update(current.get("harvest_sources") or {})
    merged["harvest_sources"] = harvests
    # Marks by section id, unioned: a bundle re-run adds none twice. Counts per source, the later run's replacing the
    # earlier's, as the telemetry above: a source's counts are one window of its log.
    marks = {k: list(v) for k, v in (previous.get("memory_marks") or {}).items()}
    for ident, rows in (current.get("memory_marks") or {}).items():
        seen = marks.setdefault(ident, [])
        seen += [r for r in rows if r not in seen]
    merged["memory_marks"] = marks
    merged["memory_use"] = {**(previous.get("memory_use") or {}), **(current.get("memory_use") or {})}
    return merged


def scan_collisions(dirs: list[str], rel: Callable[[str], str] = layout.root_rel) -> list[str]:
    """Report title collisions still recorded in the committed corpus.

    Read from the `collisions` frontmatter the assembler writes, not from the
    shape of the headings: an authored document may legitimately contain "X"
    and "X (2)", and so may a claim whose real title ends that way. Reading a
    recorded fact keeps the warning alive across drains that admit nothing —
    the file states it — without inventing one where nothing collided.
    """
    found: list[str] = []
    for base in dirs:
        for dirpath, _dirnames, filenames in os.walk(base):
            for name in sorted(filenames):
                if not name.endswith(".md"):
                    continue
                path = os.path.join(dirpath, name)
                meta, _sections = read_existing_slice(path)
                for title in meta.get("collisions", []) or []:
                    found.append(
                        f"{rel(path)}: {title!r} appears twice "
                        "— set merge_target to resolve"
                    )
    return sorted(found)


def heading_key(heading: str) -> str:
    """Headings compare case-folded with whitespace collapsed; the assembler has no other heading normalisation."""
    return " ".join(heading.casefold().split())


def scan_duplicate_headings(dirs: list[str], rel: Callable[[str], str] = layout.root_rel) -> list[str]:
    """Report-only: a `##` heading held by two slice files of one `<base>/<role>/<class>/` directory.

    The scope is that directory alone: the same heading under two roles or two classes of a role is a shared subject,
    allowed, and a file directly under `<base>` or `<base>/<role>` (authored documents, a flat shared directory) is
    not in a class directory. Two sections in ONE file with the same heading are `collisions`, recorded by the writer, not
    this. Read from the tree, as scan_collisions is, so the entry stays while both sections do. Blocks nothing and
    changes no slice.
    """
    found: list[str] = []
    for base in dirs:
        if not os.path.isdir(base):
            continue
        for role in sorted(os.listdir(base)):
            for klass in sorted(os.listdir(os.path.join(base, role))) if os.path.isdir(os.path.join(base, role)) else []:
                directory = os.path.join(base, role, klass)
                if not os.path.isdir(directory):
                    continue
                held: dict[str, tuple[str, list[str]]] = {}
                for name in sorted(os.listdir(directory)):
                    path = os.path.join(directory, name)
                    if not name.endswith(".md") or not os.path.isfile(path):
                        continue
                    for heading in read_existing_slice(path)[1]:
                        shown, files = held.setdefault(heading_key(heading), (heading, []))
                        files.append(rel(path))
                for shown, files in held.values():
                    if len(files) > 1:
                        found.append(f"{', '.join(files)}: {shown!r} appears in each")
    return sorted(found)


def decode_scalar(text: str) -> str:
    """Undo what `yaml_scalar` did.

    A value with punctuation is written JSON-quoted, so reading it back by
    stripping the outer quotes leaves the escapes behind. For a field that is
    unioned across drains — collisions — that means the same title returns
    slightly more escaped every cycle and accumulates a fresh entry each time,
    without bound.
    """
    text = text.strip()
    if text.startswith('"'):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text.strip('"')
    return text


def sibling_parts(directory: str, filename: str, stem: str | None = None,
                  is_part: Callable[[str], bool] | None = None) -> list[str]:
    """The paths of every OTHER budget part of the topic that `filename` belongs to (see retire_in_siblings for `stem`, `is_part`)."""
    if stem is None:
        stem = re.sub(r"(-\d+)?\.md$", "", filename)
    if is_part is None:
        def is_part(path: str) -> bool:
            return bool(re.fullmatch(re.escape(stem) + r"-\d+\.md", os.path.basename(path)))
    found: list[str] = []
    for name in sorted(os.listdir(directory)) if os.path.isdir(directory) else []:
        if name == filename or not name.endswith(".md"):
            continue
        if name != f"{stem}.md" and not is_part(os.path.join(directory, name)):
            continue
        found.append(os.path.join(directory, name))
    return found


def retire_in_siblings(directory: str, filename: str, target: str,
                       clip: Callable[[str, str], str] = lambda d, _where: d,
                       stem: str | None = None,
                       is_part: Callable[[str], bool] | None = None,
                       removed: dict[str, str] | None = None,
                       victims_by_path: dict[str, list[str]] | None = None) -> list[tuple[str, str]]:
    """Remove the section `target` (and its "(n)" siblings) from every
    OTHER budget part of the same topic in `directory`. `filename` is the
    part being written: `<topic>.md`, `<topic>-<n>.md`,
    `<class>-<topic>(-n).md` for a shared slice, or the flat `<class>.md`.
    Returns what was touched: (path, "rewritten" | "removed").

    The frontmatter is kept VERBATIM and edited textually — the
    `collisions:` list loses the target, the `description:` follows the
    first remaining heading — never parsed and re-rendered: the parser
    reads every scalar as a string, and a round trip wrote `tier: "2"`,
    which the schema refuses (review, 2026-09-20). A part left with no
    section is removed; the index sweep then stops pointing at an empty
    file whose cue named the section that moved.

    `stem` and `is_part`, when the caller knows the topic, say which
    files are its parts: read off the file name alone, a separate topic
    named `<topic>-2` is a part of `<topic>`, and `<topic>-2.md` as that
    topic's part one is a part of `<topic>` too.

    `removed`, when given, receives the text of the section `target` itself that was removed (ADR-050 rule 10 keys it).
    `victims_by_path`, when given, receives every heading removed, by the file it left: the caller retires those headings' writers."""
    touched: list[tuple[str, str]] = []
    for path in sibling_parts(directory, filename, stem, is_part):
        _meta, sections = read_existing_slice(path)
        victims = [h for h in sections if h == target or re.fullmatch(re.escape(target) + r" \(\d+\)", h)]
        if victims:
            if removed is not None and target in sections:
                removed[target] = sections[target]
            if victims_by_path is not None:
                victims_by_path[path] = victims
            touched.append((path, remove_sections(path, victims, [target], clip)))
    return touched


def remove_sections(path: str, victims: list[str], resolved: list[str],
                    clip: Callable[[str, str], str] = lambda d, _where: d) -> str:
    """Remove the sections `victims` from the slice at `path`; the titles
    in `resolved` leave its `collisions:` record. Returns "removed" when
    no section is left (the file goes), else "rewritten". The frontmatter
    is edited textually — see retire_in_siblings for why."""
    _meta, sections = read_existing_slice(path)
    for h in victims:
        sections.pop(h, None)
    if not sections:
        os.remove(path)
        return "removed"
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    front = m.group(1) if m else ""
    # collisions: drop the resolved entries; drop the key when empty.
    def prune(block: str) -> str:
        lines = [ln for ln in block.split("\n")]
        kept = [ln for ln in lines[1:] if decode_scalar(ln.strip()[2:]) not in resolved]
        return "\n".join([lines[0]] + kept) if kept else ""
    # (?m) alone: with (?s) the item pattern ran to the end of the
    # frontmatter, the list never read as empty, and a bare
    # `collisions:` key was left behind.
    front = re.sub(r"(?m)^collisions:\n((?:  - .*\n?)+)", lambda mm: (prune(mm.group(0).rstrip("\n")) + "\n") if prune(mm.group(0).rstrip("\n")) else "", front + "\n").rstrip("\n")
    first = next(iter(sections))
    # The cue is clipped as every description the assembler writes is.
    front = re.sub(r"(?m)^description: .*$", "description: " + yaml_scalar(clip(first, path)), front, count=1)
    body = "\n\n".join(f"## {h}\n\n{t}" for h, t in sections.items()) + "\n"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(("---\n" + front + "\n---\n\n" + body).rstrip() + "\n")
    return "rewritten"


def restamp(path: str, stamp: str, topic: str | None = None) -> None:
    """A slice moved into its class directory carries this drain's stamp,
    and, when it is now one topic's file, that topic (is_budget_part reads
    it). Edited textually, as remove_sections edits: every other line of
    the frontmatter stays as written."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return
    front = m.group(1)
    for key, value in (("distilled_at", stamp), ("topic", topic)):
        if value is None:
            continue
        line = f"{key}: {yaml_scalar(value)}"
        front, n = re.subn(rf"(?m)^{key}: .*$", line, front, count=1)
        if not n:
            front += "\n" + line
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("---\n" + front + "\n---\n" + text[m.end():])


def read_existing_slice(path: str) -> tuple[dict[str, Any], dict[str, str]]:
    """Return (frontmatter, {heading: section-text}) for a slice already on disk.

    Merge mode needs the previous drain's claims back in hand: a drain writes
    only what it admitted this cycle, so rendering that alone would silently
    delete everything earlier cycles had learned.
    """
    if not os.path.exists(path):
        return {}, {}
    with open(path, encoding="utf-8") as fh:
        return parse_slice(fh.read())


def parse_slice(text: str) -> tuple[dict[str, Any], dict[str, str]]:
    """(frontmatter, {heading: section-text}) of a slice's text: the one parser of a slice, for a file on disk
    (read_existing_slice) and for a blob read from git (the memory server, which reads the committed tree)."""
    meta: dict[str, Any] = {}
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    body = text
    if match:
        body = text[match.end():]
        current = None
        for line in match.group(1).split("\n"):
            stripped = line.strip()
            if line.startswith("  - ") and current:
                item = line[4:].strip()
                # `origin` is a list of small mappings (agent or clone_id,
                # host, project, working_copy). Keeping it is what makes a
                # carried claim still say who produced it and where — the
                # audit trail has to survive the drain that inherits the
                # section, not just the one that wrote it.
                if current == "origin" and ":" in item:
                    k, _, v = item.partition(":")
                    meta.setdefault("origin", []).append({k.strip(): decode_scalar(v)})
                else:
                    meta.setdefault(current, []).append(decode_scalar(item))
            elif current == "origin" and line.startswith("    ") and ":" in stripped and meta.get("origin"):
                k, _, v = stripped.partition(":")
                meta["origin"][-1][k.strip()] = decode_scalar(v)
            elif ":" in line and not line.startswith(" "):
                key, _, value = line.partition(":")
                current = key.strip()
                value = value.strip()
                meta[current] = [] if value == "" else decode_scalar(value)
    sections: dict[str, str] = {}
    for part in re.split(r"^## ", body, flags=re.M)[1:]:
        heading, _, rest = part.partition("\n")
        sections[heading.strip()] = rest.strip()
    return meta, sections


# CommonMark lets a fence, opening or closing, stand up to three spaces in.
FENCE_RE = re.compile(r"^ {0,3}(?P<fence>`{3,}|~{3,}).*?^ {0,3}(?P=fence)[ \t]*$", re.M | re.S)
# A span closes on a run of the same length as the one that opened it (CommonMark), so ``a ` b`` is one span.
# A span stops at a blank line (CommonMark): a lone backtick pairs with none in a later paragraph and blanks the links between.
SPAN_RE = re.compile(r"(?<!`)(`+)(?!`)((?:(?!\n[ \t]*\n).)+?)(?<!`)\1(?!`)", re.S)


def without_code(text: str) -> str:
    """The text with fenced blocks and inline code spans blanked: a `[[x]]` written there is an example, not a citation."""
    text = FENCE_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    # An unclosed fence quotes everything after it.
    unclosed = re.search(r"^ {0,3}(`{3,}|~{3,})", text, re.M)
    if unclosed:
        text = text[:unclosed.start()]
    return SPAN_RE.sub(lambda m: " " * len(m.group(0)), text)


def cited_outside_code(body: str, names: list[str]) -> list[str]:
    """`names` (the memories a claim cites, as the harvest read them from every `[[name]]` of the body, code or not:
    harvest_memory.WIKILINK_RE) without those the body writes only in code. A code span is literal text, so a link in one
    is no citation; a name the body does not write as a link at all was cited some other way and stays."""
    bare = without_code(body)
    return [n for n in names if f"[[{n}]]" not in body or f"[[{n}]]" in bare]


# ADR-050 rule 1: the anchors of a section, on a line of their own above its *Observed* tail, each in
# backticks (an anchor never holds one: harvest_memory.anchor_problem), so the list reads back whole.
ANCHORS_LINE = re.compile(r"(?m)^\*Anchors: (.+)\*[ \t]*$")


def anchors_of(section: str) -> list[str]:
    """The anchors a section's text names, in order, once each. A line of a slice is text any memory's body may
    carry, which no harvest validated: an anchor that is not one (absolute, leaving the tree, over the bounds) is
    not read, so nothing outside the tree is ever opened for it."""
    found: dict[str, None] = {}
    for line in ANCHORS_LINE.findall(section):
        for a in re.findall(r"`([^`]+)`", line):
            if anchors.problem(a) is None:
                found.setdefault(a, None)
    return list(found)


OBSERVED_RE = re.compile(r"\s*\*Observed (\d{4}-\d{2}-\d{2})(?: \(([a-z0-9-]+)\))?\*\s*$")


def undated(text: str) -> str:
    """A section's text with its dated tail removed — the identity a
    section is compared by. The date is when the memory was written, not
    what it says: the same claim re-emitted with a moved mtime, or
    arriving with a date where the corpus has none, is the same claim,
    and a comparison that included the tail refused it as a collision
    with two identical excerpts (review of 2026-09-20, F1)."""
    return OBSERVED_RE.sub("", text).strip()


def cue_tokens(heading: str) -> set[str]:
    """A heading's cue: its lower-case alphanumeric tokens (letters and digits of any script)."""
    return set(re.findall(r"[^\W_]+", heading.lower()))


def shares_cue(new_heading: str, old_heading: str) -> bool:
    """ADR-050 rule 11 (the owner's measure, 2026-10-11): two headings share a cue when MORE THAN HALF of the shorter
    one's lower-case alphanumeric tokens are in the other. "Issue 851 is open" / "Issue 851 is merged": 3 of 4 tokens
    are common, they share; "First view" / "Second view": 1 of 2, they do not. A retitle replaces only the sections
    that share a cue with it; a claim that shares none with any section of its topic is a new section."""
    a, b = cue_tokens(new_heading), cue_tokens(old_heading)
    shorter = min(len(a), len(b))
    return bool(shorter) and 2 * len(a & b) > shorter


def is_retire(claim: dict[str, Any]) -> bool:
    """ADR-050 rule 7: a claim that names a section in `merge_target` and has no body retires that section. The
    section leaves the corpus; its text stays in git."""
    return not str(claim.get("body") or "").strip() and bool((claim.get("merge_target") or "").strip())


def claim_heading(claim: dict[str, Any]) -> str:
    """The section heading a claim renders under — one rule, used by the
    writer, the budget and the collision pre-pass alike."""
    return (claim.get("title") or claim["topic"].replace("-", " ").capitalize()).strip()


SECTION_BREAK = re.compile(r"(?m)^## ")


def absorbed(sections: dict[str, str], claim: dict[str, Any]) -> list[str]:
    """The sections that are this claim as a slice written BEFORE body
    headings were demoted holds it: its own heading and the sections its
    `## ` lines opened after it, when together — rejoined, demoted, with
    whitespace and date aside — they are the claim's rendering. Empty when
    they are not. Such a slice is only recognised when its claim arrives
    again; until then its split sections stand as they were read, and the
    next write of the claim puts it back together."""
    heading = claim_heading(claim)
    count = len(SECTION_BREAK.findall(claim["body"]))
    keys = list(sections)
    if not count or heading not in sections:
        return []
    start = keys.index(heading)
    following = keys[start + 1:start + 1 + count]
    if len(following) < count:
        return []
    joined = sections[heading] + "".join(f"\n\n## {h}\n\n{sections[h]}" for h in following)
    rendered = undated(claim_block(claim).split("\n", 1)[1])
    if " ".join(undated(demote_headings(joined)).split()) != " ".join(rendered.split()):
        return []
    return [heading] + following


def claim_block(claim: dict[str, Any]) -> str:
    title = claim_heading(claim)
    body = demote_headings(claim["body"].strip())
    # A BODY THAT CARRIES ITS OWN FOOTER (a memory copied from a slice, a correction memory) was given a second one
    # whenever the claim had observed_at: two identical lines at the end of the section (a project's merged drain of
    # 2026-10-28, j485). Every footer at the very end comes off before the claim's is built. The claim's own date and
    # role win; a claim without observed_at keeps the body's last footer, once — a dated fact is never made undated.
    # Only the end is touched: the pattern is anchored there, so an "Observed" sentence in the prose stays.
    footers: list[str] = []
    while (found := OBSERVED_RE.search(body)):
        footers.append(found.group(0).strip())
        body = body[:found.start()].rstrip()
    cites = claim.get("citations") or {}
    flat = [c for values in cites.values() for c in values]
    tail = ""
    if flat:
        tail = "\n\n*References: " + ", ".join(sorted(set(flat))) + "*"
    # WHEN the fact was written, and by which role. Two sections on one
    # topic that disagree — a workflow that changed — read in time order
    # only if each carries its date; the slice's distilled_at is the last
    # drain's, not the fact's. The role, never the login: a slice travels
    # into every repository.
    if claim.get("anchors"):
        tail += "\n\n*Anchors: " + ", ".join(f"`{a}`" for a in claim["anchors"]) + "*"
    if claim.get("observed_at"):
        who = f" ({claim['_role']})" if claim.get("_role") else ""
        tail += f"\n\n*Observed {claim['observed_at']}{who}*"
    elif footers:
        tail += "\n\n" + footers[0]   # collected from the end, so [0] is the body's last
    scope = ""
    if claim.get("knowledge_scope") == "domain-only":
        scope = "\n\n> Learned outside this system; it describes the field, not our implementation.\n"
    return f"## {title}\n{scope}\n{body}{tail}\n"
