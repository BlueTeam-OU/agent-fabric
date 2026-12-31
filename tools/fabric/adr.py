#!/usr/bin/env python3
"""tools/fabric/adr.py — agent-fabric's decision records (docs/adr/).

    adr.py check [--root R]            every rule below; exit 1 on a finding
    adr.py index --write [--root R]    regenerate index.json and the README table
    adr.py new <slug> "<title>"        the next number, from ADR-TEMPLATE.md
    adr.py list --class <engine|organisational>
                                       the numbers of the records of that class, one per line
    adr.py amend <NNN> "<title>"       the history note stub and the table row (the DIGEST bullet is yours)
    adr.py lookup [<word>...]          DIGEST entries mentioning every word; none: the table
                                       of which record answers what (fabric-adr lookup)
    adr.py range-check [<base> [<head>] | <base>..<head>]
                                       each commit that edits an ADR's body records it;
                                       no range: CI's base..head, else origin/main..HEAD (fabric-adr range-check)

The engine is the first managed project's (its documentation history
model, recorded in its own ADRs), with what
that one leaves to convention made checkable (agent-fabric ADR-001):

- the index is GENERATED from the ADR headers and never hand-edited, so a
  stale one is a finding rather than a comment claiming otherwise;
- one amendment heading form, `### Amendment YYYY-MM-DD — Title`;
- the header fields and the section order are checked, `**Class:**` (engine or
  organisational, ADR-045 rule 4) among them;
- a number that moved to the operator is kept in `reserved.json`, counted as
  present so the numbering stays contiguous and a citation of it resolves;
- `Accepted` needs `**Ratified:** owner, YYYY-MM-DD, <source>` — the
  owner's word reaches an artifact, or the decision is not binding;
- the pillars are read from ADR-000's §5 table, never restated here;
- a commit that edits an ADR's body adds an amendment row or says why not
  (`ADR-Editorial:` trailer) — `range-check`, the CI tripwire, and
  `staged-check`, the same judgment of the commit being made, at commit time;
- `Evidence:` paths resolve; `Superseded` carries a point map to an ADR
  that exists; DIGEST titles, statuses and amendment dates match.

Pure standard library: it runs where lint.py runs, in CI and in the
commit hook, with nothing installed.
"""
from __future__ import annotations

import argparse
import datetime
import collections
import json
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import roots  # noqa: E402

