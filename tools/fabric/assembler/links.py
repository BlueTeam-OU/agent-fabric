"""tools/fabric/assembler/links.py — the links of the slices a run wrote, resolved against the corpus the reader has.
A part of tools/fabric/assemble.py, whose docstring is the contract.

targets.point_links repoints a link to a memory that moved into another slice, but nothing resolved a `[[link]]` or a
`*References:*` topic against the corpus, so a link to a memory that was never drained, into another project's corpus or to a
misspelled name shipped silently (two project reviews, j112). This reports what still resolves to nothing, never rewrites:
the author or the owner decides what a dead link should have been.

A `*References:*` entry is read by its kind: a bare ADR-NNN is a decision record, checked against the slice's own repository's
records, never another project's same number; a pull request (`#N`, `owner/repo#N`) and a repository path are no link and give no row.

A name resolves by a slice's file name, as targets.written_stem builds it, or by its `topic:`; a shared slice is also known without its class prefix.
A project slice reads its own project's corpus and the fabric's; a field slice (`memory/`) is copied into every repository and
reads the fabric's alone, so a link from it to a project's slice is dead anywhere but where that slice is.

A section named in prose ("the section X in [[Z]]", "the sections X and Y in [[Z]]", each also "in this file") is checked
against the `### X` headings of Z, with the readers of a link (unresolved_sections, j209). A topic merge or split renames
or moves a section and the prose keeps naming the old one; nothing else notices. Reported, never rewritten.
"""
from __future__ import annotations

import os
import re

import adr
import roots
from assembler.core import CLASS_FILES, layout, report_places
from assembler.slices import parse_slice, without_code, cited_outside_code

# The same reading as harvest_memory.WIKILINK_RE: a terminal escape written `^[[` is no link.
LINK_RE = re.compile(r"(?<![\^\x1b])\[\[([^\]\n]+)\]\]")
REFERENCES_RE = re.compile(r"^\*References: (.*)\*$", re.M)
CLASS_PREFIX = tuple(f"{k}-" for k in CLASS_FILES)

UNDRAINED = "undrained"
OTHER_CORPUS = "other corpus"
NO_SUCH_TOPIC = "no such topic"
NO_SUCH_RECORD = "no such record"

# A References line carries every citation kind a claim has, flattened (slices.claim_block), so an entry is read by its kind
# or it warns as a dead topic for what is no topic at all: only a bare ADR-NNN and a topic are checked here. A pull request and
# a repository path are not links into the memory corpus; memory_check owns a path's staleness.
ADR_ENTRY_RE = re.compile(r"ADR-(\d{3})")
PR_ENTRY_RE = re.compile(r"(?:[\w.-]+/[\w.-]+)?#\d+")
PATH_ENTRY_RE = re.compile(r".*(?:/.*|\.[A-Za-z0-9]+)")


def _named_files(root: str):
    """(names, path) for every slice under `root`: the names a link may use for it (names_in)."""
    for _dir, _dirs, files in os.walk(root):
        for name in files:
            if not name.endswith(".md") or name == "INDEX.md":
                continue
            path = os.path.join(_dir, name)
            stem = name.removesuffix(".md")
            names = {stem}
            # An unsplit class file is named for its class (targets.written_stem); the topic is what a link names.
            try:
                with open(path, encoding="utf-8") as fh:
                    head = fh.read(4096)
            except (OSError, UnicodeDecodeError):
                head = ""
            topic = re.match(r'---\n(?:.*\n)*?topic: "?([^"\n]+)"?\n', head)
            if topic:
                names.add(topic.group(1))
            if stem.startswith(CLASS_PREFIX):
                names.add(stem.split("-", 1)[1])
            yield names, path


def names_in(root: str) -> set[str]:
    """Every name a link into the slices under `root` may use: a slice's file name and topic, and a shared slice's without its class."""
    return {n for names, _path in _named_files(root) for n in names}


def links_of(text: str) -> list[tuple[str, str, str]]:
    """(heading, target, where) for every link and References topic of a slice's sections, in order, each once."""
    _meta, sections = parse_slice(text)
    seen: set[tuple[str, ...]] = set()
    found: list[tuple[str, str, str]] = []
    for heading, body in sections.items():
        bare = without_code(body)
        for target in LINK_RE.findall(bare):
            if (heading, target.strip()) not in seen:
                seen.add((heading, target.strip()))
                found.append((heading, target.strip(), "link"))
        for line in REFERENCES_RE.findall(body):
            for topic in cited_outside_code(body, [t.strip() for t in line.split(",")]):
                # A topic a [[link]] already names is one row (j112); an ADR entry is not that link, so it keeps its own.
                key = (heading, topic, "references") if ADR_ENTRY_RE.fullmatch(topic) else (heading, topic)
                if topic and key not in seen:
                    seen.add(key)
                    found.append((heading, topic, "references"))
    return found


