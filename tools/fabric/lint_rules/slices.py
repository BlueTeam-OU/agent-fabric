"""tools/fabric/lint_rules/slices.py — the slice walk: every knowledge slice judged, and the flat-file against directory rule.
A part of tools/fabric/lint.py, the entry point."""
from __future__ import annotations

import os
import re
from collections import defaultdict
from typing import Any

from .base import FRONTMATTER_RE, PAYLOAD_DIRS, layout
from .docs import ITALIAN_MARKERS, PROJECT_PATTERNS, carried_patterns, hygiene_findings, parse_frontmatter
from .prompts import (
    WARNINGS,
    BUDGET_TOKENS,
    BUDGET_TOLERANCE,
    CHARS_PER_TOKEN,
    LOCALE_DIRNAME,
    TIER1_BUDGET_TOKENS,
    _is_mostly_non_latin,
)
from .schema import validate_json


CLASS_DIRS = ("domain", "solution", "intersection", "rationale", "workflow", "threads")


def origin_projects(meta: dict[str, Any]) -> set[str]:
    """The projects a slice's claims were read under, from its origin records (assembler/core.py origin_of_row)."""
    origins = meta.get("origin")
    return {str(o["project"]) for o in origins if isinstance(o, dict) and o.get("project")} if isinstance(origins, list) else set()


def lint_slices(base: str, where_prefix: str, template_schema: dict[str, Any] | None,
                findings: list[str], shared_owner_count: dict[str, set[str]],
                descriptions: dict[str, str], project: str | None = None) -> list[str]:
    """Judge every slice under `base`; return their paths as an index links
    them (relative to the fabric root, or to the project's working copy
    when `project` names one whose memory lives in its repository)."""
    slices: list[str] = []
    if not os.path.isdir(base):
        return slices
    # One memory's evidence is one claim: two slices of one role and class carrying one derived_from set are the same
    # memory landed twice (ADR-050 rule 11, A 2026-12-11: a 2026-12-07 drain wrote one under a
    # redacted and an unredacted topic). Exact sets only: a topic's budget parts and a multi-claim topic share ids
    # without being one memory (8 such pairs measured over every corpus, none a duplicate).
    by_evidence: dict[tuple[Any, frozenset[str]], list[str]] = defaultdict(list)
    for dirpath, dirnames, filenames in os.walk(base):
        # Payload is exempt only at the ROOT of a role identity directory:
        # `identities/roles/<role>/skills/`. A `skills/` nested anywhere
        # else is a directory of slices like any other.
        if dirpath == base and where_prefix.startswith("identities/"):
            dirnames[:] = [d for d in dirnames if d not in PAYLOAD_DIRS and d != LOCALE_DIRNAME]
        for filename in sorted(filenames):
            # README.md is documentation of a directory, never a slice.
            if not filename.endswith(".md") or filename in ("INDEX.md", "README.md"):
                continue
            full = os.path.join(dirpath, filename)
            rel = layout.link_rel(full, project)
            with open(full, encoding="utf-8") as fh:
                text = fh.read()
            slices.append(rel)
            meta = parse_frontmatter(text)
            if meta is None:
                findings.append(f"{rel}: no provenance frontmatter")
                continue
            if template_schema:
                findings += validate_json(template_schema, meta, rel)
            if isinstance(meta.get("description"), str):
                descriptions[rel] = meta["description"]
            # charter, brief and recall are authored, not distilled: they define
            # the role rather than assert anything about the system, so
            # they carry no evidence by nature — and they live ONLY under
            # identities/roles/; a slice of that class anywhere in memory/
            # is a hand-authored claim smuggled past provenance.
            klass = meta.get("class")
            if klass in layout.IDENTITY_CLASSES and not where_prefix.startswith("identities/"):
                findings.append(f"{rel}: class {klass!r} is authored role identity and "
                                "belongs under identities/roles/, not in memory/")
            if not meta.get("derived_from") and klass not in layout.IDENTITY_CLASSES:
                findings.append(f"{rel}: no derived_from — a claim with no evidence")
            evidence = meta.get("derived_from")
            if isinstance(evidence, list) and evidence and klass not in layout.IDENTITY_CLASSES:
                by_evidence[(klass, frozenset(map(str, evidence)))].append(rel)
            for owner in meta.get("shared_with", []) or []:
                shared_owner_count[rel].add(owner)
            body = FRONTMATTER_RE.sub("", text)
            budget = TIER1_BUDGET_TOKENS if meta.get("tier") == 1 else BUDGET_TOKENS
            prose = re.sub(r"^```.*?^```", "", body, flags=re.MULTILINE | re.DOTALL)   # a fenced block is quoted text
            approx = len(body) // CHARS_PER_TOKEN
            if approx > budget * BUDGET_TOLERANCE:
                authors = _origin_addresses(meta)
                if len(re.findall(r"^## ", prose, re.MULTILINE)) == 1 and authors:
                    # One section is one memory, which only its author can shorten; the next drain re-files it. A
                    # finding would hold every corpus's CI to another role's memory (j316 step O, owner 2026-12-22).
                    # Several sections, or no author to ask, stay a finding.
                    WARNINGS.append(f"{rel}: ~{approx} tokens exceeds the {budget} budget in its one section; only "
                                    f"its author ({', '.join(authors)}) can split it, and the next drain re-files it")
                else:
                    findings.append(f"{rel}: ~{approx} tokens exceeds the {budget} budget; split the slice")
            patterns = PROJECT_PATTERNS.get(project) if project else None
            if patterns is not None:
                # A slice whose origin names another project holds a claim re-homed out of it (assembler/intake.py
                # rehome_unbound), and that project's "own" names hold for it here too, as the drain screened it.
                for carried_from in sorted(origin_projects(meta) - {project}):
                    patterns = patterns + carried_patterns(project, carried_from)
            findings += hygiene_findings(rel, body, patterns)
            # The cue is English like the body: an index line and a heading
            # are what every holder of the role reads before choosing a
            # slice. The Italian check above missed a whole drain of Russian
            # and Georgian cues (a drain's blind review, 2026-09-25).
            cues = [("description", meta.get("description"))] + \
                   [("heading", h) for h in re.findall(r"^#{1,6} (.+)$", prose, re.MULTILINE)]
            for kind, cue in cues:
                # Italian is the fleet's one other Latin-script language;
                # the body's marker check now reaches the cues too.
                if isinstance(cue, str) and (_is_mostly_non_latin(cue)
                                             or len({w.lower() for w in ITALIAN_MARKERS.findall(cue)}) >= 3):
                    findings.append(f"{rel}: {kind} is not English ({cue[:60]!r}); "
                                    "the holder renders it — description_en in the memory")
    for (klass, _evidence), rels in sorted(by_evidence.items(), key=lambda kv: sorted(kv[1])):
        if len(rels) > 1:
            first, *rest = sorted(rels)
            findings.extend(f"{rel}: the same derived_from as {first} (class {klass}) — one memory landed twice; "
                            "keep the current topic and retire the other" for rel in rest)
    return slices


