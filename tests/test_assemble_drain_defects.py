#!/usr/bin/env python3
"""Four defects of the 2026-11-08 drain in tools/fabric/assemble.py (j120): a resolving anchor lost to one that does not
resolve, a `[[link]]` in a code span cited, a description read two ways, and a claim of a role the project's
taxonomy does not bind (since j227: re-homed for fabric-coordinator, refused for any other role). One case per defect with the control that shows the fixture could see it; the fixtures are
test_assemble.py's own, imported.

Stdlib only; runnable as `python3 test_assemble_drain_defects.py`.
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
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "fabric"))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()


def bind(out: str, *roles: str) -> None:
    """The demo project's taxonomy binds exactly `roles`."""
    os.makedirs(os.path.join(ta.working_copy(out), ".agent-fabric"), exist_ok=True)
    with open(os.path.join(ta.working_copy(out), ".agent-fabric", "taxonomy.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "project": ta.PROJECT, "roles": [{"id": r} for r in roles]}, fh)


def report(out: str) -> dict:
    return json.loads(ta.read(ta.report_path(out)))


COORD = "fabric-coordinator"
WF = {"class": "workflow", "topic": "w", "title": "T", "body": "The body.", "evidence": ["h1"], "observed_at": "2026-11-01"}


def fabric_proj(out: str, role: str, *rest: str) -> str:
    """The control plane's own project corpus in the throwaway fabric root."""
    return os.path.join(out, ".agent-fabric", "memory", role, *rest)


def test_a_coordinator_claim_of_a_project_that_does_not_bind_it_lands_in_the_control_plane(tmp: str) -> None:
    """Drain of 2026-11-08, replayed: fabric-coordinator workflow claims drained with --project of a project that binds
    other roles. Not admitted there; filed under the control plane's own project memory, and the report counts and
    names each. The bound role's claim and the coordinator's domain claim are untouched (controls)."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [
        {**WF, "topic": "moved", "title": "Moved", "evidence": ["h2"]},
        {"class": "domain", "topic": "field", "title": "F", "body": "Field knowledge.", "evidence": ["h2"]}])})
    ta.with_agents(drain, {"h1": "dev-01", "h2": "dev-02"})
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert os.path.isfile(ta.proj(out, "alpha", "workflow.md")), "positive control: the bound role's slice is written"
    assert os.path.isfile(ta.dom(out, COORD, "domain.md")), "a domain slice belongs to the fabric, not to the project's roles"
    assert os.path.isfile(fabric_proj(out, COORD, "workflow.md")), "re-homed: " + str(sorted(ta.tree(out)))
    assert "Moved" in ta.read(fabric_proj(out, COORD, "workflow.md"))
    assert os.path.isfile(fabric_proj(out, COORD, "INDEX.md")), "the re-homed role is indexed where it was written"
    assert not os.path.exists(ta.proj(out, COORD, "workflow.md")) and "Moved" not in ta.read(ta.proj(out, COORD, "INDEX.md")), \
        "no project slice of the unbound role, and its index names none (it leaves the domain slice out too): " + str(sorted(ta.tree(out)))
    rep = report(out)
    assert rep["rehomed"] == [{"slice": f"{COORD}/workflow:moved", "role": COORD, "class": "workflow", "topic": "moved", "title": "Moved",
                               "from_project": ta.PROJECT, "to_project": "agent-fabric", "source": ["dev-02@hostA"]}], rep["rehomed"]
    assert any(f.endswith(f"{COORD}/workflow.md") for f in rep["rehomed_files"]), rep["rehomed_files"]
    assert rep["roles"] == ["alpha", COORD] and rep["held_back"] == [], (rep["roles"], rep["held_back"])
    assert f"{COORD}/workflow:moved" in proc.stderr and "RE-HOMED (1" in proc.stderr, proc.stderr
    # Control: bound, the same claim is the project's and nothing is re-homed.
    bind(out, "alpha", COORD)
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02")
    assert proc.returncode == 0, proc.stderr
    assert os.path.isfile(ta.proj(out, COORD, "workflow.md")), "bound now: written in the project"
    assert report(out)["rehomed"] == [], report(out)["rehomed"]


def test_a_slice_the_rehome_pass_moves_keeps_its_review_clock_in_the_control_planes_scope(tmp: str) -> None:
    """The re-home pass splits the control plane's flat `workflow.md` into `workflow/<topic>.md` as a drain does, but its moves
    were never handed to the horizon re-key: the state's agent-fabric scope kept the old key and the moved section's first-seen
    date restarted when the control plane itself was next drained (follow-up of the drain's own re-key, j259). The project's own
    pass refusing afterwards (a collision the owner decides) must not lose it: the rerun finds the slice already moved. The
    drained project's own scope, holding a key of the same spelling, is no part of it."""
    first = {**WF, "topic": "moved", "title": "Moved", "body": "One.", "evidence": ["h2"], "observed_at": "2026-09-18"}
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [first])})
    ta.with_agents(drain, {"h1": "dev-01", "h2": "dev-02"})
    bind(out, "alpha")
    state = os.path.join(tmp, "state", "memory-drain-reads.json")
    assert ta.run_assemble(drain, claims_dir, out, "--reads-state", state).returncode == 0
    old_key = f".agent-fabric/memory/{COORD}/workflow.md#Moved"
    # The control plane's own corpus was watched by an earlier drain of agent-fabric itself: the scope the pass must re-key.
    with open(state, encoding="utf-8") as fh:
        doc = json.load(fh)
    doc["projects"]["agent-fabric"] = {"seen": {old_key: "2026-01-01"}, "reads": {old_key: "2026-01-05"}}
    doc["projects"][ta.PROJECT]["seen"][old_key] = "2026-01-03"       # a project that once bound the role: not the pass's to re-key
    with open(state, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    colliding = {**WF, "body": "Another body under the same heading."}
    drain, claims_dir, _ = ta.build(os.path.join(tmp, "two"), {"alpha": ta.claims("alpha", [colliding]), COORD: ta.claims(COORD, [
        first, {**WF, "topic": "second", "title": "Second", "body": "Two.", "evidence": ["h2"]},
        {**WF, "topic": "third", "title": "Third", "body": "Three.", "evidence": ["h2"]}])})
    proc = ta.run_assemble(drain, claims_dir, out, "--reads-state", state, "--stamp", "2026-02-02")
    assert proc.returncode == 1, "positive control: the project's own pass refuses the collision: " + proc.stderr
    assert os.path.isfile(fabric_proj(out, COORD, "workflow", "moved.md")) and not os.path.exists(fabric_proj(out, COORD, "workflow.md")), \
        "positive control: the pass moved the slice: " + str(sorted(ta.tree(out)))
    new_key = f".agent-fabric/memory/{COORD}/workflow/moved.md#Moved"

    def check(drained_keeps_its_key: bool) -> None:
        scopes = json.load(open(state, encoding="utf-8"))["projects"]
        scope = scopes["agent-fabric"]
        assert scope["seen"].get(new_key) == "2026-01-01" and old_key not in scope["seen"], scope
        assert scope["reads"].get(new_key) == "2026-01-05", scope
        # A finished drain prunes the keys of its own corpus that no section has; the refused one wrote no prune.
        assert scopes[ta.PROJECT]["seen"].get(old_key) == ("2026-01-03" if drained_keeps_its_key else None), scopes[ta.PROJECT]
        assert new_key not in scopes[ta.PROJECT]["seen"], scopes[ta.PROJECT]
    check(True)
    proc = ta.run_assemble(drain, claims_dir, out, "--reads-state", state, "--stamp", "2026-02-02", *ta.keep_both(tmp, "alpha/workflow:w#T"))
    assert proc.returncode == 0, proc.stderr
    check(False)


def test_the_control_planes_record_of_a_rehome_pass_drops_a_writer_key_whose_section_is_gone(tmp: str) -> None:
    """ADR-050 rule 3 at the re-home merge: a writer key whose file the control plane lacks, or whose heading its file no
    longer holds, is pruned there too (the same two checks as the project's own report)."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [{**WF, "topic": "moved", "title": "Moved", "evidence": ["h2"]}])})
    ta.with_agents(drain, {"h1": "dev-01", "h2": "dev-02"})
    bind(out, "alpha")
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    path = os.path.join(out, ".agent-fabric", "memory", "last-drain-report.json")
    rep = dict(json.loads(ta.read(path)), section_writers=fabric_writers(out))
    live = f".agent-fabric/memory/{COORD}/workflow.md"
    writer = {"agent": "dev-02", "host": "hostA", "observed": "2026-09-18"}
    assert f"{live}#Moved" in rep["section_writers"], "the control: the re-homed section is recorded"
    rep["section_writers"].update({f"{live}#Lost heading": writer, f".agent-fabric/memory/{COORD}/workflow/gone.md#Gone": writer})
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(rep, fh)
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    keys = set(fabric_writers(out))
    assert f"{live}#Moved" in keys and f"{live}#Lost heading" not in keys and f".agent-fabric/memory/{COORD}/workflow/gone.md#Gone" not in keys, keys


def test_a_rehomed_claim_is_screened_by_the_control_planes_hygiene_view(tmp: str) -> None:
    """The claim leaves the project's pass, so the project's own-name allowance does not follow it: a name the project
    keeps to itself (scope "others") stays in its bound role's slice and is redacted in the re-homed one; and the pass
    over the project afterwards is judged by the project's view again, not the control plane's."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [{**WF, "body": "The acme habit."}]), COORD: ta.claims(COORD, [
        {**WF, "topic": "moved", "body": "The acme habit.", "evidence": ["h2"]}])})
    bind(out, "alpha")
    with open(os.path.join(ta.working_copy(out), ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
        json.dump({"patterns": [{"pattern": "\\bacme\\b", "flags": "i", "label": "own name", "scope": "others"}]}, fh)
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "acme" in ta.read(ta.proj(out, "alpha", "workflow.md")), "control: the project's own slice keeps its own name"
    assert "acme" not in ta.read(fabric_proj(out, COORD, "workflow.md")), "the control plane's view bans it"


def test_a_rehomed_claim_carries_its_projects_own_scope_names_into_the_control_plane(tmp: str) -> None:
    """A name the drained project marks "scope": "own" is withheld in that project's slices, and a claim re-homed from it into
    agent-fabric's memory takes the ban along (fabric-coordinator, 2026-11-26, j1012): the control plane's view alone, which skips another
    project's "own" entries, let it through unredacted. Control: the bound role's slice is redacted too, so the fixture's
    entry is live; a name the project did not list stays in both."""
    body = "The acme habit, and the plain habit."
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [{**WF, "body": body}]), COORD: ta.claims(COORD, [
        {**WF, "topic": "moved", "body": body, "evidence": ["h2"]}])})
    bind(out, "alpha")
    with open(os.path.join(ta.working_copy(out), ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
        json.dump({"patterns": [{"pattern": "\\bacme\\b", "flags": "i", "label": "own place", "scope": "own"}]}, fh)
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "acme" not in ta.read(ta.proj(out, "alpha", "workflow.md")), "control: the project's own slice withholds its own name"
    assert "plain habit" in ta.read(ta.proj(out, "alpha", "workflow.md"))
    rehomed = ta.read(fabric_proj(out, COORD, "workflow.md"))
    assert "acme" not in rehomed, "the re-homed slice carries the ban: " + rehomed
    assert "plain habit" in rehomed


def test_the_carried_scope_names_are_not_applied_to_the_control_planes_own_sections(tmp: str) -> None:
    """The ban a re-homed claim carries is the claim's: a section the control plane already holds in the same slice file, naming a
    word that is the drained project's "own" name, keeps it when the claim is written beside it. Control: the claim's own
    text naming it is redacted in the same pass (the ban is live), and the file holds both sections."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [
        {**WF, "topic": "w", "title": "Fabric note", "body": "The acme deployment, in the fabric's own words.", "evidence": ["h2"]}])})
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "acme" in ta.read(fabric_proj(out, COORD, "workflow.md")), "setup: nothing bans it yet"
    with open(os.path.join(ta.working_copy(out), ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
        json.dump({"patterns": [{"pattern": "\\bacme\\b", "flags": "i", "label": "own place", "scope": "own"}]}, fh)
    with open(os.path.join(claims_dir, f"{COORD}.json"), "w", encoding="utf-8") as fh:
        json.dump(ta.claims(COORD, [{**WF, "topic": "w", "title": "Rehomed", "body": "The acme habit.", "citations": {"adrs": ["acme-ADR-1"]}, "evidence": ["h2"]}]), fh)
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02")
    assert proc.returncode == 0, proc.stderr
    text = ta.read(fabric_proj(out, COORD, "workflow.md"))
    assert "## Rehomed" in text and "## Fabric note" in text, text
    assert "The acme deployment, in the fabric's own words." in text, "the control plane's own section is not the claim's: " + text
    assert "The acme habit" not in text, "control: the carried claim's text is redacted: " + text
    assert "*References:" in text and "acme-ADR-1" not in text, "the carried claim's citation is redacted too: " + text


def test_a_refusal_of_the_control_planes_pass_stops_the_run_with_the_projects_corpus_untouched(tmp: str) -> None:
    """Two re-homed claims under one heading are a collision the owner decides (the control plane's pass refuses): the run
    exits 1 and, the control plane's pass going first, nothing of the project's is written. Control: one claim writes."""
    two = [{**WF, "topic": "moved", "body": "One.", "evidence": ["h2"]}, {**WF, "topic": "moved", "body": "Two.", "evidence": ["h2"]}]
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, two)})
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1, (proc.returncode, proc.stderr)
    assert not os.path.exists(ta.proj(out, "alpha", "workflow.md")), sorted(ta.tree(out))
    drain, claims_dir, out = ta.build(os.path.join(tmp, "one"), {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, two[:1])})
    bind(out, "alpha")
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0


def test_a_claim_of_another_unbound_role_refuses_the_run_before_anything_is_written(tmp: str) -> None:
    """Any role but fabric-coordinator: refused, exit 1, naming the claim, the role and the project, with the bound role's
    claim not written either (nothing is written before the refusal). Control: bound, the same bundle writes."""
    items = [{"class": "workflow", "topic": "w", "title": "T", "body": "The body.", "evidence": ["h1"]}]
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", items), "beta": ta.claims("beta", [
        {**items[0], "topic": "held", "evidence": ["h2"]},
        {"class": "domain", "topic": "field", "title": "F", "body": "Field knowledge.", "evidence": ["h2"]}])})
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1, (proc.returncode, proc.stderr)
    assert "workflow:held" in proc.stderr and "role beta" in proc.stderr and f"project {ta.PROJECT}" in proc.stderr, proc.stderr
    assert "Traceback" not in proc.stderr, proc.stderr
    assert not os.path.exists(ta.proj(out, "alpha")) and not os.path.exists(ta.dom(out, "beta")), sorted(ta.tree(out))
    bind(out, "alpha", "beta")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert os.path.isfile(ta.proj(out, "beta", "workflow.md")), "bound now: written"


def test_a_coordinator_claim_shared_with_another_unbound_role_is_refused(tmp: str) -> None:
    """The re-home is for a claim only the coordinator owns: one it shares with another role that the project does not
    bind is that role's too, and is refused naming both."""
    drain, claims_dir, out = ta.build(tmp, {COORD: ta.claims(COORD, [{**WF, "shared_with": ["beta"]}])})
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and COORD in proc.stderr and "shared with beta" in proc.stderr, (proc.returncode, proc.stderr)
    assert not os.path.exists(fabric_proj(out, COORD)), sorted(ta.tree(out))


def test_a_rehomed_role_with_nothing_left_gets_no_project_corpus_and_its_evidence_is_not_held(tmp: str) -> None:
    """The role has no project directory, index or crossref in the project; and the store's mark moves past its memory,
    since the claim was written (in the control plane's corpus), not held."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "workflow", "topic": "w", "title": "T", "body": "The body.", "evidence": ["k1"]}]),
        COORD: ta.claims(COORD, [{"class": "workflow", "topic": "moved", "title": "T", "body": "Moved.", "evidence": ["w1"]}])})
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        for cid, epoch in (("k1", 1), ("w1", 4)):
            fh.write(json.dumps({"content_hash": cid, "agent": "dev-01", "host": "hostA", "created_at_epoch": epoch}) + "\n")
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"agent": "dev-01", "host": "hostA", "since_watermark": 0, "next_watermark": 9000, "counts": {"in_scope": 2}}, fh)
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert not os.path.exists(ta.proj(out, COORD)), sorted(ta.tree(out))
    assert report(out)["watermarks"] == {"dev-01@hostA": 9000}, report(out)["watermarks"]


def test_an_unbound_author_of_a_shared_slice_gets_no_project_corpus(tmp: str) -> None:
    """Re-review round 2, F1: the unbound role is the AUTHOR of a slice it shares with a bound role, so it is in the
    drain's claims files though it has no per-role slice. The slice is the bound owner's and is written (drain of
    2026-11-08, replay defect 1); the unbound author gets no index of its own."""
    drain, claims_dir, out = ta.build(tmp, {"beta": ta.claims("beta", [
        {"class": "workflow", "topic": "s", "title": "T", "body": "Shared.", "evidence": ["h1"], "shared_with": ["alpha"]}])})
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert report(out)["held_back"] == [], report(out)["held_back"]
    assert os.path.isdir(ta.proj(out, "shared")), sorted(ta.tree(out))
    assert not os.path.exists(ta.proj(out, "beta")), sorted(ta.tree(out))
    assert report(out)["roles"] == ["alpha"], report(out)["roles"]


def test_the_fabrics_own_project_is_not_judged_by_its_taxonomy(tmp: str) -> None:
    """Control: agent-fabric's taxonomy binds the roles that own the control plane's paths, while its project memory is
    every role's (the drain of 2026-11-08 wrote backend-dev's workflow there)."""
    drain, claims_dir, out = ta.build(tmp, {"beta": ta.claims("beta", [
        {"class": "workflow", "topic": "w", "title": "T", "body": "The body.", "evidence": ["h1"]}])})
    wc = os.path.join(out, "wc-fabric")
    os.makedirs(os.path.join(wc, ".agent-fabric"))
    with open(os.path.join(wc, ".agent-fabric", "taxonomy.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "project": "agent-fabric", "roles": [{"id": "alpha"}]}, fh)
    proc = subprocess.run([sys.executable, ta.ASSEMBLE, "--claims", claims_dir, "--drain", drain, "--fabric", out,
                           "--project", "agent-fabric", "--working-copy", wc, "--stamp", "2026-01-01"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert os.path.isfile(os.path.join(wc, ".agent-fabric", "memory", "beta", "workflow.md")), sorted(ta.tree(out))


def test_a_project_with_no_taxonomy_binds_every_role(tmp: str) -> None:
    """Control: nothing says which roles the project binds, so nothing is held."""
    drain, claims_dir, out = ta.build(tmp, {"beta": ta.claims("beta", [
        {"class": "workflow", "topic": "w", "title": "T", "body": "The body.", "evidence": ["h1"]}])})
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert os.path.isfile(ta.proj(out, "beta", "workflow.md")) and report(out).get("rehomed", []) == []


def test_a_shared_slice_is_refused_when_no_owner_is_bound(tmp: str) -> None:
    """A shared slice is listed by every owner's index. With a bound owner it is written, and the unbound owner is left
    out of the indexes (drain of 2026-11-08: a slice shared by an unbound and a bound role); with none
    bound the run is refused, naming the owners, and writes when the taxonomy binds one."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "workflow", "topic": "w", "title": "T", "body": "The body.", "evidence": ["h1"], "shared_with": ["beta"]}])})
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert report(out)["held_back"] == [] and os.path.isdir(ta.proj(out, "shared")), sorted(ta.tree(out))
    assert not os.path.exists(ta.proj(out, "beta")), sorted(ta.tree(out))
    shared = ta.read(os.path.join(ta.proj(out, "shared"), "workflow-w.md"))
    head = shared.split("\n---\n")[0]
    # The owner list is a corpus fact kept as recorded: dropping the unbound owner left a one-owner intersection, which lint
    # refuses (replay of #519 at 96595a24).
    assert "alpha" in head and "beta" in head, "the written slice keeps both owners in shared_with:\n" + shared
    assert "workflow-w.md" in "".join(ta.read(os.path.join(d, f)) for d, _, fs in os.walk(ta.proj(out, "alpha")) for f in fs if f.startswith("INDEX")), \
        "positive control: the bound owner's index lists the slice"

    drain, claims_dir, out = ta.build(os.path.join(tmp, "none"), {"alpha": ta.claims("alpha", [
        {"class": "workflow", "topic": "w", "title": "T", "body": "The body.", "evidence": ["h1"], "shared_with": ["beta"]}])})
    bind(out, "gamma")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "workflow:w" in proc.stderr and "role alpha shared with beta" in proc.stderr, (proc.returncode, proc.stderr)
    assert not os.path.exists(os.path.join(ta.proj(out, "shared"))), sorted(ta.tree(out))
    bind(out, "alpha", "beta")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0 and os.path.isdir(ta.proj(out, "shared")), proc.stderr


def test_an_unbound_owner_with_a_directory_already_is_reindexed_from_shared_with(tmp: str) -> None:
    """Replay of #531 at d1e1f1f8 (herdr): python-dev is unbound but has its directory from before the binding. This run
    writes it no entry (unindexed_owners), yet the re-index of an existing directory lists every shared slice on disk whose
    shared_with names the role, so the entry stays, as it does in the repository. Pinned so it is a decision, not a
    surprise; the control is the same bundle with no directory, where beta gets none."""
    for existing in (True, False):
        with tempfile.TemporaryDirectory() as sub:
            drain, claims_dir, out = ta.build(sub, {"alpha": ta.claims("alpha", [
                {"class": "workflow", "topic": "w", "title": "T", "body": "The body.", "evidence": ["h1"], "shared_with": ["beta"]}])})
            bind(out, "alpha")
            if existing:
                os.makedirs(ta.proj(out, "beta"))
            proc = ta.run_assemble(drain, claims_dir, out)
            assert proc.returncode == 0, proc.stderr
            index = os.path.join(ta.proj(out, "beta"), "INDEX.md")
            listed = os.path.isfile(index) and "workflow-w.md" in ta.read(index)
            assert listed == existing, (existing, sorted(ta.tree(out)))


def test_an_unbound_owner_of_a_claim_moved_by_merge_target_is_not_indexed(tmp: str) -> None:
    """Review of #531 at aa300433, F1: the claim shared with the unbound beta names a section another shared topic holds, so it
    moves there and carries its owners; beta must still get no index and no project directory (the control: gamma, bound, does)."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "workflow", "topic": "h", "title": "Old", "body": "Old body.", "evidence": ["h1"], "shared_with": ["gamma"]}])})
    bind(out, "alpha", "gamma")
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(ta.claims("alpha", [
            {"class": "workflow", "topic": "t", "title": "New", "body": "New body.", "evidence": ["h1"],
             "shared_with": ["beta", "gamma"], "merge_target": "Old"}]), fh)
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "New body." in ta.read(os.path.join(ta.proj(out, "shared"), "workflow-h.md")), "positive control: the claim moved"
    assert os.path.isdir(ta.proj(out, "gamma")), "positive control: the bound owner is indexed"
    assert not os.path.exists(ta.proj(out, "beta")), sorted(ta.tree(out))


def test_an_unbound_owner_keeps_its_index_entry_for_a_shared_domain_slice(tmp: str) -> None:
    """Re-review of #531, F3: the unbound beta is a co-owner of a project-class shared slice (left out of the indexes) and of a
    shared domain slice, which the taxonomy never judges; the domain slice stays in beta's index. The control: with no
    project-class claim beta is indexed as before."""
    for with_project_claim in (True, False):
        with tempfile.TemporaryDirectory() as sub:
            items = [{"class": "domain", "topic": "field", "title": "F", "body": "Field.", "evidence": ["h1"], "shared_with": ["alpha"]}]
            if with_project_claim:
                items.append({"class": "workflow", "topic": "s", "title": "S", "body": "Shared.", "evidence": ["h1"], "shared_with": ["alpha"]})
            drain, claims_dir, out = ta.build(sub, {"beta": ta.claims("beta", items)})
            bind(out, "alpha")
            proc = ta.run_assemble(drain, claims_dir, out)
            assert proc.returncode == 0, proc.stderr
            index = os.path.join(ta.proj(out, "beta"), "INDEX.md")
            assert os.path.isfile(index) and "domain-field.md" in ta.read(index), (with_project_claim, sorted(ta.tree(out)))


def anchored(anchor_list: list[str], **extra) -> dict:
    return {"class": "solution", "topic": "one", "title": "T", "body": "The body.", "evidence": ["h1"],
            "observed_at": "2026-11-01", "anchors": anchor_list, **extra}


def seed_file(root: str, rel: str, text: str) -> None:
    os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
    with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
        fh.write(text)


def test_an_anchor_that_resolves_is_not_replaced_by_one_that_does_not(tmp: str) -> None:
    """Drain of 2026-11-08 (j663): the corpus's `gzapp:src/b.py::marker` was repaired from `src/b.py::marker`; the
    memory still says the old one, which names nothing in this project's tree, and the harvest wrote it back. The
    corpus's anchor stays and the report names the dropped one with its author."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [anchored(["gzapp:src/b.py::marker"])])})
    ta.with_agents(drain, {"h1": "dev-01", "h2": "dev-01", "h3": "dev-01"})
    seed_file(out, "gzapp/src/b.py", "a marker\n")
    ta.write_registry(out)
    proc = ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")
    assert proc.returncode == 0, proc.stderr
    written = ta.read(ta.proj(out, "alpha", "solution.md"))
    assert "*Anchors: `gzapp:src/b.py::marker`*" in written, written
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(ta.claims("alpha", [anchored(["src/b.py::marker"])]), fh)
    proc = ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")
    assert proc.returncode == 0, proc.stderr
    kept = ta.read(ta.proj(out, "alpha", "solution.md"))
    assert "*Anchors: `gzapp:src/b.py::marker`*" in kept and "`src/b.py::marker`" not in kept, kept
    assert report(out)["anchors_kept"] == [{"slice": "alpha/solution:one", "heading": "T", "dropped": "src/b.py::marker",
                                            "kept": "gzapp:src/b.py::marker", "agent": "dev-01", "host": "hostA", "memory": "one"}], \
        report(out)["anchors_kept"]
    assert "src/b.py::marker -> gzapp:src/b.py::marker" in proc.stderr, proc.stderr


def test_an_incoming_anchor_that_resolves_stands_and_so_does_one_that_cannot_be_judged(tmp: str) -> None:
    """The controls of the case above: the guard replaces only an anchor that is GONE, by one that is THERE. An incoming
    anchor that resolves is the author's newer text; one in a checkout that is not here is unknown, not gone."""
    for corpus_anchor, incoming, has_file, other_checkout in (
            ("gzapp:src/b.py::marker", "src/b.py::marker", True, True),        # both resolve: the claim is the newer text
            ("gzapp:src/b.py::marker", "src/b.py::marker", False, False),      # the corpus's cannot be looked at: unknown, not there
            ("gzapp:src/b.py::marker", "src/b.py::marker", False, "lacks"),    # the corpus's is gone too: nothing to keep
    ):
        with tempfile.TemporaryDirectory() as sub:
            drain, claims_dir, out = ta.build(sub, {"alpha": ta.claims("alpha", [anchored([corpus_anchor])])})
            ta.with_agents(drain, {"h1": "dev-01"})
            if other_checkout:
                seed_file(out, "gzapp/src/b.py", "a marker\n")   # present while the corpus is written
            ta.write_registry(out)
            if has_file:
                seed_file(ta.working_copy(out), "src/b.py", "a marker\n")
            proc = ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")
            assert proc.returncode == 0, (corpus_anchor, proc.stderr)
            if other_checkout == "lacks":
                seed_file(out, "gzapp/src/b.py", "nothing\n")
            with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
                json.dump(ta.claims("alpha", [anchored([incoming])]), fh)
            proc = ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")
            assert proc.returncode == 0, (corpus_anchor, incoming, proc.stderr)
            text = ta.read(ta.proj(out, "alpha", "solution.md"))
            assert f"*Anchors: `{incoming}`*" in text, (corpus_anchor, incoming, text)
            assert report(out).get("anchors_kept", []) == [], report(out)


def test_a_resolving_corpus_anchor_is_kept_over_any_replacement_that_is_gone(tmp: str) -> None:
    """Drain of 2026-12-07 (owner's decision of 2026-12-10, amending j120): the memory's newer anchor is another file, another
    string, a quoted or a lengthened one, or the file lacks the marker, and it names nothing, over the corpus's anchor that
    resolves. The corpus's anchor is kept and the one dropped is named in anchors_kept with its author. Controls: a new
    anchor that resolves wins; a corpus anchor that was gone already changes nothing; a project whose checkout cannot be
    looked at (the replacement unknown) keeps both and is named in anchors_lost."""
    cases = (
        ("re-pointed path", "gzapp:src/b.py::marker", "gzapp:src/c.py::marker", True, None, "gone"),
        ("lengthened marker", "gzapp:src/b.py::a marker", "gzapp:src/b.py::a marker 2026-12-07", True, False, "gone"),
        ("quoted marker", "gzapp:src/b.py::marker", "gzapp:src/b.py::'marker'", True, False, "gone"),
        ("marker absent from the named file", "gzapp:src/b.py::marker", "gzapp:src/c.py::marker", True, False, "gone"),
        ("control: the new anchor resolves", "gzapp:src/b.py::marker", "gzapp:src/c.py::marker", True, True, "wins"),
        ("control: the old one is gone too", "gzapp:src/b.py::marker", "gzapp:src/c.py::marker", False, False, "wins"),
        ("control: the project cannot be looked at", "gzapp:src/b.py::marker", "gamma:src/c.py::marker", True, False, "unknown"),
    )
    for name, corpus_anchor, incoming, old_there, new_there, outcome in cases:
        with tempfile.TemporaryDirectory() as sub:
            drain, claims_dir, out = ta.build(sub, {"alpha": ta.claims("alpha", [anchored([corpus_anchor])])})
            ta.with_agents(drain, {"h1": "dev-01"})
            seed_file(out, "gzapp/src/b.py", "a marker\n")
            if new_there is not None:       # None: the file the replacement names does not exist
                seed_file(out, "gzapp/src/c.py", "a marker\n" if new_there else "nothing\n")
            ta.write_registry(out)
            with open(os.path.join(out, "projects", "registry.json"), "w", encoding="utf-8") as fh:
                json.dump({"version": 1, "projects": {"gzapp": {}, "gamma": {}}}, fh)     # gamma: no checkout here
            assert ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene").returncode == 0
            seed_file(out, "gzapp/src/b.py", "a marker\n" if old_there else "nothing\n")
            with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
                json.dump(ta.claims("alpha", [anchored([incoming])]), fh)
            proc = ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")
            assert proc.returncode == 0, (name, proc.stderr)
            text = ta.read(ta.proj(out, "alpha", "solution.md"))
            who = {"agent": "dev-01", "host": "hostA"}
            if outcome == "gone":
                assert f"*Anchors: `{corpus_anchor}`*" in text and incoming not in text, (name, text)
                assert report(out)["anchors_kept"] == [{"slice": "alpha/solution:one", "heading": "T", "dropped": incoming,
                                                         "kept": corpus_anchor, **who, "memory": "one"}], (name, report(out))
                assert report(out)["anchors_lost"] == [], name
                assert f"{incoming} -> {corpus_anchor}" in proc.stderr, (name, proc.stderr)
            elif outcome == "wins":
                assert f"*Anchors: `{incoming}`*" in text, (name, text)
                assert report(out)["anchors_kept"] == [] and report(out)["anchors_lost"] == [], (name, report(out))
            else:
                assert f"`{corpus_anchor}`" in text and f"`{incoming}`" in text, (name, text)
                assert report(out)["anchors_kept"] == [], name
                assert [r["lost"] for r in report(out)["anchors_lost"]] == [corpus_anchor], (name, report(out))


def test_a_checkout_given_by_working_copy_project_dir_is_where_the_guard_judges(tmp: str) -> None:
    """Drain of 2026-11-08 replay (a): the drain's checkouts sat under its own directory, beside nothing, and lint was told
    where with `--working-copy PROJECT=DIR`; the guard looked only beside the tree, found nothing, read the corpus's
    anchor as unknown and let the harvest's old one replace it. Given by the flag, the checkout is the one the guard
    judges in. The control: a project the map does not name stays unknown, and unknown is never swapped."""
    for name, mapped in (("given", True), ("control: not given", False)):
        with tempfile.TemporaryDirectory() as sub:
            drain, claims_dir, out = ta.build(sub, {"alpha": ta.claims("alpha", [anchored(["gzapp:src/b.py::marker"])])})
            ta.with_agents(drain, {"h1": "dev-01"})
            ta.write_registry(out)
            elsewhere = os.path.join(sub, "drain-wt", "gzapp")          # beside no tree of this run
            seed_file(elsewhere, "src/b.py", "a marker\n")
            flag = ("--working-copy", f"gzapp={elsewhere}") if mapped else ()
            # The corpus is written with the anchor in place: the first run has no standing anchor to compare with.
            assert ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene", *flag).returncode == 0
            with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
                json.dump(ta.claims("alpha", [anchored(["src/b.py::marker"])]), fh)
            proc = ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene", *flag)
            assert proc.returncode == 0, (name, proc.stderr)
            text = ta.read(ta.proj(out, "alpha", "solution.md"))
            if mapped:
                # incoming `src/b.py::marker` is judged in the demo project's own tree (gone) and the corpus's in the mapped one
                assert "*Anchors: `gzapp:src/b.py::marker`*" in text and "`src/b.py::marker`" not in text, text
                assert [r["kept"] for r in report(out)["anchors_kept"]] == ["gzapp:src/b.py::marker"], report(out)
            else:
                assert "*Anchors: `src/b.py::marker`*" in text, text
                assert report(out)["anchors_kept"] == [], report(out)


def test_a_working_copy_project_dir_that_is_no_directory_is_refused_with_its_name(tmp: str) -> None:
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [anchored(["a.py"])])})
    missing = os.path.join(tmp, "no-such-checkout")
    proc = ta.run_assemble(drain, claims_dir, out, "--working-copy", f"gzapp={missing}")
    assert proc.returncode == 2 and f"gzapp={missing}" in proc.stderr, (proc.returncode, proc.stderr)
    assert not os.path.exists(ta.proj(out, "alpha", "solution.md"))


