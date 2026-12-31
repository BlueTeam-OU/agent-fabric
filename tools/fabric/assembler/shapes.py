"""tools/fabric/assembler/shapes.py — corrections of a shape no author meant are refused, before the write and after it.
A part of tools/fabric/assemble.py, whose docstring is the contract.

The 2026-10-31 drain wrote three corrections that nothing refused (#437 round 5, F10-F12). A correction replaces a section
and puts its own text and title in the section's place, so a body or a title that is a truncation of what it stands for
loses the section's knowledge with no collision to ask about:

  one-word body       five corrections with the body "project" replaced five sections; the report held one applied_key.
  equal bodies        the same body written over sections that were different.
  title is a prefix   seven titles cut at 100 characters became the headings, and the full headings were gone.
  replaced heading stands after the write
                      a section a correction had replaced was in its slice again.

The first three are judged before anything is written and stop the drain like a collision does; none of them is a question
the owner can answer with a decision, because the fix is the memory's text. The last is read from the files written, since
only the writer knows what it left; it names the files already written, and the drain is discarded, as for a hygiene
failure.

A claim that is an earlier committed text of its section is dropped, with a report line, by drop_undoing_curation (below),
from the tree's own git history, and for a project whose corpus is the operator's also from the project checkout's history
before its pointer (earlier_home); only a history git cannot read refuses the run. So is a claim that brings back a sentence a
curation took out of the section (j273: a memory updated without taking the curation in has a new text and matches no earlier
one whole); the section_units rule says what a sentence is."""
from __future__ import annotations

import glob
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from typing import Any
from assembler.core import layout, report_files, CLASS_FILES, Run, in_report, hygiene_substitute, patterns_for, memory_ref, note_superseded
import corpus_place
from corrections import demote_headings, section_key
from assembler.slices import parse_slice, read_existing_slice, claim_heading, claim_block, undated, is_retire, shares_cue
from assembler.targets import existing_sections, slice_candidates, topic_stem


def _groups(run: Run) -> list[tuple[str | None, str, str, str, list[dict[str, Any]]]]:
    """(role or None for shared, label, class, topic, claims) for every group of the drain, in the order the collision pre-pass reads them."""
    found = [(role, role, klass, topic, group) for role, topics in run.per_role.items() for (klass, topic), group in topics.items()]
    found += [(None, "shared", klass, topic, group) for (klass, topic), group in run.shared.items()]
    return found


def claim_key(label: str, klass: str, topic: str, claim: dict[str, Any]) -> str:
    """The claim's key as the collision pre-pass prints it, so one claim has one name in every refusal."""
    return f"{label}/{klass}:{topic}#{claim_heading(claim)}@{(claim.get('evidence') or ['?'])[0][:12]}"


def _words(claim: dict[str, Any]) -> list[str]:
    """The body's words alone: the rendered block adds References, Anchors and a scope note a one-word body does not make text."""
    return undated(demote_headings(claim["body"].strip())).split()


def _earlier(run: Run) -> dict[str, list[dict[str, Any]]]:
    """The report's records of earlier corrections (applied_corrections, replaced_sections), entries that are not objects left out.
    An unreadable report has none: it is the first run's, or the drain's before these keys existed."""
    try:
        with open(layout.project_report_path(run.project), encoding="utf-8") as fh:
            report = json.load(fh)
    except (OSError, ValueError, AttributeError):
        report = {}
    return {key: [e for e in (report.get(key) or []) if isinstance(e, dict)] for key in ("applied_corrections", "replaced_sections")}


