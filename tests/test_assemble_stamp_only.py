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
            # The writers file is a drain record beside the report (it changes with every claim's writer), never a listed slice.
            if n not in ("last-drain-report.json", "drain-writers.json"):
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


def stamp_of(path: str) -> str:
    return next(ln for ln in ta.read(path).splitlines() if ln.startswith("distilled_at:"))


def test_a_part_one_restored_from_a_lower_part_is_listed_and_stamped(tmp: str) -> None:
    def claim(title: str) -> dict:
        return {"class": "domain", "topic": "grow", "title": title, "body": "w " * 850, "evidence": ["h1"]}
    d, c, out = ta.build(tmp, {"alpha": ta.claims("alpha", [claim("Big"), claim("Z")])})
    ta.with_agents(d, {"h1": "dev-01"})
    assert ta.run_assemble(d, c, out, "--budget", "500", "--stamp", "2026-01-01").returncode == 0
    directory = ta.dom(out, "alpha", "domain")
    assert sorted(os.listdir(directory)) == ["grow-2.md", "grow.md"], "positive control: the topic is split"
    os.remove(os.path.join(directory, "grow.md"))
    ta.set_claims(c, "alpha", [claim("Z")])
    p = ta.run_assemble(d, c, out, "--budget", "500", "--stamp", "2026-02-02")
    assert p.returncode == 0, p.stderr
    r = rep(out)
    assert any("part one restored" in m for m in r["migrated"]), r["migrated"]
    assert stamp_of(os.path.join(directory, "grow.md")) == 'distilled_at: "2026-02-02"'
    assert any(f.endswith("/grow.md") for f in r["files"]), r["files"]


