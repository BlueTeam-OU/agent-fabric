"""tools/fabric/github/review_coverage.py — the v2 review marker and the coverage block, read and written in ONE place
(agent-fabric ADR-065 §2 C, §5 rules 4-5). post_review.py writes them; pr_review_status's classify, results.py and
last_checkpoint (below) read them. No reader has a second parser: two readings of the same line are how a review
counts for one tool and not for the next.

THE MARKER, the first line of a posted review:
    <!-- agent-fabric-review v2 base=<sha40> head=<sha40> card=<sha40> config=<sha256hex> engine=<engine> -->
`base` and `head` are the range the review read, `card` the commit its project card was read at (a re-review reads
the card at card_base, not at the range's base) and `config` the hash of what produced it (agent file, the card at
`card`, brief renderer). `engine` is the control plane's commit that rendered the brief, `<sha40>-dirty` when a
review-machinery path differed from it, or `unknown` (review_brief.engine_state, ADR-065 §5 rule 8); a marker posted
before that rule has none, and still reads, with Marker.engine None. It is read as the WHOLE first line and nothing else: a marker-like line further down is the report's
text, never the review's.

THE ADJUDICATION LINE, the second line of a v2 review that post_review accepted on a base that is neither the merge-base
nor the last checkpoint's head (REQUEST 01a1cf77): its base is the head of an earlier review that raised findings, and
its machine lines are Judgement:s of those findings and `Finding: none`. It judges the findings raised on its base, at
the commit it read; it is never a link of a review chain and never a checkpoint (arm_findings, review_checkpoint).
Whether it is coverage of its head is its block's to say, as for any v2 review. Like the marker, it is read only where
post_review writes it, and a report line that looks like it is refused by marker_like_lines.

THE BLOCK, one fenced block whose info string is `agent-fabric-coverage v1`, JSON:
    {"paths": {"<path>": {"status": "read"|"not read", "reason": str}}, "lenses": {"<lens>": "applied"|"not applied"},
     "default": {"status": "read"|"not read", "reason": str}}
`reason` is required when a path is "not read". `default` is optional: the entry of every path of the range the block
does not name, so a block's size does not grow with the paths a reviewer treated alike (a memory drain's thousand).
It is a key of its own, not a path called "*", because a file may be called that. A path named in "paths" is read by
its own entry whatever the default says; a default that is "not read" makes the review partial (Coverage.complete),
since the block alone cannot say that no path falls under it. Exactly one block per review: the report is model output, and a second
block (in a longer fence, a blockquote or a list item included) leaves which one the reader means a guess, so any
line that opens a second one makes the whole block unreadable.

WHAT A READER MAY COUNT. A v2 review is coverage of its head only when marker and block both read and every path is
"read" (Review.counts). A review that does not read is not counted and is not an error: unknown stays unknown, and
the caller shows it (classify's `partial`). v1 is not handled here; it counts as before and is never a checkpoint.

A writers file (drain-writers.json, the drain's record of who wrote each slice section, j360) marked "not read" counts as read when its
blob at the head passes writers_problem's check of its closed shape: the machine reads what a reviewer cannot page. Only at the paths
writers_files_for names from the control plane's registry and layout, never from the tree under review.

A path an imported history brought in (policies/signing.json `imported`, ADR-057 §5 rule 10) counts as read where a reader
holds a clone of the PR's repository: review_counts decides it, counts() is the reader's way in, and Review.counts alone
is the answer only where no clone is at hand. A reader that gates on a review calls counts(), never Review.counts.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Sequence

V2_PREFIX = "<!-- agent-fabric-review v2"
MARKER_V2 = re.compile(r"<!-- agent-fabric-review v2 base=(?P<base>[0-9a-f]{40}) head=(?P<head>[0-9a-f]{40}) "
                       r"card=(?P<card>[0-9a-f]{40}) config=(?P<config>[0-9a-f]{64})"
                       r"(?: engine=(?P<engine>[0-9a-f]{40}(?:-dirty)?|unknown))? -->")
ADJUDICATION_LINE = "<!-- agent-fabric-review adjudication: judgements of the findings raised on base, no chain -->"
BLOCK_INFO = "agent-fabric-coverage v1"
READ, NOT_READ = "read", "not read"
APPLIED, NOT_APPLIED = "applied", "not applied"

# The block is what grows with the PR's paths, so it is bounded inside the review's limit, with room left for the
# marker and the pointer to a report moved to a comment, and a larger one is refused at post time instead of
# rejected by GitHub after the fact. It is posted compact (render_block): a few hundred paths with long names are
# tens of thousands of characters, and the limit must not be what a review of a memory drain meets.
MAX_BLOCK_CHARS = 60_000
# GitHub takes at most 65536 characters in a review's body; a margin is left for what a review adds around the block.
MAX_REVIEW_CHARS = 65_000
MAX_NAME_CHARS = 1_000
MAX_REASON_CHARS = 1_000
MAX_LENSES = 100
GIT_TIMEOUT_S = 60

# CommonMark: up to three spaces, a run of three or more backticks or tildes, then the info string.
_FENCE = re.compile(r" {0,3}(?P<run>`{3,}|~{3,})[ \t]*(?P<info>[^\n]*?)[ \t]*")
# Any line that names the block behind quote and list markers, as post_review's STRAY_FENCE does for the dispatch
# header: whatever a markdown renderer might take for a block of ours.
_LOOKALIKE = re.compile(r"^[ \t]*(?:>[ \t]*|(?:[*+-]|\d{1,9}[.)])[ \t]+)*(?:`{3,}|~{3,})[ \t]*" + re.escape(BLOCK_INFO.split()[0]))


class CoverageError(ValueError):
    """A block that cannot be read as the contract says; the message names why."""


@dataclass(frozen=True)
class Marker:
    base: str
    head: str
    card: str
    config: str
    engine: str | None = None

    def line(self) -> str:
        return format_marker(self.base, self.head, self.card, self.config, self.engine)


def format_marker(base: str, head: str, card: str, config: str, engine: str | None = None) -> str:
    # No engine writes the line as it was before the field: a marker read back from an old review is the same line.
    marker = f"{V2_PREFIX} base={base} head={head} card={card} config={config}{'' if engine is None else f' engine={engine}'} -->"
    if not MARKER_V2.fullmatch(marker):
        raise CoverageError("base, head and card must be full 40-hex commit shas, config a 64-hex sha256 and engine a "
                            "40-hex commit sha, that sha with -dirty, or unknown")
    return marker


def parse_marker(body: str) -> Marker | None:
    """The marker when the whole first line is one, else None."""
    m = MARKER_V2.fullmatch((body or "").split("\n", 1)[0].rstrip("\r"))
    return Marker(m["base"], m["head"], m["card"], m["config"], m["engine"]) if m else None


def is_adjudication(body: str) -> bool:
    """A v2 review whose second line is ADJUDICATION_LINE, whole: written there by post_review and nowhere else."""
    lines = split_lines(body or "")
    return parse_marker(body) is not None and len(lines) > 1 and lines[1] == ADJUDICATION_LINE


@dataclass(frozen=True)
class Coverage:
    paths: dict[str, tuple[str, str]]   # path -> (status, reason)
    lenses: dict[str, str]
    default: tuple[str, str] | None = None   # (status, reason) of every range path not named in `paths`

    @property
    def not_read(self) -> list[str]:
        """The named paths that are not read; a default that is not read is `default_not_read`, not a path."""
        return [p for p, (status, _) in self.paths.items() if status != READ]

    @property
    def default_not_read(self) -> bool:
        return self.default is not None and self.default[0] != READ

    @property
    def complete(self) -> bool:
        return not self.not_read and not self.default_not_read

    def as_json(self) -> dict:
        doc: dict = {"paths": {p: _entry_json(s, r) for p, (s, r) in sorted(self.paths.items())}, "lenses": dict(self.lenses)}
        if self.default is not None:
            doc["default"] = _entry_json(*self.default)
        return doc


def _entry_json(status: str, reason: str) -> dict:
    return {"status": status, "reason": reason} if reason else {"status": status}


def _unique_keys(pairs: list) -> dict:
    keys = [k for k, _ in pairs]
    if len(set(keys)) != len(keys):
        raise ValueError("a key given twice")
    return dict(pairs)


def _no_constant(name: str):
    raise ValueError(f"{name} is not JSON")


def _plain(name: object, what: str) -> str:
    """A path or lens name that is one printable line: a control character (a newline above all) in a name is how a
    value leaves the line it was written on."""
    if not isinstance(name, str) or not name.strip():
        raise CoverageError(f"{what} is not a non-empty string")
    if len(name) > MAX_NAME_CHARS:
        raise CoverageError(f"{what} {name[:40]!r}… is longer than {MAX_NAME_CHARS} characters")
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in name):
        raise CoverageError(f"{what} {name!r} holds a control character")
    return name


def _parse_entry(entry: object, what: str) -> tuple[str, str]:
    if not isinstance(entry, dict) or not set(entry) <= {"status", "reason"} or "status" not in entry:
        raise CoverageError(f'{what}: the entry is not an object of "status" and "reason"')
    status, reason = entry["status"], entry.get("reason", "")
    if status not in (READ, NOT_READ):
        raise CoverageError(f'{what}: status {status!r} is neither "read" nor "not read"')
    if not isinstance(reason, str) or len(reason) > MAX_REASON_CHARS:
        raise CoverageError(f"{what}: the reason is not a string of at most {MAX_REASON_CHARS} characters")
    if status == NOT_READ and not reason.strip():
        raise CoverageError(f'{what}: "not read" needs a reason')
    return status, reason


def parse_block(text: str) -> Coverage:
    if len(text) > MAX_BLOCK_CHARS:
        raise CoverageError(f"the coverage block is {len(text)} characters, over the {MAX_BLOCK_CHARS} it may hold")
    try:
        doc = json.loads(text, object_pairs_hook=_unique_keys, parse_constant=_no_constant)
    except (ValueError, RecursionError) as e:
        raise CoverageError(f"the coverage block is not JSON with each key once ({e})") from None
    if not isinstance(doc, dict) or not {"paths", "lenses"} <= set(doc) <= {"paths", "lenses", "default"}:
        raise CoverageError('the coverage block is not an object of "paths" and "lenses" and, optionally, "default"')
    if not isinstance(doc["paths"], dict) or not isinstance(doc["lenses"], dict):
        raise CoverageError('"paths" and "lenses" must each be an object')
    paths: dict[str, tuple[str, str]] = {}
    for path, entry in doc["paths"].items():
        _plain(path, "a path")
        paths[path] = _parse_entry(entry, f"path {path!r}")
    if len(doc["lenses"]) > MAX_LENSES:
        raise CoverageError(f"more than {MAX_LENSES} lenses")
    lenses: dict[str, str] = {}
    for lens, state in doc["lenses"].items():
        _plain(lens, "a lens")
        if state not in (APPLIED, NOT_APPLIED):
            raise CoverageError(f'lens {lens!r}: {state!r} is neither "applied" nor "not applied"')
        lenses[lens] = state
    default = _parse_entry(doc["default"], "the default") if "default" in doc else None
    return Coverage(paths, lenses, default)


def find_blocks(lines: list[str]) -> list[tuple[int, int]]:
    """(opening line, closing line) of each fenced block whose info string is BLOCK_INFO, in CommonMark's terms: a
    block opened inside another fence is that fence's text, not ours. A block never closed runs to the end of the
    document, as markdown renders it, and is returned with its end as len(lines)."""
    found, i = [], 0
    while i < len(lines):
        m = _FENCE.fullmatch(lines[i])
        if not m or (m["run"][0] == "`" and "`" in m["info"]):
            i += 1
            continue
        run = m["run"]
        close = next((j for j in range(i + 1, len(lines))
                      if re.fullmatch(rf" {{0,3}}{re.escape(run[0])}{{{len(run)},}}[ \t]*", lines[j])), len(lines))
        if m["info"] == BLOCK_INFO:
            found.append((i, close))
        i = close + 1
    return found


def split_lines(body: str) -> list[str]:
    """Lines as GitHub's markdown counts them: "\\n" only (str.splitlines also breaks at U+2028 and the like)."""
    return [l.rstrip("\r") for l in body.split("\n")]


