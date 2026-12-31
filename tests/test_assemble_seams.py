#!/usr/bin/env python3
"""Behaviours of tools/fabric/assemble.py that tests/test_assemble.py left
unpinned: a mutation of each passed that suite on the code as it stood
before main() was cut into phases (j30), so the cut could not be shown to
keep them. Each case here passed on that code and fails when its seam is
broken. The fixtures are test_assemble.py's own, imported.

Stdlib only; runnable as `python3 test_assemble_seams.py`.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_assemble as ta  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "fabric"))
from assembler.slices import read_existing_slice  # noqa: E402
from corrections import section_key  # noqa: E402
from engine_copy import engine_copy  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()

LONG = "A heading that runs on " + "and on " * 40 + "past every cue an index can show"


def description_of(path: str) -> str:
    for line in ta.read(path).split("\n"):
        if line.startswith("description: "):
            return json.loads(line[len("description: "):]) if line[len("description: ")] == '"' \
                else line[len("description: "):]
    raise AssertionError(f"{path} has no description line")


def test_an_owner_named_only_in_shared_with_gets_its_index(tmp: str) -> None:
    """A role can own knowledge only through another role's shared_with,
    with no claims file of its own in the drain. It is an owning role all
    the same: its INDEX.md is written and points at the shared slice."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "domain", "topic": "observability", "title": "Dashboards are shared",
         "body": "One metrics stack serves both.", "evidence": ["h1"], "shared_with": ["beta"]},
    ])})
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    index = ta.proj(out, "beta", "INDEX.md")
    assert os.path.exists(index), "beta owns the shared slice and must get an index"
    assert "shared/domain-observability.md" in ta.read(index), ta.read(index)
    assert "beta" in json.loads(ta.read(ta.report_path(out)))["roles"]


