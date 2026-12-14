#!/usr/bin/env python3
"""tools/fabric/github/arm_findings.py, j301: a fixed / not-real judgement closes a finding only if the judging
review's coverage block did not mark the finding's path "not read" while that path was in the review's range.
Pure: review objects in, Reading out. Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from github import arm_findings  # noqa: E402

fails: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)
        print("     " + detail)


H0, H1, H2 = "a" * 40, "b" * 40, "c" * 40
F1 = "Finding: F1 | P2 | likely | {path} | it leaks"


def review(rid: int, base: str, head: str, lines: str, cover: dict | None = None, adjudication: bool = False) -> dict:
    first = f"<!-- agent-fabric-review v2 base={base} head={head} card={'e' * 40} config={'d' * 64} -->\n"
    if adjudication:
        first += "<!-- agent-fabric-review adjudication: judgements of the findings raised on base, no chain -->\n"
    block = "" if cover is None else f"\n```agent-fabric-coverage v1\n{json.dumps({'lenses': {}, **cover})}\n```\n"
    return {"id": rid, "user": {"login": "me"}, "body": first + f"\n## Report\n\n{lines}\n{block}", "commit_id": head}


def entry(status: str) -> dict:
    return {"status": status} if status == "read" else {"status": status, "reason": "too big"}


def M(path: str, src: str | None = None, st: str = "M") -> tuple:
    return (st, src, path)


def run(path: str, verdict: str, cover: dict | None, range_paths=None, adjudication: bool = False, why: str = "because"):
    raised = review(1, H0, H1, F1.format(path=path))
    judge = review(2, H1 if not adjudication else H1, H2, f"Judgement: F1 | {verdict} | {why}\nFinding: none", cover,
                   adjudication)
    got = arm_findings.read([raised, judge], {"me"}, range_paths)
    return got.open[0] if got.open else None, got


for verdict in ("fixed", "not-real"):
    f, _ = run("a.py:3", verdict, {"paths": {"a.py": entry("not read")}})
    check(f"{verdict} by a review whose own entry marks the path not read stays open as not_reviewed",
          f is not None and f.not_reviewed_by == "2", repr(f))
    f, _ = run("a.py:3", verdict, {"paths": {"a.py": entry("read")}})
    check(f"{verdict} with the path read closes", f is None)

f, _ = run("a.py:3", "fixed", {"paths": {}, "default": entry("not read")}, lambda b, h: [M("a.py"), M("b.py")])
check("default not read, no own entry, path in the range: open as not_reviewed", f is not None and f.not_reviewed_by == "2")
f, _ = run("a.py:3", "fixed", {"paths": {}, "default": entry("not read")}, lambda b, h: [M("b.py")])
check("default not read, path outside the review's range: the judgement closes (a fix-range review cannot read it)", f is None)
f, _ = run("a.py:3", "fixed", {"paths": {}, "default": entry("not read")}, lambda b, h: None)
check("default not read, range unreadable: held open, never assumed outside", f is not None and f.not_reviewed_by == "2")
f, _ = run("a.py:3", "fixed", {"paths": {}, "default": entry("read")}, lambda b, h: [M("a.py")])
check("default read closes", f is None)
f, _ = run("a.py:3", "fixed", {"paths": {"b.py": entry("not read")}}, lambda b, h: [M("a.py"), M("b.py")])
check("another path not read, none for this one and no default: closes", f is None)
f, _ = run("a.py", "fixed", {"paths": {"a.py": entry("not read")}})
check("a path with no :line matches its entry too", f is not None and f.not_reviewed_by == "2")
f, _ = run("a:1.py:3", "fixed", {"paths": {"a:1.py": entry("not read")}})
check("only a trailing :line is stripped", f is not None)
f, _ = run("-", "fixed", {"paths": {"a.py": entry("not read")}, "default": entry("not read")}, lambda b, h: None)
check("a finding with no path (-): unchanged, closes", f is None)
f, _ = run("a.py:3", "fixed", None)
check("a judging review with no coverage block: unchanged, closes", f is None)
f, _ = run("a.py:3", "fixed", {"paths": {"a.py": entry("not read")}}, adjudication=True)
check("an adjudication is held to the same rule", f is not None and f.not_reviewed_by == "2")

# j301 round 2: renames and deletions in the judging range
f, _ = run("old.py:9", "fixed", {"paths": {"new.py": entry("not read")}}, lambda b, h: [M("new.py", "old.py", "R")])
check("renamed in the range, the block names the new name not read: open", f is not None and f.not_reviewed_by == "2")
f, _ = run("old.py:9", "fixed", {"paths": {"old.py": entry("not read")}}, lambda b, h: [M("new.py", "old.py", "R")])
check("renamed in the range, the block names the source not read: open", f is not None)
f, _ = run("old.py:9", "fixed", {"paths": {"new.py": entry("read")}}, lambda b, h: [M("new.py", "old.py", "R")])
check("renamed in the range, read under the new name: closes", f is None)
f, _ = run("new.py:9", "fixed", {"paths": {"old.py": entry("not read")}}, lambda b, h: [M("new.py", "old.py", "R")])
check("finding on the new name, the block names the source not read: open", f is not None)
f, _ = run("old.py:9", "fixed", {"paths": {}, "default": entry("not read")}, lambda b, h: [M("new.py", "old.py", "R")])
check("renamed in the range, default not read: open", f is not None)
f, _ = run("gone.py:9", "fixed", {"paths": {"gone.py": entry("read")}}, lambda b, h: [M("gone.py", None, "D")])
check("deleted in the range, block marks it read: closes (j181)", f is None)
f, _ = run("gone.py:9", "fixed", {"paths": {"gone.py": entry("not read")}}, lambda b, h: [M("gone.py", None, "D")],
           why="the fix deletes gone.py")
check("deleted in the range, marked not read but the reason names the deletion: closes (j181)", f is None)
f, _ = run("gone.py:9", "fixed", {"paths": {}, "default": entry("not read")}, lambda b, h: [M("gone.py", None, "D")],
           why="gone.py was removed")
check("deleted in the range, default not read, the reason names the removal: closes (j181)", f is None)
f, _ = run("gone.py:9", "fixed", {"paths": {"gone.py": entry("not read")}}, lambda b, h: [M("gone.py", None, "D")])
check("deleted in the range, neither a read mark nor a named deletion: open as not_reviewed", f is not None and f.not_reviewed_by == "2")
f, _ = run("gone.py:9", "fixed", {"paths": {"gone.py": entry("not read")}}, lambda b, h: [M("gone.py", None, "D")],
           why="deleted other.py")
check("the reason names a deletion of another path only: open", f is not None)
f, _ = run("gone.py:9", "fixed", {"paths": {"gone.py": entry("not read")}}, lambda b, h: [M("gone.py", None, "D")],
           why="gone.py is fine now")
check("the reason names the path but no deletion: open", f is not None)
for why, closes, what in (("deleted data.py", False, "another path whose name contains this one"),
                          ("a.py was not removed", False, "a negated removal"),
                          ("deleted `a.py`", True, "a backticked path after the word"),
                          ("a.py was deleted", True, "the path before the word")):
    f, _ = run("a.py:9", "fixed", {"paths": {"a.py": entry("not read")}}, lambda b, h: [M("a.py", None, "D")], why=why)
    check(f"deleted path, reason {why!r} ({what}): {'closes' if closes else 'open as not_reviewed'}",
          (f is None) == closes and (closes or f.not_reviewed_by == "2"))
f, _ = run("gone.py:9", "fixed", {"paths": {"gone.py": entry("not read")}}, lambda b, h: [M("gone.py", None, "D")],
           why="the fix deletes gone.py", adjudication=True)
check("an adjudication's reason naming the deletion closes (the reason reaches _unread)", f is None)
f, _ = run("gone.py:9", "fixed", {"paths": {"gone.py": entry("read")}}, lambda b, h: [M("other.py")])
check("control: the same block, not deleted in the range: closes", f is None)
f, _ = run("gone.py:9", "fixed", {"paths": {"gone.py": entry("not read")}}, lambda b, h: None)
check("range unreadable, own entry not read: open", f is not None)

f, _ = run("old.py:9", "fixed", {"paths": {"old.py": entry("read")}, "default": entry("not read")},
           lambda b, h: [M("new.py", "old.py", "R")])
check("renamed: the source read, the destination left to a not-read default: not read (review F2)", f is not None)
f, _ = run("old.py:9", "fixed", {"paths": {"old.py": entry("read")}, "default": entry("read")},
           lambda b, h: [M("new.py", "old.py", "R")])
check("control: the same with the default read closes", f is None)
for old in ("old.py:9", "new.py:9"):
    f, _ = run(old, "fixed", {"paths": {"new.py": entry("read")}, "default": entry("not read")},
               lambda b, h: [M("new.py", "old.py", "R")])
    check(f"renamed: the destination named read, the source unnamed under a not-read default ({old}): closes (review F7)",
          f is None)
f, _ = run("a.py:3", "fixed", {"paths": {}, "default": entry("not read")}, lambda b, h: None)
check("range unreadable: flagged range_unknown, apart from a path marked not read", f is not None and f.range_unknown)
f, _ = run("a.py:3", "fixed", {"paths": {"a.py": entry("not read")}}, lambda b, h: None)
check("…an own entry not read is no range_unknown", f is not None and not f.range_unknown)

# An ignored judgement counts as absent: earlier judgements stand.
raised = review(1, H0, H1, F1.format(path="a.py:3"))
nr = {"paths": {"a.py": entry("not read")}}
fx = review(2, H1, H2, "Judgement: F1 | fixed | x\nFinding: none")
ign = review(3, H2, "d" * 40, "Judgement: F1 | fixed | x\nFinding: none", nr)
got = arm_findings.read([raised, fx, ign], {"me"})
check("an earlier fixed stays closed when a later fixed is ignored", not got.open)
check("…and a closed finding is not named not_reviewed", got.findings[0].not_reviewed_by == "")
f, _ = run("old.py:9", "fixed", {"paths": {"old.py": entry("read"), "new.py": entry("not read")}},
           lambda b, h: [M("new.py", "old.py", "R")])
check("renamed, read under one name and not read under the other: not read", f is not None)
real = review(3, H2, "d" * 40, "Judgement: F1 | real | still\nFinding: none")
ign2 = review(4, "d" * 40, "e" * 40, "Judgement: F1 | fixed | x\nFinding: none", nr)
got = arm_findings.read([raised, fx, real, ign2], {"me"})
check("an earlier real stays open, named not_reviewed by the ignored one", got.open and got.open[0].not_reviewed_by == "4")
again = review(5, "e" * 40, "f" * 40, "Judgement: F1 | real | no\nFinding: none")
got = arm_findings.read([raised, fx, real, ign2, again], {"me"})
check("a later real judgement clears the not_reviewed name: it is open as plain unjudged", got.open and got.open[0].not_reviewed_by == "")
got = arm_findings.read([raised, fx, real], {"me"})
check("control: open by the real alone is not not_reviewed", got.open and got.open[0].not_reviewed_by == "")

# A later review that read the path closes it, and the withheld marker goes with it.
raised = review(1, H0, H1, F1.format(path="a.py:3"))
j1 = review(2, H1, H2, "Judgement: F1 | fixed | x\nFinding: none", {"paths": {"a.py": entry("not read")}})
j2 = review(3, H2, "d" * 40, "Judgement: F1 | fixed | x\nFinding: none", {"paths": {"a.py": entry("read")}})
got = arm_findings.read([raised, j1, j2], {"me"})
check("a later judgement by a review that read the path closes it", not got.open)
got = arm_findings.read([raised, j1], {"me"})
check("…and without it the finding is still not_reviewed by review 2", got.open[0].not_reviewed_by == "2")

if fails:
    print("test_arm_findings: FAILED — " + ", ".join(fails))
    sys.exit(1)
print("test_arm_findings: OK")