def test_the_own_project_form_and_the_malformed_working_copy_arguments(tmp: str) -> None:
    """lint's `--working-copy PROJECT=DIR` for the run's own project is the checkout the corpus is written in, as the bare
    flag is (it was parsed and dropped); two different checkouts for it, two bare flags and `=DIR` are refused."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [anchored(["a.py"])])})
    wc = ta.working_copy(out)
    os.makedirs(os.path.join(wc, ".agent-fabric"), exist_ok=True)
    base = [sys.executable, ta.ASSEMBLE, "--claims", claims_dir, "--drain", drain, "--fabric", out, "--project", ta.PROJECT,
            "--stamp", "2026-01-01"]
    other = os.path.join(tmp, "other")
    os.makedirs(other)
    eq = os.path.join(tmp, "a=b", "wc")     # #535 F4: a bare directory whose name holds "=" is a directory, not PROJECT=DIR
    os.makedirs(os.path.join(eq, ".agent-fabric"))
    for name, flags, want in (
            ("bare directory containing =", [eq], 0),
            ("own form alone", [f"{ta.PROJECT}={wc}"], 0),
            ("own form beside the same bare", [wc, f"{ta.PROJECT}={wc}"], 0),
            ("own form beside another bare", [other, f"{ta.PROJECT}={wc}"], 2),
            ("two bare", [wc, other], 2),
            ("no project", [f"={wc}"], 2)):
        argv = base + [a for f in flags for a in ("--working-copy", f)]
        proc = subprocess.run(argv, capture_output=True, text=True)
        assert proc.returncode == want, (name, proc.returncode, proc.stderr)
        if want == 2:
            assert "--working-copy" in proc.stderr, (name, proc.stderr)
    assert os.path.exists(ta.proj(out, "alpha", "solution.md")), "positive control: the own form wrote the corpus in the checkout"
    assert not os.path.exists(os.path.join(other, ".agent-fabric")), "nothing was written to the checkout that was refused"
    # Review of #914, F2: a relative directory whose first component holds "=" is a directory too (the part before "=" is no project).
    proc = subprocess.run(base + ["--working-copy", "a=b"], capture_output=True, text=True, cwd=tmp)
    assert proc.returncode == 0, ("relative directory containing =", proc.returncode, proc.stderr)
    assert os.path.exists(os.path.join(tmp, "a=b", ".agent-fabric", "memory")), "the relative directory received the corpus"
    assert os.path.exists(os.path.join(eq, ".agent-fabric", "memory")), "the bare directory containing = received the corpus"


def fabric_registry(out: str) -> None:
    os.makedirs(os.path.join(out, "projects"), exist_ok=True)
    with open(os.path.join(out, "projects", "registry.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "projects": {"agent-fabric": {}}}, fh)


def test_a_stale_bare_agent_fabric_anchor_never_replaces_the_resolving_prefixed_one(tmp: str) -> None:
    """Drain of 2026-11-21: the memory's `agent-fabric/src/b.py::marker` (a path of the control plane's tree, written bare)
    names nothing in the project and replaced the corpus's resolving `agent-fabric:src/b.py::marker`. It is written
    prefixed, so the one anchor stands. Control: a bare one that resolves in the project's own tree
    stands as written (the project has such a directory), and a bare one that resolves nowhere is left alone."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [anchored(["agent-fabric:src/b.py::marker"])])})
    ta.with_agents(drain, {"h1": "dev-01"})
    seed_file(out, "agent-fabric/src/b.py", "a marker\n")
    fabric_registry(out)
    assert ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene").returncode == 0
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(ta.claims("alpha", [anchored(["agent-fabric/src/b.py::marker"])]), fh)
    proc = ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")
    assert proc.returncode == 0, proc.stderr
    text = ta.read(ta.proj(out, "alpha", "solution.md"))
    assert "*Anchors: `agent-fabric:src/b.py::marker`*" in text and "`agent-fabric/src" not in text, text
    seed_file(ta.working_copy(out), "agent-fabric/src/b.py", "a marker\n")     # control: it resolves bare, in the project
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(ta.claims("alpha", [anchored(["agent-fabric/src/b.py::marker"])]), fh)
    assert ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene").returncode == 0
    assert "*Anchors: `agent-fabric/src/b.py::marker`*" in ta.read(ta.proj(out, "alpha", "solution.md"))