def test_a_project_collision_is_reported_relative_to_the_working_copy(tmp: str) -> None:
    """title_collisions names a project slice the way every other report
    list does: relative to the project's working copy, not to the fabric
    root the working copy happens to sit under."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "solution", "topic": "one", "title": "Same title", "body": "First.", "evidence": ["h1"]},
        {"class": "solution", "topic": "one", "title": "Same title", "body": "Second.", "evidence": ["h2"]},
    ])})
    proc = ta.run_assemble(drain, claims_dir, out, *ta.keep_both(tmp, "alpha/solution:one#Same title"))
    assert proc.returncode == 0, proc.stderr
    assert json.loads(ta.read(ta.report_path(out)))["title_collisions"] == [
        ".agent-fabric/memory/alpha/solution.md: 'Same title' appears twice — set merge_target to resolve"
    ]


def test_a_retire_beside_a_flat_file_clips_the_siblings_new_cue(tmp: str) -> None:
    """A supersede written into the flat `<class>.md` retires its target
    from a numbered sibling beside it. The sibling's description follows
    its first remaining heading, clipped as every description is, and the
    clip is reported."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "solution", "topic": "t", "title": "Fixed", "body": "The corrected text.",
         "evidence": ["h1"], "merge_target": "Target"},
    ])})
    base = ta.proj(out, "alpha")
    os.makedirs(base, exist_ok=True)
    with open(os.path.join(base, "solution.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: alpha\nclass: solution\ntopic: t\ndescription: Other\ntier: 2\n---\n\n## Other\n\nStays.\n")
    sibling = os.path.join(base, "solution-2.md")
    with open(sibling, "w", encoding="utf-8") as fh:
        fh.write("---\nrole: alpha\nclass: solution\ndescription: Target\ntier: 2\n---\n\n"
                 f"## Target\n\nThe stale text.\n\n## {LONG}\n\nKept.\n")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "## Target" not in ta.read(sibling), ta.read(sibling)
    cue = description_of(sibling)
    assert cue.endswith("…") and len(cue) <= 240, cue
    assert "solution-2.md: description clipped" in proc.stderr, proc.stderr


def test_a_carried_copy_dropped_clips_the_carried_files_new_cue(tmp: str) -> None:
    """A section standing word for word in a topic's own file and in a
    carried file is dropped from the carried one. The carried file's
    description follows its first remaining heading, clipped as every
    description is, and the clip is reported."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "workflow", "topic": "dup", "title": "Dup", "body": "Written twice.", "evidence": ["h1"]},
        {"class": "workflow", "topic": "other", "title": "Other", "body": "b", "evidence": ["h2"]},
    ])})
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    directory = ta.proj(out, "alpha", "workflow")
    carried = os.path.join(directory, "workflow-carried-2025-12-01.md")
    shutil.copyfile(os.path.join(directory, "dup.md"), carried)
    with open(carried, "a", encoding="utf-8") as fh:
        fh.write(f"\n## {LONG}\n\nKept.\n")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "## Dup" not in ta.read(carried), ta.read(carried)
    cue = description_of(carried)
    assert cue.endswith("…") and len(cue) <= 240, cue
    assert "workflow-carried-2025-12-01.md: description clipped" in proc.stderr, proc.stderr


def test_the_command_runs_in_isolated_mode(tmp: str) -> None:
    """`python -I` leaves the script's directory off sys.path. The command
    still finds what it reads beside it, and assembles a drain."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "domain", "topic": "ble", "title": "Advertisements are one-way",
         "body": "A passive beacon emits and never listens.", "evidence": ["h1"]},
    ])})
    os.makedirs(os.path.join(ta.working_copy(out), ".agent-fabric"), exist_ok=True)
    proc = subprocess.run(
        [sys.executable, "-I", ta.ASSEMBLE, "--claims", claims_dir, "--drain", drain,
         "--fabric", out, "--project", ta.PROJECT, "--working-copy", ta.working_copy(out),
         "--stamp", "2026-01-01"],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    assert "Advertisements are one-way" in ta.read(ta.dom(out, "alpha", "domain.md"))


def tree_of(out: str) -> dict[str, str]:
    """The corpus; the project's hygiene list is the fixture's, written by the first run of any case."""
    return {k: v for k, v in ta.tree(out).items() if not k.endswith("hygiene.json")}


def same_run_pair(tmp: str) -> tuple[str, str, str]:
    """A corpus holding 'Issue 851' (dev-01's text); then a drain in which dev-01 harvests a newer 'Issue 851' (claim A,
    memory `tracker`) and dev-02's memory `fix-note` names the heading in merge_target (claim B)."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "domain", "topic": "tracker", "title": "Issue 851", "body": "Old text.", "evidence": ["a1"],
         "observed_at": "2026-09-20"}])})
    ta.with_agents(drain, {"a1": "dev-01", "a2": "dev-01", "b1": "dev-02"})
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    ta.set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Issue 851", "body": "A new lesson.", "evidence": ["a2"],
         "observed_at": "2026-09-24"},
        {"class": "domain", "topic": "fix-note", "title": "Issue 851 fixed", "body": "B correction.", "evidence": ["b1"],
         "observed_at": "2026-09-25", "merge_target": "Issue 851"}])
    return drain, claims_dir, out


def test_d1_two_claims_writing_one_heading_stop_the_drain_and_the_owner_decides(tmp: str) -> None:
    """j481 D1 (InterWeave #516, review 5716071440 F1): claim A under heading H (which the same-agent rule makes a
    replacement of the corpus's H) and claim B naming H in merge_target were applied one over the other, and A's text
    left the run with no report line. They are a contested heading: nothing written, both claim keys printed; a
    supersede on B's key keeps B and names A's memory in collision_decisions."""
    drain, claims_dir, out = same_run_pair(tmp)
    before = tree_of(out)
    standing = read_existing_slice(ta.dom(out, "alpha", "domain.md"))[1]["Issue 851"]
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1, (proc.returncode, proc.stderr)
    assert "alpha/domain:tracker#Issue 851@b1" in proc.stderr and "alpha/domain:tracker#Issue 851@a2" in proc.stderr, proc.stderr
    assert tree_of(out) == before, "a refused drain writes nothing"
    key = "alpha/domain:tracker#Issue 851@b1"
    proc = ta.run_assemble(drain, claims_dir, out, "--collision-decisions", ta.decisions_file(tmp, {key: "supersede"}))
    assert proc.returncode == 0, proc.stderr
    text = ta.read(ta.dom(out, "alpha", "domain", "tracker.md"))
    assert "B correction." in text and "A new lesson." not in text, text
    assert description_of(ta.dom(out, "alpha", "domain", "tracker.md")) == "Issue 851 fixed"
    rows = {d["key"]: d for d in json.loads(ta.read(ta.report_path(out)))["collision_decisions"]}
    assert rows[key]["decision"] == "supersede" and rows[key]["memory"] == "fix-note", rows
    # B replaced the section the corpus held, not A's text, which never stood there (the row the lost claim left).
    (applied,) = json.loads(ta.read(ta.report_path(out)))["applied_corrections"]
    assert applied["replaced_key"] == section_key(standing), applied
    (lost,) = [d for d in rows.values() if d["decision"] == "superseded"]
    assert lost["memory"] == "tracker" and lost["by"] == key, rows
    # The positive control of the refusal: a pair of one text is no question (the same drain without B's difference).
    ta.set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Issue 851", "body": "B correction.", "evidence": ["a2"]},
        {"class": "domain", "topic": "fix-note", "title": "Issue 851 fixed", "body": "B correction.", "evidence": ["b1"],
         "merge_target": "Issue 851"}])
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-01-03").returncode == 0


def test_d1_keep_both_and_drop_leave_no_claim_unreported(tmp: str) -> None:
    drain, claims_dir, out = same_run_pair(tmp)
    key = "alpha/domain:tracker#Issue 851@b1"
    proc = ta.run_assemble(drain, claims_dir, out, "--collision-decisions", ta.decisions_file(tmp, {key: "keep-both"}))
    assert proc.returncode == 0, proc.stderr
    text = ta.read(ta.dom(out, "alpha", "domain", "tracker.md"))
    assert "A new lesson." in text and "B correction." in text, text
    drain, claims_dir, out = same_run_pair(os.path.join(tmp, "drop"))
    proc = ta.run_assemble(drain, claims_dir, out, "--collision-decisions", ta.decisions_file(tmp, {key: "drop"}))
    assert proc.returncode == 0, proc.stderr
    text = ta.read(ta.dom(out, "alpha", "domain", "tracker.md"))
    assert "A new lesson." in text and "B correction." not in text, text
    assert [d["memory"] for d in json.loads(ta.read(ta.report_path(out)))["collision_decisions"]
            if d["key"] == key] == ["fix-note"]


def test_d2_a_description_follows_a_heading_the_file_holds(tmp: str) -> None:
    """j481 D2 (F1): the description was the first claim's title whether or not that heading stood. A retire claim
    filed first in a part that does not hold its section gave the part the cue 'Retire B'. A heading that stands
    keeps the description it had; a slice no claim touches is not rewritten."""
    big = "x " * 800
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "solution", "topic": "big", "title": "A", "body": big, "evidence": ["h1"]},
        {"class": "solution", "topic": "big", "title": "B", "body": big, "evidence": ["h2"]},
        {"class": "solution", "topic": "calm", "title": "First", "body": "One.", "evidence": ["h1"]},
        {"class": "solution", "topic": "calm", "title": "Second", "body": "Two.", "evidence": ["h1"]}])})
    assert ta.run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    calm = ta.proj(out, "alpha", "solution", "calm.md")
    calm_before = ta.read(calm)
    ta.set_claims(claims_dir, "alpha", [ta.retire("B", topic="big"),
                                        {"class": "solution", "topic": "big", "title": "N", "body": "new", "evidence": ["h1"]}])
    proc = ta.run_assemble(drain, claims_dir, out, "--budget", "500", "--stamp", "2026-01-02")
    assert proc.returncode == 0, proc.stderr
    first = ta.proj(out, "alpha", "solution", "big.md")
    assert "## Retire B" not in ta.read(first) and description_of(first) == "A", description_of(first)
    assert ta.read(calm) == calm_before, "an untouched multi-section slice is byte for byte what it was"
    ta.set_claims(claims_dir, "alpha", [{"class": "solution", "topic": "calm", "title": "Third", "body": "Three.", "evidence": ["h1"]}])
    assert ta.run_assemble(drain, claims_dir, out, "--budget", "500", "--stamp", "2026-01-03").returncode == 0
    assert description_of(calm) == "Third", "a heading that stands is the description, as before"


def test_d3_the_predecessor_of_a_same_run_correction_is_reported_not_written_back(tmp: str) -> None:
    """j481 D3 (F2): memory `grow` still carries the text of 'Heading H'; memory `fix` corrects that section in this
    drain. The pre-pass read the old text as standing, the writer put it in part 1 and the correction in part 2, and
    the corrected text was back in the corpus. It is not written and the report names both memories."""
    old = "h " * 850
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    directory = ta.dom(out, "alpha", "domain")
    os.makedirs(directory)
    for name, sections in (("grow.md", [("Big", "y " * 20)]), ("grow-2.md", [("Heading H", old.strip())])):
        with open(os.path.join(directory, name), "w", encoding="utf-8") as fh:
            fh.write("---\nrole: alpha\nclass: domain\ndescription: x\ntier: 2\nknowledge_scope: full\ntopic: grow\n"
                     "origin:\n  - agent: unresolved\n    host: unknown\nderived_from:\n  - h1\n---\n\n"
                     + "\n\n".join(f"## {h}\n\n{t}" for h, t in sections) + "\n")
    ta.set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "grow", "title": "Heading H", "body": old, "evidence": ["h1"]},
        {"class": "domain", "topic": "fix", "title": "Heading H, corrected", "body": "Corrected. " * 150,
         "evidence": ["h2"], "merge_target": "Heading H"}])
    proc = ta.run_assemble(drain, claims_dir, out, "--budget", "500")
    assert proc.returncode == 0, proc.stderr
    everything = "".join(ta.read(os.path.join(directory, n)) for n in os.listdir(directory))
    assert "## Heading H\n" not in everything and "Heading H (2)" not in everything and "collisions:" not in everything, everything
    assert "## Heading H, corrected" in everything
    (note,) = json.loads(ta.read(ta.report_path(out)))["superseded_harvests"]
    assert "'grow'" in note and "'fix'" in note, note


def write_part(directory: str, name: str, sections: list[tuple[str, str]], topic: str = "grow") -> None:
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, name), "w", encoding="utf-8") as fh:
        fh.write(f"---\nrole: alpha\nclass: domain\ndescription: x\ntier: 2\nknowledge_scope: full\ntopic: {topic}\n"
                 "origin:\n  - agent: unresolved\n    host: unknown\nderived_from:\n  - h1\n---\n\n"
                 + "\n\n".join(f"## {h}\n\n{t}" for h, t in sections) + "\n")


def test_d3_a_correction_replaces_the_kept_both_siblings_so_their_text_is_a_predecessor_too(tmp: str) -> None:
    """The consolidation a merge_target does retires 'X (2)' with 'X': a memory whose text is the sibling's is the
    correction's predecessor as much as the one whose text is 'X'."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    write_part(ta.dom(out, "alpha", "domain"), "grow.md", [("Heading H", "One."), ("Heading H (2)", "Two.")])
    ta.set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "grow", "title": "Heading H", "body": "Two.", "evidence": ["h1"]},
        {"class": "domain", "topic": "fix", "title": "Heading H, corrected", "body": "Corrected text.", "evidence": ["h2"],
         "merge_target": "Heading H"}])
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    text = ta.read(ta.dom(out, "alpha", "domain", "grow.md"))
    assert "Two." not in text and "Corrected text." in text, text
    assert len(json.loads(ta.read(ta.report_path(out)))["superseded_harvests"]) == 1