def check_correction_shapes(run: Run) -> int | None:
    """Refuse a correction whose body is one word, whose body another correction of the run, writing a different section, also
    has, or whose title is a strict prefix of the heading it replaces. Nothing is written."""
    refused: list[str] = []
    # A revert titles its claim with the heading an earlier correction replaced, which is a prefix of the lengthened heading
    # it replaces back ("The finding" for "The finding, corrected"): not a title cut short.
    undone = {(e["replaced"], e["heading"]) for e in _earlier(run)["applied_corrections"]
              if isinstance(e.get("replaced"), str) and isinstance(e.get("heading"), str)}
    corrections: list[tuple[str, str, tuple[str | None, str, str], list[str]]] = []   # key, target, (scope, class, target), words
    for role, label, klass, topic, group in _groups(run):
        present: dict[str, str] | None = None
        for claim in group:
            target = (claim.get("merge_target") or "").strip()
            if not target or is_retire(claim):
                continue
            key = claim_key(label, klass, topic, claim)
            words = _words(claim)
            if len(words) == 1:
                refused.append(f"{key}   (rule: correction body is one word)\n"
                               f"    it replaces {target!r} with the body {words[0]!r}; a correction is the section's new text, "
                               "not a label — write the whole text, or retire the section with an empty body")
            if present is None:
                present = existing_sections(slice_candidates(run, role, klass, topic))
            heading = claim_heading(claim)
            if target in present and heading != target and target.startswith(heading) and (heading, target) not in undone:
                refused.append(f"{key}   (rule: correction title is a prefix of the heading it replaces)\n"
                               f"    title {heading!r} is the first {len(heading)} of the {len(target)} characters of {target!r}; "
                               "a title cut short would become the section's heading and lose the rest")
            corrections.append((key, target, (role, klass, target), words))
    by_body: dict[tuple[str, ...], list[tuple[str, tuple[str | None, str, str]]]] = defaultdict(list)
    for key, _target, where, words in corrections:
        by_body[tuple(words)].append((key, where))
    for words, claimants in by_body.items():
        # The same body over one section twice is a correction repeated, not two sections overwritten with one text.
        if len(words) > 1 and len({where for _key, where in claimants}) > 1:
            for key, where in claimants:
                refused.append(f"{key}   (rule: correction body equals another correction's in this run)\n"
                               f"    it replaces {where[2]!r}; {len(claimants)} corrections of sections that differ carry the body "
                               f"{' '.join(words)[:80]!r}")
    # A one-word body is also "equal to another" when several share it; the single-word rule above names those already.
    if not refused:
        return None
    print("CORRECTION REFUSED — a correction has a shape that loses the section it replaces. "
          "This run wrote NOTHING and exits 1.", file=sys.stderr)
    for note in refused:
        print(f"  {note}", file=sys.stderr)
    print("\nThe memory's author fixes the memory (its body or its title); there is no decision to give.", file=sys.stderr)
    return 1


def _sections_around(path: str) -> dict[str, str]:
    """The sections of the slice file and of its budget parts `<stem>-<n>.md`, which a replacement may have left a copy in.
    A part is the file that records the same topic: `deploy-2026-09-18` is a topic of its own beside `deploy-2026-09-17`, and
    `foo-2` beside `foo` (targets.is_budget_part, which cannot be called here: the replaced heading's role and topic are not
    kept). A file that records no topic (an older slice) is read by its name, beside files that record none either."""
    directory, name = os.path.split(path)
    recorded = read_existing_slice(path)[0].get("topic")
    stem = name[:-3]
    if isinstance(recorded, str) and recorded and recorded in stem:
        # The last occurrence: a shared slice is `<class>-<topic>`, and a topic may itself be a word of the class's name.
        stem = stem[:stem.rindex(recorded) + len(recorded)]
    else:
        stem = re.sub(r"-\d+$", "", stem)
    found: dict[str, str] = {}
    for file in sorted({path, *glob.glob(os.path.join(glob.escape(directory), glob.escape(stem) + "*.md"))}):
        if file != path and not re.fullmatch(re.escape(stem) + r"-\d+\.md", os.path.basename(file)):
            continue
        meta, sections = read_existing_slice(file)
        if file == path or meta.get("topic") == recorded:
            found.update(sections)
    return found