def _is_field(path: str) -> bool:
    return os.path.abspath(path).startswith(os.path.abspath(roots.memory_dir()) + os.sep)


def _candidates(rel: str, bases: list[str], project_root: str = "") -> list[str]:
    """The files a report name may denote under `bases`; the fabric root's share is where its keys resolve (an operator's
    tree outside it included: core.report_places). A corpus's logical name (`.agent-fabric/memory/…`) is first the file
    under `project_root`, the corpus itself, wherever it is kept (agent-fabric ADR-075 §5 rule 4)."""
    paths: list[str] = []
    if project_root and rel.startswith(layout.CORPUS_KEY + "/"):
        paths.append(os.path.join(project_root, rel[len(layout.CORPUS_KEY) + 1:]))
    for base in bases:
        if os.path.abspath(base) == os.path.abspath(layout.FABRIC_ROOT):
            paths += [p[0] for p in report_places(rel)]
        else:
            paths.append(os.path.join(base, rel))
    return paths


def _slice_texts(files: list[str], bases: list[str], project_root: str = ""):
    """(rel, path, text) for each slice of `files` (named as the report names them) found under `project_root` by its
    logical name or under one of `bases`, once, in order."""
    for rel in sorted(set(files)):
        if not rel.endswith(".md") or os.path.basename(rel) == "INDEX.md":
            continue
        path = next((p for p in _candidates(rel, bases, project_root) if os.path.isfile(p)), None)
        if path is None:
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError):
            continue
        yield rel, path, text


def unresolved_links(files: list[str], bases: list[str], fabric_root: str, project_root: str, other_roots: list[str],
                     undrained: set[str], project_tree: str | None = None) -> list[dict[str, str]]:
    """One row per link or References topic of `files` (slices, named as the report names them) that no corpus its reader
    has answers, and per bare ADR-NNN whose record the slice's repository lacks (why "no such record"): {slice, heading, target, why, in}. `bases` are what a file's name is relative to. `project_root` is the project's `.agent-fabric/memory`; a file under
    the operator's memory (`roots.memory_dir()`) is a field slice."""
    fabric = names_in(roots.memory_dir())
    project = names_in(project_root) if os.path.isdir(project_root) else set()
    elsewhere: set[str] = set()
    for root in other_roots:
        if os.path.isdir(root):
            elsewhere |= names_in(root)
    field_adrs = adr.record_numbers(roots.adr_dir()) | adr.record_numbers(roots.engine_adr_dir(engine=fabric_root))
    # The records of the project's own repository, never another project's same number: in the tree the corpus belongs to
    # (layout.corpus_tree), which for a corpus the operator holds is the project's checkout, not the operator's. No tree
    # (an empty root, or an operator-held corpus whose checkout is not here) reads none: roots.adr_dir(root="") would read
    # docs/adr of the current directory. `project_tree` is that checkout as a caller with its own layout knows it (lint).
    tree = project_tree or (layout.corpus_tree(project_root) if project_root else None)
    project_adrs = adr.record_numbers(roots.adr_dir(root=tree)) if tree else set()
    # The fabric's own project slices live in the fabric repository, whose records include its operator tree, as the field's do.
    fabric_project = bool(tree) and os.path.realpath(tree) == os.path.realpath(fabric_root)
    # An operator-held corpus whose project's checkout is not here has no records to hold a citation to: unknown, never
    # "no such record" for every one (the operator's CI lints such corpora with no project checkout).
    records_unknown = not tree and bool(project_root) and layout.project_of_corpus(project_root) is not None
    rows: list[dict[str, str]] = []
    for rel, path, text in _slice_texts(files, bases, project_root):
        is_field = _is_field(path)
        reads = fabric if is_field else fabric | project
        unreachable = (project | elsewhere) if is_field else elsewhere
        records = field_adrs if is_field or fabric_project else project_adrs
        for heading, target, source in links_of(text):
            if source == "references":
                if PR_ENTRY_RE.fullmatch(target) or PATH_ENTRY_RE.fullmatch(target):
                    continue
                cited = ADR_ENTRY_RE.fullmatch(target)
                if cited:
                    if cited.group(1) not in records and (is_field or not records_unknown):
                        rows.append({"slice": rel, "heading": heading, "target": target, "why": NO_SUCH_RECORD, "in": source})
                    continue
            if target in reads:
                continue
            if target in unreachable:
                why = OTHER_CORPUS
            elif target in undrained or target.removesuffix(".md") in undrained:
                why = UNDRAINED
            else:
                why = NO_SUCH_TOPIC
            rows.append({"slice": rel, "heading": heading, "target": target, "why": why, "in": source})
    return rows


