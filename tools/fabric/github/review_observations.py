#!/usr/bin/env python3
"""tools/fabric/github/review_observations.py — does each finding of a review report stand on tool results its reviewer really got?

    review_observations.py REPORT_FILE LOG_PATH [--repo DIR] [--range BASE HEAD]

LOG_PATH is one observation log or the directory review_mcp/server.py writes them to. The range is the marker's of the report
(its first line, or its dispatch headers) unless --range names it; DIR is the clone `git rev-list` reads it in (default: the
current directory). One problem per line on stdout; exit 1 with problems, 0 without, 2 on unreadable input.

Idea from alibaba/open-code-review (--analysis): every tool result carries an id, the report cites ids, a program rejects a citation
that is missing or points at a failed call. The ids are the `OBS: obs-<n>` lines of the review_* results (review_mcp/server.py),
the log its JSON lines {id, tool, args, ok, bytes, resolved}.

CONTRACT
  citation  a machine line, never prose: `Evidence: F<n> | obs-<n>[, obs-<n>...]`, read by errors.read_evidence (one reader, beside
            Finding:/Judgement:). A `[[obs-1]]` inside a summary is nothing: a review of this feature quotes them.
  scope     a log holds every call of one server, which serves one session (its rounds and subagents), and ids count per server. A
            row counts for a review only when every commit it resolved lies in the review's range (base, head and what is between);
            the rest are another review's.
  problems  per finding: no Evidence line; an id naming no in-range call; an id logged twice in the range (two servers: which call is
            meant is unknown); an id whose call failed; no cited call that covers the finding's path (review_show or review_blame of
            it, review_grep or review_diff whose pathspec includes it, or a patch diff of exactly the range). A finding whose path is
            `-` has none to cover. Also: an Evidence line that does not fit or repeats a label, one naming no finding, and a log line
            that is no call record. The built-in Read/Glob/Grep have no id: a finding standing on them reads "no review_* call covers".
  unknown   no row inside the range (no log, an old server that stamped nothing, another review's log) is ONE problem, "no observation
            log", never a citation count of dangling ids. Nothing is read as "no calls, so nothing to check".
  advisory  nothing here gates a post or an arm (j236); a caller prints the problems as warnings.
"""
from __future__ import annotations

import fnmatch
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import errors  # noqa: E402 — python-dev's file: imported, never copied
from github import review_coverage  # noqa: E402

COVERING = ("review_show", "review_blame", "review_grep", "review_diff")


def read_rows(texts: list[str]) -> tuple[list[dict], list[str]]:
    """(the call records of the log texts, problems with their lines)."""
    rows: list[dict] = []
    problems: list[str] = []
    for text in texts:
        for number, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                row = None
            if (not isinstance(row, dict) or not isinstance(row.get("id"), str) or not isinstance(row.get("ok"), bool)
                    or not isinstance(row.get("resolved"), dict) or not all(isinstance(v, str) for v in row["resolved"].values())):
                problems.append(f"observation log line {number} is not a call record (an object with a string id, a boolean ok and a resolved object)")
            else:
                rows.append(row)
    return rows, problems


def _specs(args: dict) -> list[str]:
    spec = args.get("pathspec")
    return [spec] if isinstance(spec, str) else [s for s in spec if isinstance(s, str)] if isinstance(spec, list) else []


def _matches(spec: str, path: str) -> bool:
    return spec == path or path.startswith(spec.rstrip("/") + "/") or fnmatch.fnmatchcase(path, spec)


def covers(row: dict, path: str, base: str, head: str) -> bool:
    """Whether the call put `path` of the range in front of the reviewer."""
    args = row.get("args")
    if not isinstance(args, dict) or row.get("tool") not in COVERING:
        return False
    resolved = row["resolved"]
    if row["tool"] in ("review_show", "review_blame"):
        return args.get("path") == path
    if row["tool"] == "review_grep":
        return any(_matches(s, path) for s in _specs(args))
    if args.get("output") not in (None, "patch"):   # a stat or a name list shows no content
        return False
    specs = _specs(args)
    if specs:
        return any(_matches(s, path) for s in specs)
    return resolved.get("base") == base and resolved.get("head") == head