def test_a_bare_agent_fabric_anchor_that_resolves_in_the_control_plane_is_written_prefixed(tmp: str) -> None:
    """Drain of 2026-11-21, decided: in a project's bundle a bare `agent-fabric/<path>` that names nothing in the project
    and resolves in the control plane is `agent-fabric:<path>`, in a slice with nothing to pair it with. Controls: one that
    resolves nowhere stays as written, and the control plane's own bundle never rewrites its bare anchors."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        anchored(["agent-fabric/src/b.py::marker", "agent-fabric/src/none.py::marker"])])})
    ta.with_agents(drain, {"h1": "dev-01"})
    seed_file(out, "agent-fabric/src/b.py", "a marker\n")
    fabric_registry(out)
    proc = ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")
    assert proc.returncode == 0, proc.stderr
    text = ta.read(ta.proj(out, "alpha", "solution.md"))
    assert "`agent-fabric:src/b.py::marker`" in text and "`agent-fabric/src/none.py::marker`" in text \
        and "`agent-fabric/src/b.py" not in text, text
    assert [(r["dropped"], r["kept"], r["agent"]) for r in report(out)["anchors_kept"]] == \
        [("agent-fabric/src/b.py::marker", "agent-fabric:src/b.py::marker", "dev-01")], report(out)["anchors_kept"]
    assert "agent-fabric/src/b.py::marker -> agent-fabric:src/b.py::marker" in proc.stderr and "ANCHORS REWRITTEN" in proc.stderr \
        and "ANCHORS KEPT" not in proc.stderr, proc.stderr


def test_a_slash_form_of_a_project_path_never_replaces_the_curated_named_anchor(tmp: str) -> None:
    """Drain of 2026-12-07: a review curated `gzapp:Makefile::X` and the next harvest wrote the memory's `gzapp/Makefile::X`
    back (it names nothing). Cases: the project's checkout resolves the named form (rewritten, anchors_kept); the checkout
    cannot be looked at, so the named form is unknown, and the standing anchor is still kept over the gone slash form;
    controls: a slash form that resolves in the tree stands, and a standing anchor that is itself gone is not kept."""
    for name, checkout, bare_there, standing, kept in (
            ("resolves", True, False, "gzapp:src/b.py::marker", "gzapp:src/b.py::marker"),
            ("named form unknown", False, False, "gzapp:src/b.py::marker", "gzapp:src/b.py::marker"),
            ("control: the slash form resolves", True, True, "gzapp:src/b.py::marker", None),
            ("control: the standing anchor is gone", "empty", False, "gzapp:src/b.py::marker", None)):
        with tempfile.TemporaryDirectory() as sub:
            drain, claims_dir, out = ta.build(sub, {"alpha": ta.claims("alpha", [anchored([standing])])})
            ta.with_agents(drain, {"h1": "dev-01"})
            ta.write_registry(out)
            if checkout == "empty":
                seed_file(out, "gzapp/other.txt", "x\n")      # a readable checkout that lacks the file: gone, not unknown
            elif checkout:
                seed_file(out, "gzapp/src/b.py", "a marker\n")
            assert ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene").returncode == 0, name
            if bare_there:
                seed_file(ta.working_copy(out), "gzapp/src/b.py", "a marker\n")
            with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
                json.dump(ta.claims("alpha", [anchored(["gzapp/src/b.py::marker"])]), fh)
            proc = ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")
            assert proc.returncode == 0, (name, proc.stderr)
            text = ta.read(ta.proj(out, "alpha", "solution.md"))
            if kept:
                assert f"*Anchors: `{kept}`*" in text and "`gzapp/src" not in text, (name, text)
                assert [r["dropped"] for r in report(out)["anchors_kept"]] == ["gzapp/src/b.py::marker"], (name, report(out))
            else:
                assert "*Anchors: `gzapp/src/b.py::marker`*" in text, (name, text)
                assert report(out)["anchors_kept"] == [], (name, report(out))


def test_a_claim_keeps_the_sections_anchor_order_and_a_removal_alone_is_the_authors(tmp: str) -> None:
    """Review of #851 (F1, F3): the corpus holds `A, C`, both resolving. A harvest of `B, C`, B gone, leaves the section as
    it was, in its order, with B named in anchors_kept: no rewrite, no collision for the order alone. A harvest of `C` alone
    removes A without adding anything: the author's removal stands and nothing is reported."""
    a, b, c = "gzapp:src/b.py::marker", "gzapp:src/b.py::'marker'", "gzapp:src/c.py::marker"
    for name, incoming, want, kept in (("a gone replacement before a shared anchor", [b, c], f"`{a}`, `{c}`", [b]),
                                       ("control: a removal adds nothing", [c], f"`{c}`", [])):
        with tempfile.TemporaryDirectory() as sub:
            drain, claims_dir, out = ta.build(sub, {"alpha": ta.claims("alpha", [anchored([a, c])])})
            ta.with_agents(drain, {"h1": "dev-01"})
            seed_file(out, "gzapp/src/b.py", "a marker\n")
            seed_file(out, "gzapp/src/c.py", "a marker\n")
            ta.write_registry(out)
            assert ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene").returncode == 0, name
            with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
                json.dump(ta.claims("alpha", [anchored(incoming)]), fh)
            proc = ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")
            assert proc.returncode == 0, (name, proc.stderr)
            assert f"*Anchors: {want}*" in ta.read(ta.proj(out, "alpha", "solution.md")), (name, ta.read(ta.proj(out, "alpha", "solution.md")))
            assert [r["dropped"] for r in report(out)["anchors_kept"]] == kept and report(out)["anchors_lost"] == [], (name, report(out))
            # The author's own removal is a newer text that replaces the older: said; a kept anchor is no change at all.
            assert ("SUPERSEDED" in proc.stderr) == (not kept), (name, proc.stderr)


