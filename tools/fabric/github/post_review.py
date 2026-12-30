#!/usr/bin/env python3
"""tools/fabric/github/post_review.py — post THE review of a PR, the review
class's blind review, as a marked review object (ADR-040 Wave 1;
`fabric-pr post-review` runs it).

CONTRACT, frozen from the bash (ADR-040 §5 rule 3):
  argv      <pr> [--model <name>] [--head <sha>] [--dry-run] [-h|--help]
  stdin     the review body, byte for byte; never an argument
  env       AGENT_FABRIC_ROOT, AGENT_FABRIC_LAUNCH_ROLE (the role the
            session was launched with)
  stdout    `posted review: <url>` and the line after it, naming the
            commit the review is recorded on; with --dry-run the would-be
            review and its body
  stderr    every refusal and warning, prefixed `post-review: `
  exit      0 posted; 2 an invocation problem, a refusal, or a post
            GitHub rejected or did not confirm

A REVIEW COVERS THE HEAD IT READ, never the PR's head at posting time
(agent-fabric ADR-020 §5 rule 6; "only a pinned review covers a head" is
rule 10). A report with dispatch headers is posted
with commit_id = their head_sha: every header names the same one, or the
report is refused; a sha that is not a commit of the PR is refused; one that
is no longer the head is posted against it all the same, saying so on
stdout with the URL, so the gate counts it for that commit and never for the head pushed
after it. A report with no header is refused (ADR-020 §5 rule 6, ADR-065 §5 rule 4):
--head names the commit only beside a header, which carries the range and is what a v2 review is posted from; posted
against the PR's head, a summary written for an older range read as the review of the head pushed after it.

A REPORT WHOSE DISPATCH HEADERS NAME A RANGE IS POSTED AS v2 (agent-fabric ADR-065 §2 C, §5 rule 4): every header
names the same base_sha, head_sha, card_base and config, or the report is refused, and the first line is
<!-- agent-fabric-review v2 base=… head=… card=… config=… engine=… -->. The report then carries exactly one coverage block
(review_coverage.py has its grammar), which is checked against `git diff --name-only base..head` run here, in the
working copy (the source of a rename may be named, `--name-status` shows it): a path omitted (unless the block has a "default"), a path outside the range, a base that is not an ancestor of the head, a marker-like
line in the body, a second block, or a block that is not that JSON refuses the report. A block with a path "not read"
posts, and the line after the marker says so; no reader counts it as coverage of its head. The posted block is the
parsed data re-written, not the model's text. A header with none of those fields (a report from before the change)
and a report with no header are REFUSED, naming what is missing: v1 stays readable for the reviews already posted
(agent-fabric ADR-065 §5 rule 4), never writable, because a v1 review counts and names no range. The base of a v2
review is tied to the PR on this side too: it is the PR's merge-base with its base branch or the head of the PR's last
checkpoint review (review_checkpoint), so a narrow range posted as a full review does not count and chain. The one other
kind is an ADJUDICATION (adjudication_refusal, REQUEST 01a1cf77), and the dispatch headers' purpose decides it, never
the base (REQUEST 01a248d1): headers that name purpose "finding-adjudication" on a range base..head with base != head
are checked as an adjudication only (its base the head of an earlier review that raised findings, its lines only
judgements of them) and posted with review_coverage.ADJUDICATION_LINE as its second line, with base_refusal not asked,
since that base may also be the merge-base or the last checkpoint's head; every other report, the legacy H..H
adjudication included, is checked by base_refusal alone, with no fallback. Headers naming different purposes refuse. The
assembled body is read back with the readers' own parser before it is sent, and must give the coverage just validated.

A REPORT'S HEADERS MUST BE THE BRIEFS THAT WERE RENDERED (rendered_refusal, REQUEST 01a259ef): a header's dispatch_id
must name a dispatch row of the subagent ledger (the record the SubagentStop hook, or the codex run, wrote from the
brief as the reviewer received it) and its purpose, base_sha and head_sha must be that row's, so a header edited after the reviewer wrote
it cannot turn a judgements-only report into a counted round or the reverse. No row, an unreadable ledger, a header
with no dispatch_id and a differing purpose or range each refuse, saying which.

A CHANGE TO THE REVIEW MACHINERY IS REVIEWED BY MAIN'S (machinery_refusal, agent-fabric ADR-065 §5 rule 8): the
headers' engine_commit (the control plane's commit that rendered the brief, review_brief.engine_state) goes into the
marker as engine=, and every header names the same one or none. For a PR whose changed paths, from GitHub's file
list, meet review_brief.REVIEW_MACHINERY (a list not read whole counts as meeting it), a report whose engine is
missing, unknown, dirty or not an ancestor of the default branch on origin, as the engine root holds it (this clone
only where the engine root's cannot be found), is refused, an adjudication too: render the brief again from a clean
control plane at main. Only a PR of the engine's own repository, the one the engine root's origin names, is judged
(review_brief.machinery_applies; an origin that cannot be read judges every one).

THE FINDING LABELS OF ONE PR NEVER COLLIDE (REQUEST 01a25f46): arm's gate tells findings with one label apart only by order,
and `--defer <head>:F<n>` lifts every twin at once, so a report whose `Finding:` lines raise a label that a review already
posted on the PR carries (v1 or v2 marker, whoever posted it) is refused, naming each label and the review it was first
posted in. A `Judgement:` line may name any earlier label: that is how a re-review answers one. Reviews that cannot be read
refuse the report too, since their labels are unknown; a report that raises no finding asks nothing of the PR's reviews.

A REPORT'S MACHINE LINES MUST PARSE, read with errors.parse_machine_lines, the reader `fabric-pr arm` uses: a posted
review cannot be withdrawn, so one arm leaves unread (no Finding:/Judgement: line, a malformed one, a Judgement: with
no Finding:) would refuse the PR for good. Such a report is refused before anything is read of the PR, naming every
malformed line and the shapes of review_lines.

A FINDING'S CITATIONS ARE WARNED ABOUT, NEVER JUDGED (agent-fabric ADR-065 §5 rule 9): for a claude report that raises a
finding, each problem github/review_observations.problems finds in its `Evidence:` lines, against the review server's
observation log scoped to the report's range, is printed on stderr as a warning, and the report is then posted, or refused,
exactly as without them. A report of `Finding: none` and a Codex report (`--model codex`, whose report carries no ids) are
not checked; a log that cannot be read is one warning. No exit code, count or refusal depends on them until a later
amendment, argued from these warnings, says otherwise.

REVIEW_MARKER is the contract with every reader (pr-review-status, the
gate, results.py): the first line of the body, versioned because a later
field must not silently reclassify older reviews. test_post_review_cli.py
compares this module's line with the reader's (pr_review_status's, defined
in github/review_status/config.py), and tests/test_post_review.py the two
constants and results.py's import. This tool no longer WRITES it (a new review is v2); the readers keep counting
the v1 reviews already posted.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
from urllib.parse import quote

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import gh  # noqa: E402
import review_lines  # noqa: E402
import review_brief  # noqa: E402
import roots  # noqa: E402
from github import common, evidence, local, review_coverage  # noqa: E402
from github.review_checkpoint import last_checkpoint_review  # noqa: E402

REVIEW_MARKER = "<!-- agent-fabric-review v1 -->"

HELP = """Post THE review of a PR — the review class's blind review — as a
review object, marked so the tooling counts it as coverage of the head.

WHY THIS EXISTS. Every session pushes as the SAME GitHub account, so a
review the review class wrote is indistinguishable from the author's
own thread reply by account alone, and pr_review_status used to
bucket both as "self reviews … not coverage". Prose attribution drifts
— three sessions wrote three different sentences — and a coverage
claim guessed from prose is worse than none. So every review this
script posts is a REVIEW OBJECT (an issue comment is not a review; the one
it may post beside a review holds only a report too long for it, see the
coverage paragraph) and carries REVIEW_MARKER (below) as its first line, the
exact string fabric-pr review-status tests for.