def verify_replacements(run: Run) -> int | None:
    """After the write: a section a correction replaced is not in its slice. The writer replaces by heading, so what stands
    is a section some other claim of the drain wrote again (or an earlier run of the same drain's correction, undone by this
    run's claim), and the knowledge the correction removed is back beside its replacement."""
    standing: list[str] = []
    for key, path, target in run.replacements:
        if os.path.isfile(path) and target in _sections_around(path):
            standing.append(f"{key}   (rule: replaced heading stands after the write)\n"
                            f"    {target!r} is still a section of {in_report(run, path)}")
    # Corrections an earlier run of this drain applied, which this run may have undone: the report keeps them while they hold.
    # Only the entries stamped with this drain's own stamp: the report carries every earlier drain's corrections forward and
    # restamps itself (slices.py), so its own stamp says nothing of an entry, and a heading reused by a later drain's claim
    # is that drain's section, not an undone correction (whether an old text is harvested back across drains is the
    # harvest's, corrections.py). An entry without a stamp predates the field: an earlier drain's.
    earlier = [e for e in _earlier(run)["applied_corrections"] if e.get("stamp") == run.args.stamp]
    seen = {(path, target) for _key, path, target in run.replacements}
    # A correction of this run that writes the heading back is a revert, which the earlier correction's replaced heading
    # standing again is the point of.
    reverted = {key.split("#", 1)[1].rsplit("@", 1)[0] for key, _path, _target in run.replacements}
    for entry in earlier:
        if not isinstance(entry, dict) or not isinstance(entry.get("slice"), str) or not isinstance(entry.get("replaced"), str):
            continue
        if entry["replaced"] == entry.get("heading") or entry["replaced"] in reverted:
            continue
        for path in report_files(run.project, entry["slice"]):
            if os.path.isfile(path):
                if (path, entry["replaced"]) not in seen and entry["replaced"] in _sections_around(path):
                    standing.append(f"{entry['slice']}#{entry['replaced']}@{entry.get('memory', '?')}   "
                                    "(rule: replaced heading stands after the write)\n"
                                    f"    an earlier run of this drain replaced it ({entry.get('memory')!r}); it is a section again")
                break
    if not standing:
        return None
    print("REPLACED SECTION STANDS — a correction replaced a section and the section is in its slice again. "
          "The files of this run are WRITTEN: discard the working tree, fix the claim that wrote it back, and re-run. "
          "Exits 1.", file=sys.stderr)
    for note in standing:
        print(f"  {note}", file=sys.stderr)
    # Report() does not run after this refusal; the notes are what tells a reworded memory from a drop that failed to match.
    for note in run.reharvested_replaced:
        print(f"  {note}", file=sys.stderr)
    return 1


def report_home(run: Run, role: str | None, klass: str) -> str:
    """The class's files as the report names them, without an extension: a record keyed by it survives a flat file moving into
    its directory and a slice splitting into parts, which a slice's own path does not."""
    if role is None:
        return in_report(run, os.path.join(layout.shared_home(klass, run.project), klass))
    return in_report(run, os.path.join(layout.class_home(klass, role, run.project), CLASS_FILES[klass]))


def corrected_here(run: Run, paths: list[str]) -> bool:
    """Whether an earlier correction was applied into one of these slice files: what such a file holds is no single memory's claim
    any more (a correction of another memory sits in it), and a later claim of the file's own topic under a new heading is judged
    by the ordinary rules, which keep the correction and check it afterwards."""
    slices = {in_report(run, p) for p in paths}
    return any(e.get("slice") in slices for e in _earlier(run)["applied_corrections"])


def _in_home(home: str, path: str) -> bool:
    return path == home + ".md" or path.startswith(home + "/") or path.startswith(home + "-")


def _home_sections(home: str, project: str) -> dict[str, list[str]]:
    """Every section of the class's files at `home`, by heading, as the files hold them now."""
    found: dict[str, list[str]] = defaultdict(list)
    for stem in report_files(project, home):
        for path in sorted({*glob.glob(glob.escape(stem) + ".md"), *glob.glob(glob.escape(stem) + "/*.md"), *glob.glob(glob.escape(stem) + "-*.md")}):
            try:
                for heading, text in read_existing_slice(path)[1].items():
                    found[heading].append(text)
            except (OSError, UnicodeDecodeError):
                continue
    return found


def still_replaced(run: Run, entries: list[dict[str, str]]) -> list[dict[str, str]]:
    """The replaced texts the report keeps: one stays until its text is a section again (a revert put it back, and a pass over
    the old bundle is then the corpus's own text, a no-op) or its class has no files left."""
    kept = []
    for entry in entries:
        sections = _home_sections(entry["home"], run.project)
        if sections and not any(section_key(t) == entry["key"] for t in sections.get(entry["heading"], [])):
            kept.append(entry)
    return kept


def _outcome(present: dict[str, str], claim: dict, heading: str, key: str) -> str:
    """What the run did with a reharvested entry. The write is a no-op only where the files already hold the claim's text under
    its heading AND the claim replaces nothing else: a correction whose merge_target is another standing section overwrites
    that section with its text, whatever the claim's own heading holds, so it is written."""
    target = (claim.get("merge_target") or "").strip()
    if target and target != heading and target in present:
        return "written"
    held = present.get(heading)
    if held is not None and section_key(held.strip()) == key:
        return "not written (the slice already holds this text)"
    return "written"