# A label in findings and the path git is asked about; never joined to a root.
ADR_DIR = "docs/adr"
FILE_RE = re.compile(r"^ADR-(\d{3})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
H1_RE = re.compile(r"^# ADR-(\d{3}) — (.+?)\s*$")
FIELD_RE = re.compile(r"^\*\*([A-Za-z ]+):\*\*\s*(.*?)\s*$")
STATUSES = ("Proposed", "Accepted", "Superseded", "Deprecated")
REQUIRED_FIELDS = ("Date", "Status", "Decision Makers", "Scope", "Pillar", "Class")
# Whose a record's rules are (ADR-045 rule 4): the engine's, for anyone who runs
# the fabric, or the organisation's, which moves to the operator with its number.
CLASSES = ("engine", "organisational")
RESERVED_FILE = "reserved.json"
NUMBER_RE = re.compile(r"^\d{3}$")
SECTIONS = (
    "1. Context and Problem", "2. Decision", "3. Alternatives Considered",
    "4. Rationale", "5. Binding Rules", "6. Consequences",
    "7. Future Evolution", "8. Decision Status", "References",
)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
AMENDMENT_RE = re.compile(r"^### Amendment (\d{4}-\d{2}-\d{2}) — (.+?)\s*$")
ANY_AMENDMENT_HEADING = re.compile(r"^#{2,4}\s+Amendment\b")
ROW_RE = re.compile(r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*(.+?)\s*\|\s*(.*?)\s*\|\s*$")
RATIFIED_RE = re.compile(r"^owner, (\d{4}-\d{2}-\d{2}), (\S.*)$")
PILLAR_ROW_RE = re.compile(r"^\s*\|\s*(P\d+)\s*\|")
DIGEST_RE = re.compile(r"^### ADR-(\d{3}) — (.+) \((Proposed|Accepted|Superseded|Deprecated)\)\s*$")
DIGEST_AMEND_RE = re.compile(r"^- A (\d{4}-\d{2}-\d{2})\b")
# A DIGEST entry is looked up, one or two at a time, never read as a whole
# file (ADR-001 §2): what keeps a lookup cheap is each bullet staying short.
# The budget is per bullet, not per entry (A 2026-11-09): a per-entry total
# made every amendment trim unrelated bullets, and dropped lookup words with
# them. 60 is above the longest bullet when it changed (54); the whole
# DIGEST once read first cost ~12,000 tokens, twice the launch prompt.
DIGEST_BULLET_WORDS = 60
INDEX_START, INDEX_END = "<!-- adr-index:start -->", "<!-- adr-index:end -->"
# A bare ADR-NNN inside docs/adr is this repository's; another project's is
# named with it ("<project>'s ADR-075", "<project> ADR-059") and is not checked here.
# Where a record's Evidence that is the operator's lives (roots: docs/live-checks/ moves with the operator).
LIVE_CHECKS = "docs/live-checks/"
CITE_RE = re.compile(r"(?<![\w-])(?:([A-Za-z][\w.-]*?)(?:'s|’s)?\s+)?ADR-(\d{3})(?!\d)")


def foreign_projects(root: str) -> set[str]:
    """The ids projects/registry.json knows, but this one: a citation named
    with one of them ("<project>'s ADR-075") is that project's, not ours."""
    try:
        registry = json.load(open(roots.projects_registry(root), encoding="utf-8"))
        # A citation written before a rename names the old id, and is that project's still.
        ids = set((registry.get("projects") or {}).keys()) | {old for olds in
                  [e.get("renamed_from") or [] for e in (registry.get("projects") or {}).values() if isinstance(e, dict)] for old in olds}
    except (OSError, ValueError):
        ids = set()
    return {i.lower() for i in ids} - {"agent-fabric"}


def real_date(value: str) -> bool:
    """YYYY-MM-DD and a day that exists (2026-13-45 is not one)."""
    if not DATE_RE.fullmatch(value):
        return False
    try:
        datetime.date.fromisoformat(value)
        return True
    except ValueError:
        return False


def within(root: str, rel: str) -> bool:
    """A relative path that stays inside root: no absolute path, no escape."""
    if os.path.isabs(rel):
        return False
    real_root = os.path.realpath(root)
    return os.path.realpath(os.path.join(root, rel)).startswith(real_root + os.sep)


def adr_dir(root: str | None = None) -> str:
    """The decision records are the organization's (ADR-045 rule 2): no root
    given, they are the operator's; a root a tool was handed is the tree it means."""
    return roots.adr_dir(root)


def tree(root: str | None) -> str:
    """The repository the records live in: what their Evidence paths and their
    history are relative to."""
    return root or roots.operator_root()


def judged_tree(root: str | None) -> str:
    """The repository whose commits staged-check and range-check judge: `root` when given, else the engine checkout
    they run in. Not tree(): since move-plan step D the operator's records are a repository of their own, judged by
    its own CI, and the operator's clone is not the branch under test."""
    return root or roots.engine_root()


def judged_adr_dir(root: str | None) -> str:
    """The records judged_tree() holds."""
    return adr_dir(root) if root else roots.engine_adr_dir()


# Who decided and when are the header's (Date, Decision Makers, Ratified)
# and the history's; a record's body and its DIGEST entry state the decision
# (the owner's rule for records, agent-fabric ADR-001 §5 rule 10). A
# parenthesis that opens on the owner or the CEO is that attribution, across
# a line break too.
ATTRIBUTION_RE = re.compile(r"\((?:the\s+owner|the\s+CEO)\b[^()]*\)", re.I)


# A record reads current: when a rule began is the header's, the Amendments
# table's and the history's (ADR-001 §5 rule 11). §1 may date an incident;
# §2–§8 carry no date outside a path or code span, an "(A YYYY-MM-DD)" rule
# marker or an "(Amendment YYYY-MM-DD)" tombstone — the engine's own marks.
# Its own name: DATE_RE above is the anchored header pattern real_date()
# and amend rely on (review thread on #53).
BODY_DATE_RE = re.compile(r"\b\d{4}-\d\d-\d\d\b")
# A path is a token with a slash, or a bare dated file name with an
# extension; either carries its date as a name, not as a statement.
UNDATED_SPANS = re.compile(r"`[^`]*`|\]\([^)]*\)|\((?:A|Amendment) \d{4}-\d\d-\d\d\)"
                           r"|[\w.-]*/[\w./-]*\d{4}-\d\d-\d\d[\w./-]*|[\w.-]*\d{4}-\d\d-\d\d[\w.-]*\.[a-z]{2,4}\b")


ENOUGH_DIGITS = re.compile(r"\d(?:\D*\d){7}")


def dated_sections(text: str) -> list[tuple[str, str]]:
    """(section number, date) for each date §2–§8 carries."""
    out, cur, fenced = [], None, False
    for ln in text.split("\n"):
        if ln.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        if ln.startswith("## "):
            m = re.match(r"## (\d)\.", ln)
            cur = m.group(1) if m and m.group(1) != "1" else None
            continue
        # UNDATED_SPANS only removes text, and a date needs two hyphens and
        # eight digits, so a line short of either has none before or after the
        # removal. The test is not "no date in the line": removing a span can
        # join the halves of one ("2026-0`x`1-01"), so only a count is safe.
        if cur and ln.count("-") >= 2 and ENOUGH_DIGITS.search(ln):
            for d in BODY_DATE_RE.findall(UNDATED_SPANS.sub("", ln)):
                out.append((cur, d))
    return out


CITE_ID_RE = re.compile(r"ADR-\d{3}(?!\d)")


def cites(text: str) -> list[re.Match]:
    """CITE_RE.finditer(text), found without trying the optional project-name
    prefix at every position of a long record: it is tried from the start of
    the token before each ADR-NNN, where a match can first begin. The scan back
    over-reaches (it takes the word as far as `[\\w.-]` goes), never
    under-reaches, and CITE_RE decides from there, so the matches are the same
    ones."""
    out: list[re.Match] = []
    end = 0
    for occ in CITE_ID_RE.finditer(text):
        if occ.start() < end:
            continue
        j = occ.start()
        while j > end and text[j - 1].isspace():
            j -= 1
        if j - 2 >= end and text[j - 2:j] in ("'s", "’s"):
            j -= 2
        while j > end and (text[j - 1].isalnum() or text[j - 1] in "_.-"):
            j -= 1
        m = CITE_RE.search(text, j)
        if m:
            out.append(m)
            end = m.end()
    return out


def attributions(text: str) -> list[str]:
    return [" ".join(m.group(0).split()) for m in ATTRIBUTION_RE.finditer(text)]


def read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def parse_adr(path: str) -> dict:
    """The header, the sections in order, the amendments table rows."""
    text = read(path)
    lines = text.split("\n")
    out = {"path": path, "text": text, "fields": {}, "sections": [], "rows": [], "h1": None,
           "stray_amendment": False, "has_point_map": "Point map" in text}
    in_amend = False
    for ln in lines:
        if out["h1"] is None:
            m = H1_RE.fullmatch(ln)
            if m:
                out["h1"] = (m.group(1), m.group(2))
                continue
        if ln.startswith("## "):
            name = ln[3:].strip()
            out["sections"].append(name)
            in_amend = name == "Amendments"
            continue
        if not out["sections"]:
            m = FIELD_RE.fullmatch(ln)
            if m:
                out["fields"][m.group(1)] = m.group(2)
        if ANY_AMENDMENT_HEADING.match(ln):
            out["stray_amendment"] = True
        if in_amend:
            m = ROW_RE.fullmatch(ln)
            if m and not set(m.group(1)) <= {"-"}:
                out["rows"].append((m.group(1), m.group(2)))
    return out


def status_word(status: str) -> str:
    return status.split()[0] if status else ""


def other_tree(root: str | None, other: str | None = None) -> str | None:
    """The records dir of the other half of the numbering, or none.
    A root a tool was handed is the one tree it means, unless the caller names
    its counterpart in `other` (lint does, for the two trees it holds): a
    guess here would make `--root X check` mean something else to a person
    who hands a root. None given and an operator exported, the two trees
    together hold one numbering (ADR-045 rule 4), so each answers for the
    numbers the other does not hold."""
    if other is not None:
        od = adr_dir(other)
    elif root is not None:
        return None
    else:
        od = roots.engine_adr_dir(engine=ROOT)
        if os.path.realpath(od) == os.path.realpath(adr_dir(None)):
            return None
    return od if divided(adr_dir(root), od) else None


def divided(a: str, b: str) -> bool:
    """Whether two records dirs are the halves of one numbering. Until move-plan
    step B an exported operator is a whole copy of the fabric, every record in
    both; that is one tree twice, not a split, and checking it as a pair would
    call each record a duplicate. ADR-000 never leaves the engine (it is the
    pillar table every record names), so an operator tree that holds it is
    still undivided; a half-done move, which holds some records twice but not
    ADR-000, is still caught as a pair."""
    return not ("000" in record_numbers(a) and "000" in record_numbers(b))


def reserved(d: str) -> tuple[dict[str, str], list[str]]:
    """A tree's reserved.json: number -> why, and what is wrong with it. A
    malformed entry is dropped from the map, so one bad key is one finding."""
    p = os.path.join(d, RESERVED_FILE)
    if not os.path.exists(p):
        return {}, []
    label = f"{ADR_DIR}/{RESERVED_FILE}"
    try:
        table = json.loads(read(p))["reserved"]
        assert isinstance(table, dict)
    except (ValueError, KeyError, TypeError, AssertionError):
        return {}, [f"{label}: not a JSON object with a \"reserved\" map of number -> reason"]
    good, findings = {}, []
    for num, why in table.items():
        if not NUMBER_RE.fullmatch(num) or not isinstance(why, str) or not why.strip():
            findings.append(f"{label}: {num!r}: {why!r} is not a three-digit number with a reason")
        else:
            good[num] = why
    return good, findings


def record_numbers(d: str) -> set[str]:
    if not os.path.isdir(d):
        return set()
    return {m.group(1) for f in os.listdir(d) if (m := FILE_RE.fullmatch(f))}


def other_numbers(root: str | None, other: str | None = None) -> set[str]:
    """What the other tree holds or reserves: present for contiguity and for
    a citation, never a record this tree checks."""
    d = other_tree(root, other)
    return set() if d is None else record_numbers(d) | set(reserved(d)[0])


def pillars(root: str | None, other: str | None = None) -> list[str]:
    """ADR-000 §5's table is the only list of pillars (agent-fabric ADR-001).
    An operator's tree holds none of the engine's records, so it reads the engine's."""
    for d in (adr_dir(root), other_tree(root, other)):
        zero = [f for f in os.listdir(d) if f.startswith("ADR-000-")] if d and os.path.isdir(d) else []
        if not zero:
            continue
        text = read(os.path.join(d, zero[0]))
        sec = text.split("\n## 5. Binding Rules", 1)
        body = sec[1].split("\n## ", 1)[0] if len(sec) == 2 else ""
        return [m.group(1) for ln in body.split("\n") if (m := PILLAR_ROW_RE.match(ln))]
    return []


def history_notes(path: str) -> list[tuple[str, str]]:
    out = []
    for ln in read(path).split("\n"):
        m = AMENDMENT_RE.fullmatch(ln)
        if m:
            out.append((m.group(1), m.group(2)))
        elif ANY_AMENDMENT_HEADING.match(ln):
            out.append(("?", ln.strip()))
    return out


def load(root: str | None) -> tuple[list[dict], list[str]]:
    d = adr_dir(root)
    findings: list[str] = []
    adrs = []
    if not os.path.isdir(d):
        return [], [f"{ADR_DIR}: missing"]
    for f in sorted(os.listdir(d)):
        if not f.startswith("ADR-") or f == "ADR-TEMPLATE.md":
            continue
        m = FILE_RE.fullmatch(f)
        if not m:
            findings.append(f"{ADR_DIR}/{f}: not named ADR-NNN-lowercase-kebab.md")
            continue
        a = parse_adr(os.path.join(d, f))
        a["number"], a["slug"], a["file"] = m.group(1), m.group(2), f
        adrs.append(a)
    return adrs, findings


def index_rows(root: str | None, adrs: list[dict], notes_at=None) -> list[dict]:
    """`notes_at` is the caller's history_notes when it holds one per call (check)."""
    notes_at = notes_at or history_notes
    rows = []
    for a in adrs:
        hist = os.path.join(adr_dir(root), "history", f"ADR-{a['number']}-amendments.md")
        rows.append({
            "number": a["number"], "file": a["file"],
            "title": a["h1"][1] if a["h1"] else "",
            "status": status_word(a["fields"].get("Status", "")),
            "date": a["fields"].get("Date", ""),
            "pillar": a["fields"].get("Pillar", ""),
            "class": a["fields"].get("Class", ""),
            "amendments": len(notes_at(hist)) if os.path.exists(hist) else 0,
        })
    for num, why in reserved(adr_dir(root))[0].items():
        rows.append({"number": num, "file": None, "title": why, "status": "Reserved", "date": "",
                     "pillar": "", "class": "", "amendments": 0})
    return sorted(rows, key=lambda r: r["number"])


def render_index(rows: list[dict]) -> str:
    doc = {"$comment": "GENERATED by tools/fabric/adr.py index --write from the ADR headers and history/; never edit by hand — adr.py check fails a stale copy.",
           "adrs": rows}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def render_table(rows: list[dict]) -> str:
    lines = [INDEX_START, "| ADR | Title | Pillar | Class | Status | Amendments |", "|---|---|---|---|---|---|"]
    for r in rows:
        # A reserved number has no file to link: its row says where it went.
        cell = f"[ADR-{r['number']}]({r['file']})" if r["file"] else f"ADR-{r['number']}"
        lines.append(f"| {cell} | {r['title']} | {r['pillar']} | {r['class']} | {r['status']} | {r['amendments']} |")
    lines.append(INDEX_END)
    return "\n".join(lines)


def replace_table(readme: str, table: str) -> str | None:
    if INDEX_START not in readme or INDEX_END not in readme:
        return None
    head, rest = readme.split(INDEX_START, 1)
    _, tail = rest.split(INDEX_END, 1)
    return head + table + tail


def check(root: str | None = None, other: str | None = None, *, operator_absent: bool = False) -> list[str]:
    """`other` is the root of the counterpart tree whose numbers and pillar
    table count as present (see other_tree); alone, a root is only itself.

    `operator_absent`: the run has no operator by design (roots.operator_checks_elsewhere, agent-fabric ADR-045
    rule 9), and `root` is the engine's tree. Two judgements then need the operator's data and are left out, as
    lint says: an Evidence path under docs/live-checks/ that is not here (the live checks are the operator's), and a
    citation named with a project ("<project>'s ADR-NNN": which ids are another project's is the operator's registry).
    Everything else about the engine's own records is judged as always (ADR-045 rule 9: the marker never sets an
    engine check aside)."""
    d = adr_dir(root)
    adrs, findings = load(root)
    if not adrs:
        return findings or [f"{ADR_DIR}: no ADR"]
    # A history file is read four times below (its record, the stray-file loop,
    # the index rows, the DIGEST dates). Held for this call only, never across
    # calls: callers rewrite files between two checks within one mtime tick.
    notes_seen: dict[str, list[tuple[str, str]]] = {}

    def notes_at(path: str) -> list[tuple[str, str]]:
        if path not in notes_seen:
            notes_seen[path] = history_notes(path)
        return notes_seen[path]

    repo = tree(root)
    rel = lambda a: f"{ADR_DIR}/{a['file']}"  # noqa: E731
    numbers = [int(a["number"]) for a in adrs]
    if len(set(numbers)) != len(numbers):
        dup = [n for n, c in collections.Counter(numbers).items() if c > 1]
        findings.append(f"{ADR_DIR}: number(s) used twice: {', '.join(f'ADR-{n:03d}' for n in dup)}")
    held = {a["number"] for a in adrs}
    reserved_map, reserved_findings = reserved(d)
    findings += reserved_findings
    for num in sorted(held & set(reserved_map)):
        findings.append(f"{ADR_DIR}/{RESERVED_FILE}: ADR-{num} is reserved and has a record in this tree — a number is one or the other")
    elsewhere = other_numbers(root, other)
    od = other_tree(root, other)
    # One number, one record across the pair: a copy left behind by a move is
    # a second record the numbering cannot tell apart. Worded the same from
    # either tree so a caller checking both reports it once.
    if od is not None:
        both = sorted(set(held) & record_numbers(od))
        for num in both:
            pair = sorted([os.path.realpath(d), os.path.realpath(od)])
            findings.append(f"ADR-{num} has a record in both trees ({pair[0]} and {pair[1]}) — a number is held by one")
    present = {int(n) for n in held | set(reserved_map) | elsewhere}
    if present != set(range(max(present) + 1)):
        missing = sorted(set(range(max(present) + 1)) - present)
        findings.append(f"{ADR_DIR}: numbers are not contiguous from ADR-000 — missing {', '.join(f'ADR-{n:03d}' for n in missing)}")
    known = held | set(reserved_map) | elsewhere
    pill = pillars(root, other)
    # The registry is the operator's: since move-plan step D the engine's tree keeps none, and its counterpart does.
    foreign = foreign_projects(root) | (foreign_projects(other) if other else set())
    if not pill:
        findings.append(f"{ADR_DIR}: ADR-000 §5 has no pillar table (| P1 | … |) — the pillars have one source")

    for a in adrs:
        f = a["fields"]
        if not a["h1"]:
            findings.append(f"{rel(a)}: no '# ADR-NNN — Title' heading")
        elif a["h1"][0] != a["number"]:
            findings.append(f"{rel(a)}: heading says ADR-{a['h1'][0]}, the file name ADR-{a['number']}")
        for field in REQUIRED_FIELDS:
            if not f.get(field):
                findings.append(f"{rel(a)}: header field **{field}:** missing")
        if f.get("Date") and not real_date(f["Date"]):
            findings.append(f"{rel(a)}: **Date:** {f['Date']!r} is not a YYYY-MM-DD date")
        sw = status_word(f.get("Status", ""))
        if f.get("Status") and sw not in STATUSES:
            findings.append(f"{rel(a)}: **Status:** begins with {sw!r}, not one of {', '.join(STATUSES)}")
        if sw == "Accepted":
            rat = f.get("Ratified", "")
            m = RATIFIED_RE.fullmatch(rat)
            if m and not real_date(m.group(1)):
                findings.append(f"{rel(a)}: **Ratified:** {m.group(1)!r} is not a date")
            if not m:
                findings.append(f"{rel(a)}: Accepted without '**Ratified:** owner, YYYY-MM-DD, <source>' — nothing is binding until the owner's word reaches an artifact")
        if sw == "Superseded":
            target = re.search(r"→\s*ADR-(\d{3})", f.get("Status", ""))
            if not target:
                findings.append(f"{rel(a)}: Superseded without '(→ ADR-NNN)'")
            elif target.group(1) not in known:
                findings.append(f"{rel(a)}: superseded by ADR-{target.group(1)}, which does not exist")
            if not a["has_point_map"]:
                findings.append(f"{rel(a)}: Superseded without a point map (where each rule now lives)")
        if f.get("Class") and f["Class"] not in CLASSES:
            findings.append(f"{rel(a)}: **Class:** {f['Class']!r} is not one of {', '.join(CLASSES)}")
        pv = f.get("Pillar", "")
        if pv and pill:
            for p in [x.strip() for x in pv.split(",")]:
                if p != "all" and p not in pill:
                    findings.append(f"{rel(a)}: **Pillar:** {p} is not in ADR-000 §5 ({', '.join(pill)})")
        for ev in [x.strip() for x in f.get("Evidence", "").split(",") if x.strip()]:
            if not within(repo, ev):
                findings.append(f"{rel(a)}: **Evidence:** {ev} is not a path inside the repository")
            # A live check is the operator's: since move-plan step D it is in the counterpart tree, not this one.
            elif not os.path.exists(os.path.join(repo, ev)) and not (ev.startswith(LIVE_CHECKS) and (
                    operator_absent or (other and os.path.exists(os.path.join(other, ev))))):
                findings.append(f"{rel(a)}: **Evidence:** {ev} does not exist")
        secs = [s for s in a["sections"] if s != "Amendments"]
        if secs != list(SECTIONS):
            findings.append(f"{rel(a)}: sections must be, in order: {' · '.join(SECTIONS)} (then Amendments) — found {' · '.join(secs) or 'none'}")
        if "Amendments" in a["sections"] and a["sections"][-1] != "Amendments":
            findings.append(f"{rel(a)}: '## Amendments' must be the last section")
        if a["stray_amendment"]:
            findings.append(f"{rel(a)}: an '### Amendment' heading in the ADR itself — the note goes to history/, the ADR keeps a table row")
        hist = os.path.join(d, "history", f"ADR-{a['number']}-amendments.md")
        notes = notes_at(hist) if os.path.exists(hist) else []
        for dt, title in notes:
            if dt == "?":
                findings.append(f"{ADR_DIR}/history/ADR-{a['number']}-amendments.md: {title!r} is not '### Amendment YYYY-MM-DD — Title'")
            elif not real_date(dt):
                findings.append(f"{ADR_DIR}/history/ADR-{a['number']}-amendments.md: amendment {title!r} is dated {dt}, which is not a date")
        good = collections.Counter(n for n in notes if n[0] != "?")
        rows = collections.Counter(a["rows"])
        if good != rows:
            only_n = list((good - rows).elements())
            only_r = list((rows - good).elements())
            if only_n:
                findings.append(f"{rel(a)}: amendment note(s) with no table row: {only_n}")
            if only_r:
                findings.append(f"{rel(a)}: table row(s) with no history note: {only_r}")
        if good and "Amendments" not in a["sections"]:
            findings.append(f"{rel(a)}: amended, but no '## Amendments' section")
        body = a["text"].split("\n## ", 1)[1] if "\n## " in a["text"] else ""
        body = body.split("\n## Amendments", 1)[0]
        for sec, dated in dated_sections(a["text"]):
            findings.append(f"{rel(a)}: §{sec} dates something ({dated}) — a record reads current; when is the header's and the history's, §1 may date an incident")
        for att in attributions(body):
            findings.append(f"{rel(a)}: an inline attribution {att!r} — who decided and when belong in the header and the history")
        for m in cites(a["text"]):
            if m.group(1) and m.group(1).lower() in foreign:
                continue
            # Only the registry tells a project's id from any word before the number ("see ADR-001" captures
            # "see"), so with none here just the possessive form a project citation takes is left out
            # ("<project>'s ADR-NNN"); every other citation is still judged.
            if operator_absent and m.group(1) and m.group(1).lower() != "agent-fabric" and \
                    m.group(0)[len(m.group(1)):].startswith(("'s", "’s")):
                continue
            if m.group(2) not in known:
                findings.append(f"{rel(a)}: cites ADR-{m.group(2)}, which does not exist")

    hdir = os.path.join(d, "history")
    if os.path.isdir(hdir):
        for f in sorted(os.listdir(hdir)):
            m = re.fullmatch(r"^ADR-(\d{3})-amendments\.md$", f)
            if not m or m.group(1) not in held:
                findings.append(f"{ADR_DIR}/history/{f}: belongs to no ADR")
            elif not notes_at(os.path.join(hdir, f)):
                findings.append(f"{ADR_DIR}/history/{f}: no amendment in it — remove it")

    rows = index_rows(root, adrs, notes_at)
    ip = os.path.join(d, "index.json")
    if not os.path.exists(ip) or read(ip) != render_index(rows):
        findings.append(f"{ADR_DIR}/index.json: stale or missing — run tools/fabric/adr.py index --write")
    rp = os.path.join(d, "README.md")
    if not os.path.exists(rp):
        findings.append(f"{ADR_DIR}/README.md: missing")
    else:
        body = read(rp)
        new = replace_table(body, render_table(rows))
        if new is None:
            findings.append(f"{ADR_DIR}/README.md: no {INDEX_START} … {INDEX_END} markers")
        elif new != body:
            findings.append(f"{ADR_DIR}/README.md: the index table is stale — run tools/fabric/adr.py index --write")

    dp = os.path.join(d, "DIGEST.md")
    if not os.path.exists(dp):
        findings.append(f"{ADR_DIR}/DIGEST.md: missing")
    else:
        digest = read(dp)
        for att in attributions(digest):
            findings.append(f"{ADR_DIR}/DIGEST.md: an inline attribution {att!r} — who decided and when belong in the record's header and history")
        entries: dict[str, dict] = {}
        cur = None
        for ln in digest.split("\n"):
            m = DIGEST_RE.fullmatch(ln)
            if m:
                cur = m.group(1)
                entries[cur] = {"title": m.group(2), "status": m.group(3), "dates": [], "bullets": []}
                continue
            if ln.startswith("### "):
                cur = None
            if cur:
                # Every non-blank line is counted against some bullet, whatever
                # its indent: a line the budget cannot attribute is a finding,
                # never free text (the per-bullet count once skipped unbulleted
                # and tab-indented lines, and a 300-word paragraph passed).
                if ln.startswith("- "):
                    entries[cur]["bullets"].append(len(ln.split()) - 1)
                elif ln.strip() and entries[cur]["bullets"]:
                    entries[cur]["bullets"][-1] += len(ln.split())
                elif ln.strip():
                    findings.append(f"{ADR_DIR}/DIGEST.md: ADR-{cur} has a line before its first bullet, {ln.strip()[:40]!r}: "
                                    "every line of an entry belongs to a '- ' bullet")
                am = DIGEST_AMEND_RE.match(ln)
                if am:
                    entries[cur]["dates"].append(am.group(1))
        by = {r["number"]: r for r in rows if r["file"]}
        for num, r in by.items():
            e = entries.get(num)
            if not e:
                findings.append(f"{ADR_DIR}/DIGEST.md: no entry '### ADR-{num} — {r['title']} ({r['status']})'")
                continue
            for i, n in enumerate(e["bullets"], 1):
                if n > DIGEST_BULLET_WORDS:
                    findings.append(f"{ADR_DIR}/DIGEST.md: ADR-{num}'s bullet {i} is {n} words, over {DIGEST_BULLET_WORDS}: "
                                    "an entry is looked up, so a bullet states one rule and points to its section, no more")
            if e["title"] != r["title"] or e["status"] != r["status"]:
                findings.append(f"{ADR_DIR}/DIGEST.md: ADR-{num} reads {e['title']!r} ({e['status']}), the ADR {r['title']!r} ({r['status']})")
            hist = os.path.join(d, "history", f"ADR-{num}-amendments.md")
            hd = sorted(n[0] for n in notes_at(hist)) if os.path.exists(hist) else []
            if e["dates"] != sorted(e["dates"]):
                findings.append(f"{ADR_DIR}/DIGEST.md: ADR-{num}'s amendment bullets are out of date order {e['dates']}: "
                                "a new amendment's bullet goes after the latest")
            if sorted(e["dates"]) != hd:
                findings.append(f"{ADR_DIR}/DIGEST.md: ADR-{num}'s amendment bullets {sorted(e['dates'])} are not its history {hd}")
        for num in entries:
            if num not in by:
                findings.append(f"{ADR_DIR}/DIGEST.md: an entry for ADR-{num}, which does not exist")
    return findings


def write_index(root: str | None = None) -> None:
    adrs, _ = load(root)
    rows = index_rows(root, adrs)
    d = adr_dir(root)
    with open(os.path.join(d, "index.json"), "w", encoding="utf-8") as fh:
        fh.write(render_index(rows))
    rp = os.path.join(d, "README.md")
    new = replace_table(read(rp), render_table(rows))
    if new is None:
        raise SystemExit(f"adr: {ADR_DIR}/README.md has no {INDEX_START} … {INDEX_END} markers")
    with open(rp, "w", encoding="utf-8") as fh:
        fh.write(new)


def engine_tree(root: str | None) -> bool:
    """Whether a records tree is an engine's. Told by what it holds, not where
    it is: `bin/fabric-adr` runs the account clone's adr.py, so `--root <job
    worktree>` hands an engine tree that is not ROOT, and a path test numbered
    it from the engine alone and classed its record the operator's (#961 F2).
    ADR-000 never leaves the engine (divided()); an undivided operator copy
    that still holds it has no other half to number past either."""
    d = adr_dir(root)
    return os.path.realpath(d) == os.path.realpath(roots.engine_adr_dir(engine=ROOT)) or "000" in record_numbers(d)


def counterpart(root: str | None) -> str | None:
    """The other half's root for a number a new record takes. A handed root is
    the one tree `check` means, but a number is one numbering across both
    halves (ADR-045 rule 4): `--root <operator> new` that read only the
    operator's numbers gave 072 beside the engine's ADR-072 (j1410). The
    engine's counterpart is the exported operator, when there is one;
    other_tree still drops a counterpart that is not a split half."""
    if root is None:
        return None
    if not engine_tree(root):
        return ROOT
    try:
        op = roots.operator_root()
    except ValueError:      # no login home: there is no operator clone to read
        return None
    return op if os.path.isdir(adr_dir(op)) else None


def cmd_new(root: str | None, slug: str, title: str) -> str:
    if not re.fullmatch(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", slug):
        raise SystemExit("adr: the slug is lowercase-kebab")
    adrs, _ = load(root)
    # Past every reserved number too: one that moved away is not free again.
    taken = {a["number"] for a in adrs} | set(reserved(adr_dir(root))[0]) | other_numbers(root, counterpart(root))
    n = max(map(int, taken), default=-1) + 1
    # The template is the engine's (ADR-045 rule 2): an operator tree keeps
    # none of its own, and a tree that does keep one is the one it means.
    own = os.path.join(adr_dir(root), "ADR-TEMPLATE.md")
    tpl = read(own if os.path.isfile(own) else os.path.join(roots.engine_adr_dir(engine=ROOT), "ADR-TEMPLATE.md"))
    body = tpl.replace("ADR-NNN", f"ADR-{n:03d}").replace("<Title>", title)
    # The engine's template says `engine`; a record written in a tree that is
    # not an engine's is the operator's, and must not start life classed as the engine's.
    if not engine_tree(root):
        body = body.replace("**Class:** engine", "**Class:** organisational", 1)
    path = os.path.join(adr_dir(root), f"ADR-{n:03d}-{slug}.md")
    with open(path, "x", encoding="utf-8") as fh:
        fh.write(body)
    return path


def cmd_list(root: str | None, cls: str) -> list[str]:
    adrs, findings = load(root)
    # Silence with exit 0 reads as "nothing to move" to a script that loops over
    # the answer (move-plan step B); a missing or empty tree is an error instead.
    if not adrs:
        raise SystemExit(f"adr: list: {(findings or [f'{adr_dir(root)}: no ADR'])[0]} — no records to list")
    return [f"ADR-{a['number']}" for a in adrs if a["fields"].get("Class") == cls]


def cmd_amend(root: str | None, num: str, title: str, date: str) -> None:
    num = f"{int(num):03d}"
    d = adr_dir(root)
    main = [f for f in os.listdir(d) if f.startswith(f"ADR-{num}-")]
    if not main:
        raise SystemExit(f"adr: no ADR-{num}")
    os.makedirs(os.path.join(d, "history"), exist_ok=True)
    hist = os.path.join(d, "history", f"ADR-{num}-amendments.md")
    if not os.path.exists(hist):
        with open(hist, "w", encoding="utf-8") as fh:
            fh.write(f"# ADR-{num} — amendments\n\nThe full notes; the ADR's body reads current and its Amendments table lists them.\n")
    with open(hist, "a", encoding="utf-8") as fh:
        fh.write(f"\n### Amendment {date} — {title}\n\nWhat changed, why, and the owner's word or the evidence that moved it.\n")
    path = os.path.join(d, main[0])
    text = read(path)
    if "\n## Amendments\n" not in text:
        text = text.rstrip("\n") + f"\n\n## Amendments\n\nThe body above reads current; each change's full note is in [history/ADR-{num}-amendments.md](history/ADR-{num}-amendments.md).\n\n| Date | Amendment | Effect |\n|---|---|---|\n"
    text = text.rstrip("\n") + f"\n| {date} | {title} | (say which § and rule) |\n"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"adr: amended ADR-{num} — edit §1–§8 in place, fill the note and the Effect cell, add '- A {date} — …' to its DIGEST entry, then adr.py index --write")


def digests(root: str | None) -> list[str]:
    """The DIGESTs a lookup reads. A root a tool was handed is the one tree it
    means; none given, the operator's records and the engine's own, which stay
    behind when the organisational ones move (move-plan §1), each read once
    while both are still one tree. A tree without a DIGEST is skipped, unless
    neither has one: then the first, so the missing file is said. An operator
    exported without one is refused, never answered from the engine alone: the
    lookup would look complete and miss every organisational record."""
    if root is not None:
        return [os.path.join(adr_dir(root), "DIGEST.md")]
    operator = os.path.join(adr_dir(None), "DIGEST.md")
    engine = os.path.join(roots.engine_adr_dir(engine=ROOT), "DIGEST.md")
    # Two trees: since step B the operator's records are docs/adr in the operator repository (blueteam-fabric, or
    # AGENT_FABRIC_OPERATOR's tree); one only for a tree laid out the old way, where roots answers the engine's.
    if os.path.realpath(operator) != os.path.realpath(engine) and not os.path.isfile(operator):
        raise SystemExit(f"adr: the operator's {operator} is missing: no lookup without its records")
    paths, seen = [], set()
    for d in (adr_dir(None), roots.engine_adr_dir(engine=ROOT)):
        p = os.path.join(d, "DIGEST.md")
        if os.path.realpath(p) not in seen:
            seen.add(os.path.realpath(p))
            paths.append(p)
    return [p for p in paths if os.path.isfile(p)] or paths[:1]


def cmd_lookup(root: str | None, words: list[str]) -> list[str]:
    out = []
    for path in digests(root):
        text = read(path)
        if not words:
            # The table of which record answers what: the part of the DIGEST a
            # session reads to find a record, without every entry below it.
            head = re.split(r"\n(?=### ADR-)", text)[0]
            table = [ln for ln in head.split("\n") if ln.startswith("|")]
            out += ["\n".join(table)] if table else []
            continue
        for block in re.split(r"\n(?=### ADR-)", text):
            if block.startswith("### ADR-") and all(w.lower() in block.lower() for w in words):
                out.append(block.strip())
    return out


# A commit that changes an existing ADR's body — anything past its header —
# records it: a NEW row in its Amendments table in the same commit, or an
# `ADR-Editorial:` trailer saying why none is due (a typo, a renumbered
# citation). Header lines (Status, Ratified) are the ratification's, not an
# amendment's. A dated row elsewhere (a table inside §5) or an edited Effect
# cell is not an amendment row (review of #50, P2-1). Renames are followed
# (-M), so a rename carrying a rewrite is judged too. Plumbing, not porcelain:
# a user's color.diff or diff.external never reaches the parse. A record
# the branch itself adds is still a draft until the merge ratifies it:
# fixing it before then is not an amendment, so only records that exist at
# the base are judged.
def range_check(root: str, base: str, head: str = "HEAD") -> list[str]:
    root = _toplevel(root)
    dirs = _adr_dirs(root)
    git = lambda *a: subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, check=True).stdout  # noqa: E731
    at_base = _records_at(root, base)
    findings = []
    for sha in git("rev-list", "--reverse", "--no-merges", f"{base}..{head}").split():
        # The trailer excuses a record's body edit only; a source is checked
        # whatever the message says (review of #51).
        editorial = bool(EDITORIAL_RE.search(git("log", "-1", "--format=%B", sha)))
        entries = [ln.split("\t") for ln in git("diff-tree", "--no-commit-id", "--name-status", "-r", "-M", sha).splitlines()]
        findings += _judge(sha[:8], entries, lambda p, s=sha: git("show", f"{s}^:{p}"),
                           lambda p, s=sha: git("show", f"{s}:{p}"), editorial, at_base, dirs)
    return findings


def staged_check(root: str, message: str, against: str = "HEAD") -> list[str]:
    """range_check's judgment of the commit being made: the index against
    its parent, excused by the `ADR-Editorial:` trailer of the message being
    written. The commit-time leg of the guard (the commit-msg hook), beside
    CI's range-check and the suite's: an unrecorded body edit once reached
    CI twice in a day (b01a6130, 9266b09a, 2026-10-16). The parent is HEAD,
    or HEAD^ for an amend, which replaces HEAD (`against`; review of #297,
    F2). A record is the branch's own draft when its number is absent from
    the base CI would compare with (default_range); with no base, range-check
    enforces nothing and neither does this (review of #297, F3). A first
    commit has nothing to compare with and is not judged."""
    root = _toplevel(root)
    git = lambda *a: subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, check=True).stdout  # noqa: E731
    if subprocess.run(["git", "-C", root, "rev-parse", "--verify", "-q", f"{against}^{{commit}}"], capture_output=True).returncode:
        return []
    found = default_range(root)
    if found is None:
        return []
    at_base = _records_at(root, found[0])
    body = "\n".join(ln for ln in message.split("\n") if not ln.startswith("#"))
    entries = [ln.split("\t") for ln in git("diff-index", "--cached", "--name-status", "-M", against).splitlines()]
    return _judge("this commit", entries, lambda p: git("show", f"{against}:{p}"), lambda p: git("show", f":{p}"),
                  bool(EDITORIAL_RE.search(body)), at_base, _adr_dirs(root))