def test_a_path_this_run_changed_for_real_is_written_even_when_the_rest_differs_by_the_stamp_alone(tmp: str) -> None:
    """The pairing of run.written and run.unchanged, called as the writer calls it: a retire rewrote the file this run
    (written, not unchanged), then a write whose text differs from it by the stamp only."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "fabric"))
    from assembler.core import write_unless_stamp_only
    class R:
        written: list[str] = []
        unchanged: set[str] = set()
    path = os.path.join(tmp, "s.md")
    old, new = '---\nrole: a\ndistilled_at: "2026-01-01"\n---\n\n## Z\n', '---\nrole: a\ndistilled_at: "2026-02-02"\n---\n\n## Z\n'
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(old)
    assert write_unless_stamp_only(R, path, new) is False and path in R.unchanged, "positive control: untouched, so skipped"
    assert ta.read(path) == old
    R.unchanged.discard(path)
    R.written.append(path)
    assert write_unless_stamp_only(R, path, new) is True and ta.read(path) == new, "changed earlier in the run: stamped anew"


def test_a_stamp_only_rerun_lists_no_rehomed_file_and_a_body_line_quoting_a_stamp_is_content(tmp: str) -> None:
    import test_assemble_drain_defects as dd
    coord = dd.COORD
    d, c, out = ta.build(tmp, {"alpha": ta.claims("alpha", [A]), coord: ta.claims(coord, [{**dd.WF, "topic": "moved"}])})
    ta.with_agents(d, {"h1": "dev-01"})
    dd.bind(out, "alpha")
    assert ta.run_assemble(d, c, out, "--stamp", "2026-01-01").returncode == 0
    assert rep(out)["rehomed_files"], "positive control: the first run names the re-homed files"
    assert ta.run_assemble(d, c, out, "--stamp", "2026-02-02").returncode == 0
    assert rep(out)["rehomed_files"] == [], rep(out)["rehomed_files"]
    # A body line that reads like the stamp line is a change like any other.
    q = {**A, "body": "Quoted:\n\ndistilled_at: x"}
    ta.set_claims(c, "alpha", [q, B])
    assert ta.run_assemble(d, c, out, "--stamp", "2026-03-03").returncode == 0
    assert "distilled_at: x" in ta.read(ta.proj(out, "alpha", "workflow.md"))
    ta.set_claims(c, "alpha", [{**q, "body": "Quoted:\n\ndistilled_at: y", "merge_target": "Alpha way"}, B])
    assert ta.run_assemble(d, c, out, "--stamp", "2026-04-04").returncode == 0
    assert "distilled_at: y" in ta.read(ta.proj(out, "alpha", "workflow.md"))


def test_a_replay_keeps_the_cue_on_disk_so_it_stays_unwritten_and_unlisted(tmp: str) -> None:
    """j216: two bundles hold one memory under their own titles; the description on disk is the other bundle's. A replay of
    claims the slice already holds (same sections, evidence already recorded) must not move it back."""
    d, c, out = drain(tmp, [A, B])
    assert ta.run_assemble(d, c, out, "--stamp", "2026-01-01").returncode == 0
    path = ta.dom(out, "alpha", "domain.md") if os.path.exists(ta.dom(out, "alpha", "domain.md")) else ta.dom(out, "alpha", "domain", "b.md")
    text = ta.read(path)
    other = text.replace(next(ln for ln in text.splitlines() if ln.startswith("description:")), 'description: "The other bundle\'s title"')
    assert other != text, "positive control: the cue differs from the one a replay would write"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(other)
    assert ta.run_assemble(d, c, out, "--stamp", "2026-02-02").returncode == 0
    assert ta.read(path) == other, "the slice is untouched: description and stamp as the other bundle left them"
    assert not any(f.endswith(os.path.basename(path)) for f in rep(out)["files"]), rep(out)["files"]
    # The cue reaches the INDEX through write_slice's return value, so it is the kept one.
    assert "The other bundle's title" in ta.read(ta.proj(out, "alpha", "INDEX.md")), "INDEX lists the kept cue"
    # A claim that adds a section is still a change: written, listed, stamped, and the cue follows the new claims.
    ta.set_claims(c, "alpha", [A, {**B, "title": "Beta two", "body": "More."}])
    assert ta.run_assemble(d, c, out, "--stamp", "2026-03-03").returncode == 0
    assert 'distilled_at: "2026-03-03"' in ta.read(path) and "Beta two" in ta.read(path)
    assert "The other bundle's title" not in ta.read(path), "a real change moves the cue"


def test_a_replay_does_not_keep_a_cue_with_a_line_break_and_lists_the_description_it_wrote(tmp: str) -> None:
    d, c, out = drain(tmp, [A, B])
    assert ta.run_assemble(d, c, out, "--stamp", "2026-01-01").returncode == 0
    path = ta.dom(out, "alpha", "domain.md") if os.path.exists(ta.dom(out, "alpha", "domain.md")) else ta.dom(out, "alpha", "domain", "b.md")
    text = ta.read(path)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.replace(next(ln for ln in text.splitlines() if ln.startswith("description:")), 'description: "Beta\\nfact"'))
    assert ta.run_assemble(d, c, out, "--stamp", "2026-02-02").returncode == 0
    assert "\\n" not in ta.read(path), "the broken cue is repaired"
    index = ta.read(ta.proj(out, "alpha", "INDEX.md"))
    assert all(not ln.startswith("fact") for ln in index.splitlines()), "the INDEX entry is one line"


def test_a_replay_lists_the_description_with_its_redactions_as_the_slice_carries_it(tmp: str) -> None:
    d, c, out = drain(tmp, [A, B])
    assert ta.run_assemble(d, c, out, "--stamp", "2026-01-01").returncode == 0
    path = ta.proj(out, "alpha", "workflow.md")
    text = ta.read(path)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.replace(next(ln for ln in text.splitlines() if ln.startswith("description:")), 'description: "Springfield way"'))
    assert ta.run_assemble(d, c, out, "--stamp", "2026-02-02").returncode == 0
    assert "Springfield" not in ta.read(path) and "[redacted] way" in ta.read(path), "positive control: hygiene redacted the slice"
    assert "Springfield" not in ta.read(ta.proj(out, "alpha", "INDEX.md")), "the INDEX lists what the slice carries"


def main() -> int:
    cases = [test_a_rerun_with_a_later_stamp_and_no_new_claim_changes_nothing_and_lists_nothing,
             test_one_changed_slice_is_listed_with_its_index_and_stamped_anew_the_others_are_not,
             test_a_part_one_restored_from_a_lower_part_is_listed_and_stamped,
             test_a_path_this_run_changed_for_real_is_written_even_when_the_rest_differs_by_the_stamp_alone,
             test_a_stamp_only_rerun_lists_no_rehomed_file_and_a_body_line_quoting_a_stamp_is_content,
             test_a_replay_keeps_the_cue_on_disk_so_it_stays_unwritten_and_unlisted,
             test_a_replay_does_not_keep_a_cue_with_a_line_break_and_lists_the_description_it_wrote,
             test_a_replay_lists_the_description_with_its_redactions_as_the_slice_carries_it]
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
