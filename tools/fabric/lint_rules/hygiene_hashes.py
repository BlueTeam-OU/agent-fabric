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
`AbCd01`), as the name patterns' `[0-9]*` does; a project's does not, as the project rule's boundary does not. A name of
two words or more also matches glued to further letters or digits (`AbCdXy`, `KEY_ABCDXY`, `ab-cdxy`), as the operator's
pattern for a first and last name joined takes any tail (`[a-z0-9]*`): such a name's hash is kept again under
`name_prefixes`, and a run whose token starts with it, from the start of a word, is refused. A one-word name is not
(`abxy` is another word, as the name patterns' boundary says), so this adds no match the operator's patterns would not.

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
# project's id in every spelling. `name_prefixes` is the subset of `names` of two words or more, judged with `names`:
# the ones that also match with a letter tail. A kind of its own, not a length floor on `names`: a long one-word name
# would then take a tail the operator's patterns do not give it.
KINDS = ("names", "name_prefixes", "projects", "programs")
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
    """{"max_words": int, and each of KINDS ("names", "name_prefixes", "projects", "programs"): a frozenset of hex
    digests}; HashesError naming what is wrong, a kind missing included."""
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
        if values is None:
            raise HashesError(f"has no {kind}; regenerate it with fabric-hygiene export-hashes")
        if not isinstance(values, list) or not all(isinstance(v, str) and HEX64.fullmatch(v) for v in values):
            raise HashesError(f"{kind} is not a list of sha256 hex digests")
        out[kind] = frozenset(values)   # frozen: a hashable key for glued_to_name()'s cache
    return out


# Which gaps between two words join them into one spelling. A project's: the one separator its id is written with, or the
# UPPER_SNAKE underscore (project_name_findings' two patterns). A name's: that, or a run of spaces, as "first last" (the
# name patterns' `\s+`). Any other gap ends the run: `ab-cd/ef` is a path, not the id ab-cd-ef, and
# `"ab-cd" + "-ef"` is how a module spells a binary named for a project that the literal rule would refuse whole.
PROJECT_GAP = re.compile(r"[-_.]")
NAME_GAP = re.compile(r"[-_.]|[^\S\n]+")


@functools.lru_cache(maxsize=1 << 16)
def glued_to_name(token: str, before: int, prefixes: frozenset) -> bool:
    """Whether a prefix of `token` that ends past `before` and short of its end is a `name_prefixes` hash. One hasher
    fed a character at a time and copied for each prefix's digest, so a run costs time and memory linear in its length,
    and no prefix is kept: hashing each prefix whole through token_hash's cache kept every prefix of every word as a
    key, memory quadratic in a word's length (a 20,000-character hex run was about 200 MB). The digests are
    token_hash's own: the same scheme prefix, the same UTF-8 bytes. Cached on the whole run, bounded: the scan meets
    the same runs line after line, and the cache holds each run once, never its prefixes."""
    h = _PREFIX.copy()
    h.update(token[:before].encode("utf-8"))
    for ch in token[before:-1]:
        h.update(ch.encode("utf-8"))
        if h.copy().hexdigest() in prefixes:
            return True
    return False


def line_hits(line: str, doc: dict, kinds: tuple[str, ...]) -> list[tuple[str, str]]:
    """(kind, the run's text as it stands in the line) for each run of words whose token is in doc[kind], one pass over
    the line for every kind, the longest run at each place and none inside one already said. A `projects` run lying
    wholly inside a run spelled exactly as a declared program is not one; a `names` run also matches with its digit tail
    dropped, and, where its token starts with a `name_prefixes` hash, with any tail."""
    words = [(m.start(), m.end(), m.group(0).casefold()) for m in WORD_RE.finditer(line)]
    prefixes = doc.get("name_prefixes") if "names" in kinds else None
    prefixes = prefixes if isinstance(prefixes, frozenset) or not prefixes else frozenset(prefixes)
    # start, end, hash, hash less a digit tail, project-joined, glued to a two-word name
    runs: list[tuple[int, int, str, str | None, bool, bool]] = []
    for i in range(len(words)):
        token, narrow = "", True
        for j in range(i, min(i + doc["max_words"], len(words))):
            if j > i:
                gap = line[words[j - 1][1]:words[j][0]]
                if not NAME_GAP.fullmatch(gap):
                    break
                narrow = narrow and bool(PROJECT_GAP.fullmatch(gap))
            before = len(token)
            token += words[j][2]
            bare = token.rstrip("0123456789")
            # Only the prefixes that end inside this run's last word: one that ends at an earlier word's end is a
            # shorter run's whole token, judged there, and one that is the whole token is `names`' own.
            glued = bool(prefixes) and glued_to_name(token, before, prefixes)
            runs.append((words[i][0], words[j][1], token_hash(token),
                         token_hash(bare) if bare and bare != token else None, narrow, glued))
    found: list[tuple[int, int, str]] = []
    if "projects" in kinds:
        for a, b, h, _bare, narrow, _glued in runs:
            # A program's hash is of its exact spelling, as project_name_findings' program pattern is case-sensitive:
            # hashed only around a project hit, which is rare, never for every run of every line.
            if narrow and h in doc["projects"] and not any(
                    pn and pa <= a and b <= pb and token_hash(line[pa:pb]) in doc["programs"]
                    for pa, pb, _h, _b, pn, _g in runs):
                found.append((a, b, "projects"))
    if "names" in kinds:
        found += [(a, b, "names") for a, b, h, bare, _narrow, glued in runs
                  if glued or h in doc["names"] or bare in doc["names"]]
    hits: list[tuple[str, str]] = []
    said: list[tuple[int, int]] = []
    for a, b, kind in sorted(found, key=lambda x: (x[0], -x[1])):
        if not any(sa <= a and b <= sb for sa, sb in said):
            said.append((a, b))
            hits.append((kind, line[a:b]))
    return hits
