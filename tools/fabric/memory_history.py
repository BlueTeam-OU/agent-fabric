"""tools/fabric/memory_history.py — a section's earlier versions, read from the corpus's own git history (agent-fabric ADR-049).

CONTRACT
  history(directory, rel, heading, judge, rev) -> History
      directory  a corpus root the index served (memory_index.Index.roots); rel the slice's path under it; heading the
                 section as the commit `rev` holds it; rev the commit the index was read at, never "whatever HEAD is now".
      judge      a factory for the hygiene test, called only when a version older than the current one exists: the test
                 refuses text today's lint lists refuse, and a refused past version is returned without its text.
      The versions come from `git log --first-parent` of the slice file from `rev` and nowhere else: a working-tree edit, a
      branch `rev` does not contain, the commits a merge brought in (they are not versions the corpus held, and their dates
      interleave with the line's own) and a file outside the root are never read (ADR-049 rule 6). Each version carries the
      date it held from, the date it was replaced and the short sha of the commit that replaced it.
      Where a heading is absent in an older commit, the commit that introduced it decides, by the root's
      last-drain-report.json AS THAT COMMIT WROTE IT (a report the commit left as it was belongs to an earlier drain and says
      nothing about this commit): a report it changed that names no retitle of the heading means the commit created the
      section ("first written"); one that names exactly one older heading present in the file just before is followed to
      it (ADR-014); one that names several, or none usable, stops the walk, said; a commit that wrote no readable report
      stops it too, because a creation cannot then be told from a retitle by hand.
  Raises committed_tree.CommittedTreeError (one line) when git cannot answer: unknown stays unknown.
  Nothing is written, no network, no model."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Callable

import committed_tree
from assembler.slices import parse_slice

LOG_TIMEOUT_S = 30
SHOW_TIMEOUT_S = 30
MAX_COMMITS = 200          # a slice file is rewritten by drains: a longer log is cut, said, rather than walked for minutes
REPORT = "last-drain-report.json"


@dataclass
class Version:
    """One text the section held. `held_from` is the date of the oldest commit that has this text; the version that replaced it
    is the next newer one, so `replaced_by` is that version's own first commit."""
    text: str | None                 # None: withheld
    held_from: str
    first_sha: str
    until: str = ""                  # "" for the current version, which nothing replaced
    replaced_by: str = ""
    withheld: bool = False


@dataclass
class History:
    versions: list[Version] = field(default_factory=list)      # newest first; [0] is the version the index serves now
    note: str = ""                                              # how the walk ended, one line
    complete: bool = False                                      # the walk reached the file's first commit: nothing older exists to find


def _top(directory: str) -> tuple[str, str]:
    top = committed_tree.git(directory, ["rev-parse", "--show-toplevel"], LOG_TIMEOUT_S).decode("utf-8", "surrogateescape").strip()
    return top, os.path.relpath(os.path.realpath(directory), os.path.realpath(top))


def _blob(top: str, sha: str, path: str) -> bytes | None:
    """The file at a commit, or None when the commit has none. Only a missing path is None; any other git failure raises."""
    exists = committed_tree.git(top, ["ls-tree", "-z", sha, "--", path], SHOW_TIMEOUT_S)
    if not exists:
        return None
    return committed_tree.git(top, ["show", f"{sha}:{path}"], SHOW_TIMEOUT_S)


def _parent_blob(top: str, sha: str, path: str) -> bytes | None:
    """The file at the first parent of `sha`; None only when the parent has no such file. A git failure raises (unknown stays unknown).
    Called only for a commit that has an older entry in the slice's first-parent log (history's `i > 0`), so its first parent exists:
    for the oldest entry, which may be a root commit, the lookup would fail and raise."""
    return _blob(top, f"{sha}^1", path)


def _sections(blob: bytes | None) -> dict[str, str] | None:
    if blob is None:
        return None
    try:
        return parse_slice(blob.decode("utf-8"))[1]
    except UnicodeDecodeError:
        return None


CREATED, FOLLOWED, AMBIGUOUS, UNKNOWN = "created", "followed", "ambiguous", "unknown"