def test_d4_a_merge_target_two_parts_of_one_topic_hold_is_ambiguous(tmp: str) -> None:
    """j481 D4 (F2): the part a correction is written into is split_by_budget's grouping, not the target's; with the
    heading in two parts it replaced one copy and the other stood. Refused like a heading two topics hold, nothing
    written. Chosen over retiring the other copy with the correction: which copy is the true predecessor is the
    author's to say, and a silent retire of the part the claim did not land in is the loss the run is refused for."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [])})
    directory = ta.dom(out, "alpha", "domain")
    os.makedirs(directory)
    for name, text in (("grow.md", "First text."), ("grow-2.md", "Second text.")):
        with open(os.path.join(directory, name), "w", encoding="utf-8") as fh:
            fh.write("---\nrole: alpha\nclass: domain\ndescription: x\ntier: 2\nknowledge_scope: full\ntopic: grow\n"
                     "origin:\n  - agent: unresolved\n    host: unknown\nderived_from:\n  - h1\n---\n\n"
                     f"## Heading H\n\n{text}\n")
    ta.set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "fix", "title": "Heading H, corrected", "body": "Corrected text.", "evidence": ["h2"],
         "merge_target": "Heading H"}])
    before = tree_of(out)
    proc = ta.run_assemble(drain, claims_dir, out, "--budget", "500")
    assert proc.returncode == 1 and "MERGE TARGET AMBIGUOUS" in proc.stderr and "grow-2.md" in proc.stderr, (proc.returncode, proc.stderr)
    assert tree_of(out) == before, "a refused drain writes nothing"
    # The positive control: with one copy the same correction is applied.
    os.remove(os.path.join(directory, "grow-2.md"))
    assert ta.run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    assert "Corrected text." in ta.read(os.path.join(directory, "grow.md"))
    # The claim of the topic itself (its parts are one topic's, whichever part it lands in).
    write_part(directory, "grow.md", [("Heading H", "First text.")])
    write_part(directory, "grow-2.md", [("Heading H", "Second text.")])
    ta.set_claims(claims_dir, "alpha", [{"class": "domain", "topic": "grow", "title": "Heading H, corrected",
                                         "body": "Corrected text.", "evidence": ["h2"], "merge_target": "Heading H"}])
    proc = ta.run_assemble(drain, claims_dir, out, "--budget", "500")
    assert proc.returncode == 1 and "MERGE TARGET AMBIGUOUS" in proc.stderr, (proc.returncode, proc.stderr)


FOOTER = "*Observed 2026-10-20 (architect-cto)*"


def test_j485_a_body_that_carries_its_own_observed_footer_gets_one_footer(tmp: str) -> None:
    """j485: claim_block appended the claim's footer without looking at the body's, so a memory copied from a slice
    (or a correction memory) ended in two identical lines. The claim's footer is the only one when it has observed_at,
    and its date wins; two footers in the body make one; without observed_at the body's last footer stays, once;
    only a footer at the very end is touched."""
    from assembler.slices import claim_block
    base = {"topic": "t", "title": "T", "evidence": ["h1"], "_role": "architect-cto"}
    block = lambda body, **extra: claim_block({**base, "body": body, **extra})  # noqa: E731 — the rendering under test
    assert block("Text.", observed_at="2026-10-25") == "## T\n\nText.\n\n*Observed 2026-10-25 (architect-cto)*\n", "the control: no footer in the body"
    assert block(f"Text.\n\n{FOOTER}", observed_at="2026-10-25") == "## T\n\nText.\n\n*Observed 2026-10-25 (architect-cto)*\n"
    assert block(f"Text.\n\n{FOOTER}\n\n*Observed 2026-10-21 (architect-cto)*", observed_at="2026-10-20") \
        == "## T\n\nText.\n\n*Observed 2026-10-20 (architect-cto)*\n"
    assert block(f"Text.\n\n{FOOTER}") == f"## T\n\nText.\n\n{FOOTER}\n", "no observed_at: the body's footer, once"
    assert block(f"Text.\n\n*Observed 2026-10-19 (architect-cto)*\n\n{FOOTER}") == f"## T\n\nText.\n\n{FOOTER}\n", "the last of the body's"
    assert block("Text.") == "## T\n\nText.\n", "no footer anywhere: nothing added"
    prose = f"On 2026-10-20 it was Observed 2026-10-20 (x) in the logs.\n\n{FOOTER}\n\nMore prose, Observed 2026-10-19."
    assert block(prose, observed_at="2026-10-25") == f"## T\n\n{prose}\n\n*Observed 2026-10-25 (architect-cto)*\n", "prose stays"


def test_j485_a_slice_re_rendered_from_a_body_with_its_footer_carries_one(tmp: str) -> None:
    """The section a drain wrote twice-footed is re-rendered from its claim with one footer (a fixture of the
    correction memories' shape), and the same drain again is a no-op."""
    body = f"The correction authorizes the send.\n\n{FOOTER}"
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "workflow", "topic": "correction-x", "title": "Correction X", "body": body, "evidence": ["h1"],
         "observed_at": "2026-10-20"}])})
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    text = ta.read(ta.proj(out, "alpha", "workflow.md"))
    assert text.count("*Observed 2026-10-20") == 1, text
    first = tree_of(out)
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0 and tree_of(out) == first


