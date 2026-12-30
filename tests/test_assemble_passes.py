#!/usr/bin/env python3
"""A second pass over one drain's bundles leaves the tree byte-identical (j82; the 2026-10-31 drain changed 12 files and
raised SUPERSEDING? on four bundles on its second pass). The same claims in, the same tree out: a claim already applied is a
no-op, and the text a correction took out is not written back by the bundle that still carries it.

Each case runs a drain's bundles in order twice over one tree and compares the tree (every file but the drain report, which
says what each run did). The fixtures are test_assemble.py's own, imported.

Stdlib only; runnable as `python3 test_assemble_passes.py`.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_assemble as ta  # noqa: E402
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()

AGENTS = {"h1": "dev-01", "h2": "dev-02", "h3": "dev-02", "h4": "dev-01", "h5": "dev-02", "h6": "dev-01"}


def claim(topic: str, title: str, body: str, evidence: str, target: str | None = None, klass: str = "solution", **extra) -> dict:
    return {"class": klass, "topic": topic, "title": title, "body": body, "evidence": [evidence],
            **({"merge_target": target} if target else {}), **extra}


ORIGINAL = claim("t", "Status v1 of the thing", "Original text of the finding.", "h1")
CORRECTION_A = claim("fix-a", "Status v2 of the thing", "Text A, a longer correction.", "h2", "Status v1 of the thing")
CORRECTION_B = claim("fix-b", "Status v3 of the thing", "Text B, the second correction.", "h3", "Status v2 of the thing")
FLAT_CLASS = claim("lone", "A lone topic", "The only topic of its class, so a flat class file.", "h5", klass="domain")


def two_passes(tmp: str, bundles: list[list[dict]]) -> tuple[str, dict[str, str], dict[str, str], list[int]]:
    """Run the bundles in order, then again; the tree after each pass and the second pass's exit codes."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)

    def one_pass() -> list[int]:
        codes = []
        for bundle in bundles:
            ta.set_claims(claims_dir, "alpha", bundle)
            proc = ta.run_assemble(drain, claims_dir, out)
            codes.append(proc.returncode)
            assert proc.returncode == 0, proc.stderr
        return codes

    one_pass()
    first = ta.tree(out)
    codes = one_pass()
    return out, first, ta.tree(out), codes


def assert_converged(first: dict[str, str], second: dict[str, str]) -> None:
    changed = sorted(k for k in set(first) | set(second) if first.get(k) != second.get(k))
    assert not changed, f"the second pass changed {changed}"


def held(tree: dict[str, str]) -> str:
    return "".join(v for k, v in sorted(tree.items()) if "/solution" in k and k.endswith(".md") and "INDEX" not in k)


def test_a_second_pass_over_two_bundles_with_a_chained_correction_and_a_flat_class_file_changes_nothing(tmp: str) -> None:
    """The memory in one bundle, its correction and the correction of that correction in the next, and a class of one topic
    (a flat file) beside them. The control is the first pass: the corrections applied, the replaced texts gone."""
    out, first, second, _codes = two_passes(tmp, [[ORIGINAL, FLAT_CLASS], [CORRECTION_A, CORRECTION_B]])
    text = held(first)
    assert "Text B, the second correction." in text and "Original text" not in text and "Text A," not in text, text
    assert os.path.isfile(ta.dom(out, "alpha", "domain.md")) or os.path.isfile(ta.proj(out, "alpha", "domain.md")), "precondition: the class of one topic is a flat file"
    assert_converged(first, second)


def test_a_chain_in_one_bundle_is_applied_in_one_pass(tmp: str) -> None:
    """B names the heading A gives its section, which the corpus holds only once A is applied: B was written as a topic of its
    own and the next pass replaced A in the other slice, leaving B's text twice. The same bundle carries the memory and both
    corrections in the third case: each correction follows the claim it corrects."""
    for bundles in ([[ORIGINAL], [CORRECTION_A, CORRECTION_B]], [[ORIGINAL, CORRECTION_A, CORRECTION_B]]):
        with tempfile.TemporaryDirectory() as sub:
            _out, first, second, _codes = two_passes(sub, bundles)
            text = held(first)
            assert text.count("Text B, the second correction.") == 1 and "Original text" not in text and "Text A," not in text, text
            assert_converged(first, second)


def test_the_bundle_of_a_chain_run_alone_again_leaves_the_corrected_text_once(tmp: str) -> None:
    """The single-bundle re-run of a chained merge_target re-appended A."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    for bundle in ([ORIGINAL], [CORRECTION_A], [CORRECTION_B], [CORRECTION_A, CORRECTION_B], [ORIGINAL]):
        ta.set_claims(claims_dir, "alpha", bundle)
        proc = ta.run_assemble(drain, claims_dir, out)
        assert proc.returncode == 0, proc.stderr
    text = held(ta.tree(out))
    assert text.count("## ") == 1 and "Text B, the second correction." in text, text


def test_an_older_text_of_the_same_agent_is_no_collision_on_the_second_pass(tmp: str) -> None:
    """Pass 1's newer text stands in the corpus (the same-agent rule replaced the older one); the older bundle, read again, is
    the text that was replaced, not a claim against the newer one."""
    older = claim("x", "X heading here", "First text of x, in words.", "h1", observed_at="2026-09-01")
    newer = claim("x", "X heading here", "Newer text of x, in words.", "h4", observed_at="2026-09-20")
    _out, first, second, _codes = two_passes(tmp, [[older], [newer]])
    assert "Newer text of x" in held(first) and "First text of x" not in held(first), held(first)
    assert_converged(first, second)


def test_a_revert_is_not_dropped_and_its_original_then_stands(tmp: str) -> None:
    """The control of the drop: a correction whose merge_target stands is a real replacement even when its text was replaced
    once; and after the revert the original text is the corpus's own, so its bundle is a no-op."""
    revert = claim("revert", "Status v1 of the thing", "Original text of the finding.", "h6", "Status v2 of the thing")
    out, first, second, _codes = two_passes(tmp, [[ORIGINAL], [CORRECTION_A], [revert]])
    text = held(first)
    assert "Original text of the finding." in text and "Text A," not in text, text
    assert_converged(first, second)
    # The original is the corpus's own text again, so its bundle is no replay.
    notes = json.loads(ta.read(ta.report_path(out)))["superseded_harvests"]
    assert not any("memory 't'" in n for n in notes), notes


def test_a_replayed_text_is_named_in_the_report_and_not_written(tmp: str) -> None:
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    for bundle in ([ORIGINAL], [CORRECTION_A]):
        ta.set_claims(claims_dir, "alpha", bundle)
        assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    ta.set_claims(claims_dir, "alpha", [ORIGINAL])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    listed = json.loads(ta.read(ta.report_path(out)))["superseded_harvests"]
    assert any("memory 't'" in line and "not written" in line for line in listed), listed
    assert "Original text" not in held(ta.tree(out))


