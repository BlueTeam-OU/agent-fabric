"""What review_coverage's check of the drain's writers file needs from the rest of the engine, held here so that arm.py's import closure
stays inside the boundary arm.json names (j344, the owner's decision of 2026-12-24 after #925 pulled corpus_place, layout, lint_rules,
the assembler and the gzcoord carrier into it).

Each name below is a copy of one the engine owns, and tests/test_writers_guard.py holds each equal to its original, so a change there
that this file does not follow is a red test, never a silent disagreement. Nothing here imports another engine module: the file is in the
boundary by the word `guard` in its name (arm.json's last alternative), and its own imports would have to be as well.
"""
from __future__ import annotations

import json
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


def decode_scalar(text: str) -> str:
    """assembler.slices.decode_scalar. The walk below must decode as parse_slice does: `origin: ""` is an empty value there (falsy,
    so an indented line after it continues nothing), and read raw it is the two characters `""`, truthy, and the walk refused a
    file the assembler reads."""
    text = text.strip()
    if text.startswith('"'):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text.strip('"')
    return text


class SliceUnreadable(ValueError):
    """The slice's frontmatter is a shape assembler.slices.parse_slice cannot take (it raises there): the file is no slice."""


def section_headings(text: str) -> set[str]:
    """The headings assembler.slices.parse_slice(text)[1] has: the `## ` sections of the body after a leading frontmatter block.
    SliceUnreadable where parse_slice raises on the frontmatter: the walk below keeps its shape (a scalar key followed by a list item,
    an `origin` continuation with no mapping to continue), so a file the assembler cannot read is a reason in the gate, never a pass."""
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    body = text
    if match:
        body = text[match.end():]
        current = None
        meta: dict = {}
        try:
            for line in match.group(1).split("\n"):
                stripped = line.strip()
                if line.startswith("  - ") and current:
                    item = line[4:].strip()
                    if current == "origin" and ":" in item:
                        k, _, v = item.partition(":")
                        meta.setdefault("origin", []).append({k.strip(): decode_scalar(v)})
                    else:
                        meta.setdefault(current, []).append(decode_scalar(item))
                elif current == "origin" and line.startswith("    ") and ":" in stripped and meta.get("origin"):
                    k, _, v = stripped.partition(":")
                    meta["origin"][-1][k.strip()] = decode_scalar(v)
                elif ":" in line and not line.startswith(" "):
                    key, _, value = line.partition(":")
                    current = key.strip()
                    value = value.strip()
                    meta[current] = [] if value == "" else decode_scalar(value)
        except (AttributeError, TypeError):
            raise SliceUnreadable("the frontmatter is not a shape the assembler reads") from None
    return {part.partition("\n")[0].strip() for part in re.split(r"^## ", body, flags=re.M)[1:]}