def drop_replayed(run: Run) -> None:
    """A claim whose text an earlier replacement took out is that replacement, harvested again: a second pass over one drain's
    bundles (or a later drain over a memory nobody updated) brought the original back beside, or over, its correction
    (j82; the 2026-10-31 drain: 12 files changed by a second pass). It is not written, and the report names it
    (`superseded_harvests`) as it names a predecessor of a same-run correction. A correction whose merge_target still stands
    is a real replacement and stays: a revert is one, and the report names it (`reharvested_replaced`)."""
    earlier = _earlier(run)
    applied = earlier["applied_corrections"]
    entries = [e for e in earlier["replaced_sections"] if all(isinstance(e.get(k), str) for k in ("home", "heading", "key"))]
    # A correction applied before replaced_sections existed (one of the 2026-10-18 drain) is recorded only here: the slice it
    # wrote, the heading and the key of the text it replaced. Its home is read from the slice path, as _in_home reads it.
    legacy = [e for e in applied if all(isinstance(e.get(k), str) for k in ("slice", "replaced", "replaced_key"))]
    if not entries and not legacy:
        return
    for role, label, klass, topic, group in _groups(run):
        home = report_home(run, role, klass)
        mine = [e for e in entries if e["home"] == home] + [
            {"heading": e["replaced"], "key": e["replaced_key"]} for e in legacy if _in_home(home, e["slice"])]
        if not mine:
            continue
        present = existing_sections(slice_candidates(run, role, klass, topic))
        for claim in list(group):
            if is_retire(claim):
                continue
            key = section_key(claim_block(claim).split("\n", 1)[1].strip())
            heading = hygiene_substitute(claim_heading(claim), "replaced section heading", patterns_for(klass))[0]
            same_heading = [e for e in mine if e["heading"] == heading]
            if not same_heading:
                continue
            if "_body_as_written" in claim and not any(e["key"] == key for e in same_heading):
                # Its links were pointed at renamed topics by this run; the replaced text's key predates that.
                written = section_key(claim_block({**claim, "body": claim["_body_as_written"]}).split("\n", 1)[1].strip())
                if any(e["key"] == written for e in same_heading):
                    key = written
            where = f"{label}/{klass}:{topic}#{claim_heading(claim)}: memory {memory_ref(run, claim)}"
            if (claim.get("merge_target") or "").strip() in present:
                # Replaying a correction after a revert and a revert's first run are one claim to the corpus: nothing in it says
                # which (the revert's own record is pruned once its text stands). Said, written or not, so the pass is not silent.
                if any(e["key"] == key for e in same_heading):
                    run.reharvested_replaced.append(f"{where} re-applies a text an earlier replacement took out; {_outcome(present, claim, heading, key)} "
                                                    "(a revert, or a correction replayed after its revert)")
            elif any(e["key"] == key for e in same_heading):
                group.remove(claim)
                note_superseded(
                    run, claim, f"{label}/{klass}:{topic}", claim_heading(claim),
                    f"{where} is text an applied correction or supersede replaced (last-drain-report.json replaced_sections or "
                    f"applied_corrections); not written — update or delete {claim['topic']!r}")
            else:
                # The heading was replaced and this text is not the text it replaced: written unless the slice already holds it, and the replaced heading stands
                # again, which verify_replacements refuses for a run of this drain. Named here so the key says why it was no replay.
                run.reharvested_replaced.append(
                    f"{where} carries other text than the section {heading!r} a correction replaced (claim key {key}, replaced "
                    f"{', '.join(sorted({e['key'] for e in same_heading}))}); {_outcome(present, claim, heading, key)}")


GIT_TIMEOUT_S = 60


class HistoryUnreadable(Exception):
    """git could not say what a slice file held before: not the same as "it held nothing", which a fixture tree answers."""