def _old_heading(top: str, sha: str, report_path: str, heading: str, before: dict[str, str] | None) -> tuple[str, str | None]:
    """What commit `sha`'s drain report says of `heading`, with the older heading when it is one: (FOLLOWED, old) when exactly one old
    heading it names was in the file just before; (CREATED, None) when the report exists and no retitle record names the heading, so
    the commit added it; (AMBIGUOUS, None) when a record names it and no single older heading can be told; (UNKNOWN, None) when there
    is no readable report: a missing report cannot tell a creation from a retitle."""
    blob = _blob(top, sha, report_path)
    if blob is None or blob == _parent_blob(top, sha, report_path):
        # Unchanged by this commit: it is the report of an earlier drain, which cannot say what this commit did.
        return UNKNOWN, None
    try:
        records = json.loads(blob.decode("utf-8")).get("retitles")
    except (UnicodeDecodeError, ValueError, AttributeError):
        return UNKNOWN, None
    if not isinstance(records, list):
        return UNKNOWN, None
    named = [r for r in records if isinstance(r, dict) and r.get("new_heading") == heading]
    if not named:
        return CREATED, None
    olds = {r.get("old_heading") for r in named}
    olds = {o for o in olds if isinstance(o, str) and before is not None and o in before}
    return (FOLLOWED, next(iter(olds))) if len(olds) == 1 else (AMBIGUOUS, None)


def history(directory: str, rel: str, heading: str, judge: Callable[[], Callable[[str], bool]], rev: str) -> History:
    top, prefix = _top(directory)
    path = os.path.normpath(os.path.join(prefix, rel)) if prefix != "." else rel
    report_path = os.path.normpath(os.path.join(prefix, REPORT)) if prefix != "." else REPORT
    log = committed_tree.git(top, ["log", "--first-parent", f"--max-count={MAX_COMMITS + 1}", "--format=%H %cs", rev, "--", path], LOG_TIMEOUT_S)
    commits = [tuple(line.split(" ", 1)) for line in log.decode("utf-8", "replace").splitlines() if line.strip()]
    out = History()
    if not commits:
        out.note = "no commit of the corpus's history holds this slice file"
        return out
    cut = len(commits) > MAX_COMMITS
    commits = commits[:MAX_COMMITS]
    current = heading
    for i, (sha, date) in enumerate(commits):
        found = _sections(_blob(top, sha, path))
        text = found.get(current) if found is not None else None
        if text is None and i > 0:
            verdict, old = _old_heading(top, commits[i - 1][0], report_path, current, found)
            if old is not None:
                current, text = old, found[old]
            elif verdict == CREATED:
                out.complete = True
                out.note = f"first written {commits[i - 1][1]} in {commits[i - 1][0][:7]}"
                break
            else:
                out.note = (f"not followed further back: before {commits[i - 1][0][:7]} the file holds no section under this heading, and "
                            + ("the retitle record of that commit names no single older heading" if verdict == AMBIGUOUS
                               else "that commit wrote no readable drain report to say whether it was a retitle"))
                break
        if text is None:
            out.note = "the section is not in the committed file at the commit the index was read at"
            break
        if out.versions and out.versions[-1].text == text:
            out.versions[-1].held_from, out.versions[-1].first_sha = date, sha
        else:
            out.versions.append(Version(text, date, sha))
    else:
        out.complete = not cut
        out.note = (f"older commits not read: the log was cut at {MAX_COMMITS}" if cut
                    else f"first written {out.versions[-1].held_from} in {out.versions[-1].first_sha[:7]}")
    # Each version that is not the newest was replaced by its newer neighbour's first commit.
    for newer_v, older_v in zip(out.versions, out.versions[1:]):
        older_v.until, older_v.replaced_by = newer_v.held_from, newer_v.first_sha[:7]
    if out.versions[1:]:
        withheld = judge()
        for v in out.versions[1:]:
            if v.text is not None and withheld(v.text):
                v.text, v.withheld = None, True
    return out
