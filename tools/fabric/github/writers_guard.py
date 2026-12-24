"""What review_coverage's check of the drain's writers file needs from the rest of the engine, held here so that arm.py's import closure
stays inside the boundary arm.json names (j344, the owner's decision of 2026-12-24 after #925 pulled corpus_place, layout, lint_rules,
the assembler and the gzcoord carrier into it).

Each name below is a copy of one the engine owns, and tests/test_writers_guard.py holds each equal to its original, so a change there
that this file does not follow is a red test, never a silent disagreement. Nothing here imports another engine module: the file is in the
boundary by the word `guard` in its name (arm.json's last alternative), and its own imports would have to be as well.
"""
from __future__ import annotations

import re

# corpus_place: where a project's registry entry says its memory corpus is.
DEFAULT_MEMORY = ".agent-fabric/memory"
WORKING_COPY = "working-copy"
OPERATOR = "operator"
# layout.PROJECT_MEMORY_SUBDIR, as path segments.
PROJECT_MEMORY_SEGMENTS = (".agent-fabric", "memory")
# lint_rules.docs.OPERATOR_PROJECT_ID
OPERATOR_PROJECT_ID = "blueteam-fabric"
# gzcoord.carrier.roster.HOST_RE / LOGIN_RE
HOST_RE = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?")
LOGIN_RE = re.compile(r"[a-z_][a-z0-9_-]{0,31}")


class Misdeclared(ValueError):
    """corpus_place.Misdeclared: a `memory` value that is neither form."""


def registry_form(entry: object, project: str) -> str:
    """corpus_place.registry_form: WORKING_COPY or OPERATOR for a registry entry of `project`; Misdeclared for any other value."""
    value = entry.get("memory") if isinstance(entry, dict) else None
    if value is None or value == DEFAULT_MEMORY:
        return WORKING_COPY
    if value == f"projects/{project}/memory":
        return OPERATOR
    raise Misdeclared(f"project {project!r}: registry `memory` is {value!r}")


def section_headings(text: str) -> set[str]:
    """The headings assembler.slices.parse_slice(text)[1] has: the `## ` sections of the body after a leading frontmatter block."""
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    body = text[match.end():] if match else text
    return {part.partition("\n")[0].strip() for part in re.split(r"^## ", body, flags=re.M)[1:]}