def _git(directory: str, *argv: str) -> subprocess.CompletedProcess[bytes]:
    # The C locale: "not a repository" and "no commits yet" are told from a failure by git's own words, which a translated
    # catalog changes. The repository variables a hook or a rebase exports would point git at another repository, and a
    # configured signature check would add lines to the log this reads as hashes.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k not in ("LANGUAGE", "LC_ALL")}
    env["LC_ALL"] = "C"
    try:
        return subprocess.run(["git", "-c", "log.showSignature=false", "-c", "core.quotePath=false", "-C", directory, *argv], capture_output=True,
                              timeout=GIT_TIMEOUT_S, check=False, env=env)
    except (OSError, subprocess.SubprocessError) as exc:
        raise HistoryUnreadable(f"git {' '.join(argv)} in {directory}: {exc}") from exc


def _one_line(raw: bytes) -> str:
    return " ".join(raw.decode("utf-8", "replace").split())


def _nearest_directory(directory: str) -> str:
    """The directory itself or its nearest ancestor that exists: a commit that deleted a class's last slice took its
    directory with it, and git still answers for the path from above."""
    while not os.path.isdir(directory):
        parent = os.path.dirname(directory)
        if parent == directory:
            break
        directory = parent
    return directory


def history_paths(path: str, with_parts: bool = False) -> list[str]:
    """`path`, and with `with_parts` the budget parts `<stem>-<n>.md` the history of its directory ever held, deleted ones
    too (slice_candidates sees only those that exist)."""
    if not with_parts:
        return [path]
    directory, name = os.path.split(path)
    base = _nearest_directory(directory)
    rel = os.path.relpath(directory, base)
    log = _git(base, "log", "--format=", "--name-only", "--relative", "--", rel)
    if log.returncode:
        return [path] if _no_history(log) else _unreadable(f"git log of {directory}", log)
    pattern = re.compile(re.escape(name[:-3]) + r"-\d+\.md")
    found = {os.path.join(base, f) for f in log.stdout.decode("utf-8", "replace").split("\n") if f and pattern.fullmatch(os.path.basename(f))}
    return [path, *sorted(found)]


def _no_history(done: subprocess.CompletedProcess[bytes]) -> bool:
    err = done.stderr.decode("utf-8", "replace")
    return "not a git repository" in err or "does not have any commits yet" in err


def _unreadable(what: str, done: subprocess.CompletedProcess[bytes]) -> Any:
    raise HistoryUnreadable(f"{what} failed: {_one_line(done.stderr)}")


def committed_versions(path: str) -> list[tuple[dict[str, Any], dict[str, str]]]:
    """The (frontmatter, sections) of every committed version of the slice file `path` (newest first), deleted versions left out. A file
    in no repository, or in one with no commit yet, has none; any other git failure is HistoryUnreadable, since an
    unreadable history must not be read as an empty one."""
    directory, name = os.path.split(path)
    base = _nearest_directory(directory)
    rel = os.path.relpath(path, base)
    log = _git(base, "log", "--format=%H", "--diff-filter=AMR", "--", rel)
    if log.returncode:
        return [] if _no_history(log) else _unreadable(f"git log of {path}", log)
    versions = []
    for sha in log.stdout.decode().split():
        shown = _git(base, "show", f"{sha}:./{rel}")
        if shown.returncode:
            _unreadable(f"git show {sha}:{rel} in {base}", shown)
        # A version that is not UTF-8 reads as replacement characters, which no claim's text equals.
        versions.append(parse_slice(shown.stdout.decode("utf-8", "replace")))
    return versions


def earlier_home(run: Run) -> str | None:
    """For a project whose corpus the registry keeps in the operator, the project checkout the drain names, whose history
    holds the slices' texts from before the move (agent-fabric ADR-075 §5 rule 7): the operator's copy begins at its copy
    commit, so a curation made before it is seen nowhere else. None for any other project. HistoryUnreadable when the
    checkout cannot answer: none named, its `.agent-fabric/memory` not the pointer of this project (it may still hold the
    corpus itself, or another project's pointer), or a shallow clone, whose history stops short of the curation without
    saying so. Not a repository at all is as unreadable: this checkout is the only holder of those texts, so unlike a file in
    no repository its silence is not "held nothing"."""
    try:
        form = layout.registry_memory_form(run.project)
    except corpus_place.Misdeclared as exc:
        raise HistoryUnreadable(f"project {run.project!r}: {exc}") from None
    if form != corpus_place.OPERATOR:
        return None
    wc = layout.working_copy_for(run.project)
    if not wc:
        raise HistoryUnreadable(f"project {run.project!r} keeps its memory in the operator and no project checkout is named "
                                "(--working-copy): the earlier texts of a slice are in that checkout's history")
    try:
        named = corpus_place.read_pointer(wc)
    except corpus_place.Misdeclared as exc:
        raise HistoryUnreadable(f"project {run.project!r}: {exc}") from None
    if named != run.project:
        raise HistoryUnreadable(f"project {run.project!r}: {corpus_place.pointer_file(wc)} is not the pointer for this project "
                                f"({'no pointer' if named is None else 'it names ' + repr(named)}); the checkout {wc} is not the one "
                                "whose history holds its slices' earlier texts")
    shallow = _git(wc, "rev-parse", "--is-shallow-repository")
    if shallow.returncode:
        _unreadable(f"project {run.project!r}: git rev-parse --is-shallow-repository in {wc}", shallow)
    if shallow.stdout.strip() == b"true":
        raise HistoryUnreadable(f"project {run.project!r}: the checkout {wc} is a shallow clone, its history stops before the "
                                "curations the guard must read; fetch the whole history (git fetch --unshallow)")
    return wc