def read_block(body: str) -> tuple[Coverage, tuple[int, int]]:
    """The one coverage block of a body and its line span, or CoverageError. Exactly one: a second block, one inside
    another fence or behind a quote marker, and one never closed are all refused."""
    lines = split_lines(body)
    blocks = find_blocks(lines)
    named = sum(1 for l in lines if _LOOKALIKE.match(l))
    if not blocks:
        raise CoverageError("the report carries no coverage block (a fenced block whose info string is "
                            f"`{BLOCK_INFO}`)")
    if len(blocks) > 1:
        raise CoverageError(f"the report carries more than one coverage block ({len(blocks)} lines open one)")
    start, close = blocks[0]
    if close >= len(lines):
        raise CoverageError("the coverage block is never closed")
    if named != 1:
        # A second opener the structural scan did not take for a block (quoted, listed, inside another fence).
        raise CoverageError(f"{named} lines open a coverage block, and only one is a block of its own")
    return parse_block("\n".join(lines[start + 1:close])), (start, close)


def render_block(coverage: Coverage) -> str:
    """The block as posted: the parsed data re-written, never the model's text, with ASCII escapes (a path's bidi
    or line-separator characters stay visible as what they are) and a fence longer than any run of backticks in it.
    Compact on one line, as the reviews write it: indentation re-expanded a block that fitted into one that did not."""
    text = json.dumps(coverage.as_json(), separators=(",", ":"), ensure_ascii=True)
    runs = [len(r) for r in re.findall(r"`+", text)]
    fence = "`" * max(3, max(runs, default=0) + 1)
    return f"{fence}{BLOCK_INFO}\n{text}\n{fence}"