def test_j88_a_run_writes_only_into_the_fabric_and_working_copy_it_names(tmp: str) -> None:
    """Every root a session can export, and the directory the command runs in, names another tree (a source
    account's checkout, in the incident): the run still writes into --fabric and --working-copy alone. Before the
    fix an exported AGENT_FABRIC_OPERATOR outranked --fabric for the domain and shared slices. Not covered, by
    design (ADR-050 rule 8): the reads-state file, which lives in the login's state directory, never a tree;
    isolated_state points that at a scratch directory, so HOME is not aimed at the decoy."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "domain", "topic": "t", "title": "D", "body": "Domain text.", "evidence": ["h1"]},
        {"class": "solution", "topic": "t", "title": "S", "body": "Solution text.", "evidence": ["h1"]},
    ])})
    elsewhere = os.path.join(tmp, "elsewhere")
    os.makedirs(os.path.join(elsewhere, "memory", "domains"))
    os.makedirs(os.path.join(elsewhere, ".agent-fabric", "memory"))
    for sub in ("identities", "projects", "policies", "runtime"):
        if os.path.isdir(os.path.join(out, sub)):
            shutil.copytree(os.path.join(out, sub), os.path.join(elsewhere, sub))

    def tree(root: str) -> dict[str, bytes]:
        found = {}
        for dirpath, _dirs, names in os.walk(root):
            for name in names:
                with open(os.path.join(dirpath, name), "rb") as fh:
                    found[os.path.join(dirpath, name)] = fh.read()
        return found

    before = tree(elsewhere)
    env = {**os.environ, "AGENT_FABRIC_ROOT": elsewhere, "AGENT_FABRIC_OPERATOR": elsewhere,
           "AGENT_FABRIC_WORKING_COPY": elsewhere}
    wc = ta.working_copy(out)
    os.makedirs(os.path.join(wc, ".agent-fabric"), exist_ok=True)
    proc = subprocess.run(
        [sys.executable, ta.ASSEMBLE, "--claims", claims_dir, "--drain", drain, "--fabric", out,
         "--project", ta.PROJECT, "--working-copy", wc, "--stamp", "2026-01-01"],
        capture_output=True, text=True, env=env, cwd=elsewhere)
    assert proc.returncode == 0, proc.stderr
    # The positive control: the run did write, and into the trees it named.
    assert os.path.exists(ta.dom(out, "alpha", "domain.md")), "the domain slice is not in --fabric"
    assert os.path.exists(ta.proj(out, "alpha", "solution.md")), "the project slice is not in --working-copy"
    assert tree(elsewhere) == before, sorted(set(tree(elsewhere)) ^ set(before)) or "a file there changed"


def test_j112_every_link_and_references_topic_that_resolves_to_no_slice_is_reported(tmp: str) -> None:
    """A `[[link]]` or References topic names a slice by its file name. One that names a memory the harvest skipped
    (undrained), a slice only another corpus holds (a field slice linking a project's), or nothing, is listed in the
    report and said in the run's summary; a link in a code span or a fence is an example and is not read. Reported, never
    rewritten: the slice carries the text as the memory wrote it."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "solution", "topic": "here", "title": "Here", "evidence": ["h1"],
         "body": "Good [[here]] and [[unwritten-note]] and [[no-such-memory]] and `[[in-a-span]]` and ``[[in-a-double]]``.\n\n"
                 "```\n[[in-a-fence]]\n```\n\nPress the ` key.\n\nReal [[lone-dead]] and `x`.\n\n  ```\n[[in-indent-fence]]\n  ```\n[[after-fence-dead]]\n",
         # What the harvest derives from the body: it cites every [[x]], code or not (harvest_memory.WIKILINK_RE).
         "citations": {"memories": ["in-a-span", "in-a-fence", "in-indent-fence", "unwritten-note"]}},
        {"class": "solution", "topic": "cited", "title": "Cited", "evidence": ["h1"], "body": "Text.",
         "citations": {"memories": ["mispelled-topic", "here"], "adrs": ["ADR-998"]}},
        {"class": "domain", "topic": "field", "title": "Field", "evidence": ["h1"], "body": "Reaches [[here]] and [[field]]."},
    ])})
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"host": "hostA", "next_watermark": 1, "counts": {}, "skipped_no_roles_class": ["unwritten-note.md"]}, fh)
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(ta.read(os.path.join(ta.working_copy(out), ".agent-fabric", "memory", "last-drain-report.json")))
    found = sorted((r["slice"].rsplit("/", 1)[1], r["heading"], r["target"], r["why"], r["in"]) for r in report["unresolved_links"])
    assert found == [
        ("cited.md", "Cited", "ADR-998", "no such record", "references"),
        ("cited.md", "Cited", "mispelled-topic", "no such topic", "references"),
        ("domain.md", "Field", "here", "other corpus", "link"),
        ("here.md", "Here", "after-fence-dead", "no such topic", "link"),
        ("here.md", "Here", "lone-dead", "no such topic", "link"),
        ("here.md", "Here", "no-such-memory", "no such topic", "link"),
        ("here.md", "Here", "unwritten-note", "undrained", "link"),
    ], found
    for line in ("UNRESOLVED LINKS", "[[unwritten-note]]", "undrained", "[[mispelled-topic]]"):
        assert line in proc.stderr, proc.stderr
    # A decision record is no memory: the drain names it bare, never as a [[link]] to draft.
    assert "ADR-998 (references): no such record" in proc.stderr and "[[ADR-998]]" not in proc.stderr, proc.stderr
    assert "in-a-span" not in proc.stderr and "in-a-fence" not in proc.stderr and "in-a-double" not in proc.stderr \
        and "in-indent-fence" not in proc.stderr
    # The positive control: a link that does resolve is not listed.
    assert "[[here]] and [[unwritten-note]]" in ta.read(ta.proj(out, "alpha", "solution", "here.md"))