The review class is the review. There is no automated reviewer it
stands in for: the fabric dispatches a blind reviewer for every PR
(runtime/claude-code/agents/code-review.md, briefed by bin/fabric-review),
and this is how that review reaches the PR and the gate.

Usage:
  fabric-pr post-review <pr> [options]   # body on stdin
  fabric-pr post-review --repo <owner/name|project> <pr> …   # another repository's PR

  # Every report must end with Finding:/Judgement: lines that errors.parse_machine_lines reads (a malformed or missing
  # one is refused, naming the line: a posted review cannot be withdrawn, and arm refuses a PR whose review it cannot read).
  # The review class's report, as it arrives: it opens with the brief's
  # agent-fabric-dispatch v1 block, which names the head it read.
  fabric-pr post-review 552 <<'EOF'
  ```agent-fabric-dispatch v1
  { …, "evidence_mode": "pinned", "head_sha": "<full sha>", … }
  ```
  Found a P1 in the ownership guard: a four-segment branch typed
  `Fix/` was classified unowned, so fabric-pr reply would post to it.
  Finding: F1 | P1 | certain | tools/fabric/github/pr_reply.py:40 | a four-segment `Fix/` branch is classified unowned
  EOF

Options:
  --model <name>   record which model produced the review (default: unset);
                   `codex` is the second engine's (agent-fabric ADR-053)
  --head <sha>     the commit the review read (the full sha); it must be the
                   head_sha the report's dispatch header names
  --dry-run        show what would be posted, send nothing
  -h, --help

A report that raises a `Finding:` label the PR already has is refused (number past the highest posted; answer an earlier
finding with a `Judgement:` line, never by raising its label again).

The body arrives on STDIN and is never interpolated into a command
line — the same rule, and the same reason, as fabric-pr reply: a body
quoting `backticks` or $vars passed through `-f body="…"` is expanded
by the shell before gh sees it, and that has already posted a mangled
comment in this repo.