def without_block(body: str, span: tuple[int, int]) -> str:
    lines = split_lines(body)
    return "\n".join(lines[:span[0]] + lines[span[1] + 1:]).strip("\n")


def partial_line(coverage: Coverage) -> str:
    n = len(coverage.not_read)
    if coverage.default_not_read:
        return f"partial coverage: {n} named path(s) and every path not named not read"
    return f"partial coverage: {n} path(s) not read" if n else ""


def marker_like_lines(body: str) -> list[int]:
    """1-based lines of a body that look like a review marker of any version: the posted body's first line is the
    marker post_review writes, and a report's own is a line a reader might take for it."""
    return [n for n, l in enumerate(split_lines(body), 1) if l.strip().startswith("<!-- agent-fabric-review")]


@dataclass(frozen=True)
class Review:
    """What a v2-looking review body reads as. `problem` is "" when marker and block both read."""
    marker: Marker | None
    coverage: Coverage | None
    problem: str

    @property
    def counts(self) -> bool:
        return bool(self.marker and self.coverage and self.coverage.complete)

    @property
    def why_not(self) -> str:
        """Why it is not coverage, for the line that shows it; "" when it is."""
        if self.problem:
            return self.problem
        if self.coverage and not self.coverage.complete:
            return partial_line(self.coverage)
        return ""


