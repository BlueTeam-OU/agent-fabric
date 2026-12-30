"""tools/fabric/memory_history.py — a section's earlier versions, read from the corpus's own git history (agent-fabric ADR-049).

CONTRACT
  history(directory, rel, heading, withheld) -> History
      directory  a corpus root the index served (memory_index.Index.roots); rel the slice's path under it; heading the
                 section as the committed tree holds it now.
      The versions come from `git log` of the slice file on HEAD's own history and nowhere else: a working-tree edit, a
      branch HEAD does not contain and a file outside the root are never read (ADR-049 rule 6). Each version carries the
      date it held from, the date it was replaced and the short sha of the commit that replaced it.
      A section retitled by a drain (ADR-014) is followed to its old heading through the retitle record the drain wrote
      into the root's last-drain-report.json at the commit that retitled it, and only when that record names one old
      heading present in the file just before; otherwise the walk stops there and says why.
      `withheld(text)` is the caller's hygiene test: a past version it refuses is returned without its text, because the
      lists that lint applies today may be stricter than the ones the version was committed under.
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
    if blob is None:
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


def history(directory: str, rel: str, heading: str, withheld: Callable[[str], bool], rev: str) -> History:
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
                               else "that commit has no readable drain report to say whether it was a retitle"))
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
    for v in out.versions[1:]:
        if v.text is not None and withheld(v.text):
            v.text, v.withheld = None, True
    return out