# The unit of the second guard of drop_undoing_curation is a SENTENCE of a paragraph (a list item, a table row and a line of a
# code block each their own), whitespace collapsed: a curation that re-wraps a paragraph moves no unit, where a line would, and
# one edited clause of a long paragraph moves one unit, where a paragraph would hold the whole update. A unit shorter than
# MIN_UNIT characters, a bold label alone (`**Why:**`) and the References/Anchors/Observed footers carry no knowledge and never count.
MIN_UNIT = 24
_FOOTER = re.compile(r"^\*(?:References|Anchors|Observed)\b")
_LABEL = re.compile(r"\*\*[^*]+\*\*:?")
_LIST_MARK = re.compile(r"^(?:[-*+]|\d+[.)])\s+")


def _opens_list(line: str) -> bool:
    """Whether a list item may follow `line` with no blank line between: it is a lead-in ("Steps:", "**Why:**") or a finished
    sentence. A re-wrap breaks a sentence anywhere inside it, so a line that does not end one never has an item after it ("the
    slice\n- it never writes", "to\n34. Then" are one sentence)."""
    return line.endswith((":", ".", "!", "?")) or bool(_LABEL.fullmatch(line))


def _marker_kind(line: str) -> str:
    """The kind of list marker a line opens with: one bullet character, or a number's delimiter ("1." and "34." are one kind)."""
    mark = _LIST_MARK.match(line)
    assert mark, line
    word = mark.group().strip()
    return "#" + word[-1] if word[0].isdigit() else word


# A sentence ends at a stop followed by a capital, digit, quote or backtick: "e.g. foo" and "v1.2 is out" stay whole.
# A list marker after a stop, a colon or a bold lead-in starts a unit too, in the joined paragraph as _opens_list does line by
# line: the two rules split at the same places, so a re-wrap moves no unit, except that a re-wrap which puts a marker of a kind the
# open list already uses at a line start is told from the next item by nothing (the list's items carry no closing stop), and a sublist of
# another kind under an unpunctuated parent item is read as such a re-wrap and merges into the parent (indentation is not read). Every unit loses a leading marker for the same reason.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9`*\[(\"'])|(?:(?<=[.!?:])|(?<=\*\*))\s+(?=(?:[-*+]|\d+[.)])\s)")


def section_units(text: str) -> list[str]:
    """The distinct units of a section's text, in order (see MIN_UNIT above)."""
    found: list[str] = []
    paragraph: list[str] = []
    fenced = False
    in_table = False
    kinds: list[str] = []      # the marker kinds of the open list, outermost first: a sublist is a deeper entry

    def flush(keep_list: bool = False) -> None:
        nonlocal in_table
        if paragraph:
            found.extend(_LIST_MARK.sub("", " ".join(u.split())) for u in _SENTENCE_END.split(" ".join(paragraph)))
            paragraph.clear()
        if not keep_list:
            kinds.clear()
        in_table = False
    for raw in text.split("\n"):
        line = raw.strip()
        if line.startswith("```"):
            flush()
            fenced = not fenced
        elif fenced:
            found.append(line)
        elif not line:
            flush()
        # A list marker opens a unit at the start of a block, with a kind of marker the open list already uses, or after a lead-in or a finished sentence
        # (_opens_list); a table row at the start of a block or inside a table. Elsewhere it is a re-wrap's line break inside
        # a sentence ("to\n34. Then", "slice\n- it never", "found\n| x"), and the paragraph runs on.
        elif line.startswith("|") and (not paragraph or in_table):
            flush()
            found.append(line)
            in_table = True
        elif _LIST_MARK.match(line) and (not paragraph or _opens_list(paragraph[-1]) or _marker_kind(line) in kinds):
            flush(keep_list=True)
            paragraph.append(_LIST_MARK.sub("", line))
            kind = _marker_kind(line)
            # Back at a kind of an outer level closes the sublists below it, so their kind is no longer a list's own ("34." in a
            # bullet item after a numbered sublist is a re-wrap again).
            if kind in kinds:
                del kinds[kinds.index(kind) + 1:]
            else:
                kinds.append(kind)
        else:
            paragraph.append(line)
    flush()
    units = (" ".join(u.split()) for u in found)
    return list(dict.fromkeys(u for u in units if len(u) >= MIN_UNIT and not _FOOTER.match(u) and not _LABEL.fullmatch(u)))