def read_review(body: str) -> Review | None:
    """None for a body that does not claim to be v2 (v1, unmarked, another marker): its first line does not open with
    the v2 prefix. Otherwise the reading, which is never an exception."""
    first = (body or "").split("\n", 1)[0].rstrip("\r")
    if not first.startswith(V2_PREFIX):
        return None
    marker = parse_marker(body)
    if marker is None:
        return Review(None, None, "the v2 marker on the first line cannot be read")
    try:
        coverage, _ = read_block(body)
    except CoverageError as e:
        return Review(marker, None, str(e))
    return Review(marker, coverage, "")


def _git(repo: str, *args: str) -> subprocess.CompletedProcess:
    """git in `repo` that never fetches. In a promisor clone a missing object otherwise starts a `git fetch` child, from
    post-review and the checkpoint reader alike, and that child writes (FETCH_HEAD, packs, config); the object is
    reported missing instead, which both callers already read as a refusal. Said twice, by the flag and by the
    environment, so a git that reads only one of them still refuses (review_mcp does the same)."""
    return subprocess.run(["git", "--no-lazy-fetch", "-C", repo, *args], capture_output=True, stdin=subprocess.DEVNULL,
                          timeout=GIT_TIMEOUT_S, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})


def diff_records(repo: str, base: str, head: str) -> list[tuple[str, str | None, str]]:
    """One (status letter, source or None, path) per record of `git diff --name-status -z <base>..<head>` in `repo`:
    the source is set for a rename or copy. diff_changes and gate 4c's judging-range reader share it, so they cannot
    disagree on what a range changed. NUL-separated so a path with a newline or a quote is
    one entry. Renames are detected, as git does by default and as the reviewer's own `git diff` shows them: pinned
    here so a user's diff.renames cannot change which paths a review owes. A source is a path the reviewer sees in
    `--name-status` and `review_diff` and a review may name; `--name-only`, the brief's own instruction, does not
    print it, so a review is never required to. Raises CoverageError when git cannot say."""
    try:
        r = _git(repo, "-c", "diff.renames=true", "diff", "--name-status", "-z", "--no-ext-diff", f"{base}..{head}")
    except (OSError, subprocess.TimeoutExpired) as e:
        raise CoverageError(f"git diff --name-status {base[:12]}..{head[:12]} could not run ({type(e).__name__})") from None
    if r.returncode != 0:
        raise CoverageError(f"git diff --name-status {base[:12]}..{head[:12]} failed: "
                            f"{r.stderr.decode(errors='replace').strip()[:200] or r.returncode}")
    fields = [f.decode("utf-8", errors="surrogateescape") for f in r.stdout.split(b"\0")]
    if fields and fields[-1] == "":
        fields.pop()   # the terminator of the last record, not an empty path
    records: list[tuple[str, str | None, str]] = []
    i = 0
    while i < len(fields):
        status = fields[i]
        # R<score> and C<score> carry two paths (source, destination), every other status one.
        width = 2 if status[:1] in ("R", "C") else 1
        names = fields[i + 1:i + 1 + width]
        if not status or len(names) != width or not all(names):
            raise CoverageError(f"git diff --name-status {base[:12]}..{head[:12]} printed a record that cannot be read")
        records.append((status[:1], names[0] if width == 2 else None, names[-1]))
        i += 1 + width
    return records