def test_a_correction_recorded_before_replaced_sections_existed_drops_the_replayed_original(tmp: str) -> None:
    """The herdr drain of 2026-11-01: the correction was applied by a drain of 2026-10-18, whose report has applied_corrections
    and no replaced_sections, and another agent of the role carried the original memory again. Not a collision: the original."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    for bundle in ([ORIGINAL], [CORRECTION_A]):
        ta.set_claims(claims_dir, "alpha", bundle)
        assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    before = ta.tree(out)
    report = json.loads(ta.read(ta.report_path(out)))
    assert report["applied_corrections"] and report["replaced_sections"], "precondition: this run's report records both"
    del report["replaced_sections"]
    with open(ta.report_path(out), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    other_agent = claim("t-other", "Status v1 of the thing", "Original text of the finding.", "h6", observed_at="2026-09-01")
    ta.set_claims(claims_dir, "alpha", [other_agent])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert held(ta.tree(out)) == held(before) and "Original text" not in held(ta.tree(out)), held(ta.tree(out))


def test_a_correction_replayed_after_its_revert_is_written_and_named(tmp: str) -> None:
    """After a revert the corpus holds the original again, so the bundle of the first correction reads as that correction's first
    run: nothing says it is a replay. It is written, and the report names it, so the run is not silent (a review of #445, F3)."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    revert = claim("revert", "Status v1 of the thing", "Original text of the finding.", "h6", "Status v2 of the thing")
    for bundle in ([ORIGINAL], [CORRECTION_A], [revert]):
        ta.set_claims(claims_dir, "alpha", bundle)
        assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    ta.set_claims(claims_dir, "alpha", [CORRECTION_A])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    named = json.loads(ta.read(ta.report_path(out)))["reharvested_replaced"]
    assert any("memory 'fix-a'" in n and "re-applies" in n for n in named), named
    assert "REHARVESTED UNDER A REPLACED HEADING" in proc.stderr, proc.stderr


def test_a_reharvest_entry_says_written_only_for_a_slice_the_run_wrote(tmp: str) -> None:
    """The report ended every entry with "written", also where the slice already held the text (R4 on a gzapp drain). A
    revert's replay writes; a replay whose text already stands under its heading writes nothing, and the entry says so."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    revert = claim("revert", "Status v1 of the thing", "Original text of the finding.", "h6", "Status v2 of the thing")
    for bundle in ([ORIGINAL], [CORRECTION_A], [revert]):
        ta.set_claims(claims_dir, "alpha", [*bundle])
        assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    ta.set_claims(claims_dir, "alpha", [CORRECTION_A])
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    wrote = [n for n in json.loads(ta.read(ta.report_path(out)))["reharvested_replaced"] if "memory 'fix-a'" in n]
    assert wrote and all("; written (a revert" in n for n in wrote), wrote

    # The revert's replay with the correction's section put back by hand: the writer still overwrites the replaced section
    # with the correction's text, so the entry says written (a review of #808, F1).
    drain, claims_dir, out = ta.build(os.path.join(tmp, "second"), {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    for bundle in ([ORIGINAL], [CORRECTION_A], [revert]):
        ta.set_claims(claims_dir, "alpha", bundle)
        assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    tree = ta.tree(out)
    path = next(k for k in tree if "/solution" in k and k.endswith(".md") and "Status v1" in tree[k])
    with open(os.path.join(out, path), "a", encoding="utf-8") as fh:
        fh.write("\n## Status v2 of the thing\n\nText A, a longer correction.\n")
    ta.set_claims(claims_dir, "alpha", [CORRECTION_A])
    proc = ta.run_assemble(drain, claims_dir, out)
    notes = [line for line in proc.stderr.splitlines() if "memory 'fix-a'" in line and "re-applies" in line]
    assert notes and all("; written (a revert" in n and "not written" not in n for n in notes), proc.stderr


def test_outcome_says_not_written_only_where_the_write_changes_nothing(_tmp: str) -> None:
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "fabric"))
    from assembler import shapes
    c = claim("t", "H", "Body of the claim.", "h1")
    key = shapes.section_key(shapes.claim_block(c).split("\n", 1)[1].strip())
    stands = {"H": shapes.claim_block(c).split("\n", 1)[1].strip()}
    assert shapes._outcome(stands, c, "H", key).startswith("not written"), "text stands under its heading"
    assert shapes._outcome({}, c, "H", key) == "written", "control: the heading is absent"
    assert shapes._outcome({"H": "Other text."}, c, "H", key) == "written", "control: other text stands there"
    own = {**c, "merge_target": "H"}
    assert shapes._outcome(stands, own, "H", key).startswith("not written"), "a target equal to the heading replaces nothing else"
    other = {**c, "merge_target": "Old"}
    assert shapes._outcome({**stands, "Old": "Old text."}, other, "H", key) == "written", "it overwrites the standing target"


def test_other_text_under_a_replaced_heading_is_named_with_both_keys(tmp: str) -> None:
    """The control of the drop: reworded text is no replay, so it is written (verify_replacements judges it) and the note says
    which keys differ, so a person can tell a reworded memory from a defect in the drop."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    for bundle in ([ORIGINAL], [CORRECTION_A]):
        ta.set_claims(claims_dir, "alpha", bundle)
        assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    ta.set_claims(claims_dir, "alpha", [claim("t", "Status v1 of the thing", "Reworded original text of the finding.", "h6")])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "REPLACED SECTION STANDS" in proc.stderr, proc.stderr
    assert "carries other text than the section 'Status v1 of the thing' a correction replaced" in proc.stderr, proc.stderr
    assert any("carries other text" in n and n.endswith("; written") for n in proc.stderr.splitlines()), proc.stderr
    # The same claim again: the slice holds its text now, the run writes nothing, and the entry says so (a review of #808, F3).
    before = ta.tree(out)
    again = ta.run_assemble(drain, claims_dir, out)
    assert again.returncode == 1 and ta.tree(out) == before, again.stderr
    assert any("carries other text" in n and n.endswith("; not written (the slice already holds this text)")
               for n in again.stderr.splitlines()), again.stderr


def test_a_decision_stated_again_by_a_rerun_keeps_its_place_in_the_report(tmp: str) -> None:
    """The second pass of the 2026-10-31 gzapp drain moved one collision decision to the end of the list: the same entry, the
    report's bytes different. The later run's value stands; the first run's place does."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "fabric"))
    from assembler.slices import merge_reports
    def decision(key: str, text: str) -> dict:
        return {"key": key, "decision": text}
    def run_report(*decisions: dict) -> dict:
        return {"stamp": "s", "files": [], "roles": [], "shared_topics": [], "retitles": [], "telemetry_sources": {},
                "collision_decisions": list(decisions)}
    first = merge_reports(run_report(decision("a", "keep-both")), run_report(decision("a", "keep-both")))
    both = merge_reports(first, run_report(decision("b", "drop")))
    again = merge_reports(both, run_report(decision("a", "keep-both, restated")))
    assert [d["key"] for d in again["collision_decisions"]] == ["a", "b"], again["collision_decisions"]
    assert again["collision_decisions"][0]["decision"] == "keep-both, restated", "the later run's value stands"


def test_a_replayed_original_whose_links_the_run_points_is_still_a_replay(tmp: str) -> None:
    """A correction memory merged into another topic's slice is linked by its new stem, in every claim of the run. The original
    that a correction replaced was recorded with the links it had when it was written, so its replay arrives with other links
    than the recorded text (herdr, 2026-11-01): the key of the body as the memory wrote it decides."""
    original = claim("t", "Status v1 of the thing", "Original text of the finding. See [[fix-x]].", "h1")
    other = claim("t2", "Other section here", "Text of another topic.", "h4")
    fix_x = claim("fix-x", "Other section, corrected", "Corrected text of the other topic, in full.", "h6", "Other section here")
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    # The correction first, alone: the text it replaces is recorded with its links as written. The memory it links is merged
    # into another slice only afterwards.
    for bundle in ([original, other], [CORRECTION_A], [fix_x]):
        ta.set_claims(claims_dir, "alpha", bundle)
        assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    before = ta.tree(out)
    ta.set_claims(claims_dir, "alpha", [original, fix_x])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "Original text" not in held(ta.tree(out)), held(ta.tree(out))
    assert held(ta.tree(out)) == held(before)


def test_an_earlier_drains_correction_is_not_judged_as_this_drains(tmp: str) -> None:
    """The report carries every earlier drain's applied corrections forward and restamps itself, so the second run of a new
    stamp read the old drain's corrections as its own and refused over a replaced heading that a later drain's claim holds
    (the 2026-10-31 drain, j84). The entry's own stamp decides. The control: a correction of this stamp that is undone is still
    refused."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)

    def run(bundle: list[dict], stamp: str):
        ta.set_claims(claims_dir, "alpha", bundle)
        return ta.run_assemble(drain, claims_dir, out, "--stamp", stamp)

    for bundle in ([ORIGINAL], [CORRECTION_A]):
        assert run(bundle, "2026-10-12").returncode == 0
    # A later drain writes a section under the heading the old correction replaced: its own, new text.
    unrelated = claim("t2", "Other section here", "Text of another topic.", "h4")
    first = run([unrelated], "2026-10-31")
    assert first.returncode == 0, first.stderr
    assert "Text A," in held(ta.tree(out)), "precondition: the old correction is applied"
    # Writing the reused heading by hand stands in for the later drain's claim having been merged in an earlier run.
    with open(ta.proj(out, "alpha", "solution.md"), "a", encoding="utf-8") as fh:
        fh.write("\n## Status v1 of the thing\n\nA different finding that reuses the heading.\n")
    proc = run([unrelated], "2026-10-31")
    assert proc.returncode == 0, proc.stderr
    # Control: the same stamp's correction, undone by reworded text, is refused.
    other = claim("o", "Subject v1 here", "Original subject text.", "h1")
    fix = claim("fix-o", "Subject v2 here", "Corrected subject text, longer.", "h2", "Subject v1 here")
    assert run([other], "2026-10-31").returncode == 0 and run([fix], "2026-10-31").returncode == 0
    proc = run([claim("o", "Subject v1 here", "Reworded subject text.", "h6")], "2026-10-31")
    assert proc.returncode == 1 and "REPLACED SECTION STANDS" in proc.stderr, proc.stderr


def test_a_correction_that_fell_in_another_budget_part_than_its_memory_is_not_written_again_by_a_second_pass(tmp: str) -> None:
    """A memory and its correction in one drain, apart in the topic's budget parts: the correction replaces the memory's section
    in the part that holds it. The second pass has no section left to replace, so the correction was grouped afresh
    (the memory is a replay and drops out, the groups shift) into the part that did not hold its copy and written there too:
    its text stood twice, in two parts of one topic."""
    third = ta.claims("alpha", [])
    big = "y " * 900
    claims = [
        {"class": "domain", "topic": "grow", "title": "Third", "body": "Small.", "evidence": ["h1"],
         "knowledge_scope": "domain-only"},
        {"class": "domain", "topic": "grow", "title": "Second", "body": big, "evidence": ["h1"],
         "knowledge_scope": "domain-only"},
        {"class": "domain", "topic": "grow", "title": "Second, corrected", "body": "z " * 900, "evidence": ["h3"],
         "merge_target": "Second"}]
    drain, claims_dir, out = ta.build(tmp, {"alpha": third})
    ta.with_agents(drain, AGENTS)
    ta.set_claims(claims_dir, "alpha", claims)
    assert ta.run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    first = ta.tree(out)
    parts = {k: v for k, v in first.items() if "/domain/grow" in k}
    assert len(parts) == 2 and "".join(parts.values()).count("## Second, corrected") == 1, sorted(parts)   # precondition: apart
    assert ta.run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    second = ta.tree(out)
    text = "".join(v for k, v in sorted(second.items()) if "/domain/grow" in k)
    assert text.count("## Second, corrected") == 1, f"the correction stands {text.count('## Second, corrected')} times"
    assert_converged(first, second)


GIT_ENV = {"PATH": os.environ["PATH"], "HOME": "/nonexistent", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}


def git(wc: str, *argv: str) -> None:
    subprocess.run(["git", "-C", wc, *argv], env=GIT_ENV, check=True, capture_output=True, timeout=60)


def slice_files(wc: str) -> list[str]:
    return sorted(os.path.join(d, f) for d, _s, fs in os.walk(os.path.join(wc, ".agent-fabric", "memory")) for f in fs
                  if "/solution" in os.path.join(d, f) and f.endswith(".md") and "INDEX" not in f)


def curated_tree(tmp: str, curate) -> tuple[str, str, str, str, str]:
    """A drain that wrote the claim, committed in the project's repository, then `curate(path)` edited its slice by hand and
    committed it. (drain, claims_dir, out, slice path, the text the slice holds after the curation)"""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    ta.set_claims(claims_dir, "alpha", [ORIGINAL])
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    wc = ta.working_copy(out)
    git(wc, "init", "-q")
    git(wc, "add", "-A")
    git(wc, "commit", "-q", "--no-verify", "-m", "drain")
    (path,) = slice_files(wc)
    curate(path)
    git(wc, "add", "-A")
    git(wc, "commit", "-q", "--no-verify", "-m", "review answer")
    return drain, claims_dir, out, path, ta.read(path) if os.path.exists(path) else ""


def test_an_unchanged_harvest_does_not_undo_a_section_edited_by_a_later_commit(tmp: str) -> None:
    def edit(path: str) -> None:
        text = ta.read(path).replace("Original text of the finding.", "Original text, closed by hand.")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    drain, claims_dir, out, path, curated = curated_tree(tmp, edit)
    assert "closed by hand" in curated
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert ta.read(path) == curated, "the curated slice was rewritten"
    listed = json.loads(ta.read(ta.report_path(out)))["superseded_harvests"]
    assert any("memory 't'" in n and "not written" in n for n in listed), listed


def test_a_section_a_later_commit_removed_is_not_written_back_by_an_unchanged_harvest(tmp: str) -> None:
    def remove(path: str) -> None:
        os.remove(path)
    drain, claims_dir, out, path, _curated = curated_tree(tmp, remove)
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert not slice_files(ta.working_copy(out)), "the removed slice came back"
    listed = json.loads(ta.read(ta.report_path(out)))["superseded_harvests"]
    assert any("memory 't'" in n and "section is gone" in n for n in listed), listed


def test_a_changed_memory_is_written_over_a_curated_section(tmp: str) -> None:
    """The control: the claim matches no committed version, so it is the author's newer text."""
    def edit(path: str) -> None:
        text = ta.read(path).replace("Original text of the finding.", "Original text, closed by hand.")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    drain, claims_dir, out, path, _curated = curated_tree(tmp, edit)
    ta.set_claims(claims_dir, "alpha", [claim("t", "Status v1 of the thing", "The author rewrote the finding.", "h4")])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    text = ta.read(path)
    assert "The author rewrote the finding." in text and "closed by hand" not in text, text
    listed = json.loads(ta.read(ta.report_path(out)))["superseded_harvests"]
    assert not any("memory 't'" in n for n in listed), listed


def test_an_unchanged_harvest_over_an_uncurated_tree_is_a_no_op_and_unnamed(tmp: str) -> None:
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    ta.set_claims(claims_dir, "alpha", [ORIGINAL])
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    wc = ta.working_copy(out)
    git(wc, "init", "-q")
    git(wc, "add", "-A")
    git(wc, "commit", "-q", "--no-verify", "-m", "drain")
    (path,) = slice_files(wc)
    before = ta.read(path)
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    assert ta.read(path) == before
    listed = json.loads(ta.read(ta.report_path(out)))["superseded_harvests"]
    assert not listed, listed


def sandbox_repo(tmp: str) -> str:
    repo = os.path.join(tmp, "repo")
    os.makedirs(repo)
    git(repo, "init", "-q")
    return repo


def commit_file(repo: str, rel: str, text: str) -> None:
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", rel)


def test_history_of_a_file_whose_directory_a_later_commit_removed_is_still_read(tmp: str) -> None:
    """The last slice of a class directory deleted: the directory is gone from the tree, the history is not."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "fabric"))
    from assembler import shapes
    repo = sandbox_repo(tmp)
    commit_file(repo, "solution/a.md", "---\ntopic: a\n---\n\n## T\n\nOriginal text.\n")
    git(repo, "rm", "-q", "solution/a.md")
    git(repo, "commit", "-q", "--no-verify", "-m", "gone")
    assert not os.path.isdir(os.path.join(repo, "solution"))
    versions = shapes.committed_versions(os.path.join(repo, "solution", "a.md"))
    assert [sections for _meta, sections in versions] == [{"T": "Original text."}], versions
    parts = shapes.history_paths(os.path.join(repo, "solution", "a.md"), with_parts=True)
    assert parts == [os.path.join(repo, "solution", "a.md")], parts


def test_a_budget_part_a_later_commit_deleted_is_found_by_the_history_of_its_topic(tmp: str) -> None:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "fabric"))
    from assembler import shapes
    repo = sandbox_repo(tmp)
    commit_file(repo, "solution/a.md", "## T\n\nx\n")
    commit_file(repo, "solution/a-2.md", "## U\n\ny\n")
    commit_file(repo, "solution/ab-2.md", "## V\n\nz\n")   # another topic's part: not this one's
    git(repo, "rm", "-q", "solution/a-2.md")
    git(repo, "commit", "-q", "--no-verify", "-m", "gone")
    found = shapes.history_paths(os.path.join(repo, "solution", "a.md"), with_parts=True)
    assert found == [os.path.join(repo, "solution", "a.md"), os.path.join(repo, "solution", "a-2.md")], found


def test_a_claim_with_merge_target_is_not_judged_by_the_history_pass(tmp: str) -> None:
    def edit(path: str) -> None:
        text = ta.read(path).replace("Original text of the finding.", "Original text, closed by hand.")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    drain, claims_dir, out, path, _curated = curated_tree(tmp, edit)
    revert = claim("revert", "Status v1 of the thing", "Original text of the finding.", "h6", "Status v1 of the thing")
    ta.set_claims(claims_dir, "alpha", [revert])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    text = "".join(ta.read(f) for f in slice_files(ta.working_copy(out)))
    assert "Original text of the finding." in text and "closed by hand" not in text, text
    listed = json.loads(ta.read(ta.report_path(out)))["superseded_harvests"]
    assert not any("memory 'revert'" in n for n in listed), listed


def test_unreadable_history_stops_the_run_with_one_line_and_writes_nothing(tmp: str) -> None:
    def edit(path: str) -> None:
        text = ta.read(path).replace("Original text of the finding.", "Original text, closed by hand.")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    drain, claims_dir, out, path, curated = curated_tree(tmp, edit)
    wc = ta.working_copy(out)
    ref = subprocess.run(["git", "-C", wc, "symbolic-ref", "HEAD"], env=GIT_ENV, capture_output=True, text=True, check=True).stdout.strip()
    with open(os.path.join(wc, ".git", ref), "w", encoding="utf-8") as fh:
        fh.write("0" * 40 + "\n")
    ta.set_claims(claims_dir, "alpha", [claim("t", "Status v1 of the thing", "A rewrite by the author.", "h4")])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1, (proc.returncode, proc.stderr)
    lines = [ln for ln in proc.stderr.splitlines() if "HISTORY UNREADABLE" in ln]
    assert len(lines) == 1 and "\n" not in lines[0] and proc.stderr.count("\n") == 1, proc.stderr
    assert ta.read(path) == curated, "a slice was written"


def test_git_runs_in_the_c_locale_with_no_repository_variables(tmp: str) -> None:
    """The environment git is given, captured: a translated catalog or an exported GIT_DIR would change what it says or reads.
    Observed here and not through a German message, because the locale is not generated on every host."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "fabric"))
    from assembler import shapes
    seen: list[dict] = []
    real = subprocess.run

    def spy(argv, **kw):
        seen.append(kw.get("env"))
        return real(argv, **kw)
    saved = dict(os.environ)
    os.environ.update({"LANGUAGE": "de", "LC_ALL": "de_DE.UTF-8", "GIT_DIR": "/nonexistent", "GIT_WORK_TREE": "/nonexistent"})
    shapes.subprocess.run = spy
    try:
        shapes._git(tmp, "--version")
    finally:
        shapes.subprocess.run = real
        os.environ.clear()
        os.environ.update(saved)
    (env,) = seen
    assert env["LC_ALL"] == "C" and "LANGUAGE" not in env and not [k for k in env if k.startswith("GIT_")], env


def test_a_sibling_topic_named_like_a_budget_part_is_not_read_as_one(tmp: str) -> None:
    """`t-2` is a topic of its own, not part two of `t`: its history is not `t`'s, and a new memory of `t` with its text is written."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "fabric"))
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    other = claim("t-2", "Rollout notes", "Shared words of a rollout.", "h2")
    ta.set_claims(claims_dir, "alpha", [claim("t", "Another heading", "Other.", "h1"), other])
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    wc = ta.working_copy(out)
    git(wc, "init", "-q")
    git(wc, "add", "-A")
    git(wc, "commit", "-q", "--no-verify", "-m", "drain")
    ta.set_claims(claims_dir, "alpha", [claim("t", "Another heading", "Other.", "h1"), other,
                                        claim("t", "Rollout notes", "Shared words of a rollout.", "h4")])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    listed = json.loads(ta.read(ta.report_path(out)))["superseded_harvests"]
    assert not any("memory 't'" in n for n in listed), listed
    assert ta.read(os.path.join(wc, ".agent-fabric", "memory", "alpha", "solution", "t.md")).count("## Rollout notes") == 1


def test_the_history_reader_refuses_on_a_git_failure_and_says_it_on_one_line(tmp: str) -> None:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "fabric"))
    from assembler import shapes
    repo = sandbox_repo(tmp)
    commit_file(repo, "solution/a.md", "## T\n\nx\n")
    assert shapes.committed_versions(os.path.join(repo, "solution", "a.md")), "the positive control: a readable history"
    ref = subprocess.run(["git", "-C", repo, "symbolic-ref", "HEAD"], env=GIT_ENV, capture_output=True, text=True, check=True).stdout.strip()
    with open(os.path.join(repo, ".git", ref), "w", encoding="utf-8") as fh:
        fh.write("0" * 40 + "\n")
    try:
        shapes.committed_versions(os.path.join(repo, "solution", "a.md"))
    except shapes.HistoryUnreadable:
        pass
    else:
        raise AssertionError("an unreadable history read as an empty one")
    assert shapes._one_line(b"fatal: a\nhint: b\n  c\n") == "fatal: a hint: b c"


KEY = "alpha/workflow:deploy#How we deploy"
OLD = claim("deploy", "How we deploy", "By hand, from the operator's laptop.", "h1", klass="workflow", observed_at="2026-08-30")


def stale(evidence: str) -> dict:
    """An older memory of another agent that a full harvest reads again: it disagrees with the section in the corpus."""
    return claim("deploy", "How we deploy", "By ssh, as root.", evidence, klass="workflow", observed_at="2026-07-01")


def dropped_at_first_drain(tmp: str) -> tuple[str, str, str]:
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    ta.set_claims(claims_dir, "alpha", [OLD])
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17").returncode == 0
    ta.set_claims(claims_dir, "alpha", [stale("h2")])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17")
    assert proc.returncode == 1 and f"{KEY}@h2" in proc.stderr, proc.stderr   # the positive control: it is asked
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17", "--collision-decisions",
                           ta.decisions_file(tmp, {f"{KEY}@h2": "drop"}))
    assert proc.returncode == 0, proc.stderr
    return drain, claims_dir, out


def test_a_dropped_key_at_its_evidence_is_not_raised_again_at_the_next_drain(tmp: str) -> None:
    """The drain of 2026-11-29 raised SUPERSEDING? on the five keys dropped on 2026-11-17, same evidence hashes: a full harvest
    read the older memories again and the drop was not carried. The report's dropped_collisions carries it across stamps."""
    drain, claims_dir, out = dropped_at_first_drain(tmp)
    path = ta.proj(out, "alpha", "workflow.md")
    before = ta.read(path)
    rows = json.loads(ta.read(ta.report_path(out)))["dropped_collisions"]
    assert [r["key"] for r in rows] == [f"{KEY}@h2"] and rows[0]["stamp"] == "2026-11-17", rows

    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29")
    assert proc.returncode == 0, proc.stderr
    assert ta.read(path) == before, "a carried drop leaves the slice as it was"
    report = json.loads(ta.read(ta.report_path(out)))
    assert report["stamp"] == "2026-11-29"
    assert [(d["key"], d["decision"], d.get("rule")) for d in report["collision_decisions"]] == [(f"{KEY}@h2", "drop", "carried-drop")]
    assert report["dropped_collisions"] == rows, "the drop keeps its first stamp and is carried on"
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-12-06").returncode == 0, "and again at the drain after"


def test_the_same_key_with_new_evidence_is_raised_again_as_new_evidence(tmp: str) -> None:
    drain, claims_dir, out = dropped_at_first_drain(tmp)
    ta.set_claims(claims_dir, "alpha", [stale("h3")])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29")
    assert proc.returncode == 1 and f"{KEY}@h3" in proc.stderr, proc.stderr
    rows = json.loads(ta.read(ta.report_path(out)))["dropped_collisions"]
    assert [r["key"] for r in rows] == [f"{KEY}@h2"], "a refused run writes no report: the earlier drop is untouched"


def test_a_later_owner_decision_on_a_dropped_key_ends_the_carried_drop(tmp: str) -> None:
    drain, claims_dir, out = dropped_at_first_drain(tmp)
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29", "--collision-decisions",
                           ta.decisions_file(tmp, {f"{KEY}@h2": "supersede"}))
    assert proc.returncode == 0, proc.stderr
    assert "By ssh, as root." in ta.read(ta.proj(out, "alpha", "workflow.md"))
    assert json.loads(ta.read(ta.report_path(out)))["dropped_collisions"] == [], "the owner's newer word replaces the drop"