def reinstated_units(claim_text: str, current: list[str], earlier: list[str]) -> list[str]:
    """The units of `claim_text` that none of the `current` texts of the section holds and some `earlier` committed text did:
    what a curation took out and the claim brings back. A unit the section holds now, or one no commit ever held (the author's
    own new text), is not reinstated."""
    now = {u for text in current for u in section_units(text)}
    then = {u for text in earlier for u in section_units(text)}
    return [u for u in section_units(claim_text) if u not in now and u in then]


def replaced_by_retitle(heading: str, present: dict[str, str], brought: int, rewrite: bool) -> list[str]:
    """The sections of the slice a claim under a heading the slice lacks would take the place of, as the collision pass reads
    a retitle (ADR-050 rule 11): those that share a cue with the heading, and where there is none and the slice holds one
    memory's section alone, a drain bringing one claim to it, that section: the same memory rewritten under a new title.
    The caller has asked, as the pass does, whose they are; `rewrite` is whether the slice may be read as one memory's claim
    (no earlier correction was applied into it, which the pass refuses to rewrite)."""
    mates = [k for k in present if shares_cue(heading, k)]
    if not mates and rewrite and brought == 1 and len({re.sub(r" \(\d+\)$", "", k) for k in present}) == 1:
        mates = list(present)
    return mates


def clip(unit: str, width: int = 90) -> str:
    """Both ends of a long unit: a sentence is cut where a curation cut it, at its tail, and the head alone would not show which."""
    return unit if len(unit) <= width else f"{unit[:width // 2 - 2]} … {unit[-(width // 2 - 2):]}"