def diff_changes(repo: str, base: str, head: str) -> tuple[list[str], list[str]]:
    """(the paths `git diff --name-only <base>..<head>` prints, the source paths of its renames and copies): a
    source is a path the reviewer sees in `--name-status` and `review_diff` and a review may name; `--name-only`,
    the brief's own instruction, does not print it, so a review is never required to."""
    records = diff_records(repo, base, head)
    return [p for _, _, p in records], [src for _, src, _ in records if src is not None]


def range_reader(clone: str | None):
    """What gate 4c asks of a judging review's range: (base, head) -> diff_records, None when it cannot be read (no clone
    of the repository, a commit the clone lacks, git failing). Unknown stays unknown: the caller holds a path open
    on it, never assumes the path outside the range."""
    def records(base: str, head: str):
        if clone is None:
            return None
        try:
            return diff_records(clone, base, head)
        except CoverageError:
            return None
    return records


def diff_paths(repo: str, base: str, head: str) -> list[str]:
    """The paths of `git diff --name-only <base>..<head>`; diff_changes has the rest."""
    return diff_changes(repo, base, head)[0]


def is_ancestor(repo: str, ancestor: str, descendant: str) -> bool:
    """git merge-base --is-ancestor, exit 0 yes, 1 no; anything else (an object the clone lacks, no git) is an error."""
    try:
        r = _git(repo, "merge-base", "--is-ancestor", ancestor, descendant)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise CoverageError(f"git merge-base --is-ancestor could not run ({type(e).__name__})") from None
    if r.returncode not in (0, 1):
        raise CoverageError(f"git merge-base --is-ancestor {ancestor[:12]} {descendant[:12]} failed: "
                            f"{r.stderr.decode(errors='replace').strip()[:200] or r.returncode}")
    return r.returncode == 0


def check_paths(coverage: Coverage, expected: list[str], sources: list[str] | tuple[str, ...] = ()) -> str:
    """Why the block does not account for exactly the range's paths (named, or by its `default`), or "". Both
    directions: without a `default` a path left out is unaccounted for; with one it is accounted for by the default.
    A path named that the range does not change is a claim about nothing either way. `sources` (the source side of
    a rename) may be named and need not be: the range does change them, only `--name-only` does not say so."""
    for p in expected:
        _plain(p, "a changed path")
    want, have = set(expected), set(coverage.paths)
    # Without a default, a path left out is unaccounted for; with one, it is accounted for by the default.
    missing, extra = sorted(want - have) if coverage.default is None else [], sorted(have - want - set(sources))
    if missing:
        return f"the coverage block omits {len(missing)} path(s) of the range, first {missing[0]!r}"
    if extra:
        return f"the coverage block names {len(extra)} path(s) outside the range, first {extra[0]!r}"
    return ""


# --- paths an imported history brought in (ADR-065 §5 rule 4 as amended 2026-12-07, ADR-057 §5 rule 10) ----------

def imported_tips_for(repo: str | None, environ=None) -> list[str]:
    """The tips the control plane's policies/signing.json `imported` lists for `repo` (owner/name): read as the pre-push
    guard reads them (roots.policy, signing_policy.imported_tips), never from the tree under review, since a tip is
    trusted only once its own policy change has merged. [] for none and for a policy that cannot be read: a doubt
    about the policy leaves a path not read, as before this rule."""
    if not repo:
        return []
    import roots
    import workingcopy
    from guards import signing_policy
    try:
        policy = signing_policy.load(roots.policy("signing.json", environ=environ))
        registry = workingcopy.load_registry(roots.projects_registry(environ=environ))
        return signing_policy.imported_tips(policy, repo, registry, workingcopy.parse_remote)
    except (signing_policy.PolicyError, OSError, ValueError, AttributeError, TypeError, KeyError):
        return []   # a registry of the wrong shape too: a doubt about the policy is no tip


def clone_for(repo: str | None, cwd: str | None = None) -> str | None:
    """`cwd` when it is a clone whose origin is `repo` (owner/name, case-insensitive), else None: a reader that holds a
    clone of another repository holds none of this one, and its tips name commits the PR's repository has."""
    if not repo:
        return None
    from guards import signing_policy
    import workingcopy
    cwd = cwd or os.getcwd()
    try:
        r = _git(cwd, "config", "--get", "remote.origin.url")
    except (OSError, subprocess.TimeoutExpired):
        return None
    slug = signing_policy.slug_of(r.stdout.decode("utf-8", "replace").strip(), workingcopy.parse_remote) if r.returncode == 0 else None
    return cwd if slug and slug.lower() == repo.lower() else None


def _git_lines(repo: str, *args: str) -> list[str]:
    """NUL-separated output of a git that must succeed; CoverageError otherwise."""
    try:
        r = _git(repo, *args)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise CoverageError(f"git {args[0]} could not run ({type(e).__name__})") from None
    if r.returncode != 0:
        raise CoverageError(f"git {args[0]} failed: {r.stderr.decode(errors='replace').strip()[:200] or r.returncode}")
    return [f.decode("utf-8", errors="surrogateescape") for f in r.stdout.split(b"\0") if f]