def test_a_drop_of_a_contested_heading_in_one_drain_is_carried_too(tmp: str) -> None:
    """Two claims of one drain write one heading (settle_same_run's pivot and rival): the owner drops both, and the next
    drain reading them again, evidence unchanged, is not asked."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    ta.set_claims(claims_dir, "alpha", [OLD])
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17").returncode == 0
    pivot = claim("deploy", "How we deploy v2", "Through the pipeline.", "h3", KEY.split("#")[1], klass="workflow")
    ta.set_claims(claims_dir, "alpha", [stale("h2"), pivot])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17")
    assert proc.returncode == 1 and f"{KEY}@h3" in proc.stderr, proc.stderr
    both = ta.decisions_file(tmp, {f"{KEY}@h2": "drop", f"{KEY}@h3": "drop"})
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17", "--collision-decisions", both).returncode == 0
    keys = sorted(r["key"] for r in json.loads(ta.read(ta.report_path(out)))["dropped_collisions"])
    assert keys == [f"{KEY}@h2", f"{KEY}@h3"], keys
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29")
    assert proc.returncode == 0, proc.stderr


def test_a_claim_without_evidence_has_no_key_to_carry(tmp: str) -> None:
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    ta.set_claims(claims_dir, "alpha", [OLD])
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17").returncode == 0
    bare = {k: v for k, v in stale("h2").items() if k != "evidence"}
    ta.set_claims(claims_dir, "alpha", [bare])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17", "--collision-decisions",
                           ta.decisions_file(tmp, {KEY: "drop"}))
    assert proc.returncode == 0, proc.stderr
    assert json.loads(ta.read(ta.report_path(out)))["dropped_collisions"] == []
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29").returncode == 1, "asked again: nothing to carry it by"


def test_a_heading_key_decision_does_not_reach_a_carried_drop(tmp: str) -> None:
    """F1 of the review of #750: the refusal lists only the claim not carried; the owner's answer by the heading key is for
    the pair it showed, and must neither write the dropped text nor end the drop."""
    drain, claims_dir, out = dropped_at_first_drain(tmp)
    new = claim("deploy", "How we deploy", "Through the pipeline.", "h3", klass="workflow", observed_at="2026-11-20")
    ta.set_claims(claims_dir, "alpha", [new, stale("h2")])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29")
    assert proc.returncode == 1 and f"{KEY}@h3" in proc.stderr and f"{KEY}@h2" not in proc.stderr, proc.stderr
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29", "--collision-decisions",
                           ta.decisions_file(tmp, {KEY: "supersede"}))
    assert proc.returncode == 0, proc.stderr
    text = ta.read(ta.proj(out, "alpha", "workflow.md"))
    assert "Through the pipeline." in text and "By ssh, as root." not in text, text
    assert [r["key"] for r in json.loads(ta.read(ta.report_path(out)))["dropped_collisions"]] == [f"{KEY}@h2"]


def test_the_same_agent_rule_does_not_end_a_carried_drop(tmp: str) -> None:
    """F2: an incremental drain whose same-agent supersede is under the heading leaves the owner's drop standing."""
    drain, claims_dir, out = dropped_at_first_drain(tmp)
    agents = dict(AGENTS, h4="dev-01")
    ta.with_agents(drain, agents)
    ta.set_claims(claims_dir, "alpha", [claim("deploy", "How we deploy", "Through the pipeline.", "h4", klass="workflow",
                                              observed_at="2026-11-20")])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29")
    assert proc.returncode == 0, proc.stderr
    assert [r["key"] for r in json.loads(ta.read(ta.report_path(out)))["dropped_collisions"]] == [f"{KEY}@h2"]
    ta.set_claims(claims_dir, "alpha", [stale("h2")])
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-12-06").returncode == 0, "the full harvest is not asked again"


