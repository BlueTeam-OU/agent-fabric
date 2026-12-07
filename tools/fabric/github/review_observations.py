#!/usr/bin/env python3
"""tools/fabric/github/review_observations.py — does each finding of a review report cite a tool result its reviewer really got?

    review_observations.py REPORT_FILE OBSERVATION_LOG     one problem per line on stdout; exit 1 with problems, 0 without, 2 unreadable input

Idea from alibaba/open-code-review (its --analysis mode): every tool result carries an id, the report cites ids, a program rejects a
citation that is missing or points at a failed call. Here the ids are the `OBS: obs-<n>` lines of review_mcp/server.py (stamped on each
review_* result) and the log is the JSON-lines file that server appends (one {id, tool, args, ok, bytes} per call; ids count from 1
per server process, so one log is one server).

CONTRACT
  findings  the `Finding:` lines of the report, as errors.FINDING_LINE reads them (`Finding: none` is no finding). A finding cites
            with `[[obs-<n>]]` anywhere on its line, n a positive integer without a leading zero.
  problems  per finding: no citation at all; a citation that names an id of the wrong shape (anything `[[obs...]]` that is not
            `obs-<n>`, the prefix matched without regard to case so `[[OBS-1]]` is malformed, not absent); an id the log has no
            call for; an id whose call failed (ok false). Per log: a line that is not a JSON object with a string id and a boolean ok,
            and an id logged twice (two servers' logs joined: which call a citation means is unknown).
  advisory  nothing here gates a post or an arm; a caller prints the problems as warnings.
  unknown   an empty log is not "no calls": every citation then names no logged call. A report with no `Finding:` line has nothing to
            check and no problems: whether a report must have findings is post_review's rule.
"""
from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import errors  # noqa: E402 — python-dev's file: imported, never copied

CITATION = re.compile(r"\[\[((?i:obs)[^\[\]]*)\]\]")
OBS_ID = re.compile(r"obs-[1-9][0-9]*")


def read_log(text: str) -> tuple[dict[str, dict], list[str]]:
    """(calls by id, problems with the log itself)."""
    calls: dict[str, dict] = {}
    problems: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not isinstance(row.get("ok"), bool):
            problems.append(f"observation log line {number} is not a call record (an object with a string id and a boolean ok)")
        elif row["id"] in calls:
            problems.append(f"observation log names {row['id']} twice (line {number}): which call a citation means is unknown")
        else:
            calls[row["id"]] = row
    return calls, problems


def problems(report: str, log_text: str) -> list[str]:
    calls, out = read_log(log_text)
    for rest in errors.FINDING_LINE.findall(report):
        if rest.strip() == "none":
            continue
        label = rest.split("|", 1)[0].strip() or "?"
        cited = CITATION.findall(rest)
        if not cited:
            out.append(f"finding {label} cites no [[obs-N]] observation")
        for ident in cited:
            if not OBS_ID.fullmatch(ident):
                out.append(f"finding {label} cites [[{ident}]]: not an observation id (obs-<n>)")
            elif ident not in calls:
                out.append(f"finding {label} cites {ident}: no such call in the observation log")
            elif not calls[ident]["ok"]:
                out.append(f"finding {label} cites {ident}: that call failed ({calls[ident].get('tool')})")
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: review_observations.py REPORT_FILE OBSERVATION_LOG", file=sys.stderr)
        return 2
    try:
        with open(argv[0], encoding="utf-8") as fh:
            report = fh.read()
        with open(argv[1], encoding="utf-8") as fh:
            log = fh.read()
    except (OSError, ValueError) as e:
        print(f"review_observations: cannot read input ({type(e).__name__})", file=sys.stderr)
        return 2
    found = problems(report, log)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