def test_a_bare_project_path_with_no_standing_section_is_written_named_when_it_resolves(tmp: str) -> None:
    """Review of #851 (F2): the rewrite alone, for a project that is not the control plane: nothing stands to pair with, so
    only prefix_named_anchors can write `gzapp:src/b.py::marker`. Controls: the named form's file is not there, and the
    bare form resolves in the project's own tree: both stand as written."""
    for name, checkout, bare_there, want in (("resolves named", True, False, "gzapp:src/b.py::marker"),
                                             ("control: the named form is gone", False, False, "gzapp/src/b.py::marker"),
                                             ("control: the bare form resolves", True, True, "gzapp/src/b.py::marker")):
        with tempfile.TemporaryDirectory() as sub:
            drain, claims_dir, out = ta.build(sub, {"alpha": ta.claims("alpha", [anchored(["gzapp/src/b.py::marker"])])})
            ta.with_agents(drain, {"h1": "dev-01"})
            ta.write_registry(out)
            seed_file(out, "gzapp/src/b.py" if checkout else "gzapp/other.txt", "a marker\n")
            if bare_there:
                seed_file(ta.working_copy(out), "gzapp/src/b.py", "a marker\n")
            proc = ta.run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")
            assert proc.returncode == 0, (name, proc.stderr)
            assert f"*Anchors: `{want}`*" in ta.read(ta.proj(out, "alpha", "solution.md")), (name, ta.read(ta.proj(out, "alpha", "solution.md")))
            rows = report(out)["anchors_kept"]
            assert [r.get("rewritten") for r in rows] == ([True] if want.startswith("gzapp:") else []), (name, rows)


def test_a_re_homed_roles_earlier_project_copy_is_retired_and_nothing_else_is(tmp: str) -> None:
    """Drain of 2026-11-21: slices fabric-coordinator's earlier drains left in a project that does not bind it were re-indexed.
    The directory goes, with its index, and the report names it. Controls: another unbound role's directory, the shared
    slices, a project that binds the role and a project with no taxonomy keep theirs."""
    for name, roles, retired in (("unbound", ("alpha",), True), ("binds it", ("alpha", COORD), False), ("no taxonomy", None, False)):
        with tempfile.TemporaryDirectory() as sub:
            drain, claims_dir, out = ta.build(sub, {"alpha": ta.claims("alpha", [WF])})
            ta.with_agents(drain, {"h1": "dev-01"})
            if roles:
                bind(out, *roles)
            seed_file(ta.working_copy(out), ".agent-fabric/memory/" + COORD + "/workflow.md", "---\ntopic: old\n---\n\n## Old\nx\n")
            seed_file(ta.working_copy(out), ".agent-fabric/memory/" + COORD + "/INDEX.md", "# index\n")
            seed_file(ta.working_copy(out), ".agent-fabric/memory/other/INDEX.md", "# another unbound role\n")
            proc = ta.run_assemble(drain, claims_dir, out)
            assert proc.returncode == 0, (name, proc.stderr)
            assert os.path.isfile(ta.proj(out, "alpha", "workflow.md")), name
            assert os.path.isdir(ta.proj(out, "other")), (name, "another role is not re-homed, not retired")
            assert os.path.isdir(ta.proj(out, COORD)) != retired, (name, sorted(ta.tree(out)))
            rows = report(out).get("retired_copies", [])
            assert bool(rows) == retired and (not rows or rows[0].startswith(COORD + ": 2 file(s)")), (name, rows)
            assert ("RETIRED" in proc.stderr) == retired, (name, proc.stderr)