def test_the_commit_body_says_a_carried_drop_is_not_the_same_agent_rules(tmp: str) -> None:
    """F3."""
    drain, claims_dir, out = dropped_at_first_drain(tmp)
    msg = os.path.join(tmp, "msg.txt")
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29", "--commit-message", msg)
    assert proc.returncode == 0, proc.stderr
    body = ta.read(msg)
    assert "Collision decisions: 1, 0 decided by the owner (--collision-decisions), 0 by the same-agent rule, " \
           "1 owner drops of an earlier drain carried." in body, body


def test_dropped_rows_of_another_shape_are_ignored_and_a_non_list_stops_the_run(tmp: str) -> None:
    """F4: one validator for the pre-pass and the report; a value that is no list is refused, the report left as it is."""
    drain, claims_dir, out = dropped_at_first_drain(tmp)
    path = ta.report_path(out)
    report = json.loads(ta.read(path))
    rows = report["dropped_collisions"]
    report["dropped_collisions"] = [{"key": f"{KEY}@h2"}, *rows]   # key only: not the record's shape, honoured by neither
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh)
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(ta.read(path))["dropped_collisions"] == rows
    report["dropped_collisions"] = 1
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh)
    before = ta.read(path)
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-12-06")
    assert proc.returncode == 1 and "not a list" in proc.stderr and "Traceback" not in proc.stderr, proc.stderr
    assert ta.read(path) == before