# What the assembler writes for evidence it could not attribute (assembler.core.origin_of_row: an `unresolved` agent, an
# `unknown` host): no one to ask, so not an author; nor is a clone-bound record, which has a clone_id and no agent.
_NO_AGENT = "unresolved"
_NO_HOST = "unknown"


def _origin_addresses(meta: dict[str, Any]) -> list[str]:
    """Each origin agent as its GZCoord address (host/login), where the author of a section is asked to change it; an
    entry without both, or with the assembler's placeholder for either, is no one to ask."""
    out = []
    for o in meta.get("origin") or []:
        if not isinstance(o, dict):
            continue
        agent, host = (o[k] if isinstance(o.get(k), str) else "" for k in ("agent", "host"))
        if agent and host and agent != _NO_AGENT and host != _NO_HOST:
            address = f"{host}/{agent}"
            if address not in out:
                out.append(address)
    return out


def staleness_warnings(corpus: str, label: str, project: str | None = None, engine: str | None = None,
                       notes: list[str] | None = None) -> None:
    """ADR-050 rule 2: a section memory_check.py sorts stale-hard (an anchor's path or string, or a path the section
    cites, is gone) or maybe-stale (an anchor's file changed after the section was written) is a WARNING, never an
    error: a stale section is the holder's to judge, and this run may be a shallow checkout that cannot see history
    (unchecked is silent). `label` is how the corpus is named in the output; `project` the project it belongs to;
    `engine` the engine checkout an operator corpus's engine paths are judged in (None: memory_check asks the
    environment). `notes` gets what the check set aside under the marker (memory_check.SKIPPED_NOTE), once: the caller
    says it skipped, as it says every other operator rule it skips."""
    import memory_check
    # A corpus the operator holds belongs to its project's checkout, which lint's own layout knows (--working-copy) and
    # memory_check's does not: with none known it is not judged, rather than every section judged gone.
    tree = layout.corpus_tree(corpus) if layout.project_of_corpus(corpus) else memory_check.tree_of(corpus)
    if tree is None or not os.path.isdir(corpus):
        return
    notes = [] if notes is None else notes
    try:
        rows = (memory_check.check(corpus, tree, project=project, notes=notes) if engine is None
                else memory_check.check(corpus, tree, project=project, engine=engine, notes=notes))
    except memory_check.Refused as e:
        WARNINGS.append(f"{label}: the staleness check could not run ({e})")
        return
    for r in rows:
        if r["verdict"] not in memory_check.FLAGS:
            continue
        reason = next((f"{a['anchor']}: {a.get('why') or a.get('subject') or a['status']}" for a in r.get("anchors", [])
                       if a["status"] in memory_check.FLAGS),
                      next((f"{p['path']} is gone" + (f": {p['why']}" if p.get("why") else "") for p in r.get("paths", [])
                            if p["status"] == "stale-hard"), r["verdict"]))
        WARNINGS.append(f"{label}/{r['slice']}: section {r['heading']!r} is {r['verdict']} ({reason})")