def test_j209_a_section_named_in_prose_that_its_target_lacks_is_reported_beside_the_links(tmp: str) -> None:
    """"the section X in [[Z]]" is a row of the report's `unresolved_sections` and a line of the run's summary when Z has no
    `### X`; a section it has, one named in a code span and a section of a dead [[Z]] give none (the dead link is the link row).
    Reported, never a failure, never rewritten."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "solution", "topic": "target-slice", "title": "Target", "evidence": ["h1"], # The drain writes a claim's body one level down: `## kept` is the `### kept` section of the slice.
         "body": "## kept\n\nFact."},
        {"class": "solution", "topic": "citing", "title": "Citing", "evidence": ["h1"],
         "body": "The section kept in [[target-slice]], the sections lost and kept in [[target-slice]], `the section coded in [[target-slice]]`, "
                 "the section any in [[no-such-memory]]."},
    ])})
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(ta.read(os.path.join(ta.working_copy(out), ".agent-fabric", "memory", "last-drain-report.json")))
    found = [(r["slice"].rsplit("/", 1)[1], r["heading"], r["target"], r["section"], r["why"]) for r in report["unresolved_sections"]]
    assert found == [("citing.md", "Citing", "target-slice", "lost", "no such section")], found
    assert "UNRESOLVED SECTIONS" in proc.stderr and "the section lost in [[target-slice]]: no such section" in proc.stderr, proc.stderr
    assert "coded" not in proc.stderr.split("UNRESOLVED SECTIONS")[1], proc.stderr
    # The control: the dead target is still the link row.
    assert [r["target"] for r in report["unresolved_links"] if r["slice"].endswith("citing.md")] == ["no-such-memory"], report["unresolved_links"]


def tree_bytes(root: str) -> dict[str, bytes]:
    found = {}
    for dirpath, _dirs, names in os.walk(root):
        found[dirpath + os.sep] = b""  # a directory is an entry: a refused run that only made one is a write
        for name in names:
            with open(os.path.join(dirpath, name), "rb") as fh:
                found[os.path.join(dirpath, name)] = fh.read()
    return found


def test_j207_a_source_accounts_root_named_by_the_environment_is_not_written(tmp: str) -> None:
    """The 2026-10-31 incident: 29 domain slices, and no project slice, landed in a source account's own checkout.
    A source's memory op harvests with AGENT_FABRIC_ROOT naming its checkout; a drain run that inherits that root
    (or an AGENT_FABRIC_OPERATOR naming it) and passes no --fabric took the domain and shared slices there while
    the project slices followed --working-copy. The harvest's own writes are not under test (it
    caches bytecode beside the modules it loads from its checkout); an exported AGENT_FABRIC_OPERATOR is refused before
    the assembly writes; an exported AGENT_FABRIC_ROOT names no tree at all since ADR-045 §5 rule 1 (A 2026-12-31), so a
    run that inherits it writes where it was told and never the source; --fabric on purpose still writes (the control).
    The source and the drain's engine are copies of the code, each run from its own tree."""
    # The source account's checkout: the harvest runs from it, as the source's memory op does.
    source = engine_copy(os.path.join(tmp, "source"), only=("tools/", "runtime/", "identities/schemas/"))
    memory = os.path.join(tmp, "memory")
    os.makedirs(memory)
    with open(os.path.join(memory, "a-fact.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nname: a-fact\ndescription: d\nmetadata:\n  type: reference\n  roles_class: domain\n---\n\n"
                 "A subprocess needs a timeout.\n")
    wc = ta.working_copy(os.path.join(tmp, "drain-tree"))
    os.makedirs(os.path.join(wc, ".agent-fabric", "memory"))
    state = os.path.join(tmp, "state")
    os.makedirs(state)
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    bundle = os.path.join(tmp, "source.tar")
    base_env = {"PATH": os.environ["PATH"], "HOME": home, "AGENT_FABRIC_STATE_DIR": state}
    harvest = subprocess.run(
        [sys.executable, os.path.join(source, "tools", "fabric", "harvest_memory.py"), "--bundle", bundle,
         "--memory", memory, "--working-copy", source, "--role", "architect-cto", "--project", ta.PROJECT,
         "--host", "h1", "--all"],
        capture_output=True, text=True, env={**base_env, "AGENT_FABRIC_ROOT": source}, cwd=source)
    assert harvest.returncode == 0, harvest.stderr
    assert os.path.getsize(bundle) > 0
    source_before, wc_before = tree_bytes(source), tree_bytes(wc)
    assemble = [sys.executable, ta.ASSEMBLE, "--bundle", bundle, "--project", ta.PROJECT, "--working-copy", wc,
                "--stamp", "2026-10-31"]
    leak = "AGENT_FABRIC_OPERATOR"
    proc = subprocess.run(assemble, capture_output=True, text=True, env={**base_env, leak: source}, cwd=tmp)
    assert proc.returncode != 0, f"{leak} naming another tree did not stop the run: {proc.stderr}"
    assert f"{leak} names {source}" in proc.stderr, proc.stderr
    assert tree_bytes(source) == source_before, f"{leak}: a file changed in the source tree"
    assert tree_bytes(wc) == wc_before, f"{leak}: the run wrote before it refused"
    # An inherited AGENT_FABRIC_ROOT naming the source: the drain's engine is the copy it runs from, and its operator
    # the tree --operator names (never the login's clone, which a fixture cannot place). It assembles, and the domain
    # slice is in that operator, not in the source.
    drainer = engine_copy(os.path.join(tmp, "drainer"), only=("tools/", "runtime/", "identities/schemas/"))
    named = os.path.join(tmp, "named")
    shutil.copytree(source, named)
    leak = "AGENT_FABRIC_ROOT"
    inherited = subprocess.run(
        [sys.executable, os.path.join(drainer, "tools", "fabric", "assemble.py"), *assemble[2:], "--operator", named],
        capture_output=True, text=True, env={**base_env, leak: source}, cwd=tmp)
    assert inherited.returncode == 0, inherited.stderr
    assert f"{leak} names" not in inherited.stderr, inherited.stderr
    assert os.path.exists(os.path.join(named, "memory", "domains", "architect-cto", "domain.md")), \
        sorted(set(tree_bytes(named)) - set(tree_bytes(source)))
    assert tree_bytes(source) == source_before, f"{leak}: a file changed in the source tree"
    # The accepted spelling: a root variable that names this very checkout, also through a link, passes the check
    # and fails later, on the unknown project, with that error and not the refusal.
    link = os.path.join(tmp, "checkout-link")
    os.symlink(ta.ROOT, link)
    for spelled in (ta.ROOT, link):
        for leak in ("AGENT_FABRIC_OPERATOR", "AGENT_FABRIC_ROOT"):
            late = subprocess.run([sys.executable, ta.ASSEMBLE, "--bundle", bundle, "--project", "no-such-project",
                                   "--stamp", "2026-10-31"], capture_output=True, text=True,
                                  env={**base_env, leak: spelled}, cwd=tmp)
            assert late.returncode != 0 and "no working copy known" in late.stderr, late.stderr
            assert f"{leak} names" not in late.stderr, late.stderr
    # The positive control: the source tree is writable and the bundle assembles, once a run names the tree.
    ok = subprocess.run([*assemble, "--fabric", source], capture_output=True, text=True,
                        env={**base_env, "AGENT_FABRIC_OPERATOR": source}, cwd=tmp)
    assert ok.returncode == 0, ok.stderr
    assert os.path.exists(os.path.join(source, "memory", "domains", "architect-cto", "domain.md")), \
        sorted(set(tree_bytes(source)) - set(source_before))


def _separate_operator_run(tmp: str, name: str, *flags: str):
    """A drain by command line over a fixture with an engine that keeps no operator/ and an operator apart from it.
    `out` (ta.build's tree, instance data at its top) is the operator; the engine is an empty directory."""
    sub = os.path.join(tmp, name)
    os.makedirs(sub)
    drain, claims_dir, operator = ta.build(sub, {"alpha": ta.claims("alpha", [
        {"class": "domain", "topic": "t", "title": "D", "body": "Domain text.", "evidence": ["h1"]},
        {"class": "solution", "topic": "t", "title": "S", "body": "Solution text.", "evidence": ["h1"]},
        {"class": "domain", "topic": "both", "title": "B", "body": "Shared text.", "evidence": ["h1"], "shared_with": ["beta"]},
    ])})
    engine = os.path.join(sub, "engine")
    os.makedirs(engine)
    wc = ta.working_copy(operator)
    os.makedirs(os.path.join(wc, ".agent-fabric"))
    with open(os.path.join(wc, ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
        json.dump(ta.HYGIENE, fh)
    env = {k: v for k, v in os.environ.items() if k not in ("AGENT_FABRIC_OPERATOR", "AGENT_FABRIC_ROOT")}
    proc = subprocess.run(
        [sys.executable, ta.ASSEMBLE, "--claims", claims_dir, "--drain", drain, "--project", ta.PROJECT,
         "--working-copy", wc, "--stamp", "2026-01-01", *flags],
        capture_output=True, text=True, env=env, cwd=sub)
    return proc, engine, operator


def test_j216_a_drain_names_an_operator_tree_apart_from_the_engine(tmp: str) -> None:
    """ADR-045 step D: the engine keeps no operator/, the corpus is another repository. --operator names it beside
    --fabric (the engine): the domain slice and the report land in the operator's tree, the engine is not written, and the
    report has the keys a drain with both in one tree has (j215's)."""
    base = os.path.join(tmp, "oneTree")
    os.makedirs(base)
    drain, claims_dir, out = ta.build(base, {"alpha": ta.claims("alpha", [
        {"class": "domain", "topic": "t", "title": "D", "body": "Domain text.", "evidence": ["h1"]},
        {"class": "solution", "topic": "t", "title": "S", "body": "Solution text.", "evidence": ["h1"]},
    ])})
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    with open(os.path.join(ta.working_copy(out), ".agent-fabric", "memory", "last-drain-report.json"), encoding="utf-8") as fh:
        baseline_keys = sorted(json.load(fh))
    proc, engine, operator = _separate_operator_run(tmp, "apart", "--fabric", os.path.join(tmp, "apart", "engine"),
                                                    "--operator", os.path.join(tmp, "apart", "roles"))
    assert proc.returncode == 0, proc.stderr
    assert os.path.exists(ta.dom(operator, "alpha", "domain.md")), "the domain slice is not in the operator tree"
    assert os.path.exists(ta.proj(operator, "alpha", "solution.md"))
    assert os.path.isdir(os.path.join(operator, "memory", "shared")), "no shared slice in the operator tree"
    assert tree_bytes(engine) == {engine + os.sep: b""}, sorted(tree_bytes(engine))   # the empty directory the fixture made
    reports = [os.path.join(dp, n) for dp, _d, ns in os.walk(operator) for n in ns if n == "last-drain-report.json"]
    assert len(reports) == 1, "the report is not in the operator tree"
    with open(reports[0], encoding="utf-8") as fh:
        assert sorted(json.load(fh)) == baseline_keys


def test_j216_an_exported_operator_stays_refused_unless_the_run_names_it(tmp: str) -> None:
    """What intake's refusal guards (2026-10-31): domain and shared slices going to a tree the run did not name. An
    exported AGENT_FABRIC_OPERATOR naming another tree still stops a run with no --fabric and no --operator, before it
    writes; --operator naming it is the on-purpose spelling, and the login's own operator clone is no foreign tree (not exercised here: the clone is found through the password
    database, never $HOME, so a fixture cannot place one)."""
    sub = os.path.join(tmp, "refuse")
    os.makedirs(sub)
    drain, claims_dir, operator = ta.build(sub, {"alpha": ta.claims("alpha", [
        {"class": "domain", "topic": "t", "title": "D", "body": "Domain text.", "evidence": ["h1"]}])})
    wc = ta.working_copy(operator)
    os.makedirs(os.path.join(wc, ".agent-fabric", "memory"))
    cmd = [sys.executable, ta.ASSEMBLE, "--claims", claims_dir, "--drain", drain, "--project", ta.PROJECT,
           "--working-copy", wc, "--stamp", "2026-01-01"]
    env = {k: v for k, v in os.environ.items() if k not in ("AGENT_FABRIC_OPERATOR", "AGENT_FABRIC_ROOT")}
    before = tree_bytes(operator)
    refused = subprocess.run(cmd, capture_output=True, text=True, env={**env, "AGENT_FABRIC_OPERATOR": operator}, cwd=sub)
    assert refused.returncode != 0 and f"AGENT_FABRIC_OPERATOR names {operator}" in refused.stderr, refused.stderr
    assert f"pass --operator {operator}" in refused.stderr, refused.stderr
    assert tree_bytes(operator) == before, "the run wrote before it refused"
    notdir = subprocess.run([*cmd, "--operator", os.path.join(sub, "nope")], capture_output=True, text=True, env=env, cwd=sub)
    assert notdir.returncode != 0 and "is not a directory" in notdir.stderr, notdir.stderr
    # --operator names it: past the refusal (the run then fails or not on its own terms, never with the refusal).
    named = subprocess.run([*cmd, "--operator", operator], capture_output=True, text=True,
                           env={**env, "AGENT_FABRIC_OPERATOR": operator}, cwd=sub)
    assert "names" not in named.stderr or "AGENT_FABRIC_OPERATOR names" not in named.stderr, named.stderr
    assert os.path.exists(ta.dom(operator, "alpha", "domain.md")), named.stderr


def test_j216_the_login_clone_is_the_operator_only_when_the_engine_keeps_none(tmp: str) -> None:
    """After step D (engine without operator/) the login's own operator clone is the default operator and an exported
    variable naming it passes the refusal; while the engine keeps operator/ it is neither (the run it formerly refused
    would write domain and shared slices into a second tree). Another tree is refused either way. In process: the clone
    is found through the password database, which a subprocess cannot be pointed away from."""
    import argparse
    from unittest import mock
    from assembler import intake
    from instance_fixtures import login_home_at, split_fabric
    roots = intake.layout.roots
    engine, home, clone = split_fabric(tmp, {})
    kept = os.path.join(tmp, "kept-engine")
    os.makedirs(os.path.join(kept, "operator"))
    foreign = os.path.join(tmp, "foreign")
    os.makedirs(foreign)
    saved_root = intake.layout.FABRIC_ROOT

    def run(root: str, exported: str | None):
        env = {k: v for k, v in os.environ.items() if k not in ("AGENT_FABRIC_OPERATOR", "AGENT_FABRIC_ROOT")}
        if exported:
            env["AGENT_FABRIC_OPERATOR"] = exported
        with login_home_at(roots, home), mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(roots, "code_root", lambda: root):
            intake.layout.FABRIC_ROOT = root
            try:
                intake.refuse_foreign_root()
                refused = False
            except SystemExit:
                refused = True
            if not refused:
                try:
                    intake.open_layout(argparse.Namespace(fabric=None, operator=None, project="agent-fabric", working_copy=[], checkouts={}))
                except SystemExit:
                    pass   # the fixture has no registry; the operator is set before the project is looked up
            return refused, os.environ.get("AGENT_FABRIC_OPERATOR")

    try:
        assert run(engine, None) == (False, clone), "step D: the login's clone is not the default operator"
        assert run(engine, clone) == (False, clone), "step D: the exported own clone was refused"
        assert run(engine, foreign)[0], "step D: another tree was accepted"
        assert run(kept, None) == (False, None), "operator/ in the engine: a fallback to the clone"
        assert run(kept, clone)[0], "operator/ in the engine: the exported own clone was accepted"
    finally:
        intake.layout.FABRIC_ROOT = saved_root


def main() -> int:
    cases = [
        test_an_owner_named_only_in_shared_with_gets_its_index,
        test_a_project_collision_is_reported_relative_to_the_working_copy,
        test_a_retire_beside_a_flat_file_clips_the_siblings_new_cue,
        test_a_carried_copy_dropped_clips_the_carried_files_new_cue,
        test_the_command_runs_in_isolated_mode,
        test_d1_two_claims_writing_one_heading_stop_the_drain_and_the_owner_decides,
        test_d1_keep_both_and_drop_leave_no_claim_unreported,
        test_d2_a_description_follows_a_heading_the_file_holds,
        test_d3_the_predecessor_of_a_same_run_correction_is_reported_not_written_back,
        test_d3_a_correction_replaces_the_kept_both_siblings_so_their_text_is_a_predecessor_too,
        test_d4_a_merge_target_two_parts_of_one_topic_hold_is_ambiguous,
        test_j485_a_body_that_carries_its_own_observed_footer_gets_one_footer,
        test_j485_a_slice_re_rendered_from_a_body_with_its_footer_carries_one,
        test_j88_a_run_writes_only_into_the_fabric_and_working_copy_it_names,
        test_j216_a_drain_names_an_operator_tree_apart_from_the_engine,
        test_j216_an_exported_operator_stays_refused_unless_the_run_names_it,
        test_j216_the_login_clone_is_the_operator_only_when_the_engine_keeps_none,
        test_j209_a_section_named_in_prose_that_its_target_lacks_is_reported_beside_the_links,
        test_j207_a_source_accounts_root_named_by_the_environment_is_not_written,
        test_j112_every_link_and_references_topic_that_resolves_to_no_slice_is_reported,
    ]
    # Cases run because they are listed, so one written and not listed
    # would pass forever unrun (test_assemble.py's registry rule).
    declared = {name for name, obj in globals().items() if name.startswith("test_") and callable(obj)}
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
