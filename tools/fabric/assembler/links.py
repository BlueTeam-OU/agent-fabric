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
"""
from __future__ import annotations

import os
import re

import adr
import roots
from assembler.core import CLASS_FILES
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


def names_in(root: str) -> set[str]:
    """Every name a link into the slices under `root` may use: a slice's file name and topic, and a shared slice's without its class."""
    found: set[str] = set()
    for _dir, _dirs, files in os.walk(root):
        for name in files:
            if not name.endswith(".md") or name == "INDEX.md":
                continue
            stem = name.removesuffix(".md")
            found.add(stem)
            # An unsplit class file is named for its class (targets.written_stem); the topic is what a link names.
            try:
                with open(os.path.join(_dir, name), encoding="utf-8") as fh:
                    head = fh.read(4096)
            except (OSError, UnicodeDecodeError):
                head = ""
            topic = re.match(r'---\n(?:.*\n)*?topic: "?([^"\n]+)"?\n', head)
            if topic:
                found.add(topic.group(1))
            if stem.startswith(CLASS_PREFIX):
                found.add(stem.split("-", 1)[1])
    return found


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


def unresolved_links(files: list[str], bases: list[str], fabric_root: str, project_root: str, other_roots: list[str],
                     undrained: set[str]) -> list[dict[str, str]]:
    """One row per link or References topic of `files` (slices, named as the report names them) that no corpus its reader
    has answers, and per bare ADR-NNN whose record the slice's repository lacks (why "no such record"): {slice, heading, target, why, in}. `bases` are what a file's name is relative to. `project_root` is the project's `.agent-fabric/memory`; a file under
    the operator's memory (`roots.memory_dir(engine=fabric_root)`) is a field slice."""
    fabric = names_in(roots.memory_dir(engine=fabric_root))
    project = names_in(project_root) if os.path.isdir(project_root) else set()
    elsewhere: set[str] = set()
    for root in other_roots:
        if os.path.isdir(root):
            elsewhere |= names_in(root)
    field_adrs = adr.record_numbers(roots.adr_dir(engine=fabric_root)) | adr.record_numbers(roots.engine_adr_dir(engine=fabric_root))
    # `project_root` is <tree>/.agent-fabric/memory: the records of the project's own repository sit two levels above it,
    # never another project's same number.
    # An empty root names no tree: roots.adr_dir(root="") would read docs/adr of the current directory.
    project_adrs = adr.record_numbers(roots.adr_dir(root=os.path.dirname(os.path.dirname(project_root)))) if project_root else set()
    # The fabric's own project slices live in the fabric repository, whose records include its operator tree, as the field's do.
    fabric_project = bool(project_root) and os.path.realpath(os.path.dirname(os.path.dirname(project_root))) == os.path.realpath(fabric_root)
    rows: list[dict[str, str]] = []
    for rel in sorted(set(files)):
        if not rel.endswith(".md") or os.path.basename(rel) == "INDEX.md":
            continue
        path = next((p for p in (os.path.join(b, rel) for b in bases) if os.path.isfile(p)), None)
        if path is None:
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError):
            continue
        is_field = os.path.abspath(path).startswith(os.path.abspath(roots.memory_dir(engine=fabric_root)) + os.sep)
        reads = fabric if is_field else fabric | project
        unreachable = (project | elsewhere) if is_field else elsewhere
        records = field_adrs if is_field or fabric_project else project_adrs
        for heading, target, source in links_of(text):
            if source == "references":
                if PR_ENTRY_RE.fullmatch(target) or PATH_ENTRY_RE.fullmatch(target):
                    continue
                cited = ADR_ENTRY_RE.fullmatch(target)
                if cited:
                    if cited.group(1) not in records:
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