def link_warnings(corpus: str, label: str, fabric_root: str, project_corpus: str, other_corpora: list[str]) -> None:
    """A `[[link]]` or *References:* topic that resolves to no slice its reader has (assembler/links.py) is a WARNING, one
    per slice: the drain reports what it wrote that way (last-drain-report.json `unresolved_links`), and this names what
    the committed corpus still carries, a hand edit or an older drain's included. Never a finding: a dead link is the
    author's or the owner's to mend, and the corpus held some three hundred when the rule came (j565). Lint reads no
    harvest, so a link to an undrained memory is `no such topic` here; the drain's report tells the two apart.
    `project_corpus` is the corpus's own project's (empty for the fabric's memory/), `other_corpora` every other project's."""
    from assembler.links import unresolved_links
    if not os.path.isdir(corpus):
        return
    files = [os.path.relpath(os.path.join(d, f), corpus) for d, _dirs, fs in os.walk(corpus) for f in fs
             if f.endswith(".md") and f not in ("README.md", "RUBRIC.md")]
    dead: dict[str, list[str]] = defaultdict(list)
    tree = layout.corpus_tree(project_corpus) if project_corpus else None
    for row in unresolved_links(files, [corpus], fabric_root, project_corpus, other_corpora, set(), project_tree=tree):
        # A References entry is a citation, not a written link: shown as one, a cited record read as a missing [[link]] (j680).
        shown = f"[[{row['target']}]]" if row["in"] == "link" else f"References {row['target']}"
        dead[row["slice"]].append(f"{shown} ({row['why']})")
    for rel, targets in sorted(dead.items()):
        WARNINGS.append(f"{label}/{rel}: links to no slice its reader has: {', '.join(targets)}")
    # A section named in prose that its target lacks (j209): the drain's `unresolved_sections`, a warning for the same reason.
    from assembler.links import THIS_FILE, unresolved_sections
    missing: dict[str, list[str]] = defaultdict(list)
    for row in unresolved_sections(files, [corpus], project_corpus):
        where = row["target"] if row["target"] == THIS_FILE else f"[[{row['target']}]]"
        missing[row["slice"]].append(f"{row['section']} in {where}")
    for rel, names in sorted(missing.items()):
        WARNINGS.append(f"{label}/{rel}: names a section its target does not have: {', '.join(names)}")


def flat_and_dir_findings(base: str, label: str) -> list[str]:
    """A class is either a flat file or a directory, never both. The
    activator takes the directory branch and skips the flat file, so the
    flat one is unreachable — and at tier 1 that silently retires knowledge
    the index promises loads at activation."""
    out: list[str] = []
    for klass_dir in CLASS_DIRS:
        if (os.path.isdir(os.path.join(base, klass_dir))
                and os.path.exists(os.path.join(base, f"{klass_dir}.md"))):
            out.append(f"{label}: has both {klass_dir}.md and {klass_dir}/ — the flat file is "
                       "unreachable, the activator loads only the directory")
    return out