def test_the_control_planes_own_bundle_never_rewrites_a_bare_agent_fabric_anchor_and_an_escape_is_no_link(tmp: str) -> None:
    """The guards of the two defects above that no drain case reaches: prefix_named_anchors leaves the control plane's own
    claim alone (positive control: a project's claim is rewritten, in the case above), and the assembler's link reader skips
    a `^[[` terminal escape (control: a real link of the same body is read)."""
    import types
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "fabric"))
    from assembler import anchorkeep, links
    from unittest import mock
    claim = {"anchors": ["agent-fabric/src/b.py::marker"], "topic": "t"}
    # The control plane's corpus is the operator's (ADR-075): its tree holds only the pointer, so with no operator (CI)
    # its place is unknown. This case judges the own-anchor guard, not the place, so the place is this case's own.
    with mock.patch.object(anchorkeep.layout, "project_memory_root", lambda _project: tmp):
        anchorkeep.prefix_named_anchors(types.SimpleNamespace(project="agent-fabric"), claim, None, "x/solution:t")
    assert claim["anchors"] == ["agent-fabric/src/b.py::marker"], claim
    text = "---\ntopic: t\n---\n\n## T\nSee ^[[1;31m red]] and [[real-link]].\n"
    assert [t for _h, t, _w in links.links_of(text)] == ["real-link"], links.links_of(text)


def test_a_re_homed_role_with_a_domain_claim_still_has_its_stale_project_slices_retired(tmp: str) -> None:
    """Review F1: the role's domain claim (reviews of external tools, learned anywhere) keeps it in the run, but the
    project-class slices under the project's directory are the retired ones and must neither stay nor be indexed again.
    The co-owned project-class claim is the next case."""
    domain = {"class": "domain", "topic": "field", "title": "F", "body": "Field knowledge.", "evidence": ["h1"]}
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [domain])})
    ta.with_agents(drain, {"h1": "dev-01"})
    bind(out, "alpha")
    seed_file(ta.working_copy(out), ".agent-fabric/memory/" + COORD + "/workflow.md", "---\ntopic: old\n---\n\n## OldStale\nx\n")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert not os.path.exists(ta.proj(out, COORD, "workflow.md")), sorted(ta.tree(out))
    index = ta.proj(out, COORD, "INDEX.md")
    assert "OldStale" not in (ta.read(index) if os.path.isfile(index) else ""), ta.read(index)
    assert [r.split(":")[0] for r in report(out)["retired_copies"]] == [COORD], report(out)["retired_copies"]
    assert "Retired" in proc.stderr or "RETIRED" in proc.stderr, proc.stderr


def test_a_re_homed_roles_claim_co_owned_by_a_bound_role_does_not_keep_its_stale_copy_and_a_corrupt_crossref_of_it_is_no_refusal(tmp: str) -> None:
    """Re-review: the role's project-class claim shared with a bound role is a slice under shared/, so it neither keeps the
    old directory nor re-indexes its stale slices; and a crossref.json inside the copy about to be removed does not refuse
    the run. Control: the same corrupt file in another role's directory does refuse (test_a_refused_run_deletes_no_retired_copy)."""
    co = {**WF, "topic": "co", "title": "Co", "evidence": ["h2"], "shared_with": ["alpha"]}
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [co])})
    ta.with_agents(drain, {"h1": "dev-01", "h2": "dev-02"})
    bind(out, "alpha")
    seed_file(ta.working_copy(out), ".agent-fabric/memory/" + COORD + "/workflow.md", "---\ntopic: old\n---\n\n## OldStale\nx\n")
    seed_file(ta.working_copy(out), ".agent-fabric/memory/" + COORD + "/crossref.json", "{not json")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert not os.path.exists(ta.proj(out, COORD, "workflow.md")), sorted(ta.tree(out))
    index = ta.proj(out, COORD, "INDEX.md")
    assert "OldStale" not in (ta.read(index) if os.path.isfile(index) else ""), ta.read(index)
    assert [r.split(":")[0] for r in report(out)["retired_copies"]] == [COORD], report(out)["retired_copies"]


def test_a_refused_run_deletes_no_retired_copy(tmp: str) -> None:
    """Review F3: another held role's crossref.json cannot be read, which refuses the run; the re-homed role's copy is still
    there, so the rerun names the deletion in its report (control: the unreadable file is the only thing that differs)."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF])})
    ta.with_agents(drain, {"h1": "dev-01"})
    bind(out, "alpha")
    seed_file(ta.working_copy(out), ".agent-fabric/memory/" + COORD + "/workflow.md", "---\ntopic: old\n---\n\n## Old\nx\n")
    seed_file(ta.working_copy(out), ".agent-fabric/memory/other/crossref.json", "{not json")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode != 0 and "crossref.json" in proc.stderr, (proc.returncode, proc.stderr)
    assert os.path.isfile(ta.proj(out, COORD, "workflow.md")), sorted(ta.tree(out))
    os.remove(ta.proj(out, "other", "crossref.json"))
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    assert not os.path.exists(ta.proj(out, COORD)) and report(out)["retired_copies"], report(out)


def test_a_link_in_a_code_span_is_not_cited(tmp: str) -> None:
    """Drain of 2026-11-08 (j663): the harvest cites every `[[x]]` of a body, code or not, and the section carried it in
    its References line. A code span is literal text. The link written outside code is still cited (the control), and
    the report lists only that one as unresolved."""
    body = "Write `[[example-topic]]` literally, and see [[real-topic]]; ``[[also-code]]`` too.\n\n```\n[[fenced]]\n```"
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": body, "evidence": ["h1"],
         "citations": {"memories": ["also-code", "example-topic", "fenced", "real-topic"]}}])})
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    text = ta.read(ta.dom(out, "alpha", "domain.md"))
    assert "*References: real-topic*" in text, text
    targets = [row["target"] for row in report(out)["unresolved_links"]]
    assert targets == ["real-topic"], targets


def test_a_toml_array_header_in_a_code_span_is_not_cited(tmp: str) -> None:
    """The cases fleetdeck #63's review (F2) found in the drain: a plugin manifest's `[[events]]` and `[[panes]] title`,
    written in code beside a link that is one (`[[real-topic]]`), must not reach the References line."""
    body = ("herdr emits events (socket or a plugin `[[events]]` hook), and the pane's `label` = its `[[panes]] title`.\n"
            "See [[real-topic]].")
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": body, "evidence": ["h1"],
         "citations": {"memories": ["events", "panes", "real-topic"]}}])})
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "*References: real-topic*" in ta.read(ta.dom(out, "alpha", "domain.md"))
    assert [row["target"] for row in report(out)["unresolved_links"]] == ["real-topic"], report(out)["unresolved_links"]


def test_a_title_made_one_line_is_told_for_a_slice_written_with_an_unbound_co_owner(tmp: str) -> None:
    """Replay review F1: the entry is named by the slice the claim is filed under, "shared/" for a shared one."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "workflow", "topic": "w", "title": "A\nB", "body": "Shared.", "evidence": ["h1"], "shared_with": ["beta"]},
        {"class": "workflow", "topic": "own", "title": "C\nD", "body": "Own.", "evidence": ["h1"]}])})
    bind(out, "alpha")      # alpha owns "own" and shares "w" with the unbound beta: both are written
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1, proc.stderr
    assert sorted(r["slice"] for r in report(out)["titles_one_lined"]) == ["alpha/workflow:own", "shared/workflow:w"], report(out)["titles_one_lined"]
    assert "TITLES WITH A LINE BREAK" in proc.stderr and "memory 'w'" in proc.stderr and "memory 'own'" in proc.stderr, proc.stderr