EDITORIAL_RE = re.compile(r"^ADR-Editorial:\s*\S", re.M)


def _toplevel(root: str) -> str:
    """The repository's toplevel. The tree a caller holds is the operator's
    (`<checkout>/operator`), a subdirectory: git's diff paths are relative to
    the toplevel, and `ls-tree` from a subdirectory lists nothing, with
    status 0 -- which made every record look like the branch's own draft."""
    top = subprocess.run(["git", "-C", root, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return top.stdout.strip() if top.returncode == 0 and top.stdout.strip() else root


def _adr_dirs(top: str) -> tuple[str, ...]:
    """Where records sit in a diff's paths: the operator's, and `docs/adr`
    itself, which is where a base from before the move (origin/main until
    ADR-045 step B merges) and the engine's own records keep them."""
    # `{}`: these are the paths this checkout's git stores, and the hook that calls
    # gates on operator/docs/adr whatever AGENT_FABRIC_OPERATOR points at (#692 F13).
    moved = f"{roots.operator_prefix(top, {})}{ADR_DIR}"
    return (ADR_DIR,) if moved == ADR_DIR else (moved, ADR_DIR)


def _records_at(root: str, base: str) -> set[str]:
    """The record numbers present at `base`. A record is the branch's own
    draft when its NUMBER is absent from the base — by number, not path, so
    a rename in one commit and a body edit in the next is still judged
    (re-review of #50, finding 4). A base with no docs/adr/ at all (the
    branch that introduces the records) has no records: every one in the
    branch is new."""
    top = _toplevel(root)
    found: set[str] = set()
    for d in _adr_dirs(top):
        listed = subprocess.run(["git", "-C", top, "ls-tree", "--name-only", f"{base}:{d}"], capture_output=True, text=True)
        if listed.returncode == 0:
            found |= {m.group(1) for f in listed.stdout.split() if (m := FILE_RE.fullmatch(f))}
    return found


def _judge(label: str, entries: list[list[str]], before_of, after_of, editorial: bool, at_base: set[str],
           adr_dirs: tuple[str, ...] = (ADR_DIR,)) -> list[str]:
    """The findings of one change, given its --name-status entries and how to read a path before and after it."""
    findings = []
    # A rename below -M's similarity threshold arrives as a delete and an
    # add of the same record number: pair them, and judge the pair like
    # a rename (re-review of #50).
    deleted = {m.group(1): e[1] for e in entries if e[0][:1] == "D" and len(e) == 2
               and os.path.dirname(e[1]) in adr_dirs and (m := FILE_RE.fullmatch(os.path.basename(e[1])))}
    for parts in entries:
        kind = parts[0][:1]
        if kind == "M" and len(parts) == 2:
            old, new_path = parts[1], parts[1]
        elif kind == "R" and len(parts) == 3:
            old, new_path = parts[1], parts[2]
        elif kind == "A" and len(parts) == 2 and os.path.dirname(parts[1]) in adr_dirs and (m := FILE_RE.fullmatch(os.path.basename(parts[1]))) and m.group(1) in deleted:
            old, new_path = deleted[m.group(1)], parts[1]
        elif kind == "D" and len(parts) == 2 and any(parts[1].startswith(f"{d}/sources/") for d in adr_dirs):
            findings.append(f"{label}: deletes {parts[1]}, a verbatim source, which is never removed")
            continue
        else:
            continue
        # A source is kept verbatim: any change to one is a finding
        # (agent-fabric ADR-001 §5 rule 9).
        if any(p.startswith(f"{d}/sources/") for d in adr_dirs for p in (new_path, old)):
            findings.append(f"{label}: edits {old}, a verbatim source, which is never edited")
            continue
        m = FILE_RE.fullmatch(os.path.basename(new_path))
        if os.path.dirname(new_path) not in adr_dirs or not m or m.group(1) not in at_base:
            continue
        before, after = before_of(old), after_of(new_path)
        b_lines, a_lines = before.split("\n"), after.split("\n")
        b_first = next((i for i, ln in enumerate(b_lines) if ln.startswith("## ")), len(b_lines))
        a_first = next((i for i, ln in enumerate(a_lines) if ln.startswith("## ")), len(a_lines))
        body_changed = b_lines[b_first:] != a_lines[a_first:]
        row_added = bool(set(amendment_rows(after)) - set(amendment_rows(before)))
        if body_changed and not row_added and not editorial:
            findings.append(f"{label}: edits the body of {new_path} with no new Amendments row and no 'ADR-Editorial:' trailer")
    return findings


def amendment_rows(text: str) -> list[tuple[str, str]]:
    """The (date, title) rows of the `## Amendments` table only."""
    rows, inside = [], False
    for ln in text.split("\n"):
        if ln.startswith("## "):
            inside = ln[3:].strip() == "Amendments"
            continue
        m = ROW_RE.fullmatch(ln) if inside else None
        if m:
            rows.append((m.group(1), m.group(2)))
    return rows


def default_range(root: str) -> tuple[str, str] | None:
    """The range CI or a person means when none is given, in the order
    policies/check_adr_amendment.sh chose it: the pull request's or the
    merge group's own base and head from the GitHub event, when both are
    present here; else AGENT_FABRIC_ADR_BASE, origin/$GITHUB_BASE_REF,
    origin/main or main, against HEAD. None when no base resolves: the
    check is then not enforced, and says so."""
    def has(ref: str) -> bool:
        return subprocess.run(["git", "-C", root, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"],
                              capture_output=True).returncode == 0
    event = os.environ.get("GITHUB_EVENT_PATH", "")
    if event and os.access(event, os.R_OK):
        try:
            with open(event, encoding="utf-8") as f:
                ev = json.load(f)
            pr, mg = ev.get("pull_request") or {}, ev.get("merge_group") or {}
            b = (pr.get("base") or {}).get("sha") or mg.get("base_sha")
            h = (pr.get("head") or {}).get("sha") or mg.get("head_sha")
            if b and h and has(b) and has(h):
                return b, h
        except (OSError, ValueError, AttributeError):
            pass
    base_ref = os.environ.get("GITHUB_BASE_REF", "")
    for c in (os.environ.get("AGENT_FABRIC_ADR_BASE", ""), f"origin/{base_ref}" if base_ref else "", "origin/main", "main"):
        if c and has(c):
            return c, "HEAD"
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="adr.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    # --other: the counterpart tree of one numbering (ADR-045 rule 4), as lint names it; the pre-commit
    # hook checks a staged tree's two halves with it (#692 F12).
    p = sub.add_parser("check"); p.add_argument("--other", default=None)
    p = sub.add_parser("index"); p.add_argument("--write", action="store_true", required=True)
    p = sub.add_parser("new"); p.add_argument("slug"); p.add_argument("title")
    p = sub.add_parser("list"); p.add_argument("--class", dest="cls", choices=CLASSES, required=True)
    p = sub.add_parser("amend"); p.add_argument("number"); p.add_argument("title"); p.add_argument("--date", required=True)
    p = sub.add_parser("lookup"); p.add_argument("words", nargs="*")
    p = sub.add_parser("range-check"); p.add_argument("base", nargs="?"); p.add_argument("head", nargs="?")
    p = sub.add_parser("staged-check"); p.add_argument("message_file"); p.add_argument("--against", default="HEAD")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        f = check(a.root, other=a.other)
        for x in f:
            print(f"  {x}")
        print(f"adr check: {'clean' if not f else f'{len(f)} finding(s)'}")
        return 1 if f else 0
    if a.cmd == "index":
        write_index(a.root); print("adr: index.json and the README table regenerated"); return 0
    if a.cmd == "new":
        print(cmd_new(a.root, a.slug, a.title)); return 0
    if a.cmd == "list":
        for n in cmd_list(a.root, a.cls):
            print(n)
        return 0
    if a.cmd == "amend":
        if not real_date(a.date):
            raise SystemExit("adr: --date YYYY-MM-DD, a real calendar date")
        cmd_amend(a.root, a.number, a.title, a.date); return 0
    if a.cmd == "lookup":
        hits = cmd_lookup(a.root, a.words)
        print("\n\n".join(hits) if hits else "adr: no DIGEST entry mentions all of that"); return 0 if hits else 1
    if a.cmd == "staged-check":
        if not os.path.isdir(judged_adr_dir(a.root)):
            return 0
        if default_range(judged_tree(a.root)) is None:
            # Said, as range-check says it: silence is never a pass (review of #297, round 2, finding 3).
            print("adr staged-check: no base to compare with — not enforced", file=sys.stderr)
            return 0
        try:
            with open(a.message_file, encoding="utf-8", errors="replace") as fh:
                message = fh.read()
            f = staged_check(judged_tree(a.root), message, a.against)
        except (OSError, subprocess.CalledProcessError) as e:
            print(f"adr staged-check: could not read the commit being made ({type(e).__name__}); not judged", file=sys.stderr)
            return 0
        for x in f:
            print(f"adr staged-check: {x} — add the row (python3 tools/fabric/adr.py amend …) or the trailer", file=sys.stderr)
        return 1 if f else 0
    if a.cmd == "range-check":
        if a.base is None:
            if not os.path.isdir(judged_adr_dir(a.root)):
                print("adr range-check: no docs/adr/ — nothing to check"); return 0
            found = default_range(judged_tree(a.root))
            if found is None:
                print("adr range-check: no base to compare with — not enforced"); return 0
            a.base, a.head = found
        # "A..B" is how git spells a range, and how people type one: taken
        # as base and head. It crashed git rev-list as "A..B..HEAD".
        if ".." in a.base:
            if a.head is not None:
                print("adr range-check: give either BASE..HEAD or BASE HEAD, not both", file=sys.stderr)
                return 2
            a.base, _, a.head = a.base.partition("..")
        if not a.base:
            # git reads "..X" as HEAD..X, and an empty base lists no records,
            # so every record would count as the branch's own draft.
            print("adr range-check: the range has no base (BASE..HEAD)", file=sys.stderr)
            return 2
        a.head = a.head or "HEAD"
        try:
            f = range_check(judged_tree(a.root), a.base, a.head)
        except subprocess.CalledProcessError as e:
            print(f"adr range-check: git could not read {a.base}..{a.head}: {(e.stderr or '').strip()[-200:]}", file=sys.stderr)
            return 2
        for x in f:
            print(f"  {x}")
        print(f"adr range-check: {'clean' if not f else f'{len(f)} commit(s) edit an ADR body unrecorded'}")
        return 1 if f else 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