def _changed_between(repo: str, a: str, b: str) -> set[str]:
    """Every path whose mode or content differs between two commits, both sides of a rename listed."""
    return set(_git_lines(repo, "diff", "--name-only", "-z", "--no-renames", "--no-ext-diff", a, b))


def _range_statuses(repo: str, base: str, head: str) -> dict[str, str]:
    """path -> the one-letter status of `git diff --name-status --no-renames base..head`: A is a path absent at base,
    D one absent at head. Renames are not detected so a destination is an A and a source a D, as the blobs are."""
    f = _git_lines(repo, "diff", "--name-status", "-z", "--no-renames", "--no-ext-diff", f"{base}..{head}")
    if len(f) % 2:
        raise CoverageError("git diff --name-status printed a record that cannot be read")
    return {f[i + 1]: f[i][:1] for i in range(0, len(f), 2)}


def _merge_base(repo: str, a: str, b: str) -> str | None:
    """The merge-base of two commits; None when they share no history (exit 1); CoverageError for anything else."""
    try:
        r = _git(repo, "merge-base", a, b)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise CoverageError(f"git merge-base could not run ({type(e).__name__})") from None
    if r.returncode == 1 and not r.stdout.strip():
        return None
    if r.returncode != 0:
        raise CoverageError(f"git merge-base failed: {r.stderr.decode(errors='replace').strip()[:200] or r.returncode}")
    return r.stdout.decode().strip()


def _owed(review: Review, clone: str) -> tuple[set[str], dict[str, str]]:
    """(the paths the review did not read, the range's statuses). Named "not read" paths, plus every path of the range
    the block does not name when its default is "not read": enumerated here as post_review computes the set, since the
    block alone does not list them. A named path outside the range is owed too and is never covered (statuses lacks it)."""
    cov, m = review.coverage, review.marker
    owed = {p for p in cov.not_read}
    statuses = _range_statuses(clone, m.base, m.head)
    if cov.default_not_read:
        # From the no-renames status map, not diff_paths: a rename's source is a deletion the block did not name, and a
        # deletion is never covered (the D test in review_counts).
        owed |= set(statuses) - set(cov.paths)
    return owed, statuses


def review_counts(review: Review, clone: str | None, tips: list[str], writers_files: Sequence[str] = ()) -> bool:
    """WHETHER A V2 REVIEW IS COVERAGE OF ITS HEAD: judge_review says no reason."""
    return not judge_review(review, clone, tips, writers_files)


def judge_review(review: Review, clone: str | None, tips: list[str], writers_files: Sequence[str] = ()) -> str:
    """"" when a v2 review is coverage of its head, else why not. The ONE place that decides it: no reader reads `review.counts` for a gate
    and no reader tests a path itself, since two readings of one review are how it counts for one tool and not the next. Two things count
    a path the review marks "not read" (named or under a "not read" default) as read, in `clone` (a clone of the PR's repository):

    imported history (ADR-065 §5 rule 4, A 2026-12-07): (a) one of `tips` (the control plane's policy, imported_tips_for) is an ancestor of
    the review's head; (b) the path at head is that tip's, mode and blob; (c) at the base it is what base and tip last shared
    (merge-base), or it is absent at the base when they share no history. Each path may be covered by a different tip.

    a writers file (j360): the path is one of `writers_files` (writers_files_for, the control plane's) and its blob at the head passes
    writers_problem. When it does not, the reason names the first failing key.

    A path deleted at head, or named outside the range, is never covered. Any doubt, no clone, no tip, a shallow clone, a commit the clone
    lacks, a failed git, is "not covered": the review counts only as it did, never on a guess."""
    if review.counts:
        return ""
    if review.marker is None or review.coverage is None or review.problem:
        return review.why_not or "the review does not read"
    why = review.why_not
    if not clone or not (tips or writers_files):
        return why
    m = review.marker
    try:
        if [l.strip() for l in _git_lines(clone, "rev-parse", "--is-shallow-repository")] != ["false"]:
            return why   # merge-base would read a cut history as "no shared commit"; anything but a plain false is a doubt
        owed, statuses = _owed(review, clone)
        left = {p for p in owed if statuses.get(p, "D") != "D"}
        if left != owed:
            return why
        refusal = ""
        for path in sorted(left & set(writers_files)):
            problem = writers_problem(clone, m.head, path)
            if problem:
                refusal = refusal or problem
            else:
                left.discard(path)
        for tip in tips:
            if not left:
                break
            try:
                if not is_ancestor(clone, tip, m.head):
                    continue
                shared = _merge_base(clone, m.base, tip)
                differs_from_tip = _changed_between(clone, tip, m.head)
                changed_at_base = _changed_between(clone, shared, m.base) if shared else None
            except CoverageError:
                continue   # this tip cannot be judged in this clone; another may
            left = {p for p in left if p in differs_from_tip
                    or (changed_at_base is not None and p in changed_at_base)
                    or (changed_at_base is None and statuses.get(p) != "A")}
        return "" if not left else (refusal or why)
    except CoverageError:
        return why