def test_a_second_bundle_of_the_dropping_stamp_does_not_end_the_drop_by_deciding_another_claim(tmp: str) -> None:
    """Round 2 of #750, F1: a stamp is one drain of several bundles. A heading-key answer to another claim of the heading,
    and the same-agent rule, leave the drop; the claim not in the run is no part of the decision."""
    drain, claims_dir, out = dropped_at_first_drain(tmp)
    ta.with_agents(drain, dict(AGENTS, h7="dev-03", h4="dev-01"))
    other = claim("deploy", "How we deploy", "Through the pipeline.", "h7", klass="workflow", observed_at="2026-11-10")
    ta.set_claims(claims_dir, "alpha", [other])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17")
    assert proc.returncode == 1 and f"{KEY}@h7" in proc.stderr and f"{KEY}@h2" not in proc.stderr, proc.stderr
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17", "--collision-decisions",
                           ta.decisions_file(tmp, {KEY: "supersede"}))
    assert proc.returncode == 0, proc.stderr
    rows = json.loads(ta.read(ta.report_path(out)))["dropped_collisions"]
    assert [r["key"] for r in rows] == [f"{KEY}@h2"], rows
    ta.set_claims(claims_dir, "alpha", [stale("h2")])
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29").returncode == 0


def test_the_same_agent_rule_in_a_later_bundle_of_the_dropping_stamp_leaves_the_drop(tmp: str) -> None:
    drain, claims_dir, out = dropped_at_first_drain(tmp)
    ta.with_agents(drain, dict(AGENTS, h4="dev-01"))   # the section's sole author, h1's
    ta.set_claims(claims_dir, "alpha", [claim("deploy", "How we deploy", "By pipeline, signed.", "h4", klass="workflow",
                                              observed_at="2026-11-12")])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17")
    assert proc.returncode == 0, proc.stderr
    assert [d.get("rule") for d in json.loads(ta.read(ta.report_path(out)))["collision_decisions"]][-1] == "same-agent"
    assert [r["key"] for r in json.loads(ta.read(ta.report_path(out)))["dropped_collisions"]] == [f"{KEY}@h2"]


def test_a_replay_of_the_dropping_bundle_under_its_stamp_without_decisions_raises_nothing(tmp: str) -> None:
    """Round 2 of #750, F6: the suite's contract is that a second pass over a drain's bundles is a no-op."""
    drain, claims_dir, out = dropped_at_first_drain(tmp)
    path = ta.proj(out, "alpha", "workflow.md")
    before = ta.read(path)
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17")
    assert proc.returncode == 0, proc.stderr
    assert ta.read(path) == before