def test_a_title_made_one_line_is_told_as_hygiene_leaves_it_and_not_for_a_refused_claim(tmp: str) -> None:
    """Round 7-8: the report is committed, so it carries the title hygiene screened and never the text before the break
    was made a space (a lookbehind that needs the space does not match across the break), and a claim hygiene refuses
    gets no entry for a slice that received nothing."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "workflow", "topic": "kept", "title": "Springfield\nnotes", "body": "Fine.", "evidence": ["h1"]},
        {"class": "workflow", "topic": "handle", "title": "Fork with clone\nsomeuser/tool", "body": "Fine.", "evidence": ["h1"]},
        {"class": "workflow", "topic": "runs", "title": "A\nB\r\n\nC", "body": "Fine.", "evidence": ["h1"]},
        {"class": "workflow", "topic": "refused", "title": "E\nF", "body": "Questo \u00e8 molto importante, sono qui.", "evidence": ["h1"]}])})
    os.makedirs(os.path.join(ta.working_copy(out), ".agent-fabric"), exist_ok=True)
    with open(os.path.join(ta.working_copy(out), ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
        json.dump({"patterns": [{"pattern": "\\bspringfield\\b", "flags": "i", "label": "city name"},
                                {"pattern": "(?<=clone )\\S+", "label": "handle"}]}, fh)
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "alpha/workflow:refused: reads as non-English" in proc.stderr, proc.stderr   # the refusal is the run's exit
    rows = report(out)["titles_one_lined"]
    assert [r["slice"] for r in rows] == ["alpha/workflow:kept", "alpha/workflow:handle", "alpha/workflow:runs"], rows
    assert [r["title"] for r in rows] == ["[redacted] notes", "Fork with clone [redacted]", "A B C"], rows
    assert [r["breaks"] for r in rows] == [1, 1, 2], rows      # runs of breaks, not breaks: "\r\n\n" is one
    assert "springfield" not in json.dumps(rows).lower() + proc.stderr.lower() and "someuser" not in json.dumps(rows) + proc.stderr, (rows, proc.stderr)


def test_a_title_with_an_escaped_break_holds_the_drain_naming_its_memory_and_a_clean_one_passes(tmp: str) -> None:
    """A drain of another project, F3 of its review: a description whose YAML escape read as a line break was made one line and only told, so the
    mangled title reached the drain commit. The run exits 1 naming each source memory and its title; --hold of the slice
    lets the rest through; a title without a break is unchanged."""
    broken = {"class": "workflow", "topic": "gzcoord-compose-sections", "title": "x", "body": "B.", "evidence": ["h1"]}
    broken["title"] = "Compose sections\nof a message"
    clean = {"class": "workflow", "topic": "clean-one", "title": "Clean title", "body": "C.", "evidence": ["h1"]}
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [broken, clean])})
    ta.with_agents(drain, {"h1": "dev-01"})
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1, proc.stderr
    assert "(agent dev-01)" in proc.stderr and report(out)["titles_one_lined"][0]["agent"] == "dev-01", proc.stderr
    assert "TITLES WITH A LINE BREAK" in proc.stderr and "memory 'gzcoord-compose-sections'" in proc.stderr \
        and "'Compose sections of a message'" in proc.stderr and "clean-one" not in proc.stderr.split("TITLES WITH A LINE BREAK")[1], proc.stderr
    drain, claims_dir, out = ta.build(os.path.join(tmp, "clean"), {"alpha": ta.claims("alpha", [clean])})
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0 and "LINE BREAK" not in proc.stderr, proc.stderr
    drain, claims_dir, out = ta.build(os.path.join(tmp, "held"), {"alpha": ta.claims("alpha", [broken, clean])})
    hold = os.path.join(tmp, "hold.json")
    with open(hold, "w", encoding="utf-8") as fh:
        json.dump(["alpha/workflow:gzcoord-compose-sections"], fh)
    proc = ta.run_assemble(drain, claims_dir, out, "--hold", hold)
    assert proc.returncode == 0 and "LINE BREAK" not in proc.stderr, proc.stderr


def test_a_break_in_a_title_does_not_split_the_heading_or_cut_the_index_entry(tmp: str) -> None:
    """Drain of 2026-11-08 (j670): a memory's description with a YAML `\\n` escape reaches the claim as a title with a
    line break, which split the section's heading and cut the INDEX entry at the break, so lint judged the entry
    mis-described. The title is one line wherever it is written, and lint agrees with the index."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Compose the sections\nof a message", "body": "The body.", "evidence": ["h1"]},
        {"class": "domain", "topic": "two", "title": "Double  space stays", "body": "Other.", "evidence": ["h2"]}])})
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "TITLES WITH A LINE BREAK" in proc.stderr, proc.stderr   # refused, yet the file written is one line
    text = ta.read(ta.dom(out, "alpha", "domain", "one.md"))
    assert "\n## Compose the sections of a message\n" in text, text
    assert "\n## Double  space stays\n" in ta.read(ta.dom(out, "alpha", "domain", "two.md")), "only breaks are touched"
    assert "description: Compose the sections of a message\n" in text, text
    assert report(out)["titles_one_lined"] == [{"slice": "alpha/domain:one", "breaks": 1,
                                                "title": "Compose the sections of a message", "memory": "one", "agent": "unresolved"}], report(out)["titles_one_lined"]
    ta.lint_inputs(out)
    os.makedirs(os.path.join(out, "identities", "roles"), exist_ok=True)
    with open(os.path.join(out, "identities", "roles", "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "roles": [{"id": "alpha", "title": "Alpha"}]}, fh)
    with open(ta.ident(out, "alpha", "charter.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: alpha\nclass: charter\ndescription: d\ntier: 1\ndistilled_at: 2026-01-01\n---\n\n# alpha\n")
    proc = ta.run_assemble(drain, claims_dir, out)      # re-index with the charter present; the bundle's break is still refused
    assert proc.returncode == 1 and "TITLES WITH A LINE BREAK" in proc.stderr, proc.stderr
    index = ta.read(ta.proj(out, "alpha", "INDEX.md"))
    assert "— Compose the sections of a message\n" in index, index
    lint = ta.lint_run(out)
    assert lint.returncode == 0 and "describes it as" not in lint.stderr, lint.stderr

    # A slice written before titles were made one line holds the break in its frontmatter: its entry is one line too.
    old = ta.dom(out, "alpha", "domain", "two.md")
    edited = ta.read(old)
    with open(old, "w", encoding="utf-8") as fh:
        fh.write(edited.replace("description: Double  space stays", 'description: "Older\\nbreak"'))
    from assembler.writer import described
    assert described(old, "fallback") == "Older break", described(old, "fallback")
    # And lint reads that entry as the writer wrote it, not as drift from the decoded break.
    index_path = ta.proj(out, "alpha", "INDEX.md")
    with open(index_path, "w", encoding="utf-8") as fh:
        fh.write(index.replace("— Double  space stays\n", "— Older break\n"))
    lint = ta.lint_run(out)
    assert lint.returncode == 0 and "describes it as" not in lint.stderr, lint.stderr
    import lint as lint_module
    from assembler.core import LINE_BREAK_RE
    assert lint_module.LINE_BREAK_RE.pattern == LINE_BREAK_RE.pattern, "lint reads a break as the INDEX writer makes it"


def refusal(tmp: str, files: dict[str, dict]) -> subprocess.CompletedProcess:
    drain, claims_dir, out = ta.build(tmp, files)
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode != 0, proc.stdout + proc.stderr
    return proc


def never_named(proc: subprocess.CompletedProcess) -> None:
    """The fixture project bans "Springfield" (test_assemble.HYGIENE): neither stream may carry it, in any case."""
    assert "springfield" not in (proc.stdout + proc.stderr).lower(), proc.stdout + proc.stderr


def test_a_refusal_before_the_hygiene_screen_does_not_print_a_banned_name_from_a_claim(tmp: str) -> None:
    """Round 2-3 of #589: the scope and anchor refusals printed the claim's title, topic, class and anchor as written, to
    the operator's terminal and any log, before screen_hygiene ran. Each still names the file, the claim's index and the
    title as screened, so the operator finds it. The positive control is the same claim with a title that is not banned."""
    def domain_only(title: str) -> dict:
        return {"class": "solution", "topic": "t", "title": title, "body": "B.", "evidence": ["h1"], "knowledge_scope": "domain-only"}
    ok = refusal(os.path.join(tmp, "a"), {"alpha": ta.claims("alpha", [domain_only("Plain notes")])})
    assert "'alpha.json': claim 0 'Plain notes' is domain-only" in ok.stderr, ok.stderr
    proc = refusal(os.path.join(tmp, "b"), {"alpha": ta.claims("alpha", [domain_only("Springfield notes")])})
    never_named(proc)
    assert "'alpha.json': claim 0 '[redacted] notes' is domain-only" in proc.stderr, proc.stderr
    no_title = domain_only("x")
    del no_title["title"]
    no_title["topic"] = "springfield-topic"
    proc = refusal(os.path.join(tmp, "c"), {"alpha": ta.claims("alpha", [no_title])})
    never_named(proc)
    assert "'alpha.json': claim 0" in proc.stderr, proc.stderr
    proc = refusal(os.path.join(tmp, "d"), {"alpha": ta.claims("alpha", [domain_only("T")])} | {"springfield-file": ta.claims("beta", [domain_only("T")])})
    never_named(proc)
    assert "'[redacted]-file.json': claim 0" in proc.stderr, proc.stderr
    proc = refusal(os.path.join(tmp, "e"), {"alpha": ta.claims("alpha", [{**domain_only("T"), "class": "Springfield"}])})
    never_named(proc)


def test_a_banned_text_that_repr_would_escape_is_screened_before_it_is_quoted(tmp: str) -> None:
    """Review F1: screening repr(title) missed a hit whose text repr rewrites (a quote beside a double quote, a tab). The
    credential pattern is the built-in one; the project's own city is the control that a plain title is still screened."""
    def refused_title(title: str, sub: str) -> str:
        claim = {"class": "solution", "topic": "t", "title": title, "body": "B.", "evidence": ["h1"], "knowledge_scope": "domain-only"}
        return refusal(os.path.join(tmp, sub), {"alpha": ta.claims("alpha", [claim])}).stderr
    err = refused_title("password='hunter2secret' said \"x\"", "a")
    assert "hunter2secret" not in err and "claim 0" in err, err
    err = refused_title("Bearer\tabcdefghijklmnopqrstuvwxyz0123", "b")
    assert "abcdefghijklmnopqrstuvwxyz0123" not in err and "claim 0" in err, err
    err = refused_title("it's Springfield \"x\"", "c")
    assert "pringfield" not in err and "claim 0" in err, err


def test_the_rehome_refusal_does_not_print_a_banned_role_or_owner(tmp: str) -> None:
    """Review, pre-existing: a role id the regex admits can be a banned word, and the refusal for an unbound role named it."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), "springfield": ta.claims("springfield", [WF])})
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode != 0 and "not admitted" in proc.stderr, proc.stderr
    never_named(proc)
    assert "of role [redacted]" in proc.stderr, proc.stderr
    owned = {**WF, "topic": "o", "shared_with": ["springfield"]}
    drain, claims_dir, out = ta.build(os.path.join(tmp, "o"), {"alpha": ta.claims("alpha", [WF]), "beta": ta.claims("beta", [owned])})
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode != 0 and "not admitted" in proc.stderr, proc.stderr
    never_named(proc)
    assert "shared with [redacted]" in proc.stderr, proc.stderr


def test_an_anchor_refusal_does_not_print_a_banned_name_from_a_claim(tmp: str) -> None:
    ok = refusal(os.path.join(tmp, "a"), {"alpha": ta.claims("alpha", [anchored("not a list", title="Plain notes")])})
    assert "'alpha': claim 0 'Plain notes': anchors is not a list of strings" in ok.stderr, ok.stderr
    cut = "docs/" + "x" * 30 + " Bearer abcdefghijklmnopqrstuvwxyz0123"   # a 60-character cut leaves 17 of the token, under the pattern's 20
    proc = refusal(os.path.join(tmp, "cut"), {"alpha": ta.claims("alpha", [anchored([cut])])})
    assert "abcdefghijklmnopq" not in proc.stderr and "claim 0" in proc.stderr, proc.stderr
    for n, extra in enumerate([{"title": "Springfield notes"}, {"title": "T", "anchors": ["springfield:src/a.py"]},
                               {"title": "T", "class": "Springfield"}, {"title": "T", "anchors": ["x"] * 99 + ["Springfield"]}]):
        claim = anchored("not a list") | extra
        proc = refusal(os.path.join(tmp, f"b{n}"), {"alpha": ta.claims("alpha", [claim])})
        never_named(proc)
        assert "'alpha': claim 0" in proc.stderr, proc.stderr


def test_a_valid_role_id_that_is_a_banned_name_is_screened_in_an_anchor_refusal(tmp: str) -> None:
    """A role id the regex admits can still be a banned word (the project's own city)."""
    proc = refusal(tmp, {"alpha": ta.claims("springfield", [anchored("not a list")])})
    never_named(proc)
    assert "'[redacted]': claim 0" in proc.stderr, proc.stderr


def test_a_role_id_refusal_does_not_print_a_banned_name(tmp: str) -> None:
    """The claims file's role and a claim's shared_with are echoed by role_id_error before they are known to be role ids."""
    ok = refusal(os.path.join(tmp, "a"), {"alpha": ta.claims("Plain Role", [])})
    assert "'Plain Role' is not a role id" in ok.stderr, ok.stderr
    proc = refusal(os.path.join(tmp, "b"), {"alpha": ta.claims("Springfield", [])})
    never_named(proc)
    assert "'[redacted]' is not a role id" in proc.stderr, proc.stderr
    claim = {"class": "domain", "topic": "t", "title": "T", "body": "B.", "evidence": ["h1"], "shared_with": ["Springfield"]}
    proc = refusal(os.path.join(tmp, "c"), {"alpha": ta.claims("alpha", [claim])})
    never_named(proc)
    assert "shared_with names '[redacted]' is not a role id" in proc.stderr, proc.stderr


def set_hygiene(out: str, *patterns: dict) -> None:
    with open(os.path.join(ta.working_copy(out), ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
        json.dump({"patterns": list(patterns)}, fh)


ZORG = {"pattern": "\\bzorg\\b", "flags": "i", "label": "a name the corpus must not carry"}


def test_f1_a_banned_topic_or_title_reaches_neither_the_report_nor_the_commit_body_nor_stderr(tmp: str) -> None:
    """j227 review round 1 F1: the re-homed rows were built before hygiene screened the claim, so a banned name in the topic
    or title was carried to last-drain-report.json, the commit body and stderr, though the slice itself was redacted.
    Control: with no hygiene list the same claim is named there (the fixture can see the text), and so is a refusal."""
    claim = {**WF, "topic": "zorg-habit", "title": "The zorg habit", "body": "Plain body.", "evidence": ["h2"]}
    msg = os.path.join(tmp, "msg.txt")
    drain, claims_dir, out = ta.build(os.path.join(tmp, "control"), {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [claim])})
    bind(out, "alpha")
    set_hygiene(out)
    proc = ta.run_assemble(drain, claims_dir, out, "--commit-message", msg)
    assert proc.returncode == 0, proc.stderr
    seen = [ta.read(ta.report_path(out)), ta.read(msg), proc.stderr]
    assert all("zorg" in text.lower() for text in seen), "positive control: unscreened, every channel names it"
    drain, claims_dir, out = ta.build(os.path.join(tmp, "screened"), {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [claim])})
    bind(out, "alpha")
    set_hygiene(out, ZORG)
    proc = ta.run_assemble(drain, claims_dir, out, "--commit-message", msg)
    assert proc.returncode == 0, proc.stderr
    assert "redacted" in ta.read(fabric_proj(out, COORD, "workflow.md")).lower()
    rep = report(out)
    assert [r["slice"] for r in rep["rehomed"]] == [f"{COORD}/workflow:redacted-habit"], rep["rehomed"]
    for name, text in (("report", ta.read(ta.report_path(out))), ("commit body", ta.read(msg)), ("stderr", proc.stderr)):
        assert "zorg" not in text.lower(), (name, text)
    # The refusal line of another role's claim is screened the same way.
    drain, claims_dir, out = ta.build(os.path.join(tmp, "refuse"), {"alpha": ta.claims("alpha", [WF]), "beta": ta.claims("beta", [claim])})
    bind(out, "alpha")
    set_hygiene(out)
    assert "zorg" in ta.run_assemble(drain, claims_dir, out).stderr.lower(), "positive control: the refusal names the claim"
    set_hygiene(out, ZORG)
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "role beta" in proc.stderr and "zorg" not in proc.stderr.lower(), proc.stderr


def test_f2_a_collision_in_the_rehome_pass_is_decided_by_the_owner_and_the_rerun_carries_it(tmp: str) -> None:
    """F2: --collision-decisions was cleared for the control plane's pass, so its collision could never be decided and the
    drain was stuck. The decision file serves both passes; the decision is recorded in the project's report."""
    two = [{**WF, "topic": "moved", "body": "One.", "evidence": ["h2"]}, {**WF, "topic": "moved", "body": "Two.", "evidence": ["h2"]}]
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, two)})
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and f"{COORD}/workflow:moved#T" in proc.stderr, proc.stderr
    proc = ta.run_assemble(drain, claims_dir, out, *ta.keep_both(tmp, f"{COORD}/workflow:moved#T"))
    assert proc.returncode == 0, proc.stderr
    text = ta.read(fabric_proj(out, COORD, "workflow.md"))
    assert "One." in text and "Two." in text, text
    assert [d["key"] for d in report(out)["collision_decisions"]] == [f"{COORD}/workflow:moved#T"], report(out)["collision_decisions"]


def fabric_report(out: str) -> dict:
    with open(os.path.join(out, ".agent-fabric", "memory", "last-drain-report.json"), encoding="utf-8") as fh:
        return json.load(fh)


def fabric_writers(out: str) -> dict:
    """The project's own writers file (j360); the operator's is not in these fixtures' keys."""
    with open(os.path.join(out, ".agent-fabric", "memory", "drain-writers.json"), encoding="utf-8") as fh:
        return json.load(fh)


def test_f3_what_the_rehome_pass_replaced_is_recorded_in_the_control_planes_report_and_a_replay_keeps_it(tmp: str) -> None:
    """F3: a correction applied in the re-home pass was recorded nowhere, so a replay of the old bundle wrote the replaced text
    back into agent-fabric's corpus."""
    old = {**WF, "topic": "one", "title": "The finding", "body": "The old fact.", "evidence": ["h2"]}
    fix = {**WF, "topic": "fix-one", "title": "The finding, corrected", "merge_target": "The finding", "body": "The new fact.",
           "evidence": ["h3"]}
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [old])})
    ta.with_agents(drain, {"h2": "dev-01", "h3": "dev-02"})
    bind(out, "alpha")
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    with open(os.path.join(claims_dir, f"{COORD}.json"), "w", encoding="utf-8") as fh:
        json.dump(ta.claims(COORD, [fix]), fh)
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02").returncode == 0
    rep = fabric_report(out)
    assert [e["replaced"] for e in rep["applied_corrections"]] == ["The finding"], rep["applied_corrections"]
    assert [e["heading"] for e in rep["replaced_sections"]] == ["The finding"], rep["replaced_sections"]
    assert any("The finding, corrected" in k for k in fabric_writers(out)), fabric_writers(out)
    def corpus() -> str:
        """Every slice of the coordinator's re-homed workflow corpus (flat or one file per topic), without its index."""
        root = fabric_proj(out, COORD)
        return "".join(ta.read(os.path.join(d, n)) for d, _ds, fs in sorted(os.walk(root)) for n in sorted(fs)
                       if n.endswith(".md") and n != "INDEX.md")
    corrected = corpus()
    assert "The new fact." in corrected and "The old fact." not in corrected, corrected
    # The old bundle again, a later pass of the same drain.
    with open(os.path.join(claims_dir, f"{COORD}.json"), "w", encoding="utf-8") as fh:
        json.dump(ta.claims(COORD, [old]), fh)
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02")
    assert proc.returncode == 0, proc.stderr
    assert corpus() == corrected, corpus()