def not_counted_because(review: Review | None, repo: str | None, cwd: str | None = None, environ=None) -> str:
    """judge_review for a reader that has the repository's name and a working directory: the clone is `cwd` when its origin is `repo`, the
    tips and the writers files the control plane's. "" when the review counts; "no review" for none."""
    if review is None:
        return "no review"
    if review.counts:
        return ""
    if review.marker is None or review.coverage is None or review.problem:
        return review.why_not or "the review does not read"
    return judge_review(review, clone_for(repo, cwd), imported_tips_for(repo, environ), writers_files_for(repo, environ))


def counts(review: Review | None, repo: str | None, cwd: str | None = None, environ=None) -> bool:
    """Whether not_counted_because has nothing to say. False for no review."""
    return not not_counted_because(review, repo, cwd, environ)


# --- the drain's writers file (j360) ---------------------------------------------------------------------------------

WRITERS_NAME = "drain-writers.json"
MAX_WRITERS_BYTES = 16_000_000
WRITER_FIELDS = {"agent", "host", "observed"}
UNKNOWN_HOST = "unknown"   # the placeholder the assembler gives an origin that names no host: matches HOST_RE, and is no writer's host
_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", re.ASCII)


def writers_files_for(repo: str | None, environ=None) -> list[str]:
    """The paths, relative to `repo`'s root, at which the control plane keeps a drain writers file there: its project's corpus
    (writers_guard.PROJECT_MEMORY_SEGMENTS) when the registry says the repository is a project whose corpus is its own, and the operator's field
    corpus (roots.memory_dir) when it is the operator, and, for the operator, `projects/<id>/memory/drain-writers.json` of each project whose
    registry `memory` is `projects/<id>/memory` (one that is misdeclared is skipped, and costs no other). Read from the registry and the layout, never from the tree under review: a
    path the PR's own tree names would let a PR choose what is machine-checked. [] for any doubt, unknown stays unread."""
    if not repo:
        return []
    import roots
    import workingcopy
    from guards import signing_policy
    from github import writers_guard as wg
    try:
        registry = workingcopy.load_registry(roots.projects_registry(environ=environ))
        projects = registry.get("projects") or {}
        found = [pid for pid, entry in projects.items()
                 if repo.lower() in {(signing_policy.slug_of(u, workingcopy.parse_remote) or "").lower() for u in entry.get("remotes") or []}]
        files: list[str] = []
        for pid in found:
            if wg.registry_form(projects[pid], pid) == wg.WORKING_COPY:
                files.append("/".join([*wg.PROJECT_MEMORY_SEGMENTS, WRITERS_NAME]))
            if pid == wg.OPERATOR_PROJECT_ID:
                files.append(os.path.relpath(roots.memory_dir(WRITERS_NAME, root="/r"), "/r").replace(os.sep, "/"))
                # A project whose corpus the operator holds drains into this repository: its writers file is committed here, in the
                # corpus (drain_writers.corpus_prefix), so reviewing that drain must find it as covered by its shape too.
                # A project whose `memory` is misdeclared has no file named: its own is unread, and no other project's is lost to it.
                for held, entry in sorted(projects.items()):
                    try:
                        if wg.registry_form(entry, held) == wg.OPERATOR:
                            files.append(os.path.relpath(roots.project_memory(held, WRITERS_NAME, root="/r"), "/r").replace(os.sep, "/"))
                    except wg.Misdeclared:
                        continue
        return files
    except (OSError, ValueError, AttributeError, TypeError, KeyError, LookupError):
        return []


def _tree_blobs(repo: str, commit: str) -> dict[str, tuple[str, str]]:
    """path -> (mode, blob id) of every entry of `commit`'s tree."""
    out: dict[str, tuple[str, str]] = {}
    for rec in _git_lines(repo, "ls-tree", "-r", "-z", commit):
        meta, _, path = rec.partition("\t")
        mode, kind, oid = meta.split(" ")[:3]
        out[path] = (mode, oid if kind == "blob" else "")
    return out