def test_a_carried_pivot_does_not_take_a_heading_key_answer_given_for_another_pair(tmp: str) -> None:
    """Round 2 of #750, F7: settle_same_run's own-key lookup. The pivot dropped at an earlier drain stays dropped when the owner
    answers the heading key for the rival the refusal listed."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, dict(AGENTS, h5="dev-03"))
    ta.set_claims(claims_dir, "alpha", [OLD])
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-10").returncode == 0
    pivot = claim("deploy", "How we deploy v2", "Through the pipeline.", "h3", KEY.split("#")[1], klass="workflow")
    ta.set_claims(claims_dir, "alpha", [stale("h2"), pivot])
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17", "--collision-decisions", ta.decisions_file(
        tmp, {f"{KEY}@h2": "drop", f"{KEY}@h3": "drop"})).returncode == 0
    third = claim("deploy", "How we deploy", "By telegram.", "h5", klass="workflow", observed_at="2026-11-15")
    ta.set_claims(claims_dir, "alpha", [stale("h2"), pivot, third])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29")
    assert proc.returncode == 1 and f"{KEY}@h5" in proc.stderr and f"{KEY}@h3" not in proc.stderr, proc.stderr
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29", "--collision-decisions",
                           ta.decisions_file(tmp, {KEY: "supersede"}))
    assert proc.returncode == 0, proc.stderr
    text = ta.read(ta.proj(out, "alpha", "workflow.md"))
    assert "By telegram." in text and "Through the pipeline." not in text, text


def test_the_refusal_lists_a_claim_dropped_under_its_stamp_that_the_heading_key_would_reach(tmp: str) -> None:
    """Round 3 of #750, F8: the first run (no decisions) carries @h2 and refuses @h7; the heading-key answer then reaches @h2
    too, so the refusal must have shown it. Control: a refusal of another heading lists nothing of it."""
    drain, claims_dir, out = dropped_at_first_drain(tmp)
    ta.with_agents(drain, dict(AGENTS, h7="dev-03"))
    other = claim("deploy", "How we deploy", "Through the pipeline.", "h7", klass="workflow", observed_at="2026-11-10")
    ta.set_claims(claims_dir, "alpha", [stale("h2"), other])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17")
    assert proc.returncode == 1, proc.stderr
    assert f"{KEY}@h7" in proc.stderr and f"{KEY}@h2   (dropped earlier under this stamp and carried" in proc.stderr, proc.stderr
    # Control, round 4 (F10, F11): a refusal of another heading whose key the dropped claim's heading only prefixes lists nothing.
    ta.set_claims(claims_dir, "alpha", [claim("deploy", "How we deploy now", "Settled.", "h4", klass="workflow", observed_at="2026-11-12")])
    ta.with_agents(drain, dict(AGENTS, h7="dev-03", h4="dev-03"))
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-18").returncode == 0
    ta.with_agents(drain, dict(AGENTS, h7="dev-03", h4="dev-03", h8="dev-04"))
    ta.set_claims(claims_dir, "alpha", [stale("h2"), claim("deploy", "How we deploy now", "Changed.", "h8", klass="workflow",
                                                           observed_at="2026-11-19")])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-17")
    assert proc.returncode == 1 and f"{KEY} now@h8" in proc.stderr, proc.stderr
    assert "dropped earlier under this stamp" not in proc.stderr, proc.stderr


# --- the second guard: a claim that brings back a LINE a curation took out (j273) ---

KEPT = "The finding stays as the first curation left it, in the first paragraph."
GONE = "A second line that a later review found wrong and took out of the section."
TAIL = "A third paragraph, long enough to count, stays after the curation too."
LONG = "Original text of the finding that the author wrote and a later curation re-wrapped across more lines."


# A second topic of the class, so that the topic under test has a file of its own (a class of one topic is a flat file,
# which no memory owns and the collision pass never reads as one author's).
OTHER_TOPIC = claim("other", "Another matter altogether", "Something unrelated that is long enough to be a section.", "h5")


def removing(line: str):
    def curate(path: str) -> None:
        text = ta.read(path).replace(f"{line}\n\n", "", 1)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    return curate


def three_paragraphs() -> dict:
    return claim("t", "Status v1 of the thing", f"{KEPT}\n\n{GONE}\n\n{TAIL}", "h1")


def curated_three(tmp: str, curate=None, original: dict | None = None):
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    ta.set_claims(claims_dir, "alpha", [original or three_paragraphs(), OTHER_TOPIC])
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    wc = ta.working_copy(out)
    git(wc, "init", "-q")
    git(wc, "add", "-A")
    git(wc, "commit", "-q", "--no-verify", "-m", "drain")
    (path,) = [f for f in slice_files(wc) if os.path.basename(f) == "t.md"]
    (curate or removing(GONE))(path)
    git(wc, "add", "-A")
    git(wc, "commit", "-q", "--no-verify", "-m", "review answer")
    return drain, claims_dir, out, path


def listed_rows(out: str) -> list[str]:
    return json.loads(ta.read(ta.report_path(out)))["superseded_harvests"]


def test_a_same_agent_update_that_carries_a_curated_out_line_is_not_written(tmp: str) -> None:
    drain, claims_dir, out, path = curated_three(tmp)
    curated = ta.read(path)
    assert GONE not in curated and KEPT in curated, "precondition: the curation removed the line"
    update = claim("t", "A retitled status of the thing", f"{KEPT}\n\n{GONE}\n\n{TAIL}\n\nA new paragraph the author added since the drain.", "h4")
    ta.set_claims(claims_dir, "alpha", [update])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert ta.read(path) == curated, "the update was written over the curated section"
    rows = [n for n in listed_rows(out) if "memory 't'" in n and "not written" in n]
    assert len(rows) == 1 and "second line that a later review found wrong" in rows[0] and "merge_target" in rows[0], rows
    records = json.loads(ta.read(ta.report_path(out)))["obsolete_memories"]
    assert [r["memory"] for r in records] == ["t"] and records[0]["heading"] == "A retitled status of the thing", records


def test_the_same_update_without_the_curated_out_line_is_written(tmp: str) -> None:
    """The positive control of the case above: the line is the only difference."""
    drain, claims_dir, out, path = curated_three(tmp)
    update = claim("t", "A retitled status of the thing", f"{KEPT}\n\n{TAIL}\n\nA new paragraph the author added since the drain.", "h4")
    ta.set_claims(claims_dir, "alpha", [update])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    text = ta.read(path)
    assert "A new paragraph the author added" in text and "A retitled status of the thing" in text and GONE not in text, text
    assert not [n for n in listed_rows(out) if "memory 't'" in n], listed_rows(out)


def test_a_merge_target_names_the_older_text_and_is_written(tmp: str) -> None:
    drain, claims_dir, out, path = curated_three(tmp)
    update = claim("t", "A retitled status of the thing", f"{KEPT}\n\n{GONE}\n\n{TAIL}", "h4", "Status v1 of the thing")
    ta.set_claims(claims_dir, "alpha", [update])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert GONE in ta.read(path), "the author named the section: the older text is theirs to write"
    assert not [n for n in listed_rows(out) if "memory 't'" in n], listed_rows(out)


def rewrap(path: str) -> None:
    text = ta.read(path).replace(LONG, LONG.replace(" that the author", "\nthat the author").replace(" a later", "\na later"))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def test_a_curation_that_only_rewraps_does_not_hold_a_later_update_of_the_text(tmp: str) -> None:
    original = claim("t", "Status v1 of the thing", f"{LONG}\n\n{TAIL}", "h1")
    for wrapping in ("as the curation left it", "as the author wrote it"):
        with tempfile.TemporaryDirectory() as sub:
            drain, claims_dir, out, path = curated_three(sub, rewrap, original)
            assert "\nthat the author" in ta.read(path), "precondition: the curation re-wrapped the paragraph"
            text = LONG.replace(" that the author", "\nthat the author").replace(" a later", "\na later") if wrapping.startswith("as the curation") else LONG
            update = claim("t", "A retitled status of the thing", f"{text}\n\n{TAIL}\n\nA new paragraph the author added since the drain.", "h4")
            ta.set_claims(claims_dir, "alpha", [update])
            proc = ta.run_assemble(drain, claims_dir, out)
            assert proc.returncode == 0, proc.stderr
            assert "A new paragraph the author added" in ta.read(path), f"held, the text {wrapping}"
            assert not [n for n in listed_rows(out) if "memory 't'" in n], (wrapping, listed_rows(out))


def test_a_new_line_no_commit_held_and_a_short_label_are_never_reinstated(tmp: str) -> None:
    drain, claims_dir, out, path = curated_three(tmp, removing("**Why:**"), claim("t", "Status v1 of the thing", f"{KEPT}\n\n**Why:**\n\n{TAIL}", "h1"))
    update = claim("t", "A retitled status of the thing", f"{KEPT}\n\n**Why:**\n\n{TAIL}\n\nA new paragraph the author added since the drain.", "h4")
    ta.set_claims(claims_dir, "alpha", [update])
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    assert "A new paragraph the author added" in ta.read(path), "a bold label alone held the update"


def test_the_curated_out_clause_of_a_retitled_rewrite_holds_it(tmp: str) -> None:
    """The shape of the 2026-12-28 drain of a project (the first of its two cases), in invented words: the memory was
    distilled twice, a curation cut the tail clause of one sentence ("with the earlier rounds as `previous_findings`") and
    left the rest, and the same agent's rewrite, under a new title and with a new paragraph, kept the clause."""
    head = "After folding main into a branch, a review range from before the fold lists paths the branch did not change"
    cut = ("**How to apply:** once main is folded, the range is `origin/main..HEAD`, which holds the branch's own\n"
           "changes only; a re-review reads the earlier round from its last posted review. Fold first, then review once.")
    old = cut.replace("; a re-review reads the earlier round from its last posted review.",
                      ", with the earlier rounds as `previous_findings`.")
    first = "I re-reviewed from a base older than the fold. The range then listed thirty-four paths main had brought in."
    rewrite = (f"{first}\n\n{old}\n\n**Update:** the brief now refuses a re-review whose range does not start at the last "
               "posted review's head, so a fresh review over the new range starts a chain of its own.")
    assert "previous_findings" in old and "previous_findings" not in cut, "precondition"

    def curate(path: str) -> None:
        text = ta.read(path).replace(old, cut)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    drain, claims_dir, out, path = curated_three(tmp, curate, claim("t", head, f"{first}\n\n{old}", "h1"))
    curated = ta.read(path)
    assert cut in curated, "precondition: the curation was applied"
    ta.set_claims(claims_dir, "alpha", [claim("t", "After folding main, a re-review range lists main's paths; start a fresh review", rewrite, "h4")])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert ta.read(path) == curated, "the retitled memory was written over the curated section"
    rows = [n for n in listed_rows(out) if "memory 't'" in n and "not written" in n]
    assert len(rows) == 1 and "previous_findings" in rows[0], rows
    ta.set_claims(claims_dir, "alpha", [claim("t", "After folding main, a re-review range lists main's paths; start a fresh review",
                                              rewrite.replace(old, cut), "h4")])
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    assert "posted review's head" in ta.read(path) and "previous_findings" not in ta.read(path), "the control: without the clause it is written"