def drop_undoing_curation(run: Run) -> int | None:
    """A claim that is an EARLIER committed text of its section, and not the text the section holds now, is the author's
    memory harvested again after someone edited the section by hand (a review-fix commit on the drain's branch, round 1 of a project's review,
    2026-11-17: eleven slices back to the text of the drain before it, a closed thread reopened, two removed slices
    restored). The same-agent rule would supersede the curated section, and nothing in a report of earlier drains knows of
    a commit made by hand, so the tree's own history is read. The claim is not written and the report names it
    (`superseded_harvests`). An author who really means the older text again says so with a merge_target, which is
    authorised and skipped here; a memory whose text changed matches no earlier version whole and is held only if it carries a
    REINSTATED UNIT: one that no section it would replace holds now and an earlier commit of that section did (a curation
    removed it, and the author updated the memory without taking the curation in: a project's drain of 2026-12-28, two
    retitled same-agent memories). The sections it would replace are those of its heading, or of the retitle the collision
    pass would read.
    1 when git cannot say, with nothing written."""
    versions: dict[str, list[tuple[dict[str, Any], dict[str, str]]]] = {}
    from assembler.collisions import sole_author, _agent   # collisions imports this module
    try:
        groups = _groups(run)
        try:
            in_operator = layout.registry_memory_form(run.project) == corpus_place.OPERATOR
        except corpus_place.Misdeclared as exc:
            raise HistoryUnreadable(f"project {run.project!r}: {exc}") from None
        corpus = layout.roots.project_memory(run.project) if in_operator else None
        # Asked at the first claim that is compared and lives in the corpus, so a drain of domain slices, retirements and
        # merge_targets needs no checkout, as before.
        homes: list[str | None] = []

        def earlier(path: str) -> str | None:
            """`path` as the project checkout held it before the pointer, when it is a slice of the project's corpus."""
            rel = os.path.relpath(path, corpus) if corpus else os.pardir
            if rel == os.pardir or rel.startswith(os.pardir + os.sep):
                return None
            if not homes:
                homes.append(earlier_home(run))
            return os.path.join(corpus_place.pointer_file(homes[0]), rel)

        for role, label, klass, topic, group in groups:
            stem = topic_stem(run, role, klass, topic)
            candidates = slice_candidates(run, role, klass, topic)
            # The topic file itself even when a curation deleted it: a removed slice has no candidate left to read.
            # A role's flat class file too, which holds a lone topic.
            flat = [] if role is None else [os.path.join(layout.class_home(klass, role, run.project), f"{CLASS_FILES[klass]}.md")]
            paths = list(dict.fromkeys([*candidates, *history_paths(stem + ".md", with_parts=True), *flat]))
            twinned = False
            present = existing_sections(candidates)
            brought = len(group)
            for claim in list(group):
                if is_retire(claim) or (claim.get("merge_target") or "").strip():
                    continue
                heading = hygiene_substitute(claim_heading(claim), "replaced section heading", patterns_for(klass))[0]
                keys = {section_key(claim_block(claim).split("\n", 1)[1].strip())}
                if "_body_as_written" in claim:
                    keys.add(section_key(claim_block({**claim, "body": claim["_body_as_written"]}).split("\n", 1)[1].strip()))
                siblings = [k for k in present if k == heading or re.fullmatch(re.escape(heading) + r" \(\d+\)", k)]
                if any(section_key(present[k]) in keys for k in siblings):
                    continue
                if not twinned:
                    # Each path of the operator's corpus has its twin in the checkout's history: the same slice before it moved.
                    twins = [t for t in (earlier(p) for p in paths) if t]
                    if (twin_stem := earlier(stem + ".md")):
                        twins += history_paths(twin_stem, with_parts=True)
                    paths = list(dict.fromkeys([*paths, *twins]))
                    twinned = True
                for path in paths:
                    if path not in versions:
                        versions[path] = committed_versions(path)
                earlier_texts = [(old[h], h) for path in paths for meta, old in versions[path] for h in old
                                 # A file named `<topic>-<n>.md` may be another topic's own (a memory called `release-2`): the topic
                                 # it records decides, as is_budget_part does for the files that exist.
                                 if meta.get("topic") in (None, topic)]
                if any(h == heading and section_key(text) in keys for text, h in earlier_texts):
                    group.remove(claim)
                    note_superseded(
                        run, claim, f"{label}/{klass}:{topic}", claim_heading(claim),
                        f"{label}/{klass}:{topic}#{claim_heading(claim)}: memory {memory_ref(run, claim)} is a text of this section an earlier "
                        f"commit of its slice held, not the text it holds now{'' if siblings else ' (the section is gone)'}; not written "
                        f"— it would undo an edit made since. Update {claim['topic']!r}, or name the section in merge_target to "
                        "write the older text again")
                    continue
                replaced = siblings
                if not replaced and _agent(run, claim) == sole_author(run, role, klass, topic, candidates):
                    replaced = replaced_by_retitle(heading, present, brought, not corrected_here(run, candidates))
                back = reinstated_units(claim_block(claim).split("\n", 1)[1],
                                        [present[k] for k in replaced], [text for text, h in earlier_texts if h in {heading, *replaced}])
                if back:
                    group.remove(claim)
                    shown = "; ".join(f"“{clip(u)}”" for u in back[:3]) + (f"; and {len(back) - 3} more" if len(back) > 3 else "")
                    note_superseded(
                        run, claim, f"{label}/{klass}:{topic}", claim_heading(claim),
                        f"{label}/{klass}:{topic}#{claim_heading(claim)}: memory {memory_ref(run, claim)} carries {len(back)} sentence(s) of an "
                        f"earlier commit of this section that a curation took out and the section does not hold now: {shown}; not written "
                        f"— it would undo that curation. Update {claim['topic']!r} from the section as it stands, or name the section in "
                        "merge_target to write the older text again")
    except HistoryUnreadable as exc:
        print(f"SLICE HISTORY UNREADABLE — {exc}. This run wrote NOTHING and exits 1.", file=sys.stderr)
        return 1
    return None