def _blobs(repo: str, oids: Sequence[str]) -> dict[str, bytes]:
    """The content of each blob id, one `git cat-file --batch` for all; CoverageError for anything git cannot say."""
    try:
        r = subprocess.run(["git", "--no-lazy-fetch", "-C", repo, "cat-file", "--batch"], input="".join(f"{o}\n" for o in oids).encode(),
                           capture_output=True, timeout=GIT_TIMEOUT_S, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})
    except (OSError, subprocess.TimeoutExpired) as e:
        raise CoverageError(f"git cat-file could not run ({type(e).__name__})") from None
    if r.returncode != 0:
        raise CoverageError(f"git cat-file failed: {r.stderr.decode(errors='replace').strip()[:200] or r.returncode}")
    out, data, at = {}, r.stdout, 0
    for oid in oids:
        end = data.find(b"\n", at)
        fields = data[at:end].split(b" ") if end >= 0 else []
        if len(fields) != 3 or fields[1] != b"blob":
            raise CoverageError(f"git cat-file did not give blob {oid[:12]}")
        size = int(fields[2])
        out[oid] = data[end + 1:end + 1 + size]
        at = end + 1 + size + 1
    return out


def writers_problem(repo: str, head: str, path: str) -> str:
    """"" when the writers file at `path` in `head` holds exactly what the drain writes, else the first thing that does not: a JSON object
    (each key once) whose every key is "<path>#<heading>" with <path> a regular file at the head and <heading> a section heading of that
    file as the assembler reads slices (parse_slice), and whose value has exactly the fields agent, host and observed: agent a login and
    host a host as the carrier's roster spells them, observed a calendar date YYYY-MM-DD. A reviewer cannot page thousands of such keys,
    and a machine can say whether each is true of the tree it is committed in. Fail closed: a blob that cannot be read, a file that
    is no slice, a key the head does not hold, is a reason, never a pass. Keys are checked in the file's order."""
    from github import writers_guard as wg
    from github.writers_guard import HOST_RE, LOGIN_RE, section_headings
    try:
        tree = _tree_blobs(repo, head)
        mode, oid = tree.get(path, ("", ""))
        if mode not in ("100644", "100755") or not oid:
            return f"{path}: no regular file at the head"
        doc_bytes = _blobs(repo, [oid])[oid]
        if len(doc_bytes) > MAX_WRITERS_BYTES:
            return f"{path}: {len(doc_bytes)} bytes, over the {MAX_WRITERS_BYTES} it may hold"
        try:
            doc = json.loads(doc_bytes.decode("utf-8"), object_pairs_hook=_unique_keys, parse_constant=_no_constant)
        except (ValueError, RecursionError) as e:
            return f"{path}: not JSON with each key once ({e})"
        if not isinstance(doc, dict):
            return f"{path}: not a JSON object"
        slice_oids: dict[str, str] = {}
        for key in doc:
            file, hash_, heading = key.partition("#")
            entry = tree.get(file)
            if not hash_ or not heading or entry is None or entry[0] not in ("100644", "100755") or not entry[1]:
                return f"{path}: key {key[:200]!r} does not name '<file>#<heading>' of a file at the head"
            slice_oids[file] = entry[1]
        texts = _blobs(repo, sorted(set(slice_oids.values())))
        sections: dict[str, set[str]] = {}
        for key, value in doc.items():
            file, _, heading = key.partition("#")
            if file not in sections:
                try:
                    sections[file] = section_headings(texts[slice_oids[file]].decode("utf-8"))
                except UnicodeDecodeError:
                    sections[file] = set()
                except wg.SliceUnreadable as e:
                    return f"{path}: key {key[:200]!r}: {file} is no slice ({e})"
            if heading not in sections[file]:
                return f"{path}: key {key[:200]!r}: the file has no `## {heading[:80]}` section at the head"
            if not isinstance(value, dict) or set(value) != WRITER_FIELDS:
                return f"{path}: key {key[:200]!r}: the value is not an object of exactly agent, host and observed"
            agent, host, observed = value["agent"], value["host"], value["observed"]
            if not (isinstance(agent, str) and LOGIN_RE.fullmatch(agent)):
                return f"{path}: key {key[:200]!r}: agent {str(agent)[:40]!r} is not a login"
            if not (isinstance(host, str) and HOST_RE.fullmatch(host)) or host == UNKNOWN_HOST:
                return f"{path}: key {key[:200]!r}: host {str(host)[:40]!r} is not a host"
            try:
                if not (isinstance(observed, str) and _ISO_DATE.fullmatch(observed)):
                    raise ValueError(observed)
                datetime.date.fromisoformat(observed)
            except ValueError:
                return f"{path}: key {key[:200]!r}: observed {str(observed)[:40]!r} is not a date YYYY-MM-DD"
        return ""
    except CoverageError as e:
        return f"{path}: cannot be read at the head ({e})"
