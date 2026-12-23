"""tools/fabric/assembler/core.py — the layout, the constants, provenance, frontmatter and hygiene; the drain's Run.
A part of tools/fabric/assemble.py, whose docstring is the contract."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import hashlib
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, TypedDict


_spec = importlib.util.spec_from_file_location(
    "fabric_layout", os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "layout.py"))


layout = importlib.util.module_from_spec(_spec)


_spec.loader.exec_module(layout)


_wc_spec = importlib.util.spec_from_file_location(
    "fabric_workingcopy", os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "workingcopy.py"))


workingcopy = importlib.util.module_from_spec(_wc_spec)


_wc_spec.loader.exec_module(workingcopy)


TIER1 = {"charter", "workflow", "index"}


DEFAULT_SLICE_BUDGET_TOKENS = 1800


UNKNOWN_ORIGIN = "unknown"  # the group of an oversized claim whose evidence names no login
UNKNOWN_HOST = "unknown"   # what an origin row that names no host is given: a placeholder, never a host a writer may be recorded at (drain_writers.UNKNOWN_HOST, review_coverage.UNKNOWN_HOST: test_drain_writers_held pins the three equal)
CHARS_PER_TOKEN = 4  # rough, and only used to decide when to split a slice


CLASS_FILES = {
    "domain": "domain",
    "solution": "solution",
    "intersection": "intersection",
    "rationale": "rationale",
    "workflow": "workflow",
    "threads": "threads",
}


# Hygiene: the generic patterns live in layout.load_hygiene_patterns; a
# project's own (deployment names, sibling projects — that project's to
# keep) come from its working copy's .agent-fabric/hygiene.json, loaded
# once the project is known (intake.open_layout), in place: every part
# reads this one list.
BANNED_PATTERNS: list = []
# The same lists for a slice of this project's own (its classes and its
# shared/): a name its hygiene.json marks "scope": "others" is its own to
# say there, and withheld everywhere else (the owner, 2026-10-05); one
# another project marks "scope": "own" is absent from this view (the owner, 2026-11-19).
PROJECT_PATTERNS: list = []
# The "own" entries of the project a re-homed claim was read under, and no others: they follow the claim into the control plane's
# memory (fabric-coordinator, 2026-11-26, j1012) and are applied to the claim alone (its text fields and citations), in screen_hygiene. Not folded into
# PROJECT_PATTERNS, which write_slice applies to a whole slice body, the control plane's own sections already on disk included.
CARRIED_PATTERNS: list = []


def store_error(hr: dict) -> str | None:
    """Why a harvest report's "store" is not its own, or None. A store is
    the harvesting account's: agent@host, or agent@host#<name> for a second
    store of it. Any other value would set another account's watermark, and
    its unread memories would be skipped by its next drain, unsaid."""
    store = hr.get("store")
    if store is None:
        return None
    own = f"{hr.get('agent') or 'unattributed'}@{hr.get('host') or 'unknown'}"
    if not isinstance(store, str) or not (store == own or store.startswith(own + "#")):
        return f"harvest-report.json names the store {store!r}, not one of {own}'s"
    return None


def patterns_for(klass: str) -> list:
    """The patterns a slice of `klass` is held to: the project's own set
    for a project class, every pattern for a fabric one (domain)."""
    return PROJECT_PATTERNS if klass in layout.PROJECT_CLASSES else BANNED_PATTERNS


def claim_patterns(klass: str) -> list:
    """patterns_for(klass), plus for a project class the entries a re-homed claim carries with it; only screen_hygiene screens a claim."""
    return patterns_for(klass) + (CARRIED_PATTERNS if klass in layout.PROJECT_CLASSES else [])


# Italian function words that would not appear in ordinary English prose.
ITALIAN_MARKERS = re.compile(
    r"(?<![a-z])(perch[eé]|per[oò]|quindi|anche|questo|questa|quello|quella|"
    r"dovrebbe|bisogna|abbiamo|siamo|sono|essere|fare|molto|senza|dopo|prima di|"
    r"nella|nelle|negli|dello|della|delle|degli)(?![a-z])",
    re.I,
)


_SCRATCHPAD = re.compile(r"(?:^|/)scratchpad/")


_SESSION_TEMP = re.compile(r"^/?tmp/")


def normalize_artifact(kind: str, value: str) -> str:
    """Rewrite a `files` reference into one that still resolves later.

    The crossref index earns its keep by outliving the observation
    buffer: ADRs, PRs, commits and migrations resolve against git and
    GitHub, so an entry stays answerable long after the session that
    recorded it is gone. A path into a session's scratchpad resolves
    against nothing. It names a directory that belongs to ONE session
    on ONE machine — `/tmp/claude-1000/<clone>/<session-uuid>/...` —
    and is already dead by the time anyone reads the index, while
    still looking like a file someone could open.

    Such references are collapsed to a `scratch:` pseudo-path. That
    keeps the provenance fact worth keeping (this knowledge came from
    a throwaway probe, not from tracked code, so there is no source to
    go read) while dropping the session identity that made it a lie.
    Non-`files` kinds pass through untouched.

    TWO THINGS THIS DELIBERATELY DOES NOT DO, each found by review:

    A `scratchpad/` segment is ephemeral only UNDER a session-temp
    root. `docs/scratchpad/decision.md` is a tracked file someone can
    open, and rewriting it to `scratch:decision.md` would delete a
    valid repository path from the citation graph — the opposite of
    what this exists for. The temp root is checked FIRST, and a path
    that is not under one is returned untouched whatever it is named.

    And two dead paths that share a basename are not the same
    artifact. `/tmp/run-a/probe.cs` and `/tmp/run-b/probe.cs` both
    reduced to `scratch:probe.cs`, so the assembler merged their
    observation and slice lists into one node and conflated unrelated
    provenance. A short digest of the ORIGINAL path distinguishes them
    and stays stable across drains — without reintroducing the session
    identity, which is the thing being dropped.
    """
    if kind != "files":
        return value
    if not _SESSION_TEMP.match(value):
        # Tracked, whatever it is called. A `scratchpad/` segment under
        # the repo is a real directory with real files in it.
        return value
    match = _SCRATCHPAD.search(value)
    tail = value[match.end():] if match else value.rsplit("/", 1)[-1]
    # Distinguishes same-named artifacts; says nothing about where they
    # were, which is the point.
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:8]
    return f"scratch:{tail}#{digest}"


# A role id, as identities/schemas/claims.schema.json gives it: what the
# assembler joins into a path (layout.domain_dir, project_dir), so it is
# held to it wherever it comes from — a claims file's role, a claim's
# shared_with, the project's taxonomy — before anything is written
# (#100's review, 2).
ROLE_ID = re.compile(r"[a-z][a-z0-9-]*")


def role_id_error(role: Any) -> str | None:
    """Why `role` is no role id, or None."""
    if not isinstance(role, str) or not ROLE_ID.fullmatch(role):
        return f"{role!r} is not a role id ({ROLE_ID.pattern})"
    return None


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return slug or "general"


# A YAML scalar that LOOKS like a number, bool or null is read back as one.
# Content hashes are hex, so roughly one in every few thousand is all digits
# plus an `e` — `23258632804400e6` parses as 2.3e+19 and the hash is gone.
# That is not hypothetical: it reached a committed slice and the lint caught
# it as "derived_from/0 is not of type 'string'".
YAML_AMBIGUOUS = re.compile(
    r"""(?xi)
    ^(?:
        [-+]?(?:\d[\d_]*)                      # int
      | [-+]?(?:\d[\d_]*)?\.\d*(?:[eE][-+]?\d+)?   # float, .5, 1.5e3
      | [-+]?(?:\d[\d_]*)(?:[eE][-+]?\d+)      # 1e6, and hex hashes shaped like it
      | 0[bo][0-7_01]+ | 0x[0-9a-f_]+           # other integer bases
      | [-+]?\.(?:inf|nan)
      | true|false|yes|no|on|off|y|n
      | null|~
    )$"""
)


def yaml_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    if (
        re.search(r"[:#\-\[\]{}&*!|>'\"%@`]", text)
        or re.search(r"[\n\r\t]", text)
        or text.strip() != text
        or text == ""
        or YAML_AMBIGUOUS.fullmatch(text)
    ):
        return json.dumps(text, ensure_ascii=False)
    return text


# An origin record says who produced the evidence and where. New records
# name the AGENT (the Linux login) with host, project and working copy;
# records written by the old clone-bound system name a `clone_id` and are
# preserved verbatim as historical provenance. Rendered in this key order.
ORIGIN_KEYS = ("agent", "clone_id", "host", "project", "working_copy")


# The drain's dict records, typed where the type carries behaviour (option
# B, j28: no checker). NotRequired is read as required under `from
# __future__ import annotations`, so each optional key sits in a
# total=False subclass. tests/test_types.py holds every one of them, as an
# assemble run builds it, to its keys.
# The functional form: `class` is a keyword, so no class body can name it.
_ClaimKeys = TypedDict("_ClaimKeys", {  # identities/schemas/claims.schema.json's required fields
    "class": str, "topic": str, "body": str, "evidence": list[str]})


class Claim(_ClaimKeys, total=False):
    """One claim of a claims file (the schema's fields), and the keys the
    drain adds in memory and never writes: `_role`, the claims file's role,
    `_retire`, the headings a retitling supersede retires, `_inferred_target`,
    set when the drain (an owner's supersede, the same-agent rule) and not the
    author named the `merge_target`, and `_body_as_written`, the body before the
    drain pointed its links at renamed topics (set only when it did)."""
    title: str
    citations: dict[str, list[str]]
    knowledge_scope: str
    merge_target: str
    shared_with: list[str]
    observed_at: str
    _role: str
    _retire: list[str]
    _inferred_target: bool
    _body_as_written: str


class _OriginKeys(TypedDict):
    host: str


class Origin(_OriginKeys, total=False):
    """Who produced a piece of evidence, and where: the agent (with the
    project and working copy when the row names them), or an older row's
    clone_id."""
    agent: str
    project: str
    working_copy: str
    clone_id: str


class ClassPlanEntry(TypedDict):
    """How one role's class is laid out this run: split into a directory of
    topic files, and which topic, if any, the flat `<class>.md` holds."""
    split: bool
    flat_topic: str | None


# One line of a role's INDEX.md: the slice's path, its cue, its class.
IndexEntry = TypedDict("IndexEntry", {"path": str, "description": str, "class": str})


def origin_of_row(row: dict[str, Any]) -> Origin:
    """The origin record for one observation row."""
    if row.get("agent") or "clone_id" not in row:
        origin = {"agent": row.get("agent") or "unresolved", "host": row.get("host") or UNKNOWN_HOST}
        for key in ("project", "working_copy"):
            if row.get(key):
                origin[key] = str(row[key])
        return origin
    return {"clone_id": row.get("clone_id") or "unresolved", "host": row.get("host") or UNKNOWN_HOST}


def origin_key(origin: dict[str, Any]) -> tuple:
    return tuple(sorted((k, str(v)) for k, v in origin.items() if v is not None))


def render_origin(item: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for key in ORIGIN_KEYS:
        if item.get(key) is None:
            continue
        prefix = "  - " if not lines else "    "
        lines.append(f"{prefix}{key}: {yaml_scalar(str(item[key]))}")
    return lines


# The one field a run moves on a file whose content did not change: a slice's and INDEX's `distilled_at`, crossref.json's `generated_at`.
_STAMP_LINE = re.compile(r'(?m)^(?:distilled_at: .*|  "generated_at": .*)$')


def _without_stamp(path: str, text: str) -> str:
    """A markdown file's stamp is a frontmatter line: a body line that quotes one is content, never skipped."""
    if not path.endswith(".md"):
        return _STAMP_LINE.sub("", text)
    m = re.match(r"^---\n.*?\n---\n", text, re.S)
    cut = m.end() if m else 0
    return _STAMP_LINE.sub("", text[:cut]) + text[cut:]


def write_unless_stamp_only(run: "Run", path: str, text: str) -> bool:
    """Write `text` to `path` unless the file holds the same text but for its stamp line; True when written. A file left alone keeps
    its earlier stamp and is recorded in run.unchanged, so the report does not list it (j1258)."""
    try:
        with open(path, encoding="utf-8") as fh:
            old = fh.read()
    except FileNotFoundError:
        old = None
    if old is not None and _without_stamp(path, old) == _without_stamp(path, text):
        # A path this run changed for real (a retire rewrote it, a part moved into it) is written, so it carries this
        # run's stamp as it did before the rule: what is on disk is not the pre-run file.
        if path in run.written and path not in run.unchanged:
            pass
        else:
            run.unchanged.add(path)
            return False
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    run.unchanged.discard(path)
    return True


def files_changed(run: "Run") -> list[str]:
    return [p for p in run.written if p not in run.unchanged]


def render_frontmatter(meta: dict[str, Any]) -> str:
    lines = ["---"]
    for key in ("role", "class", "topic", "description", "tier", "knowledge_scope",
                "shared_with", "token_budget", "corpus", "distilled_at",
                "collisions", "origin", "derived_from"):
        if key not in meta:
            continue
        value = meta[key]
        if isinstance(value, list):
            if not value:
                continue
            if key == "origin":
                lines.append(f"{key}:")
                for item in value:
                    lines.extend(render_origin(item))
            else:
                lines.append(f"{key}:")
                for item in value:
                    lines.append(f"  - {yaml_scalar(item)}")
        else:
            lines.append(f"{key}: {yaml_scalar(value)}")
    lines.append("---")
    return "\n".join(lines)


REDACTED = "[redacted]"


def hygiene_check(text: str, where: str, patterns: list | None = None) -> list[str]:
    problems = []
    for pattern, label, _refer_as in (BANNED_PATTERNS if patterns is None else patterns):
        # The label and the place, never the hit: the note lands on stderr
        # and in the committed drain report, and the hit is what must not.
        if pattern.search(text):
            problems.append(f"{where}: {label}")
    italian = ITALIAN_MARKERS.findall(text)
    if len(set(w.lower() for w in italian)) >= 3:
        problems.append(f"{where}: reads as non-English (markers: {sorted(set(italian))[:5]})")
    return problems


def hygiene_substitute(text: str, where: str, patterns: list | None = None) -> tuple[str, list[str]]:
    """Replace every banned hit: with the entry's refer_as (a person becomes
    "the CEO"), else with "[redacted]" (a secret, a deployment's name).
    The knowledge stays; what must not travel does not (decided
    2026-09-16: substitute in place rather than refuse the claim). Every
    substitution is named, so the memory's owner fixes the source."""
    notes: list[str] = []
    for pattern, label, refer_as in (BANNED_PATTERNS if patterns is None else patterns):
        replacement = refer_as or REDACTED
        def sub(m, label=label, replacement=replacement):
            notes.append(f"{where}: {label} -> {replacement!r}")   # never the withheld text
            # "the CEO" opens a sentence as "The CEO".
            before = text[:m.start()].rstrip()
            if not before or before[-1] in ".!?:" or text[:m.start()].endswith("\n\n") or before.endswith("#"):
                return replacement[:1].upper() + replacement[1:]
            return replacement
        text = pattern.sub(sub, text)
    return text, notes


OPERATOR_KEY_PREFIX = "operator/"
# The fabric directories that sat at the engine's root as symlinks into operator/ (move-plan step B): a drain report
# committed before that names a slice `memory/domains/...`, and it keeps resolving once no shim stands there.
_MOVED_KEY_DIRS = ("memory/domains/", "memory/shared/", "memory/agents/")


def operator_outside_engine() -> str | None:
    """The operator's tree when it lies outside FABRIC_ROOT (AGENT_FABRIC_OPERATOR naming another repository: ADR-045 step D),
    else None: inside it or equal to it, a path under the operator is already one under FABRIC_ROOT."""
    engine = os.path.abspath(layout.FABRIC_ROOT)
    operator = os.path.abspath(layout.roots.operator_root())
    return None if os.path.commonpath([operator, engine]) == engine else operator


def report_places(rel: str) -> list[tuple[str, str, str]]:
    """Where a drain-report key may live, in the order to look: (full path, the root it is relative to, the key prefix
    that root's files carry). Keys are the fabric's own spelling and do not change with where the operator's tree is: a
    file of an outside operator is keyed `operator/<its path>` as the default layout keys it, and the pre-`operator/`
    spelling of a moved directory resolves into the same tree."""
    places: list[tuple[str, str, str]] = []
    operator = operator_outside_engine()
    if operator:
        if rel == OPERATOR_KEY_PREFIX.rstrip("/") or rel.startswith(OPERATOR_KEY_PREFIX):
            places.append((os.path.join(operator, rel[len(OPERATOR_KEY_PREFIX):]), operator, OPERATOR_KEY_PREFIX))
        elif any((rel + "/").startswith(d) for d in _MOVED_KEY_DIRS):
            places.append((os.path.join(operator, rel), operator, OPERATOR_KEY_PREFIX))
    engine = os.path.abspath(layout.FABRIC_ROOT)
    places.append((os.path.join(engine, rel), engine, ""))
    return places


def report_candidates(project: str, rel: str) -> list[tuple[str, str, str]]:
    """Where a report key may live, in the order to look: (full path, the root it is relative to, that root's key prefix).
    A project's own `.agent-fabric/` file is its working copy's alone. Any other key is looked for in an operator tree
    outside the engine first (a key that names it), then in the working copy, then in the engine. The order matters
    for the fabric's own project, whose working copy is the engine: its stale operator/ must not answer before the
    operator's tree does."""
    wc = layout.working_copy_for(project)
    own = [(os.path.join(wc, rel), wc, "")] if wc else []
    # A slice's logical name is the corpus's wherever its files are (ADR-075 §5 rule 4); the root of a corpus the operator
    # holds is the corpus itself, with the logical prefix, so report_canonical keys a file found there as it was named.
    corpus = layout.corpus_file(project, rel)
    if corpus is not None:
        return [(corpus, layout.corpus_file(project, layout.CORPUS_KEY), layout.CORPUS_KEY + "/")]
    if rel.startswith(".agent-fabric/"):
        return own
    places = report_places(rel)
    outside = [p for p in places if p[2]]
    engine = [p for p in places if not p[2]]
    return outside + own + engine


def report_files(project: str, rel: str) -> list[str]:
    """Every full path a report key may denote: what a caller walks to find the first file."""
    return [p[0] for p in report_candidates(project, rel)]


def report_rel(path: str, project: str | None) -> str:
    """A path as the drain report and its stderr name it: relative to the
    project's working copy for a project file, to the fabric root for a
    fabric file, and `operator/<path>` for a file of an operator tree outside the fabric root
    (the key it has when that tree is the root's operator/). The report is committed into the project, and an
    absolute path pinned the directory one coordinator happened to drain
    in (a scratch checkout) into a file every clone reads."""
    path = os.path.abspath(path)
    # Before the operator's prefix: a corpus the operator holds lies in its tree, and its slices keep their logical name.
    key = layout.corpus_key(path, project)
    if key is not None:
        return key
    wc = layout.working_copy_for(project) if project else None
    wc = os.path.abspath(wc) if wc else None
    operator = operator_outside_engine()
    if operator and os.path.commonpath([path, operator]) == operator:
        # The project's own `.agent-fabric/` stays the working copy's even when that working copy is the operator's tree.
        own = wc and os.path.commonpath([path, wc]) == wc and os.path.relpath(path, wc).startswith(".agent-fabric")
        if not own:
            return os.path.normpath(os.path.join(OPERATOR_KEY_PREFIX, os.path.relpath(path, operator)))
    for base in ([wc] if wc else []) + [os.path.abspath(layout.FABRIC_ROOT)]:
        if os.path.commonpath([path, base]) == base:
            return os.path.relpath(path, base)
    return os.path.basename(path)


DESCRIPTION_MAX = 240  # identities/schemas/role-template.schema.json


@dataclass
class Run:
    """What one drain carries from phase to phase: what main() once held in
    its locals, read and written by the phases in main()'s order."""
    args: argparse.Namespace
    project: str
    references: dict[str, Any] = field(default_factory=dict)
    origins: dict[str, Origin] = field(default_factory=dict)
    all_claims: dict[str, list[Claim]] = field(default_factory=dict)
    telemetry: dict[str, Any] = field(default_factory=dict)
    shared: dict[tuple[str, str], list[Claim]] = field(default_factory=lambda: defaultdict(list))
    per_role: dict[str, dict[tuple[str, str], list[Claim]]] = field(
        default_factory=lambda: defaultdict(lambda: defaultdict(list)))
    shared_owners: dict[tuple[str, str], set[str]] = field(default_factory=lambda: defaultdict(set))
    # Roles this project does not bind that own a written shared slice: still in its shared_with, left out of the role indexes.
    # By role, not by slice: a merge_target moves a claim to another topic and carries its owners with it.
    unindexed_owners: set[str] = field(default_factory=set)
    rejected_hygiene: list[str] = field(default_factory=list)
    redactions: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    oversized: list[str] = field(default_factory=list)
    # The same claims as `oversized`, as records the report groups by origin login (report.oversized_by_origin).
    oversized_details: list[dict[str, Any]] = field(default_factory=list)
    # Every claim this run wrote, whatever its size, by the identity an oversized detail carries: the same-stamp merge replaces
    # the earlier run's detail of each (ADR-050 rule 3's one-run-is-the-truth, for the over-budget entries).
    claims_assembled: list[dict[str, Any]] = field(default_factory=list)
    migrated: list[str] = field(default_factory=list)
    decisions: dict[str, str] = field(default_factory=dict)
    class_plan: dict[tuple[str, str], ClassPlanEntry] = field(default_factory=dict)
    arrived: dict[tuple[str | None, str], set[str]] = field(default_factory=lambda: defaultdict(set))
    ambiguous_targets: list[str] = field(default_factory=list)
    unresolved_targets: list[str] = field(default_factory=list)
    # A claim whose text is the section a correction of the same run replaces: the correction's predecessor, harvested
    # again. Not written; each entry names its memory and the correcting memory so the author can update or delete it.
    superseded_harvests: list[str] = field(default_factory=list)
    # The same claims as `superseded_harvests`, as records a reader can match to a file in an agent's home: one per owner and memory text,
    # {memory, agent, host, content_hash, slice, heading, stamp (the earliest drain that named it), merge_target (when the claim named one)}. The report carries them past the next drain (report.carry_obsolete).
    obsolete_memories: list[dict[str, str]] = field(default_factory=list)
    # (agent, host, memory name) -> the content hashes of that memory this run read: a memory read again under another hash
    # was updated by its author, which ends its obsolete row.
    seen_memories: dict[tuple[str, str, str], set[str]] = field(default_factory=lambda: defaultdict(set))
    # content hash -> the merge_targets ("" for none) of the claims this run read it under. The hash covers name and body only, so an author
    # who adds or changes a merge_target (a revert of the replacing section) leaves the hash alone: the target is what tells that apart.
    seen_targets: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    # A claim written under a heading an earlier correction replaced: a revert, or other text than the replaced section's (j82).
    reharvested_replaced: list[str] = field(default_factory=list)
    applied_decisions: list[dict[str, str]] = field(default_factory=list)
    # The owner's drops of this run, one per claim key (`<slice>#<heading>@<evidence>`): what the report carries past the
    # drain so an older memory a full harvest reads again is not asked about a second time (report.carry_dropped).
    dropped_collisions: list[dict[str, str]] = field(default_factory=list)
    # The claim keys this run's owner decisions (supersede, keep-both) applied to: the only thing that ends a carried drop.
    decided_claims: set[str] = field(default_factory=set)
    # ADR-050 rule 11: each section a retitle retires, one entry per old heading, so the report says what changed without stderr.
    retitles: list[dict[str, str]] = field(default_factory=list)
    # ADR-050 rule 11 (A 2026-12-11): the sections of another topic that one memory's evidence, arriving under a new topic, replaces.
    # {role, klass, topic (the old one), headings, evidence, agent, slice}; the writer removes them once the class's layout is in place.
    cross_rewrites: list[dict[str, Any]] = field(default_factory=list)
    # `<role>` and `<class>:<topic>` of each slice that rewrite emptied: the role's crossref carries old slice ids forward unchecked,
    # and one of a removed file would name a topic that no longer exists. `cross_notes` is what stderr says of each removal.
    emptied_slices: set[tuple[str, str]] = field(default_factory=set)
    cross_notes: list[str] = field(default_factory=list)
    written: list[str] = field(default_factory=list)
    # Paths in `written` whose text this run did not change but for its stamp (write_unless_stamp_only left them alone). They
    # stay in `written` because the writer's predicates read "this part is part of the run"; only the report's `files`, its
    # counts and its link check leave them out (files_changed).
    unchanged: set[str] = field(default_factory=set)
    retired_in: list[str] = field(default_factory=list)   # sibling parts a supersede touched: path, section, rewritten|removed
    # ADR-050 rule 3: who last wrote each section this run touched, "<slice as the report names it>#<heading>" ->
    # {agent, host, observed}: what routes a flag to the agent that knows the section (memory_flags.route).
    section_writers: dict[str, dict[str, str]] = field(default_factory=dict)
    section_writers_gone: list[str] = field(default_factory=list)   # headings that left a slice this run: their writers go
    section_moves: dict[str, str] = field(default_factory=dict)     # slice moved this run, as the report names it: old path -> new
    # The moves the re-home pass made in the control plane's own corpus (its Run's section_moves): the horizon state of that
    # corpus is re-keyed by them, not by this project's.
    rehomed_moves: dict[str, str] = field(default_factory=dict)
    applied_corrections: list[dict[str, Any]] = field(default_factory=list)
    # Each section a claim's merge_target replaced under another heading, (claim key, file written, replaced heading): what
    # shapes.verify_replacements looks for in the files afterwards.
    replacements: list[tuple[str, str, str]] = field(default_factory=list)
    # Each text a replacement took out (j82), {"home", "heading", "key"}: what later passes over the drain's bundles must not write
    # back. `home` is the class's files as the report names them (report_home), not a slice, which a split or a move renames.
    replaced_sections: list[dict[str, str]] = field(default_factory=list)
    index_entries: dict[str, list[IndexEntry]] = field(default_factory=lambda: defaultdict(list))
    clipped_descriptions: list[str] = field(default_factory=list)
    # A role whose crossref this run writes with an empty index. Said, not
    # just written: harvest_memory.py emits an empty references.json (memories
    # cite each other by name, not by git object), so every memory drain
    # writes an empty graph, and a file that exists reads as one that answers.
    empty_crossrefs: list[str] = field(default_factory=list)
    shared_index: dict[str, list[IndexEntry]] = field(default_factory=lambda: defaultdict(list))
    owning_roles: list[str] = field(default_factory=list)
    # --hold: the slices held back from this drain ("<role>/<class>:<topic>",
    # "shared/<class>:<topic>"), and every file they have or would have, as
    # the report names it: what the report must not count as this drain's.
    held_back: list[str] = field(default_factory=list)
    # A flat class file moved into its directory this run, by (role, class):
    # its new name, deduplicated against the drain's other topics.
    moved_flat: dict[tuple[str, str], str] = field(default_factory=dict)
    # The links to point in sections already on disk, as (role or None for shared, directories, memory name -> file stem): recorded while targets
    # resolve and applied once the collision pre-pass has passed, since a refused run writes nothing.
    disk_links: list[tuple[str | None, list[str], dict[str, str]]] = field(default_factory=list)
    # The roles the project's taxonomy binds whose domain holds slices:
    # read before anything is written, since an unreadable taxonomy refuses.
    bound_roles: set[str] = field(default_factory=set)
    held_files: set[str] = field(default_factory=set)
    # The unbound authors of a shared slice some bound role co-owns (note_unbound_owners): one left with nothing to write is no owner of
    # this drain, and gets no project directory, index or crossref (assemble.main).
    unbound_held_roles: set[str] = field(default_factory=set)
    # The claims re-homed to the control plane's own corpus because their role is not one the project's taxonomy binds
    # (assemble.rehome, from the claims the control plane's pass screened): {slice, role, class, topic, title, from_project, to_project,
    # source}, and the files that pass wrote, as the report names them. A role other than fabric-coordinator is refused, so only that role appears here.
    rehomed: list[dict[str, Any]] = field(default_factory=list)
    rehomed_files: list[str] = field(default_factory=list)
    retired_copies: list[str] = field(default_factory=list)   # a re-homed role's earlier project copy removed: dir, file count
    # The anchors a claim brought that did not resolve, kept out for the corpus's that does (anchorkeep): {slice, heading,
    # dropped, kept, agent, host, memory}, the author named so the memory can be repaired.
    anchors_kept: list[dict[str, Any]] = field(default_factory=list)
    # A resolving corpus anchor the claim dropped for one that cannot be looked at (no checkout), both written: {slice, heading,
    # lost, gained, agent, host, memory}.
    anchors_lost: list[dict[str, Any]] = field(default_factory=list)
    # The claim titles one_line changed: {slice, breaks, title}. A decoded break is text the title stood for (a YAML `\n` the author
    # meant as the two characters), so the change is told, not silent; the title is the one written, never the text before hygiene.
    titles_one_lined: list[dict[str, Any]] = field(default_factory=list)
    # The evidence a held claim stands on, and when each memory was written
    # (the observation's created_at_epoch, seconds): the store's mark stays
    # below the oldest, so the hold is drained again once released.
    held_evidence: set[str] = field(default_factory=set)
    evidence_epoch: dict[str, Any] = field(default_factory=dict)


# Every break str.splitlines() makes, which is what a reader of the INDEX line by line sees.
LINE_BREAK_RE = re.compile(r"\s*[\n\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029]+\s*")


def one_line(text: str) -> str:
    """`text` with each line break (and the spaces around it) made one space. A title or description is one line wherever it
    is written: a heading is a line and so is an INDEX entry, and a YAML escape in a memory's description (`\\n`) is a break
    once decoded, which cut the entry and split the heading (drain of 2026-11-08). Only breaks are touched,
    so a heading that holds a double space keeps it and stays the heading the corpus already has."""
    return LINE_BREAK_RE.sub(" ", text)


def bound_role_ids(project: str) -> set[str] | None:
    """The role ids the project's taxonomy binds, None when it has no taxonomy. A taxonomy that exists and cannot be
    read stops the drain, as a broken hygiene list does: a skipped one would quietly bind nothing."""
    path = layout.project_taxonomy_path(project)
    if not path:
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            tax = json.load(fh)
    except (OSError, ValueError) as exc:
        sys.exit(f"assemble: {path}: the project's taxonomy cannot be read ({exc})")
    roles = tax.get("roles") if isinstance(tax, dict) else None
    if not isinstance(roles, list):
        sys.exit(f"assemble: {path}: the project's taxonomy has no roles list")
    bound: set[str] = set()
    for r in roles:
        if not isinstance(r, dict):
            sys.exit(f"assemble: {path}: the project's taxonomy binds {r!r}, not a role entry with an id")
        why = role_id_error(r.get("id"))
        if why:
            sys.exit(f"assemble: {path}: the project's taxonomy binds {why}")
        bound.add(r["id"])
    return bound


def base_for(run: Run, role: str, klass: str) -> str:
    """The directory a slice of `klass` for `role` lives in."""
    return layout.class_home(klass, role, run.project)


def in_report(run: Run, path: str) -> str:
    return report_rel(path, run.project)


def owners_of(run: Run, claim: dict[str, Any]) -> list[tuple[str, str, str]]:
    """(agent, host, content_hash) of each memory file behind a claim. An origin the harvest could not attribute is left out:
    a row naming "unresolved" would tell no one whose memory it is."""
    found = []
    for h in claim.get("evidence") or []:
        o = run.origins.get(h) or {}
        if o.get("agent") and o["agent"] != "unresolved":
            found.append((o["agent"], o.get("host") or UNKNOWN_HOST, h))
    return found


def memory_ref(run: Run, claim: dict[str, Any]) -> str:
    """The memory as a report row names it: `'name' (agent@host)`, so whoever reads the row knows whose file it is."""
    owners = sorted({f"{a}@{h}" for a, h, _ in owners_of(run, claim)})
    return f"{claim['topic']!r} ({', '.join(owners) if owners else 'owner unknown'})"


def note_superseded(run: Run, claim: dict[str, Any], slice_key: str, heading: str, note: str) -> None:
    """One `superseded_harvests` row and the record that lets an agent be shown its own obsolete memory (fabric-status)."""
    run.superseded_harvests.append(note)
    for agent, host, h in owners_of(run, claim):
        target = claim["merge_target"].strip() if isinstance(claim.get("merge_target"), str) else ""
        run.obsolete_memories.append({"memory": claim["topic"], "agent": agent, "host": host, "content_hash": h,
                                      "slice": slice_key, "heading": heading, "stamp": run.args.stamp,
                                      **({"merge_target": target} if target else {})})


CARRIED_DROP = "carried-drop"   # the `rule` of a collision decision that applied an earlier drain's drop
DROPPED_KEYS = ("key", "slice", "stamp", "agent", "memory")


def dropped_rows(value: Any) -> list[dict[str, str]]:
    """The valid rows of a report's `dropped_collisions`: the one reader of both the pre-pass (which honours them) and the
    report (which carries them), so a row one honours is a row the other keeps. A value that is no list raises ValueError;
    a row that is not the record's shape is left out, never guessed at."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"dropped_collisions is a {type(value).__name__}, not a list")
    return [{k: row[k] for k in DROPPED_KEYS} for row in value
            if isinstance(row, dict) and all(isinstance(row.get(k), str) and row[k] for k in DROPPED_KEYS)]


def oversized_note(detail: dict[str, Any]) -> str:
    """The `oversized_claims` line of an `oversized_claim_details` record: one text, so the two lists cannot disagree."""
    return (f"{detail['slice']}: one claim is ~{detail['tokens']} tokens, "
            f"over the {detail['budget']} budget; split the memory it came from")
