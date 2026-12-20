#!/usr/bin/env python3
"""The offline set of expected hits (agent-fabric ADR-049 rule 7): tests/fixtures/memory-expected-hits.json lists queries a person
would type and the sections each must return, how far down, and the weakest band each may carry; this runs it against the
corpus committed at HEAD (the fabric's memory/ and this repository's project corpus wherever its registry entry keeps it,
through memory_index: git's committed tree, as the
server reads it). It fails when a listed section stops being found, falls down the list or loses its band, and when a topic
the corpus has nothing on starts to claim a strong match. The checker is shown to fail too: against the same corpus with a
listed section taken out, and against a band the first hit cannot reach. Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import layout  # noqa: E402
import memory_index  # noqa: E402
import roots  # noqa: E402
from instance_fixtures import OPERATOR, OperatorAbsent, live, skip_line  # noqa: E402 — tests/, the script's own directory

FIXTURE = os.path.join(HERE, "tests", "fixtures", "memory-expected-hits.json")
ORDER = {"none": 0, "weak": 1, "strong": 2}


def check_expected(index: memory_index.Index, queries: list[dict]) -> list[str]:
    """What the set asks that the index does not give: one line each, empty when the index meets it."""
    problems: list[str] = []
    for q in queries:
        hits = index.find(q["query"], q.get("role"), q.get("project"))
        if q.get("no_better_than") and hits and ORDER[hits[0].band] > ORDER[q["no_better_than"]]:
            problems.append(f"{q['query']!r}: the corpus has nothing on it, yet the first hit is {hits[0].band} "
                            f"({memory_index.section_id(hits[0].section)})")
        for want in q.get("expect", []):
            where = next((i for i, h in enumerate(hits) if memory_index.slice_ref(h.section.slice_id) == want["slice"]
                          and h.section.heading.startswith(want["heading"])), None)
            if where is None:
                problems.append(f"{q['query']!r}: {want['slice']} ({want['heading']!r}) is not among the {len(hits)} hits")
            elif where + 1 > want["within"]:
                problems.append(f"{q['query']!r}: {want['slice']} is hit {where + 1}, expected within {want['within']}")
            elif ORDER[hits[where].band] < ORDER[want["band"]]:
                problems.append(f"{q['query']!r}: {want['slice']} is {hits[where].band}, expected at least {want['band']}")
    return problems


def check_floor(index: memory_index.Index, queries: list[dict], check) -> None:
    # The floor (memory_index.STRONG_SCORE) was measured on this set: the lowest expected-strong hit is at or above it
    # (18.51 on the 1956-section corpus), and each topic with nothing on it stays under the score floor or under the
    # coverage floor ("how do I bake a sourdough bread" with no role: 16.54, held weak by coverage 0.33). Natural-language
    # questions such as "retry backoff rule" (python-dev: 13.83 / 0.86) band weak on purpose and are not in the set: no
    # coverage rule lifts them without lifting wrong hits (no role, retry query: 17.83 / 0.86, 16.00 / 1.00, 15.87 / 0.86;
    # the ugrep query: prompt-change-readback 15.30 / 0.91).
    right: list[float] = []
    wrong: list[tuple[float, float]] = []
    for q in queries:
        hits = index.find(q["query"], q.get("role"), q.get("project"))
        for want in q.get("expect", []):
            right += [h.score for h in hits if memory_index.slice_ref(h.section.slice_id) == want["slice"]
                      and h.section.heading.startswith(want["heading"]) and want["band"] == "strong"]
        if q.get("no_better_than") and hits:
            wrong.append((hits[0].score, hits[0].coverage))
    check("the lowest expected-strong hit scores at or above STRONG_SCORE, and no first hit of a topic with nothing on it "
          "clears both the score and the coverage floor: when a drain moves them, re-measure",
          bool(right) and bool(wrong) and min(right) >= memory_index.STRONG_SCORE
          and all(sc < memory_index.STRONG_SCORE or cov < memory_index.STRONG_COVERAGE for sc, cov in wrong),
          f"expected-strong min {min(right, default=0):.2f}, floor {memory_index.STRONG_SCORE}/{memory_index.STRONG_COVERAGE}, nothing-on-it {wrong}")


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + detail.replace("\n", "\n      "))
        fails += not good

    with open(FIXTURE, encoding="utf-8") as fh:
        queries = json.load(fh)["queries"]
    # The fabric's corpus where the server finds it (roots.memory_dir): the operator's tree the runner named, else the
    # login's clone (move-plan step D), never HERE/memory.
    fabric_memory = roots.memory_dir(root=OPERATOR)
    index = memory_index.build(fabric_memory, HERE)
    # The fabric's corpus is the operator's data, and the set and the floor were measured on it and the working copy's
    # together: absent, they fail naming it, or, where the run has no operator by design, are said not judged. Judged
    # on the working copy's slices alone they would be another measurement (each score moves with the corpus).
    try:
        live(fabric_memory)
        whole = True
    except OperatorAbsent as exc:
        print(skip_line("the set and the floor (the fabric's corpus with the working copy's)", exc))
        whole = False
    except AssertionError as exc:
        check("the fabric's corpus is in this tree", False, str(exc))
        whole = True
    # This repository's own project corpus, where the registry keeps it (agent-fabric ADR-075): in the tree, or in the
    # operator, whose absence then leaves the tree only its pointer and the run nothing of either corpus to judge.
    try:
        layout.project_memory_root(layout.FABRIC_PROJECT_ID, HERE)
    except LookupError as exc:
        if whole:
            check("this repository's own corpus has a place", False, str(exc))
        else:
            print(f"  SKIP the working copy's corpus and the checker's own cases: it is not in this tree ({exc})")
            print("test_memory_expected_hits:", "OK" if not fails else f"{fails} FAILED")
            return 1 if fails else 0
    if not whole:
        check("the working copy's corpus at HEAD is readable", index.unread == [] and len(index.sections) > 0,
              f"{index.unread} {len(index.sections)} sections")
    else:
        check("the corpus at HEAD is readable (both roots served)", index.unread == [] and len(index.sections) > 100,
              f"{index.unread} {len(index.sections)} sections")
        print("the set, against the corpus committed at HEAD")
        problems = check_expected(index, queries)
        check(f"all {sum(len(q.get('expect', [])) for q in queries)} expected sections and {sum('no_better_than' in q for q in queries)} "
              f"claims of nothing hold", not problems, "\n".join(problems))
        check_floor(index, queries, check)

    print("the checker can fail")
    wanted = queries[0]["expect"][0]
    without = copy.copy(index)
    without.sections = [s for s in index.sections if memory_index.slice_ref(s.slice_id) != wanted["slice"]]
    without._bm25 = None
    gone = check_expected(without, queries[:1])
    check("a listed section that stops being found is reported", len(gone) == 1 and "is not among" in gone[0], str(gone))
    low = copy.deepcopy(queries[0])
    low["expect"][0]["within"] = 0
    check("one that falls below its place is reported", "expected within 0" in "".join(check_expected(index, [low])))
    # A hit that is present but not strong, expected as strong: the band branch itself, not the not-found one.
    hits = index.find(queries[0]["query"])
    weak = next((h for h in hits if h.band != "strong"), None)
    ask = {"query": queries[0]["query"], "expect": [{"slice": memory_index.slice_ref(weak.section.slice_id), "heading": weak.section.heading,
                                                     "within": len(hits), "band": "strong"}]} if weak else None
    weak_hit = check_expected(index, [ask]) if ask else []
    check("a section that loses its band is reported", len(weak_hit) == 1 and "expected at least strong" in weak_hit[0], str(weak_hit))
    claim = {"query": queries[0]["query"], "no_better_than": "weak", "expect": []}
    check("a topic with nothing on it that claims a strong match is reported", len(check_expected(index, [claim])) == 1)

    print("test_memory_expected_hits:", "OK" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