SECTION_NAME = r"[A-Za-z0-9_.][A-Za-z0-9_.-]*"
# "the section A in [[Z]]", "the sections A and B in [[Z]]", "the sections A, B and C in [[Z]]"; each also "in this file". Prose wraps,
# so the gaps are any whitespace. Other phrasings ("see X", [[Z#X]]) are not read: the owner scoped the check to these.
SECTION_REF_RE = re.compile(
    rf"\bthe\s+sections?\s+(?P<names>{SECTION_NAME}(?:\s*,\s*{SECTION_NAME})*(?:\s*,?\s+and\s+{SECTION_NAME})?)"
    rf"\s+in\s+(?:\[\[(?P<target>[^\]\n]+)\]\]|(?P<here>this\s+file)\b)", re.I)
NAME_SPLIT_RE = re.compile(r"\s*,\s*(?:and\s+)?|\s+and\s+", re.I)
SECTION_HEADING_RE = re.compile(r"^### +(.*?) *$", re.M)
THIS_FILE = "this file"
NO_SUCH_SECTION = "no such section"


def section_names(text: str) -> set[str]:
    """The `### name` headings of a slice's text, a heading in a fence or code span excluded."""
    return set(SECTION_HEADING_RE.findall(without_code(text)))


def sections_in(root: str) -> dict[str, set[str]]:
    """{name: the `###` headings of every slice a link may name so} for the slices under `root` (names_in's names)."""
    found: dict[str, set[str]] = {}
    for names, path in _named_files(root):
        try:
            with open(path, encoding="utf-8") as fh:
                headings = section_names(fh.read())
        except (OSError, UnicodeDecodeError):
            continue
        for name in names:
            found.setdefault(name, set()).update(headings)
    return found


def section_refs_of(text: str) -> list[tuple[str, str, str]]:
    """(heading, target, section) for every section a slice's `##` sections name in prose, in order, each once. `target`
    is a link's text or THIS_FILE."""
    _meta, sections = parse_slice(text)
    seen: set[tuple[str, str, str]] = set()
    found: list[tuple[str, str, str]] = []
    for heading, body in sections.items():
        for match in SECTION_REF_RE.finditer(without_code(body)):
            target = THIS_FILE if match.group("here") else match.group("target").strip()
            for name in NAME_SPLIT_RE.split(match.group("names")):
                if (heading, target, name) not in seen:
                    seen.add((heading, target, name))
                    found.append((heading, target, name))
    return found


def unresolved_sections(files: list[str], bases: list[str], project_root: str) -> list[dict[str, str]]:
    """One row per section that a slice of `files` names in prose and its target does not have: {slice, heading, target,
    section, why: "no such section"}. The readers are unresolved_links's. A target no reader has is that function's dead link and
    gives no row here; the section is unknown, not absent. A name two slices share is one target whose sections are theirs together."""
    refs: list[tuple[str, bool, list[tuple[str, str, str]], str]] = []
    for rel, path, text in _slice_texts(files, bases, project_root):
        found = section_refs_of(text)
        if found:
            refs.append((rel, _is_field(path), found, text))
    if not refs:
        return []
    fabric = sections_in(roots.memory_dir())
    project = sections_in(project_root) if project_root and os.path.isdir(project_root) else {}
    rows: list[dict[str, str]] = []
    for rel, is_field, found, text in refs:
        own = section_names(text)
        for heading, target, name in found:
            if target == THIS_FILE:
                have: set[str] | None = own
            else:
                reads = [m[target] for m in ((fabric,) if is_field else (fabric, project)) if target in m]
                have = set().union(*reads) if reads else None
            if have is not None and name not in have:
                rows.append({"slice": rel, "heading": heading, "target": target, "section": name, "why": NO_SUCH_SECTION})
    return rows