def test_f4_the_notes_of_the_rehome_pass_reach_the_projects_report_and_its_files_are_checked_for_links(tmp: str) -> None:
    """F4: titles made one line and the pass's links were dropped; the pass's notes are the run's."""
    claim = {**WF, "topic": "moved", "title": "Line one\nline two", "body": "See [[no-such-topic-anywhere]].", "evidence": ["h2"]}
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [claim])})
    bind(out, "alpha")
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and f"{COORD}/workflow:moved: memory 'moved' (agent unresolved)" in proc.stderr \
        and "[re-homed: not holdable]" in proc.stderr, proc.stderr
    rep = report(out)
    assert [r["slice"] for r in rep["titles_one_lined"]] == [f"{COORD}/workflow:moved"], rep["titles_one_lined"]
    assert "TITLES WITH A LINE BREAK" in proc.stderr, proc.stderr
    assert [r["target"] for r in rep["unresolved_links"] if r["slice"].endswith(f"{COORD}/workflow.md")] == ["no-such-topic-anywhere"], \
        rep["unresolved_links"]


def test_f6_the_rehome_pass_updates_the_control_planes_report_in_its_record_keys_only(tmp: str) -> None:
    """F6: agent-fabric's report at another stamp than the project's drain (the ordinary case) was replaced by the pass's, so
    its harvest, memory marks, horizons, held-back claims and telemetry went and the project's roles entered its telemetry.
    Control: the record keys the pass wrote are in it."""
    kept = {"stamp": "2025-12-01", "project": "agent-fabric", "roles": ["fabric-coordinator"], "files": [], "files_written": 0,
            "harvest": {"read": 3}, "harvest_sources": {"a@h": {"read": 3}}, "memory_marks": {"s1": [["h", 1]]},
            "memory_use": {"x": 1}, "review_horizons": {"r": "2026-01-01"}, "held_back": [{"slice": "k"}],
            "title_collisions": [{"t": "u"}], "unresolved_links": [{"slice": "k", "target": "t"}], "memory_flags": [{"f": 1}],
            "telemetry": {"fabric-coordinator": {"n": 5}}, "telemetry_sources": {"a@h": {"fabric-coordinator": {"n": 5}}},
            "watermarks": {"h": 7},
            "collision_decisions": [{"key": "k#T", "decision": "keep-both"}], "retitles": [{"key": "k#U", "to": "V"}]}
    claim = {**WF, "topic": "moved", "title": "Moved", "evidence": ["h2"]}
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [claim])})
    ta.with_agents(drain, {"h1": "dev-01", "h2": "dev-02"})
    bind(out, "alpha")
    path = os.path.join(out, ".agent-fabric", "memory", "last-drain-report.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(kept, fh)
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    rep = fabric_report(out)
    assert {k: v for k, v in rep.items() if k in kept} == kept, {k: v for k, v in rep.items() if k in kept}
    assert any(COORD in k for k in fabric_writers(out)), "control: the pass's record is there: " + str(fabric_writers(out))
    assert rep["stamp"] == "2025-12-01" and set(rep["telemetry"]) == {"fabric-coordinator"}, (rep["stamp"], rep["telemetry"])


def rehome_fixture(tmp: str) -> tuple[str, str, str, str]:
    claim = {**WF, "topic": "moved", "title": "Moved", "evidence": ["h2"]}
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [claim])})
    ta.with_agents(drain, {"h1": "dev-01", "h2": "dev-02"})
    bind(out, "alpha")
    path = os.path.join(out, ".agent-fabric", "memory", "last-drain-report.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return drain, claims_dir, out, path


def test_f6_with_no_report_of_its_own_the_rehome_pass_writes_only_its_record_keys(tmp: str) -> None:
    """F6 path 2: the drained project's stamp and its roles' telemetry were written as agent-fabric's own. Control: the pass's
    record is written."""
    drain, claims_dir, out, _path = rehome_fixture(tmp)
    proc = ta.run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    rep = fabric_report(out)
    assert any(COORD in k for k in fabric_writers(out)), "control: " + str(rep)
    assert set(rep) == {"project", "applied_corrections", "replaced_sections", "collision_decisions", "retitles",
                        "dropped_collisions"}, sorted(rep)
    assert rep["project"] == "agent-fabric", rep["project"]


def test_f6_an_unreadable_control_plane_report_is_refused_and_left_as_it_is(tmp: str) -> None:
    """F6 path 2: a report that is no JSON, or no object, took the 'none' path and was overwritten. Control: absent, the same
    run writes."""
    for text in ("{not json", "[1, 2]"):
        drain, claims_dir, out, path = rehome_fixture(os.path.join(tmp, str(len(text))))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        proc = ta.run_assemble(drain, claims_dir, out)
        assert proc.returncode == 1 and "not replaced" in proc.stderr and "Traceback" not in proc.stderr, (proc.returncode, proc.stderr)
        assert ta.read(path) == text, "left as it is"
        assert not os.path.exists(fabric_proj(out, COORD, "workflow.md")), "refused before the pass writes"
        assert not os.path.exists(ta.proj(out, "alpha", "workflow.md")), "nor the project's own"


def test_a_rehome_collision_decision_reaches_the_control_planes_own_report(tmp: str) -> None:
    """The decision of the re-home pass's collision is in agent-fabric's report (record_rehomed), not only the project's: the
    next run forgot a decision the owner had given when the pass's own record was dropped. Control: the project's report has it."""
    two = [{**WF, "topic": "moved", "body": "One.", "evidence": ["h2"]}, {**WF, "topic": "moved", "body": "Two.", "evidence": ["h2"]}]
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, two)})
    bind(out, "alpha")
    key = f"{COORD}/workflow:moved#T"
    proc = ta.run_assemble(drain, claims_dir, out, *ta.keep_both(tmp, key))
    assert proc.returncode == 0, proc.stderr
    assert [d["key"] for d in report(out)["collision_decisions"]] == [key], "control: " + str(report(out)["collision_decisions"])
    assert [d["key"] for d in fabric_report(out)["collision_decisions"]] == [key], fabric_report(out)


def test_a_drop_in_the_rehome_pass_is_carried_in_the_control_planes_own_report(tmp: str) -> None:
    """The owner's drop of a re-homed claim is in agent-fabric's report (the pass reads that report, not the project's), so the
    next drain over the same claims, evidence unchanged, is not asked again."""
    two = [{**WF, "topic": "moved", "body": "One.", "evidence": ["h2"]}, {**WF, "topic": "moved", "body": "Two.", "evidence": ["h2"]}]
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, two)})
    bind(out, "alpha")
    key = f"{COORD}/workflow:moved#T"
    assert ta.run_assemble(drain, claims_dir, out).returncode == 1, "control: the pair is asked about"
    path = os.path.join(tmp, "drop.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({key: "drop"}, fh)
    proc = ta.run_assemble(drain, claims_dir, out, "--collision-decisions", path, "--stamp", "2026-11-17")
    assert proc.returncode == 0, proc.stderr
    assert [r["key"] for r in fabric_report(out)["dropped_collisions"]] == [f"{key}@h2"], fabric_report(out)
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-11-29")
    assert proc.returncode == 0, proc.stderr


def test_a_dropped_collisions_that_is_no_list_stops_the_run_before_the_rehome_pass_writes(tmp: str) -> None:
    """F5 of the review of #750: the refusal says nothing is written, so agent-fabric's corpus is no more written than the
    project's. Control: the same run over a report with no such key writes both. Either report holding it refuses."""
    for which in ("project", "control plane"):
        sub = os.path.join(tmp, which.split()[0])
        drain, claims_dir, out, own = rehome_fixture(sub)
        path = ta.report_path(out) if which == "project" else own
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"stamp": "2026-11-01", "project": ta.PROJECT if which == "project" else "agent-fabric",
                       "dropped_collisions": 1}, fh)
        proc = ta.run_assemble(drain, claims_dir, out)
        assert proc.returncode == 1 and "not a list" in proc.stderr and "Traceback" not in proc.stderr, (which, proc.stderr)
        assert not os.path.exists(fabric_proj(out, COORD, "workflow.md")), which + ": the re-home pass wrote"
        assert not os.path.exists(ta.proj(out, "alpha", "workflow.md")), which
    drain, claims_dir, out, _own = rehome_fixture(os.path.join(tmp, "positive-control"))
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    assert os.path.exists(fabric_proj(out, COORD, "workflow.md")), "control"