Only a pinned review covers a head (agent-fabric ADR-020 §5 rule 10).
A report that carries the brief's agent-fabric-dispatch v1 header is
posted only when every such header says "evidence_mode": "pinned"; a
working-tree one, or a header it cannot read, is refused before the PR
is read. A header is read only as a fenced block of its own; any other
line naming agent-fabric-dispatch (in a blockquote, a list item, prose,
or another version) is refused, naming the line. A report with no
header is refused (a new review is v2, which needs the header's range);
a pinned one posts with every header taken out, since a
header names the dispatching session.

A pinned review is posted against the head it read, the headers'
head_sha, never the PR's head at posting time: headers naming no
head_sha or different ones refuse, and so does a sha that is not a
commit of the PR, and so does a --head that names another. A review of
an older head, posted after a push, is posted against that older commit,
and says so on stdout: the gate counts it for that commit, not for the
new head.

A report whose headers name the range (base_sha, head_sha, card_base and config) is posted as a v2 review
(agent-fabric ADR-065): the first line is <!-- agent-fabric-review v2 base=… head=… card=… config=… engine=… -->, and the report
carries exactly one fenced block whose info string is `agent-fabric-coverage v1`:

  ```agent-fabric-coverage v1
  {"paths": {"<path>": {"status": "read"}, "<path>": {"status": "not read", "reason": "…"}},
   "lenses": {"<lens>": "applied" | "not applied"},
   "default": {"status": "read"} | {"status": "not read", "reason": "…"}}
  ```

"default" is optional: the entry of every path of the range the block does not name, for a range too large to list
(a memory drain's thousand). A named path keeps its own entry; a default "not read" makes the review partial.

Its paths are those of `git diff --name-only <base>..<head>`, which this tool computes in the working copy (the source
of a rename may also be named, and is never owed):
a path omitted (unless the block has a "default"), a path outside the range, a base that is not an ancestor of the head, a second block, a marker-like
line in the body, or a block that is not that JSON refuses the report. A path "not read" posts, and the line after the
marker says "partial coverage: N path(s) not read" (with a "not read" default: "N named path(s) and every path not
named not read"); the gate does not count a partial review as coverage of its head.
A report that with its block is over the 65000 characters a review may hold is posted as a PR comment FIRST, and the
review, which keeps the marker, the partial line, the report's Finding:/Judgement: lines and the block, points at it
(`posted review:` is then the only URL on stdout; the comment's is in the review). A report that is over the
cap on its own is refused instead. A comment GitHub rejects posts no review; a review that fails after the
comment says the comment is already there.
A report with no header, or a header from before those fields, is refused: a new review is posted as v2 only.
The range's base must be the PR's merge-base with its base branch or the head of its last checkpoint review (an
earlier v2 review the next one may start from, review_checkpoint.py); otherwise the report is refused, as it is
when GitHub cannot say. One exception, the ADJUDICATION of an earlier round, which the headers' "purpose" decides:
a report whose headers name "finding-adjudication", read at a later commit than its base, is an adjudication and
nothing else, whatever its base: its machine lines must be only Judgement:s and `Finding: none`, its base the head
of an earlier review of the PR that raised findings, and it judges only labels raised there. Any other report is
held to the merge-base or the checkpoint, never posted as an adjudication; headers naming different purposes are
refused. An adjudication posts with a second line that marks it, and `fabric-pr arm`
applies its judgements to the findings raised on its base and nowhere else; it is never a checkpoint.
A PR that changes the review machinery (review_brief.REVIEW_MACHINERY; a file list not read whole counts as one) is
posted only from a brief whose engine_commit is a clean commit the default branch on origin contains, an adjudication
too (agent-fabric ADR-065 §5 rule 8): otherwise render the brief again from a clean control plane at main. Only a
PR of the engine's own repository, the one its root's origin names, is held to it.
A claude report's findings have their `Evidence:` citations checked against the review server's observation log
(FABRIC_REVIEW_OBS_LOG, else the agent state directory's review-observations/); each problem is a warning on stderr
and changes nothing posted or refused (agent-fabric ADR-065 §5 rule 9).

Exit codes:
  0  posted
  2  invocation problem, a working-tree report, a report whose head is
     unnamed or not one commit of the PR, or the PR belongs to another
     session"""

# Kept identical to pr_reply's: a wrong "names no session" means writing
# to somebody else's PR.
AUTOMATION = {"dependabot", "renovate", "github-actions", "weblate", "imgbot", "allcontributors", "pre-commit-ci",
              "snyk-bot"}
LOCALE_FILE = re.compile(r"(?:operator/)?identities/roles/[^/\n]+/locale/[^/\n]+/[^/\n]+")
SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
SHA40 = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
# The dispatch header a brief opens with (review_brief.dispatch_header), when a report carries it: a fence of three
# or more backticks or tildes whose info string is the header's version, closed by the same fence. CommonMark lets
# spaces stand between a fence and its info string, and a model reformatting the header may write them: a spaced
# header unmatched would post a working-tree report as one with no header (review of #259, F5; ledger.FENCE agrees).
DISPATCH_FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})[ \t]*" + re.escape(review_brief.DISPATCH_VERSION) + r"[ \t]*$")
# A fence whose info string starts with the header's name, behind any blockquote or list markers: one DISPATCH_FENCE
# does not recognise (quoted in a blockquote or a list item, or another version) is a header this tool cannot read,
# so it refuses rather than post it unchecked (review of #259, risk 1). Not every line naming it: prose and a quoted
# hunk carry no header, and a Codex review naming it in a finding would be refused and lost (supplier review, F1).
DISPATCH_NAME = review_brief.DISPATCH_VERSION.split()[0]
# A list marker needs whitespace after it, as in CommonMark: a quoted diff's "+```" or "-```" opens no list item
# (re-review, finding 1).
# The lines fabric-errors reads a review by (errors.FINDING_LINE and JUDGEMENT_LINE, which this module imports only
# inside a function: errors imports it); test_post_review_cli compares the two patterns.
MACHINE_LINE = re.compile(r"^(?:Finding|Judgement):")
# The purpose a finding-adjudication brief's header names (review_brief.dispatch_header); the one purpose that makes a
# report an adjudication.
ADJUDICATION_PURPOSE = review_brief.PURPOSES["finding-adjudication"]
STRAY_FENCE = re.compile(r"^[ \t]*(?:>[ \t]*|(?:[*+-]|\d{1,9}[.)])[ \t]+)*(`{3,}|~{3,})[ \t]*" + re.escape(DISPATCH_NAME))


class Refused(Exception):
    pass


def die(msg: str):
    raise Refused(msg)


def say(msg: str) -> None:
    print(msg, file=sys.stderr)


def branch_names_a_session(branch: str) -> bool:
    """<host>/<agent>/<type>/<desc>, and not an automation vendor's. No
    test on <type>: a shape test there is a permission decision resting
    on an open-ended set (`Fix/`, `chore(gh)/`, `WIP/` are real session
    branches)."""
    p = branch.split("/")
    return len(p) >= 4 and bool(p[0]) and bool(p[1]) and p[0] not in AUTOMATION


def locale_only(repo: str, pr: str) -> bool:
    """Whether every path the PR touches, a rename's old path included, is
    a locale translation. FAILS CLOSED: anything unread is False.

    From REST, which gives a renamed file's old path too: gh's `files`
    lists only the new one, so a code file moved INTO locale/ read as a
    translation (review of #68). On an HTTP error gh prints the error body
    on STDOUT, and --slurp wraps it as [{"message": …}]: read without its
    exit status, that counted the error's keys as files and posted without
    having read the list (review of #70). The status decides first; then
    only an array of pages of file objects is a list."""
    try:
        files = evidence.PrEvidence(repo, pr).files()
    except gh.GhError:
        return False
    if isinstance(files, evidence.Incomplete) or not files:
        return False
    paths = [f.get("filename") for f in files] + [f["previous_filename"] for f in files if f.get("previous_filename")]
    return all(isinstance(p, str) and LOCALE_FILE.fullmatch(p) for p in paths)


def _unique_keys(pairs: list) -> dict:
    """A JSON object whose keys are each given once: with two evidence_mode keys, which one counts is the parser's
    choice, and the header has not said which evidence it is."""
    keys = [k for k, _ in pairs]
    if len(set(keys)) != len(keys):
        raise ValueError("a key given twice")
    return dict(pairs)


def evidence_refusal(body: str) -> str:
    """Why a report may not be posted as the review of a head, or "" when it may. agent-fabric ADR-020 §5 rule 10:
    only a pinned review covers a head, so every dispatch header in the report must say evidence_mode "pinned" —
    every one, a header the report quotes included, because nothing tells the report's own header from a quote,
    and a report wrongly refused is posted again without the quote while one wrongly posted claims coverage it does
    not give. A report with none posts as before (its cost is attributed inferred). A header that cannot be read
    refuses: it claims a dispatch whose evidence it then does not show, and so does a fence opening one that is not
    read as a header at all (in a blockquote or a list item, or another version). A line is named as an editor
    counts it, by "\n"."""
    # splitlines, not split("\n"): a report with CRLF line ends keeps its \r on every line otherwise, and the
    # opening fence would not match where the closing one does.
    lines = body.splitlines()
    line_no = _newline_numbers(body)
    read: set[int] = set()
    for i, close in _dispatch_headers(lines):
        where = f"the {review_brief.DISPATCH_VERSION} header at line {line_no[i]}"
        if close is None:
            return f"{where} is never closed"
        try:
            header = json.loads("\n".join(lines[i + 1:close]), object_pairs_hook=_unique_keys)
        except ValueError:
            header = None
        if not isinstance(header, dict):
            return f"{where} is not a JSON object with each key once"
        mode = header.get("evidence_mode")
        if mode != "pinned":
            said = f"says evidence_mode {mode!r}" if mode is not None else "names no evidence_mode"
            return (f"{where} {said}, and only a pinned review covers a head (agent-fabric ADR-020 §5 rule 10). "
                    "Every header in a report counts, one it quotes too: a working-tree review stays out of the PR "
                    "(review the pushed range pinned and post that); a quoted header is taken out of the report")
        read.update(range(i, close + 1))
    stray = next((n for n, line in enumerate(lines) if n not in read and STRAY_FENCE.match(line)), None)
    if stray is not None:
        return (f"line {line_no[stray]} opens an {DISPATCH_NAME} fence that is not an {review_brief.DISPATCH_VERSION} "
                "header this tool reads, a fenced block of its own: a header in a blockquote or a list item, or of "
                "another version, may say working-tree unchecked. Take the block out of the report")
    return ""


def report_head(body: str) -> tuple[str | None, str]:
    """(the head every dispatch header names, why the report may not be posted or ""); the head is None for a report
    with no header. Only after evidence_refusal passed, which has read every header as a JSON object. A pinned
    review covers the commit it read, so the report says which one; two different ones, or none, leave the commit
    the review is pinned to a guess."""
    lines = body.splitlines()
    line_no = _newline_numbers(body)
    heads: dict[str, int] = {}
    for i, close in _dispatch_headers(lines):
        sha = json.loads("\n".join(lines[i + 1:close])).get("head_sha")
        if not isinstance(sha, str) or not SHA.fullmatch(sha):
            return None, (f"the {review_brief.DISPATCH_VERSION} header at line {line_no[i]} names no head_sha, so the "
                          "commit it reviewed is unknown (brief the review on a range)")
        heads.setdefault(sha, line_no[i])
    if len(heads) > 1:
        named = ", ".join(f"{sha[:12]} at line {n}" for sha, n in heads.items())
        return None, f"its {review_brief.DISPATCH_VERSION} headers name different heads ({named})"
    return next(iter(heads), None), ""


def report_purpose(body: str) -> tuple[str | None, str]:
    """(the purpose every dispatch header names, why the report may not be posted or ""); None for a report with no
    header or whose headers name none. Only after evidence_refusal passed, which has read every header as a JSON
    object. The purpose is what decides whether a report is an adjudication (REQUEST 01a248d1): the brief that barred
    its reviewer from raising findings says so here, which neither the range nor the PR's reviews can tell. A header
    naming none counts as a purpose of its own, so one beside a header that names one refuses as two: which brief
    the reviewer read would be a pick."""
    lines = body.splitlines()
    line_no = _newline_numbers(body)
    seen: dict = {}
    for i, close in _dispatch_headers(lines):
        purpose = json.loads("\n".join(lines[i + 1:close])).get("purpose")
        if purpose is not None and not isinstance(purpose, str):
            return None, (f"the {review_brief.DISPATCH_VERSION} header at line {line_no[i]} names a purpose that is "
                          "no string")
        seen.setdefault(purpose, line_no[i])
    if len(seen) > 1:
        named = ", ".join(f"{p or 'none'} at line {n}" for p, n in seen.items())
        return None, f"its {review_brief.DISPATCH_VERSION} headers name different purposes ({named})"
    return next(iter(seen), None), ""


def rendered_refusal(body: str) -> str:
    """Why a report's dispatch headers are not the briefs that were rendered, or "". Only after report_purpose passed.
    A header is text the report carries: edited after the subagent wrote it, it would post a judgements-only report
    as a counted round, or the reverse, because the purpose decides which (REQUEST 01a259ef, #795's review). The
    record the report cannot change is the subagent ledger's dispatch row, which the SubagentStop hook (and the
    codex run) writes from the brief as the reviewer received it, and which names the dispatch_id and purpose
    fabric-review brief put in that header. A header's dispatch_id must name such a row, and its purpose, base_sha
    and head_sha must be that row's. The ledger is a measurement elsewhere; here an absent row, an unreadable ledger and a purpose or range that
    differs are each a refusal, never a pass: unknown stays unknown."""
    import ledger  # lazy: only a report that carries a header reads it
    lines = body.splitlines()
    line_no = _newline_numbers(body)
    headers = [(line_no[i], json.loads("\n".join(lines[i + 1:close]))) for i, close in _dispatch_headers(lines)]
    if not headers:
        return ""
    file = ledger.path()
    try:
        rows, _ = ledger.rows(file)
    except OSError as e:
        return (f"the subagent ledger {file} cannot be read ({e.strerror or e}), so the briefs its dispatch headers "
                "name cannot be found")
    rendered: dict[str, list[dict]] = {}
    for row in rows:
        if row.get("attribution") == "dispatch" and isinstance(row.get("dispatch_id"), str):
            rendered.setdefault(row["dispatch_id"], []).append(row)
    for line, header in headers:
        dispatch_id = header.get("dispatch_id")
        if not isinstance(dispatch_id, str):
            return (f"the {review_brief.DISPATCH_VERSION} header at line {line} names no dispatch_id, so the brief "
                    "it answers is unknown")
        if dispatch_id not in rendered:
            return (f"the dispatch_id {dispatch_id} of the header at line {line} names no rendered brief: the "
                    f"subagent ledger {file} has no dispatch row of it (an edited id, another login's dispatch, or a "
                    "SubagentStop hook that wrote none)")
        # The range too, not the purpose alone: another dispatch's id and purpose together would otherwise pass, with
        # the range of the report that was meant to be judged (#846 round 1, F1).
        if not any(all(header.get(k) == row.get(k) for k in ("purpose", "base_sha", "head_sha"))
                   for row in rendered[dispatch_id]):
            was = "; ".join(f"purpose {r.get('purpose')!r} on {str(r.get('base_sha'))[:12]}..{str(r.get('head_sha'))[:12]}"
                            for r in rendered[dispatch_id])
            now = (f"purpose {header.get('purpose')!r} on "
                   f"{str(header.get('base_sha'))[:12]}..{str(header.get('head_sha'))[:12]}")
            return (f"the header at line {line} says {now}, and the brief rendered as dispatch {dispatch_id} said "
                    f"{was}: the header was edited after the brief, or is another brief's")
    return ""


def report_range(body: str) -> tuple[review_coverage.Marker | None, str]:
    """(the v2 marker the dispatch headers name, why the report may not be posted or ""); the marker is None for a
    report whose headers name none of card_base and config (v1). Only after report_head, which has read every header
    as a JSON object with a head_sha. Every header names the same four values or none: the first line of the posted
    review is one range, and a report with two leaves which one the review read to a pick. The engine
    (review_brief.ENGINE_COMMIT_KEY) is held the same way, absent counting as a value of its own, so a header
    without it beside one with it disagrees; when every header lacks it the marker has none (a brief rendered
    before ADR-065 §5 rule 8), which machinery_refusal judges."""
    lines = body.splitlines()
    line_no = _newline_numbers(body)
    seen: dict[tuple, int] = {}
    plain = 0
    for i, close in _dispatch_headers(lines):
        header = json.loads("\n".join(lines[i + 1:close]))
        where = f"the {review_brief.DISPATCH_VERSION} header at line {line_no[i]}"
        if header.get("config") is None and header.get("card_base") is None:
            plain += 1
            continue
        got = (header.get("base_sha"), header.get("head_sha"), header.get("card_base"), header.get("config"))
        for name, value, pattern in zip(("base_sha", "head_sha", "card_base", "config"), got,
                                        (SHA40, SHA40, SHA40, SHA256)):
            if not isinstance(value, str) or not pattern.fullmatch(value):
                return None, f"{where} names no usable {name}, which the v2 marker records"
        engine = header.get(review_brief.ENGINE_COMMIT_KEY)
        if engine is not None and not (isinstance(engine, str) and review_brief.ENGINE_RE.fullmatch(engine)):
            return None, f"{where} names no usable {review_brief.ENGINE_COMMIT_KEY}, which the v2 marker records"
        seen.setdefault((*got, engine), line_no[i])
    if not seen:
        return None, ""
    if plain:
        return None, "some of its dispatch headers name the range's card_base and config and some do not"
    if len(seen) > 1:
        what = "engines" if len({k[:4] for k in seen}) == 1 else "ranges"
        return None, f"its {review_brief.DISPATCH_VERSION} headers name different {what} (lines {', '.join(map(str, seen.values()))})"
    base, head, card, config, engine = next(iter(seen))
    return review_coverage.Marker(base, head, card, config, engine), ""


def v2_report(body: str) -> tuple[str, review_coverage.Coverage]:
    """(the report without its coverage block, the block read), or Refused. The report is model output: a line a
    reader could take for a review marker is refused rather than left in the posted body to be argued about."""
    stray = review_coverage.marker_like_lines(body)
    if stray:
        die(f"not posting this report: line {stray[0]} looks like a review marker, and a report posted as v2 holds "
            "none: the marker is the posted review's first line, written by this tool. Take the line out of the report.")
    try:
        coverage, span = review_coverage.read_block(body)
    except review_coverage.CoverageError as e:
        die(f"not posting this report: {e}.")
    rest = review_coverage.without_block(body, span)
    if not rest.strip(" \t\n"):
        die("the review body is empty once its coverage block is taken out.")
    return rest, coverage


def range_refusal(root: str, marker: review_coverage.Marker, coverage: review_coverage.Coverage) -> str:
    """Why the coverage block does not account for the range the marker names, or "". The paths are this tool's own
    `git diff --name-only`, never the report's claim of them."""
    try:
        if not review_coverage.is_ancestor(root, marker.base, marker.head):
            return f"base {marker.base[:12]} is not an ancestor of head {marker.head[:12]}"
        paths, sources = review_coverage.diff_changes(root, marker.base, marker.head)
        return review_coverage.check_paths(coverage, paths, sources)
    except review_coverage.CoverageError as e:
        return str(e)


def readback_refusal(full_body: str, marker: review_coverage.Marker, coverage: review_coverage.Coverage,
                     adjudication: bool = False) -> str:
    """Why the readers would not read the assembled body as the marker and coverage validated, or "". Compares what
    the shared parser finds, not what this tool meant to write."""
    read = review_coverage.read_review(full_body)
    if read is None or read.problem:
        return ("the assembled review does not read back as a v2 review"
                + (f" ({read.problem})" if read else "") + "; an unclosed code fence in the report is the usual cause")
    if read.marker != marker or read.coverage != coverage:
        return ("the assembled review reads back as another range or another coverage than the one validated; "
                "an unclosed code fence in the report is the usual cause")
    if review_coverage.is_adjudication(full_body) != adjudication:
        return "the assembled review reads back as " + ("no adjudication" if adjudication else "an adjudication")
    return ""


def base_refusal(root: str, repo: str, pr: str, base_branch: str, marker: review_coverage.Marker) -> str:
    """Why the marker's base is not one a v2 review of this PR may start from, or "": the PR's merge-base with its base
    branch (a full review) or the head of the PR's last checkpoint review (a re-review), or the base of a checkpoint review of this same head (the
    other engine's review of the same round). Anything else, a narrow range
    posted as a full review, would count and chain. FAILS CLOSED: a lookup that fails refuses, and a checkpoint in
    doubt (review_checkpoint) is none, so the merge-base is the only start left."""
    try:
        out = gh.run(["api", f"repos/{repo}/compare/{quote(base_branch, safe='/')}...{marker.head}",
                      "--jq", ".merge_base_commit.sha"], what=f"gh api GET repos/{repo}/compare")
    except gh.GhError as e:
        return f"the merge-base of PR #{pr} with {base_branch} could not be read ({e.reason}), so the range's base is unchecked"
    merge_base = out.strip()
    if not SHA40.fullmatch(merge_base):
        return f"the merge-base of PR #{pr} with {base_branch} could not be read, so the range's base is unchecked"
    if marker.base == merge_base:
        return ""
    found = last_checkpoint_review(pr, marker.head, lambda card: review_brief.config_fingerprint(root, card),
                                   repo=repo, cwd=root)
    if found and found[1] == marker.base:
        return ""
    # The second engine of a re-review round: the first posted H1..H2, so the checkpoint is (H1, H2), and this one's
    # H1..H2 is the same round. Nothing wider: another head (H1..H3) is a different range and is refused.
    if found and found[0] == marker.base and found[1] == marker.head:
        return ""
    return (f"base {marker.base[:12]} is neither the merge-base {merge_base[:12]} of PR #{pr} with {base_branch} (a full "
            "review) nor the head of the PR's last checkpoint review "
            + (f"({found[1][:12]})" if found else "(the PR has none a re-review may start from)")
            + ": a narrower range is not the review of the PR, and would count as one")


MACHINERY_RULE = "agent-fabric ADR-065 §5 rule 8"


def machinery_refusal(root: str, repo: str, pr: str, marker: review_coverage.Marker) -> str:
    """Why a review of this PR may not be posted with the engine its marker names, or "" (ADR-065 §5 rule 8): for a
    PR whose changed paths, a rename's old name included, meet review_brief.REVIEW_MACHINERY, the engine must be a
    clean commit of the default branch on origin, as review_brief.engine_problem reads it in the engine root, `root`
    (the PR's clone) answering only where the engine root's default branch cannot be found. A change to the
    review machinery reviewed by its own code would otherwise count. An adjudication is held to it as any review.
    FAILS CLOSED: a file list not read whole is judged as touching the set, which a clean engine on main still passes.
    A PR of another repository than the engine's (review_brief.machinery_applies) is not judged, and its file list is
    never asked for: there the set's paths name nothing that reviews, and GitHub failing must not refuse its posts."""
    if not review_brief.machinery_applies(repo):
        return ""
    try:
        listed = evidence.PrEvidence(repo, pr).files()
    except gh.GhError:
        listed = None
    if isinstance(listed, list):
        paths = [f.get("filename") for f in listed] + [f.get("previous_filename") for f in listed]
        if not review_brief.touches_machinery(paths):
            return ""
        why = "changes the review machinery"
    elif isinstance(listed, evidence.Incomplete) and review_brief.touches_machinery(
            [f.get(k) for f in listed.partial for k in ("filename", "previous_filename")]):
        why = "changes the review machinery"
    else:
        why = "may change the review machinery (its file list could not be read whole)"
    problem = review_brief.engine_problem(marker.engine, fallback=root)
    if not problem:
        return ""
    # A list GitHub failed to give may touch nothing of the set, and a retry may read it; one cut at GitHub's cap
    # stays cut, so there a review from main is the only way.
    retry = "; if the PR changes none of it, post again once GitHub lists its files" if listed is None else ""
    return (f"PR #{pr} {why}, and {problem}. Under {MACHINERY_RULE} such a review counts only when a clean commit "
            "of the default branch rendered it: render the brief again from a clean control plane at main "
            "(AGENT_FABRIC_ROOT its main checkout, on origin's default branch, no machinery path changed), review "
            f"that, and post its report{retry}")


SAME_HEAD = ("an adjudication's head is the commit it judged the findings at, after the head they were raised on, "
             "never that head itself")


def adjudication_refusal(repo: str, pr: str, marker: review_coverage.Marker, body: str) -> str:
    """Why a report from a finding-adjudication brief may not be posted as an ADJUDICATION, or "" when it may
    (REQUEST 01a1cf77; review_coverage's ADJUDICATION_LINE): its machine lines are Judgement:s and `Finding: none`, its
    base is the head of an earlier review of this PR that raised findings, and every label it judges is one raised
    on that head, as arm_findings reads them. run() asks it for every report whose headers name the purpose
    finding-adjudication on a range base..head with base != head, and asks nothing else of it: base_refusal is not
    consulted, because the base may be the PR's merge-base or its last checkpoint's head too, and accepted there the
    report would post unmarked, as a round, from a reviewer the brief barred from raising findings (REQUEST
    01a248d1). A report that raises a finding is never one, whatever its base: its findings would join no chain that
    a later review judges. FAILS CLOSED: a lookup that fails refuses."""
    import errors  # here for the reason machine_lines_refusal gives: errors imports this module
    from github import arm_findings, review_posters
    from github.review_status.config import read_config
    lines = errors.parse_machine_lines(body)
    if lines is None or lines.unparsed or lines.findings or not lines.judgements:
        return (f"an adjudication of an earlier round carries only Judgement: lines and `{review_lines.NO_FINDINGS}`, "
                "and this one does not")
    if marker.base == marker.head:
        return SAME_HEAD
    try:
        author = (gh.pr_view(int(pr), ["author"], repo=repo) or {}).get("author")
        login = (author or {}).get("login") if isinstance(author, dict) else None
        if not isinstance(login, str) or not login:
            return f"the author of PR #{pr} could not be read, so whose reviews an adjudication judges is unknown"
        trusted = set(review_posters.for_pr(author, read_config(os.environ).review_posters)) | {login}
        reviews = gh.api_list(f"repos/{repo}/pulls/{pr}/reviews")
    except (gh.GhError, ValueError, TypeError) as e:
        return f"the reviews of PR #{pr} could not be read ({getattr(e, 'reason', e)}), so its earlier rounds are unknown"
    raised = arm_findings.raised_on(reviews, trusted, marker.base)
    if not raised:
        return (f"no review of PR #{pr} that arm reads raised a finding on its base {marker.base[:12]}, and an "
                "adjudication judges the findings raised on its base")
    stray = [label for label, _, _ in lines.judgements if label not in raised]
    if stray:
        return (f"it judges {', '.join(stray)}, which no review raised on its base {marker.base[:12]} (raised there: "
                f"{', '.join(sorted(raised))}): an adjudication judges only the findings raised on its base")
    return ""


def label_collision_refusal(repo: str, pr: str, body: str) -> str:
    """Why a report may not raise the findings it does, or "" when every label it raises is new to the PR.

    Arm's gate tells findings with one label apart only by order, and `--defer <head>:F<n>` lifts every twin at once
    (REQUEST 01a25f46: six partial reviews of one head, all numbered from F1), so the labels of one PR never collide.
    Only `Finding:` lines are checked: a `Judgement:` line names a label an earlier review raised, which is what it
    is for, so a re-review that judges F1 still open posts, and one that raises F1 again as a new finding does not
    (it numbers past the highest, as the brief says). Every review of the PR that carries one of our markers counts,
    whoever posted it: a label is taken the moment it is on the PR. FAILS CLOSED: reviews not read refuse, because
    a posted review cannot be withdrawn."""
    import errors  # here for the reason machine_lines_refusal gives: errors imports this module
    from github.review_status.base import review_order
    mine = errors.parse_machine_lines(body)
    raised = [label for label, _ in mine.findings] if mine is not None and not mine.unparsed else []
    if not raised:
        return ""
    try:
        reviews = gh.api_list(f"repos/{repo}/pulls/{pr}/reviews")
    except (gh.GhError, ValueError, TypeError) as e:
        return f"the reviews of PR #{pr} could not be read ({getattr(e, 'reason', e)}), so its taken finding labels are unknown"
    first: dict[str, dict] = {}
    # A row whose body GitHub did not return holds labels nobody can read: unknown, never "takes none" (arm_findings
    # reads it the same way).
    unread = [str(r.get("id")) if isinstance(r, dict) else "?" for r in reviews
              if not isinstance(r, dict) or not isinstance(r.get("body"), str)]
    if unread:
        return (f"{len(unread)} review(s) of PR #{pr} came back without a readable body (id {', '.join(unread[:3])}), "
                "so the finding labels they took are unknown")
    unparsed: list[str] = []
    for review in sorted(reviews, key=review_order):
        text = review["body"]
        if not (text.startswith(REVIEW_MARKER) or text.startswith(review_coverage.V2_PREFIX)):
            continue
        posted = errors.parse_machine_lines(text)
        if posted is None:  # an older report with no machine lines raises no label
            continue
        if posted.unparsed:  # its labels are unknown, as for the brief's carried_findings
            unparsed.append(review)
            continue
        for label, _ in posted.findings:
            first.setdefault(label, review)
    if unparsed:
        # Gate 4c lifts an unreadable review that a LATER trusted review names in `Supersedes:` (arm_findings._superseded),
        # and its own refusal tells the author to post exactly that. The report being posted is that later review, so its
        # own `Supersedes:` lines count, or the re-review arm demands could never raise a finding.
        from github import arm_findings, review_posters
        from github.review_status.config import read_config
        try:
            author = (gh.pr_view(int(pr), ["author"], repo=repo) or {}).get("author")
            login = (author or {}).get("login") if isinstance(author, dict) else None
            if not isinstance(login, str) or not login:
                return f"the author of PR #{pr} could not be read, so whose supersessions lift an unreadable review are unknown"
            trusted = set(review_posters.for_pr(author, read_config(os.environ).review_posters)) | {login}
        except (gh.GhError, ValueError, TypeError) as e:
            return f"the author of PR #{pr} could not be read ({getattr(e, 'reason', e)}), so its unreadable reviews cannot be told superseded"
        lifted = arm_findings._superseded(reviews, trusted) | set(map(int, arm_findings.SUPERSEDES.findall(body)))
        still = [str(r.get("id")) for r in unparsed if not (isinstance(r.get("id"), int) and r["id"] in lifted)]
        if still:
            return (f"{len(still)} review(s) of PR #{pr} whose findings cannot be read (id {', '.join(still[:3])}), "
                    "so the finding labels they took are unknown; a later review that names one in a `Supersedes: <review-id>` "
                    "line lifts it")
    taken = [label for label in raised if label in first]
    if not taken:
        return ""
    def where(review: dict) -> str:
        marker = review_coverage.parse_marker(review.get("body") or "")
        head = f", on {marker.head[:12]}" if marker else ""
        return f"{review.get('html_url') or 'review ' + str(review.get('id'))}{head}"
    named = "; ".join(f"{label} first posted in {where(first[label])}" for label in taken)
    return (f"it raises {', '.join(taken)}, already used by a review of PR #{pr} ({named}). Labels of one PR never "
            "collide: number the new findings past the highest posted, and judge an earlier finding with a "
            "`Judgement:` line, never by raising its label again")


def pr_commit_refusal(repo: str, pr: str, sha: str, head: str, base_branch: str) -> str:
    """Why sha is not known to be a commit of the PR, or "" when it is. FAILS CLOSED, as locale_only: a list not
    read does not say the sha is in it, and one GitHub cut is decided by ancestry (evidence.beyond_cut_refusal)."""
    try:
        listed = evidence.PrEvidence(repo, pr).has_commit(sha)
    except gh.GhError:
        return f"the commits of PR #{pr} could not be read"
    if listed is True:
        return ""
    if isinstance(listed, evidence.Incomplete):
        return evidence.beyond_cut_refusal(repo, pr, sha, head, base_branch, listed)
    return f"{sha[:12]} is not a commit of PR #{pr} (a force-push may have dropped it)"


def _newline_numbers(body: str) -> list[int]:
    """The 1-based "\n" line each of body.splitlines() starts on: splitlines also breaks at U+2028, \x0c and the
    like, which an editor, sed -n or nl do not count (supplier review, F2)."""
    numbers, n = [], 1
    for line in body.splitlines(keepends=True):
        numbers.append(n)
        n += line.count("\n")
    return numbers


def _dispatch_headers(lines: list[str]):
    """(opening line, closing line) of each dispatch header in order; the closing line is None for one never
    closed, and then the scan stops there."""
    i = 0
    while i < len(lines):
        m = DISPATCH_FENCE.match(lines[i])
        if not m:
            i += 1
            continue
        close = next((j for j in range(i + 1, len(lines)) if lines[j].strip() == m.group(1)), None)
        yield i, close
        if close is None:
            return
        i = close + 1


def _dispatch_headers_present(body: str) -> bool:
    return any(True for _ in _dispatch_headers(body.splitlines()))


def first_dispatch_header(text: str) -> str:
    """The first dispatch header of a brief or report, fences included, as written; "" when it has none or never
    closes it. review_codex puts the brief's own in front of the report it posts."""
    lines = text.splitlines()
    for i, close in _dispatch_headers(lines):
        return "\n".join(lines[i:close + 1]) if close is not None else ""
    return ""


def without_dispatch_headers(body: str) -> str:
    """The report as it is posted: every dispatch header taken out. A header names the dispatching session
    (parent_session_id), its job and maybe a local clone path, which the repo keeps out of what it publishes; the
    ledger reads the header from the transcript, and evidence_refusal has read the mode already, so the PR loses
    nothing. Only after evidence_refusal passed: it is what makes every header closed. A report with none is
    posted byte for byte."""
    spans = list(_dispatch_headers(body.splitlines()))
    if not spans:
        return body
    drop = {j for i, close in spans for j in range(i, close + 1)}
    # Kept with their own line ends, and the same split as the scan's: splitlines breaks at U+2028, \x0c and the
    # like too, and a rejoin with "\n" would rewrite those in the findings that stay.
    kept = body.splitlines(keepends=True)
    return "".join(line for n, line in enumerate(kept) if n not in drop).strip("\r\n")


def machine_lines_refusal(body: str) -> str:
    """Why a report's machine lines may not be posted, or "" when they parse. Read with errors.parse_machine_lines,
    the reader arm uses (arm_findings): a posted review cannot be withdrawn, so a report that reader leaves
    unread would refuse arm for the PR for good, and nothing supersedes it."""
    # Here, not at the top: errors imports this module for REVIEW_MARKER, so a top-level import is a cycle.
    import errors
    review = errors.parse_machine_lines(body, whole=True)
    shapes = f"`{review_lines.FINDING_SHAPE}`, `{review_lines.JUDGEMENT_SHAPE}`; with no finding, `{review_lines.NO_FINDINGS}`"
    if review is None:
        return ("it has no Finding:/Judgement: lines, which are what the gate reads a review by. End the report "
                f"with them: {shapes}")
    if not review.unparsed:
        return ""
    named = "".join(f"\n  {m}" for m in review.malformed)
    return (f"these Finding:/Judgement: lines do not parse, and a posted review cannot be withdrawn:{named}\n"
            f"The shapes are {shapes}")


def is_codex(model: str) -> bool:
    return (model or "").strip().lower() == "codex"


def evidence_warnings(root: str, marker: review_coverage.Marker, body: str, model: str) -> list[str]:
    """The warnings for a report's Evidence: citations (agent-fabric ADR-065 §5 rule 9), empty when it is not checked.
    ADVISORY: the caller prints these and goes on as if there were none, so nothing in here may raise or refuse."""
    import errors   # inside: errors imports this module (REVIEW_MARKER); machine_lines_refusal already needed it
    # Codex's report is rendered from a structured answer that holds no ids (review_codex.render_review), so every one
    # of its findings would read "no Evidence line": a warning about the engine, not about the report.
    if is_codex(model) or all(rest.strip() == "none" for rest in errors.FINDING_LINE.findall(body)):
        return []
    try:
        # Imported here, inside the try: this module is loaded only for the citation check, and a failure to load it
        # is that check's one warning, never a traceback after every refusal has already passed.
        from github import review_observations
        # The writer's own resolver, so the log read is the one the review server wrote: a file the operator named,
        # else every log of this agent's state directory, which problems() scopes to the range.
        from review_mcp.server import obs_log_path
        named = os.environ.get("FABRIC_REVIEW_OBS_LOG")
        logs = obs_log_path()
        if named:
            paths = [logs] if os.path.exists(logs) else []
        else:
            folder = os.path.dirname(logs)
            paths = ([os.path.join(folder, n) for n in sorted(os.listdir(folder)) if n.endswith(".jsonl")]
                     if os.path.isdir(folder) else [])
        texts = []
        for p in paths:
            with open(p, encoding="utf-8") as fh:
                texts.append(fh.read())
        base, head, commits = review_observations.range_commits(root, marker.base, marker.head)
        # No log at all reaches problems() as no text: its one "no observation log" problem, never a count of dangling ids.
        return review_observations.problems(body, texts, base, head, commits)
    except Exception as e:   # noqa: BLE001 — advisory: any failure is the one warning, never a refusal or a crash
        return [f"the observation log could not be read, so no citation was checked ({type(e).__name__}: {e})"]


def identity(fabric: str, *args: str) -> str:
    ident = os.path.join(fabric, "runtime", "identity.py")
    if not os.path.exists(ident):
        return ""
    rc, out = local.probe([sys.executable, ident, *args])
    return out.strip() if rc == 0 else ""


def run(argv: list[str], stdin) -> int:
    pr, model, given_head, dry = "", "", "", False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--model", "--head"):
            if i + 1 >= len(argv):
                die(f"{a} needs a value")
            if a == "--model":
                model = argv[i + 1]
            else:
                given_head = argv[i + 1]
            i += 2
            continue
        if a == "--dry-run":
            dry = True
        elif a in ("-h", "--help"):
            print(HELP)
            return 0
        elif a.startswith("-"):
            die(f"unknown option '{a}' (try --help)")
        else:
            if pr:
                die(f"only one PR number, got '{pr}' and '{a}'")
            pr = a
        i += 1
    if not pr:
        die("a PR number is required (try --help)")
    if not re.fullmatch(r"[1-9][0-9]*", pr):
        die(f"'{pr}' is not a PR number")
    # The full sha, as GitHub's commit_id takes it: an abbreviation would be a second resolution, against a clone
    # that may not hold the commit.
    if given_head and not SHA.fullmatch(given_head):
        die(f"--head '{given_head}' is not a full commit sha")
    for binary in ("gh", "git", "hostname"):
        if not shutil.which(binary):
            die(f"{binary} is required but not installed.")

    # STDIN, never an argument. See the help.
    if callable(stdin):
        stdin = stdin()
    if stdin is None:
        die("the review body is read from stdin — pipe it, or use <<'EOF' … EOF")
    body = stdin
    if not body.strip(" \t\n"):
        die("the review body is empty.")
    # Before anything is read of the PR: what the report is decides it, whichever PR it names, --dry-run too.
    refusal = evidence_refusal(body)
    if refusal:
        die(f"not posting this report as the review of a head: {refusal}.")
    reviewed, refusal = report_head(body)
    if refusal:
        die(f"not posting this report: {refusal}.")
    if reviewed is None and not given_head:
        die("not posting this report: it has no dispatch header and no --head, so the commit it reviewed is "
            "unknown, and posted on the PR's head it would read as the review of whatever was pushed last. "
            "Post the review class's report whole, its agent-fabric-dispatch v1 block first as the brief gave it: "
            "--head alone posts nothing, because a review is posted as v2 and its range comes from that header.")
    if reviewed and given_head and given_head != reviewed:
        die(f"not posting this report: --head {given_head[:12]} is not the head_sha {reviewed[:12]} its dispatch "
            "header names.")
    reviewed = reviewed or given_head
    purpose, refusal = report_purpose(body)
    if refusal:
        die(f"not posting this report: {refusal}.")
    refusal = rendered_refusal(body)
    if refusal:
        die(f"not posting this report: {refusal}.")
    marker, refusal = report_range(body)
    if refusal:
        die(f"not posting this report: {refusal}.")
    if marker is None:
        # ADR-065 §5 rule 4: v1 is read, never written. A v1 review counts as coverage of its head and names no range,
        # so a new one would be the review the v2 checks were made to stop.
        die("not posting this report: " + (
            "it has no dispatch header, and a review is posted as v2, which takes its range (base_sha, head_sha, "
            "card_base, config) from the header" if not _dispatch_headers_present(body) else
            "its dispatch header names none of card_base and config, and a review is posted as v2, which records them")
            + ". Brief the review on a range (fabric-review brief) and post the report whole, header first.")
    body = without_dispatch_headers(body)
    if not body.strip(" \t\n"):
        die("the review body is empty once its dispatch header is taken out.")
    body, coverage = v2_report(body)
    refusal = machine_lines_refusal(body)
    if refusal:
        die(f"not posting this report: {refusal}.")

    try:
        repo = gh.this_repo()
    except gh.GhError as e:
        die(f"could not resolve the repository: {e.reason}.")
    try:
        meta = gh.pr_view(int(pr), ["number", "state", "headRefName", "headRefOid", "baseRefName"])
    except (gh.GhError, ValueError):
        die(f"could not read PR #{pr} in {repo} (--repo names another repository).")
    # FAILS CLOSED, and this is what makes the lane guard true: a payload
    # missing the branch read as "names no session" in the bash, and the
    # guard took the POSTING path.
    meta = meta if isinstance(meta, dict) else {}
    branch, head, state = meta.get("headRefName"), meta.get("headRefOid"), meta.get("state")
    if not isinstance(branch, str) or not branch:
        die(f"could not read the head branch of PR #{pr} — refusing, because ownership is unknown.")
    if not isinstance(head, str) or not head:
        die(f"could not read the head commit of PR #{pr} — refusing.")
    base_branch = meta.get("baseRefName")
    if not isinstance(base_branch, str) or not base_branch:
        die(f"could not read the base branch of PR #{pr}, so the review's base cannot be tied to it — refusing.")

    # ── lane guard ──────────────────────────────────────────────────
    # Same rule as pr-reply, and the same reason: a review cannot be
    # unsent, and another session is mid-flight on work you cannot see.
    root = local.toplevel()
    if not root:
        die("not inside a git worktree, so the session's working-copy identity is unknown — refusing.")
    # The session is the AGENT — the Linux login — on this host. Older
    # branches carry the working-copy name in the second segment, so that
    # is accepted as this session too while they last.
    fabric = roots.sibling_checkout(root)
    host = local.probe(["hostname", "-s"])[1].strip()
    agent = identity(fabric) or local.probe(["id", "-un"])[1].strip()
    me, me_legacy = f"{host}/{agent}", f"{host}/{os.path.basename(root)}"
    owner = "/".join(branch.split("/")[:2])
    carve_out = False
    if not branch_names_a_session(branch):
        say(f"post-review: #{pr} is on '{branch}', which names no session.")
        say("  No session owns it, so there is nobody to defer to — posting.")
    elif owner not in (me, me_legacy):
        # The one exception: a locale's translations are committed by that
        # locale's holder and merged by fabric-coordinator (agent-fabric's
        # AGENTS.md, the locale carve-out), so the merger must post the
        # review its gate counts. The role this session was LAUNCHED with
        # is the one in its prompt; a binding changed under it since does
        # not count (review of #68), and a session the launcher did not
        # start holds no role at all (review of #70).
        role = identity(fabric, "--role")
        if os.environ.get("AGENT_FABRIC_LAUNCH_ROLE", "") != role:
            role = ""
        if role == "fabric-coordinator" and locale_only(repo, pr):
            say(f"post-review: #{pr} belongs to '{owner}' and touches only locale translations;")
            say("  posting as the locale carve-out's merger (fabric-coordinator).")
            carve_out = True
        else:
            say(f"post-review: #{pr} belongs to '{owner}', and this session is '{me}'.")
            say("  Not posting. That session is mid-flight on work you cannot see,")
            say("  and a review cannot be unsent. Raise it in the PR instead.")
            return 2

    # The head the review read, never the head now: a review of an older head posted as the new one's reads in the
    # gate as coverage of commits nobody reviewed (the module docstring).
    commit = reviewed
    if commit != head:
        refusal = pr_commit_refusal(repo, pr, commit, head, base_branch)
        if refusal:
            die(f"not posting this report: {refusal}.")
    refusal = range_refusal(root, marker, coverage)
    if refusal:
        die(f"not posting this report: {refusal}.")
    refusal = machinery_refusal(root, repo, pr, marker)
    if refusal:
        die(f"not posting this report: {refusal}.")
    refusal = label_collision_refusal(repo, pr, body)
    if refusal:
        die(f"not posting this report: {refusal}.")
    # The brief's purpose decides, never the order of two checks (REQUEST 01a248d1): a base base_refusal accepts may
    # still be an adjudication's (the base branch reached the head its findings were raised on, or that head is the
    # last checkpoint's), and a report briefed as a review that judges only is no adjudication on any base. The
    # legacy H..H adjudication (base == head) is a round from the checkpoint at H, which base_refusal decides.
    adjudication = purpose == ADJUDICATION_PURPOSE and marker.base != marker.head
    if adjudication:
        refusal = adjudication_refusal(repo, pr, marker, body)
        if refusal:
            die(f"not posting this report as an adjudication, which its dispatch header's purpose makes it: {refusal}.")
        say(f"post-review: an adjudication of the findings raised on {marker.base[:12]}, judged at {marker.head[:12]}.")
    else:
        refusal = base_refusal(root, repo, pr, base_branch, marker)
        if refusal:
            if purpose == ADJUDICATION_PURPOSE:
                refusal += f"; nor is it an adjudication, though its purpose says {ADJUDICATION_PURPOSE}: {SAME_HEAD}"
            die(f"not posting this report: {refusal}.")
    # Said on stdout with the URL, not as a warning: which commit the review is recorded on is the result.
    recorded = (f"recorded on {commit}, the head of PR #{pr}." if commit == head else
                f"recorded on {commit}; the head {head} of PR #{pr} is not covered by it.")

    # ── assemble ────────────────────────────────────────────────────
    # The marker goes FIRST so it survives any truncation a reader
    # applies, and so the first line identifies the review.
    header = marker.line()
    if adjudication:
        # The second line, where review_coverage.is_adjudication reads it: arm_findings and review_checkpoint key on it.
        header += "\n" + review_coverage.ADJUDICATION_LINE
    if not coverage.complete:
        header += "\n" + review_coverage.partial_line(coverage)
    if model:
        header += f"\n<!-- model: {model} -->"
    if carve_out:
        header += "\n<!-- posted by the locale carve-out's merger -->"
    # The second engine (agent-fabric ADR-053) is not the review class, and
    # its review must not say it is; the marker and its reading are the same.
    who = ("Codex, the second review engine, run once against the commit this review is on" if is_codex(model)
           else "the review class, dispatched against the commit this review is on")
    intro = f"""**Blind review** — {who} with a
brief of facts and none of the author's session context. Its findings
are judged before they are answered; the judgement follows in the PR."""
    if adjudication:
        intro = (f"**Adjudication** — {who}: judgements, at {marker.head[:12]}, of the findings raised on "
                 f"{marker.base[:12]}; it raises none and is no step of a review chain.")
    block = review_coverage.render_block(coverage)
    full_body = f"{header}\n{intro}\n\n{body}\n\n{block}\n"
    comment = ""
    if len(full_body) > review_coverage.MAX_REVIEW_CHARS:
        # Too long for one review: the marker and the coverage are what the gate reads, so they stay in the review,
        # and the prose goes to a PR comment the review points at. The comment is posted FIRST (its URL is in the
        # review), so a failure between the two leaves a comment and no review, never a review pointing nowhere.
        comment = (f"Report of the blind review of {marker.head} (range {marker.base[:12]}..{marker.head[:12]}), "
                   f"too long for one review; its marker and coverage are in the review that points here.\n\n{body}\n")
        if len(comment) > review_coverage.MAX_REVIEW_CHARS:
            die(f"not posting this report: the report is {len(body)} characters, over the "
                f"{review_coverage.MAX_REVIEW_CHARS} GitHub takes in one comment, and it does not fit a review either "
                f"({len(full_body)} with its coverage block).")
        # The machine lines stay in the review: fabric-errors counts a review by them (a review without any reads
        # as zero findings, not as unknown), and the next round's brief quotes this body as the previous findings,
        # which a reviewer with no network cannot fetch from the comment.
        # Never empty: machine_lines_refusal passed, so the report holds a Finding: line.
        machine = "\n".join(l for l in body.split("\n") if MACHINE_LINE.match(l))

        def stub(url: str) -> str:
            return (f"{header}\n{intro}\n\nThe report is {len(body)} characters, more than one review holds: {url}"
                    f"\n\n{machine}\n\n{block}\n")
        # A comment URL is at most 255 characters (a 39-character owner, a 100-character repository, the numbers).
        if len(stub("https://github.com/" + "x" * 236)) > review_coverage.MAX_REVIEW_CHARS:
            die(f"not posting this report: its coverage block and machine lines alone make the review "
                f"{len(stub(''))} characters, over the {review_coverage.MAX_REVIEW_CHARS} GitHub takes, with nothing of "
                "the report in it.")
        full_body = stub("<the report's comment>")
    # The body the readers will be given, read with their parser: the report around the block is model text, and an
    # unclosed fence in it swallows the block written after it (the block validated above is then not the one a
    # reader finds).
    refusal = readback_refusal(full_body, marker, coverage, adjudication)
    if refusal:
        die(f"not posting this report: {refusal}.")
    # After every refusal, so a report that is not posted is not also warned about; before --dry-run, which shows them.
    for warning in evidence_warnings(root, marker, body, model):
        say(f"post-review: warning, Evidence (advisory, ADR-065 §5 rule 9): {warning}")

    if dry:
        print(f"would post a review to #{pr} ({state}), {recorded}")
        if comment:
            print("--- comment, posted first (the review points at it) ---")
            print(comment)
        print("--- body ---")
        print(full_body)
        return 0

    # The payload in a file, never -f body="…": a review body quotes code
    # by definition. gh's own --jq picks the URL out; the jq binary is not
    # involved.
    def send(path: str, payload: dict, what: str) -> str:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False) as f:
            json.dump(payload, f, ensure_ascii=False)
            name = f.name
        try:
            return gh.run(["api", path, "--input", name, "--jq", ".html_url"], what=what).strip()
        finally:
            os.unlink(name)

    comment_url = ""
    # GitHub's own reason, not a bare "rejected": the first transient
    # failure on #69 said nothing, and a hand-made retry to learn why
    # posted an unmarked review. No automatic retry: a timeout may have
    # posted it, and a second post is a duplicate review on the PR.
    if comment:
        try:
            comment_url = send(f"repos/{repo}/issues/{pr}/comments", {"body": comment},
                               f"gh api POST repos/{repo}/issues/{pr}/comments")
        except gh.GhError as e:
            die(f"the report's comment was rejected by GitHub (PR #{pr}): {e.reason}. No review was posted. Look at the PR "
                "before re-running — a timeout may have posted the comment.")
        if not comment_url:
            die("GitHub accepted the comment but returned no URL, so the review cannot point at it — treat as NOT "
                "posted, and look at the PR for the comment before re-running.")
        full_body = stub(comment_url)
        if len(full_body) > review_coverage.MAX_REVIEW_CHARS:
            die(f"not posting the review: with the comment's URL it is {len(full_body)} characters, over the "
                f"{review_coverage.MAX_REVIEW_CHARS} one review holds; the report's comment {comment_url} is already there.")
        refusal = readback_refusal(full_body, marker, coverage, adjudication)
        if refusal:
            die(f"not posting the review: {refusal}; the report's comment {comment_url} is already there.")
    there = f"; the report's comment {comment_url} is already there" if comment_url else ""
    try:
        url = send(f"repos/{repo}/pulls/{pr}/reviews", {"body": full_body, "event": "COMMENT", "commit_id": commit},
                   f"gh api POST repos/{repo}/pulls/{pr}/reviews")
    except gh.GhError as e:
        die(f"the review was rejected by GitHub (PR #{pr}): {e.reason}. Look at the PR before re-running — "
            f"a timeout may have posted it{there}; never post it by hand, unmarked.")
    if not url:
        die(f"GitHub accepted the request but returned no review URL — treat as NOT posted{there}.")
    print(f"posted review: {url}")
    print(f"  {recorded}")
    return 0


def main() -> int:
    common.apply_project_env("post-review")
    try:
        return run(sys.argv[1:], common.read_body)
    except Refused as e:
        say(f"post-review: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