def problems(report: str, log_texts: list[str], base: str, head: str, range_commits: set[str]) -> list[str]:
    all_rows, out = read_rows(log_texts)
    rows = [r for r in all_rows if r["resolved"] and set(r["resolved"].values()) <= range_commits]
    if not rows:
        return ["no observation log for this review's range (no call of any log read a commit between its base and head)"] + out
    by_id: dict[str, list[dict]] = {}
    for r in rows:
        by_id.setdefault(r["id"], []).append(r)
    cited, bad = errors.read_evidence(report)
    out += [f"Evidence line does not fit `Evidence: F<n> | obs-<n>[, obs-<n>...]`: {b}" for b in bad]
    evidence = dict(cited)
    labels = []
    for rest in errors.FINDING_LINE.findall(report):
        if rest.strip() == "none":
            continue
        fields = [f.strip() for f in rest.split("|", 4)]
        label = fields[0] or "?"
        labels.append(label)
        path = fields[3].split(":", 1)[0] if len(fields) == 5 and fields[3] != "-" else None
        ids = evidence.get(label)
        if not ids:
            out.append(f"finding {label} has no Evidence line")
            continue
        good = []
        for ident in ids:
            calls = by_id.get(ident, [])
            if not calls:
                out.append(f"finding {label} cites {ident}: no such call in the log, inside this range")
            elif len(calls) > 1:
                out.append(f"finding {label} cites {ident}: {len(calls)} calls in the range have it (two servers), which one is unknown")
            elif not calls[0]["ok"]:
                out.append(f"finding {label} cites {ident}: that call failed ({calls[0].get('tool')})")
            else:
                good.append(calls[0])
        if path is not None and good and not any(covers(r, path, base, head) for r in good):
            out.append(f"finding {label} cites no review_* observation that covers {path}")
    out += [f"Evidence line names {label}, which is no finding of the report" for label in evidence if label not in labels]
    return out


def _git(repo: str, *args: str) -> str:
    ran = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, timeout=60, check=False,
                         env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
    if ran.returncode != 0:
        raise ValueError(f"git {args[0]} failed")
    return ran.stdout


def range_commits(repo: str, base: str, head: str) -> tuple[str, str, set[str]]:
    """(base, head as full commit ids, the commits of base..head with both): the log holds full ids, so a short or symbolic
    name the caller typed is resolved before it is compared with them."""
    full = [_git(repo, "rev-parse", "--verify", "--end-of-options", f"{x}^{{commit}}").strip() for x in (base, head)]
    return full[0], full[1], set(_git(repo, "rev-list", f"{full[0]}..{full[1]}").split()) | set(full)


def main(argv: list[str]) -> int:
    repo, rng, rest = ".", None, []
    it = iter(argv)
    for a in it:
        if a == "--repo":
            repo = next(it, "")
        elif a == "--range":
            rng = (next(it, ""), next(it, ""))
        else:
            rest.append(a)
    if len(rest) != 2:
        print("usage: review_observations.py REPORT_FILE LOG_PATH [--repo DIR] [--range BASE HEAD]", file=sys.stderr)
        return 2
    try:
        with open(rest[0], encoding="utf-8") as fh:
            report = fh.read()
        if os.path.isdir(rest[1]):
            names = sorted(n for n in os.listdir(rest[1]) if n.endswith(".jsonl"))
            paths = [os.path.join(rest[1], n) for n in names]
        else:
            paths = [rest[1]] if os.path.exists(rest[1]) else []   # no log at all is the one "no observation log" problem, not unreadable input
        texts = []
        for p in paths:
            with open(p, encoding="utf-8") as fh:
                texts.append(fh.read())
        if rng is None:
            marker = review_coverage.parse_marker(report)
            if marker is None:
                from github import post_review   # lazy: it pulls the gh client in
                marker, _why = post_review.report_range(report)
            if marker is None:
                raise ValueError("the report names no range")
            rng = (marker.base, marker.head)
        base, head, commits = range_commits(repo, *rng)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print(f"review_observations: cannot read input ({type(e).__name__}: {e})", file=sys.stderr)
        return 2
    found = problems(report, texts, base, head, commits)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