def test_a_rehome_drop_ends_in_the_projects_report_when_the_owner_ends_it(tmp: str) -> None:
    """Round 3 of #750, F9: the project's report holds a copy of the re-home pass's drops; the owner's later keep-both ends both."""
    two = [{**WF, "topic": "moved", "body": "One.", "evidence": ["h2"]}, {**WF, "topic": "moved", "body": "Two.", "evidence": ["h2"]}]
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, two)})
    bind(out, "alpha")
    key = f"{COORD}/workflow:moved#T"
    drop, keep = os.path.join(tmp, "drop.json"), os.path.join(tmp, "keep.json")
    for path, word in ((drop, "drop"), (keep, "keep-both")):
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({f"{key}@h2": word}, fh)
    assert ta.run_assemble(drain, claims_dir, out, "--collision-decisions", drop, "--stamp", "2026-11-17").returncode == 0
    assert [r["key"] for r in report(out)["dropped_collisions"]] == [f"{key}@h2"], "control: the project's copy exists"
    proc = ta.run_assemble(drain, claims_dir, out, "--collision-decisions", keep, "--stamp", "2026-11-29")
    assert proc.returncode == 0, proc.stderr
    assert fabric_report(out)["dropped_collisions"] == [] and report(out)["dropped_collisions"] == [], (fabric_report(out), report(out))


def test_an_unreadable_report_of_the_drained_project_is_refused_and_left_as_it_is(tmp: str) -> None:
    """The project's own report was taken for absent and overwritten when it was no JSON or no object, while the re-home pass
    refuses the same input. Control: absent, the same run writes it."""
    for text in ("{not json", "[1, 2]"):
        drain, claims_dir, out = ta.build(os.path.join(tmp, str(len(text))), {"alpha": ta.claims("alpha", [WF])})
        bind(out, "alpha")
        path = ta.report_path(out)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        proc = ta.run_assemble(drain, claims_dir, out)
        assert proc.returncode == 1 and path in proc.stderr and "not replaced" in proc.stderr and "Traceback" not in proc.stderr, \
            (proc.returncode, proc.stderr)
        assert ta.read(path) == text, "left as it is"
        assert not os.path.exists(ta.proj(out, "alpha", "workflow.md")), "refused before anything is written"
        assert proc.stderr.strip().count("\n") == 0, "one line: " + proc.stderr
    drain, claims_dir, out = ta.build(os.path.join(tmp, "absent"), {"alpha": ta.claims("alpha", [WF])})
    bind(out, "alpha")
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0, "control"
    assert report(out)["project"] == ta.PROJECT


def test_the_commit_body_counts_what_was_rehomed(tmp: str) -> None:
    """A line the report gives reason for: removing it from commit_message passed every suite (the review's risks)."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [{**WF, "topic": "moved", "evidence": ["h2"]}])})
    bind(out, "alpha")
    msg = os.path.join(tmp, "msg.txt")
    assert ta.run_assemble(drain, claims_dir, out, "--commit-message", msg).returncode == 0
    assert f"Re-homed to the control plane's corpus: 1 ({COORD}/workflow:moved)." in ta.read(msg), ta.read(msg)
    bind(out, "alpha", COORD)
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02", "--commit-message", msg).returncode == 0
    assert "Re-homed" not in ta.read(msg), "control: bound, nothing re-homed, no line"


def test_the_commit_body_names_a_retired_copy(tmp: str) -> None:
    """Review F7: a drain commit that removes a role's directory says so in its body. Control: a drain that retires nothing has
    no line."""
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF])})
    ta.with_agents(drain, {"h1": "dev-01"})
    bind(out, "alpha")
    seed_file(ta.working_copy(out), ".agent-fabric/memory/" + COORD + "/workflow.md", "---\ntopic: old\n---\n\n## Old\nx\n")
    msg = os.path.join(tmp, "msg.txt")
    assert ta.run_assemble(drain, claims_dir, out, "--commit-message", msg).returncode == 0
    assert f"Retired (re-homed role, earlier project copy removed): 1 ({COORD}: 1 file(s) of {COORD})." in ta.read(msg), ta.read(msg)
    assert ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02", "--commit-message", msg).returncode == 0
    assert "Retired" not in ta.read(msg), "control: nothing left to retire, no line"


def test_a_cross_topic_rewrite_in_a_rehomed_pass_is_said(tmp: str) -> None:
    """The note of a file the cross-topic rewrite removed (ADR-050 rule 11, A 2026-12-11) is carried out of the re-home pass
    like the other notes of it; the control-plane's own corpus is where the file was."""
    old = {**WF, "topic": "old-name", "title": "Moved", "evidence": ["h2"]}
    keep = {**WF, "topic": "keep", "title": "Kept", "evidence": ["h3"]}
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [old, keep])})
    ta.with_agents(drain, {"h1": "dev-01", "h2": "dev-02", "h3": "dev-02"})
    bind(out, "alpha")
    assert ta.run_assemble(drain, claims_dir, out).returncode == 0
    assert os.path.isfile(fabric_proj(out, COORD, "workflow", "old-name.md")), str(sorted(ta.tree(out)))
    ta.set_claims(claims_dir, COORD, [{**old, "topic": "new-name"}])
    proc = ta.run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02")
    assert proc.returncode == 0, proc.stderr
    assert not os.path.exists(fabric_proj(out, COORD, "workflow", "old-name.md")), "the old topic's file went"
    assert os.path.isfile(fabric_proj(out, COORD, "workflow", "new-name.md"))
    assert "REPLACED across topics" in proc.stderr and "old-name.md" in proc.stderr, proc.stderr


def test_a_rehomed_claim_the_control_planes_pass_rejects_is_no_rehomed_row(tmp: str) -> None:
    """F1's other half: the rows are of what the control plane's pass kept. A claim it rejected (non-English prose) was not
    re-homed, and the report, the commit body and stderr must not say it was. Control: the English claim beside it is."""
    bad = {**WF, "topic": "bad", "body": "Perche questo quindi anche quello, e questa quella cosa.", "evidence": ["h2"]}
    good = {**WF, "topic": "good", "evidence": ["h2"]}
    drain, claims_dir, out = ta.build(tmp, {"alpha": ta.claims("alpha", [WF]), COORD: ta.claims(COORD, [bad, good])})
    bind(out, "alpha")
    msg = os.path.join(tmp, "msg.txt")
    proc = ta.run_assemble(drain, claims_dir, out, "--commit-message", msg)
    assert proc.returncode == 1 and "REJECTED" in proc.stderr, (proc.returncode, proc.stderr)
    assert not os.path.exists(msg), "a failed drain writes no commit message"
    assert "RE-HOMED (1" in proc.stderr, proc.stderr
    assert [r["slice"] for r in report(out)["rehomed"]] == [f"{COORD}/workflow:good"], report(out)["rehomed"]


def main() -> int:
    cases = [
        test_a_coordinator_claim_of_a_project_that_does_not_bind_it_lands_in_the_control_plane,
        test_a_slice_the_rehome_pass_moves_keeps_its_review_clock_in_the_control_planes_scope,
        test_the_control_planes_record_of_a_rehome_pass_drops_a_writer_key_whose_section_is_gone,
        test_a_rehomed_claim_is_screened_by_the_control_planes_hygiene_view,
        test_a_rehomed_claim_carries_its_projects_own_scope_names_into_the_control_plane,
        test_the_carried_scope_names_are_not_applied_to_the_control_planes_own_sections,
        test_a_refusal_of_the_control_planes_pass_stops_the_run_with_the_projects_corpus_untouched,
        test_a_claim_of_another_unbound_role_refuses_the_run_before_anything_is_written,
        test_a_coordinator_claim_shared_with_another_unbound_role_is_refused,
        test_a_rehomed_role_with_nothing_left_gets_no_project_corpus_and_its_evidence_is_not_held,
        test_an_unbound_author_of_a_shared_slice_gets_no_project_corpus,
        test_the_fabrics_own_project_is_not_judged_by_its_taxonomy,
        test_a_project_with_no_taxonomy_binds_every_role,
        test_a_shared_slice_is_refused_when_no_owner_is_bound,
        test_an_unbound_owner_with_a_directory_already_is_reindexed_from_shared_with,
        test_an_unbound_owner_of_a_claim_moved_by_merge_target_is_not_indexed,
        test_an_unbound_owner_keeps_its_index_entry_for_a_shared_domain_slice,
        test_an_anchor_that_resolves_is_not_replaced_by_one_that_does_not,
        test_an_incoming_anchor_that_resolves_stands_and_so_does_one_that_cannot_be_judged,
        test_a_resolving_corpus_anchor_is_kept_over_any_replacement_that_is_gone,
        test_a_checkout_given_by_working_copy_project_dir_is_where_the_guard_judges,
        test_a_working_copy_project_dir_that_is_no_directory_is_refused_with_its_name,
        test_the_own_project_form_and_the_malformed_working_copy_arguments,
        test_a_stale_bare_agent_fabric_anchor_never_replaces_the_resolving_prefixed_one,
        test_a_bare_agent_fabric_anchor_that_resolves_in_the_control_plane_is_written_prefixed,
        test_a_slash_form_of_a_project_path_never_replaces_the_curated_named_anchor,
        test_a_claim_keeps_the_sections_anchor_order_and_a_removal_alone_is_the_authors,
        test_a_bare_project_path_with_no_standing_section_is_written_named_when_it_resolves,
        test_a_re_homed_roles_earlier_project_copy_is_retired_and_nothing_else_is,
        test_the_control_planes_own_bundle_never_rewrites_a_bare_agent_fabric_anchor_and_an_escape_is_no_link,
        test_a_re_homed_role_with_a_domain_claim_still_has_its_stale_project_slices_retired,
        test_a_re_homed_roles_claim_co_owned_by_a_bound_role_does_not_keep_its_stale_copy_and_a_corrupt_crossref_of_it_is_no_refusal,
        test_a_refused_run_deletes_no_retired_copy,
        test_a_link_in_a_code_span_is_not_cited,
        test_a_toml_array_header_in_a_code_span_is_not_cited,
        test_a_title_made_one_line_is_told_for_a_slice_written_with_an_unbound_co_owner,
        test_a_title_made_one_line_is_told_as_hygiene_leaves_it_and_not_for_a_refused_claim,
        test_a_title_with_an_escaped_break_holds_the_drain_naming_its_memory_and_a_clean_one_passes,
        test_a_break_in_a_title_does_not_split_the_heading_or_cut_the_index_entry,
        test_a_refusal_before_the_hygiene_screen_does_not_print_a_banned_name_from_a_claim,
        test_a_banned_text_that_repr_would_escape_is_screened_before_it_is_quoted,
        test_the_rehome_refusal_does_not_print_a_banned_role_or_owner,
        test_an_anchor_refusal_does_not_print_a_banned_name_from_a_claim,
        test_a_valid_role_id_that_is_a_banned_name_is_screened_in_an_anchor_refusal,
        test_a_role_id_refusal_does_not_print_a_banned_name,
        test_f1_a_banned_topic_or_title_reaches_neither_the_report_nor_the_commit_body_nor_stderr,
        test_f2_a_collision_in_the_rehome_pass_is_decided_by_the_owner_and_the_rerun_carries_it,
        test_f6_the_rehome_pass_updates_the_control_planes_report_in_its_record_keys_only,
        test_f6_with_no_report_of_its_own_the_rehome_pass_writes_only_its_record_keys,
        test_a_drop_in_the_rehome_pass_is_carried_in_the_control_planes_own_report,
        test_a_dropped_collisions_that_is_no_list_stops_the_run_before_the_rehome_pass_writes,
        test_a_rehome_drop_ends_in_the_projects_report_when_the_owner_ends_it,
        test_f6_an_unreadable_control_plane_report_is_refused_and_left_as_it_is,
        test_f3_what_the_rehome_pass_replaced_is_recorded_in_the_control_planes_report_and_a_replay_keeps_it,
        test_f4_the_notes_of_the_rehome_pass_reach_the_projects_report_and_its_files_are_checked_for_links,
        test_a_rehome_collision_decision_reaches_the_control_planes_own_report,
        test_an_unreadable_report_of_the_drained_project_is_refused_and_left_as_it_is,
        test_the_commit_body_counts_what_was_rehomed,
        test_the_commit_body_names_a_retired_copy,
        test_a_cross_topic_rewrite_in_a_rehomed_pass_is_said,
        test_a_rehomed_claim_the_control_planes_pass_rejects_is_no_rehomed_row,
    ]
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
