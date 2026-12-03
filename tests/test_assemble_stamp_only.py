#!/usr/bin/env python3
"""j1258: the assembler writes no file whose only change is its stamp (a slice's and INDEX's `distilled_at`, crossref.json's
`generated_at`), and the drain report lists none. Fixtures are test_assemble.py's own, imported.

Stdlib only; runnable as `python3 test_assemble_stamp_only.py`.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_assemble as ta  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "fabric"))
from instance_fixtures import own_instance_tree  # noqa: E402
own_instance_tree()

A = {"class": "workflow", "topic": "a", "title": "Alpha way", "body": "Do the alpha thing.", "evidence": ["h1"]}
B = {"class": "domain", "topic": "b", "title": "Beta fact", "body": "The beta fact.", "evidence": ["h1"]}


def corpus(out: str) -> dict[str, bytes]:
    found: dict[str, bytes] = {}
    for dirpath, _d, names in os.walk(out):
        for n in names:
            if n != "last-drain-report.json":
                p = os.path.join(dirpath, n)
                with open(p, "rb") as fh:
                    found[p] = fh.read()
    return found


def drain(tmp: str, items: list[dict]) -> tuple[str, str, str]:
    d, c, out = ta.build(tmp, {"alpha": ta.claims("alpha", items)})
    ta.with_agents(d, {"h1": "dev-01"})
    return d, c, out


def rep(out: str) -> dict:
    return json.loads(ta.read(ta.report_path(out)))


def test_a_rerun_with_a_later_stamp_and_no_new_claim_changes_nothing_and_lists_nothing(tmp: str) -> None:
    d, c, out = drain(tmp, [A, B])
    p = ta.run_assemble(d, c, out, "--stamp", "2026-01-01")
    assert p.returncode == 0, p.stderr
    first = corpus(out)
    assert rep(out)["files"], "positive control: the first run lists what it wrote"
    assert any(b"distilled_at: \"2026-01-01\"" in v for v in first.values()), "positive control: the stamp is in the files"
    p = ta.run_assemble(d, c, out, "--stamp", "2026-02-02")
    assert p.returncode == 0, p.stderr
    assert corpus(out) == first, "byte-identical: " + str([k for k in first if corpus(out).get(k) != first[k]])
    r = rep(out)
    assert r["files"] == [] and r["files_written"] == 0, r["files"]


def test_one_changed_slice_is_listed_with_its_index_and_stamped_anew_the_others_are_not(tmp: str) -> None:
    d, c, out = drain(tmp, [A, B])
    assert ta.run_assemble(d, c, out, "--stamp", "2026-01-01").returncode == 0
    first = corpus(out)
    A2 = {**A, "title": "Alpha way, renamed", "body": "Do the alpha thing differently.", "merge_target": "Alpha way"}
    with open(os.path.join(c, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(ta.claims("alpha", [A2, B]), fh)
    p = ta.run_assemble(d, c, out, "--stamp", "2026-02-02")
    assert p.returncode == 0, p.stderr
    now = corpus(out)
    changed = sorted(k for k in now if now[k] != first.get(k))
    r = rep(out)
    assert r["files_written"] == len(r["files"]) and r["files_written"] >= 1, r
    names = [os.path.basename(k) for k in changed]
    assert "workflow.md" in names and "INDEX.md" in names, names
    for k in changed:
        if k.endswith((".md",)):
            assert b"distilled_at: \"2026-02-02\"" in now[k], k
    assert all(os.path.basename(k) not in ("domain.md", "crossref.json") or now[k] == first[k] for k in now), changed
    assert not any(f.endswith("domain.md") for f in r["files"]), r["files"]
    assert any(f.endswith("workflow.md") for f in r["files"]) and any(f.endswith("INDEX.md") for f in r["files"]), r["files"]
    assert len(r["files"]) == len([k for k in changed if not k.endswith("crossref.json")]), (r["files"], changed)


def main() -> int:
    cases = [test_a_rerun_with_a_later_stamp_and_no_new_claim_changes_nothing_and_lists_nothing,
             test_one_changed_slice_is_listed_with_its_index_and_stamped_anew_the_others_are_not]
    failures = 0
    for case in cases:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                case(tmp)
                print(f"  ok   {case.__name__}")
            except AssertionError as exc:
                failures += 1
                print(f"  FAIL {case.__name__}: {exc}")
    print(f"\n{len(cases) - failures}/{len(cases)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
