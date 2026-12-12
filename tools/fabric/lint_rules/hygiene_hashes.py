"""tools/fabric/lint_rules/hygiene_hashes.py — the operator's private literals, judged in the engine's text without them
(agent-fabric ADR-050 §5 rule 12, A 2026-12-12).

After move-plan step D the fleet's hygiene list and the projects registry are the operator's alone, so agent-fabric's CI
cannot run the literal rules on its own pull requests. tools/fabric/hygiene-hashes.json carries, instead of each literal,
sha256(SCHEME + ":" + normalised literal): the person names and handles the list's entries name (`literals`) and every
project id and repository name the registry holds. This module is the one definition of the normalisation and the hash,
read by the lint and by the generator (tools/fabric/hygiene.py), so the two can never drift into two spellings.

The spellings: a literal and a text are both cut into words (runs of letters and digits), and a run of up to
`max_words` consecutive words is joined and lowercased, so "ab-cd", "AB_CD", "ab.cd", "abcd" and "AbCd" are one token:
what the name rule's `[-_.]?` and case flag and the project rule's case flag and UPPER_SNAKE form refuse, and the few
spellings of that family they do not (an id's `-` written as `.`).
Two words join only across one `-`, `_` or `.` (PROJECT_GAP), and for a name across spaces too ("Ab Cd", the name
pattern's `\\s+`, NAME_GAP); any other gap ends the run. A name's token also matches with a tail of digits (`ab1`,
`AbCd01`), as the name patterns' `[0-9]*` does; a project's does not, as the project rule's boundary does not. Not caught
here: a literal glued to further letters with no separator (`abcdxyz`), which only the operator's own regex (its CI)
refuses.

The trade-off, accepted by the owner: an unkeyed hash lets anyone holding a guess confirm it against the public file.
It never lets a reader list the names, and a keyed hash would need a secret in agent-fabric's CI, which runs a pull
request's code."""
from __future__ import annotations

import functools
import hashlib
import json
import re

SCHEME = "agent-fabric-hygiene/v1"
HASHES_FILE = "tools/fabric/hygiene-hashes.json"
# The kinds the file keeps apart: each is judged on its own surfaces (lint_rules/docs.py hashed_findings), and
# `programs` exempts, as a project's declared program does in project_name_findings. A program is hashed as it is
# spelled (token_hash of the exact name), not normalised: a program named as its project would otherwise exempt the
# project's id in every spelling.
KINDS = ("names", "projects", "programs")
WORD_RE = re.compile(r"[^\W_]+")
HEX64 = re.compile(r"[0-9a-f]{64}")
# The prefix hashed once and copied per token: the scan hashes every run of words of every line it reads.
_PREFIX = hashlib.sha256((SCHEME + ":").encode("utf-8"))


def normalise(text: str) -> str:
    """The token every spelling of `text` shares: its words, joined, case-folded."""
    return "".join(WORD_RE.findall(text)).casefold()


def word_count(text: str) -> int:
    return len(WORD_RE.findall(text))


@functools.lru_cache(maxsize=None)
def token_hash(token: str) -> str:
    """sha256 of the scheme and an already normalised token. Cached: a scan meets the same few thousand words again
    and again, and the hash was most of the rule's time."""
    h = _PREFIX.copy()
    h.update(token.encode("utf-8"))
    return h.hexdigest()


def literal_hash(literal: str) -> str:
    return token_hash(normalise(literal))


class HashesError(ValueError):
    """A hashes file that cannot be read, does not parse or is not this scheme: it judges nothing, so it is a finding."""


def load(path: str) -> dict:
    """{"max_words": int, "names": set, "projects": set, "programs": set}; HashesError naming what is wrong."""
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except OSError as exc:
        raise HashesError(f"cannot be read ({exc.strerror or exc})") from None
    except ValueError as exc:
        raise HashesError(f"does not parse ({exc})") from None
    if not isinstance(doc, dict) or doc.get("scheme") != SCHEME:
        raise HashesError(f"is not scheme {SCHEME!r}; regenerate it with fabric-hygiene export-hashes")
    max_words = doc.get("max_words")
    if not isinstance(max_words, int) or isinstance(max_words, bool) or max_words < 1:
        raise HashesError("max_words is not a positive integer")
    out: dict = {"max_words": max_words}
    for kind in KINDS:
        values = doc.get(kind)
        if not isinstance(values, list) or not all(isinstance(v, str) and HEX64.fullmatch(v) for v in values):
            raise HashesError(f"{kind} is not a list of sha256 hex digests")
        out[kind] = set(values)
    return out


# Which gaps between two words join them into one spelling. A project's: the one separator its id is written with, or the
# UPPER_SNAKE underscore (project_name_findings' two patterns). A name's: that, or a run of spaces, as "first last" (the
# name patterns' `\s+`). Any other gap ends the run: `ab-cd/ef` is a path, not the id ab-cd-ef, and
# `"ab-cd" + "-ef"` is how a module spells a binary named for a project that the literal rule would refuse whole.
PROJECT_GAP = re.compile(r"[-_.]")
NAME_GAP = re.compile(r"[-_.]|[^\S\n]+")


def line_hits(line: str, doc: dict, kinds: tuple[str, ...]) -> list[tuple[str, str]]:
    """(kind, the run's text as it stands in the line) for each run of words whose token is in doc[kind], one pass over
    the line for every kind, the longest run at each place and none inside one already said. A `projects` run lying
    wholly inside a run spelled exactly as a declared program is not one; a `names` run also matches with its digit tail
    dropped."""
    words = [(m.start(), m.end(), m.group(0).casefold()) for m in WORD_RE.finditer(line)]
    runs: list[tuple[int, int, str, str | None, bool]] = []   # start, end, hash, hash less a digit tail, project-joined
    for i in range(len(words)):
        token, narrow = "", True
        for j in range(i, min(i + doc["max_words"], len(words))):
            if j > i:
                gap = line[words[j - 1][1]:words[j][0]]
                if not NAME_GAP.fullmatch(gap):
                    break
                narrow = narrow and bool(PROJECT_GAP.fullmatch(gap))
            token += words[j][2]
            bare = token.rstrip("0123456789")
            runs.append((words[i][0], words[j][1], token_hash(token),
                         token_hash(bare) if bare and bare != token else None, narrow))
    found: list[tuple[int, int, str]] = []
    if "projects" in kinds:
        for a, b, h, _bare, narrow in runs:
            # A program's hash is of its exact spelling, as project_name_findings' program pattern is case-sensitive:
            # hashed only around a project hit, which is rare, never for every run of every line.
            if narrow and h in doc["projects"] and not any(
                    pn and pa <= a and b <= pb and token_hash(line[pa:pb]) in doc["programs"] for pa, pb, _h, _b, pn in runs):
                found.append((a, b, "projects"))
    if "names" in kinds:
        found += [(a, b, "names") for a, b, h, bare, _narrow in runs if h in doc["names"] or bare in doc["names"]]
    hits: list[tuple[str, str]] = []
    said: list[tuple[int, int]] = []
    for a, b, kind in sorted(found, key=lambda x: (x[0], -x[1])):
        if not any(sa <= a and b <= sb for sa, sb in said):
            said.append((a, b))
            hits.append((kind, line[a:b]))
    return hits
