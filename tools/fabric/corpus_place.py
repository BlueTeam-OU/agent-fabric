"""tools/fabric/corpus_place.py — where a project declares its memory corpus to be (agent-fabric ADR-075).

Two declarations, one spelling each, read here and nowhere else so the layout, lint and the commit hooks cannot
disagree about them:

  registry   the project's `memory` value in the operator's projects/registry.json: DEFAULT (`.agent-fabric/memory`,
             in the working copy; also an entry with no `memory`) or operator_value(<id>) (`projects/<id>/memory`, in the
             operator repository, <id> the entry's own key). Anything else is Misdeclared.
  pointer    in the project's tree, a regular FILE at POINTER_PATH (the very path the default corpus would be a directory
             at) whose one line is pointer_line(<id>). git cannot hold a file and a directory at one path, so a commit
             cannot add a slice there without removing the pointer in the same commit; an engine from before ADR-075
             cannot make the directory either.

No I/O but the pointer's own read, no import of the engine's modules: the hooks load this beside a checkout they serve.
"""
from __future__ import annotations

import os
import re

DEFAULT = ".agent-fabric/memory"
POINTER_PATH = DEFAULT
POINTER_PREFIX = "operator:"
WORKING_COPY = "working-copy"
OPERATOR = "operator"
# A registry key is a path segment of the operator's tree (projects/<id>/), so it holds no slash and no whitespace.
_POINTER_RE = re.compile(r"operator:projects/([^/\s]+)/memory")


class CorpusElsewhere(LookupError):
    """The working copy says the corpus is in the operator (its pointer, or a pointer that is not one) and the
    registry this run reads does not, or cannot be asked: no corpus is read there, and nothing is written there. A
    LookupError, so every reader that already takes "no working copy known" as "no corpus here" takes this the same
    way; a writer refuses. Defined here, not in layout, so a reader whose layout did not load can still raise it."""


class Misdeclared(ValueError):
    """A `memory` value or a pointer that is neither form: the corpus's place is unknown, and nothing may be written
    on a guess."""


def operator_value(project: str) -> str:
    return f"projects/{project}/memory"


def pointer_line(project: str) -> str:
    return POINTER_PREFIX + operator_value(project)


def registry_form(entry: object, project: str) -> str:
    """WORKING_COPY or OPERATOR for a registry entry of `project` (its current id); Misdeclared for any other value."""
    value = entry.get("memory") if isinstance(entry, dict) else None
    if value is None or value == DEFAULT:
        return WORKING_COPY
    if value == operator_value(project):
        return OPERATOR
    raise Misdeclared(f"project {project!r}: registry `memory` is {value!r}; it is {DEFAULT!r} or "
                      f"{operator_value(project)!r} (agent-fabric ADR-075 §5 rule 1)")


def parse_pointer(text: str, where: str = POINTER_PATH) -> str:
    """The project id a pointer's text names; Misdeclared when it is not exactly one pointer line."""
    body = text[:-1] if text.endswith("\n") else text
    m = _POINTER_RE.fullmatch(body)
    if not m:
        raise Misdeclared(f"{where}: a file here is the pointer to the operator's corpus, one line "
                          f"`{POINTER_PREFIX}projects/<id>/memory`; it holds {body[:80]!r} (agent-fabric ADR-075 §5 rule 3)")
    return m.group(1)


def pointer_file(working_copy: str) -> str:
    return os.path.join(working_copy, *POINTER_PATH.split("/"))


def read_pointer(working_copy: str) -> str | None:
    """The project id the pointer in `working_copy` names; None when the path is not a regular file (a corpus directory,
    or nothing). Misdeclared for a file that is no pointer, or one that cannot be read: a file there means a corpus is
    elsewhere, and an unreadable one must not read as "no pointer"."""
    path = pointer_file(working_copy)
    if os.path.isdir(path) or not os.path.lexists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read(4096)
    except (OSError, UnicodeDecodeError) as exc:
        raise Misdeclared(f"{path}: the pointer cannot be read ({exc})") from None
    return parse_pointer(text, path)


def working_copy_corpus(working_copy: str) -> str:
    """The corpus of a checkout whose project this run does not know: its own .agent-fabric/memory when that is a
    directory or nothing, CorpusElsewhere when it is the pointer (agent-fabric ADR-075 §5 rules 1 and 3). With no
    registry entry to ask, the pointer is the only word on where the corpus is, and the working copy is never assumed
    over it. A file there that is no pointer is CorpusElsewhere too, as layout.project_memory_place has it: a reader
    takes a LookupError as no corpus, where a Misdeclared would end it."""
    try:
        named = read_pointer(working_copy)
    except Misdeclared as exc:
        raise CorpusElsewhere(str(exc)) from None
    if named is not None:
        raise CorpusElsewhere(
            f"{pointer_file(working_copy)} points to the operator's {operator_value(named)}, and the project of "
            f"{working_copy} is not known to this run; no corpus is read or written in the working copy. Work from a "
            f"checkout the registry names, with the operator clone beside it (agent-fabric ADR-075 §5 rule 3)")
    return pointer_file(working_copy)