def test_a_line_another_section_lost_is_not_reinstated_by_a_claim_for_this_one(tmp: str) -> None:
    two = [claim("t", "Alpha status of the thing", f"{KEPT}\n\n{TAIL}", "h1"),
           claim("t", "Beta notes on another matter", f"A beta paragraph that stays.\n\n{GONE}\n\nAnother beta paragraph that stays.", "h4")]
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    ta.with_agents(drain, AGENTS)
    ta.set_claims(claims_dir, "alpha", two)
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    wc = ta.working_copy(out)
    git(wc, "init", "-q")
    git(wc, "add", "-A")
    git(wc, "commit", "-q", "--no-verify", "-m", "drain")
    (path,) = [f for f in slice_files(wc) if GONE in ta.read(f)]
    removing(GONE)(path)
    git(wc, "add", "-A")
    git(wc, "commit", "-q", "--no-verify", "-m", "review answer")
    assert GONE not in ta.read(path), "precondition"
    update = claim("t", "Alpha status of the thing", f"{KEPT}\n\n{GONE}\n\n{TAIL}", "h6")
    ta.set_claims(claims_dir, "alpha", [update])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert GONE in "".join(ta.read(f) for f in slice_files(wc)), "the line is Beta's, never Alpha's, and was held"
    assert not [n for n in listed_rows(out) if "memory 't'" in n], listed_rows(out)


def test_what_counts_as_a_unit(_tmp: str) -> None:
    sys.path.insert(0, os.path.join(HERE, "..", "tools", "fabric"))
    from assembler import shapes
    text = ("**Why this was curated out of the section:**\n\nShort one.\n\nA first sentence that is long enough. A second sentence that is "
            "long enough too,\nwrapped over two lines.\n\n- a list item long enough to count as one\n- another list item long enough\n\n"
            "| a | table row long enough to count |\n\n```\ncode line long enough to be counted\n```\n\n"
            "*References: a-very-long-reference-name, another*\n\n*Anchors: `x:y::z`, `x:y::w`*\n\n*Observed 2026-10-25 (devex-tooling)*\n")
    assert shapes.section_units(text) == [
        "A first sentence that is long enough.", "A second sentence that is long enough too, wrapped over two lines.",
        "a list item long enough to count as one", "another list item long enough", "| a | table row long enough to count |",
        "code line long enough to be counted"], shapes.section_units(text)
    fenced = "```\n+ the guard reads the history of the slice\n- the guard reads the history of the slice\n```"
    assert len(shapes.section_units(fenced)) == 2, shapes.section_units(fenced)
    wrapped = text.replace("long enough too,\nwrapped", "long enough\ntoo, wrapped")
    assert shapes.section_units(wrapped) == shapes.section_units(text), "a re-wrap moved a unit"


def test_a_memory_rewritten_under_a_heading_sharing_no_cue_is_held_for_a_curated_out_line(tmp: str) -> None:
    """The one-claim rewrite of the collision pass: the same memory under a new title, the cue not shared."""
    drain, claims_dir, out, path = curated_three(tmp)
    curated = ta.read(path)
    update = claim("t", "Entirely different words here", f"{KEPT}\n\n{GONE}\n\n{TAIL}", "h4")
    ta.set_claims(claims_dir, "alpha", [update])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert ta.read(path) == curated and [n for n in listed_rows(out) if "memory 't'" in n], listed_rows(out)


def test_another_agents_claim_is_not_held_against_a_section_it_would_not_retire(tmp: str) -> None:
    """The collision pass reads a new heading of another agent's memory as a new section: no earlier text of its own."""
    for title in ("A retitled status of the thing", "Entirely different words here"):
        with tempfile.TemporaryDirectory() as sub:
            drain, claims_dir, out, path = curated_three(sub)
            ta.set_claims(claims_dir, "alpha", [claim("t", title, f"{KEPT}\n\n{GONE}\n\n{TAIL}", "h2")])
            proc = ta.run_assemble(drain, claims_dir, out)
            assert proc.returncode == 0, proc.stderr
            assert GONE in "".join(ta.read(f) for f in slice_files(ta.working_copy(out))), title
            assert not [n for n in listed_rows(out) if "memory 't'" in n], (title, listed_rows(out))


def test_a_rewrap_that_starts_a_line_with_a_number_or_a_bar_moves_no_unit(_tmp: str) -> None:
    sys.path.insert(0, os.path.join(HERE, "..", "tools", "fabric"))
    from assembler import shapes
    one = "The count went from twelve to 34. Then the review ran again and found | nothing more to say here."
    assert shapes.section_units(one.replace("to 34.", "to\n34.")) == shapes.section_units(one)
    assert shapes.section_units(one.replace("found |", "found\n|")) == shapes.section_units(one)
    for one, wrapped in (("The guard reads the history of the slice. - It never writes a commit of its own.", "slice.\n- It never"),
                         ("Two steps follow from the history read. 2) hold the claim that brings the sentence back.", "read.\n2) hold"),
                         ("There are two parts in practice: 1. read the history of the slice, then judge the claim.", "practice:\n1. read")):
        flat = shapes.section_units(one)
        assert flat and shapes.section_units(one.replace(wrapped.replace("\n", " "), wrapped)) == flat, (wrapped, flat)
    dash = "The guard reads the history of the slice - it never writes a commit of its own, and says so."
    assert shapes.section_units(dash.replace("slice -", "slice\n-")) == shapes.section_units(dash) != []


def test_a_list_straight_under_a_lead_in_line_is_a_unit_per_item(_tmp: str) -> None:
    sys.path.insert(0, os.path.join(HERE, "..", "tools", "fabric"))
    from assembler import shapes
    original = "**Why:**\n- First reason that is long enough here\n- Second reason that a curation took out later"
    update = original.replace("First reason that is long enough here", "First reason, now reworded, long enough")
    held = shapes.reinstated_units(update, [original.replace("\n- Second reason that a curation took out later", "")], [original])
    assert held == ["Second reason that a curation took out later"], held
    plain = "A plain sentence that ends here, no colon.\n- an item long enough to count as one"
    assert shapes.section_units(plain) == ["A plain sentence that ends here, no colon.", "an item long enough to count as one"], shapes.section_units(plain)
    steps = "Steps to follow:\n1. Do the first long thing here now\n2. Do the second long thing here too"
    assert shapes.section_units(steps) == ["Do the first long thing here now", "Do the second long thing here too"], shapes.section_units(steps)


ITEMS = ("**Why:**\n- First reason that is long enough to count here\n- Second reason, which a later review took out of it\n"
         "- Third reason with the count at 12 up to 34. Then it runs on and ends here")


def test_a_curation_that_only_rewraps_an_item_of_an_open_list_does_not_hold_a_later_update(tmp: str) -> None:
    """A re-wrap that starts a line inside an item with a marker of another kind ("34." in a bullet list) is a line break, never
    a new item; the positive control is the next case, where a curation took an item out."""
    def break_item(path: str) -> None:
        text = ta.read(path).replace("at 12 up to 34. Then", "at 12 up to\n34. Then")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    original = claim("t", "Status v1 of the thing", f"{ITEMS}\n\n{TAIL}", "h1")
    drain, claims_dir, out, path = curated_three(tmp, break_item, original)
    assert "up to\n34. Then" in ta.read(path), "precondition: the curation re-wrapped the item"
    update = claim("t", "A retitled status of the thing", f"{ITEMS}\n\n{TAIL}\n\nA new paragraph the author added since the drain.", "h4")
    ta.set_claims(claims_dir, "alpha", [update])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "A new paragraph the author added" in ta.read(path), "held: the re-wrap moved a unit"
    assert not [n for n in listed_rows(out) if "memory 't'" in n], listed_rows(out)


def test_an_item_of_an_open_list_a_curation_took_out_is_still_held(tmp: str) -> None:
    original = claim("t", "Status v1 of the thing", f"{ITEMS}\n\n{TAIL}", "h1")
    def take_out(path: str) -> None:
        text = ta.read(path).replace("- Second reason, which a later review took out of it\n", "")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    drain, claims_dir, out, path = curated_three(tmp, take_out, original)
    assert "Second reason" not in ta.read(path), "precondition"
    update = claim("t", "A retitled status of the thing", f"{ITEMS}\n\n{TAIL}\n\nA new paragraph the author added since the drain.", "h4")
    ta.set_claims(claims_dir, "alpha", [update])
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    assert "A new paragraph the author added" not in ta.read(path), "the update was written over the curation"
    rows = [n for n in listed_rows(out) if "memory 't'" in n]
    assert len(rows) == 1 and "Second reason" in rows[0], rows


def test_a_nested_list_and_a_renumbered_list_stay_a_unit_per_item(_tmp: str) -> None:
    sys.path.insert(0, os.path.join(HERE, "..", "tools", "fabric"))
    from assembler import shapes
    nested = ("- Steps for the release of the tool:\n1. tag the release in the repository\n2. push the tag to the remote\n"
              "- Announce the release in the channel")
    assert shapes.section_units(nested) == ["Steps for the release of the tool:", "tag the release in the repository",
                                            "push the tag to the remote", "Announce the release in the channel"], shapes.section_units(nested)
    later = nested.replace("- Announce the release in the channel", "- Run the migrations on the staging host up to 34. Then check the logs once more.")
    assert shapes.section_units(later.replace("up to 34.", "up to\n34.")) == shapes.section_units(later), "a closed sublist's kind still opened an item"
    skipped = "1. First thing without a stop here\n3. Third thing without a stop here"
    assert shapes.section_units(skipped) == ["First thing without a stop here", "Third thing without a stop here"], shapes.section_units(skipped)


def test_a_file_an_earlier_correction_was_applied_into_is_no_one_memorys_to_rewrite(tmp: str) -> None:
    """The collision pass writes a no-cue claim there as a new section (ADR-050 rule 11): nothing is replaced, nothing reinstated.
    The positive control is the same drain without the correction record, held."""
    drain, claims_dir, out, path = curated_three(tmp)
    report = ta.report_path(out)
    saved = json.loads(ta.read(report))
    update = claim("t", "Entirely different words here", f"{KEPT}\n\n{GONE}\n\n{TAIL}", "h4")
    ta.set_claims(claims_dir, "alpha", [update])
    held = ta.run_assemble(drain, claims_dir, out)
    assert held.returncode == 0 and [n for n in listed_rows(out) if "memory 't'" in n], "the control: held without the record"
    with open(report, "w", encoding="utf-8") as fh:
        json.dump({**saved, "applied_corrections": [{"slice": e} for e in saved["files"] if e.endswith("/t.md") or e == "t.md"]}, fh)
    assert json.loads(ta.read(report))["applied_corrections"], "precondition: the slice is named"
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert not [n for n in listed_rows(out) if "memory 't'" in n], listed_rows(out)


def main() -> int:
    cases = [
        test_a_second_pass_over_two_bundles_with_a_chained_correction_and_a_flat_class_file_changes_nothing,
        test_a_chain_in_one_bundle_is_applied_in_one_pass,
        test_the_bundle_of_a_chain_run_alone_again_leaves_the_corrected_text_once,
        test_an_older_text_of_the_same_agent_is_no_collision_on_the_second_pass,
        test_a_revert_is_not_dropped_and_its_original_then_stands,
        test_a_replayed_text_is_named_in_the_report_and_not_written,
        test_a_correction_recorded_before_replaced_sections_existed_drops_the_replayed_original,
        test_a_correction_replayed_after_its_revert_is_written_and_named,
        test_a_reharvest_entry_says_written_only_for_a_slice_the_run_wrote,
        test_outcome_says_not_written_only_where_the_write_changes_nothing,
        test_other_text_under_a_replaced_heading_is_named_with_both_keys,
        test_a_decision_stated_again_by_a_rerun_keeps_its_place_in_the_report,
        test_a_replayed_original_whose_links_the_run_points_is_still_a_replay,
        test_an_earlier_drains_correction_is_not_judged_as_this_drains,
        test_a_correction_that_fell_in_another_budget_part_than_its_memory_is_not_written_again_by_a_second_pass,
        test_an_unchanged_harvest_does_not_undo_a_section_edited_by_a_later_commit,
        test_a_section_a_later_commit_removed_is_not_written_back_by_an_unchanged_harvest,
        test_a_changed_memory_is_written_over_a_curated_section,
        test_an_unchanged_harvest_over_an_uncurated_tree_is_a_no_op_and_unnamed,
        test_history_of_a_file_whose_directory_a_later_commit_removed_is_still_read,
        test_a_budget_part_a_later_commit_deleted_is_found_by_the_history_of_its_topic,
        test_a_claim_with_merge_target_is_not_judged_by_the_history_pass,
        test_unreadable_history_stops_the_run_with_one_line_and_writes_nothing,
        test_git_runs_in_the_c_locale_with_no_repository_variables,
        test_a_sibling_topic_named_like_a_budget_part_is_not_read_as_one,
        test_the_history_reader_refuses_on_a_git_failure_and_says_it_on_one_line,
        test_a_dropped_key_at_its_evidence_is_not_raised_again_at_the_next_drain,
        test_the_same_key_with_new_evidence_is_raised_again_as_new_evidence,
        test_a_later_owner_decision_on_a_dropped_key_ends_the_carried_drop,
        test_a_drop_of_a_contested_heading_in_one_drain_is_carried_too,
        test_a_claim_without_evidence_has_no_key_to_carry,
        test_a_heading_key_decision_does_not_reach_a_carried_drop,
        test_the_same_agent_rule_does_not_end_a_carried_drop,
        test_the_commit_body_says_a_carried_drop_is_not_the_same_agent_rules,
        test_dropped_rows_of_another_shape_are_ignored_and_a_non_list_stops_the_run,
        test_a_second_bundle_of_the_dropping_stamp_does_not_end_the_drop_by_deciding_another_claim,
        test_the_same_agent_rule_in_a_later_bundle_of_the_dropping_stamp_leaves_the_drop,
        test_a_replay_of_the_dropping_bundle_under_its_stamp_without_decisions_raises_nothing,
        test_the_refusal_lists_a_claim_dropped_under_its_stamp_that_the_heading_key_would_reach,
        test_a_carried_pivot_does_not_take_a_heading_key_answer_given_for_another_pair,
        test_a_same_agent_update_that_carries_a_curated_out_line_is_not_written,
        test_the_same_update_without_the_curated_out_line_is_written,
        test_a_merge_target_names_the_older_text_and_is_written,
        test_a_curation_that_only_rewraps_does_not_hold_a_later_update_of_the_text,
        test_a_new_line_no_commit_held_and_a_short_label_are_never_reinstated,
        test_the_curated_out_clause_of_a_retitled_rewrite_holds_it,
        test_a_line_another_section_lost_is_not_reinstated_by_a_claim_for_this_one,
        test_what_counts_as_a_unit,
        test_a_memory_rewritten_under_a_heading_sharing_no_cue_is_held_for_a_curated_out_line,
        test_another_agents_claim_is_not_held_against_a_section_it_would_not_retire,
        test_a_rewrap_that_starts_a_line_with_a_number_or_a_bar_moves_no_unit,
        test_a_list_straight_under_a_lead_in_line_is_a_unit_per_item,
        test_a_curation_that_only_rewraps_an_item_of_an_open_list_does_not_hold_a_later_update,
        test_an_item_of_an_open_list_a_curation_took_out_is_still_held,
        test_a_nested_list_and_a_renumbered_list_stay_a_unit_per_item,
        test_a_file_an_earlier_correction_was_applied_into_is_no_one_memorys_to_rewrite,
    ]
    # A case written and not listed passes silently and forever (test_assemble_seams.py's registry guard).
    declared = {name for name, obj in sorted(globals().items()) if name.startswith("test_") and callable(obj)}
    missing = sorted(declared - {case.__name__ for case in cases})
    if missing:
        print(f"  FAIL registry: defined but never run: {missing}")
        return 1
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
