#!/usr/bin/env python3
"""Behavioural tests for tools/fabric/assemble.py and tools/fabric/lint.py.

Stdlib only; runnable as `python3 test_assemble.py` or under pytest.

The assembler's value is that it is boring: distillers judge, and this puts
the results in the same place every time. So the cases here are about the
properties that make a drain reviewable — identical claims producing an
identical tree, an index that cannot drift from the files beside it, a
slice that splits before it grows past what a session can afford to load —
plus the two refusals that must never be silent: content that should not be
committed, and knowledge quietly duplicated into two roles that will
disagree later.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from instance_fixtures import OperatorAbsent, own_instance_tree, skip_line  # noqa: E402 — tests/, the script's own directory
own_instance_tree()

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import isolated_state  # noqa: E402,F401 — a throwaway AGENT_FABRIC_STATE_DIR for every subprocess
ASSEMBLE = os.path.join(ROOT, "tools", "fabric", "assemble.py")
LINT = os.path.join(ROOT, "tools", "fabric", "lint.py")
SCHEMA_DIR = os.path.join(ROOT, "identities", "schemas")
PROMPT_DIR = os.path.join(ROOT, "identities", "prompt")


def lint_run(out: str) -> subprocess.CompletedProcess:
    """Lint over a throwaway fabric laid out as before step B: its instance data at the top, so the fixture
    exports it as the operator (a bare --fabric names the engine tree, whose operator/ the fixture has none of)."""
    env = {**os.environ, "AGENT_FABRIC_OPERATOR": out}
    return subprocess.run([sys.executable, LINT, "--fabric", out, "--working-copy", f"{PROJECT}={working_copy(out)}"],
                          capture_output=True, text=True, env=env)


def lint_inputs(out: str) -> None:
    """The committed inputs lint wants beyond what the assembler writes:
    the real schemas, and the launch-prompt sections (identities/prompt/,
    checked by name)."""
    if os.path.isdir(SCHEMA_DIR):
        shutil.copytree(SCHEMA_DIR, os.path.join(out, "identities", "schemas"), dirs_exist_ok=True)
    if os.path.isdir(PROMPT_DIR):
        shutil.copytree(PROMPT_DIR, os.path.join(out, "identities", "prompt"), dirs_exist_ok=True)
    # Lint requires the control agent's unit (bootstrap installs it on every account).
    unit = os.path.join(ROOT, "runtime", "control", "agent-fabric-agentd.service")
    os.makedirs(os.path.join(out, "runtime", "control"), exist_ok=True)
    shutil.copy2(unit, os.path.join(out, "runtime", "control", "agent-fabric-agentd.service"))

OBSERVATIONS = [
    {"content_hash": "h1", "clone_id": "clone-aaa", "host": "hostA"},
    {"content_hash": "h2", "clone_id": "clone-bbb", "host": "hostB"},
    {"content_hash": "h3", "clone_id": None, "host": "hostA"},
]
REFERENCES = {
    "h1": {"adrs": ["ADR-054"], "prs": ["#428"]},
    "h2": {"migrations": ["migration-007"]},
}


def claims(role: str, items: list[dict]) -> dict:
    return {"role": role, "telemetry": {"observations_in": 10, "admitted": len(items),
                                        "rejected": 3}, "claims": items}


def build(tmp: str, claim_files: dict[str, dict]) -> tuple[str, str, str]:
    drain = os.path.join(tmp, "drain")
    claims_dir = os.path.join(tmp, "claims")
    out = os.path.join(tmp, "roles")
    os.makedirs(drain, exist_ok=True)
    os.makedirs(claims_dir, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(drain, "references.json"), "w", encoding="utf-8") as fh:
        json.dump(REFERENCES, fh)
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        for row in OBSERVATIONS:
            fh.write(json.dumps(row) + "\n")
    for role, payload in claim_files.items():
        with open(os.path.join(claims_dir, f"{role}.json"), "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
    return drain, claims_dir, out


PROJECT = "demo"


def working_copy(out: str) -> str:
    """The demo project's checkout: project memory lives IN the project, under
    <working copy>/.agent-fabric/memory/. Kept beside the throwaway fabric root."""
    return os.path.join(out, "wc-" + PROJECT)


HYGIENE = {"patterns": [{"pattern": "\\bspringfield\\b", "flags": "i", "label": "city name"}]}


def run_assemble(drain: str, claims_dir: str, out: str, *extra: str) -> subprocess.CompletedProcess:
    """`out` is a throwaway agent-fabric root; domain slices land under its
    memory/domains/<role>/, project slices under the demo working copy's
    .agent-fabric/memory/<role>/. The working copy carries the project's
    hygiene list (a city name), as a real one does."""
    os.makedirs(os.path.join(working_copy(out), ".agent-fabric"), exist_ok=True)
    hyg = os.path.join(working_copy(out), ".agent-fabric", "hygiene.json")
    if not os.path.exists(hyg):
        with open(hyg, "w", encoding="utf-8") as fh:
            json.dump(HYGIENE, fh)
    return subprocess.run(
        [sys.executable, ASSEMBLE, "--claims", claims_dir, "--drain", drain,
         "--fabric", out, "--project", PROJECT, "--working-copy", working_copy(out),
         "--stamp", "2026-01-01", *extra],
        capture_output=True, text=True,
    )


def dom(out: str, role: str, *rest: str) -> str:
    return os.path.join(out, "memory", "domains", role, *rest)


def proj(out: str, role: str, *rest: str) -> str:
    return os.path.join(working_copy(out), ".agent-fabric", "memory", role, *rest)


def ident(out: str, role: str, *rest: str) -> str:
    # Authored identity is never created by the assembler; the fixture
    # makes room for a hand-written charter.
    os.makedirs(os.path.join(out, "identities", "roles", role), exist_ok=True)
    return os.path.join(out, "identities", "roles", role, *rest)


def shared_path(out: str, filename: str) -> str:
    return os.path.join(out, "memory", "shared", filename)


def report_path(out: str) -> str:
    """The drain report lives with the project memory it describes."""
    return os.path.join(working_copy(out), ".agent-fabric", "memory", "last-drain-report.json")


def writers_of(out: str) -> dict:
    """Who last wrote each section: since j360 the drain's writers file beside the report, not a key of it."""
    writers = json.loads(read(os.path.join(os.path.dirname(report_path(out)), "drain-writers.json")))
    operator = os.path.join(out, "memory", "drain-writers.json")   # the fixture's operator tree is `out` (AGENT_FABRIC_OPERATOR)
    if os.path.exists(operator):
        writers.update({"operator/" + k: v for k, v in json.loads(read(operator)).items()})
    return writers


def with_writers(out: str) -> dict:
    """The report as it was before j360 held it: its `section_writers` key joined in from the writers file."""
    return dict(json.loads(read(report_path(out))), section_writers=writers_of(out))


def walk_role(out: str, role: str):
    """Every file a role's knowledge is spread over: its domain and project directories."""
    for base in (dom(out, role), proj(out, role)):
        yield from os.walk(base)


def read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def test_places_claims_and_writes_provenance(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "ble", "title": "Advertisements are one-way",
         "body": "A passive beacon emits and never listens.", "evidence": ["h1", "h2"],
         "citations": {"adrs": ["ADR-054"]}},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    slice_path = dom(out, "alpha", "domain.md")
    text = read(slice_path)
    assert "role: alpha" in text and "class: domain" in text
    assert "derived_from:" in text and "- h1" in text
    # Provenance must name the clones, so a claim stays traceable after the
    # source store is gone.
    assert "clone-aaa" in text and "clone-bbb" in text
    assert "ADR-054" in text


def test_unresolved_origin_is_stated_not_invented(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "x", "body": "b", "evidence": ["h3"]},
    ])})
    run_assemble(drain, claims_dir, out)
    assert "unresolved" in read(dom(out, "alpha", "domain.md"))


def test_index_lists_every_slice(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "First", "body": "b", "evidence": ["h1"]},
        {"class": "domain", "topic": "two", "title": "Second", "body": "b", "evidence": ["h1"]},
        {"class": "workflow", "topic": "how", "title": "Third", "body": "b", "evidence": ["h2"]},
    ])})
    run_assemble(drain, claims_dir, out)
    index = read(proj(out, "alpha", "INDEX.md"))
    assert "domain/one.md" in index and "domain/two.md" in index
    assert "workflow.md" in index
    # The description is the retrieval cue: without it the index is a file
    # listing, and a session has no basis for choosing what to open.
    assert "First" in index and "Third" in index


def test_a_project_index_leaves_out_fabric_coordinators_domain_slices(tmp: str) -> None:
    """The owner's rule (2026-11-14): fabric-coordinator's domain slices are reviews of external tools whose cues name
    projects a managed repository has nothing to do with; its INDEX lists only the role's project-scoped slices.
    Another role's domain slice and fabric-coordinator's own workflow slice stay (the positive controls)."""
    drain, claims_dir, out = build(tmp, {
        "fabric-coordinator": claims("fabric-coordinator", [
            {"class": "domain", "topic": "ext", "title": "Review of an external tool", "body": "b", "evidence": ["h1"]},
            {"class": "workflow", "topic": "how", "title": "How the coordinator folds", "body": "b", "evidence": ["h2"]},
        ]),
        "alpha": claims("alpha", [
            {"class": "domain", "topic": "one", "title": "Alpha field fact", "body": "b", "evidence": ["h3"]},
        ]),
    })
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    coordinator = read(proj(out, "fabric-coordinator", "INDEX.md"))
    assert "Review of an external tool" not in coordinator and "## domain" not in coordinator
    assert "How the coordinator folds" in coordinator
    # The slice itself is still written: only the project's index stops naming it.
    assert os.path.exists(dom(out, "fabric-coordinator", "domain.md"))
    assert "Alpha field fact" in read(proj(out, "alpha", "INDEX.md"))


def test_agent_fabrics_own_index_keeps_fabric_coordinators_domain_slices(tmp: str) -> None:
    """The mirror of the case above: the rule is for a project's index, not the control plane's own."""
    drain, claims_dir, out = build(tmp, {"fabric-coordinator": claims("fabric-coordinator", [
        {"class": "domain", "topic": "ext", "title": "Review of an external tool", "body": "b", "evidence": ["h1"]},
    ])})
    wc = os.path.join(out, "wc-fabric")
    os.makedirs(os.path.join(wc, ".agent-fabric"))
    with open(os.path.join(wc, ".agent-fabric", "taxonomy.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "project": "agent-fabric", "roles": [{"id": "fabric-coordinator"}]}, fh)
    proc = subprocess.run([sys.executable, ASSEMBLE, "--claims", claims_dir, "--drain", drain, "--fabric", out,
                           "--project", "agent-fabric", "--working-copy", wc, "--stamp", "2026-01-01"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    index = read(os.path.join(wc, ".agent-fabric", "memory", "fabric-coordinator", "INDEX.md"))
    assert "Review of an external tool" in index and "## domain" in index, index


def test_index_banner_names_which_sections_load_when(tmp: str) -> None:
    # The banner says what a session is given — the charter and brief, the
    # remit and this index's pointer — and that a workflow slice is read
    # before the work it governs. It once claimed the hook gave every
    # workflow slice, which no hook did.
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "how", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    run_assemble(drain, claims_dir, out)
    index = read(proj(out, "alpha", "INDEX.md"))
    assert "is given" in index and "launch prompt" in index and "session-start hook" in index, index
    assert "Everything below loads on demand" not in index, index
    # And it never again claims the hook gives the workflow slices, which
    # no hook does (ADR-013 §7): they are cued, read before the work.
    assert "every `workflow` slice (from the session-start hook)" not in index, index
    assert "nothing below" in index and "before that work" in index, index


def test_committed_indexes_carry_the_banner_the_assembler_emits(tmp: str) -> None:
    """The committed tree must match what a drain would write.

    INDEX.md is generated, so the banner exists in two places: this
    assembler, and ten committed files. Nothing else compares them — and a
    generator that disagrees with the tree beside it is exactly the defect
    that stranded the tier-1 workflow slices, one level up.
    """
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "how", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    run_assemble(drain, claims_dir, out)
    generated = read(proj(out, "alpha", "INDEX.md"))

    # The banner is the block between the H1 and the first section heading.
    body = generated.split("# alpha — knowledge index\n", 1)[1]
    banner = body.split("\n## ", 1)[0].strip()
    assert banner, generated

    # The committed project indexes of this repository's own corpus, in the operator's projects/agent-fabric/memory/ (the
    # tree holds only the pointer to it, agent-fabric ADR-075), which is live operator data (ADR-045 rule 3). A managed
    # project's are checked in that project by lint.
    import roots
    from instance_fixtures import OPERATOR, live
    roles_dir = live(roots.project_memory("agent-fabric", root=OPERATOR))   # OperatorAbsent: main() counts it skipped
    committed = sorted(
        os.path.join(roles_dir, d, "INDEX.md") for d in os.listdir(roles_dir)
        if os.path.isfile(os.path.join(roles_dir, d, "INDEX.md")))
    assert committed, "no committed role indexes found"
    # The banner before move-plan step D named only ../agent-fabric/: the committed indexes keep it until the first
    # drain after step E renders them again (layout.legacy_link_rels says the same of their links). That drain
    # retires this second banner, and the test holds the tree to the generator alone again.
    pre_step_d = banner.replace(
        "control plane checked out beside it, and `../blueteam-fabric/` the\n"
        "operator's repository beside that, which holds the roles, the\n"
        "domain and shared memory and the other instance data.",
        "control plane checked out beside it.")
    assert pre_step_d != banner, "the pre-step-D banner is no longer derived from the generator's"
    for path in committed:
        text = read(path)
        assert banner in text or pre_step_d in text, (
            f"{os.path.relpath(path, roles_dir)} does not carry the assembler's "
            f"current banner — regenerate it or revert the generator:\n{banner}")


def test_fabric_links_use_the_sibling_prefix_even_when_the_checkout_is_nested(tmp: str) -> None:
    """CI checks agent-fabric out INSIDE the working copy. A fabric file is
    still linked through the sibling checkout that holds it: the operator's
    slice as ../blueteam-fabric/<path> (move-plan step D), the engine's own file
    as ../agent-fabric/<path>. The prefix names the layout the adapters assume,
    never where this run put the checkout. Caught live: an index linted clean
    beside a sibling checkout and drifted in CI."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    import importlib
    layout = importlib.import_module("layout")
    import roots
    wc = os.path.join(tmp, "wc")
    nested_fabric = os.path.join(wc, "_agent-fabric")
    operator = os.path.join(tmp, "operator")
    domain_dir = roots.memory_dir("domains", "web-dev", root=operator)
    os.makedirs(domain_dir)
    os.makedirs(os.path.join(wc, ".agent-fabric", "memory", "web-dev"))
    template = os.path.join(nested_fabric, "identities", "prompt", "team.md")
    os.makedirs(os.path.dirname(template))
    open(template, "w").close()
    saved = layout.FABRIC_ROOT, os.environ.get(roots.ENV_OPERATOR)
    try:
        layout.FABRIC_ROOT = nested_fabric
        os.environ[roots.ENV_OPERATOR] = operator
        layout.set_working_copy("demo", wc)
        slice_ = os.path.join(domain_dir, "x.md")
        open(slice_, "w").close()
        assert layout.link_rel(slice_, "demo") == "../blueteam-fabric/memory/domains/web-dev/x.md"
        assert layout.link_rel(template, "demo") == "../agent-fabric/identities/prompt/team.md"
        own = os.path.join(wc, ".agent-fabric", "memory", "web-dev", "y.md")
        assert layout.link_rel(own, "demo") == ".agent-fabric/memory/web-dev/y.md"
        assert layout.resolve_link("../blueteam-fabric/memory/domains/web-dev/x.md", "demo") == slice_
        # An index rendered before step D keeps the old spelling until a drain renders it again: it is read alike.
        assert layout.legacy_link_rels(slice_, "demo") == ["../agent-fabric/memory/domains/web-dev/x.md"]
        assert layout.legacy_link_rels(template, "demo") == [] and layout.legacy_link_rels(own, "demo") == []
        assert layout.resolve_link("../agent-fabric/memory/domains/web-dev/x.md", "demo") == slice_
        assert layout.resolve_link("../agent-fabric/identities/prompt/team.md", "demo") == template
        # The fabric's own view labels an operator file as its place in the engine, with no project.
        assert layout.link_rel(slice_) == "memory/domains/web-dev/x.md"
        # agent-fabric's own index linked the operator's files bare, through step B's shims, which are gone.
        layout.set_working_copy("agent-fabric", nested_fabric)
        assert layout.link_rel(slice_, "agent-fabric") == "../blueteam-fabric/memory/domains/web-dev/x.md"
        assert layout.legacy_link_rels(slice_, "agent-fabric") == ["memory/domains/web-dev/x.md"]
        assert layout.resolve_link("memory/domains/web-dev/x.md", "agent-fabric") == slice_
        assert layout.resolve_link("identities/prompt/team.md", "agent-fabric") == template
    finally:
        layout.FABRIC_ROOT = saved[0]
        if saved[1] is None:
            os.environ.pop(roots.ENV_OPERATOR, None)
        else:
            os.environ[roots.ENV_OPERATOR] = saved[1]
        layout.set_working_copy("demo", None)
        layout.set_working_copy("agent-fabric", None)


def test_drain_report_carries_the_watermark_forward(tmp: str) -> None:
    """The committed record must answer "since when" for the next drain.

    The watermark was written only into the drain directory's
    harvest-report.json, which is temporary. Losing it meant the next cycle
    had nothing but the stamp date to work back from, by hand, per store.
    """
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"host": "boxA", "database": "/home/someone/.claude-mem/claude-mem.db",
                   "since_watermark": 1000, "next_watermark": 2500,
                   "counts": {"provisional_agent": 0, "in_scope": 7}}, fh)
    run_assemble(drain, claims_dir, out)
    report = json.loads(read(report_path(out)))

    # .get throughout: a missing key must fail this test with a readable
    # message, not raise KeyError and abort the whole suite behind it.
    # Keyed agent@host: every account on a host has its own store.
    assert list((report.get("watermarks") or {}).values()) == [2500] and \
        all(k.endswith("@boxA") for k in report["watermarks"]), report.get("watermarks")
    harvest = report.get("harvest") or {}
    assert harvest.get("next_watermark") == 2500, harvest
    assert harvest.get("since_watermark") == 1000, harvest
    assert harvest.get("host") == "boxA", harvest
    # An absolute path into somebody's home must not be committed.
    assert "database" not in harvest, harvest
    assert "/home/someone" not in read(report_path(out))


def test_the_drain_report_lists_the_memory_marks_and_call_counts(tmp: str) -> None:
    """The harvest carries what the memory server wrote in an account's state (memory_use.py): marks.jsonl and the
    harvest report's memory_use. The committed report lists the marks by section id and the counts per source, a
    re-run of a bundle adds no mark twice, a note passes the hygiene every committed text passes, and a drain without
    them says nothing about them."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    use = {"since_ms": 0, "until_ms": 5, "calls": {"memory_find": 3, "memory_read": 1}, "zero_hit_finds": 1,
           "finds_followed_by_read": 1, "ids_read": {"f:domains/alpha/domain/one#1": 1}, "marks": 3, "unreadable_lines": 0,
           "notes_withheld": 0}
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"host": "boxA", "agent": "dev-01", "since_watermark": 0, "next_watermark": 5, "memory_use": use,
                   "counts": {"provisional_agent": 0, "in_scope": 1}}, fh)
    rows = [{"t": "2026-10-10T07:00:00Z", "id": "f:domains/alpha/domain/one#1", "verdict": "stale", "note": "moved"},
            {"t": "2026-10-10T07:01:00Z", "id": "f:domains/alpha/domain/one#1", "verdict": "helpful", "note": ""},
            {"t": "2026-10-10T07:02:00Z", "id": "p:alpha/solution/two#2", "verdict": "wrong", "note": "seen in Springfield"},
            {"t": "2026-10-10T07:03:00Z", "id": "p:alpha/solution/two#2", "verdict": "bogus", "note": "not a verdict"}]
    with open(os.path.join(drain, "marks.jsonl"), "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
        fh.write("not json\n")
    assert run_assemble(drain, claims_dir, out).returncode == 0
    report = json.loads(read(report_path(out)))
    marks = report.get("memory_marks") or {}
    assert sorted(marks) == ["f:domains/alpha/domain/one#1", "p:alpha/solution/two#2"], marks
    assert [m["verdict"] for m in marks["f:domains/alpha/domain/one#1"]] == ["stale", "helpful"], marks
    assert all(m["agent"] == "dev-01" for ms in marks.values() for m in ms) and len(marks["p:alpha/solution/two#2"]) == 1, marks
    assert "Springfield" not in read(report_path(out)) and "[redacted]" in marks["p:alpha/solution/two#2"][0]["note"], "a note skipped the hygiene list"
    assert report.get("memory_use") == {"dev-01@boxA": use}, report.get("memory_use")
    assert report.get("memory_retrieval") == {"dev-01": {
        "finds": 3, "zero_hit_finds": 1, "zero_hit_share": 0.333, "finds_followed_by_read": 1, "read_through": 0.333, "reads": 1,
        "indexes": 0, "marks": 3, "refused": 0, "hosts": ["boxA"], "since_ms": 0, "until_ms": 5}}, report.get("memory_retrieval")
    assert report.get("memory_helpful") == {"f:domains/alpha/domain/one#1": 1}, report.get("memory_helpful")
    assert run_assemble(drain, claims_dir, out).returncode == 0
    again = json.loads(read(report_path(out)))
    assert again["memory_marks"] == marks, "re-running a bundle added its marks twice"
    assert again["memory_helpful"] == report["memory_helpful"], "re-running a bundle counted a helpful mark twice"
    # A second bundle of the same stamp (another host's marks): the count is over the merged marks, not this run's alone.
    drain_b, claims_b, _ = build(os.path.join(tmp, "second"), {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]}])})
    with open(os.path.join(drain_b, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"host": "boxB", "agent": "dev-02", "since_watermark": 0, "next_watermark": 5, "memory_use": use,
                   "counts": {"provisional_agent": 0, "in_scope": 1}}, fh)
    with open(os.path.join(drain_b, "marks.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"t": "2026-10-10T08:00:00Z", "id": "f:domains/alpha/domain/one#1", "verdict": "helpful", "note": ""}) + "\n")
    assert run_assemble(drain_b, claims_b, out).returncode == 0
    assert json.loads(read(report_path(out)))["memory_helpful"] == {"f:domains/alpha/domain/one#1": 2}, "the count is not over the merged marks"
    # A drain that carries none lists none.
    drain2, claims2, out2 = build(os.path.join(tmp, "plain"), {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]}])})
    assert run_assemble(drain2, claims2, out2).returncode == 0
    plain = json.loads(read(report_path(out2)))
    assert plain["memory_marks"] == {} and plain["memory_use"] == {}, (plain["memory_marks"], plain["memory_use"])
    assert plain["memory_retrieval"] == {} and plain["memory_helpful"] == {}, (plain["memory_retrieval"], plain["memory_helpful"])


def test_helpful_marks_are_counted_per_section_and_only_those(tmp: str) -> None:
    """ADR-050 rule 5: the drain report counts a section's helpful marks; an id with none is absent, and stale/wrong are
    routed (not counted), so a section marked only stale or wrong is not in the count."""
    sys.path.insert(0, os.path.join(os.path.dirname(ASSEMBLE)))
    from assembler import report as rep  # noqa: PLC0415 - the tool dir is put on the path just above
    row = lambda verdict: {"agent": "dev-01", "t": "2026-10-10T07:00:00Z", "verdict": verdict, "note": ""}  # noqa: E731
    marks = {"p:x/y#2": [row("helpful"), row("stale"), row("helpful")], "f:a/b#1": [row("helpful")],
             "f:c/d#1": [row("stale"), row("wrong")], "f:e/f#1": []}
    assert rep.helpful_counts(marks) == {"f:a/b#1": 1, "p:x/y#2": 2}, rep.helpful_counts(marks)
    assert list(rep.helpful_counts(marks)) == ["f:a/b#1", "p:x/y#2"], "sorted by id, so the report is byte-stable"
    assert rep.helpful_counts({}) == {}


def test_the_retrieval_summary_is_per_login_over_hosts_and_says_unknown_when_there_was_no_find(tmp: str) -> None:
    """ADR-049 rule 7 for the owner: per login the finds, the zero-hit share and the read-through, summed over the hosts the
    login works on (one window each), counts only; a login with no find has no share, not a share of 0."""
    sys.path.insert(0, os.path.join(os.path.dirname(ASSEMBLE)))
    from assembler import report as rep  # noqa: PLC0415 - the tool dir is put on the path just above
    use = lambda finds, zero, followed, reads=0, marks=0, errors=0, since=10, until=20, indexes=0: {  # noqa: E731
        "since_ms": since, "until_ms": until, "calls": {"memory_find": finds, "memory_read": reads, "memory_index": indexes}, "zero_hit_finds": zero,
        "finds_followed_by_read": followed, "ids_read": {"f:x/y#1": reads}, "marks": marks, "errors": errors,
        "queries": ["SENTINEL-QUERY-TEXT"]}
    got = rep.retrieval_summary({"dev-01@boxA": use(4, 1, 2, reads=3, marks=1), "dev-01@boxB": use(6, 2, 1, reads=1, errors=2, since=5, until=30, indexes=2),
                                 "dev-02@boxA": use(0, 0, 0, reads=2), "dev-03@boxA#projects-root": use(2, 2, 0)})
    assert got["dev-01"] == {"finds": 10, "zero_hit_finds": 3, "zero_hit_share": 0.3, "finds_followed_by_read": 3, "read_through": 0.3,
                             "reads": 4, "indexes": 2, "marks": 1, "refused": 2, "hosts": ["boxA", "boxB"], "since_ms": 5, "until_ms": 30}, got["dev-01"]
    assert got["dev-02"]["zero_hit_share"] is None and got["dev-02"]["read_through"] is None and got["dev-02"]["reads"] == 2, got["dev-02"]
    assert got["dev-03"]["zero_hit_share"] == 1.0 and got["dev-03"]["hosts"] == ["boxA"], got["dev-03"]
    assert list(got) == ["dev-01", "dev-02", "dev-03"] and "ids_read" not in json.dumps(got) and "f:x/y" not in json.dumps(got) and "SENTINEL" not in json.dumps(got), "neither section ids nor query text are in the summary"
    assert rep.retrieval_summary({}) == {} and rep.retrieval_summary({"x@h": "not a dict", "y@h": {"calls": 5}}) == {}, "a source that is not counts is skipped"
    # Through a real drain: two bundles of one stamp (two hosts, one login) are summed, and the run says it on stdout.
    drain_a, claims_a, out = build(os.path.join(tmp, "a"), {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]}])})
    # The drain stores a bundle's memory_use as it is (the harvester is what keeps query text out), so this half feeds counts only.
    for host, counts in (("boxA", use(4, 1, 2, reads=3)), ("boxB", use(6, 2, 1, reads=1))):
        counts.pop("queries")
        drain, claims_dir, _ = build(os.path.join(tmp, host), {"alpha": claims("alpha", [
            {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]}])})
        with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
            json.dump({"agent": "dev-01", "host": host, "since_watermark": 0, "next_watermark": 5, "memory_use": counts,
                       "counts": {"provisional_agent": 0, "in_scope": 1}}, fh)
        proc = run_assemble(drain, claims_dir, out)
        assert proc.returncode == 0, proc.stderr
    summary = json.loads(read(report_path(out)))["memory_retrieval"]["dev-01"]
    assert summary["finds"] == 10 and summary["hosts"] == ["boxA", "boxB"] and summary["zero_hit_share"] == 0.3, summary
    assert "memory: dev-01 10 finds, zero-hit 30%, read-through 30%, 4 reads, 0 marks" in proc.stdout, proc.stdout
    blob = json.dumps(json.loads(read(report_path(out)))["memory_retrieval"])
    assert "SENTINEL" not in read(report_path(out)), "no query text in the report"
    assert "SENTINEL" not in blob and "f:x/y" not in blob, "no query text or section id in the retrieval summary"


def test_drain_report_records_unattributable_rows(tmp: str) -> None:
    # A row that resolves to no clone is reported provisional and never
    # guessed — but nothing downstream read the tally, so a drain in which
    # every row was unattributable landed looking exactly like a clean one.
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"host": "boxA", "since_watermark": 0, "next_watermark": 9,
                   "counts": {"provisional_agent": 41, "in_scope": 41}}, fh)
    run_assemble(drain, claims_dir, out)
    report = json.loads(read(report_path(out)))
    harvest = report.get("harvest") or {}
    assert harvest.get("provisional_agent") == 41, harvest
    assert harvest.get("in_scope") == 41, harvest


def test_drain_report_carries_the_reflection_count(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"host": "boxA", "since_watermark": 0, "next_watermark": 9,
                   "counts": {"provisional_agent": 0, "in_scope": 4, "reflection": 3}}, fh)
    run_assemble(drain, claims_dir, out)
    harvest = json.loads(read(report_path(out))).get("harvest") or {}
    assert harvest.get("reflection") == 3, harvest


def test_drain_report_tolerates_a_drain_with_no_harvest_report(tmp: str) -> None:
    # A hand-built drain directory is legitimate — the assembler must not
    # require the harvester to have run, only benefit from it when it did.
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(read(report_path(out)))
    assert report.get("harvest", "MISSING") is None, report.get("harvest", "MISSING")
    assert report.get("watermarks", "MISSING") == {}, report.get("watermarks", "MISSING")


def test_unattributable_rows_warn_loudly_but_do_not_fail_the_drain(tmp: str) -> None:
    """Provisional bindings are reported, never guessed — and never a gate.

    Gating would refuse valid knowledge over a registry gap the assembler
    cannot fix: a clone mints its own id, so it cannot be minted from here.
    """
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"host": "boxA", "since_watermark": 0, "next_watermark": 9,
                   "counts": {"provisional_agent": 41, "in_scope": 60}}, fh)
    proc = run_assemble(drain, claims_dir, out)

    assert proc.returncode == 0, "an unattributable row is knowledge, not a failure"
    assert "PROVISIONAL BINDINGS" in proc.stderr, proc.stderr
    assert "41 of 60" in proc.stderr, proc.stderr
    # The remedy has to be in the message: it is not doable from here.
    assert "harvest_memory.py" in proc.stderr, proc.stderr


def test_a_fully_attributed_drain_says_nothing_about_bindings(tmp: str) -> None:
    # A warning that fires on a clean drain is noise, and noise is how a real
    # one gets ignored.
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"host": "boxA", "since_watermark": 0, "next_watermark": 9,
                   "counts": {"provisional_agent": 0, "in_scope": 60}}, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "PROVISIONAL" not in proc.stderr, proc.stderr


def test_output_is_byte_stable(tmp: str) -> None:
    """The same drain assembled twice is the same tree — every file, and no
    new one. The bodies are sized so the slice sits past HALF its budget:
    with tiny bodies this case passed while a re-run of a real drain split
    the slice into `-2` (2026-09-17), because the carried sections and the
    same claims re-rendered were both counted toward the budget."""
    body = ("A durable fact about the field, stated once. " * 60).strip()
    payload = {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": f"Fact {i}", "body": body, "evidence": ["h1"]}
        for i in range(2)
    ] + [
        {"class": "solution", "topic": "two", "title": "U", "body": body, "evidence": ["h2"]},
    ])}
    drain, claims_dir, out = build(tmp, payload)
    run_assemble(drain, claims_dir, out)
    def snapshot() -> dict[str, str]:
        return {os.path.join(d, n): read(os.path.join(d, n)) for d, _ds, fs in os.walk(out) for n in fs}
    first = snapshot()
    assert not [p for p in first if p.endswith("-2.md")], "the fixture must fit one part on the first run"
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    second = snapshot()
    assert set(second) == set(first), f"files appeared or vanished: {sorted(set(second) ^ set(first))}"
    for path, before in first.items():
        assert second[path] == before, f"{path} differs between identical runs"


def test_slice_splits_when_it_exceeds_budget(tmp: str) -> None:
    big = "x " * 3000  # comfortably past a small budget
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "big", "title": "A", "body": big, "evidence": ["h1"]},
        {"class": "domain", "topic": "big", "title": "B", "body": big, "evidence": ["h2"]},
    ])})
    run_assemble(drain, claims_dir, out, "--budget", "500")
    files = sorted(os.listdir(dom(out, "alpha", "domain")))
    assert len(files) >= 2, f"expected a split, got {files}"


def test_budget_accounts_for_what_merge_mode_carries(tmp: str) -> None:
    """Each drain split its OWN claims correctly, then merge mode added every
    earlier section back underneath.

    So a slice crept past the budget across cycles while no single run ever
    looked wrong — until the mandatory lint budget check failed on a tree
    nobody had touched. The split has to size the combined old-and-new body.
    """
    big = "y " * 900
    first = {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grow", "title": "First", "body": big,
         "evidence": ["h1"]},
    ])}
    drain, claims_dir, out = build(tmp, first)
    run_assemble(drain, claims_dir, out, "--budget", "500")

    # A second, separately-small drain into the SAME topic.
    second = claims("alpha", [
        {"class": "domain", "topic": "grow", "title": "Second", "body": big,
         "evidence": ["h2"]},
    ])
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(second, fh)
    proc = run_assemble(drain, claims_dir, out, "--budget", "500")
    assert proc.returncode == 0, proc.stderr

    # Whichever layout it chose, no single slice may exceed the budget.
    limit = 500 * 4
    oversized = []
    for dirpath, _dirs, files in walk_role(out, "alpha"):
        for name in files:
            if not name.endswith(".md") or name == "INDEX.md":
                continue
            full = os.path.join(dirpath, name)
            size = len(read(full))
            if size > limit * 1.5:      # generous: frontmatter is not free
                oversized.append((os.path.relpath(full, out), size))
    assert not oversized, f"a slice grew past its budget across drains: {oversized}"

    # And both drains' content still exists somewhere.
    everything = ""
    for dirpath, _dirs, files in walk_role(out, "alpha"):
        for name in files:
            everything += read(os.path.join(dirpath, name))
    assert "First" in everything and "Second" in everything, \
        "carrying must not be traded away for staying inside budget"


def test_claim_owned_by_two_roles_is_stored_once(tmp: str) -> None:
    shared_claim = {"class": "domain", "topic": "observability",
                    "title": "Dashboards are shared", "body": "One metrics stack serves both.",
                    "evidence": ["h1"], "shared_with": ["beta"]}
    drain, claims_dir, out = build(tmp, {
        "alpha": claims("alpha", [shared_claim]),
        "beta": claims("beta", [
            {"class": "workflow", "topic": "own", "title": "Own", "body": "b", "evidence": ["h2"]},
        ]),
    })
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    shared_file = shared_path(out, "domain-observability.md")
    assert os.path.exists(shared_file), "a multi-owner claim belongs in shared/"
    assert not os.path.exists(dom(out, "alpha", "domain.md")), \
        "it must not also be copied into the owning role"
    for role in ("alpha", "beta"):
        index = read(proj(out, role, "INDEX.md"))
        assert "shared/domain-observability.md" in index, f"{role} must point at the shared slice"


def test_shared_claims_reach_every_owner_crossref(tmp: str) -> None:
    """A multi-owner claim is routed OUT of per_role and into shared, and the
    citation graph iterated per_role alone.

    So every observation, ADR, PR and migration edge behind shared knowledge
    was missing from both owners' crossref.json. INDEX.md pointed at the
    shared slice correctly, which is what made it invisible: only a
    citation-graph query could see it, and it silently under-reported.
    """
    shared_claim = {"class": "domain", "topic": "observability",
                    "title": "Dashboards are shared", "body": "One metrics stack serves both.",
                    "evidence": ["h1"], "shared_with": ["beta"]}
    drain, claims_dir, out = build(tmp, {
        "alpha": claims("alpha", [shared_claim]),
        "beta": claims("beta", [
            {"class": "workflow", "topic": "own", "title": "Own", "body": "b", "evidence": ["h2"]},
        ]),
    })
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr

    # h1 carries ADR-054 and PR #428 per the fixture, so BOTH owners must be
    # able to answer "what backs my knowledge of ADR-054".
    for role in ("alpha", "beta"):
        with open(proj(out, role, "crossref.json"), encoding="utf-8") as fh:
            index = json.load(fh)["index"]
        assert "ADR-054" in index.get("adrs", {}), \
            f"{role} crossref lost the shared claim's ADR edge: {index}"
        node = index["adrs"]["ADR-054"]
        assert "h1" in node["observations"], node
        assert any("observability" in sl for sl in node["slices"]), node


def test_crossref_maps_artifacts_to_slices(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    run_assemble(drain, claims_dir, out)
    with open(proj(out, "alpha", "crossref.json"), encoding="utf-8") as fh:
        doc = json.load(fh)
    entry = doc["index"]["adrs"]["ADR-054"]
    assert entry["observations"] == ["h1"]
    assert entry["slices"] == ["domain:one"]


def test_an_empty_crossref_is_said_not_just_written(tmp: str) -> None:
    """A memory drain carries an empty references.json, so the graph it
    writes is empty; the file exists all the same and read as one that
    answers. The run says which index came out empty, and stays clean."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    with open(os.path.join(drain, "references.json"), "w", encoding="utf-8") as fh:
        json.dump({}, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    with open(proj(out, "alpha", "crossref.json"), encoding="utf-8") as fh:
        assert json.load(fh)["index"] == {}
    assert "CROSSREF EMPTY" in proc.stderr, proc.stderr
    assert ".agent-fabric/memory/alpha/crossref.json" in proc.stderr, proc.stderr


def test_a_crossref_with_entries_says_nothing(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "CROSSREF EMPTY" not in proc.stderr, proc.stderr


def test_merge_mode_preserves_earlier_drains(tmp: str) -> None:
    """The second drain renders only what it admitted. Writing that alone
    would delete what the first drain learned, so prior sections are carried
    forward and their provenance unions."""
    first = {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Learned in cycle one",
         "body": "The original finding.", "evidence": ["h1"]},
    ])}
    drain, claims_dir, out = build(tmp, first)
    run_assemble(drain, claims_dir, out)

    second = claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Learned in cycle two",
         "body": "A later, unrelated finding.", "evidence": ["h2"]},
    ])
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(second, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr

    text = read(dom(out, "alpha", "domain.md"))
    assert "Learned in cycle one" in text, "the earlier drain's claim was destroyed"
    assert "Learned in cycle two" in text, "the new claim is missing"
    assert "- h1" in text and "- h2" in text, "provenance must union across drains"


def test_index_keeps_slices_this_drain_did_not_touch(tmp: str) -> None:
    """Merge mode rewrites only the slices a claim touched. The index is the
    ONLY thing a session reads before deciding what to load, so an index built
    from just this run's writes silently retires every untouched slice. On the
    first drain everything is written and this cannot be seen; the second drain
    dropped 101 entries across ten roles before it was caught."""
    first = {"alpha": claims("alpha", [
        {"class": "domain", "topic": "kept", "title": "Learned in cycle one",
         "body": "b", "evidence": ["h1"]},
    ])}
    drain, claims_dir, out = build(tmp, first)
    run_assemble(drain, claims_dir, out)
    assert "domain.md" in read(proj(out, "alpha", "INDEX.md"))

    second = claims("alpha", [
        {"class": "workflow", "topic": "fresh", "title": "Learned in cycle two",
         "body": "b", "evidence": ["h2"]},
    ])
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(second, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr

    index = read(proj(out, "alpha", "INDEX.md"))
    assert "workflow.md" in index, "the new slice is missing from the index"
    assert "domain.md" in index, "an untouched slice vanished from the index"


def test_a_title_containing_a_newline_is_not_truncated(tmp: str) -> None:
    """`text.strip() != text` catches only leading and trailing whitespace, so
    an interior newline is written raw. parse_frontmatter then keeps the first
    line and silently drops the rest — and the index entry for that slice would
    differ depending on whether a drain touched it, since the write path has the
    full title and the on-disk scan reads only the truncated one."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "first line\nsecond line",
         "body": "b", "evidence": ["h1", "h2"]},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "TITLES WITH A LINE BREAK" in proc.stderr, proc.stderr   # told and refused; the file is still one line

    text = read(dom(out, "alpha", "domain.md"))
    meta = text.split("---")[1]
    desc = [l for l in meta.splitlines() if l.startswith("description:")]
    assert len(desc) == 1, f"description spilled across lines: {meta}"
    assert "second line" in desc[0], "the tail of the title was dropped from frontmatter"
    assert "second line" in read(proj(out, "alpha", "INDEX.md"))


def test_a_class_never_gets_both_a_flat_file_and_a_directory(tmp: str) -> None:
    """switch.py takes the directory branch and skips the flat file, so a class
    holding both has an unreachable half — at tier 1 that silently retires
    knowledge the index promises loads at activation. The layout must follow the
    TREE, not this drain's topic count, or a class that has already split gains a
    flat file the moment a later drain touches exactly one topic in it."""
    first = {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "aaa", "title": "A", "body": "b", "evidence": ["h1"]},
        {"class": "workflow", "topic": "bbb", "title": "B", "body": "b", "evidence": ["h2"]},
    ])}
    drain, claims_dir, out = build(tmp, first)
    run_assemble(drain, claims_dir, out)
    assert os.path.isdir(proj(out, "alpha", "workflow")), "expected a split class"

    second = claims("alpha", [
        {"class": "workflow", "topic": "aaa", "title": "A again", "body": "b", "evidence": ["h3"]},
    ])
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(second, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr

    flat = proj(out, "alpha", "workflow.md")
    assert not os.path.exists(flat), "a split class gained an unreachable flat file"
    assert "A again" in read(proj(out, "alpha", "workflow", "aaa.md"))


def test_a_hash_shaped_like_a_number_survives_the_frontmatter(tmp: str) -> None:
    """Content hashes are hex, so some are digits plus an `e` —
    `23258632804400e6` is a valid hash and a valid YAML float. Emitted bare it
    reads back as 2.3e+19 and the hash is gone. One reached a committed slice
    and lint caught it only as a type error on derived_from."""
    tricky = "23258632804400e6"
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b",
         "evidence": [tricky, "1234567890123456", "1.5", "true"]},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr

    text = read(dom(out, "alpha", "domain.md"))
    assert f'"{tricky}"' in text, "a number-shaped hash was emitted unquoted"

    # Only the derived_from list: `origin:` renders nested mappings, not scalars.
    meta = text.split("---")[1].splitlines()
    start = next(i for i, l in enumerate(meta) if l.strip() == "derived_from:")
    for line in meta[start + 1:]:
        item = line.strip()
        if not item.startswith("- "):
            break
        assert item[2:].startswith('"'), f"unquoted ambiguous scalar: {item}"


def test_carried_full_scope_survives_a_domain_only_drain(tmp: str) -> None:
    """`knowledge_scope` was computed from the CURRENT drain's claims alone.

    A cycle contributing only domain-only claims to a slice that already
    held a full-scope section relabelled the whole file `domain-only` while
    the system-specific text was still in it — defeating the cross-project
    boundary the field draws. `full` has to win over anything carried.
    """
    first = {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "System specific finding",
         "body": "How this deployment wires it.", "evidence": ["h1"],
         "knowledge_scope": "full"},
    ])}
    drain, claims_dir, out = build(tmp, first)
    run_assemble(drain, claims_dir, out)
    path = dom(out, "alpha", "domain.md")
    assert "knowledge_scope: full" in read(path), read(path)

    second = claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Transferable finding",
         "body": "True of the field generally.", "evidence": ["h2"],
         "knowledge_scope": "domain-only"},
    ])
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(second, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr

    text = read(path)
    assert "System specific finding" in text, "the full-scope section is still carried"
    assert "knowledge_scope: full" in text, \
        "a carried full-scope section must keep the file full-scope:\n" + text


def test_merge_target_strengthens_instead_of_appending(tmp: str) -> None:
    """Naming an existing heading replaces that section rather than adding a
    near-duplicate beside it — what keeps a long-lived file dense."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "The finding",
         "body": "First statement of it.", "evidence": ["h1"]},
    ])})
    run_assemble(drain, claims_dir, out)
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "domain", "topic": "one", "title": "The finding",
             "merge_target": "The finding",
             "body": "Sharper statement, with the extra evidence.",
             "evidence": ["h2"]},
        ]), fh)
    run_assemble(drain, claims_dir, out)
    text = read(dom(out, "alpha", "domain.md"))
    assert text.count("## The finding") == 1, "merge_target must not duplicate the section"
    assert "Sharper statement" in text
    assert "First statement" not in text, "the strengthened claim replaces the old text"


def decisions_file(tmp: str, decisions: dict[str, str]) -> str:
    path = os.path.join(tmp, "decisions.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(decisions, fh)
    return path


def keep_both(tmp: str, *keys: str) -> tuple[str, str]:
    """The owner's decision the collision fixtures need: both stand."""
    return ("--collision-decisions", decisions_file(tmp, {k: "keep-both" for k in keys}))


def test_a_collision_stops_the_drain_until_the_owner_decides(tmp: str) -> None:
    """Two claims under one heading with different text is a potential
    supersession — a workflow that changed, or a memory that is wrong —
    and the assembler cannot tell which (the owner, 2026-09-20). It writes
    nothing, exits 1 and names the pair with both texts and dates; the
    re-run carries the owner's decision. keep-both is the old shape:
    both stand, dated, and the collision is reported."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Same title",
         "body": "The first claim.", "evidence": ["h1"], "observed_at": "2026-08-30"},
        {"class": "domain", "topic": "one", "title": "Same title",
         "body": "A genuinely different second claim.", "evidence": ["h2"], "observed_at": "2026-09-18"},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1, proc.stderr
    assert "SUPERSEDING?" in proc.stderr and "alpha/domain:one#Same title" in proc.stderr, proc.stderr
    assert "observed 2026-08-30" in proc.stderr and "observed 2026-09-18" in proc.stderr, proc.stderr
    assert "The first claim." in proc.stderr and "A genuinely different second claim." in proc.stderr, proc.stderr
    assert not os.path.exists(dom(out, "alpha", "domain.md")), "a refused drain must write nothing"
    assert not os.path.exists(report_path(out)), "a refused drain leaves no report"

    proc = run_assemble(drain, claims_dir, out, "--collision-decisions",
                        decisions_file(tmp, {"alpha/domain:one#Same title": "keep-both"}))
    assert proc.returncode == 0, proc.stderr
    text = read(dom(out, "alpha", "domain.md"))
    assert "The first claim." in text, "the earlier claim was silently discarded"
    assert "A genuinely different second claim." in text
    assert "*Observed 2026-08-30 (alpha)*" in text and "*Observed 2026-09-18 (alpha)*" in text, text
    assert "TITLE COLLISIONS" in proc.stderr, "the collision must be reported, not hidden"
    report = json.loads(read(report_path(out)))
    assert report["collision_decisions"] == [{"key": "alpha/domain:one#Same title", "decision": "keep-both",
                                              "agent": "unresolved", "observed_at": "2026-09-18"}], report["collision_decisions"]


def test_commit_message_comes_from_the_report_alone(tmp: str) -> None:
    """gzapp.decks #29 F2: one hand-written commit message was said of seven drains. A clean drain's body names neither
    collisions nor a hold-back; one with them names their counts, and the owner only for the decisions the owner's
    file made."""
    one = {"class": "domain", "topic": "one", "title": "Same title", "evidence": ["h1"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {**one, "body": "The first claim.", "observed_at": "2026-08-30"},
        {**one, "body": "A genuinely different second claim.", "observed_at": "2026-09-18"},
        {"class": "domain", "topic": "two", "title": "Other", "body": "b", "evidence": ["h2"]},
    ])})
    clean_drain, clean_claims, clean_out = build(os.path.join(tmp, "clean"), {"beta": claims("beta", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]}])})
    msg = os.path.join(tmp, "msg.txt")
    proc = run_assemble(clean_drain, clean_claims, clean_out, "--commit-message", msg)
    assert proc.returncode == 0, proc.stderr
    clean = read(msg)
    assert clean.startswith("demo: memory drain 2026-01-01\n"), clean
    assert "Roles indexed: 1 (beta)." in clean and "Files written: " in clean, clean
    assert re.search(r"Indexes built against agent-fabric (\w{40}|unknown)", clean), clean
    for word in ("ollision", "Held back", "Oversized", "owner"):
        assert word not in clean, f"{word!r} said of a drain that had none: {clean}"

    proc = run_assemble(drain, claims_dir, out, "--commit-message", msg,
                        *keep_both(tmp, "alpha/domain:one#Same title"), "--hold",
                        _hold_file(tmp, ["alpha/domain:two"]))
    assert proc.returncode == 0, proc.stderr
    said = read(msg)
    assert "Collision decisions: 1, 1 decided by the owner (--collision-decisions), 0 by the same-agent rule." in said, said
    assert "Held back: 1 (alpha/domain:two)." in said, said


def _hold_file(tmp: str, keys: list[str]) -> str:
    path = os.path.join(tmp, "hold.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(keys, fh)
    return path


def test_a_failed_drain_writes_no_commit_message(tmp: str) -> None:
    """A drain that exits 1 after its report (a claim hygiene rejects) leaves nothing to commit, so a message from
    it would describe a drain that did not land. The control: the same drain without the rejected claim writes one."""
    good = {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]}
    bad = {"class": "domain", "topic": "two", "title": "U", "body": "Quindi questo sono senza molto.", "evidence": ["h2"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [good, bad])})
    msg = os.path.join(tmp, "msg.txt")
    proc = run_assemble(drain, claims_dir, out, "--commit-message", msg)
    assert proc.returncode == 1 and "REJECTED" in proc.stderr, proc.stderr
    assert not os.path.exists(msg), "a failed drain wrote a commit message"
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [good]), fh)
    assert run_assemble(drain, claims_dir, out, "--commit-message", msg).returncode == 0
    assert os.path.exists(msg), "the control drain wrote none"


def test_the_owner_supersedes_or_drops_a_colliding_claim(tmp: str) -> None:
    """Against a section already in the corpus: supersede makes the incoming
    text replace it (merge_target applied on the owner's word, siblings
    retired); drop leaves the corpus as it was. An invalid decision word is
    refused before anything runs."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "deploy", "title": "How we deploy",
         "body": "By hand, from the operator's laptop.", "evidence": ["h1"], "observed_at": "2026-08-30"},
    ])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    incoming = claims("alpha", [
        {"class": "workflow", "topic": "deploy", "title": "How we deploy",
         "body": "Through the pipeline, never by hand.", "evidence": ["h2"], "observed_at": "2026-09-18"},
    ])
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(incoming, fh)
    path = proj(out, "alpha", "workflow.md")
    before = read(path)

    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "in the corpus (observed 2026-08-30)" in proc.stderr, proc.stderr
    assert read(path) == before, "a refused drain must not touch the slice"

    proc = run_assemble(drain, claims_dir, out, "--collision-decisions",
                        decisions_file(tmp, {"alpha/workflow:deploy#How we deploy": "bogus"}))
    assert proc.returncode != 0 and "supersede, keep-both or drop" in proc.stderr, proc.stderr

    proc = run_assemble(drain, claims_dir, out, "--collision-decisions",
                        decisions_file(tmp, {"alpha/workflow:deploy#How we deploy": "drop"}))
    assert proc.returncode == 0, proc.stderr
    assert read(path) == before, "drop must leave the slice byte-identical — description and stamp included"
    assert "How we deploy" in read(proj(out, "alpha", "INDEX.md")), "the index keeps the slice's cue"

    proc = run_assemble(drain, claims_dir, out, "--collision-decisions",
                        decisions_file(tmp, {"alpha/workflow:deploy#How we deploy": "supersede"}))
    assert proc.returncode == 0, proc.stderr
    after = read(path)
    assert "Through the pipeline, never by hand." in after and "By hand, from the operator" not in after, after
    assert after.count("## How we deploy") == 1 and "(2)" not in after, after
    assert "*Observed 2026-09-18 (alpha)*" in after, after
    report = json.loads(read(report_path(out)))
    assert report["collision_decisions"][0]["decision"] == "supersede"


def test_carried_sections_keep_their_citation_edges(tmp: str) -> None:
    """A preserved section still cites its ADRs and PRs, so rebuilding the
    graph from this drain alone would break every lookup into it."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Cycle one",
         "body": "b", "evidence": ["h1"]},
    ])})
    run_assemble(drain, claims_dir, out)
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "solution", "topic": "two", "title": "Cycle two",
             "body": "b", "evidence": ["h2"]},
        ]), fh)
    run_assemble(drain, claims_dir, out)
    with open(proj(out, "alpha", "crossref.json"), encoding="utf-8") as fh:
        index = json.load(fh)["index"]
    assert "ADR-054" in index.get("adrs", {}), "the first drain's edge was lost"
    assert "migration-007" in index.get("migrations", {}), "the second drain's edge is missing"


def test_carried_evidence_keeps_its_origin(tmp: str) -> None:
    """A hash in derived_from with no matching origin is an audit trail that
    breaks exactly when the observation store has been cleared."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Cycle one",
         "body": "b", "evidence": ["h1"]},
    ])})
    run_assemble(drain, claims_dir, out)
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "domain", "topic": "one", "title": "Cycle two",
             "body": "b", "evidence": ["h2"]},
        ]), fh)
    run_assemble(drain, claims_dir, out)
    text = read(dom(out, "alpha", "domain.md"))
    assert "- h1" in text and "- h2" in text
    assert "clone-aaa" in text, "the carried hash lost the clone that produced it"
    assert "clone-bbb" in text, "the new hash lost its origin"


def test_collision_is_reported_on_every_run(tmp: str) -> None:
    """An unresolved collision must keep appearing. Reporting it only the
    first time made the drain report differ between identical runs and hid a
    still-unresolved collision from every later drain."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Same title",
         "body": "First.", "evidence": ["h1"]},
        {"class": "domain", "topic": "one", "title": "Same title",
         "body": "Second.", "evidence": ["h2"]},
    ])})
    run_assemble(drain, claims_dir, out, *keep_both(tmp, "alpha/domain:one#Same title"))
    first = read(report_path(out))
    run_assemble(drain, claims_dir, out, *keep_both(tmp, "alpha/domain:one#Same title"))
    second = read(report_path(out))
    # The first run applied keep-both; the second found the pair already
    # present and asked nothing. Both are the same drain (one stamp), so
    # the report the second leaves still carries the first's decision.
    assert first == second, "the drain report must be identical for identical input"
    assert json.loads(second)["collision_decisions"], "the drain's decision survives its re-run"
    assert json.loads(second)["title_collisions"], \
        "an unresolved collision must still be reported on later drains"


def test_collision_survives_a_drain_with_an_empty_delta(tmp: str) -> None:
    """An empty delta for a slice is a valid outcome, and both colliding
    sections stay on disk through it. Deriving the warning from the current
    batch let it go quiet exactly then — an unresolved collision that stops
    being reported reads as one that was resolved."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Same title",
         "body": "First.", "evidence": ["h1"]},
        {"class": "domain", "topic": "one", "title": "Same title",
         "body": "Second.", "evidence": ["h2"]},
    ])})
    run_assemble(drain, claims_dir, out, *keep_both(tmp, "alpha/domain:one#Same title"))
    assert json.loads(read(report_path(out)))["title_collisions"]

    # A later drain that admits nothing for this slice — and touches a
    # different one entirely.
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "workflow", "topic": "elsewhere", "title": "Unrelated",
             "body": "b", "evidence": ["h2"]},
        ]), fh)
    run_assemble(drain, claims_dir, out)

    text = read(dom(out, "alpha", "domain.md"))
    assert "## Same title" in text and "## Same title (2)" in text, \
        "both sections must still be on disk"
    still = json.loads(read(report_path(out)))["title_collisions"]
    assert still, "the unresolved collision must still be reported"


def test_merge_target_clears_the_collision_it_resolves(tmp: str) -> None:
    """A collision leaves "X" and "X (2)" and records "X" so the drain
    report can ask for a merge_target.

    Naming it rewrote "X" alone: "X (2)" stayed in the body forever and
    the recorded collision was unioned forward on every later drain — so
    the remedy the report prescribes could never clear the report.
    """
    first = {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Shared title",
         "body": "The first finding.", "evidence": ["h1"]},
        {"class": "domain", "topic": "one", "title": "Shared title",
         "body": "A DIFFERENT second finding.", "evidence": ["h2"]},
    ])}
    drain, claims_dir, out = build(tmp, first)
    run_assemble(drain, claims_dir, out, *keep_both(tmp, "alpha/domain:one#Shared title"))
    path = dom(out, "alpha", "domain.md")
    text = read(path)
    assert "Shared title (2)" in text, "precondition: the collision happened"
    assert "collisions:" in text, "precondition: it was recorded"

    # The prescribed remedy.
    second = claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Shared title",
         "merge_target": "Shared title",
         "body": "Both findings, consolidated.", "evidence": ["h1", "h2"]},
    ])
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(second, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr

    text = read(path)
    assert "Both findings, consolidated." in text, text
    assert "Shared title (2)" not in text, \
        "the suffixed section survived its own consolidation:\n" + text
    assert "collisions:" not in text, \
        "the collision is still reported after being resolved:\n" + text


def test_collision_scan_ignores_authored_documents(tmp: str) -> None:
    """An authored document may use `X` and `X (2)` as ordinary headings.
    Reporting those as an assembler collision would be wrong, and the
    merge_target it suggests could not fix them — nothing generated them."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Fine", "body": "b", "evidence": ["h1"]},
    ])})
    run_assemble(drain, claims_dir, out)          # creates the role directory
    # A charter (authored, class not generated) and a plain readme.
    with open(ident(out, "alpha", "charter.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: alpha\nclass: charter\ndescription: d\n"
                 "tier: 1\ndistilled_at: 2026-01-01\n---\n\n"
                 "## Scope\n\ntext\n\n## Scope (2)\n\nmore text\n")
    with open(os.path.join(out, "README.md"), "w", encoding="utf-8") as fh:
        fh.write("# Roles\n\n## Layout\n\ntext\n\n## Layout (2)\n\nmore\n")

    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(read(report_path(out)))
    assert report["title_collisions"] == [], \
        f"authored headings must not be reported: {report['title_collisions']}"


def test_authored_headings_are_not_mistaken_for_collisions(tmp: str) -> None:
    """An authored document may legitimately carry "X" and "X (2)". Inferring
    a collision from heading shape reported one where nothing collided, and
    told the reader to set merge_target on a file that has no claims."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Ordinary", "body": "b",
         "evidence": ["h1"]},
    ])})
    run_assemble(drain, claims_dir, out)
    with open(ident(out, "alpha", "charter.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: alpha\nclass: charter\ndescription: authored\n"
                 "tier: 1\ndistilled_at: 2026-01-01\n---\n\n"
                 "## Phase one\n\ntext\n\n## Phase one (2)\n\nmore text\n")
    run_assemble(drain, claims_dir, out)
    report = json.loads(read(report_path(out)))
    assert report["title_collisions"] == [], \
        f"authored headings were reported as a collision: {report['title_collisions']}"


def test_a_collision_slice_passes_lint(tmp: str) -> None:
    """Whatever the assembler writes, the schema must permit. `collisions` was
    added to the frontmatter without being added to the template schema, so
    the first real collision would have failed CI lint — turning a warning
    that is deliberately advisory into a merge blocker."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Same title",
         "body": "First.", "evidence": ["h1"]},
        {"class": "domain", "topic": "one", "title": "Same title",
         "body": "Second.", "evidence": ["h2"]},
    ])})
    run_assemble(drain, claims_dir, out, *keep_both(tmp, "alpha/domain:one#Same title"))
    assert "collisions:" in read(dom(out, "alpha", "domain.md")), \
        "the collision should have been recorded in the slice"
    lint_inputs(out)
    # Lint also wants the role catalogued; the assembler does not author that.
    os.makedirs(os.path.join(out, "identities", "roles"), exist_ok=True)
    with open(os.path.join(out, "identities", "roles", "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "roles": [{"id": "alpha", "title": "Alpha"}]}, fh)
    with open(ident(out, "alpha", "charter.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: alpha\nclass: charter\ndescription: d\ntier: 1\ndistilled_at: 2026-01-01\n---\n\n# alpha\n")
    run_assemble(drain, claims_dir, out, *keep_both(tmp, "alpha/domain:one#Same title"))          # re-index with the charter present
    proc = lint_run(out)
    assert proc.returncode == 0, \
        f"lint rejected what the assembler wrote:\n{proc.stderr}"


def test_quoted_titles_survive_repeated_drains(tmp: str) -> None:
    """Frontmatter must round-trip. A value with punctuation is written
    JSON-quoted; reading it back by stripping the outer quotes left the
    escapes behind, so a unioned field returned slightly more escaped each
    cycle and grew a fresh entry every drain, without bound."""
    quoted = 'The "quoted" finding'
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": quoted,
         "body": "First.", "evidence": ["h1"]},
        {"class": "domain", "topic": "one", "title": quoted,
         "body": "Second — a different claim under the same title.",
         "evidence": ["h2"]},
    ])})
    run_assemble(drain, claims_dir, out, *keep_both(tmp, 'alpha/domain:one#The "quoted" finding'))
    first = read(dom(out, "alpha", "domain.md"))
    assert first.count("collisions:") == 1
    entries_first = first.count(quoted.replace('"', '\\"'))

    run_assemble(drain, claims_dir, out, *keep_both(tmp, 'alpha/domain:one#The "quoted" finding'))
    second = read(dom(out, "alpha", "domain.md"))
    assert second == first, "a repeated drain must not rewrite the slice"
    assert second.count(quoted.replace('"', '\\"')) == entries_first, \
        "the collision entry multiplied across drains"
    assert "\\\\" not in second, "escaping accumulated in the frontmatter"


def test_domain_only_evidence_may_only_support_a_domain_claim(tmp: str) -> None:
    """Sibling-project evidence is transferable knowledge about a FIELD.

    Filed as `solution` it becomes an as-of-dated assertion about what THIS
    system implements; as `workflow` or `rationale`, about how this team
    works. The schema accepted the combination and the assembler wrote it in
    with only an in-body disclaimer — prose a reader may skim, not a
    boundary. And nothing loaded the schema at all, so it enforced nothing.
    """
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "wiring", "title": "Borrowed",
         "body": "How the other project wires it.", "evidence": ["h1"],
         "knowledge_scope": "domain-only"},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "domain-only" in proc.stderr, proc.stderr
    # It must refuse BEFORE writing, so a rerun is enough to recover.
    assert not os.path.exists(proj(out, "alpha", "solution.md")), \
        "a rejected drain must not leave a tree behind"


def test_domain_only_evidence_is_accepted_on_a_domain_claim(tmp: str) -> None:
    """The gate must narrow the case, not delete it."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "wiring", "title": "Borrowed",
         "body": "True of the field generally.", "evidence": ["h1"],
         "knowledge_scope": "domain-only"},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert os.path.exists(dom(out, "alpha", "domain.md"))


def test_hygiene_violation_is_redacted_in_place(tmp: str) -> None:
    """A banned term is replaced where it stands — "[redacted]" — and the
    knowledge around it lands; the run says what it replaced and stays
    clean (decided 2026-09-16: substitute, never refuse)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "leak", "title": "T",
         "body": "This mentions Springfield, which must never reach a committed role file. Set password=hunter2hunter2 too.",
         "evidence": ["h1"]},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    text = read(dom(out, "alpha", "domain.md"))
    assert "Springfield" not in text and "hunter2" not in text, text
    assert "This mentions [redacted], which must never" in text and "Set [redacted] too." in text, text
    assert "REDACTED (hygiene" in proc.stderr and "city name" in proc.stderr and "credential" in proc.stderr, proc.stderr
    report = json.loads(read(report_path(out)))
    assert any("city name" in r and "[redacted]" in r and "alpha/domain:leak" in r for r in report["redactions"]), report["redactions"]
    assert report["rejected_hygiene"] == [] and "rejected_hygiene" not in report["telemetry"]["alpha"]
    # The report is committed and stderr is read: neither carries what was withheld (B3).
    for said in (read(report_path(out)), proc.stderr):
        assert "Springfield" not in said and "hunter2" not in said, said


def test_carried_text_is_redacted_the_same_way_a_claim_is(tmp: str) -> None:
    """A slice written before a pattern existed carries the banned term into
    the next drain; it is substituted there exactly as a new claim's text
    is, and named. Once the two paths disagreed — a claim refused, the same
    word in carried text written with a warning — and lint failed the
    assembled tree (2026-09-16)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "carry", "title": "Older", "body": "Written before the rule.", "evidence": ["h1"]},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    path = dom(out, "alpha", "domain.md")
    text = read(path).replace("Written before the rule.", "Written before the rule, in Springfield.")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    # A later drain touches the same slice with a clean claim.
    _drain, claims_dir2, _out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "carry", "title": "Newer", "body": "A clean addition.", "evidence": ["h2"]},
    ])})
    proc = run_assemble(drain, claims_dir2, out)
    assert proc.returncode == 0, proc.stderr
    after = read(path)
    assert "Springfield" not in after and "in [redacted]." in after, after
    assert "A clean addition." in after, after
    assert "REDACTED (hygiene" in proc.stderr and "city name" in proc.stderr, proc.stderr
    assert "HYGIENE PROBLEMS" not in proc.stderr, proc.stderr


def test_the_same_claim_again_is_never_a_collision_whatever_its_date(tmp: str) -> None:
    """An undated corpus (every slice written before sections carried a
    date) re-drained with --all, or a memory whose mtime moved without a
    text change: the same claim again, not a disagreement. The section
    takes the date; nothing is refused (review of 2026-09-20, F1)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "Same body.", "evidence": ["h1"]},
    ])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    path = dom(out, "alpha", "domain.md")
    assert "*Observed" not in read(path), "precondition: an undated section"
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "domain", "topic": "one", "title": "T", "body": "Same body.", "evidence": ["h1"], "observed_at": "2026-09-18"},
        ]), fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    text = read(path)
    assert text.count("## T") == 1 and "*Observed 2026-09-18 (alpha)*" in text, text
    # ...and a moved date on the same text is a date refresh, not a rival.
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "domain", "topic": "one", "title": "T", "body": "Same body.", "evidence": ["h1"], "observed_at": "2026-09-19"},
        ]), fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert read(path).count("## T") == 1 and "*Observed 2026-09-19 (alpha)*" in read(path)
    # ...and the same text arriving WITHOUT a date keeps the recorded one.
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "domain", "topic": "one", "title": "T", "body": "Same body.", "evidence": ["h1"]}]), fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert read(path).count("## T") == 1 and "*Observed 2026-09-19 (alpha)*" in read(path), read(path)


def test_a_section_carries_its_anchors_above_its_observed_tail(tmp: str) -> None:
    """ADR-050 rule 1: a claim's anchors are rendered on a line of their own, each in backticks, above the
    *Observed* tail, and read back whole (a literal may hold a comma). The same claim again is a no-op; the
    same text with other anchors is a different claim and is not silently overwritten."""
    anchored = {"class": "solution", "topic": "one", "title": "T", "body": "The body.", "evidence": ["h1"],
                "observed_at": "2026-09-18", "anchors": ["tools/a.py::run", "docs/b.md::a literal, with a comma"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [anchored])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    texts = [read(os.path.join(d, n)) for d, _ds, fs in walk_role(out, "alpha") for n in fs if n.endswith(".md") and "T" in read(os.path.join(d, n))]
    text = next(x for x in texts if "## T" in x)
    assert "The body.\n\n*Anchors: `tools/a.py::run`, `docs/b.md::a literal, with a comma`*\n\n*Observed 2026-09-18 (alpha)*" in text, text
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from assembler import slices
    _meta, sections = slices.parse_slice(text)
    assert slices.anchors_of(sections["T"]) == anchored["anchors"], sections["T"]
    assert slices.undated(sections["T"]).endswith("a comma`*"), "the anchors are part of the claim's identity"
    before = {os.path.join(d, n): read(os.path.join(d, n)) for d, _ds, fs in walk_role(out, "alpha") for n in fs}
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert {os.path.join(d, n): read(os.path.join(d, n)) for d, _ds, fs in walk_role(out, "alpha") for n in fs} == before, "the same claim again"
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{**anchored, "anchors": ["tools/other.py::run"]}]), fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "SUPERSEDING?" in proc.stderr, \
        "other anchors on the same title are a different claim: the owner decides, as for any different text\n" + proc.stderr
    assert {os.path.join(d, n): read(os.path.join(d, n)) for d, _ds, fs in walk_role(out, "alpha") for n in fs} == before, "and nothing was written"


def test_a_harvest_whose_read_counts_are_no_counts_does_not_stop_the_drain_and_a_stamp_that_is_no_date_stops_it_first(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "First", "body": "B1.", "evidence": ["h1"], "observed_at": "2025-12-01"}])})
    state = os.path.join(tmp, "state", "memory-drain-reads.json")
    for bad in (["p:alpha/solution#1"], "p:alpha/solution#1", 7):
        with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
            json.dump({"host": "boxA", "agent": "dev-01", "since_watermark": 0, "next_watermark": 5, "memory_use": {"ids_read": bad},
                       "counts": {"provisional_agent": 0, "in_scope": 1}}, fh)
        proc = run_assemble(drain, claims_dir, out, "--reads-state", state)
        assert proc.returncode == 0, (bad, proc.stderr)
        assert json.loads(read(state))["projects"][PROJECT]["reads"] == {}, bad
    shutil.rmtree(out)
    drain, claims_dir, out = build(os.path.join(tmp, "b"), {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "First", "body": "B1.", "evidence": ["h1"]}])})
    for stamp in ("last-tuesday", "2026-02-30", "2026-13-01"):
        proc = run_assemble(drain, claims_dir, out, "--stamp", stamp)
        assert proc.returncode == 2 and "no YYYY-MM-DD date" in proc.stderr and alpha_slices(out) == {}, (stamp, proc.returncode, proc.stderr)
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-02-28").returncode == 0, "positive control: a real date"


def test_the_report_lists_every_applied_correction_once_with_the_keys_the_harvest_reads(tmp: str) -> None:
    """ADR-050 rule 10: a merge_target correction the author named is listed with its origin agent, the memory, the heading
    it replaced and the keys of the old and the new text; applying the same memory again changes nothing and lists nothing
    new; a supersede the owner or the same-agent rule decided is not an author's correction and is not listed; the list
    survives a drain of another stamp while the slice stands and goes with the slice."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from corrections import memory_key
    OLD, NEW = "The old fact.\n\n## Detail\n\nwith a heading of its own", "The new fact.\n\n## Detail\n\nalso"
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "The finding", "body": OLD, "evidence": ["h1"]},
        {"class": "solution", "topic": "one", "title": "Kept", "body": "Untouched. In full, with its reason.", "evidence": ["h1"]}])})
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"content_hash": "h2", "agent": "python-dev-03", "host": "hostA"}) + "\n")
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert json.loads(read(report_path(out)))["applied_corrections"] == [], "nothing was corrected yet"
    fix = {"class": "solution", "topic": "fix-one", "title": "The finding, corrected", "merge_target": "The finding",
           "body": NEW, "evidence": ["h2"]}
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [fix]), fh)
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02").returncode == 0
    listed = json.loads(read(report_path(out)))["applied_corrections"]
    assert len(listed) == 1, listed
    (entry,) = listed
    assert entry["slice"].endswith("/solution/one.md") and entry["heading"] == "The finding, corrected" and entry["replaced"] == "The finding", entry
    assert (entry["memory"], entry["agent"], entry["host"], entry["stamp"]) == ("fix-one", "python-dev-03", "hostA", "2026-01-02"), entry
    assert entry["replaced_key"] == memory_key(OLD) and entry["applied_key"] == memory_key(NEW), entry
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02").returncode == 0
    assert json.loads(read(report_path(out)))["applied_corrections"] == listed, "the same correction again lists nothing new"
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "solution", "topic": "other", "title": "Other", "body": "Another.", "evidence": ["h3"]}]), fh)
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-03").returncode == 0
    assert json.loads(read(report_path(out)))["applied_corrections"] == listed, "kept across a later stamp while its slice stands"
    # a "correction" whose text is the section's own is no replacement: were it listed, the harvest would name it as its own original
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "solution", "topic": "kept-again", "title": "Kept", "merge_target": "Kept",
                                    "body": "Untouched. In full, with its reason.", "evidence": ["h2"]}]), fh)
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-03").returncode == 0
    assert json.loads(read(report_path(out)))["applied_corrections"] == listed, "a merge_target onto identical text lists nothing"
    # the list goes with the slice it describes
    for d, _ds, fs in walk_role(out, "alpha"):
        for n in fs:
            if n.endswith(".md") and n != "INDEX.md" and "The finding, corrected" in read(os.path.join(d, n)):
                os.remove(os.path.join(d, n))
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "domain", "topic": "elsewhere", "title": "Elsewhere", "body": "Unrelated.", "evidence": ["h3"]}]), fh)
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-04").returncode == 0
    assert json.loads(read(report_path(out)))["applied_corrections"] == [], "the slice is gone: so is its entry"
    # a supersede decided by the same-agent rule is the drain's, not the author's merge_target: not listed
    drain2, claims2, out2 = build(os.path.join(tmp, "b"), {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "The finding", "body": "The old fact.", "evidence": ["h1"], "observed_at": "2026-01-01"}])})
    with open(os.path.join(drain2, "observations.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"content_hash": "h1", "agent": "python-dev-03", "host": "hostA"}) + "\n"
                 + json.dumps({"content_hash": "h5", "agent": "python-dev-03", "host": "hostA"}) + "\n")
    assert run_assemble(drain2, claims2, out2).returncode == 0
    with open(os.path.join(claims2, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "solution", "topic": "one", "title": "The finding", "body": "A newer text.",
                                    "evidence": ["h5"], "observed_at": "2026-02-01"}]), fh)
    proc = run_assemble(drain2, claims2, out2, "--stamp", "2026-01-02")
    assert proc.returncode == 0 and "A newer text." in "".join(alpha_slices(out2).values()), proc.stderr
    assert json.loads(read(report_path(out2)))["applied_corrections"] == [], "the same-agent supersede is not an author's correction"


def test_a_correction_stays_listed_only_while_its_slice_holds_the_text_it_applied(tmp: str) -> None:
    """A revert, a later correction or a hand edit ends the entry (the harvest would otherwise name a live memory
    superseded, or skip a correction asserting live text again); a correction of a section that sat in another budget part
    is listed too; a rewrap is no replacement; a name an agent chose goes through hygiene."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from corrections import memory_key
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "The finding", "body": "X, as first written.", "evidence": ["h1"]},
        {"class": "solution", "topic": "one", "title": "Kept", "body": "Untouched. In full, with its reason.", "evidence": ["h1"]}])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    listed = lambda: json.loads(read(report_path(out)))["applied_corrections"]       # noqa: E731
    set_claims(claims_dir, "alpha", [{"class": "solution", "topic": "fix", "title": "The finding, corrected", "merge_target": "The finding",
                                      "body": "Y, the correction.", "evidence": ["h2"],
                                      "anchors": ["tools/a.py::run"], "citations": {"memories": ["other-memory"]}}])
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02").returncode == 0
    (fix_entry,) = listed()
    assert fix_entry["applied_key"] == memory_key("Y, the correction."), "key parity holds with anchors and citations on the section"
    set_claims(claims_dir, "alpha", [{"class": "solution", "topic": "revert", "title": "The finding", "merge_target": "The finding, corrected",
                                      "body": "X, as first written.", "evidence": ["h3"]}])
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-03").returncode == 0
    entries = listed()
    assert [(e["memory"], e["replaced"]) for e in entries] == [("revert", "The finding, corrected")], \
        "the reverted correction is no longer what the slice holds"
    # a hand edit of the corrected section ends its entry too
    for d, _ds, fs in walk_role(out, "alpha"):
        for n in fs:
            path = os.path.join(d, n)
            if n.endswith(".md") and "X, as first written." in read(path) and n != "INDEX.md":
                edited = read(path).replace("X, as first written.", "Edited by hand.")       # read first: open(..., "w") truncates
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(edited)
                assert "Edited by hand." in read(path), "precondition: the edit landed"
    set_claims(claims_dir, "alpha", [{"class": "solution", "topic": "elsewhere", "title": "Elsewhere", "body": "Unrelated.", "evidence": ["h4"]}])
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-04").returncode == 0
    assert listed() == [], "a hand-edited section is not the text the entry applied"
    # a rewrap only: nothing replaced
    set_claims(claims_dir, "alpha", [{"class": "solution", "topic": "rewrap-seed", "title": "Words", "body": "one two three", "evidence": ["h5"]}])
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-05").returncode == 0
    set_claims(claims_dir, "alpha", [{"class": "solution", "topic": "rewrap", "title": "Words", "merge_target": "Words",
                                      "body": "one\ntwo   three", "evidence": ["h5"]}])
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-05").returncode == 0
    assert "one\ntwo   three" in "".join(alpha_slices(out).values()), "precondition: the rewrapped text replaced the section"
    assert listed() == [], "only the wrapping changed: same words, no correction"
    # a name an agent chose goes through the hygiene list before it reaches the committed report
    set_claims(claims_dir, "alpha", [{"class": "solution", "topic": "seed", "title": "Seed", "body": "Seed words.", "evidence": ["h6"]}])
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-06").returncode == 0
    set_claims(claims_dir, "alpha", [{"class": "solution", "topic": "springfield-fix", "title": "Seed, corrected", "merge_target": "Seed",
                                      "body": "Changed words.", "evidence": ["h6"]}])
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-06").returncode == 0
    (entry,) = listed()
    assert "springfield" not in read(report_path(out)).lower() and "redacted" in entry["memory"], entry


def test_a_carried_heading_with_a_banned_term_is_substituted_in_the_applied_correction_entry(tmp: str) -> None:
    """A heading written before a pattern existed stays in the slice as it was; the committed report names it substituted."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "Plain", "body": "First.", "evidence": ["h1"]}])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    (path,) = alpha_slices(out)
    full = proj(out, "alpha", path)
    with open(full, encoding="utf-8") as fh:
        text = fh.read()
    with open(full, "w", encoding="utf-8") as fh:
        fh.write(text.replace("## Plain", "## Springfield note"))
    set_claims(claims_dir, "alpha", [{"class": "solution", "topic": "fix", "title": "Plain again", "merge_target": "Springfield note",
                                      "body": "Second. In full, with its reason.", "evidence": ["h2"]}])
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02").returncode == 0
    (entry,) = json.loads(read(report_path(out)))["applied_corrections"]
    assert "Springfield" not in read(report_path(out)) and "redacted" in entry["replaced"], entry


def test_a_projects_own_name_in_a_corrected_heading_does_not_end_its_entry(tmp: str) -> None:
    """A name the project lists with scope "others" is its own: allowed in its slices, withheld elsewhere. The entry's heading
    must be the one the file keeps, so it is substituted with the slice's set, not the strictest."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "Deploy notes", "body": "First.", "evidence": ["h1"]}])})
    os.makedirs(os.path.join(working_copy(out), ".agent-fabric"), exist_ok=True)
    with open(os.path.join(working_copy(out), ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
        json.dump({"patterns": [{"pattern": "\\bspringfield\\b", "flags": "i", "label": "own name", "scope": "others"}]}, fh)
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [{"class": "solution", "topic": "fix", "title": "Springfield deploy notes", "merge_target": "Deploy notes",
                                      "body": "Second. In full, with its reason.", "evidence": ["h2"]}])
    proc = run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02")
    assert proc.returncode == 0 and "Springfield deploy notes" in "".join(alpha_slices(out).values()), proc.stderr
    (entry,) = json.loads(read(report_path(out)))["applied_corrections"]
    assert entry["heading"] == "Springfield deploy notes" and "applied correction" not in proc.stderr, (entry, proc.stderr)


def test_a_name_pattern_that_spares_the_terminal_phrases_still_withholds_the_name(tmp: str) -> None:
    """gzapp's "external project name" entry for dcs redacted the VT term DCS in "C1 CSI breaking into strings/DCS/
    intermediates" (a drain's review, 2026-10-18). The project writes DCS itself, so case cannot tell them apart; the
    entry (gzapp #1129) lets dcs stand only before string, sequence, passthrough or intermediate. The terminal
    phrases survive, the name is still withheld (the positive control). The pattern is stated
    here, as the project's file states it, so this pins the assembler's reading of it, not the file."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "Parser", "evidence": ["h1"],
         "body": "C1 CSI breaking into strings/DCS/intermediates, a DCS passthrough, unlike the DCS platform and Dcs rules."}])})
    os.makedirs(os.path.join(working_copy(out), ".agent-fabric"), exist_ok=True)
    with open(os.path.join(working_copy(out), ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
        json.dump({"patterns": [{"pattern": r"(?<![A-Za-z0-9])dcs(?![A-Za-z0-9]|[ _/-]?(string|sequence|passthrough|intermediate)s?\b)",
                                 "flags": "i", "label": "external project name"}]}, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    text = "".join(alpha_slices(out).values())
    assert "strings/DCS/intermediates, a DCS passthrough" in text, text
    assert "the [redacted] platform and [redacted] rules" in text, text


def test_a_correction_of_a_section_in_another_budget_part_is_listed(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grow", "title": "Big", "body": "y " * 850, "evidence": ["h1"]},
        {"class": "domain", "topic": "other", "title": "Other", "body": "o", "evidence": ["h2"]}])})
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    set_claims(claims_dir, "alpha", [{"class": "domain", "topic": "grow", "title": "More", "body": "m " * 850, "evidence": ["h1"]}])
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    set_claims(claims_dir, "alpha", [{"class": "domain", "topic": "grow", "title": "More, corrected", "merge_target": "More",
                                      "body": "Less than thought.", "evidence": ["h3"]}])
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    (entry,) = json.loads(read(report_path(out)))["applied_corrections"]
    assert (entry["replaced"], entry["heading"]) == ("More", "More, corrected"), entry


def test_a_repointed_link_takes_the_references_line_with_it(tmp: str) -> None:
    """The harvest lists a memory's links on its *References:* line. A correction written into another slice repoints the
    `[[link]]`; the line named the old topic beside it: in the run's own claims and in the slice
    an earlier run left on disk."""
    base = {"class": "workflow", "topic": "supplier", "title": "Supplier", "body": "Text.", "evidence": ["h1"]}
    fix = {"class": "workflow", "topic": "reserved", "title": "Supplier, reserved", "body": "Reserved. In full, with its reason.",
           "evidence": ["h2"], "merge_target": "Supplier"}
    user = {"class": "solution", "topic": "placement", "title": "Placement", "body": "See [[reserved]] and [[other]].",
            "citations": {"memories": ["other", "reserved"]}, "evidence": ["h3"]}
    # the link arrives after the correction
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [base])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [fix, user])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    placed = read(proj(out, "alpha", "solution.md"))
    assert "See [[supplier]] and [[other]]." in placed and "*References: other, supplier*" in placed, placed
    # the link drained before the correction is pointed on disk
    os.makedirs(os.path.join(tmp, "order"))
    d2, c2, out2 = build(os.path.join(tmp, "order"), {"alpha": claims("alpha", [base, user])})
    assert run_assemble(d2, c2, out2).returncode == 0
    assert "*References: other, reserved*" in read(proj(out2, "alpha", "solution.md"))
    set_claims(c2, "alpha", [fix])
    assert run_assemble(d2, c2, out2).returncode == 0
    placed = read(proj(out2, "alpha", "solution.md"))
    assert "[[supplier]]" in placed and "*References: other, supplier*" in placed and "reserved" not in placed, placed
    # the unchanged memory harvested again with its correction is the same claim, not a collision
    set_claims(c2, "alpha", [fix, user])
    proc = run_assemble(d2, c2, out2)
    assert proc.returncode == 0 and "SUPERSED" not in proc.stderr, proc.stderr
    assert "*References: other, supplier*" in read(proj(out2, "alpha", "solution.md"))


def test_a_section_a_correction_replaced_in_another_part_loses_its_writer(tmp: str) -> None:
    """`section_writers_gone` knew the headings that left the part being written. A correction replacing a section that
    lives in another budget part removed it there, and its writer stayed in the report, naming a heading no slice holds."""
    big = "y " * 900
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grow", "observed_at": "2026-09-18", "title": "First", "body": big, "evidence": ["h1"]},
        {"class": "domain", "topic": "grow", "observed_at": "2026-09-18", "title": "Second", "body": big, "evidence": ["h2"]},
        {"class": "domain", "topic": "grow", "observed_at": "2026-09-18", "title": "Third", "body": "Small.", "evidence": ["h2"]}])})
    with_agents(drain, {"h1": "dev-01", "h2": "dev-01", "h3": "dev-02"})
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    parts = {n: read(dom(out, "alpha", "domain", n)) for n in os.listdir(dom(out, "alpha", "domain")) if n.startswith("grow")}
    (holder,) = [n for n, t in parts.items() if "## Second" in t]
    assert "## First" not in parts[holder] and "## Third" in parts[holder], "precondition: Second shares a part with Third, apart from First"
    heads = lambda: sorted(k.partition("#")[2] for k in writers_of(out))
    assert "Second" in heads(), heads()
    set_claims(claims_dir, "alpha", [{"class": "domain", "topic": "grow", "observed_at": "2026-09-18", "title": "Second, corrected", "merge_target": "Second",
                                      "body": "Less than thought.", "evidence": ["h3"]}])
    proc = run_assemble(drain, claims_dir, out, "--budget", "500")
    assert proc.returncode == 0 and "RETIRED in another part" in proc.stderr, proc.stderr
    assert "Second" not in heads() and "Second, corrected" in heads() and "Third" in heads(), heads()


def test_a_section_written_and_retired_in_one_drain_leaves_no_writer(tmp: str) -> None:
    """The memory and the correction that replaces it arrive in one drain and fall into different budget parts: the
    section is written into one part, then retired from it. `section_writers_gone` strikes the previous report's keys
    only, so the key this run recorded itself came back through the merge."""
    big = "y " * 900
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grow", "observed_at": "2026-09-18", "title": "Third", "body": "Small.", "evidence": ["h1"]},
        {"class": "domain", "topic": "grow", "observed_at": "2026-09-18", "title": "Second", "body": big, "evidence": ["h1"]},
        {"class": "domain", "topic": "grow", "observed_at": "2026-09-18", "title": "Second, corrected", "merge_target": "Second", "body": big, "evidence": ["h3"]}])})
    with_agents(drain, {"h1": "dev-01", "h3": "dev-02"})
    proc = run_assemble(drain, claims_dir, out, "--budget", "500")
    assert proc.returncode == 0, proc.stderr
    texts = {n: read(dom(out, "alpha", "domain", n)) for n in os.listdir(dom(out, "alpha", "domain")) if n.startswith("grow")}
    assert not any("## Second\n" in t for t in texts.values()), texts
    heads = sorted(k.partition("#")[2] for k in writers_of(out))
    assert "Second" not in heads and "Second, corrected" in heads and "Third" in heads, heads


def test_a_copy_dropped_from_the_carried_file_loses_its_writer(tmp: str) -> None:
    """The copy of a section dropped from a moved-in file takes its recorded writer with it; the section that stays keeps
    its own (a writer is recorded under the path the section now lives at)."""
    one = {"observed_at": "2026-09-18", "class": "workflow", "topic": "alpha-one", "title": "One", "body": "First way.", "evidence": ["h1"]}
    two = {"observed_at": "2026-09-18", "class": "workflow", "topic": "alpha-two", "title": "Two", "body": "Second way.", "evidence": ["h2"]}
    three = {"observed_at": "2026-09-18", "class": "workflow", "topic": "three", "title": "Three", "body": "Third way.", "evidence": ["h3"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [one])})
    with_agents(drain, {"h1": "dev-01", "h2": "dev-01", "h3": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    flat = proj(out, "alpha", "workflow.md")
    with open(flat, "a", encoding="utf-8") as fh:
        fh.write("\n## Two (2)\n\nSecond way.\n")
    report = with_writers(out)
    key = next(k for k in report["section_writers"] if k.endswith("#One"))
    report["section_writers"][key.partition("#")[0] + "#Two (2)"] = {"agent": "dev-01", "host": "hostA", "observed": "2026-09-18"}
    with open(report_path(out), "w", encoding="utf-8") as fh:
        json.dump(report, fh)
    set_claims(claims_dir, "alpha", [two, three])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    migrated = json.loads(read(report_path(out)))["migrated"]
    assert any("'Two (2)' dropped from workflow/alpha-one.md" in m for m in migrated), migrated
    heads = sorted(k.partition("#")[2] for k in writers_of(out))
    assert "Two (2)" not in heads and "One" in heads, heads


def test_a_retired_heading_takes_its_writer_with_it_while_the_file_stays_and_a_fabric_slice_routes_through_the_real_report(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "Keep me", "body": "Stays.", "evidence": ["h1"], "observed_at": "2026-09-18"},
        {"class": "solution", "topic": "one", "title": "Retire me", "body": "Goes.", "evidence": ["h1"], "observed_at": "2026-09-18"},
        {"class": "domain", "topic": "field", "title": "Field fact", "body": "True.", "evidence": ["h1"], "observed_at": "2026-09-18"}])})
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"content_hash": "h1", "agent": "python-dev-03", "host": "hostA"}) + "\n")
    assert run_assemble(drain, claims_dir, out).returncode == 0
    heads = lambda: {k.partition("#")[2] for k in writers_of(out)}
    assert {"Keep me", "Retire me", "Field fact"} <= heads()
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    import memory_flags
    (fkey,) = [k for k in writers_of(out) if k.endswith("#Field fact")]
    assert fkey.startswith(memory_flags.REPORT_PREFIX["f"] + "domains/alpha/"), fkey
    rel = fkey[len(memory_flags.REPORT_PREFIX["f"]):].partition("#")[0]
    (flag,) = memory_flags.flags_from_rows("agent-fabric", [{"slice": rel, "heading": "Field fact", "role": "alpha", "verdict": "stale-hard",
                                                            "paths": [], "anchors": [{"status": "stale-hard", "anchor": "a.py"}]}], memory_flags.REPORT_PREFIX["f"])
    assert flag.report_key == fkey
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [retire("Retire me", topic="one", evidence="h1")]), fh)
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02").returncode == 0
    assert "Retire me" not in heads() and "Keep me" in heads(), heads()


def write_registry(fabric: str) -> None:
    """A registry of the scratch fabric that names one project: the live projects/registry.json is the instance's, not a fixture."""
    os.makedirs(os.path.join(fabric, "projects"), exist_ok=True)
    with open(os.path.join(fabric, "projects", "registry.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "projects": {"gzapp": {}}}, fh)


def test_anchors_that_could_not_be_rendered_or_are_banned_are_refused_or_dropped(tmp: str) -> None:
    """A claims file is untrusted text: an anchor that is no anchor, of the wrong class, not a list, or more than
    ANCHORS_MAX refuses the run before anything is written; one that hygiene would substitute is dropped, never
    written with a substitution that points nowhere."""
    base = {"class": "solution", "topic": "one", "title": "T", "body": "B.", "evidence": ["h1"]}
    cases = {
        "injection": {**base, "anchors": ["a.py::x`\n## Injected"]},
        "path leaves the tree": {**base, "anchors": ["../x.py"]},
        "wrong class": {**base, "class": "domain", "anchors": ["a.py"]},
        "not a list": {**base, "anchors": "a.py"},
        "too many": {**base, "anchors": [f"f{i}.py" for i in range(21)]},
        "project the registry lacks": {**base, "anchors": ["nosuchproject:a.py::x"]},
        "prefix that is no id": {**base, "anchors": ["Gzapp:a.py"]},
    }
    for name, claim in cases.items():
        drain, claims_dir, out = build(os.path.join(tmp, name.replace(" ", "-")), {"alpha": claims("alpha", [claim])})
        proc = run_assemble(drain, claims_dir, out)
        assert proc.returncode == 1 and "CLAIM ANCHOR VIOLATIONS" in proc.stderr, (name, proc.returncode, proc.stderr)
        assert alpha_slices(out) == {}, (name, "nothing was written")
    ok = {**base, "anchors": ["a.py::fine", "gzapp:src/b.py::x: y"]}
    drain, claims_dir, out = build(os.path.join(tmp, "control"), {"alpha": claims("alpha", [ok])})
    ctl = run_assemble(drain, claims_dir, out)
    assert ctl.returncode == 1 and "projects/registry.json could not be read" in ctl.stderr, \
        ("a named project is unknown, never accepted, while the registry cannot be read", ctl.stderr)
    write_registry(out)
    ctl = run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")   # gzapp has no checkout here: only its anchor is under test
    assert ctl.returncode == 0, ("positive control: a valid anchor, and one naming a registry project, are accepted", ctl.stderr)
    unknown = {**base, "anchors": ["nosuchproject:a.py::x"]}
    drain, claims_dir, out2 = build(os.path.join(tmp, "unknown"), {"alpha": claims("alpha", [unknown])})
    os.makedirs(os.path.join(out2, "projects"))
    write_registry(out2)
    proc = run_assemble(drain, claims_dir, out2, "--allow-missing-hygiene")
    assert proc.returncode == 1 and "which projects/registry.json does not" in proc.stderr, ("registry readable, project not in it", proc.stderr)
    banned = {**base, "anchors": ["docs/Springfield.md::heading", "a.py"]}
    drain, claims_dir, out = build(os.path.join(tmp, "banned"), {"alpha": claims("alpha", [banned])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    text = "".join(alpha_slices(out).values())
    assert "Springfield" not in text and "`a.py`" in text and "docs/" not in text, text
    assert "the anchor was dropped" in proc.stderr + read(report_path(out)), "the redaction is reported"


def test_a_real_reports_section_writers_route_a_flag_to_the_agent_that_wrote_the_section(tmp: str) -> None:
    """The key the assembler writes and the key memory_flags looks up are one string: a flag of a drained
    section finds its writer through the real report, not through a hand-made dict."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "T", "body": "Body.", "evidence": ["h1"], "observed_at": "2026-09-18"}])})
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"content_hash": "h1", "agent": "python-dev-03", "host": "hostA"}) + "\n")
    assert run_assemble(drain, claims_dir, out).returncode == 0
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    import memory_flags
    writers = writers_of(out)
    (key,) = writers
    prefix = ".agent-fabric/memory/"
    assert key.startswith(prefix)
    flags = memory_flags.flags_from_rows("project", [{
        "slice": key[len(prefix):].partition("#")[0], "heading": "T", "role": "alpha", "verdict": "stale-hard",
        "paths": [], "anchors": [{"status": "stale-hard", "anchor": "a.py"}]}], prefix)
    assert flags and flags[0].report_key == key, (flags, key)
    address, how = memory_flags.route(flags[0], writers, {"alpha": ["hostA/python-dev-07", "hostA/python-dev-03"]}, set())
    assert (address, how) == ("hostA/python-dev-03", "last-writer"), (address, how)


def test_the_report_lists_review_horizons_from_the_drains_own_read_dates(tmp: str) -> None:
    """ADR-050 rule 8: the drain keeps when each section was last returned by a memory_read in its own state file, lists
    solution sections past 30 days and sections unread for 8 weeks, and says nothing about the unread until it has
    watched that long. A state it cannot write leaves the unread list empty and says so."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "First", "body": "B1.", "evidence": ["h1"], "observed_at": "2025-12-01"},
        {"class": "solution", "topic": "one", "title": "Second", "body": "B2.", "evidence": ["h1"], "observed_at": "2025-12-28"}])})
    state = os.path.join(tmp, "state", "memory-drain-reads.json")
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"host": "boxA", "agent": "dev-01", "since_watermark": 0, "next_watermark": 5,
                   "memory_use": {"since_ms": 0, "until_ms": 5, "calls": {"memory_read": 1}, "ids_read": {"p:alpha/solution#2": 1}},
                   "counts": {"provisional_agent": 0, "in_scope": 2}}, fh)
    assert run_assemble(drain, claims_dir, out, "--reads-state", state).returncode == 0
    first = json.loads(read(report_path(out)))["review_horizons"]
    assert first["reads_state"] == "new" and first["unread"] == [] and first["unread_from"] == "2026-02-26", first
    assert [a["key"].partition("#")[2] for a in first["aged"]] == ["First"] and first["aged"][0]["days"] == 31, first["aged"]
    kept = json.loads(read(state))
    scope = kept["projects"][PROJECT]
    assert kept["fabric"] == {"seen": {}, "reads": {}} and set(scope["seen"].values()) == {"2026-01-01"}, kept
    assert list(scope["reads"].values()) == ["2026-01-01"] and next(iter(scope["reads"])).endswith("#Second"), kept
    assert os.stat(state).st_mode & 0o777 == 0o600
    os.remove(os.path.join(drain, "harvest-report.json"))
    assert run_assemble(drain, claims_dir, out, "--reads-state", state, "--stamp", "2026-03-01").returncode == 0
    later = json.loads(read(report_path(out)))["review_horizons"]
    assert later["reads_state"] == "ok" and later["unread_from"] is None, later
    assert {u["key"].partition("#")[2]: u["last_read"] for u in later["unread"]} == {"First": None, "Second": "2026-01-01"}, later["unread"]
    # A section written after the state is old has not been watched: unknown, not unread, whatever the older sections are.
    claims_path = os.path.join(claims_dir, "alpha.json")
    with open(claims_path, "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "solution", "topic": "one", "title": "Third", "body": "B3.", "evidence": ["h1"], "observed_at": "2026-02-27"}]), fh)
    assert run_assemble(drain, claims_dir, out, "--reads-state", state, "--stamp", "2026-03-02").returncode == 0
    third = json.loads(read(report_path(out)))["review_horizons"]
    assert "Third" not in {u["key"].partition("#")[2] for u in third["unread"]} and {"First", "Second"} <= {u["key"].partition("#")[2] for u in third["unread"]}, third
    assert third["unread_from"] == "2026-04-27", third
    # A state that reads but cannot be rewritten: the unread list is not trusted this drain, the aged list still is.
    os.chmod(os.path.dirname(state), 0o500)
    try:
        if not os.access(os.path.dirname(state), os.W_OK):
            proc = run_assemble(drain, claims_dir, out, "--reads-state", state, "--stamp", "2026-03-01")
            assert proc.returncode == 0 and "could not be written" in proc.stderr, proc.stderr
            unwritable = json.loads(read(report_path(out)))["review_horizons"]
            assert unwritable["reads_state"] == "unwritable" and unwritable["unread"] == [] and unwritable["aged"], unwritable
    finally:
        os.chmod(os.path.dirname(state), 0o700)


def test_the_report_records_who_last_wrote_each_section_and_keeps_it_across_drains(tmp: str) -> None:
    """ADR-050 rule 3: `section_writers` maps "<slice as the report names it>#<heading>" to the agent, host and
    Observed date of the claim that last rendered the section: what routes a flag to the agent that knows the
    section. A later drain of other sections keeps it; one that rewrites the section replaces it; a slice that is
    gone takes its sections' writers with it."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "T", "body": "Body.", "evidence": ["h1"], "observed_at": "2026-09-18"},
        {"class": "solution", "topic": "two", "title": "U", "body": "Other.", "evidence": ["h2"], "observed_at": "2026-09-19"}])})
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        for row in ({"content_hash": "h1", "agent": "python-dev-03", "host": "hostA"}, {"content_hash": "h2", "agent": "web-dev-01", "host": "hostB"}):
            fh.write(json.dumps(row) + "\n")
    with open(os.path.join(drain, "observations.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"content_hash": "h4"}) + "\n")       # no agent, no clone: an origin "unresolved"
    claims_path = os.path.join(claims_dir, "alpha.json")
    first = json.loads(read(claims_path))
    first["claims"].append({"class": "solution", "topic": "three", "title": "V", "body": "Unattributed.", "evidence": ["h4"]})
    with open(claims_path, "w", encoding="utf-8") as fh:
        json.dump(first, fh)
    assert run_assemble(drain, claims_dir, out).returncode == 0
    writers = writers_of(out)
    assert not any(k.endswith("#V") for k in writers), "a section whose origin is unresolved names no writer"
    writers = {k: v for k, v in writers.items() if not k.endswith("#V")}
    assert {k.partition("#")[2]: v for k, v in writers.items()} == {
        "T": {"agent": "python-dev-03", "host": "hostA", "observed": "2026-09-18"},
        "U": {"agent": "web-dev-01", "host": "hostB", "observed": "2026-09-19"}}, writers
    assert all(k.startswith(".agent-fabric/memory/alpha/solution/") and k.partition("#")[0].endswith(".md") for k in writers), list(writers)
    # a later drain (another stamp) writes only U, from another agent: T's writer stays, U's is replaced
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "solution", "topic": "two", "title": "U", "body": "Other.", "evidence": ["h2"], "observed_at": "2026-10-01"}]), fh)
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"content_hash": "h2", "agent": "python-dev-02", "host": "hostA"}) + "\n")
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-02-02").returncode == 0
    later = {k.partition("#")[2]: v for k, v in writers_of(out).items()}
    assert later == {"T": {"agent": "python-dev-03", "host": "hostA", "observed": "2026-09-18"},
                     "U": {"agent": "python-dev-02", "host": "hostA", "observed": "2026-10-01"}}, later
    # a slice that is gone takes its writers with it
    for key in list(writers_of(out)):
        if key.endswith("#T"):
            os.remove(os.path.join(working_copy(out), key.partition("#")[0]))
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-02-02").returncode == 0
    gone = {k.partition("#")[2] for k in writers_of(out)}
    assert gone == {"U"}, gone


def test_a_flat_file_that_moves_into_the_directory_keeps_its_untouched_sections_writers(tmp: str) -> None:
    """The flat `workflow.md` moves to `workflow/first.md` when the class splits. The report merge keeps a writer only
    while its path exists, so a writer recorded under the old path was dropped and a stale-hard flag on the untouched
    section routed to no one (a drain's review, 2026-10-18): the move re-keys it."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "first", "title": "First", "body": "one", "evidence": ["h1"], "observed_at": "2026-09-18"}])})
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"content_hash": "h1", "agent": "python-dev-03", "host": "hostA"}) + "\n")
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert list(writers_of(out)) == [".agent-fabric/memory/alpha/workflow.md#First"]
    drain, claims_dir, _ = build(os.path.join(tmp, "two"), {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "second", "title": "Second", "body": "two", "evidence": ["h2"]},
        {"class": "workflow", "topic": "third", "title": "Third", "body": "three", "evidence": ["h3"]}])})
    assert run_assemble(drain, claims_dir, out, "--stamp", "2026-02-02").returncode == 0
    assert os.path.exists(proj(out, "alpha", "workflow", "first.md")) and not os.path.exists(proj(out, "alpha", "workflow.md"))
    report = with_writers(out)
    assert report["section_writers"] == {".agent-fabric/memory/alpha/workflow/first.md#First":
                                         {"agent": "python-dev-03", "host": "hostA", "observed": "2026-09-18"}}, report["section_writers"]
    assert "section_moves" not in report, "a hand-off to the merge, not a record"


def test_a_writer_without_a_host_or_an_observed_date_is_not_recorded_and_a_whole_one_is(tmp: str) -> None:
    """The gate checks the writers file by a closed shape (agent, host, observed), and ADR-050 rule 3 routes a section with no entry to the
    running holder: an entry missing a field was one the gate refused for the whole file, and a placeholder would be a forged writer."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "whole", "title": "Whole", "body": "one", "evidence": ["h1"], "observed_at": "2026-09-18"},
        {"class": "workflow", "topic": "nohost", "title": "No host", "body": "two", "evidence": ["h2"], "observed_at": "2026-09-18"},
        {"class": "workflow", "topic": "nodate", "title": "No date", "body": "three", "evidence": ["h1"]}])})
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"content_hash": "h1", "agent": "python-dev-03", "host": "hostA"}) + "\n")
        fh.write(json.dumps({"content_hash": "h2", "agent": "python-dev-04"}) + "\n")
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert {k.partition("#")[2]: v for k, v in writers_of(out).items()} == {"Whole": {"agent": "python-dev-03", "host": "hostA", "observed": "2026-09-18"}}, writers_of(out)
    assert all(os.path.exists(proj(out, "alpha", "workflow", f"{t}.md")) for t in ("whole", "nohost", "nodate")), "precondition: all three sections were written"


def test_a_section_rewritten_by_a_writer_no_entry_can_name_loses_the_old_writer_and_a_whole_one_replaces_it(tmp: str) -> None:
    """An entry the writer cannot make whole (no host, no date, an agent the harvest could not resolve) leaves the section with none:
    the entry of the writer of its earlier text would credit someone who did not write what the section now says, and the gate, which
    checks the shape and not the truth, would accept it. The control: a whole writer replaces the earlier one."""
    def drain_two(sub: str, row: dict, observed: str | None, same_text: bool = False) -> dict:
        drain, claims_dir, out = build(sub, {"alpha": claims("alpha", [
            {"class": "solution", "topic": "two", "title": "U", "body": "First text.", "evidence": ["h2"], "observed_at": "2026-09-19"}])})
        with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"content_hash": "h2", "agent": "web-dev-01", "host": "hostB"}) + "\n")
        assert run_assemble(drain, claims_dir, out).returncode == 0
        assert {k.partition("#")[2]: v["agent"] for k, v in writers_of(out).items()} == {"U": "web-dev-01"}, "precondition: the first drain recorded its writer"
        rewrite = {"class": "solution", "topic": "two", "title": "U", "body": "First text." if same_text else "Second text, other words.", "evidence": ["h5"], "merge_target": "U"}
        set_claims(claims_dir, "alpha", [dict(rewrite, observed_at=observed) if observed else rewrite])
        with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps(dict({"content_hash": "h5"}, **row)) + "\n")
        proc = run_assemble(drain, claims_dir, out, "--stamp", "2026-10-02")
        assert proc.returncode == 0, proc.stderr
        assert ("First text." if same_text else "Second text, other words.") in "".join(read(os.path.join(dp, f)) for dp, _d, fs in os.walk(out) for f in fs if f.endswith(".md")), "precondition: the section holds the delivered text"
        return {k.partition("#")[2]: v for k, v in writers_of(out).items()}
    assert drain_two(os.path.join(tmp, "whole"), {"agent": "python-dev-02", "host": "hostA"}, "2026-10-01") == {
        "U": {"agent": "python-dev-02", "host": "hostA", "observed": "2026-10-01"}}, "the control"
    assert drain_two(os.path.join(tmp, "nohost"), {"agent": "python-dev-02"}, "2026-10-01") == {}, "no host"
    assert drain_two(os.path.join(tmp, "nodate"), {"agent": "python-dev-02", "host": "hostA"}, None) == {}, "no date"
    assert drain_two(os.path.join(tmp, "unresolved"), {}, "2026-10-01") == {}, "an agent the harvest could not resolve"
    kept = {"U": {"agent": "web-dev-01", "host": "hostB", "observed": "2026-09-19"}}
    assert drain_two(os.path.join(tmp, "same-nohost"), {"agent": "python-dev-02"}, "2026-10-01", same_text=True) == kept, "the text already there, said again by a writer with no host: its writer did write it"
    assert drain_two(os.path.join(tmp, "same-nodate"), {"agent": "web-dev-01", "host": "hostB"}, None, same_text=True) == kept, "the text already there, said again with no date"


def test_a_moved_slice_keeps_its_applied_correction_and_its_review_clock(tmp: str) -> None:
    """The slice move of the previous case re-keyed the writers only: the applied correction was dropped (its slice path no longer
    existed) and the section's first-seen date restarted, so a drain that moved a slice lost what the harvest reads to name a
    superseded original and gave an old section a new unread horizon (a drain, 2026-12-21). Both follow the move."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from assembler.slices import merge_reports
    old, new = "x/workflow.md", "x/workflow/topic.md"
    entry = {"slice": old, "heading": "H", "applied_key": "k"}
    merged = merge_reports({"stamp": "s0", "applied_corrections": [entry]},
                           {"stamp": "s", "files": [], "section_moves": {old: new}}, exists=lambda path: path == new)
    assert merged["applied_corrections"] == [dict(entry, slice=new)], merged["applied_corrections"]
    # The run's own entry may name the old path too (written before the move); and a move names no other slice's entry.
    other = {"slice": "x/other.md", "heading": "H", "applied_key": "k2"}
    both = merge_reports({"stamp": "s0"}, {"stamp": "s", "files": [], "applied_corrections": [entry, other], "section_moves": {old: new}},
                         exists=lambda path: path in (new, other["slice"]))
    assert [e["slice"] for e in both["applied_corrections"]] == [new, other["slice"]], both["applied_corrections"]
    # Whole run: the horizon state's first-seen date follows the flat file into the directory.
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "first", "title": "First", "body": "one", "evidence": ["h1"], "observed_at": "2026-09-18"}])})
    state = os.path.join(tmp, "state", "memory-drain-reads.json")
    assert run_assemble(drain, claims_dir, out, "--reads-state", state).returncode == 0
    first_seen = json.loads(read(state))["projects"][PROJECT]["seen"]
    assert list(first_seen) == [".agent-fabric/memory/alpha/workflow.md#First"], first_seen
    drain, claims_dir, _ = build(os.path.join(tmp, "two"), {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "second", "title": "Second", "body": "two", "evidence": ["h2"]},
        {"class": "workflow", "topic": "third", "title": "Third", "body": "three", "evidence": ["h3"]}])})
    assert run_assemble(drain, claims_dir, out, "--reads-state", state, "--stamp", "2026-02-02").returncode == 0
    seen = json.loads(read(state))["projects"][PROJECT]["seen"]
    moved_key = ".agent-fabric/memory/alpha/workflow/first.md#First"
    assert seen[moved_key] == first_seen[".agent-fabric/memory/alpha/workflow.md#First"] and seen[moved_key] != "2026-02-02", seen


def alpha_slices(out: str) -> dict[str, str]:
    """alpha's slice files, relative to its project directory, without the generated indexes."""
    base = proj(out, "alpha")
    return {os.path.relpath(os.path.join(d, n), base): read(os.path.join(d, n))
            for d, _ds, fs in os.walk(base) for n in fs if n.endswith(".md") and n != "INDEX.md"}


def retire(heading: str, topic: str = "retire-it", evidence: str = "h3", klass: str = "solution") -> dict:
    """A memory with a merge_target and no body (ADR-050 rule 7)."""
    return {"class": klass, "topic": topic, "title": f"Retire {heading}", "body": "", "merge_target": heading, "evidence": [evidence]}


def test_a_claim_with_a_merge_target_and_no_body_retires_the_section_and_nothing_is_written_for_it(tmp: str) -> None:
    """ADR-050 rule 7: the section leaves the corpus (its text stays in git), the file's cue is its first remaining
    section's heading, the index lists the file by that cue, and the retire claim itself renders nothing."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "Keep me", "body": "Stays.", "evidence": ["h1"]},
        {"class": "solution", "topic": "one", "title": "Retire me", "body": "Goes.", "evidence": ["h2"]}])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert any("Retire me" in x for x in alpha_slices(out).values())
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [retire("Retire me", topic="one")]), fh)
    proc = run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02")
    assert proc.returncode == 0, proc.stderr
    texts = alpha_slices(out)
    assert len(texts) == 1 and "Keep me" in next(iter(texts.values())) and "Retire me" not in next(iter(texts.values())), texts
    assert "description: Keep me" in next(iter(texts.values())), "the cue is the first remaining section's heading"
    index = read(proj(out, "alpha", "INDEX.md"))
    assert "Keep me" in index and "Retire me" not in index, index
    assert any("'Retire me' retired by its owner" in n for n in json.loads(read(report_path(out)))["retired_in_siblings"])


def test_retiring_the_only_section_removes_the_file_and_its_index_line(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "observed_at": "2026-09-18", "topic": "one", "title": "Only", "body": "Alone.", "evidence": ["h1"]}])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    (path,) = alpha_slices(out)
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [retire("Only", topic="one")]), fh)
    proc = run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02")
    assert proc.returncode == 0, proc.stderr
    assert alpha_slices(out) == {} and not os.path.exists(proj(out, "alpha", path))
    index = read(proj(out, "alpha", "INDEX.md"))
    assert "Only" not in index and path not in index, index
    rep = with_writers(out)
    assert not any(f.endswith(os.path.basename(path)) for f in rep["files"]) and not any(k.startswith(".agent-fabric/memory/alpha/") and k.endswith("#Only") for k in rep["section_writers"])


def test_a_retire_finds_its_section_in_another_topic_and_leaves_a_sibling_that_only_looks_like_it(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "Home", "body": "First.", "evidence": ["h1"]},
        {"class": "solution", "topic": "two", "title": "Elsewhere", "body": "Second.", "evidence": ["h2"]}])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [retire("Elsewhere", topic="a-memory-of-its-own")]), fh)
    proc = run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02")
    assert proc.returncode == 0, proc.stderr
    joined = "".join(alpha_slices(out).values())
    assert "Home" in joined and "Elsewhere" not in joined and "a-memory-of-its-own" not in "".join(alpha_slices(out)), \
        "the retire is not filed as a topic of its own"
    # a retire names one heading: "X (2)" is another section (it may be a kept-both sibling of some other claim) and stays
    drain2, claims2, out2 = build(os.path.join(tmp, "b"), {"alpha": claims("alpha", [
        {"class": "solution", "topic": "t", "title": "X", "body": "One.", "evidence": ["h1"]},
        {"class": "solution", "topic": "t", "title": "Y", "body": "Keep.", "evidence": ["h1"]}])})
    assert run_assemble(drain2, claims2, out2).returncode == 0
    (path,) = alpha_slices(out2)
    full = proj(out2, "alpha", path)
    with open(full, encoding="utf-8") as fh:
        text = fh.read()
    with open(full, "w", encoding="utf-8") as fh:
        fh.write(text.rstrip() + "\n\n## X (2)\n\nA kept-both sibling.\n")
    with open(os.path.join(claims2, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [retire("X", topic="t")]), fh)
    assert run_assemble(drain2, claims2, out2, "--stamp", "2026-01-02").returncode == 0
    left = next(iter(alpha_slices(out2).values()))
    assert "## Y" in left and "## X (2)" in left and "## X\n" not in left, left


def test_a_retire_reaches_a_section_in_another_part_of_a_split_topic(tmp: str) -> None:
    """A topic that outgrew its budget lives in several parts; the retire claim of that topic is filed with the
    first, and the section it names may be in a later one: that part is rewritten without it."""
    big = "x " * 3000
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "big", "title": "A", "body": big, "evidence": ["h1"]},
        {"class": "solution", "topic": "big", "title": "B", "body": big, "evidence": ["h2"]}])})
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    parts = {k: v for k, v in alpha_slices(out).items()}
    assert len(parts) >= 2 and sum("## B" in v for v in parts.values()) == 1, sorted(parts)
    holder = next(k for k, v in parts.items() if "## B" in v)
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [retire("B", topic="big")]), fh)
    proc = run_assemble(drain, claims_dir, out, "--budget", "500", "--stamp", "2026-01-02")
    assert proc.returncode == 0, proc.stderr
    after = alpha_slices(out)
    assert not any("## B" in v for v in after.values()) and any("## A" in v for v in after.values()), sorted(after)
    assert holder not in after or "## B" not in after[holder]


def test_an_empty_body_without_a_merge_target_is_no_retire(tmp: str) -> None:
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from assembler import slices
    assert slices.is_retire({"body": "", "merge_target": "H"}) and slices.is_retire({"body": " \n", "merge_target": " H "})
    assert not slices.is_retire({"body": "", "merge_target": ""}) and not slices.is_retire({"body": "", "merge_target": None})
    assert not slices.is_retire({"body": "text", "merge_target": "H"}), "a correction is not a retire"
    assert not slices.is_retire({"body": ""})


def test_retiring_a_section_nobody_holds_is_said_and_writes_nothing_on_every_drain(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "one", "title": "Stays", "body": "Here.", "evidence": ["h1"]}])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    before = alpha_slices(out)
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [retire("Never there")]), fh)
    for stamp in ("2026-01-02", "2026-01-03"):
        proc = run_assemble(drain, claims_dir, out, "--stamp", stamp)
        assert proc.returncode == 0, proc.stderr
        assert "retire of 'Never there'" in proc.stdout + proc.stderr, proc.stdout + proc.stderr
        assert alpha_slices(out) == before, "no topic is made of an empty claim"


def test_keep_both_is_remembered_on_the_next_drain(tmp: str) -> None:
    """Once the owner kept both, the same pair re-emitted (--all, a
    watermark at zero) is present as "X" and "X (2)" and is not asked
    about again: the same drain twice is the same tree (F3)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "S", "body": "First.", "evidence": ["h1"]},
        {"class": "domain", "topic": "one", "title": "S", "body": "Second.", "evidence": ["h2"]},
    ])})
    assert run_assemble(drain, claims_dir, out, *keep_both(tmp, "alpha/domain:one#S")).returncode == 0
    before = read(dom(out, "alpha", "domain.md"))
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert read(dom(out, "alpha", "domain.md")) == before


def test_another_topic_in_the_flat_class_file_is_not_this_topic_s_rival(tmp: str) -> None:
    """A flat <class>.md holds topic X; a drain brings topic Y whose heading
    equals one of X's with other text. The write phase migrates the flat
    file and writes Y to its own file — no collision exists — so the
    pre-pass must not read X's sections as Y's (F4)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "x", "title": "Shared heading", "body": "About x.", "evidence": ["h1"]},
    ])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert os.path.exists(dom(out, "alpha", "domain.md")), "precondition: the flat file"
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "domain", "topic": "x", "title": "Shared heading", "body": "About x.", "evidence": ["h1"]},
            {"class": "domain", "topic": "y", "title": "Shared heading", "body": "About y.", "evidence": ["h2"]},
        ]), fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "About y." in read(dom(out, "alpha", "domain", "y.md"))
    assert "About x." in read(dom(out, "alpha", "domain", "x.md"))


def legacy_two_topic_flat(out: str, role: str, flat_path: str, klass: str, topic: str, heading: str, text: str) -> None:
    """The flat file of a drain from before a flat file held one topic: a second topic's section appended, no recorded
    topic, the role's crossref naming both. A second topic now moves the class into its directory instead."""
    legacy = re.sub(r"(?m)^topic: .*\n", "", read(flat_path)).rstrip("\n") + f"\n\n## {heading}\n\n{text}\n"
    with open(flat_path, "w", encoding="utf-8") as fh:
        fh.write(legacy)
    crossref = proj(out, role, "crossref.json")
    doc = json.loads(read(crossref))
    next(e for kinds in doc["index"].values() for e in kinds.values())["slices"].append(f"{klass}:{topic}")
    with open(crossref, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)


def test_a_collision_inside_a_two_topic_flat_file_is_still_stopped(tmp: str) -> None:
    """Drain one brings topic x alone (a flat class file), drain two topic y
    alone (merged into the same flat file), drain three x with changed text
    under its heading. The pre-pass reads the flat file exactly when the
    write phase writes into it, so this genuine collision is refused —
    excluded whenever the crossref named two topics, it slipped through as
    an "X (2)" (re-review of 2026-09-20, N1)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "x", "title": "Hx", "body": "About x.", "evidence": ["h1"]},
    ])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    flat = proj(out, "alpha", "domain.md") if os.path.exists(proj(out, "alpha", "domain.md")) else dom(out, "alpha", "domain.md")
    legacy_two_topic_flat(out, "alpha", flat, "domain", "y", "Hy", "About y.")
    assert os.path.exists(flat) and "## Hx" in read(flat) and "## Hy" in read(flat), "precondition: one flat file, two topics"
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "domain", "topic": "x", "title": "Hx", "body": "About x, changed.", "evidence": ["h3"]}]), fh)
    before = read(flat)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "#Hx" in proc.stderr, proc.stderr   # keyed by the carried file the claim was already in
    assert read(flat) == before


def test_drop_on_a_shared_topic_keeps_it_in_every_owner_s_index(tmp: str) -> None:
    """A shared slice's only incoming claim dropped by the owner: the slice
    stays, and so does its line in every owner's index — a shared slice on
    disk is swept into its owners' indexes as the role's own are (N2)."""
    shared_claim = {"class": "domain", "topic": "one", "title": "H", "body": "First.", "evidence": ["h1"], "shared_with": ["beta"]}
    drain, claims_dir, out = build(tmp, {
        "alpha": claims("alpha", [shared_claim]),
        "beta": claims("beta", [{"class": "workflow", "topic": "own", "title": "Own", "body": "b", "evidence": ["h2"]}]),
    })
    assert run_assemble(drain, claims_dir, out).returncode == 0
    for role in ("alpha", "beta"):
        assert "shared/domain-one.md" in read(proj(out, role, "INDEX.md")), role
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{**shared_claim, "body": "Second, different.", "evidence": ["h3"]}]), fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "shared/domain:one#H" in proc.stderr, proc.stderr
    proc = run_assemble(drain, claims_dir, out, "--collision-decisions", decisions_file(tmp, {"shared/domain:one#H": "drop"}))
    assert proc.returncode == 0, proc.stderr
    assert "First." in read(shared_path(out, "domain-one.md")) and "Second" not in read(shared_path(out, "domain-one.md"))
    for role in ("alpha", "beta"):
        assert "shared/domain-one.md" in read(proj(out, role, "INDEX.md")), f"{role} lost the shared slice from its index"
    assert set(json.loads(read(report_path(out)))["roles"]) >= {"alpha", "beta"}


def test_supersede_retires_the_section_in_the_part_that_holds_it(tmp: str) -> None:
    """A topic split by budget: the rival heading sits in part two, the
    superseding claim is grouped into part one. The owner's supersede must
    retire the section where it lives and land the new text once — not
    exit 0 with both standing in two files (connected reviewer, 2026-09-20)."""
    big = "y " * 900
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grow", "title": "First", "body": big, "evidence": ["h1"]},
        {"class": "domain", "topic": "grow", "title": "Second", "body": big, "evidence": ["h2"]},
    ])})
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    parts = sorted(n for n in os.listdir(dom(out, "alpha", "domain")) if n.startswith("grow"))
    assert len(parts) >= 2, parts
    where = {n: "## Second" in read(dom(out, "alpha", "domain", n)) for n in parts}
    assert any(where.values()), where
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "domain", "topic": "grow", "title": "Second", "body": "Second, revised.", "evidence": ["h3"]}]), fh)
    proc = run_assemble(drain, claims_dir, out, "--budget", "500")
    assert proc.returncode == 1 and "alpha/domain:grow#Second" in proc.stderr, proc.stderr
    proc = run_assemble(drain, claims_dir, out, "--budget", "500", "--collision-decisions",
                        decisions_file(tmp, {"alpha/domain:grow#Second": "supersede"}))
    assert proc.returncode == 0, proc.stderr
    texts = {n: read(dom(out, "alpha", "domain", n)) for n in os.listdir(dom(out, "alpha", "domain")) if n.startswith("grow")}
    assert sum(t.count("## Second") for t in texts.values()) == 1, texts
    assert any("Second, revised." in t for t in texts.values()) and not any(big.strip() in t and "## Second" in t and "Second, revised." not in t for t in texts.values())
    assert not any("collisions:" in t for t in texts.values()), "the retired section's collision record goes with it"
    # The part that held only the retired section is gone — not left as an
    # empty file the index still points at under the moved section's cue.
    assert not any("grow-2" in n for n in texts), texts.keys()
    assert "grow-2" not in read(proj(out, "alpha", "INDEX.md"))
    assert "RETIRED in another part" in proc.stderr and "grow-2.md: 'Second' removed" in proc.stderr, proc.stderr
    assert json.loads(read(report_path(out)))["retired_in_siblings"], "the report names the sibling touched"
    # A part rewritten with a section left keeps a schema-valid frontmatter
    # (a round trip once wrote tier: "2") and a cue naming what remains.
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "domain", "topic": "grow", "title": "Third", "body": "z " * 400, "evidence": ["h4"]},
            {"class": "domain", "topic": "grow", "title": "Fourth", "body": "z " * 400, "evidence": ["h5"]},
        ]), fh)
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    parts = {n: read(dom(out, "alpha", "domain", n)) for n in os.listdir(dom(out, "alpha", "domain")) if n.startswith("grow")}
    holder = next(n for n, t in parts.items() if "## Third" in t)
    assert "## Fourth" in parts[holder] and holder != "grow.md", "precondition: Third and Fourth share a later part"
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "domain", "topic": "grow", "title": "Third", "body": "Third, revised.", "evidence": ["h6"]}]), fh)
    proc = run_assemble(drain, claims_dir, out, "--budget", "500", "--collision-decisions",
                        decisions_file(tmp, {"alpha/domain:grow#Third": "supersede"}))
    assert proc.returncode == 0, proc.stderr
    after = {n: read(dom(out, "alpha", "domain", n)) for n in os.listdir(dom(out, "alpha", "domain")) if n.startswith("grow")}
    assert sum(t.count("## Third") for t in after.values()) == 1 and any("Third, revised." in t for t in after.values()), after
    assert holder in after and "## Third" not in after[holder] and "## Fourth" in after[holder], after
    assert "tier: 2" in after[holder] and 'tier: "2"' not in after[holder], after[holder]
    assert "description: Fourth" in after[holder], after[holder]
    assert "grow-2.md: 'Third' rewritten" in proc.stderr, proc.stderr
    lint_inputs(out)
    os.makedirs(os.path.join(out, "identities", "roles"), exist_ok=True)
    with open(os.path.join(out, "identities", "roles", "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "roles": [{"id": "alpha", "title": "Alpha"}]}, fh)
    with open(ident(out, "alpha", "charter.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: alpha\nclass: charter\ndescription: d\ntier: 1\ndistilled_at: 2026-01-01\n---\n\n# alpha\n")
    assert run_assemble(drain, claims_dir, out, "--budget", "500", "--collision-decisions",
                        decisions_file(tmp, {"alpha/domain:grow#Third": "supersede"})).returncode == 0
    lint = lint_run(out)
    assert lint.returncode == 0, f"lint rejected the tree a supersede across parts left:\n{lint.stderr}"


def _lintable(out: str) -> None:
    lint_inputs(out)
    os.makedirs(os.path.join(out, "identities", "roles"), exist_ok=True)
    with open(os.path.join(out, "identities", "roles", "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "roles": [{"id": "alpha", "title": "Alpha"}]}, fh)
    with open(ident(out, "alpha", "charter.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: alpha\nclass: charter\ndescription: d\ntier: 1\ndistilled_at: 2026-01-01\n---\n\n# alpha\n")


def _lint(out: str) -> subprocess.CompletedProcess:
    return lint_run(out)


def test_a_retired_sibling_already_indexed_this_run_is_re_listed_by_what_remains(tmp: str) -> None:
    """The other ordering: the target lives in part ONE, which is full of
    carried text, so the superseding claim is grouped into part two — and
    part one was written and indexed before the retire touched it. Its
    index line must follow: re-described when a section remains; lint
    accepts the tree; a part counts once in files_written (re-review of
    2026-09-20, finding 1). Each superseding run is a drain of its own,
    stamped so: a report of the same stamp is merged into, and the count
    would then be the whole drain's."""
    big = "y " * 900
    # Part one holds First alone: its replacement goes to part one.
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grow", "title": "First", "body": big, "evidence": ["h1"]},
        {"class": "domain", "topic": "grow", "title": "Second", "body": big, "evidence": ["h2"]},
    ])})
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    assert "## First" in read(dom(out, "alpha", "domain", "grow.md")), "precondition: First in part one"
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "domain", "topic": "grow", "title": "First", "body": "w " * 200, "evidence": ["h3"]}]), fh)
    _lintable(out)
    proc = run_assemble(drain, claims_dir, out, "--budget", "500", "--collision-decisions",
                        decisions_file(tmp, {"alpha/domain:grow#First": "supersede"}), "--stamp", "2026-01-02")
    assert proc.returncode == 0, proc.stderr
    parts = {n: read(dom(out, "alpha", "domain", n)) for n in os.listdir(dom(out, "alpha", "domain")) if n.startswith("grow")}
    assert sum(t.count("## First") for t in parts.values()) == 1 and any("w w w" in t for t in parts.values()), parts
    index = read(proj(out, "alpha", "INDEX.md"))
    listed = [ln for ln in index.splitlines() if "grow" in ln]
    assert all(any(n in ln for n in parts) for ln in listed), f"the index lists a part that is not on disk: {listed}"
    lint = _lint(out)
    assert lint.returncode == 0, lint.stderr
    report = json.loads(read(report_path(out)))
    # grow.md and INDEX.md. The section being replaced is not carried text,
    # so the superseding claim lands in part one beside nothing and
    # grow-2.md is untouched; part one used to be written, emptied by the
    # retire and removed, taking the topic's name with it (2026-09-25).
    assert report["files_written"] == 2, report["files_written"]
    assert os.path.exists(dom(out, "alpha", "domain", "grow.md"))

    # Rewritten shape: part one keeps Second after First is retired from it.
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "domain", "topic": "keep", "title": "Alpha one", "body": "z " * 400, "evidence": ["h4"]},
            {"class": "domain", "topic": "keep", "title": "Beta two", "body": "z " * 400, "evidence": ["h5"]},
            {"class": "domain", "topic": "keep", "title": "Gamma three", "body": big, "evidence": ["h6"]},
        ]), fh)
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    first_part = read(dom(out, "alpha", "domain", "keep.md"))
    assert "## Alpha one" in first_part and "## Beta two" in first_part, "precondition: two sections share part one"
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "domain", "topic": "keep", "title": "Alpha one", "body": big, "evidence": ["h7"]}]), fh)
    proc = run_assemble(drain, claims_dir, out, "--budget", "500", "--collision-decisions",
                        decisions_file(tmp, {"alpha/domain:keep#Alpha one": "supersede"}), "--stamp", "2026-01-03")
    assert proc.returncode == 0, proc.stderr
    first_part = read(dom(out, "alpha", "domain", "keep.md"))
    assert "## Alpha one" not in first_part and "## Beta two" in first_part and "description: Beta two" in first_part, first_part
    index = read(proj(out, "alpha", "INDEX.md"))
    assert "keep.md" in index and "Beta two" in index and "keep (domain)" not in index, index
    lint = _lint(out)
    assert lint.returncode == 0, lint.stderr
    assert json.loads(read(report_path(out)))["files_written"] == 3, "keep.md, keep-2.md, INDEX.md — the rewritten part once"

    # The opposite ordering: the superseding claim lands in part one while
    # part two, which holds the target, also receives a new claim — the
    # part is rewritten by the retire and then written by the loop; once.
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "domain", "topic": "twice", "title": "One", "body": big, "evidence": ["h8"]},
            {"class": "domain", "topic": "twice", "title": "Two", "body": "z " * 300, "evidence": ["h9"]},
            {"class": "domain", "topic": "twice", "title": "Three", "body": "z " * 300, "evidence": ["h10"]},
        ]), fh)
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    assert "## Two" in read(dom(out, "alpha", "domain", "twice-2.md")), "precondition: Two in part two"
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "domain", "topic": "twice", "title": "Two", "body": "Two, revised.", "evidence": ["h11"]},
            {"class": "domain", "topic": "twice", "title": "Four", "body": big, "evidence": ["h12"]},
        ]), fh)
    proc = run_assemble(drain, claims_dir, out, "--budget", "500", "--collision-decisions",
                        decisions_file(tmp, {"alpha/domain:twice#Two": "supersede"}), "--stamp", "2026-01-04")
    assert proc.returncode == 0, proc.stderr
    n_parts = len([n for n in os.listdir(dom(out, "alpha", "domain")) if n.startswith("twice")])
    assert json.loads(read(report_path(out)))["files_written"] == n_parts + 1, (n_parts, proc.stderr)
    assert _lint(out).returncode == 0


def test_a_retired_sibling_loses_its_collision_record_and_clips_its_cue(tmp: str) -> None:
    """The rewritten part's frontmatter is edited as text: a `collisions:`
    list whose only entry was the retired title disappears whole (with
    (?s) the item pattern ran to the frontmatter's end and left a bare
    key), and the refreshed description is clipped as every description
    the assembler writes is (findings 2 and 3)."""
    long_title = "A heading long enough to overrun the schema's description limit " * 5
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grow", "title": "First", "body": "y " * 900, "evidence": ["h1"]},
        {"class": "domain", "topic": "grow", "title": "Third", "body": "z " * 300, "evidence": ["h2"]},
        {"class": "domain", "topic": "grow", "title": long_title.strip(), "body": "z " * 300, "evidence": ["h3"]},
    ])})
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    sibling = dom(out, "alpha", "domain", "grow-2.md")
    text = read(sibling)
    assert "## Third" in text and "## A heading long" in text, "precondition: Third and the long heading share part two"
    # Seed a collision record naming Third where the assembler writes it —
    # BEFORE origin: and derived_from:, so a pattern that runs to the end
    # of the frontmatter would swallow those keys' lines too.
    assert "\norigin:\n" in text, text
    text = text.replace("\norigin:\n", '\ncollisions:\n  - "Third"\norigin:\n', 1)
    with open(sibling, "w", encoding="utf-8") as fh:
        fh.write(text)
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "domain", "topic": "grow", "title": "Third", "body": "Third, revised.", "evidence": ["h4"]}]), fh)
    _lintable(out)
    proc = run_assemble(drain, claims_dir, out, "--budget", "500", "--collision-decisions",
                        decisions_file(tmp, {"alpha/domain:grow#Third": "supersede"}))
    assert proc.returncode == 0, proc.stderr
    after = read(sibling)
    front = after.split("\n---\n")[0]
    assert "collisions" not in front, front
    desc = next(ln for ln in front.splitlines() if ln.startswith("description: "))
    assert len(desc) - len("description: ") <= 242 and desc.rstrip('"').endswith("…"), desc
    assert "grow-2.md: description clipped" in proc.stderr and "grow.md: description clipped" not in proc.stderr.replace("grow-2.md", ""), proc.stderr
    assert "origin:" in front and "derived_from:" in front, front
    lint = _lint(out)
    assert lint.returncode == 0, lint.stderr


def test_each_colliding_claim_has_its_own_decision_key(tmp: str) -> None:
    """Two incoming claims under one heading against a corpus section: the
    owner supersedes with one and drops the other. A key per claim (its
    first evidence hash) makes that sayable; the heading's key stays the
    default for every pair under it."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "H", "body": "Original.", "evidence": ["h1"]},
    ])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    with open(os.path.join(claims_dir, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [
            {"class": "domain", "topic": "one", "title": "H", "body": "Newest, the truth.", "evidence": ["h2"]},
            {"class": "domain", "topic": "one", "title": "H", "body": "Intermediate, wrong.", "evidence": ["h3"]},
        ]), fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "alpha/domain:one#H@h2" in proc.stderr and "alpha/domain:one#H@h3" in proc.stderr, proc.stderr
    proc = run_assemble(drain, claims_dir, out, "--collision-decisions",
                        decisions_file(tmp, {"alpha/domain:one#H@h2": "supersede", "alpha/domain:one#H@h3": "drop"}))
    assert proc.returncode == 0, proc.stderr
    text = read(dom(out, "alpha", "domain.md"))
    assert "Newest, the truth." in text and "Intermediate" not in text and "Original." not in text and text.count("## H") == 1, text
    keys = sorted(d["key"] for d in json.loads(read(report_path(out)))["collision_decisions"])
    assert keys == ["alpha/domain:one#H@h2", "alpha/domain:one#H@h3"], keys


def test_non_english_slice_is_rejected_by_the_assembler(tmp: str) -> None:
    """Non-English prose fails the same hygiene check a city name does: the
    claim is rejected and named, never written for lint to find later."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "it", "title": "T",
         "body": "Questo perche' la configurazione della nella cache dovrebbe essere anche molto lenta.",
         "evidence": ["h1"]},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1, "non-English prose must be reported"
    assert "non-English" in proc.stderr, proc.stderr
    assert not os.path.exists(dom(out, "alpha", "domain.md")), "the rejected claim was written"


def test_lint_detects_index_drift(tmp: str) -> None:
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    run_assemble(drain, claims_dir, out)
    lint_inputs(out)
    with open(proj(out, "alpha", "solution.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: alpha\nclass: solution\ndescription: added by hand\n"
                 "tier: 2\ndistilled_at: 2026-01-01\nderived_from:\n  - h1\n---\n\nbody\n")
    proc = lint_run(out)
    assert proc.returncode == 1
    assert "drifted" in proc.stderr, proc.stderr


def test_scratchpad_references_are_normalized(tmp: str) -> None:
    """A session scratchpad path must not become a crossref key.

    The index is worth keeping because its keys still resolve once the
    observation buffer is gone. A path under one session's scratchpad
    resolves nowhere — and three such keys reached the repo from other
    sessions before this existed.
    """
    scratch = ("/tmp/claude-1000/-home-user-projects-legacy-clone-9/"
               "cbbf4344-dead-beef-0000-000000000000/scratchpad/probe.test.ts")
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b",
         "evidence": ["hx"]},
    ])})
    # An observation whose only cited artifact is a scratchpad file.
    with open(os.path.join(drain, "references.json"), "w", encoding="utf-8") as fh:
        json.dump({"hx": {"files": [scratch]}}, fh)
    run_assemble(drain, claims_dir, out)

    with open(proj(out, "alpha", "crossref.json"), encoding="utf-8") as fh:
        files = json.load(fh)["index"].get("files", {})
    assert scratch not in files, f"raw session path survived: {sorted(files)}"
    # The digest distinguishes same-named artifacts from different
    # sessions; the readable tail is what the entry is FOR, so both halves
    # are asserted rather than the whole key.
    key = next((k for k in files if k.startswith("scratch:probe.test.ts#")), None)
    assert key is not None, sorted(files)
    assert re.fullmatch(r"scratch:probe\.test\.ts#[0-9a-f]{8}", key), key
    # The edge itself is preserved — normalizing must not drop provenance.
    assert files[key]["observations"] == ["hx"], files


def test_a_tracked_scratchpad_path_is_left_alone(tmp: str) -> None:
    """A `scratchpad/` segment means ephemeral only UNDER a session-temp
    root. `docs/scratchpad/decision.md` is a tracked file someone can
    open, and collapsing it would delete a valid repository path from the
    citation graph — the opposite of what the normalization is for."""
    tracked = "docs/scratchpad/decision.md"
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b",
         "evidence": ["hx"]},
    ])})
    with open(os.path.join(drain, "references.json"), "w", encoding="utf-8") as fh:
        json.dump({"hx": {"files": [tracked]}}, fh)
    run_assemble(drain, claims_dir, out)

    with open(proj(out, "alpha", "crossref.json"), encoding="utf-8") as fh:
        files = json.load(fh)["index"].get("files", {})
    assert tracked in files, sorted(files)
    assert not any(k.startswith("scratch:") for k in files), sorted(files)


def test_same_named_temp_artifacts_stay_distinct(tmp: str) -> None:
    """Two dead paths sharing a basename are not the same artifact.
    Without a distinguishing digest both reduced to `scratch:probe.cs`
    and the assembler merged their observation lists, conflating
    unrelated provenance."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b",
         "evidence": ["ha", "hb"]},
    ])})
    with open(os.path.join(drain, "references.json"), "w", encoding="utf-8") as fh:
        json.dump({"ha": {"files": ["/tmp/run-a/probe.cs"]},
                   "hb": {"files": ["/tmp/run-b/probe.cs"]}}, fh)
    run_assemble(drain, claims_dir, out)

    with open(proj(out, "alpha", "crossref.json"), encoding="utf-8") as fh:
        files = json.load(fh)["index"].get("files", {})
    keys = sorted(k for k in files if k.startswith("scratch:probe.cs#"))
    assert len(keys) == 2, keys
    # And each keeps only its OWN observation.
    assert sorted(files[keys[0]]["observations"] + files[keys[1]]["observations"]) \
        == ["ha", "hb"], files
    assert files[keys[0]]["observations"] != files[keys[1]]["observations"], files


def test_lint_rejects_a_session_temp_crossref_key(tmp: str) -> None:
    """The generator normalizes; lint is the backstop for any key that
    arrives another way (a hand edit, an older generator)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b",
         "evidence": ["h1"]},
    ])})
    run_assemble(drain, claims_dir, out)
    lint_inputs(out)

    crossref_path = proj(out, "alpha", "crossref.json")
    with open(crossref_path, encoding="utf-8") as fh:
        doc = json.load(fh)
    doc["index"].setdefault("files", {})[
        "/tmp/claude-1000/-home-user-projects-legacy-clone-9/x/scratchpad/p.ts"
    ] = {"observations": [], "slices": []}
    with open(crossref_path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2, sort_keys=True)

    proc = lint_run(out)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "session-local temp path" in proc.stderr, proc.stderr


def lintable(out: str) -> None:
    """Schemas, a catalogue naming alpha, and alpha's charter — what lint
    wants beyond what the assembler writes."""
    lint_inputs(out)
    os.makedirs(os.path.join(out, "identities", "roles"), exist_ok=True)
    with open(os.path.join(out, "identities", "roles", "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "roles": [{"id": "alpha", "title": "Alpha"}]}, fh)
    with open(ident(out, "alpha", "charter.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: alpha\nclass: charter\ndescription: d\ntier: 1\ndistilled_at: 2026-01-01\n---\n\n# alpha\n")


def run_lint_wc(out: str) -> subprocess.CompletedProcess:
    return lint_run(out)


def test_a_banned_term_in_title_or_topic_is_redacted_too_and_a_person_becomes_the_role(tmp: str) -> None:
    """The first drain that met this: the city sat in the TITLE, the body
    check passed, the written slice failed lint. Every text field is
    substituted, the topic that names the file included; a person's name
    (the operator's list, policies/hygiene.json: here a fixture, never the
    live one) becomes the role it names, and lint accepts what the
    assembler wrote."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "clean", "title": "Clean", "body": "fine", "evidence": ["h1"]},
        {"class": "workflow", "topic": "springfield-seed", "title": "The Springfield seed drops names",
         "body": "Robin Fixture asked twice; Robin caught it in the Springfield seed.", "evidence": ["h2"]},
    ])})
    os.makedirs(os.path.join(out, "policies"), exist_ok=True)
    with open(os.path.join(out, "policies", "hygiene.json"), "w", encoding="utf-8") as fh:
        json.dump({"description": "fixture", "patterns": [{"pattern": r"\bRobin(\s+Fixture)?\b",
                   "label": "person's name -- refer to the CEO by role", "refer_as": "the CEO"}]}, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    files = sorted(os.listdir(proj(out, "alpha", "workflow")))
    assert files == ["clean.md", "redacted-seed.md"], files
    text = read(proj(out, "alpha", "workflow", "redacted-seed.md"))
    assert "Springfield" not in text and "Robin" not in text, text
    assert "The [redacted] seed drops names" in text, text
    assert "The CEO asked twice; the CEO caught it in the [redacted] seed." in text, text
    report = json.loads(read(report_path(out)))
    assert any("person's name" in r and "'the CEO'" in r for r in report["redactions"]), report["redactions"]
    assert any("topic" in r for r in report["redactions"]), report["redactions"]
    lint_inputs(out)
    os.makedirs(os.path.join(out, "identities", "roles"), exist_ok=True)
    with open(os.path.join(out, "identities", "roles", "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "roles": [{"id": "alpha", "title": "Alpha"}]}, fh)
    with open(ident(out, "alpha", "charter.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: alpha\nclass: charter\ndescription: d\ntier: 1\ndistilled_at: 2026-01-01\n---\n\n# alpha\n")
    run_assemble(drain, claims_dir, out)          # re-index with the charter present
    lint = lint_run(out)
    assert lint.returncode == 0, f"lint refused what the assembler wrote:\n{lint.stdout}{lint.stderr}"


def test_an_overlong_description_is_clipped_everywhere_it_appears(tmp: str) -> None:
    """The schema caps a description at 240; a longer title is clipped at a
    word boundary in the slice AND in the index entry (an index that kept
    the long form read as drift), and the clip is reported."""
    long = "word " * 70
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "long", "title": long.strip(), "body": "b", "evidence": ["h1"]},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    text = read(proj(out, "alpha", "workflow.md"))
    desc = [l for l in text.splitlines() if l.startswith("description:")][0]
    assert len(desc) <= 240 + len("description: ") + 2 and desc.rstrip('"').endswith("…"), desc
    index = read(proj(out, "alpha", "INDEX.md"))
    assert "…" in index and long.strip() not in index
    assert "DESCRIPTIONS CLIPPED" in proc.stderr
    lintable(out); run_assemble(drain, claims_dir, out)   # re-index with the charter present
    lint = run_lint_wc(out)
    assert lint.returncode == 0, lint.stderr


def test_a_flat_class_file_moves_into_the_directory_when_the_class_splits(tmp: str) -> None:
    """Drain one: a single workflow topic -> flat workflow.md. Drain two
    brings two topics at once: the class becomes a directory and the flat
    file MOVES in (named for its one prior topic), instead of staying
    unreachable beside it and being counted as carried text for the new
    topics."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "first", "title": "First", "body": "one", "evidence": ["h1"]},
    ])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert os.path.exists(proj(out, "alpha", "workflow.md"))
    drain, claims_dir, _ = build(os.path.join(tmp, "two"), {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "second", "title": "Second", "body": "two", "evidence": ["h2"]},
        {"class": "workflow", "topic": "third", "title": "Third", "body": "three", "evidence": ["h3"]},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert not os.path.exists(proj(out, "alpha", "workflow.md")), "flat file left beside the directory"
    assert os.path.exists(proj(out, "alpha", "workflow", "first.md")), os.listdir(proj(out, "alpha", "workflow"))
    assert os.path.exists(proj(out, "alpha", "workflow", "second.md"))
    assert "First" in read(proj(out, "alpha", "workflow", "first.md"))
    assert "LAYOUT: flat class file moved" in proc.stderr
    for name in ("first.md", "second.md", "third.md"):
        text = read(proj(out, "alpha", "workflow", name))
        assert "derived_from:" in text, f"{name} lost its provenance"
    lintable(out); run_assemble(drain, claims_dir, out)   # re-index with the charter present
    lint = run_lint_wc(out)
    assert lint.returncode == 0, lint.stderr


def test_an_oversized_single_claim_is_written_whole_and_reported(tmp: str) -> None:
    """A claim larger than the budget cannot be split; it lands as one slice
    and the report says which memory to split — never an empty part one
    with no provenance followed by the whole text in part two."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "threads", "topic": "big", "title": "Big", "body": "x" * 9000, "evidence": ["h1"]},
    ])})
    proc = run_assemble(drain, claims_dir, out, "--budget", "1000")
    assert proc.returncode == 0, proc.stderr
    files = sorted(os.listdir(proj(out, "alpha")))
    assert "threads.md" in files and not any(f.startswith("threads-") for f in files), files
    assert "derived_from:" in read(proj(out, "alpha", "threads.md"))
    assert "OVER BUDGET" in proc.stderr and "split the memory" in proc.stderr, proc.stderr


def test_an_oversized_claim_is_reported_under_its_origin_login(tmp: str) -> None:
    """The author of an oversized claim is the only one who may split it, so the report groups by origin login, with the
    memory's file, its size against the budget, and one ready split request per login; a claim with no readable origin
    is listed under "unknown", and a claim under budget is listed nowhere."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "threads", "topic": "big-memory", "title": "Big", "body": "x" * 9000, "evidence": ["ha"]},
        {"class": "workflow", "topic": "big-too", "title": "Big too", "body": "y" * 9000, "evidence": ["ha"]},
        {"class": "threads", "topic": "small-memory", "title": "Small", "body": "z" * 100, "evidence": ["ha"]},
        {"class": "domain", "topic": "orphan-big", "title": "Orphan", "body": "w" * 9000, "evidence": ["h1"]},
    ])})
    with open(os.path.join(drain, "observations.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"content_hash": "ha", "agent": "python-dev-02", "host": "hostA"}) + "\n")
    proc = run_assemble(drain, claims_dir, out, "--budget", "1000")
    assert proc.returncode == 0, proc.stderr
    with open(report_path(out), encoding="utf-8") as fh:
        by_origin = json.load(fh)["oversized_by_origin"]
    assert sorted(by_origin) == ["python-dev-02", "unknown"], by_origin
    mine = by_origin["python-dev-02"]
    assert sorted(c["source_file"] for c in mine["claims"]) == ["big-memory.md", "big-too.md"], mine
    assert all(c["tokens"] == 2250 and c["budget"] == 1000 for c in mine["claims"]), mine
    assert "big-memory.md" in mine["split_request"] and "big-too.md" in mine["split_request"], mine
    assert "small-memory" not in json.dumps(by_origin), "a claim under budget was reported"
    assert [c["source_file"] for c in by_origin["unknown"]["claims"]] == ["orphan-big.md"], by_origin
    assert "split request for python-dev-02" in proc.stderr and "split request for unknown" in proc.stderr, proc.stderr


def test_an_oversized_claim_reports_the_source_file_it_names(tmp: str) -> None:
    """A claim whose memory file is not named after its topic (frontmatter name differs from the stem) reports the file
    it carries in source_file; one with a blank or non-string value, or none, falls back to the topic's name."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "threads", "topic": "renamed", "title": "A", "body": "x" * 9000, "evidence": ["ha"],
         "source_file": "the-real-stem.md"},
        {"class": "workflow", "topic": "blank", "title": "B", "body": "y" * 9000, "evidence": ["ha"], "source_file": " "},
        {"class": "domain", "topic": "wrong-type", "title": "C", "body": "w" * 9000, "evidence": ["ha"], "source_file": 7},
        {"class": "solution", "topic": "plain", "title": "D", "body": "v" * 9000, "evidence": ["ha"]},
    ])})
    proc = run_assemble(drain, claims_dir, out, "--budget", "1000")
    assert proc.returncode == 0, proc.stderr
    with open(report_path(out), encoding="utf-8") as fh:
        by_origin = json.load(fh)["oversized_by_origin"]
    got = sorted(c["source_file"] for o in by_origin.values() for c in o["claims"])
    assert got == ["blank.md", "plain.md", "the-real-stem.md", "wrong-type.md"], got


def test_a_source_file_is_screened_before_it_reaches_the_report(tmp: str) -> None:
    """source_file is distiller text that reaches the committed report and stderr: a banned name in it, a line break, a
    control byte or a path in it is dropped (the report then names the topic's file) and the drop is reported; a clean
    name positive-controls that the field is read at all."""
    bad = {"hygiene": "springfield-notes.md", "newline": "a.md\n- injected.md: ~1 tokens against 1 (slice x)",
           "escape": "a\x1b[2J.md", "path": "../etc/x.md"}
    items = [{"class": "threads", "topic": "clean", "title": "Clean", "body": "c" * 9000, "evidence": ["ha"],
              "source_file": "the-real-stem.md"}]
    for i, (name, value) in enumerate(bad.items()):
        items.append({"class": "threads", "topic": f"bad-{name}", "title": f"B{i}", "body": "b" * 9000, "evidence": ["ha"],
                      "source_file": value})
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", items)})
    proc = run_assemble(drain, claims_dir, out, "--budget", "1000")
    assert proc.returncode == 0, proc.stderr
    report = read(report_path(out))
    got = sorted(c["source_file"] for o in json.loads(report)["oversized_by_origin"].values() for c in o["claims"])
    assert got == ["bad-escape.md", "bad-hygiene.md", "bad-newline.md", "bad-path.md", "the-real-stem.md"], got
    for said in (report, proc.stderr):
        assert "springfield" not in said.lower() and "injected" not in said and "\x1b" not in said, said
    assert len(json.loads(report)["redactions"]) == 4, report


def test_a_held_slice_s_oversized_claim_leaves_the_origin_report(tmp: str) -> None:
    """--hold drops what an earlier run of the stamp said of the held slice, the per-login report included."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "threads", "topic": "big-memory", "title": "Big", "body": "x" * 9000, "evidence": ["h1"]},
        {"class": "domain", "topic": "other-big", "title": "Other", "body": "y" * 9000, "evidence": ["h1"]},
    ])})
    assert run_assemble(drain, claims_dir, out, "--budget", "1000").returncode == 0
    hold = os.path.join(tmp, "hold.json")
    with open(hold, "w", encoding="utf-8") as fh:
        json.dump(["alpha/threads:big-memory"], fh)
    proc = run_assemble(drain, claims_dir, out, "--budget", "1000", "--hold", hold)
    assert proc.returncode == 0, proc.stderr
    with open(report_path(out), encoding="utf-8") as fh:
        report = json.load(fh)
    listed = [c["slice"] for g in report["oversized_by_origin"].values() for c in g["claims"]]
    assert "alpha/threads:big-memory" in report["held_back"], report["held_back"]
    assert "alpha/threads:big-memory" not in json.dumps(report["oversized_by_origin"]), listed
    assert not any(c["slice"] == "alpha/threads:big-memory" for c in report["oversized_claim_details"]), report["oversized_claim_details"]
    assert listed == ["alpha/domain:other-big"], listed


def set_claims(claims_dir: str, role: str, items: list[dict]) -> None:
    with open(os.path.join(claims_dir, f"{role}.json"), "w", encoding="utf-8") as fh:
        json.dump(claims(role, items), fh)


def tree(out: str) -> dict[str, str]:
    """Every file under the fabric root and the working copy, by path —
    the corpus, not the drain report, which says what each run did. The writers files are the report's own section_writers since
    j360 moved it out of the report, so they are left out with it."""
    found: dict[str, str] = {}
    for dirpath, _dirs, files in os.walk(out):
        for name in files:
            if name in ("last-drain-report.json", "drain-writers.json"):
                continue
            path = os.path.join(dirpath, name)
            found[os.path.relpath(path, out)] = read(path)
    return found


def test_a_correction_naming_another_topic_s_section_replaces_it_there(tmp: str) -> None:
    """memory/README.md tells an agent to correct a wrong slice with a
    memory naming the slice's section in merge_target. That memory has
    its own topic (its file name), and the target was looked for in that
    topic alone: the correction landed as a new slice beside the stale
    one, silently (a drain's blind review, 2026-09-25). The target is
    resolved across the role's class; the section is replaced where it
    lives, and a second run of the same drain changes nothing."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "deploy", "title": "How we deploy",
         "body": "By hand, from the operator's laptop.", "evidence": ["h1"]},
        {"class": "domain", "topic": "other", "title": "Something else",
         "body": "Unrelated.", "evidence": ["h2"]},
    ])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "deploy-correction", "title": "Deploys go through the pipeline",
         "merge_target": "How we deploy", "body": "Through the pipeline, never by hand.", "evidence": ["h3"]},
    ])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    names = sorted(os.listdir(dom(out, "alpha", "domain")))
    assert names == ["deploy.md", "other.md"], f"the correction was written beside the stale slice: {names}"
    text = read(dom(out, "alpha", "domain", "deploy.md"))
    assert "Through the pipeline, never by hand." in text and "operator's laptop" not in text, text
    assert text.count("## ") == 1, text
    assert "MERGE TARGET" not in proc.stderr, proc.stderr
    before = tree(out)
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert tree(out) == before, "the same correction harvested again changed the tree"

    # A target that names no section anywhere is written as its own topic
    # and said aloud — in stderr and in the report.
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "orphan", "title": "An orphan correction",
         "merge_target": "No such heading", "body": "Text. In full, with its reason.", "evidence": ["h4"]},
    ])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "MERGE TARGET UNRESOLVED" in proc.stderr and "No such heading" in proc.stderr, proc.stderr
    assert os.path.exists(dom(out, "alpha", "domain", "orphan.md"))
    unresolved = json.loads(read(report_path(out))).get("merge_target_unresolved") or []
    assert any("No such heading" in u for u in unresolved), unresolved

    # A heading two topics hold is refused before anything is written.
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "twin-a", "title": "Twin", "body": "A.", "evidence": ["h1"]},
        {"class": "domain", "topic": "twin-b", "title": "Twin", "body": "B.", "evidence": ["h2"]},
    ])
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "fix", "title": "Fixed twin", "merge_target": "Twin",
         "body": "C. In full, with its reason.", "evidence": ["h3"]},
    ])
    before = tree(out)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1, proc.stderr
    assert "MERGE TARGET AMBIGUOUS" in proc.stderr and "domain:twin-a" in proc.stderr \
        and "domain:twin-b" in proc.stderr, proc.stderr
    assert tree(out) == before, "an ambiguous target must leave the tree untouched"

    # The same holds for a shared slice: the owners' correction replaces
    # the section in the shared topic that holds it.
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "joint", "title": "Joint finding", "shared_with": ["beta"],
         "body": "Old joint text.", "evidence": ["h1"]},
    ])
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "joint-fix", "title": "Joint finding, corrected", "shared_with": ["beta"],
         "merge_target": "Joint finding", "body": "New joint text.", "evidence": ["h2"]},
    ])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert not os.path.exists(shared_path(out, "domain-joint-fix.md")), os.listdir(shared_path(out, ""))
    joint = read(shared_path(out, "domain-joint.md"))
    assert "New joint text." in joint and "Old joint text." not in joint, joint


def with_agents(drain: str, rows: dict[str, str]) -> None:
    """Observations that name the agent, as harvest_memory.py writes them."""
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        for h, agent in sorted(rows.items()):
            fh.write(json.dumps({"content_hash": h, "agent": agent, "host": "hostA"}) + "\n")


def test_a_retitled_memory_replaces_its_own_old_section(tmp: str) -> None:
    """A memory's topic is its file name and its heading its description.
    An agent that rewrites a tracker with a new description brings a new
    heading into a topic whose every section it wrote; appending it left
    the stale "open" section standing beside the "merged" one (a drain's
    blind review, 2026-09-25). The agent's newer text supersedes its own
    older text without a question, recorded as the same-agent rule (the
    owner, 2026-09-26); an owner's decision still wins; a topic several
    agents wrote keeps appending, and a collision between two agents'
    texts still stops the drain."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "tracker", "title": "Issue 851 is open",
         "body": "Waiting on review.", "evidence": ["a1"], "observed_at": "2026-09-20"},
        {"class": "domain", "topic": "joint", "title": "First view", "body": "One.", "evidence": ["a2"]},
        {"class": "domain", "topic": "joint", "title": "Second view", "body": "Two.", "evidence": ["b1"]},
    ])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-01", "a3": "dev-01", "a4": "dev-01", "b1": "dev-02", "b2": "dev-02"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert json.loads(read(report_path(out)))["retitles"] == [], "no retitle, an empty list"
    retitle = {"class": "domain", "topic": "tracker", "title": "Issue 851 is merged",
               "body": "Merged on 2026-09-24.", "evidence": ["a3"], "observed_at": "2026-09-24"}
    set_claims(claims_dir, "alpha", [retitle])
    tracker = dom(out, "alpha", "domain", "tracker.md")
    msg = os.path.join(tmp, "msg.txt")
    proc = run_assemble(drain, claims_dir, out, "--commit-message", msg)
    assert proc.returncode == 0, proc.stderr
    # The same-agent rule decided it, so the body does not credit the owner.
    assert "Collision decisions: 1, 0 decided by the owner (--collision-decisions), 1 by the same-agent rule." in read(msg), read(msg)
    assert "SUPERSEDED, same agent" in proc.stderr and "alpha/domain:tracker#Issue 851 is merged  (dev-01)" in proc.stderr, proc.stderr
    report = json.loads(read(report_path(out)))
    assert any(d.get("rule") == "same-agent" and d["decision"] == "supersede"
               and d["key"].endswith("tracker#Issue 851 is merged") for d in report["collision_decisions"]), report["collision_decisions"]
    # ADR-050 rule 11: the report names the retitle, so nobody reads stderr for it.
    assert report["retitles"] == [{"key": "alpha/domain:tracker#Issue 851 is merged", "old_heading": "Issue 851 is open",
                                   "new_heading": "Issue 851 is merged", "agent": "dev-01", "project": report["project"],
                                   "slice": report["retitles"][0]["slice"], "decided_by": "same-agent"}], report["retitles"]
    assert report["retitles"][0]["slice"].endswith("tracker.md"), report["retitles"]
    # The same drain again finds nothing to retire; its report is the same stamp's merge and keeps what the first said.
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert json.loads(read(report_path(out)))["retitles"] == report["retitles"]
    text = read(tracker)
    assert "## Issue 851 is merged" in text and "Issue 851 is open" not in text and "Waiting" not in text, text
    assert "description: Issue 851 is merged" in text, text
    index = read(proj(out, "alpha", "INDEX.md"))
    assert "Issue 851 is open" not in index and "Issue 851 is merged" in index, index

    # The author's own merge_target naming the old section is no question.
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Issue 851 is released",
         "merge_target": "Issue 851 is merged", "body": "Released. In full, with its reason.", "evidence": ["a4"]},
    ])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "Released." in read(tracker) and read(tracker).count("## ") == 1, read(tracker)
    assert "## Issue 851 is released" in read(tracker) and "is merged" not in read(tracker), \
        "the corrected section kept its stale heading:\n" + read(tracker)

    # A topic two agents wrote is two memories: a new heading appends.
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "joint", "title": "Third view", "body": "Three.", "evidence": ["a4"]},
    ])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    joint = read(dom(out, "alpha", "domain", "joint.md"))
    assert all(h in joint for h in ("## First view", "## Second view", "## Third view")), joint

    # Another agent's text under a heading this agent wrote is still asked.
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Issue 851 is released",
         "body": "Not released yet.", "evidence": ["b2"]},
    ])
    before = read(tracker)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "SUPERSEDING?" in proc.stderr, proc.stderr
    assert read(tracker) == before, "a refused drain must not touch the slice"


def test_a_claim_in_the_carried_file_is_not_written_twice(tmp: str) -> None:
    """A flat class file holding several topics moves whole into
    `<class>/<class>-carried-<stamp>.md` when the class splits. That file
    was no topic's candidate, so the same memory harvested again was
    written a second time as `<class>/<topic>.md` beside its carried copy
    (a drain's blind review, 2026-09-25). A claim whose heading sits in
    the carried file lands there — same text a no-op, other text a
    collision the owner decides there — and a copy an earlier drain left
    in both places is dropped from the carried file, which goes when
    empty, reported."""
    one = {"class": "workflow", "topic": "alpha-one", "title": "One", "body": "First way.", "evidence": ["h1"]}
    two = {"class": "workflow", "topic": "alpha-two", "title": "Two", "body": "Second way.", "evidence": ["h2"]}
    three = {"class": "workflow", "topic": "three", "title": "Three", "body": "Third way.", "evidence": ["h3"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [one])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    flat_path = proj(out, "alpha", "workflow.md")
    legacy_two_topic_flat(out, "alpha", flat_path, "workflow", "alpha-two", "Two", "Second way.")
    assert "## One" in read(flat_path) and "## Two" in read(flat_path)

    set_claims(claims_dir, "alpha", [one, three])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    wf = proj(out, "alpha", "workflow")
    carried = os.path.join(wf, "workflow-carried-2026-01-01.md")
    assert sorted(os.listdir(wf)) == ["three.md", "workflow-carried-2026-01-01.md"], \
        f"the carried claim was written again: {sorted(os.listdir(wf))}"
    assert sum(read(os.path.join(wf, n)).count("## One") for n in os.listdir(wf)) == 1
    before = tree(out)
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert tree(out) == before, "the same drain again changed the tree"

    # A different text under the carried heading is asked about, and the
    # owner's supersede replaces it in the carried file.
    set_claims(claims_dir, "alpha", [dict(one, body="First way, revised.", evidence=["h3"])])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "alpha/workflow:workflow-carried-2026-01-01#One" in proc.stderr, proc.stderr
    proc = run_assemble(drain, claims_dir, out, "--collision-decisions", decisions_file(
        tmp, {"alpha/workflow:workflow-carried-2026-01-01#One": "supersede"}))
    assert proc.returncode == 0, proc.stderr
    assert "First way, revised." in read(carried) and "First way.\n" not in read(carried), read(carried)
    assert sorted(os.listdir(wf)) == ["three.md", "workflow-carried-2026-01-01.md"], sorted(os.listdir(wf))

    # A tree an earlier drain left with each claim in both places: the
    # carried copies go, and the emptied carried file with them.
    front, _, _ = read(carried).partition("\n## ")
    sections = {h: t for h, t in re.findall(r"^## (.+?)\n\n(.*?)(?=\n## |\Z)", read(carried), re.S | re.M)}
    for topic, heading in (("alpha-one", "One"), ("alpha-two", "Two")):
        with open(os.path.join(wf, f"{topic}.md"), "w", encoding="utf-8") as fh:
            fh.write(f"{front}\n## {heading}\n\n{sections[heading].strip()}\n")
    set_claims(claims_dir, "alpha", [dict(one, body="First way, revised.", evidence=["h3"]), two])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert not os.path.exists(carried), read(carried)
    assert sorted(os.listdir(wf)) == ["alpha-one.md", "alpha-two.md", "three.md"], sorted(os.listdir(wf))
    migrated = json.loads(read(report_path(out)))["migrated"]
    assert any("workflow-carried-2026-01-01.md removed" in m for m in migrated), migrated
    assert "carried" not in read(proj(out, "alpha", "INDEX.md"))


def _flat_then(tmp: str, first: list[dict], second: list[dict]) -> tuple[str, str, str, "subprocess.CompletedProcess"]:
    """Two runs of one stamp over one role: the way a project's bundles are drained, one run each."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", first)})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", second)
    return drain, claims_dir, out, run_assemble(drain, claims_dir, out)


def test_a_flat_file_written_by_this_stamp_keeps_its_own_topic(tmp: str) -> None:
    """Two bundles of one role in one stamp are two runs. The first writes a flat `<class>.md`; the second, bringing
    two topics, moved it in under `<class>-carried-<stamp>`, a name no memory has (InterWeave #410, 2026-10-24).
    A file this stamp wrote is one topic's, and keeps the topic."""
    one = {"class": "workflow", "topic": "alpha-one", "title": "One", "body": "First way.", "evidence": ["h3"]}
    two = {"class": "workflow", "topic": "alpha-two", "title": "Two", "body": "Second way.", "evidence": ["h2"]}
    three = {"class": "workflow", "topic": "three", "title": "Three", "body": "Third way.", "evidence": ["h3"]}
    _drain, _claims_dir, out, proc = _flat_then(tmp, [one], [two, three])
    assert proc.returncode == 0, proc.stderr
    wf = proj(out, "alpha", "workflow")
    assert sorted(os.listdir(wf)) == ["alpha-one.md", "alpha-two.md", "three.md"], sorted(os.listdir(wf))
    assert not os.path.exists(proj(out, "alpha", "workflow.md"))
    assert "## One" in read(os.path.join(wf, "alpha-one.md")) and "carried" not in read(proj(out, "alpha", "INDEX.md"))


def test_a_flat_file_that_gains_a_second_topic_moves_into_its_directory(tmp: str) -> None:
    """A second topic in a flat class file left one INDEX row and one description for two rulings, and the second
    ruling lost its cue (rust-ui-dev/rationale.md). The class moves into its directory, one file and one row per
    topic, as the carried migration does for an older file."""
    one = {"class": "workflow", "topic": "alpha-one", "title": "One cue", "body": "First way.", "evidence": ["h1"]}
    two = {"class": "workflow", "topic": "alpha-two", "title": "Two cue", "body": "Second way.", "evidence": ["h2"]}
    _drain, _claims_dir, out, proc = _flat_then(tmp, [one], [two])
    assert proc.returncode == 0, proc.stderr
    assert not os.path.exists(proj(out, "alpha", "workflow.md")), "the second topic was written into the flat file"
    wf = proj(out, "alpha", "workflow")
    assert sorted(os.listdir(wf)) == ["alpha-one.md", "alpha-two.md"], sorted(os.listdir(wf))
    index = read(proj(out, "alpha", "INDEX.md"))
    assert "One cue" in index and "Two cue" in index and "workflow/alpha-one.md" in index and "workflow/alpha-two.md" in index, index
    # Positive control: the same topic again stays where it is.
    os.makedirs(os.path.join(tmp, "again"))
    drain, claims_dir, out2 = build(os.path.join(tmp, "again"), {"alpha": claims("alpha", [one])})
    assert run_assemble(drain, claims_dir, out2).returncode == 0 and run_assemble(drain, claims_dir, out2).returncode == 0
    assert os.path.exists(proj(out2, "alpha", "workflow.md")) and not os.path.isdir(proj(out2, "alpha", "workflow"))


def test_a_merge_target_in_a_flat_file_is_followed_when_the_class_moves_in(tmp: str) -> None:
    """The class moves into its directory in the run that brings a correction of a section of the flat file: the
    correction replaces that section in the moved file, and is not written beside it as `<topic>-2.md` (#412 F1)."""
    one = {"class": "threads", "topic": "alpha-one", "title": "Open item", "body": "Stale.", "evidence": ["h3"]}
    fix = {"class": "threads", "topic": "alpha-fix", "title": "Open item settled", "body": "Settled. In full, with its reason.", "evidence": ["h2"],
           "merge_target": "Open item"}
    two = {"class": "threads", "topic": "alpha-two", "title": "Other", "body": "Other thread.", "evidence": ["h3"]}
    _drain, _claims_dir, out, proc = _flat_then(tmp, [one], [fix, two])
    assert proc.returncode == 0, proc.stderr
    files = sorted(os.listdir(proj(out, "alpha", "threads")))
    assert files == ["alpha-one.md", "alpha-two.md"], files
    text = read(proj(out, "alpha", "threads", "alpha-one.md"))
    assert "## Open item settled" in text and "Settled." in text and "Stale." not in text, text


def test_a_link_to_a_memory_written_into_another_slice_is_pointed_at_the_slice(tmp: str) -> None:
    """A memory that corrects a section is written into that section's slice, under that slice's file name; a
    `[[wikilink]]` to the memory resolved nowhere (#412 F7). The links of this drain's claims name the slice."""
    base = {"class": "workflow", "topic": "labels-english-supplier", "title": "Supplier", "body": "Text.", "evidence": ["h1"]}
    fix = {"class": "workflow", "topic": "labels-keep-is-reserved", "title": "Supplier, reserved", "body": "Reserved. In full, with its reason.",
           "evidence": ["h2"], "merge_target": "Supplier"}
    user = {"class": "solution", "topic": "placement", "title": "Placement",
            "body": "Related: [[labels-keep-is-reserved]], [[unrelated-memory]].", "evidence": ["h3"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [base])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [fix, user])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "Reserved." in read(proj(out, "alpha", "workflow", "labels-english-supplier.md")), tree(out)
    placed = read(proj(out, "alpha", "solution.md"))
    assert "[[labels-english-supplier]]" in placed and "[[labels-keep-is-reserved]]" not in placed, placed
    assert "[[unrelated-memory]]" in placed, "a name the drain did not place is left as written"

    # The same linking memory harvested again, without the correction (an applied correction is not harvested
    # twice): the same text, so a no-op and no collision (review of #368, F1).
    before = tree(out)
    set_claims(claims_dir, "alpha", [user])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert tree(out) == before

    # The link drained BEFORE the correction is pointed by the correction's run; the memory harvested again afterwards
    # is its own text, not a collision with it.
    os.makedirs(os.path.join(tmp, "order"))
    d2, c2, out2 = build(os.path.join(tmp, "order"), {"alpha": claims("alpha", [base, user])})
    assert run_assemble(d2, c2, out2).returncode == 0
    set_claims(c2, "alpha", [fix])
    assert run_assemble(d2, c2, out2).returncode == 0
    # the harvest does not bring an unchanged memory again: the correction's run points the link on disk
    assert "[[labels-english-supplier]]" in read(proj(out2, "alpha", "solution.md"))
    set_claims(c2, "alpha", [user])
    proc = run_assemble(d2, c2, out2)
    assert proc.returncode == 0, proc.stderr
    assert "[[labels-english-supplier]]" in read(proj(out2, "alpha", "solution.md"))

    # A linking memory arriving in a later run than the correction (review of #368, F2).
    later = dict(user, topic="later", title="Later", body="Also [[labels-keep-is-reserved]].", evidence=["h3"])
    set_claims(claims_dir, "alpha", [later])
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert "Also [[labels-english-supplier]]." in read(proj(out, "alpha", "solution", "later.md")), tree(out)


def test_an_older_flat_file_without_a_recorded_topic_moves_in_as_the_carried_file_for_a_new_topic(tmp: str) -> None:
    """A flat file from before a flat file recorded its topic may hold memories the crossref never named (it lists
    referenced slices only). It is not known to hold the topic a drain brings (F13 of #437 round 5: per-bundle runs piled
    unrelated topics into it), so one new topic moves it into the directory whole as the carried file; labelling it by the
    crossref's topic relabelled another memory's sections and the next drain wrote them twice (review of #368, F1), so the
    sections it holds stay one each, and a memory harvested again lands where it already is."""
    xx = {"class": "workflow", "topic": "xx", "title": "X", "body": "About x.", "evidence": ["h1"]}
    yy = {"class": "workflow", "topic": "yy", "title": "Y", "body": "About y.", "evidence": ["h3"]}
    zz = {"class": "workflow", "topic": "zz", "title": "Z", "body": "About z.", "evidence": ["h3"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [xx])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    flat = proj(out, "alpha", "workflow.md")
    # the crossref names xx only; the file also holds zz and records no topic
    legacy = re.sub(r"(?m)^topic: .*\n", "", read(flat)).rstrip("\n") + "\n\n## Z\n\nAbout z.\n"
    with open(flat, "w", encoding="utf-8") as fh:
        fh.write(legacy)
    set_claims(claims_dir, "alpha", [yy])
    assert run_assemble(drain, claims_dir, out).returncode == 0
    directory = proj(out, "alpha", "workflow")
    assert not os.path.exists(flat) and sorted(os.listdir(directory)) == ["workflow-carried-2026-01-01.md", "yy.md"], tree(out)
    set_claims(claims_dir, "alpha", [zz])
    assert run_assemble(drain, claims_dir, out).returncode == 0
    held = "".join(read(os.path.join(directory, n)) for n in sorted(os.listdir(directory)))
    assert held.count("## Z") == 1 and held.count("## X") == 1, tree(out)


def test_a_link_is_pointed_only_at_the_slice_of_its_own_roles_memory(tmp: str) -> None:
    """Two roles may each have a memory of one name; the correction of one role's, filed in a slice, does not take
    the other role's link to its own memory with it (review of #368, F5)."""
    base = {"class": "workflow", "topic": "bar", "title": "Bar", "body": "Text.", "evidence": ["h1"]}
    fix = {"class": "workflow", "topic": "foo", "title": "Bar, fixed", "body": "Fixed. In full, with its reason.", "evidence": ["h2"],
           "merge_target": "Bar"}
    other = {"class": "solution", "topic": "uses-foo", "title": "Uses", "body": "See [[foo]].", "evidence": ["h3"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [base]), "beta": claims("beta", [])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [fix, dict(other, topic="a-uses-foo")])
    set_claims(claims_dir, "beta", [dict(other, topic="b-uses-foo")])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "[[bar]]" in read(proj(out, "alpha", "solution.md")) or "[[bar]]" in "".join(
        read(os.path.join(proj(out, "alpha", "solution"), n)) for n in os.listdir(proj(out, "alpha", "solution")))
    assert "[[foo]]" in read(proj(out, "beta", "solution.md")), "another role's own memory keeps its link"


def test_a_claim_differing_only_in_a_link_target_is_still_a_collision(tmp: str) -> None:
    """Another agent's text under a heading that differs in where a link points is different text (review of #368,
    F3): asked about, not replaced."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "deploy", "title": "Deploy", "body": "Run [[deploy-v1]] first.", "evidence": ["a1"]}])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-02"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [
        {"class": "solution", "topic": "deploy", "title": "Deploy", "body": "Run [[deploy-v2]] first.", "evidence": ["a2"]}])
    before = tree(out)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "SUPERSEDING?" in proc.stderr, proc.stderr
    assert tree(out) == before


def test_a_refused_drain_does_not_point_the_links_on_disk(tmp: str) -> None:
    """A run that is refused wrote nothing, links included (review of #368, F4): the correction it carried was not
    applied, and a link pointed at it would name a slice it is not in."""
    base = {"class": "workflow", "topic": "supplier", "title": "Supplier", "body": "Text.", "evidence": ["a1"]}
    user = {"class": "solution", "topic": "placement", "title": "Placement", "body": "See [[reserved]].", "evidence": ["a1"]}
    fix = {"class": "workflow", "topic": "reserved", "title": "Supplier, reserved", "body": "Reserved. In full, with its reason.",
           "evidence": ["a1"], "merge_target": "Supplier"}
    first = {"class": "domain", "topic": "deploy", "title": "Deploy", "body": "One way.", "evidence": ["a1"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [base, user, first])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-02"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [fix, dict(first, body="Another way.", evidence=["a2"])])
    before = tree(out)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "SUPERSEDING?" in proc.stderr, proc.stderr
    assert tree(out) == before and "[[reserved]]" in read(proj(out, "alpha", "solution.md"))
    # Positive control: without the colliding claim the same correction points the link.
    set_claims(claims_dir, "alpha", [fix])
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert "[[supplier]]" in read(proj(out, "alpha", "solution.md"))


def test_a_linking_memory_harvested_again_with_its_correction_is_no_collision(tmp: str) -> None:
    """The correction and the unchanged memory linking it arrive in one run, over a slice two agents wrote: the link on
    disk is pointed after the pre-pass, so the pre-pass reads it pointed (review of #368, F5)."""
    base = {"class": "workflow", "topic": "supplier", "title": "Supplier", "body": "Text.", "evidence": ["a1"]}
    user = {"class": "solution", "topic": "placement", "title": "Placement", "body": "See [[reserved]].", "citations": {"memories": ["reserved"]}, "evidence": ["a1", "a2"]}
    fix = {"class": "workflow", "topic": "reserved", "title": "Supplier, reserved", "body": "Reserved. In full, with its reason.",
           "evidence": ["a1"], "merge_target": "Supplier"}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [base, user])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-02"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [fix, user])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0 and "SUPERSED" not in proc.stderr, proc.stderr
    placed = read(proj(out, "alpha", "solution.md"))
    assert "See [[supplier]]." in placed and "*References: supplier*" in placed, placed


def test_the_pre_pass_points_a_link_once_as_the_write_does(tmp: str) -> None:
    """`pointed` returns what point_disk leaves: one pass with the role's map, which holds the shared names too (review
    of #368, F6). A name that is also a corrected memory's stem is not rewritten a second time."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from types import SimpleNamespace
    from assembler.targets import pointed
    run = SimpleNamespace(disk_links=[("alpha", ["a"], {"reserved": "supplier", "supplier": "workflow-foo"}),
                                      (None, ["s"], {"supplier": "workflow-foo"})])
    assert pointed(run, "alpha", "See [[reserved]].") == "See [[supplier]]."
    assert pointed(run, None, "See [[supplier]].") == "See [[workflow-foo]]."
    assert pointed(run, "beta", "See [[reserved]].") == "See [[reserved]]."


def test_part_one_of_a_split_topic_is_always_the_topic_file(tmp: str) -> None:
    """A topic near its budget whose one section is superseded: the old
    section was counted as carried text, the new one pushed to part two,
    and the supersede then retired part one's only section and removed
    the file — `grow.md` became `grow-2.md` and every `[[grow]]` link
    dangled (a drain of 2026-09-25). The text being replaced is not
    carried, and part one is `<topic>.md` whenever the topic has any
    section; the index lists every part."""
    big = "y " * 850
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grow", "title": "Big", "body": big, "evidence": ["h1"]},
        {"class": "domain", "topic": "other", "title": "Other", "body": "o", "evidence": ["h2"]},
    ])})
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    d = dom(out, "alpha", "domain")
    assert sorted(n for n in os.listdir(d) if n.startswith("grow")) == ["grow.md"]
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "grow", "title": "Big", "merge_target": "Big",
         "body": "z " * 850, "evidence": ["h3"]},
    ])
    proc = run_assemble(drain, claims_dir, out, "--budget", "500")
    assert proc.returncode == 0, proc.stderr
    parts = sorted(n for n in os.listdir(d) if n.startswith("grow"))
    assert parts == ["grow.md"], f"part one lost its name: {parts}"
    assert ("z " * 850).strip() in read(os.path.join(d, "grow.md"))

    # Carried text plus a new claim over the budget: two parts, the first
    # still grow.md, and the index lists both.
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "grow", "title": "More", "body": "m " * 850, "evidence": ["h1"]},
    ])
    proc = run_assemble(drain, claims_dir, out, "--budget", "500")
    assert proc.returncode == 0, proc.stderr
    parts = sorted(n for n in os.listdir(d) if n.startswith("grow"))
    assert parts == ["grow-2.md", "grow.md"], parts
    index = read(proj(out, "alpha", "INDEX.md"))
    assert all(f"domain/{p}" in index for p in parts), index

    # A part one gone from an earlier drain's tree is restored from the
    # lowest part when the topic is next written.
    os.replace(os.path.join(d, "grow.md"), os.path.join(d, "grow-3.md"))
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "grow", "title": "More", "body": "m " * 850, "evidence": ["h1"]},
    ])
    proc = run_assemble(drain, claims_dir, out, "--budget", "500")
    assert proc.returncode == 0, proc.stderr
    parts = sorted(n for n in os.listdir(d) if n.startswith("grow"))
    assert "grow.md" in parts, parts
    texts = "".join(read(os.path.join(d, p)) for p in parts)
    assert texts.count("## More") == 1 and texts.count("## Big") == 1, parts
    assert any("part one restored" in m for m in json.loads(read(report_path(out)))["migrated"])
    index = read(proj(out, "alpha", "INDEX.md"))
    assert all(f"domain/{p}" in index for p in parts), index


def harvest_report(drain: str, agent: str, host: str, next_watermark: int | None) -> None:
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"agent": agent, "host": host, "since_watermark": 0, "next_watermark": next_watermark,
                   "counts": {"provisional_agent": 0, "in_scope": 1}}, fh)


def test_the_drain_report_gathers_every_bundle_of_one_drain(tmp: str) -> None:
    """A drain across accounts is one run per bundle into one working copy,
    and each run rewrote the report whole: the committed report described
    the last bundle alone, and an index-only run wrote empty watermarks
    (a drain's blind review, 2026-09-25). Runs of one stamp merge; a new
    stamp replaces all but the watermarks, which never move back; and no
    path in the report is absolute."""
    drain_a, claims_a, out = build(os.path.join(tmp, "a"), {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "Same title", "body": "First.", "evidence": ["h1"]},
        {"class": "domain", "topic": "one", "title": "Same title", "body": "Second.", "evidence": ["h2"]},
        {"class": "solution", "topic": "long", "title": "A cue that runs on " * 20,
         "body": "Seen in Springfield.", "evidence": ["h3"]},
    ])})
    harvest_report(drain_a, "dev-01", "hostA", 2000)
    proc = run_assemble(drain_a, claims_a, out, *keep_both(tmp, "alpha/domain:one#Same title"))
    assert proc.returncode == 0, proc.stderr
    drain_b, claims_b, _ = build(os.path.join(tmp, "b"), {"beta": claims("beta", [
        {"class": "solution", "topic": "two", "title": "Beta fact", "body": "b", "evidence": ["h2"]},
    ])})
    harvest_report(drain_b, "dev-02", "hostB", 3000)
    proc = run_assemble(drain_b, claims_b, out)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(read(report_path(out)))
    assert report["roles"] == ["alpha", "beta"], f"the first bundle's roles were lost: {report['roles']}"
    assert [d["key"] for d in report["collision_decisions"]] == ["alpha/domain:one#Same title"], \
        report["collision_decisions"]
    assert report["watermarks"] == {"dev-01@hostA": 2000, "dev-02@hostB": 3000}, report["watermarks"]
    assert set(report["telemetry"]) == {"alpha", "beta"}, report["telemetry"]
    assert any("alpha/" in f for f in report["files"]) and any("beta/" in f for f in report["files"]), report["files"]
    assert report["files_written"] == len(report["files"])

    # Every path is relative: to the working copy, or to the fabric root.
    text = read(report_path(out))
    assert tmp not in text and os.path.realpath(tmp) not in text, "an absolute path reached the report"
    paths = report["files"] + [e.split(":")[0] for e in report["redactions"] + report["clipped_descriptions"]]
    assert report["redactions"] and report["clipped_descriptions"], report
    assert all(not p.startswith(("/", "..")) for p in paths), paths
    assert ".agent-fabric/memory/beta/solution.md" in report["files"], report["files"]
    assert "memory/domains/alpha/domain.md" in report["files"], report["files"]

    # Re-running a bundle does not count it twice.
    admitted = report["telemetry"]["beta"]["admitted"]
    assert run_assemble(drain_b, claims_b, out).returncode == 0
    assert json.loads(read(report_path(out)))["telemetry"]["beta"]["admitted"] == admitted

    # An index-only run (no claims, a harvest that read nothing) keeps
    # every watermark and every earlier bundle's record.
    drain_c, claims_c, _ = build(os.path.join(tmp, "c"), {"beta": claims("beta", [])})
    harvest_report(drain_c, "dev-02", "hostB", None)
    assert run_assemble(drain_c, claims_c, out).returncode == 0
    report = json.loads(read(report_path(out)))
    assert report["watermarks"] == {"dev-01@hostA": 2000, "dev-02@hostB": 3000}, report["watermarks"]
    assert report["roles"] == ["alpha", "beta"] and report["collision_decisions"], report

    # The next drain replaces the record. A harvest sets its own store's
    # mark, lower too — the harvester holds it below a memory it could not
    # render, so that memory is read again — and leaves every other store's.
    harvest_report(drain_b, "dev-02", "hostB", 2500)
    assert run_assemble(drain_b, claims_b, out, "--stamp", "2026-01-02").returncode == 0
    report = json.loads(read(report_path(out)))
    assert report["stamp"] == "2026-01-02" and report["roles"] == ["beta"], report["roles"]
    assert report["collision_decisions"] == [], report["collision_decisions"]
    assert report["watermarks"] == {"dev-01@hostA": 2000, "dev-02@hostB": 2500}, report["watermarks"]


def test_a_claim_body_s_own_headings_never_open_a_section(tmp: str) -> None:
    """A claim renders as one `## <heading>` section, but a memory may
    carry `## ` headings of its own; the reader split the section at
    them, the first part lost its dated footer, and re-running the same
    bundle was refused as a collision with itself. Body headings are
    demoted one level, the same claims twice give a byte-identical tree,
    and a slice already written the old way is repaired on its next
    write rather than refused."""
    body = "Intro line.\n\n## Inner heading\n\nInner text.\n\n### Deeper\n\nDeep text."
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "doc", "title": "A structured memory", "body": body,
         "evidence": ["h1"], "observed_at": "2026-09-20"},
        {"class": "domain", "topic": "other", "title": "Other", "body": "o", "evidence": ["h2"]},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    path = dom(out, "alpha", "domain", "doc.md")
    before = tree(out)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, f"the same bundle again was refused:\n{proc.stderr}"
    assert tree(out) == before, "the same claims twice changed the tree"
    text = read(path)
    assert text.count("\n## ") == 1 and "### Inner heading" in text and "#### Deeper" in text, text
    assert "*Observed 2026-09-20 (alpha)*" in text, text

    # A slice written before the demotion: its body headings split it.
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.replace("### Inner heading", "## Inner heading").replace("#### Deeper", "### Deeper"))
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, f"a slice written the old way was refused against itself:\n{proc.stderr}"
    assert read(path) == text, read(path)
    assert tree(out) == before


def test_one_agent_s_memories_in_a_flat_class_file_are_not_one_retitled_memory(tmp: str) -> None:
    """A flat class file holds every memory of its class until the class
    splits. Read as the one topic of the drain, sections one agent wrote
    for other memories made that agent's next memory a "retitle", and
    the same-agent rule deleted every earlier memory (a drain's blind
    review, 2026-09-26). A new memory is a new fact: A, B and C all
    stand. In the topic's own file a retitle still supersedes, and so
    does the agent's new text under its own heading."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "topic-a", "title": "Fact A", "body": "A.", "evidence": ["a1"]},
    ])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-01", "a3": "dev-01", "a4": "dev-01", "a5": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    for topic, title, h in (("topic-b", "Fact B", "a2"), ("topic-c", "Fact C", "a3")):
        set_claims(claims_dir, "alpha", [
            {"class": "domain", "topic": topic, "title": title, "body": title[-1] + ".", "evidence": [h]},
        ])
        proc = run_assemble(drain, claims_dir, out)
        assert proc.returncode == 0, proc.stderr
        assert "SUPERSEDED" not in proc.stderr, proc.stderr
    # Each topic has its own file once a second one arrives (a flat file holds one topic's sections).
    flat = "".join(read(dom(out, "alpha", "domain", n)) for n in sorted(os.listdir(dom(out, "alpha", "domain"))))
    assert all(f"## Fact {x}" in flat for x in "ABC"), f"an earlier memory was deleted:\n{flat}"

    # The directory shape: the topic's own file is one memory.
    drain2, claims2, out2 = build(os.path.join(tmp, "dir"), {"alpha": claims("alpha", [
        {"class": "domain", "topic": "tracker", "title": "Issue 851 open", "body": "Open.", "evidence": ["a1"]},
        {"class": "domain", "topic": "other", "title": "Other", "body": "O.", "evidence": ["a2"]},
    ])})
    with_agents(drain2, {"a1": "dev-01", "a2": "dev-01", "a3": "dev-01", "a4": "dev-01"})
    assert run_assemble(drain2, claims2, out2).returncode == 0
    set_claims(claims2, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Issue 851 merged", "body": "Merged.", "evidence": ["a3"]},
    ])
    proc = run_assemble(drain2, claims2, out2)
    assert proc.returncode == 0 and "SUPERSEDED, same agent" in proc.stderr, proc.stderr
    tracker = dom(out2, "alpha", "domain", "tracker.md")
    assert "## Issue 851 merged" in read(tracker) and "Issue 851 open" not in read(tracker), read(tracker)
    set_claims(claims2, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Issue 851 merged", "body": "Merged and released.", "evidence": ["a4"]},
    ])
    proc = run_assemble(drain2, claims2, out2)
    assert proc.returncode == 0 and "SUPERSEDED, same agent" in proc.stderr, proc.stderr
    assert "Merged and released." in read(tracker) and read(tracker).count("## ") == 1, read(tracker)
    assert "## Other" in read(dom(out2, "alpha", "domain", "other.md"))


def test_a_retitle_replaces_only_the_sections_that_share_its_cue(tmp: str) -> None:
    """ADR-050 rule 11 (ADR-014 rule 4(a)): in a topic one agent wrote, a new heading replaces the sections that
    share a cue with it, and only those. One that shares none is a new section of the topic, not a retitle, and
    nothing is superseded."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "tracker", "title": "Issue 851 is open", "body": "Waiting.", "evidence": ["a1"], "observed_at": "2026-09-20"},
        {"class": "domain", "topic": "tracker", "title": "Release checklist", "body": "Steps.", "evidence": ["a2"], "observed_at": "2026-09-20"},
        {"class": "domain", "topic": "other", "title": "Other", "body": "O.", "evidence": ["a5"]}])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-01", "a3": "dev-01", "a4": "dev-01", "a5": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    tracker = dom(out, "alpha", "domain", "tracker.md")
    assert "## Issue 851 is open" in read(tracker) and "## Release checklist" in read(tracker), read(tracker)
    set_claims(claims_dir, "alpha", [{"class": "domain", "topic": "tracker", "title": "Issue 851 is merged", "body": "Merged.",
                                      "evidence": ["a3"], "observed_at": "2026-09-24"}])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0 and "SUPERSEDED, same agent" in proc.stderr, proc.stderr
    text = read(tracker)
    assert "## Issue 851 is merged" in text and "Issue 851 is open" not in text, text
    assert "## Release checklist" in text and "Steps." in text, "a section that shares no cue with the retitle stays:\n" + text
    # a heading that shares nothing with any section of the topic is a new section
    set_claims(claims_dir, "alpha", [{"class": "domain", "topic": "tracker", "title": "Unrelated weather note", "body": "Rain.",
                                      "evidence": ["a4"], "observed_at": "2026-09-25"}])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0 and "SUPERSEDED" not in proc.stderr, proc.stderr
    text = read(tracker)
    assert all(f"## {h}" in text for h in ("Issue 851 is merged", "Release checklist", "Unrelated weather note")), text


def test_one_memory_under_a_new_topic_replaces_its_own_section_in_the_flat_and_the_directory_shape(tmp: str) -> None:
    """ADR-050 rule 11 (A 2026-12-11): the evidence id does not move when the drain's substitution renames the topic, so one
    memory came back as a second slice beside the first (a project's drains of 2026-10-31 and 2026-12-07). A claim whose
    evidence is the whole derived_from of a single-claim file of another topic, written by its agent alone, replaces that
    file: from the flat class file (which the layout migration moves this run) and from a topic file. Controls: another
    agent's section, a section with more evidence, an older claim, and a file holding two claims all stay."""
    old = {"class": "domain", "topic": "redacted-outputs", "title": "outputs reproduce from cache", "body": "Old text.",
           "evidence": ["x1"], "observed_at": "2026-12-01"}
    new = {"class": "domain", "topic": "named-outputs", "title": "outputs reproduce from cache", "body": "Old text.",
           "evidence": ["x1"], "observed_at": "2026-12-07"}
    other = {"class": "domain", "topic": "other", "title": "Other", "body": "O.", "evidence": ["a9"]}

    def files(out: str) -> list[str]:
        return sorted(f for f in os.listdir(dom(out, "alpha", "domain"))) if os.path.isdir(dom(out, "alpha", "domain")) else []

    def twice(out: str) -> list[str]:
        """What lint_slices refuses (tools/fabric/lint_rules/slices.py): two slices of one class with one derived_from set."""
        seen: dict[str, list[str]] = {}
        for dirpath, _d, names in os.walk(dom(out, "alpha")):
            for n in names:
                if n.endswith(".md") and n != "INDEX.md":
                    seen.setdefault(repr(sorted(read_slice_meta(os.path.join(dirpath, n))[0].get("derived_from") or [])), []).append(n)
        return [v for v in seen.values() if len(v) > 1]

    def landed(sub: str, first: list, agents: dict[str, str], later: dict[str, str] | None = None) -> tuple[str, str, str]:
        drain, claims_dir, out = build(os.path.join(tmp, sub), {"alpha": claims("alpha", first)})
        with_agents(drain, {"a9": "dev-01", **agents})
        with open(os.path.join(drain, "references.json"), "w", encoding="utf-8") as fh:
            json.dump({**REFERENCES, "x1": {"prs": ["#9"]}}, fh)   # the crossref names the old slice
        assert run_assemble(drain, claims_dir, out).returncode == 0
        if later:
            with_agents(drain, {"a9": "dev-01", **later})
        return drain, claims_dir, out

    # (a) the flat shape: the flat domain.md records the old topic
    drain, claims_dir, out = landed("flat", [old], {"x1": "dev-01"})
    assert os.path.exists(dom(out, "alpha", "domain.md")) and "topic: \"redacted-outputs\"" in read(dom(out, "alpha", "domain.md"))
    set_claims(claims_dir, "alpha", [new])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0 and "SUPERSEDED, same agent" in proc.stderr and "'redacted-outputs'" in proc.stderr, proc.stderr
    assert files(out) == ["named-outputs.md"] and not os.path.exists(dom(out, "alpha", "domain.md")) and not twice(out), files(out)
    assert read(dom(out, "alpha", "domain", "named-outputs.md")).count("## ") == 1
    report = with_writers(out)
    assert [(r["old_heading"], r["decided_by"]) for r in report["retitles"]] == [("outputs reproduce from cache", "same-agent")], report["retitles"]
    assert not [k for k in report["section_writers"] if "redacted-outputs" in k or "domain.md#" in k], report["section_writers"]
    assert "REPLACED across topics" in proc.stderr and "RETIRED in another part" not in proc.stderr, proc.stderr
    assert [(d["rule"], d["decision"]) for d in report["collision_decisions"]] == [("same-agent", "supersede")], report["collision_decisions"]
    crossref, index = read(proj(out, "alpha", "crossref.json")), read(proj(out, "alpha", "INDEX.md"))
    assert "domain:named-outputs" in crossref and "named-outputs" in index, "the files read are the live ones:\n" + crossref
    assert "redacted-outputs" not in crossref and "redacted-outputs" not in index, crossref + index
    # a rerun of the same drain is a no-op
    assert run_assemble(drain, claims_dir, out).returncode == 0 and files(out) == ["named-outputs.md"]

    # (b) the directory shape: the old topic is already a topic file
    drain, claims_dir, out = landed("dir", [old, other], {"x1": "dev-01"})
    assert files(out) == ["other.md", "redacted-outputs.md"], files(out)
    set_claims(claims_dir, "alpha", [new])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0 and "SUPERSEDED, same agent" in proc.stderr, proc.stderr
    assert files(out) == ["named-outputs.md", "other.md"] and not twice(out), files(out)

    # (c) controls
    def stays(sub: str, first: list, agents: dict[str, str], later: dict[str, str], claim: dict = new) -> None:
        drain, claims_dir, out = landed(sub, [*first, other], agents, later)
        set_claims(claims_dir, "alpha", [claim])
        proc = run_assemble(drain, claims_dir, out)
        # Said by the pre-pass as well as left on disk: the writer re-checks the file, which alone would hide a pre-pass that matched.
        assert proc.returncode == 0 and "SUPERSEDED" not in proc.stderr, proc.stderr
        assert "redacted-outputs.md" in files(out) and "named-outputs.md" in files(out), (sub, files(out))

    stays("agent", [old], {"x1": "dev-02"}, {"x1": "dev-01"})                       # another agent wrote the section
    stays("wider", [{**old, "evidence": ["x1", "x2"]}], {"x1": "dev-01", "x2": "dev-01"}, {"x1": "dev-01"})   # [X, Y] against [X]
    stays("older", [old], {"x1": "dev-01"}, {"x1": "dev-01"}, {**new, "observed_at": "2026-11-01"})   # ADR-014 rule 5
    stays("two-claims", [old, {**old, "title": "second claim", "body": "Second."}], {"x1": "dev-01"}, {"x1": "dev-01"})
    # the owner's word on the claim wins
    drain, claims_dir, out = landed("decided", [old, other], {"x1": "dev-01"})
    set_claims(claims_dir, "alpha", [new])
    proc = run_assemble(drain, claims_dir, out, *keep_both(tmp, "alpha/domain:named-outputs#outputs reproduce from cache"))
    assert proc.returncode == 0 and "the same evidence stood under" not in proc.stderr and "redacted-outputs.md" in files(out), proc.stderr
    # a held old topic is left alone though the drain does not bring it
    drain, claims_dir, out = landed("held", [old, other], {"x1": "dev-01"})
    set_claims(claims_dir, "alpha", [new, {**old, "body": "Old text, extended."}])
    proc = run_assemble(drain, claims_dir, out, "--hold", _hold_file(tmp, ["alpha/domain:redacted-outputs"]))
    assert proc.returncode == 0 and "redacted-outputs.md" in files(out) and "Old text, extended." not in read(dom(out, "alpha", "domain", "redacted-outputs.md")), proc.stderr
    # a drain that brings the old topic too is rewriting that file, not leaving it stale
    drain, claims_dir, out = landed("both", [old, other], {"x1": "dev-01"})
    set_claims(claims_dir, "alpha", [{**old, "body": "Old text, extended."}, new])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0 and "the same evidence stood under" not in proc.stderr and "redacted-outputs.md" in files(out), proc.stderr
    # a file a correction was applied into is no single memory's claim, though its evidence is still the claim's
    drain, claims_dir, out = landed("corrected", [old, other], {"x1": "dev-01", "x9": "dev-01"}, {"x1": "dev-01", "x9": "dev-01"})
    set_claims(claims_dir, "alpha", [{"class": "domain", "topic": "fix", "title": "outputs, corrected", "merge_target": old["title"],
                                      "body": "Corrected, in full, with its reason.", "evidence": ["x1"]}])
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [{**new, "body": "Rewritten since."}])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0 and "the same evidence stood under" not in proc.stderr and "redacted-outputs.md" in files(out), proc.stderr + str(files(out))
    # the positive control of the agent case: the same sequence by one agent is replaced
    drain, claims_dir, out = landed("agent-ok", [old, other], {"x1": "dev-01"}, {"x1": "dev-01"})
    set_claims(claims_dir, "alpha", [new])
    assert run_assemble(drain, claims_dir, out).returncode == 0 and "redacted-outputs.md" not in files(out)


def test_a_memory_rewritten_under_a_heading_with_no_shared_cue_replaces_its_single_claim(tmp: str) -> None:
    """ADR-050 rule 11, the rewritten memory: a topic holding ONE claim written by the incoming claim's agent alone
    is replaced by that agent's new claim whatever its heading. The cue test had filed the rewrite beside the old
    text as `<topic>-2` (a project's drain of 2026-12-04). Controls: another agent's claim, a topic holding two
    claims and a claim older than the section keep today's behaviour."""
    old = {"class": "domain", "topic": "lists", "title": "how a list of cases is written so each item reads alone",
           "body": "Old text.", "evidence": ["a1"], "observed_at": "2026-09-20"}
    new = {"class": "domain", "topic": "lists", "title": "lists in my English", "body": "New text.", "evidence": ["a2"],
           "observed_at": "2026-09-24"}

    def landed(sub: str, first: list, agents: dict[str, str]) -> tuple[str, str, str]:
        # A second topic, so the class is split into topic files: a lone topic stays in the flat class file, which
        # many memories share and which the rule never reads as one memory's.
        other = {"class": "domain", "topic": "other", "title": "Other", "body": "O.", "evidence": ["a9"]}
        drain, claims_dir, out = build(os.path.join(tmp, sub), {"alpha": claims("alpha", [*first, other])})
        agents = {**agents, "a9": "dev-01"}
        with_agents(drain, agents)
        assert run_assemble(drain, claims_dir, out).returncode == 0
        return drain, claims_dir, out

    drain, claims_dir, out = landed("same", [old], {"a1": "dev-01", "a2": "dev-01"})
    set_claims(claims_dir, "alpha", [new])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0 and "SUPERSEDED, same agent" in proc.stderr, proc.stderr
    home = os.path.dirname(dom(out, "alpha", "domain", "lists.md"))
    assert sorted(f for f in os.listdir(home) if f.startswith("lists")) == ["lists.md"], os.listdir(home)
    text = read(dom(out, "alpha", "domain", "lists.md"))
    assert "New text." in text and "Old text." not in text and text.count("## ") == 1, text
    report = with_writers(out)
    heads = {k.partition("#")[2] for k in report["section_writers"] if "lists.md" in k}
    assert heads == {"lists in my English"}, f"the replaced section's writer key goes with it: {heads}"
    assert [(r["old_heading"], r["new_heading"], r["decided_by"]) for r in report["retitles"]] == \
        [("how a list of cases is written so each item reads alone", "lists in my English", "same-agent")], report["retitles"]

    # Another agent's claim: not the same memory, so a section beside it, as today.
    drain, claims_dir, out = landed("other", [old], {"a1": "dev-01", "a2": "dev-02"})
    set_claims(claims_dir, "alpha", [new])
    proc = run_assemble(drain, claims_dir, out)
    text = read(dom(out, "alpha", "domain", "lists.md"))
    assert proc.returncode == 0 and "SUPERSEDED" not in proc.stderr and "Old text." in text and "New text." in text, proc.stderr + text
    assert json.loads(read(report_path(out)))["retitles"] == []

    # Two claims in the topic: the cue test, which a no-cue heading fails, so a new section.
    second = {"class": "domain", "topic": "lists", "title": "release checklist", "body": "Steps.", "evidence": ["a3"],
              "observed_at": "2026-09-20"}
    drain, claims_dir, out = landed("two", [old, second], {"a1": "dev-01", "a2": "dev-01", "a3": "dev-01"})
    set_claims(claims_dir, "alpha", [new])
    proc = run_assemble(drain, claims_dir, out)
    text = read(dom(out, "alpha", "domain", "lists.md"))
    assert proc.returncode == 0 and "SUPERSEDED" not in proc.stderr and text.count("## ") == 3, proc.stderr + text

    # Two claims of one drain under the topic are not one rewrite: each is a section, as today.
    drain, claims_dir, out = landed("pair", [old], {"a1": "dev-01", "a2": "dev-01", "a4": "dev-01"})
    set_claims(claims_dir, "alpha", [new, {**new, "title": "weather notes", "body": "Rain.", "evidence": ["a4"]}])
    proc = run_assemble(drain, claims_dir, out)
    text = read(dom(out, "alpha", "domain", "lists.md"))
    assert proc.returncode == 0 and "SUPERSEDED" not in proc.stderr and "Old text." in text and "New text." in text and "Rain." in text, proc.stderr + text

    # A topic alone in its class lives in the flat class file, which many memories share: not one memory's.
    drain, claims_dir, out = build(os.path.join(tmp, "flat"), {"alpha": claims("alpha", [old])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [new])
    proc = run_assemble(drain, claims_dir, out)
    text = read(dom(out, "alpha", "domain.md"))
    assert proc.returncode == 0 and "SUPERSEDED" not in proc.stderr and "Old text." in text and "New text." in text, proc.stderr + text

    # A file a correction was applied into holds another memory's text too, so it is no single claim's: the correction stays.
    drain, claims_dir, out = landed("corrected", [old], {"a1": "dev-01", "a2": "dev-01", "a5": "dev-01"})
    set_claims(claims_dir, "alpha", [{"class": "domain", "topic": "fix", "title": "Corrected heading", "merge_target": old["title"],
                                      "body": "Corrected, in full, with its reason and what follows from it.", "evidence": ["a5"]}])
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [new])
    proc = run_assemble(drain, claims_dir, out)
    text = read(dom(out, "alpha", "domain", "lists.md"))
    assert proc.returncode == 0 and "SUPERSEDED" not in proc.stderr and "Corrected, in full" in text and "New text." in text, proc.stderr + text

    # A claim dated before the section is asked about, never applied.
    drain, claims_dir, out = landed("older", [old], {"a1": "dev-01", "a2": "dev-01"})
    set_claims(claims_dir, "alpha", [{**new, "observed_at": "2026-09-01"}])
    before = tree(out)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "SUPERSEDING?" in proc.stderr and tree(out) == before, proc.stderr


def test_a_section_writer_key_is_checked_at_its_own_root_and_goes_with_its_heading(tmp: str) -> None:
    """ADR-050 rule 3, one writer per section that exists. A `.agent-fabric/` key is the project's own file, looked up in
    its working copy alone: the fabric root held a file at the same path and kept the key of a slice the project had
    deleted. A key whose heading its file no longer holds goes too (a section removed outside the assembler)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "observed_at": "2026-09-18", "topic": "one", "title": "Kept", "body": "Stays.", "evidence": ["h1"]}])})
    with_agents(drain, {"h1": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    report = with_writers(out)
    kept = next(k for k in report["section_writers"] if k.endswith("#Kept"))
    ghost_slice = ".agent-fabric/memory/alpha/solution/ghost.md"
    os.makedirs(os.path.join(out, os.path.dirname(ghost_slice)))
    with open(os.path.join(out, ghost_slice), "w", encoding="utf-8") as fh:
        fh.write("## Ghost\n\nIn the fabric root only.\n")
    writer = {"agent": "dev-01", "host": "hostA", "observed": "2026-09-18"}
    report["section_writers"].update({f"{ghost_slice}#Ghost": writer, f"{kept.partition('#')[0]}#Lost heading": writer})
    with open(report_path(out), "w", encoding="utf-8") as fh:
        json.dump(report, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    keys = set(writers_of(out))
    assert kept in keys, keys
    assert f"{ghost_slice}#Ghost" not in keys, "a slice the project lacks is no slice because the fabric root has the path"
    assert f"{kept.partition('#')[0]}#Lost heading" not in keys, "a heading the file no longer holds"

    # The fabric project's own report keeps such a key while the file exists: its working copy is the fabric root.
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from assembler.report import report_path_exists, report_section_held
    from assembler.core import layout
    rel = ".agent-fabric/roles/python-dev.md"
    assert os.path.exists(os.path.join(layout.FABRIC_ROOT, rel)), "the control's own premise"
    assert report_path_exists(layout.FABRIC_PROJECT_ID, rel)
    wc = os.path.join(tmp, "elsewhere")
    os.makedirs(wc)
    layout._WORKING_COPIES["demo-two"] = wc
    try:
        assert not report_path_exists("demo-two", rel), "another project's .agent-fabric/ path is not the fabric's"
        assert report_path_exists("demo-two", "tools/fabric/assemble.py"), "a path that is not a project's own is looked for in both"
        assert report_section_held(layout.FABRIC_PROJECT_ID, rel, "no such heading") is False
    finally:
        layout._WORKING_COPIES.pop("demo-two", None)


def test_a_report_still_holding_section_writers_migrates_to_the_writers_files_without_loss(tmp: str) -> None:
    """j360: the key left the report for drain-writers.json beside it, and the operator repository's keys (`operator/<path>`) for the
    operator's own file without their prefix, so each file holds only keys of the repository it is committed in. A report written
    before the split is read once as before (its key is the previous writers); nothing is lost, and the key is gone from the report."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "observed_at": "2026-09-18", "topic": "one", "title": "Kept", "body": "Stays.", "evidence": ["h1"]}])})
    with_agents(drain, {"h1": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    own = writers_of(out)
    assert own and not any(k.startswith("operator/") for k in own), "control: a first drain writes the project's file"
    real = "operator/memory/domains/rust-ui-dev/domain/one.md"
    os.makedirs(os.path.join(out, os.path.dirname(real)))
    with open(os.path.join(out, real), "w", encoding="utf-8") as fh:
        fh.write("## Field\n\nText.\n")
    writer = {"agent": "dev-02", "host": "hostB", "observed": "2026-09-18"}
    before = {**own, f"{real}#Field": writer}
    # The writers as a report before the split held them: both repositories' keys in the one key, and no file of its own.
    os.remove(os.path.join(os.path.dirname(report_path(out)), "drain-writers.json"))
    operator_file = os.path.join(out, "memory", "drain-writers.json")
    if os.path.exists(operator_file):
        os.remove(operator_file)
    report = json.loads(read(report_path(out)))
    report["section_writers"] = before
    with open(report_path(out), "w", encoding="utf-8") as fh:
        json.dump(report, fh)
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert "section_writers" not in json.loads(read(report_path(out))), "the key leaves the report"
    assert writers_of(out) == before, "the same entries, none lost"
    project_file = json.loads(read(os.path.join(os.path.dirname(report_path(out)), "drain-writers.json")))
    assert project_file == own, "the project's file holds the project's keys alone"
    assert json.loads(read(operator_file)) == {real[len("operator/"):] + "#Field": writer}, "the operator's file: its paths, no prefix"
    # An unreadable writers file refuses the run and is left as it is (unknown is not absent).
    with open(operator_file, "w", encoding="utf-8") as fh:
        fh.write("{ not json")
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and operator_file in proc.stderr, (proc.returncode, proc.stderr)
    assert read(operator_file) == "{ not json"


def test_a_section_writer_key_of_a_moved_slice_is_rekeyed_to_where_the_slice_lives(tmp: str) -> None:
    """A slice that moved left its old directory as a compatibility symlink (memory/domains -> operator/memory/domains), so the
    old key still resolved and stood beside the new one in every project's report (2026-12-07). The key is rewritten to the
    path the file lives at; where both are recorded the new key's writer stays and the old key goes; applied corrections and
    replaced sections follow the same rule."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "observed_at": "2026-09-18", "topic": "one", "title": "Kept", "body": "Stays.", "evidence": ["h1"]}])})
    with_agents(drain, {"h1": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    report = with_writers(out)
    real = "operator/memory/domains/rust-ui-dev/domain"
    os.makedirs(os.path.join(out, real))
    os.makedirs(os.path.join(out, "memory"))
    os.symlink("../operator/memory/domains", os.path.join(out, "memory", "domains"))
    for name, heading in (("both", "Both"), ("alias-only", "Alias only")):
        with open(os.path.join(out, real, f"{name}.md"), "w", encoding="utf-8") as fh:
            fh.write(f"## {heading}\n\nText.\n")
    old, new = "memory/domains/rust-ui-dev/domain", real
    older, newer, lone = {"agent": "dev-01", "host": "hostA", "observed": "2026-09-18"}, {"agent": "dev-02", "host": "hostB", "observed": "2026-09-18"}, {"agent": "dev-03", "host": "hostC", "observed": "2026-09-18"}
    report["section_writers"].update({
        f"{old}/both.md#Both": older, f"{new}/both.md#Both": newer, f"{old}/alias-only.md#Alias only": lone,
        f"{old}/gone.md#Gone": older})
    report["applied_corrections"] = [{"slice": f"{old}/both.md", "heading": "Both", "applied_key": "k"}]
    report["replaced_sections"] = [{"home": f"{old}/both.md", "heading": "Both", "key": "r"}]
    with open(report_path(out), "w", encoding="utf-8") as fh:
        json.dump(report, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    after = with_writers(out)
    writers = after["section_writers"]
    assert not [k for k in writers if k.startswith("memory/domains/")], "no key under the old path of a moved slice"
    assert writers[f"{new}/both.md#Both"] == newer, "the key written at the new path is the writer"
    assert writers[f"{new}/alias-only.md#Alias only"] == lone, "an alias-only key is rewritten, not lost"
    assert f"{new}/gone.md#Gone" not in writers and f"{old}/gone.md#Gone" not in writers, "a file nowhere is still dropped"
    # The other two ledgers are filtered again by their own holders in a whole run, so they are asked of the merge itself.
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from assembler.slices import merge_reports

    def move(path: str) -> str:
        return path.replace("memory/domains/", "operator/memory/domains/", 1) if path.startswith("memory/") else path
    merged = merge_reports(
        {"stamp": "s0", "applied_corrections": [{"slice": f"{old}/both.md", "heading": "Both", "applied_key": "k"}],
         "replaced_sections": [{"home": f"{old}/both.md", "heading": "Both", "key": "r"}]},
        {"stamp": "s", "files": [],
         "applied_corrections": [{"slice": f"{new}/both.md", "heading": "Both", "applied_key": "k"}]},
        canonical=move)
    # A drain run through the alias writes its keys through the alias: they are re-keyed too, and the newer writer stands.
    through_alias = merge_reports(
        {"stamp": "s0", "section_writers": {f"{new}/both.md#Both": older}},
        {"stamp": "s", "files": [], "section_writers": {f"{old}/both.md#Both": newer}}, canonical=move)
    assert through_alias["section_writers"] == {f"{new}/both.md#Both": newer}, through_alias["section_writers"]
    # A moved flat file: the run's moves and gone keys are spelled through the alias too, and its writer follows the file.
    moved_through_alias = merge_reports(
        {"stamp": "s0", "section_writers": {f"{old}/flat.md#H": older}},
        {"stamp": "s", "files": [], "section_moves": {f"{old}/flat.md": f"{old}/flat/topic.md"}}, canonical=move)
    assert moved_through_alias["section_writers"] == {f"{new}/flat/topic.md#H": older}, moved_through_alias["section_writers"]
    # The real canonicalisation: a stem that is no file is resolved through its parent; a link out of its root stays as it is.
    from assembler.report import report_canonical
    from assembler.core import layout
    wc = os.path.join(tmp, "wc-three")
    os.makedirs(os.path.join(wc, "operator", "memory", "shared"))
    os.makedirs(os.path.join(wc, "memory"))
    os.symlink("../operator/memory/shared", os.path.join(wc, "memory", "shared"))
    outside = os.path.join(tmp, "outside.md")
    with open(outside, "w", encoding="utf-8") as fh:
        fh.write("## X\n")
    os.symlink(outside, os.path.join(wc, "operator", "memory", "link.md"))
    layout._WORKING_COPIES["demo-three"] = wc
    try:
        assert report_canonical("demo-three", "memory/shared/domain") == "operator/memory/shared/domain", "a stem, through its parent"
        assert report_canonical("demo-three", "operator/memory/link.md") == "operator/memory/link.md", "a target outside the root"
        assert report_canonical("demo-three", "memory/nowhere/x.md") == "memory/nowhere/x.md", "nothing resolves: as it is"
    finally:
        layout._WORKING_COPIES.pop("demo-three", None)
    assert [e["slice"] for e in merged["applied_corrections"]] == [f"{new}/both.md"], "one entry, at the path the slice lives at"
    assert [e["home"] for e in merged["replaced_sections"]] == [f"{new}/both.md"]


def test_the_keys_of_an_operator_tree_outside_the_engine_resolve_as_they_did_inside_it(tmp: str) -> None:
    """Step D of the split moves operator/ out of the engine checkout (AGENT_FABRIC_OPERATOR names the tree). A fabric slice then lies
    outside FABRIC_ROOT: its key fell to the basename (two slices, one key), the existence check failed for every slice and the
    merge dropped the section writers, applied corrections and replaced sections. The key is the one the default layout gives
    (`operator/...`) and resolves into the operator's tree, as does the pre-`operator/` spelling a committed report may hold."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from assembler.core import layout, report_rel
    from assembler.report import report_canonical, report_path_exists, report_section_held
    from assembler.slices import merge_reports
    engine, operator = os.path.join(tmp, "engine"), os.path.join(tmp, "operator-repo")
    first = os.path.join(operator, "memory", "domains", "dev", "domain")
    second = os.path.join(operator, "memory", "shared")
    for directory in (engine, first, second, os.path.join(engine, "memory")):
        os.makedirs(directory, exist_ok=True)
    for path in (os.path.join(first, "same.md"), os.path.join(second, "same.md")):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("## Held\n\nText.\n")
    with open(os.path.join(engine, "memory", "README.md"), "w", encoding="utf-8") as fh:
        fh.write("engine\n")
    wc = os.path.join(tmp, "wc-four")
    os.makedirs(wc)
    from assembler import shapes as shapes_module
    saved_root, saved_op, saved_earlier = layout.FABRIC_ROOT, os.environ.get("AGENT_FABRIC_OPERATOR"), shapes_module._earlier
    layout.FABRIC_ROOT = engine
    os.environ["AGENT_FABRIC_OPERATOR"] = operator
    layout._WORKING_COPIES["demo-four"] = wc
    try:
        one, two = (report_rel(os.path.join(d, "same.md"), "demo-four") for d in (first, second))
        assert one == "operator/memory/domains/dev/domain/same.md" and two == "operator/memory/shared/same.md", (one, two)
        assert report_rel(os.path.join(engine, "memory", "README.md"), "demo-four") == "memory/README.md", "the engine's own"
        assert report_rel(os.path.join(wc, ".agent-fabric", "x.md"), "demo-four") == ".agent-fabric/x.md", "the project's own"
        legacy = "memory/domains/dev/domain/same.md"
        for key in (one, legacy, "memory/README.md"):
            assert report_path_exists("demo-four", key), key
        assert not report_path_exists("demo-four", "operator/memory/domains/dev/domain/none.md")
        assert not report_path_exists("demo-four", "memory/domains/dev/domain/none.md")
        assert report_canonical("demo-four", legacy) == one, "the old spelling keys as the new"
        assert report_canonical("demo-four", "memory/shared/domain") == "operator/memory/shared/domain", "a stem, through its parent"
        assert report_canonical("demo-four", "memory/README.md") == "memory/README.md"
        assert report_section_held("demo-four", legacy, "Held") and not report_section_held("demo-four", one, "Gone")
        writer = {"agent": "dev-01", "host": "hostA", "observed": "2026-09-18"}
        previous = {"stamp": "s0", "section_writers": {f"{one}#Held": writer, f"{legacy}#Held": writer, f"{two}#Gone": writer,
                                                       "operator/memory/shared/none.md#Held": writer},
                    "applied_corrections": [{"slice": legacy, "heading": "Held", "applied_key": "k"}],
                    "replaced_sections": [{"home": legacy, "heading": "Held", "key": "r"}]}
        merged = merge_reports(previous, {"stamp": "s", "files": [one, two]}, lambda rel: report_path_exists("demo-four", rel),
                               lambda rel, heading: report_section_held("demo-four", rel, heading),
                               lambda rel: report_canonical("demo-four", rel))
        assert sorted(merged["section_writers"]) == [f"{one}#Held"], merged["section_writers"]
        assert [e["slice"] for e in merged["applied_corrections"]] == [one], merged["applied_corrections"]
        assert [e["home"] for e in merged["replaced_sections"]] == [one], merged["replaced_sections"]
        assert merged["files"] == [one, two]
        # The readers that join a key back onto the roots: the link check, the replaced-heading scan, the anchor tree.
        from assembler import links, anchorkeep, shapes
        got = [p for p in links._candidates(one, [wc, engine]) if os.path.isfile(p)]
        assert got == [os.path.join(first, "same.md")], (got)
        assert [p for p in links._candidates(legacy, [engine]) if os.path.isfile(p)] == [os.path.join(first, "same.md")]
        assert list(shapes._home_sections("operator/memory/shared/same", "demo-four")) == ["Held"], "the home's file is found"
        assert list(shapes._home_sections("operator/memory/shared/none", "demo-four")) == []
        run = type("R", (), {"project": "demo-four"})()
        assert anchorkeep.corpus_of(run, os.path.join(first, "same.md"))[0] == operator, \
            "the corpus's tree is the operator's; its engine paths are judged in the engine by verdict (test_memory_flagrun.TwoTreeReaders)"
        # The correction ledgers read the file the key denotes: the held-text check and the replaced-heading scan.
        from assembler.report import correction_holds
        from corrections import section_key
        from assembler.slices import read_existing_slice
        text = read_existing_slice(os.path.join(first, "same.md"))[1]["Held"]
        entry = {"slice": legacy, "heading": "Held", "applied_key": section_key(text)}
        assert correction_holds("demo-four", entry) and not correction_holds("demo-four", dict(entry, applied_key="other"))
        shapes._earlier = lambda _run: {"applied_corrections": [{"slice": legacy, "heading": "Other", "replaced": "Held",
                                                                  "stamp": "S", "memory": "m"}], "replaced_sections": []}
        stand = type("R", (), {"project": "demo-four", "replacements": [], "reharvested_replaced": [],
                               "args": type("A", (), {"stamp": "S"})()})()
        assert shapes.verify_replacements(stand) == 1, "a replaced heading that stands in the operator's file is found there"
        # The fabric's own project works in the engine, whose stale operator/ copy must not answer before the operator's tree.
        stale = os.path.join(engine, "operator", "memory", "domains", "dev", "domain")
        os.makedirs(stale)
        with open(os.path.join(stale, "same.md"), "w", encoding="utf-8") as fh:
            fh.write("## Other\n\nStale.\n")
        assert report_section_held(layout.FABRIC_PROJECT_ID, one, "Held"), "the operator's file, not the engine's stale copy"
        assert not report_section_held(layout.FABRIC_PROJECT_ID, one, "Other")
        # A working copy that is the operator's tree: the old spelling keys as the new one, no twin ledger entry.
        layout._WORKING_COPIES["opproj"] = operator
        assert report_canonical("opproj", legacy) == one
        # A project's own .agent-fabric/ file is its working copy's alone; an absolute key stays as written.
        own = os.path.join(wc, ".agent-fabric", "x.md")
        os.makedirs(os.path.dirname(own))
        with open(own, "w", encoding="utf-8") as fh:
            fh.write("## H\n")
        assert shapes.report_files("demo-four", ".agent-fabric/x.md") == [own]
        assert report_canonical("demo-four", own) == own
    finally:
        layout._WORKING_COPIES.pop("opproj", None)
        shapes._earlier = saved_earlier
        layout.FABRIC_ROOT = saved_root
        layout._WORKING_COPIES.pop("demo-four", None)
        if saved_op is None:
            os.environ.pop("AGENT_FABRIC_OPERATOR", None)
        else:
            os.environ["AGENT_FABRIC_OPERATOR"] = saved_op


def test_a_rerun_of_the_stamp_replaces_the_oversized_entries_of_the_claims_it_wrote(tmp: str) -> None:
    """A report of a stamp is merged run by run and an oversized entry carries its token count: a rewrite still over budget left
    the old count beside the new, one under budget left the old entry and a split request nobody needed (a project's drain of
    2026-12-04). The entry names its claim at the write (slice, memory, heading, origins); a run that wrote that claim replaces it."""
    big = {"class": "threads", "topic": "big", "title": "Big", "body": "x" * 9000, "evidence": ["ha"]}
    # Its slice name starts with the first one's: an entry is matched by the whole identity, not a prefix.
    other = {"class": "threads", "topic": "big-too", "title": "Other", "body": "y" * 9000, "evidence": ["ha"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [big, other])})
    with_agents(drain, {"ha": "dev-01", "hb": "dev-02"})

    def entries() -> tuple[list[str], list[tuple[str, int]], list[str]]:
        rep = json.loads(read(report_path(out)))
        assert "claims_assembled" not in rep, "a hand-off to the merge is no record"
        return (rep["oversized_claims"], sorted((d["slice"], d["tokens"]) for d in rep["oversized_claim_details"]),
                sorted(c["slice"] for g in rep["oversized_by_origin"].values() for c in g["claims"]))

    def rerun(*extra: str) -> None:
        proc = run_assemble(drain, claims_dir, out, "--budget", "1000", *extra)
        assert proc.returncode == 0, proc.stderr

    rerun()
    claim_lines, details, _ = entries()
    assert details == [("alpha/threads:big", 2250), ("alpha/threads:big-too", 2250)] and len(claim_lines) == 2, entries()
    # Same claim rewritten, still over budget with another count: one entry, the new one, in both lists.
    set_claims(claims_dir, "alpha", [{**big, "body": "x" * 6000}])
    rerun()
    claim_lines, details, _ = entries()
    assert details == [("alpha/threads:big", 1500), ("alpha/threads:big-too", 2250)], details
    assert sum("alpha/threads:big:" in c for c in claim_lines) == 1 and "~1500 tokens" in " ".join(claim_lines), claim_lines
    assert len(claim_lines) == 2, "the slice this run did not touch keeps its entry"
    # Under budget: no entry in either list, none grouped by origin; the untouched slice's entry stays.
    set_claims(claims_dir, "alpha", [{**big, "body": "x" * 100}])
    rerun()
    claim_lines, details, by_origin = entries()
    assert details == [("alpha/threads:big-too", 2250)] and len(claim_lines) == 1 and by_origin == ["alpha/threads:big-too"], entries()
    # Another stamp is another drain: its report replaces the whole.
    assert run_assemble(drain, claims_dir, out, "--budget", "1000", "--stamp", "2026-01-02").returncode == 0
    assert entries() == ([], [], []), entries()

    # Another claim of the same slice (another heading) written by a later bundle does not erase the first one's entry.
    drain, claims_dir, out = build(os.path.join(tmp, "bundles"), {"alpha": claims("alpha", [big])})
    with_agents(drain, {"ha": "dev-01", "hb": "dev-02"})
    rerun()
    set_claims(claims_dir, "alpha", [{**big, "title": "Small", "body": "z" * 6, "evidence": ["hb"]}])
    rerun()
    assert entries()[1] == [("alpha/threads:big", 2250)], entries()

    # The two sides of a keep-both pair (same slice, memory and heading, two agents): the later bundle's small claim leaves the
    # older side's entry, and a later bundle's large one adds its own.
    decisions = os.path.join(tmp, "decisions.json")
    with open(decisions, "w", encoding="utf-8") as fh:
        json.dump({"alpha/threads:big#Big": "keep-both"}, fh)
    drain, claims_dir, out = build(os.path.join(tmp, "keepboth"), {"alpha": claims("alpha", [big])})
    with_agents(drain, {"ha": "dev-01", "hb": "dev-02"})
    rerun()
    set_claims(claims_dir, "alpha", [{**big, "body": "w" * 9000, "evidence": ["hb"]}])
    rerun("--collision-decisions", decisions)
    both = json.loads(read(report_path(out)))
    assert sorted(o for d in both["oversized_claim_details"] for o in d["origins"]) == ["dev-01", "dev-02"], both["oversized_claim_details"]
    assert len(both["oversized_claims"]) == 2, "equal sizes: still one note per claim"
    set_claims(claims_dir, "alpha", [{**big, "body": "z" * 6, "evidence": ["hb"]}])
    rerun("--collision-decisions", decisions)
    assert [o for d in json.loads(read(report_path(out)))["oversized_claim_details"] for o in d["origins"]] == ["dev-01"], entries()
    assert len(entries()[0]) == 1 and "alpha/threads:big" in entries()[0][0], "the older side keeps its note beside its detail"


def test_an_oversized_entry_that_names_no_claim_heading_is_carried_by_the_same_stamp_merge(tmp: str) -> None:
    """An entry an earlier version wrote has no heading: which claim it describes is unknown, so it stays, in both lists."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from assembler.slices import merge_reports
    legacy_line = "alpha/threads:big: one claim is ~2250 tokens, over the 1000 budget; split the memory it came from"
    base = {"stamp": "s", "files": [], "roles": [], "shared_topics": [], "retitles": [], "telemetry_sources": {}, "collision_decisions": []}
    previous = {**base, "oversized_claims": [legacy_line],
                "oversized_claim_details": [{"slice": "alpha/threads:big", "memory": "big", "tokens": 2250}]}
    current = {**base, "oversized_claims": [], "oversized_claim_details": [],
               "claims_assembled": [{"slice": "alpha/threads:big", "memory": "big", "heading": None, "origins": []}]}
    merged = merge_reports(previous, current)
    assert merged["oversized_claims"] == [legacy_line] and len(merged["oversized_claim_details"]) == 1, merged
    # A report from before the details were written (notes only): its notes stand, whatever this run lists.
    notes_only = {**base, "oversized_claims": [legacy_line]}
    beta = "beta/threads:x: one claim is ~1500 tokens, over the 1000 budget; split the memory it came from"
    for claim_lines in ([], [beta]):
        details = [{"slice": "beta/threads:x", "memory": "x", "heading": "X", "origins": [], "tokens": 1500, "budget": 1000}] if claim_lines else []
        merged = merge_reports(notes_only, {**base, "oversized_claims": claim_lines, "oversized_claim_details": details})
        assert merged["oversized_claims"] == [legacy_line, *claim_lines], merged


def test_two_headings_share_a_cue_when_more_than_half_of_the_shorter_ones_tokens_are_common(tmp: str) -> None:
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from assembler.slices import shares_cue
    assert shares_cue("Issue 851 is merged", "Issue 851 is open"), "3 of 4"
    assert not shares_cue("First view", "Second view"), "1 of 2 is half, not more than half"
    assert shares_cue("Issue 851 merged", "Issue 851 open"), "2 of 3"
    assert shares_cue("PR 851 merged and released", "851 merged"), "2 of 2 of the shorter"
    assert not shares_cue("Unrelated weather note", "Release checklist")
    assert shares_cue("Issue Merged", "ISSUE, merged!"), "case and punctuation are no cue"
    assert shares_cue("設定 変更 完了", "設定 変更 未了"), "a heading with no ASCII letter has cue tokens too"
    assert not shares_cue("Gruß", "Grußwort"), "a whole non-ASCII word is one token (split at ß, 'gru' would be shared)"
    assert not shares_cue("", "Anything") and not shares_cue("Anything", "") and not shares_cue("!!!", "???")


def test_two_claims_of_one_drain_under_a_heading_the_corpus_holds_still_stop_it(tmp: str) -> None:
    """The corpus holds "Status" (dev-01); one drain brings two claims of
    the topic, both "Status", with different texts, both dev-01. Looked
    for only where the corpus lacked the heading, the pair was never
    seen: each was superseded by the same-agent rule and the later one
    won silently (a drain's blind review, 2026-09-26). Which of the two
    is newer is not the corpus's to say: the run stops, writing nothing."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Open.", "evidence": ["a1"]},
        {"class": "domain", "topic": "other", "title": "Other", "body": "O.", "evidence": ["a2"]},
    ])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-01", "a3": "dev-01", "a4": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Merged.", "evidence": ["a3"]},
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Reverted.", "evidence": ["a4"]},
    ])
    before = tree(out)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "SUPERSEDING?" in proc.stderr, proc.stderr
    assert "alpha/domain:tracker#Status@a4" in proc.stderr and "in this drain" in proc.stderr, proc.stderr
    assert tree(out) == before, "a refused drain must not touch the tree"

    # The first of the pair equal to the corpus is still the pair's first.
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Open.", "evidence": ["a1"]},
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Reverted.", "evidence": ["a4"]},
    ])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "in this drain" in proc.stderr, proc.stderr
    assert tree(out) == before
    # …and in the other order: the claim equal to the corpus coming second
    # passed as a no-op after the first had superseded it, and the old text
    # came back as "Status (2)" (the re-review of #41, 2026-09-26).
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Reverted.", "evidence": ["a4"]},
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Open.", "evidence": ["a1"]},
    ])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "SUPERSEDING?" in proc.stderr and "SUPERSEDED, same agent" not in proc.stderr, proc.stderr
    assert tree(out) == before


def test_an_agents_new_text_under_its_own_heading_in_a_flat_file_supersedes(tmp: str) -> None:
    """The class is still one flat file holding one agent's memories. A new
    text under a heading that agent wrote replaces that one section: the
    same-HEADING rule touches no other memory, so it holds in a shared file
    where the retitle inference must not (the re-review of #41, 2026-09-26)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "topic-a", "title": "Fact A", "body": "A.", "evidence": ["a1"]},
    ])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    flat = dom(out, "alpha", "domain.md")
    assert os.path.isfile(flat), "the class is one flat file"
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "topic-a", "title": "Fact A", "body": "A, updated.", "evidence": ["a2"],
         "observed_at": "2026-09-20"},
    ])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0 and "SUPERSEDED, same agent" in proc.stderr, proc.stderr
    assert "A, updated." in read(flat) and read(flat).count("## ") == 1, read(flat)
    # An OLDER text of the same agent (a replayed bundle) is asked about,
    # never applied over the newer section (the review of #41, 2026-09-26).
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "topic-a", "title": "Fact A", "body": "A, stale.", "evidence": ["a2"],
         "observed_at": "2000-01-01"},
    ])
    before = read(flat)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "SUPERSEDING?" in proc.stderr, proc.stderr
    assert read(flat) == before


def test_the_same_agent_rule_never_replaces_newer_text(tmp: str) -> None:
    """The rule replaces an agent's OLDER text with its newer one. A
    supersede retires the heading's kept-both siblings "X (n)" too, and a
    retitle every section of the topic: a claim dated before ANY of those is
    asked about, never applied (the re-review of #41, 2026-09-26). And a
    claim repeating the first claim of a contested heading adds nothing to
    decide."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Open.", "evidence": ["a1"],
         "observed_at": "2026-01-01"},
        {"class": "domain", "topic": "other", "title": "Other", "body": "O.", "evidence": ["a9"]},
    ])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-01", "a3": "dev-01", "a4": "dev-01", "a5": "dev-01", "a9": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    # The owner keeps a newer text beside it as "Status (2)".
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Merged.", "evidence": ["a2"],
         "observed_at": "2026-09-20"},
    ])
    assert run_assemble(drain, claims_dir, out, *keep_both(tmp, "alpha/domain:tracker#Status")).returncode == 0
    tracker = dom(out, "alpha", "domain", "tracker.md")
    if not os.path.exists(tracker):
        tracker = dom(out, "alpha", "domain.md")
    assert "## Status (2)" in read(tracker), read(tracker)
    before = read(tracker)
    # Older than the kept sibling: asked, not applied.
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Reverted.", "evidence": ["a3"],
         "observed_at": "2026-05-01"},
    ])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "SUPERSEDING?" in proc.stderr, proc.stderr
    assert read(tracker) == before
    # An older RETITLE: asked, not applied.
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Status, retitled", "body": "Old.", "evidence": ["a4"],
         "observed_at": "2000-01-01"},
    ])
    proc = run_assemble(drain, claims_dir, out)
    assert "SUPERSEDED, same agent" not in proc.stderr, proc.stderr
    assert proc.returncode == 1 and read(tracker) == before, proc.stderr
    # A contested heading whose third claim repeats the first: only the
    # differing text is a question.
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Merged again.", "evidence": ["a4"]},
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Reverted.", "evidence": ["a5"]},
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Merged again.", "evidence": ["a3"]},
    ])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "tracker#Status@a5" in proc.stderr and "tracker#Status@a3" not in proc.stderr, proc.stderr
    # …and the owner's heading-wide supersede leaves ONE section: the repeat
    # does not slip past the decision as "Status (2)".
    proc = run_assemble(drain, claims_dir, out, "--collision-decisions",
                        decisions_file(tmp, {"alpha/domain:tracker#Status": "supersede"}))
    assert proc.returncode == 0, proc.stderr
    heads = [line for line in read(tracker).splitlines() if line.startswith("## Status")]
    assert heads == ["## Status"], read(tracker)
    # The repeat's evidence and agent stay in the provenance: a second agent
    # asserting the same text keeps the topic two agents' (re-review of #41).
    with_agents(drain, {"a1": "dev-01", "a2": "dev-01", "a3": "dev-01", "a4": "dev-01", "a5": "dev-01",
                        "a9": "dev-01", "b7": "dev-02"})
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Held.", "evidence": ["a1"]},
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Closed.", "evidence": ["a2"]},
        {"class": "domain", "topic": "tracker", "title": "Status", "body": "Held.", "evidence": ["b7"]},
    ])
    proc = run_assemble(drain, claims_dir, out, "--collision-decisions",
                        decisions_file(tmp, {"alpha/domain:tracker#Status": "supersede"}))
    assert proc.returncode == 0, proc.stderr
    text = read(tracker)
    assert "b7" in text and '"dev-02"' in text, "the repeat's evidence or agent left the provenance:\n" + text


def test_a_correction_of_a_section_in_another_part_takes_its_own_heading(tmp: str) -> None:
    """Topic `grow` split by budget: `grow.md` holds "Big", `grow-2.md`
    "More". A claim "More, corrected" with merge_target "More" is written
    into part one, the target retired from part two — and the section
    was written as "## More", the stale cue the correction replaced (a
    drain's blind review, 2026-09-26). It carries its own heading."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grow", "title": "Big", "body": "y " * 850, "evidence": ["h1"]},
        {"class": "domain", "topic": "other", "title": "Other", "body": "o", "evidence": ["h2"]},
    ])})
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "grow", "title": "More", "body": "m " * 850, "evidence": ["h1"]},
    ])
    assert run_assemble(drain, claims_dir, out, "--budget", "500").returncode == 0
    d = dom(out, "alpha", "domain")
    assert "## More" in read(os.path.join(d, "grow-2.md")) and "## Big" in read(os.path.join(d, "grow.md")), \
        "precondition: Big in part one, More in part two"
    set_claims(claims_dir, "alpha", [
        {"class": "domain", "topic": "grow", "title": "More, corrected", "merge_target": "More",
         "body": "Less than thought.", "evidence": ["h3"]},
    ])
    proc = run_assemble(drain, claims_dir, out, "--budget", "500")
    assert proc.returncode == 0, proc.stderr
    texts = "".join(read(os.path.join(d, n)) for n in sorted(os.listdir(d)) if n.startswith("grow"))
    headings = re.findall(r"(?m)^## .*$", texts)
    assert "## More, corrected\n\nLess than thought." in texts, headings
    assert "## More" not in headings, f"the corrected section kept the stale heading: {headings}"
    assert "m m m" not in texts and texts.count("## Big") == 1, texts


def test_an_unresolved_merge_target_is_reported_on_every_drain(tmp: str) -> None:
    """A correction whose merge_target names no section is written as its
    own topic and reported. The next drain bringing it found its heading
    in its own topic and said nothing, while the section it meant to
    replace still stood (a drain's blind review, 2026-09-26). Every drain
    that brings it reports it, the tree unchanged."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "orphan", "title": "An orphan correction",
         "merge_target": "No such heading", "body": "Text. In full, with its reason.", "evidence": ["h1"]},
        {"class": "domain", "topic": "other", "title": "Other", "body": "o", "evidence": ["h2"]},
    ])})
    for stamp in ("2026-01-01", "2026-01-02"):
        proc = run_assemble(drain, claims_dir, out, "--stamp", stamp)
        assert proc.returncode == 0, proc.stderr
        assert "MERGE TARGET UNRESOLVED" in proc.stderr and "No such heading" in proc.stderr, \
            f"drain of {stamp} said nothing:\n{proc.stderr}"
        unresolved = json.loads(read(report_path(out))).get("merge_target_unresolved") or []
        assert any("No such heading" in u for u in unresolved), (stamp, unresolved)
    names = sorted(os.listdir(dom(out, "alpha", "domain")))
    assert names == ["orphan.md", "other.md"], names
    assert read(dom(out, "alpha", "domain", "orphan.md")).count("## ") == 1


def test_a_merged_drain_report_keeps_every_harvest_and_only_files_that_exist(tmp: str) -> None:
    """Runs of one stamp merge into one report. It kept only the last
    bundle's harvest record, and every file any run wrote — a part a
    later run of the stamp retired stayed listed and counted in
    files_written (a drain's blind review, 2026-09-26). The harvest is
    kept per source; the files are those the tree holds."""
    drain_a, claims_a, out = build(os.path.join(tmp, "a"), {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grow", "title": "Big", "body": "y " * 850, "evidence": ["h1"]},
        {"class": "domain", "topic": "other", "title": "Other", "body": "o", "evidence": ["h2"]},
    ])})
    harvest_report(drain_a, "dev-01", "hostA", 2000)
    assert run_assemble(drain_a, claims_a, out, "--budget", "500").returncode == 0
    drain_b, claims_b, _ = build(os.path.join(tmp, "b"), {"beta": claims("beta", [
        {"class": "domain", "topic": "two", "title": "Beta fact", "body": "b", "evidence": ["h2"]},
    ])})
    harvest_report(drain_b, "dev-02", "hostB", 3000)
    assert run_assemble(drain_b, claims_b, out).returncode == 0
    report = json.loads(read(report_path(out)))
    sources = report.get("harvest_sources") or {}
    assert set(sources) == {"dev-01@hostA", "dev-02@hostB"}, f"a bundle's harvest record was lost: {sources}"
    assert sources["dev-01@hostA"]["next_watermark"] == 2000 and sources["dev-02@hostB"]["next_watermark"] == 3000, sources

    # A part written by one run of the stamp and removed by the next.
    set_claims(claims_a, "alpha", [
        {"class": "domain", "topic": "grow", "title": "More", "body": "m " * 850, "evidence": ["h1"]},
    ])
    assert run_assemble(drain_a, claims_a, out, "--budget", "500").returncode == 0
    grow2 = dom(out, "alpha", "domain", "grow-2.md")
    assert os.path.exists(grow2), "precondition: the topic split into two parts"
    set_claims(claims_a, "alpha", [
        {"class": "domain", "topic": "grow", "title": "More, corrected", "merge_target": "More",
         "body": "Less. In full, with its reason.", "evidence": ["h3"]},
    ])
    assert run_assemble(drain_a, claims_a, out, "--budget", "500").returncode == 0
    assert not os.path.exists(grow2), "precondition: the correction removed part two"
    report = json.loads(read(report_path(out)))
    gone = [f for f in report["files"]
            if not any(os.path.exists(os.path.join(root, f)) for root in (working_copy(out), out))]
    assert not gone, f"the report lists files the tree no longer holds: {gone}"
    assert report["files_written"] == len(report["files"]), report["files_written"]
    assert set(report["harvest_sources"]) == {"dev-01@hostA", "dev-02@hostB"}, report["harvest_sources"]


def test_a_topic_named_like_a_budget_part_is_its_own_memory(tmp: str) -> None:
    """Memories `release` and `release-2` are two topics, and
    `release-2.md` is also the name part two of `release` would get.
    Taken for a part by its name, `release-2`'s section was `release`'s:
    the same-agent retitle of `release` retired it and removed the file
    (a drain's blind review, 2026-09-26). The slice names its topic in
    its frontmatter; an older slice without one is a part unless the
    drain or the crossref names it as a topic."""
    release = {"class": "domain", "topic": "release", "title": "Release process", "body": "Tag, then build.",
               "evidence": ["a1"]}
    second = {"class": "domain", "topic": "release-2", "title": "Second release notes", "body": "Shipped twice.",
              "evidence": ["a2"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [release, second])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-01", "a3": "dev-01", "a4": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    d = dom(out, "alpha", "domain")
    set_claims(claims_dir, "alpha", [dict(release, title="Release process, revised", evidence=["a3"])])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert os.path.exists(os.path.join(d, "release-2.md")), f"another memory was retired as a part: {sorted(os.listdir(d))}"
    assert "## Second release notes" in read(os.path.join(d, "release-2.md"))
    assert "## Release process, revised" in read(os.path.join(d, "release.md"))
    assert 'topic: "release-2"\n' in read(os.path.join(d, "release-2.md")), read(os.path.join(d, "release-2.md"))

    # Slices written before the topic was recorded: the drain naming
    # `release-2` is the evidence, and another agent's claim of `release`
    # under `release-2`'s heading is no rival of it.
    for name in ("release.md", "release-2.md"):
        path = os.path.join(d, name)
        legacy = re.sub(r"(?m)^topic: .*\n", "", read(path))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(legacy)
    set_claims(claims_dir, "alpha", [dict(release, title="Second release notes", body="Different.", evidence=["b1"]),
                                     second])
    with_agents(drain, {"a1": "dev-01", "a2": "dev-01", "a3": "dev-01", "b1": "dev-02"})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, f"another topic's section was read as this topic's rival:\n{proc.stderr}"
    assert "Shipped twice." in read(os.path.join(d, "release-2.md")), sorted(os.listdir(d))
    released = read(os.path.join(d, "release.md"))
    assert "Different." in released and "## Release process, revised" in released, released


def test_a_bundle_that_cannot_be_read_is_refused_in_one_line(tmp: str) -> None:
    """Every way a --bundle can be unreadable or malformed is one
    `assemble: bundle: ...` line and exit 1, as the verified refusals are:
    a missing file, a directory, not a tar, a tar cut short, a manifest or
    harvest report that is not the JSON object it names, a manifest naming
    no agent. Each was a traceback, which a person on a drain cannot read
    (review of the assembler's split, 2026-10-05)."""
    import hashlib
    import io
    import tarfile

    def bundle(name: str, members: list[tuple[str, bytes]] | None = None, raw: bytes | None = None) -> str:
        path = os.path.join(tmp, name)
        if raw is not None:
            with open(path, "wb") as fh:
                fh.write(raw)
            return path
        with tarfile.open(path, "w") as t:
            for n, data in members or []:
                info = tarfile.TarInfo(n)
                info.size = len(data)
                t.addfile(info, io.BytesIO(data))
        return path

    def manifest(**extra) -> bytes:
        return json.dumps({"format": "agent-fabric-drain/1", **extra}).encode()

    bad_report = b"{not json"
    forged = json.dumps({"agent": "dev-01", "host": "hostA", "role": "alpha", "project": None,
                         "store": "victim@hostA#x"}).encode()
    named = {"harvest-report.json": hashlib.sha256(bad_report).hexdigest()}
    good = bundle("whole.tar", [("manifest.json", manifest(files=named)), ("harvest-report.json", bad_report)])
    os.makedirs(os.path.join(tmp, "a-directory"))
    cases = {
        os.path.join(tmp, "absent.tar"): "absent.tar cannot be read",
        os.path.join(tmp, "a-directory"): "a-directory cannot be read",
        bundle("empty.tar", raw=b""): "not a readable tar",
        bundle("text.tar", raw=b"plain text, not a tar\n"): "not a readable tar",
        bundle("cut.tar", raw=open(good, "rb").read()[:700]): "not a readable tar",
        bundle("list.tar", [("manifest.json", b"[1, 2]")]): "manifest.json is not an object",
        bundle("files.tar", [("manifest.json", manifest(files=["x"]))]): "manifest.json's files is not an object",
        good: "harvest-report.json does not parse",
        bundle("report-list.tar", [("manifest.json", manifest(files={"harvest-report.json": hashlib.sha256(b"[1]").hexdigest()})),
                                   ("harvest-report.json", b"[1]")]): "harvest-report.json is not an object",
        bundle("forged-store.tar", [("manifest.json", manifest(agent="dev-01", host="hostA", role="alpha", project=None,
                                                              files={"harvest-report.json": hashlib.sha256(forged).hexdigest()})),
                                    ("harvest-report.json", forged)]): "names the store 'victim@hostA#x'",
        bundle("no-agent.tar", [("manifest.json", manifest(files={"harvest-report.json": hashlib.sha256(b"{}").hexdigest()})),
                                ("harvest-report.json", b"{}")]): "manifest.json names no agent",
    }
    os.makedirs(os.path.join(working_copy(tmp), ".agent-fabric"), exist_ok=True)
    # A good bundle from an unregistered working copy: project null, as the
    # harvest writes it. Read as before, never refused for it.
    files = {"claims/alpha.json": json.dumps(claims("alpha", [
                 {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]}])).encode(),
             "observations.jsonl": (json.dumps(OBSERVATIONS[0]) + "\n").encode(),
             "references.json": json.dumps(REFERENCES).encode(),
             "harvest-report.json": json.dumps({"agent": "dev-01", "host": "hostA", "role": "alpha",
                                                "project": None}).encode()}
    nullp = bundle("null-project.tar", [("manifest.json", manifest(agent="dev-01", host="hostA", role="alpha", project=None,
                                                                    files={n: hashlib.sha256(d).hexdigest() for n, d in files.items()})),
                                        *files.items()])
    proc = subprocess.run([sys.executable, ASSEMBLE, "--bundle", nullp, "--fabric", tmp, "--project", PROJECT,
                           "--working-copy", working_copy(tmp), "--stamp", "2026-01-01"],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0 and "file(s) verified" in proc.stdout, proc.stdout + proc.stderr
    for path, said in cases.items():
        proc = subprocess.run(
            [sys.executable, ASSEMBLE, "--bundle", path, "--fabric", tmp, "--project", PROJECT,
             "--working-copy", working_copy(tmp), "--stamp", "2026-01-01"],
            capture_output=True, text=True, timeout=60)
        lines = proc.stderr.strip().split("\n")
        assert proc.returncode == 1, f"{os.path.basename(path)}: exit {proc.returncode}\n{proc.stderr}"
        assert len(lines) == 1 and lines[0].startswith("assemble: bundle: ") and said in lines[0], \
            f"{os.path.basename(path)}: not one refusal line naming it:\n{proc.stderr}"


def test_a_malformed_hygiene_list_stops_the_drain_in_one_line(tmp: str) -> None:
    """A project's hygiene.json that does not parse, holds a key nothing
    reads, a pattern that does not compile, or a scope that is not
    "others" withholds nothing: skipped, it let every name it lists into
    the corpus without a word. The drain stops, one line naming the file,
    nothing written (the 2026-10-05 drain's review, B6)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    hyg = os.path.join(working_copy(out), ".agent-fabric", "hygiene.json")
    os.makedirs(os.path.dirname(hyg), exist_ok=True)
    for broken, said in (
        ("{not json", "does not parse"),
        (json.dumps({"patterns": [{"pattern": "x", "scop": "others"}]}), "keys this does not read: scop"),
        (json.dumps({"patterns": [{"pattern": "(unclosed"}]}), "does not compile"),
        (json.dumps({"patterns": [{"pattern": "x", "scope": "mine"}]}), "the scopes are"),
        (json.dumps({"patterns": [{"label": "no pattern"}]}), "has no pattern"),
        (json.dumps({"patterns": [{"pattern": "x", "flags": "I"}]}), "the one flag is"),
        (json.dumps(["not", "an", "object"]), "\"patterns\" list"),
    ):
        with open(hyg, "w", encoding="utf-8") as fh:
            fh.write(broken)
        proc = run_assemble(drain, claims_dir, out)
        lines = proc.stderr.strip().split("\n")
        assert proc.returncode == 1 and len(lines) == 1 and lines[0].startswith("assemble: ") \
            and "hygiene.json" in lines[0] and said in lines[0], f"{broken!r}:\n{proc.stderr}"
        assert not os.path.exists(dom(out, "alpha")), "a slice was written past a broken list"


def test_a_name_scoped_others_stays_in_its_own_projects_slices_only(tmp: str) -> None:
    """"scope": "others" marks a name as its project's own (the owner,
    2026-10-05: gzapp's slices may name the city): the project's own slice
    keeps it, a domain slice of the same drain still has it withheld, and
    another project's slices withhold it too (B9)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "where", "title": "Where it runs", "body": "The pilot runs in Springfield.",
         "evidence": ["h1"]},
        {"class": "domain", "topic": "cities", "title": "Cities", "body": "Springfield has a grid plan.",
         "evidence": ["h2"]},
    ])})
    hyg = os.path.join(working_copy(out), ".agent-fabric", "hygiene.json")
    os.makedirs(os.path.dirname(hyg), exist_ok=True)
    with open(hyg, "w", encoding="utf-8") as fh:
        json.dump({"patterns": [{"pattern": "\\bspringfield\\b", "flags": "i", "label": "city name",
                                 "scope": "others"}]}, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "The pilot runs in Springfield." in read(proj(out, "alpha", "solution.md")), "the project's own slice lost its name"
    domain = read(dom(out, "alpha", "domain.md"))
    assert "Springfield" not in domain and "[redacted] has a grid plan." in domain, domain
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    import importlib
    layout = importlib.import_module("layout")
    saved = (layout.FABRIC_ROOT, dict(layout._WORKING_COPIES))
    try:
        layout.FABRIC_ROOT = out
        layout.set_working_copy(PROJECT, working_copy(out))
        labels = lambda **kw: [label for _p, label, _r in layout.load_hygiene_patterns([PROJECT], **kw)]
        assert "city name" in labels(), "with no project named, every pattern applies"
        assert "city name" in labels(for_project="another"), "another project's slices must withhold it"
        assert "city name" not in labels(for_project=PROJECT), "its own project's slices may name it"
    finally:
        layout.FABRIC_ROOT = saved[0]
        layout._WORKING_COPIES.clear()
        layout._WORKING_COPIES.update(saved[1])


def test_a_name_scoped_own_is_withheld_in_its_own_projects_slices_only(tmp: str) -> None:
    """"scope": "own" (the owner, 2026-11-19: gzapp's corpus never names the city): the listing project's slice has the
    name substituted, another project's and agent-fabric's keep it, a fabric domain slice (no project: the strictest
    set) still has it withheld, a no-scope entry is substituted everywhere (the positive control), "own" in
    policies/hygiene.json raises, and an unknown scope still raises. Patterns: springfield (own), shelbyville (none).
    Kills: dropping the "own" branch of layout.load_hygiene_patterns (the other project's labels then include it)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "solution", "topic": "where", "title": "Where it runs", "body": "Runs in Springfield and Shelbyville.",
         "evidence": ["h1"]},
        {"class": "domain", "topic": "cities", "title": "Cities", "body": "Springfield and Shelbyville have grid plans.",
         "evidence": ["h2"]},
    ])})
    hyg = os.path.join(working_copy(out), ".agent-fabric", "hygiene.json")
    os.makedirs(os.path.dirname(hyg), exist_ok=True)
    with open(hyg, "w", encoding="utf-8") as fh:
        json.dump({"patterns": [{"pattern": "\\bspringfield\\b", "flags": "i", "label": "city name", "scope": "own"},
                                {"pattern": "\\bshelbyville\\b", "flags": "i", "label": "control name"}]}, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "Runs in [redacted] and [redacted]." in read(proj(out, "alpha", "solution.md")), read(proj(out, "alpha", "solution.md"))
    assert "[redacted] and [redacted] have grid plans." in read(dom(out, "alpha", "domain.md"))
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    import importlib
    import roots
    layout = importlib.import_module("layout")
    saved = (layout.FABRIC_ROOT, dict(layout._WORKING_COPIES), os.environ.get(roots.ENV_OPERATOR))
    try:
        layout.FABRIC_ROOT = out
        # The fabric's own list is the operator's: named, since unexported it is the login's clone (step D).
        os.environ[roots.ENV_OPERATOR] = os.path.join(out, "operator")
        layout.set_working_copy(PROJECT, working_copy(out))
        labels = lambda **kw: [label for _p, label, _r in layout.load_hygiene_patterns([PROJECT], **kw)]
        assert "city name" in labels(), "with no project named, every entry applies"
        assert "city name" in labels(for_project=PROJECT), "its own project's slices must withhold it"
        assert "city name" not in labels(for_project="another"), "another project's slices may name it"
        assert "city name" not in labels(for_project="agent-fabric"), "the fabric's project slices may name it"
        assert "control name" in labels(for_project="another"), "the control: a no-scope entry holds everywhere"
        for doc, said in (({"patterns": [{"pattern": "x", "scope": "own"}]}, "not the fabric's"),
                          ({"patterns": [{"pattern": "x", "scope": "mine"}]}, "the scopes are")):
            policy = roots.policy("hygiene.json", environ={}, root=os.path.join(out, "operator"))   # the operator named above
            os.makedirs(os.path.dirname(policy), exist_ok=True)
            with open(policy, "w", encoding="utf-8") as fh:
                json.dump(doc, fh)
            try:
                layout.load_hygiene_patterns([])
            except layout.HygieneError as exc:
                assert said in str(exc), exc
            else:
                raise AssertionError(f"{doc} in policies/hygiene.json was accepted")
        # A list's `literals` are what the engine's hashes are built from: only the fabric's own list may carry them,
        # and only as non-empty strings; the engine's generic patterns ship with this code, so an absent file is no
        # clean scan. Each case starts from a valid fabric list, so only the refusal under test can fire.
        def refused(fabric_doc: dict, said: str, project_doc: dict | None = None, generic: str | None = None) -> None:
            with open(policy, "w", encoding="utf-8") as fh:
                json.dump(fabric_doc, fh)
            with open(hyg, "w", encoding="utf-8") as fh:
                json.dump(project_doc or {"patterns": []}, fh)
            real_generic = layout.HYGIENE_GENERIC
            layout.HYGIENE_GENERIC = generic or real_generic
            try:
                layout.load_hygiene_patterns([PROJECT])
            except layout.HygieneError as exc:
                assert said in str(exc), exc
            else:
                raise AssertionError(f"accepted: {said}")
            finally:
                layout.HYGIENE_GENERIC = real_generic
        clean = {"patterns": [{"pattern": "x", "literals": ["x"]}]}
        with open(policy, "w", encoding="utf-8") as fh:
            json.dump(clean, fh)
        assert "x" in [p.pattern for p, _l, _r in layout.load_hygiene_patterns([PROJECT])], \
            "the control: the fabric's own list may carry literals"
        refused({"patterns": []}, "literals belong in the fabric's own list",
                project_doc={"patterns": [{"pattern": "x", "literals": ["x"]}]})
        for bad in ([], ["x", " "], "x", [1]):
            refused({"patterns": [{"pattern": "x", "literals": bad}]}, "literals is not a list of non-empty strings")
        refused(clean, "missing; the engine's generic hygiene patterns ship beside layout.py",
                generic=os.path.join(tmp, "no-such-hygiene-generic.json"))
    finally:
        layout.FABRIC_ROOT = saved[0]
        layout._WORKING_COPIES.clear()
        layout._WORKING_COPIES.update(saved[1])
        if saved[2] is None:
            os.environ.pop(roots.ENV_OPERATOR, None)
        else:
            os.environ[roots.ENV_OPERATOR] = saved[2]


def test_the_memories_skipped_for_no_roles_class_are_named_in_the_committed_report(tmp: str) -> None:
    """The harvest names the memories it left out for want of a roles_class;
    the drain directory that held that list is temporary, so the committed
    report carries it, per source, under the same hygiene as any committed
    text (the 2026-10-05 drain's review, B7)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"agent": "dev-01", "host": "hostA", "next_watermark": 5, "counts": {"in_scope": 3},
                   "skipped_no_roles_class": ["private-notes", "springfield-trip"]}, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(read(report_path(out)))
    assert report["harvest"]["skipped_no_roles_class"] == ["[redacted]-trip", "private-notes"], report["harvest"]
    assert report["harvest_sources"]["dev-01@hostA"]["skipped_no_roles_class"] == ["[redacted]-trip", "private-notes"]
    assert "springfield" not in read(report_path(out)).lower()


def test_a_held_slice_takes_its_retitles_out_of_the_report(tmp: str) -> None:
    """--hold drops what an earlier run of the stamp said of the slice, its retitles with its collision decisions."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "tracker", "title": "Issue 851 is open", "body": "Waiting.", "evidence": ["a1"],
         "observed_at": "2026-09-20"},
        {"class": "domain", "topic": "kept", "title": "Kept", "body": "Stays.", "evidence": ["a2"]}])})
    with_agents(drain, {"a1": "dev-01", "a2": "dev-01", "a3": "dev-01"})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    set_claims(claims_dir, "alpha", [{"class": "domain", "topic": "tracker", "title": "Issue 851 is merged", "body": "Merged.",
                                      "evidence": ["a3"], "observed_at": "2026-09-24"}])
    assert run_assemble(drain, claims_dir, out).returncode == 0
    assert len(json.loads(read(report_path(out)))["retitles"]) == 1, "the control: the retitle is reported before the hold"
    hold = os.path.join(tmp, "hold.json")
    with open(hold, "w", encoding="utf-8") as fh:
        json.dump(["alpha/domain:tracker"], fh)
    proc = run_assemble(drain, claims_dir, out, "--hold", hold)
    assert proc.returncode == 0, proc.stderr
    assert json.loads(read(report_path(out)))["retitles"] == []


def test_a_held_back_slice_is_neither_written_nor_reported_as_the_drains(tmp: str) -> None:
    """--hold: the coordinator holds a slice back from a drain. A hand
    revert after a first run left the report naming it in files,
    files_written, collision_decisions and clipped_descriptions; the
    re-run of the stamp with --hold writes nothing of it and drops what
    the first run said of it, and lists it as held_back (B2). A key that
    names no slice of the drain is refused, not held by nobody."""
    long_title = "Held " + "and long " * 40
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "kept", "title": "Kept", "body": "Stays.", "evidence": ["h1"]},
        {"class": "domain", "topic": "held", "title": long_title, "body": "First, in Springfield.", "evidence": ["h1"]},
        {"class": "domain", "topic": "held", "title": long_title, "body": "Second.", "evidence": ["h2"]},
        {"class": "domain", "topic": "sh", "title": "Shared", "body": "Both know it.", "evidence": ["h1"],
         "shared_with": ["beta"]},
    ])})
    heading = long_title.strip()
    proc = run_assemble(drain, claims_dir, out, *keep_both(tmp, f"alpha/domain:held#{heading}"))
    assert proc.returncode == 0, proc.stderr
    held_file = dom(out, "alpha", "domain", "held.md")
    first = json.loads(read(report_path(out)))
    held_rel = [f for f in first["files"] if f.endswith("domain/held.md")]
    assert held_rel and any(c.startswith(held_rel[0]) for c in first["clipped_descriptions"]), first
    assert any(d["key"].startswith("alpha/domain:held#") for d in first["collision_decisions"]), first
    os.remove(held_file)   # the hand revert of slices that were new
    os.remove(shared_path(out, "domain-sh.md"))
    hold = os.path.join(tmp, "hold.json")
    with open(hold, "w", encoding="utf-8") as fh:
        json.dump(["alpha/domain:held", "shared/domain:sh"], fh)
    proc = run_assemble(drain, claims_dir, out, "--hold", hold, *keep_both(tmp, f"alpha/domain:held#{heading}"))
    assert proc.returncode == 0, proc.stderr
    assert not os.path.exists(held_file), "a held slice was written"
    report = json.loads(read(report_path(out)))
    assert report["held_back"] == ["alpha/domain:held", "shared/domain:sh"], report["held_back"]
    said = json.dumps({k: report[k] for k in ("files", "clipped_descriptions", "collision_decisions", "redactions",
                                               "shared_topics")})
    assert "held.md" not in said and "domain:held" not in said and "domain:sh" not in said, said
    assert report["shared_slices"] == 0, report
    assert report["files_written"] == len(report["files"]) and any(f.endswith("domain/kept.md") for f in report["files"]), report
    # The same stamp again without --hold writes the slices: no longer held.
    proc = run_assemble(drain, claims_dir, out, *keep_both(tmp, f"alpha/domain:held#{heading}"))
    assert proc.returncode == 0, proc.stderr
    third = json.loads(read(report_path(out)))
    assert third["held_back"] == [] and os.path.exists(held_file), third["held_back"]
    with open(hold, "w", encoding="utf-8") as fh:
        json.dump(["alpha/domain:nothing-by-that-name"], fh)
    proc = run_assemble(drain, claims_dir, out, "--hold", hold)
    lines = proc.stderr.strip().split("\n")
    assert proc.returncode == 1 and len(lines) == 1 and "names no slice of this drain: alpha/domain:nothing-by-that-name" in lines[0], proc.stderr


def test_a_held_slice_is_drained_again_once_released(tmp: str) -> None:
    """A hold waits on a ruling; it is not a drop. The store's mark stays
    below the oldest memory a held claim stands on, as for an unrendered
    memory, so the next harvest reads it again and the drain after the
    ruling writes it (#100's review, P2). A held claim whose memory has no
    time recorded moves no mark at all."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "kept", "title": "Kept", "body": "Stays.", "evidence": ["k1"]},
        {"class": "domain", "topic": "held", "title": "Held", "body": "Waits.", "evidence": ["w1", "w2"]},
        {"class": "domain", "topic": "both", "title": "Both", "body": "Shared, waits.", "evidence": ["s1"],
         "shared_with": ["beta"]},
    ])})
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        for cid, epoch in (("k1", 1), ("w1", 4), ("w2", 3), ("s1", 2)):
            fh.write(json.dumps({"content_hash": cid, "agent": "dev-01", "host": "hostA",
                                 "created_at_epoch": epoch}) + "\n")
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"agent": "dev-01", "host": "hostA", "since_watermark": 0, "next_watermark": 9000,
                   "counts": {"in_scope": 3}}, fh)
    hold = os.path.join(tmp, "hold.json")
    with open(hold, "w", encoding="utf-8") as fh:
        json.dump(["alpha/domain:held"], fh)
    proc = run_assemble(drain, claims_dir, out, "--hold", hold)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(read(report_path(out)))
    assert report["watermarks"] == {"dev-01@hostA": 2999}, report["watermarks"]
    # A held shared slice holds the mark the same way: below its memory.
    with open(hold, "w", encoding="utf-8") as fh:
        json.dump(["alpha/domain:held", "shared/domain:both"], fh)
    proc = run_assemble(drain, claims_dir, out, "--hold", hold)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(read(report_path(out)))
    assert report["watermarks"] == {"dev-01@hostA": 1999}, report["watermarks"]
    with open(hold, "w", encoding="utf-8") as fh:
        json.dump(["alpha/domain:held"], fh)
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    import importlib
    harvest = importlib.import_module("harvest_memory")
    mark = harvest.previous_watermark(working_copy(out), "hostA", "dev-01")[0]
    assert mark < 3000, f"the next harvest would skip the held memory: mark {mark}"
    # The ruling came: the next drain, another stamp, holds nothing.
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"agent": "dev-01", "host": "hostA", "since_watermark": mark, "next_watermark": 9000,
                   "counts": {"in_scope": 2}}, fh)
    proc = run_assemble(drain, claims_dir, out, "--stamp", "2026-01-02")
    assert proc.returncode == 0, proc.stderr
    report = json.loads(read(report_path(out)))
    assert os.path.exists(dom(out, "alpha", "domain", "held.md")), "the released slice was not written"
    assert report["held_back"] == [] and report["watermarks"] == {"dev-01@hostA": 9000}, report
    # No time for a held claim's memory: the mark is not moved.
    with open(os.path.join(drain, "observations.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"content_hash": "k1", "agent": "dev-01", "host": "hostA", "created_at_epoch": 1}) + "\n")
    with open(os.path.join(drain, "harvest-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"agent": "dev-01", "host": "hostA", "since_watermark": 9000, "next_watermark": 12000,
                   "counts": {"in_scope": 2}}, fh)
    proc = run_assemble(drain, claims_dir, out, "--hold", hold, "--stamp", "2026-01-03")
    assert proc.returncode == 0, proc.stderr
    report = json.loads(read(report_path(out)))
    assert report["watermarks"] == {"dev-01@hostA": 9000}, report["watermarks"]


def read_slice_meta(path: str):
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    import importlib
    return importlib.import_module("assembler.slices").read_existing_slice(path)


def test_a_flat_file_moved_in_is_deduplicated_by_text_and_restamped(tmp: str) -> None:
    """A flat class file moved into its directory under one topic's name
    can still hold another topic's section, written there by an earlier
    collision as "Two (2)": the drain writing that topic's own file left
    the copy beside it. The moved file is deduplicated against the drain's
    topics by text, not heading, and it carries this drain's stamp and the
    topic it is now named for (the 2026-10-05 drain's review, B4)."""
    one = {"class": "workflow", "topic": "alpha-one", "title": "One", "body": "First way.", "evidence": ["h1"]}
    two = {"class": "workflow", "topic": "alpha-two", "title": "Two", "body": "Second way.", "evidence": ["h2"]}
    three = {"class": "workflow", "topic": "three", "title": "Three", "body": "Third way.", "evidence": ["h3"]}
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [one])})
    assert run_assemble(drain, claims_dir, out).returncode == 0
    flat = proj(out, "alpha", "workflow.md")
    text = read(flat).replace("distilled_at: 2026-01-01", "distilled_at: 2025-12-01")
    with open(flat, "w", encoding="utf-8") as fh:
        fh.write(text.rstrip() + "\n\n## Two (2)\n\nSecond way.\n")
    # One's topic brings no claim this time: only the move touches its file.
    set_claims(claims_dir, "alpha", [two, three])
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    wf = proj(out, "alpha", "workflow")
    assert sorted(os.listdir(wf)) == ["alpha-one.md", "alpha-two.md", "three.md"], sorted(os.listdir(wf))
    moved = read(os.path.join(wf, "alpha-one.md"))
    assert "Second way." not in moved and "## One" in moved, moved
    assert "Second way." in read(os.path.join(wf, "alpha-two.md"))
    assert any(f.endswith("workflow/alpha-one.md") for f in json.loads(read(report_path(out)))["files"]), \
        "a moved and restamped file is this drain's too"
    meta, _sections = read_slice_meta(os.path.join(wf, "alpha-one.md"))
    assert meta.get("distilled_at") == "2026-01-01" and meta.get("topic") == "alpha-one", meta
    migrated = json.loads(read(report_path(out)))["migrated"]
    assert any("'Two (2)' dropped from workflow/alpha-one.md" in m for m in migrated), migrated

    # Moved and restamped with nothing to drop: still this drain's file.
    plain = os.path.join(tmp, "plain")
    drain2, claims2, out2 = build(plain, {"alpha": claims("alpha", [one])})
    assert run_assemble(drain2, claims2, out2).returncode == 0
    set_claims(claims2, "alpha", [two, three])
    proc = run_assemble(drain2, claims2, out2)
    assert proc.returncode == 0, proc.stderr
    files = json.loads(read(report_path(out2)))["files"]
    assert any(f.endswith("workflow/alpha-one.md") for f in files), files


def test_every_role_the_project_binds_with_domain_slices_gets_an_index(tmp: str) -> None:
    """A role the project's taxonomy binds, whose domain holds slices, must
    be indexed by the project (lint holds every visible project to it), even
    when the drain brought that role nothing: InterWeave's lint was red for
    two such roles (the 2026-10-05 drain's review, B5)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    os.makedirs(os.path.join(working_copy(out), ".agent-fabric"), exist_ok=True)
    with open(os.path.join(working_copy(out), ".agent-fabric", "taxonomy.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "project": PROJECT, "roles": [{"id": "alpha"}, {"id": "beta"}, {"id": "gamma"}]}, fh)
    os.makedirs(dom(out, "beta"), exist_ok=True)
    with open(dom(out, "beta", "domain.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: beta\nclass: domain\ndescription: What beta knows of the field\ntier: 2\n---\n\n## X\n\nY.\n")
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    index = read(proj(out, "beta", "INDEX.md"))
    assert "memory/domains/beta/domain.md" in index and "What beta knows of the field" in index, index
    assert not os.path.exists(proj(out, "gamma")), "a bound role with no domain slice needs no index"
    with open(os.path.join(working_copy(out), ".agent-fabric", "taxonomy.json"), "w", encoding="utf-8") as fh:
        fh.write("{broken")
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "taxonomy cannot be read" in proc.stderr, proc.stderr
    # Refused before anything is written: a fresh fabric with a shared claim
    # and a broken taxonomy gets no file at all.
    fresh = os.path.join(tmp, "fresh")
    drain2, claims2, out2 = build(fresh, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "sh", "title": "S", "body": "b", "evidence": ["h1"], "shared_with": ["beta"]},
    ])})
    os.makedirs(os.path.join(working_copy(out2), ".agent-fabric"), exist_ok=True)
    with open(os.path.join(working_copy(out2), ".agent-fabric", "taxonomy.json"), "w", encoding="utf-8") as fh:
        fh.write("{broken")
    proc = run_assemble(drain2, claims2, out2)
    assert proc.returncode == 1 and not os.path.exists(os.path.join(out2, "memory")), \
        f"a slice was written before the taxonomy refused: {proc.stderr}"


def test_a_run_re_indexes_every_role_directory_the_project_holds(tmp: str) -> None:
    """Project A's run writes a domain slice of `beta`, a role that only has
    a directory in project B; B's run of another role must list the slice in
    B's index for `beta` (two drains in a row needed that index by hand)."""
    drain, claims_a, out = build(tmp, {"beta": claims("beta", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    other = "other"
    wc_b = os.path.join(out, "wc-" + other)
    os.makedirs(os.path.join(wc_b, ".agent-fabric", "memory", "beta"))
    os.makedirs(os.path.join(wc_b, ".agent-fabric", "memory", "shared"))
    os.makedirs(os.path.join(wc_b, ".agent-fabric", "memory", "Not A Role"))
    with open(os.path.join(wc_b, ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
        json.dump(HYGIENE, fh)
    b_beta = os.path.join(wc_b, ".agent-fabric", "memory", "beta", "INDEX.md")
    assert run_assemble(drain, claims_a, out).returncode == 0
    assert not os.path.exists(b_beta), "project B is untouched by project A's run"

    claims_b = os.path.join(tmp, "claims-b")
    os.makedirs(claims_b)
    with open(os.path.join(claims_b, "alpha.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("alpha", [{"class": "workflow", "topic": "w", "title": "W", "body": "b",
                                    "evidence": ["h1"]}]), fh)
    proc = subprocess.run(
        [sys.executable, ASSEMBLE, "--claims", claims_b, "--drain", drain, "--fabric", out,
         "--project", other, "--working-copy", wc_b, "--stamp", "2026-01-01"],
        capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert os.path.exists(b_beta), "beta has a directory in project B and its index was not rebuilt"
    index = read(b_beta)
    assert "memory/domains/beta/domain.md" in index, index
    memory_b = os.path.join(wc_b, ".agent-fabric", "memory")
    assert not os.path.exists(os.path.join(memory_b, "shared", "INDEX.md")), "shared/ is no role"
    assert os.listdir(os.path.join(memory_b, "Not A Role")) == [], "a name that is no role id is left alone"
    report = json.loads(read(os.path.join(memory_b, "last-drain-report.json")))
    assert report["roles"] == ["alpha"], f"a role this drain brought nothing is no role of the drain: {report['roles']}"

    # A held role's unreadable crossref.json stops the drain before any write, naming the file.
    gamma = os.path.join(memory_b, "gamma")
    os.makedirs(gamma)
    with open(os.path.join(gamma, "crossref.json"), "w", encoding="utf-8") as fh:
        fh.write("{broken")
    os.remove(os.path.join(memory_b, "last-drain-report.json"))
    claims_c = os.path.join(tmp, "claims-c")
    os.makedirs(claims_c)
    with open(os.path.join(claims_c, "delta.json"), "w", encoding="utf-8") as fh:
        json.dump(claims("delta", [{"class": "workflow", "topic": "w", "title": "W", "body": "b",
                                    "evidence": ["h1"]}]), fh)
    proc = subprocess.run(
        [sys.executable, ASSEMBLE, "--claims", claims_c, "--drain", drain, "--fabric", out,
         "--project", other, "--working-copy", wc_b, "--stamp", "2026-01-02"],
        capture_output=True, text=True)
    assert proc.returncode == 1 and "gamma/crossref.json" in proc.stderr and "Traceback" not in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(memory_b, "last-drain-report.json")) \
        and not os.path.exists(os.path.join(memory_b, "delta")), "something was written before the refusal"


def test_a_role_id_that_is_no_slug_is_refused_before_anything_is_written(tmp: str) -> None:
    """A role id becomes a path (the role's domain and project directories),
    from the project's taxonomy as from a claims file: one that is no role
    slug, or a taxonomy entry with none, stops the drain before a file is
    written, so no index lands outside the corpus (#100's review, 2)."""
    for n, (taxonomy_roles, claims_role) in enumerate((
            ([{"id": "../../escaped"}], "alpha"),
            ([{"id": "Alpha"}], "alpha"),
            (["alpha"], "alpha"),
            ([{"keywords": []}], "alpha"),
            ([{"id": "alpha"}], "../escaped"),
            ([{"id": "alpha"}], "alpha+shared"))):
        case = os.path.join(tmp, str(n))
        # "alpha+shared": a valid role whose claim names a co-owner that traverses.
        shared = {"shared_with": ["../../../escaped"]} if claims_role == "alpha+shared" else {}
        drain, claims_dir, out = build(case, {"alpha": claims(claims_role.split("+")[0], [
            {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"], **shared},
        ])})
        os.makedirs(os.path.join(working_copy(out), ".agent-fabric"), exist_ok=True)
        with open(os.path.join(working_copy(out), ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
            json.dump(HYGIENE, fh)
        with open(os.path.join(working_copy(out), ".agent-fabric", "taxonomy.json"), "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "project": PROJECT, "roles": taxonomy_roles}, fh)
        # A domain the traversing id resolves to, holding a slice: what
        # would make it a bound role with an index to write.
        os.makedirs(os.path.join(out, "memory", "domains", "..", "..", "escaped"), exist_ok=True)
        with open(os.path.join(out, "memory", "domains", "..", "..", "escaped", "d.md"), "w", encoding="utf-8") as fh:
            fh.write("x\n")
        before = sorted(os.path.relpath(os.path.join(d, f), case) for d, _s, fs in os.walk(case) for f in fs)
        proc = run_assemble(drain, claims_dir, out)
        after = sorted(os.path.relpath(os.path.join(d, f), case) for d, _s, fs in os.walk(case) for f in fs)
        assert proc.returncode == 1 and ("is not a role id" in proc.stderr or "not a role entry" in proc.stderr), \
            (taxonomy_roles, claims_role, proc.stderr)
        assert after == before, f"{taxonomy_roles} {claims_role}: written before the refusal: {set(after) - set(before)}"


def test_a_correction_retitling_a_carried_files_only_section_renames_its_cue(tmp: str) -> None:
    """A carried file keeps the cue it moved with, since it names several
    topics. When a correction's merge_target retitles its only section, that
    cue named the stale section: the file's description, and the index line,
    take the correction's heading (the 2026-10-05 drain's review, B8)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "workflow", "topic": "fix", "title": "New cue", "body": "Corrected. In full, with its reason.", "merge_target": "Old cue",
         "evidence": ["h1"]},
    ])})
    wf = proj(out, "alpha", "workflow")
    os.makedirs(wf, exist_ok=True)
    head = "---\nrole: alpha\nclass: workflow\ndescription: {cue}\ntier: 1\n---\n\n"
    with open(os.path.join(wf, "workflow-carried-2025-12-01.md"), "w", encoding="utf-8") as fh:
        fh.write(head.format(cue="Old cue") + "## Old cue\n\nStale.\n")
    with open(os.path.join(wf, "other.md"), "w", encoding="utf-8") as fh:
        fh.write(head.format(cue="Other") + "## Other\n\nO.\n")
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    carried = read(os.path.join(wf, "workflow-carried-2025-12-01.md"))
    assert "## New cue" in carried and "Stale." not in carried, carried
    assert "description: New cue" in carried or 'description: "New cue"' in carried, carried
    index = read(proj(out, "alpha", "INDEX.md"))
    assert "workflow-carried-2025-12-01.md) — New cue" in index and "Old cue" not in index, index


def test_a_withheld_name_in_a_topic_reaches_no_note(tmp: str) -> None:
    """Every redaction note names its claim by topic: built from the topic
    before it was substituted, the notes carried the very name they said
    was withheld, into stderr and the committed report (B3's review, F4)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "springfield-grid", "title": "Springfield grid", "body": "Springfield is gridded.",
         "evidence": ["h1"]},
    ])})
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    report = read(report_path(out))
    assert json.loads(report)["redactions"], report
    for said in (report, proc.stderr):
        assert "springfield" not in said.lower(), said


def test_two_stores_of_one_account_keep_two_watermarks(tmp: str) -> None:
    """The projects root's own memory files under the fabric checkout beside
    the checkout's own: one key for both let the later drain's mark skip
    the other store's unread memories (B1's review, F2). A harvest that
    names its store (--store) is kept under agent@host#<store>, and reads
    its own mark back."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    report_file = os.path.join(drain, "harvest-report.json")
    for store, mark in ((None, 200), ("dev-01@hostA#projects-root", 99)):
        with open(report_file, "w", encoding="utf-8") as fh:
            json.dump({"agent": "dev-01", "host": "hostA", "next_watermark": mark, "counts": {},
                       **({"store": store} if store else {})}, fh)
        proc = run_assemble(drain, claims_dir, out)
        assert proc.returncode == 0, proc.stderr
    report = json.loads(read(report_path(out)))
    assert report["watermarks"] == {"dev-01@hostA": 200, "dev-01@hostA#projects-root": 99}, report["watermarks"]
    assert set(report["harvest_sources"]) == {"dev-01@hostA", "dev-01@hostA#projects-root"}, report["harvest_sources"]
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    import importlib
    harvest = importlib.import_module("harvest_memory")
    key = harvest.store_key("dev-01", "hostA", "projects-root")
    assert harvest.previous_watermark(working_copy(out), "hostA", "dev-01", key)[0] == 99
    assert harvest.previous_watermark(working_copy(out), "hostA", "dev-01")[0] == 200


def test_a_harvest_naming_another_accounts_store_is_refused_before_any_write(tmp: str) -> None:
    """A harvest report's store becomes a committed watermark: one naming
    another account's store would move that account's mark and skip its
    unread memories, unsaid (B's re-review, finding 1). Refused before
    anything is written; the account's own second store is accepted."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})
    report_file = os.path.join(drain, "harvest-report.json")
    with open(report_file, "w", encoding="utf-8") as fh:
        json.dump({"agent": "dev-01", "host": "hostA", "next_watermark": 9, "store": "victim@hostA"}, fh)
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1 and "names the store 'victim@hostA'" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(out, "memory")), "written before the refusal"
    with open(report_file, "w", encoding="utf-8") as fh:
        json.dump({"agent": "dev-01", "host": "hostA", "next_watermark": 9, "store": "dev-01@hostA#projects-root"}, fh)
    assert run_assemble(drain, claims_dir, out).returncode == 0


def test_holding_a_shared_slice_keeps_the_notes_of_a_role_slice_under_the_same_key(tmp: str) -> None:
    """A note names the slice its claim lands in: holding shared/domain:sh
    drops the shared slice's notes and keeps those of gamma's own
    domain:sh, which this run wrote (B's re-review, finding 2)."""
    drain, claims_dir, out = build(tmp, {
        "alpha": claims("alpha", [{"class": "domain", "topic": "sh", "title": "Shared", "body": "In Springfield.",
                                   "evidence": ["h1"], "shared_with": ["beta"]}]),
        "gamma": claims("gamma", [{"class": "domain", "topic": "sh", "title": "Own", "body": "Also Springfield.",
                                   "evidence": ["h2"]}]),
    })
    hold = os.path.join(tmp, "hold.json")
    with open(hold, "w", encoding="utf-8") as fh:
        json.dump(["shared/domain:sh"], fh)
    proc = run_assemble(drain, claims_dir, out, "--hold", hold)
    assert proc.returncode == 0, proc.stderr
    redactions = json.loads(read(report_path(out)))["redactions"]
    assert [r for r in redactions if " body:" in r] == ["gamma/domain:sh body: city name -> '[redacted]'"], redactions
    assert os.path.exists(dom(out, "gamma", "domain.md"))


def registry_with(out: str, *ids: str) -> None:
    os.makedirs(os.path.join(out, "projects"), exist_ok=True)
    with open(os.path.join(out, "projects", "registry.json"), "w", encoding="utf-8") as fh:
        json.dump({"projects": {pid: {} for pid in ids}}, fh)


def one_domain_claim(tmp: str) -> tuple[str, str, str]:
    return build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "one", "title": "T", "body": "b", "evidence": ["h1"]},
    ])})


def test_a_registered_project_without_a_working_copy_refuses_the_drain(tmp: str) -> None:
    """The assembler found no .agent-fabric/hygiene.json for a registered project (no checkout beside the
    fabric, none named) and assembled with no list for it, silently: banned names reached project corpora.
    The run stops before it writes, the line naming the project and where it looked."""
    drain, claims_dir, out = one_domain_claim(tmp)
    registry_with(out, PROJECT, "ghost")
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 1, proc.stderr
    lines = proc.stderr.strip().split("\n")
    assert len(lines) == 1 and "ghost" in lines[0] and "looked beside" in lines[0] \
        and "--allow-missing-hygiene" in lines[0] and PROJECT + "," not in lines[0], proc.stderr
    assert not os.path.exists(dom(out, "alpha")), "a slice was written past the refusal"


def slice_text(out: str, role: str) -> str:
    d = dom(out, role)
    return "".join(read(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".md")) if os.path.isdir(d) else ""


def ghost_checkout(out: str, hygiene: dict | None) -> str:
    ghost = os.path.join(out, "wc-ghost")
    os.makedirs(os.path.join(ghost, ".agent-fabric"))
    if hygiene is not None:
        with open(os.path.join(ghost, ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
            json.dump(hygiene, fh)
    return ghost


def test_a_checkout_named_by_working_copy_is_found_and_its_list_is_read(tmp: str) -> None:
    """--working-copy PROJECT=DIR counts as found (the owner's decision on #544's open cases): no refusal, and the
    list in that checkout withholds its name from every slice. Control: the same run without the flag refuses."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grid", "title": "Grid", "body": "Gotham is gridded.", "evidence": ["h1"]},
    ])})
    registry_with(out, PROJECT, "ghost")
    ghost = ghost_checkout(out, {"patterns": [{"pattern": "\\bgotham\\b", "flags": "i", "label": "city name"}]})
    refused = run_assemble(drain, claims_dir, out)
    assert refused.returncode == 1 and "ghost" in refused.stderr, refused.stderr
    proc = run_assemble(drain, claims_dir, out, "--working-copy", "ghost=" + ghost)
    assert proc.returncode == 0, proc.stderr
    assert "NO HYGIENE LIST" not in proc.stderr, proc.stderr
    report = read(report_path(out))
    assert json.loads(report)["redactions"], report
    assert json.loads(report)["assembled_without_hygiene"] == [], report
    assert "gotham" not in report.lower() and "gotham" not in slice_text(out, "alpha").lower()


def test_a_named_checkout_without_a_hygiene_list_is_found_with_no_project_list(tmp: str) -> None:
    """A checkout given as PROJECT=DIR that has no hygiene.json is found, with no project list: the run goes on,
    says nothing of a missing list, and the fabric's own lists still apply (a credential shape is still withheld)."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grid", "title": "Grid", "body": "Gotham is gridded.", "evidence": ["h1"]},
    ])})
    registry_with(out, PROJECT, "ghost")
    ghost = ghost_checkout(out, None)
    proc = run_assemble(drain, claims_dir, out, "--working-copy", "ghost=" + ghost)
    assert proc.returncode == 0, proc.stderr
    assert "NO HYGIENE LIST" not in proc.stderr, proc.stderr
    assert json.loads(read(report_path(out)))["assembled_without_hygiene"] == []
    assert "Gotham" in slice_text(out, "alpha"), "no list names it: it stands"
    leaky, claims_leaky, out2 = build(os.path.join(tmp, "second"), {"alpha": claims("alpha", [
        {"class": "domain", "topic": "key", "title": "Key", "body": "Use the token=abcdefgh12345678 here.", "evidence": ["h1"]},
    ])})
    registry_with(out2, PROJECT, "ghost")
    again = run_assemble(leaky, claims_leaky, out2, "--working-copy", "ghost=" + ghost_checkout(out2, None))
    assert again.returncode == 0, again.stderr
    assert "abcdefgh12345678" not in slice_text(out2, "alpha") and "abcdefgh12345678" not in again.stderr, again.stderr


def test_a_named_checkout_outranks_one_found_beside_the_tree(tmp: str) -> None:
    """The same project has a checkout beside the fabric (found by discovery) and another named by PROJECT=DIR: the named
    one's list is the one read. Control: without the flag the sibling's list applies, so the fixture is live."""
    drain, claims_dir, out = build(tmp, {"alpha": claims("alpha", [
        {"class": "domain", "topic": "grid", "title": "Grid", "body": "Gotham and Metropolis are gridded.", "evidence": ["h1"]},
    ])})
    registry_with(out, PROJECT, "ghost")
    sibling = os.path.join(tmp, "sib-ghost")
    os.makedirs(os.path.join(sibling, ".agent-fabric", "memory"))
    subprocess.run(["git", "init", "-q", sibling], check=True, timeout=60)
    with open(os.path.join(sibling, ".agent-fabric-project"), "w", encoding="utf-8") as fh:
        fh.write("ghost\n")
    with open(os.path.join(sibling, ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
        json.dump({"patterns": [{"pattern": "\\bmetropolis\\b", "flags": "i", "label": "sibling's city"}]}, fh)
    named = ghost_checkout(out, {"patterns": [{"pattern": "\\bgotham\\b", "flags": "i", "label": "named city"}]})
    control = run_assemble(drain, claims_dir, out)
    assert control.returncode == 0, control.stderr
    assert "Metropolis" not in slice_text(out, "alpha") and "Gotham" in slice_text(out, "alpha"), "the sibling's list was not read"
    shutil.rmtree(dom(out, "alpha"))     # the control's slice would make the second run a supersession
    proc = run_assemble(drain, claims_dir, out, "--working-copy", "ghost=" + named)
    assert proc.returncode == 0, proc.stderr
    text = slice_text(out, "alpha")
    assert "Gotham" not in text and "Metropolis" in text, text


def test_allow_missing_hygiene_assembles_and_names_the_projects_without_a_list(tmp: str) -> None:
    drain, claims_dir, out = one_domain_claim(tmp)
    registry_with(out, PROJECT, "ghost", "phantom")
    proc = run_assemble(drain, claims_dir, out, "--allow-missing-hygiene")
    assert proc.returncode == 0, proc.stderr
    assert "NO HYGIENE LIST" in proc.stderr and "  ghost\n" in proc.stderr and "  phantom\n" in proc.stderr, proc.stderr
    assert PROJECT not in proc.stderr.split("NO HYGIENE LIST", 1)[1].split("\n\n")[0].replace("--allow-missing-hygiene", "")
    report = json.loads(read(os.path.join(working_copy(out), ".agent-fabric", "memory", "last-drain-report.json")))
    assert report["assembled_without_hygiene"] == ["ghost", "phantom"], report["assembled_without_hygiene"]


def test_a_project_whose_list_is_found_is_assembled_as_before(tmp: str) -> None:
    """Control: the registry names the project whose working copy the run has and the fabric itself, so no flag is needed, nothing
    is said of a missing list and the report lists none."""
    drain, claims_dir, out = one_domain_claim(tmp)
    registry_with(out, PROJECT, "agent-fabric")   # its working copy is the fabric root: never missing
    proc = run_assemble(drain, claims_dir, out)
    assert proc.returncode == 0, proc.stderr
    assert "NO HYGIENE LIST" not in proc.stderr, proc.stderr
    report = json.loads(read(os.path.join(working_copy(out), ".agent-fabric", "memory", "last-drain-report.json")))
    assert report["assembled_without_hygiene"] == [], report


def main() -> int:
    cases = [
        test_a_checkout_named_by_working_copy_is_found_and_its_list_is_read,
        test_a_named_checkout_without_a_hygiene_list_is_found_with_no_project_list,
        test_a_named_checkout_outranks_one_found_beside_the_tree,
        test_a_registered_project_without_a_working_copy_refuses_the_drain,
        test_allow_missing_hygiene_assembles_and_names_the_projects_without_a_list,
        test_a_project_whose_list_is_found_is_assembled_as_before,
        test_a_topic_named_like_a_budget_part_is_its_own_memory,
        test_a_merged_drain_report_keeps_every_harvest_and_only_files_that_exist,
        test_an_unresolved_merge_target_is_reported_on_every_drain,
        test_a_correction_of_a_section_in_another_part_takes_its_own_heading,
        test_two_claims_of_one_drain_under_a_heading_the_corpus_holds_still_stop_it,
        test_an_agents_new_text_under_its_own_heading_in_a_flat_file_supersedes,
        test_the_same_agent_rule_never_replaces_newer_text,
        test_one_agent_s_memories_in_a_flat_class_file_are_not_one_retitled_memory,
        test_a_claim_body_s_own_headings_never_open_a_section,
        test_the_drain_report_gathers_every_bundle_of_one_drain,
        test_part_one_of_a_split_topic_is_always_the_topic_file,
        test_a_claim_in_the_carried_file_is_not_written_twice,
        test_a_retitled_memory_replaces_its_own_old_section,
        test_a_correction_naming_another_topic_s_section_replaces_it_there,
        test_places_claims_and_writes_provenance,
        test_unresolved_origin_is_stated_not_invented,
        test_index_lists_every_slice,
        test_a_project_index_leaves_out_fabric_coordinators_domain_slices,
        test_agent_fabrics_own_index_keeps_fabric_coordinators_domain_slices,
        test_index_banner_names_which_sections_load_when,
        test_committed_indexes_carry_the_banner_the_assembler_emits,
        test_fabric_links_use_the_sibling_prefix_even_when_the_checkout_is_nested,
        test_a_banned_term_in_title_or_topic_is_redacted_too_and_a_person_becomes_the_role,
        test_an_overlong_description_is_clipped_everywhere_it_appears,
        test_a_flat_class_file_moves_into_the_directory_when_the_class_splits,
        test_a_flat_file_that_moves_into_the_directory_keeps_its_untouched_sections_writers,
        test_a_writer_without_a_host_or_an_observed_date_is_not_recorded_and_a_whole_one_is,
        test_a_section_rewritten_by_a_writer_no_entry_can_name_loses_the_old_writer_and_a_whole_one_replaces_it,
        test_a_moved_slice_keeps_its_applied_correction_and_its_review_clock,
        test_a_name_pattern_that_spares_the_terminal_phrases_still_withholds_the_name,
        test_an_oversized_single_claim_is_written_whole_and_reported,
        test_an_oversized_claim_is_reported_under_its_origin_login,
        test_an_oversized_claim_reports_the_source_file_it_names,
        test_a_source_file_is_screened_before_it_reaches_the_report,
        test_a_held_slice_s_oversized_claim_leaves_the_origin_report,
        test_drain_report_carries_the_watermark_forward,
        test_the_drain_report_lists_the_memory_marks_and_call_counts,
        test_helpful_marks_are_counted_per_section_and_only_those,
        test_the_retrieval_summary_is_per_login_over_hosts_and_says_unknown_when_there_was_no_find,
        test_drain_report_records_unattributable_rows,
        test_drain_report_carries_the_reflection_count,
        test_drain_report_tolerates_a_drain_with_no_harvest_report,
        test_unattributable_rows_warn_loudly_but_do_not_fail_the_drain,
        test_a_fully_attributed_drain_says_nothing_about_bindings,
        test_output_is_byte_stable,
        test_slice_splits_when_it_exceeds_budget,
        test_budget_accounts_for_what_merge_mode_carries,
        test_claim_owned_by_two_roles_is_stored_once,
        test_shared_claims_reach_every_owner_crossref,
        test_crossref_maps_artifacts_to_slices,
    test_an_empty_crossref_is_said_not_just_written,
    test_a_crossref_with_entries_says_nothing,
        test_merge_mode_preserves_earlier_drains,
        test_index_keeps_slices_this_drain_did_not_touch,
        test_a_title_containing_a_newline_is_not_truncated,
        test_a_class_never_gets_both_a_flat_file_and_a_directory,
        test_a_hash_shaped_like_a_number_survives_the_frontmatter,
        test_carried_full_scope_survives_a_domain_only_drain,
        test_merge_target_strengthens_instead_of_appending,
        test_a_collision_stops_the_drain_until_the_owner_decides,
        test_the_owner_supersedes_or_drops_a_colliding_claim,
        test_commit_message_comes_from_the_report_alone,
        test_a_failed_drain_writes_no_commit_message,
        test_collision_is_reported_on_every_run,
        test_collision_survives_a_drain_with_an_empty_delta,
        test_authored_headings_are_not_mistaken_for_collisions,
        test_a_collision_slice_passes_lint,
        test_quoted_titles_survive_repeated_drains,
        test_merge_target_clears_the_collision_it_resolves,
        test_collision_scan_ignores_authored_documents,
        test_carried_sections_keep_their_citation_edges,
        test_carried_evidence_keeps_its_origin,
        test_domain_only_evidence_may_only_support_a_domain_claim,
        test_domain_only_evidence_is_accepted_on_a_domain_claim,
        test_hygiene_violation_is_redacted_in_place,
        test_carried_text_is_redacted_the_same_way_a_claim_is,
        test_the_same_claim_again_is_never_a_collision_whatever_its_date,
        test_a_section_carries_its_anchors_above_its_observed_tail,
        test_the_report_records_who_last_wrote_each_section_and_keeps_it_across_drains,
        test_a_claim_with_a_merge_target_and_no_body_retires_the_section_and_nothing_is_written_for_it,
        test_retiring_the_only_section_removes_the_file_and_its_index_line,
        test_a_retire_finds_its_section_in_another_topic_and_leaves_a_sibling_that_only_looks_like_it,
        test_the_report_lists_review_horizons_from_the_drains_own_read_dates,
        test_a_harvest_whose_read_counts_are_no_counts_does_not_stop_the_drain_and_a_stamp_that_is_no_date_stops_it_first,
        test_the_report_lists_every_applied_correction_once_with_the_keys_the_harvest_reads,
        test_a_correction_stays_listed_only_while_its_slice_holds_the_text_it_applied,
        test_a_carried_heading_with_a_banned_term_is_substituted_in_the_applied_correction_entry,
        test_a_projects_own_name_in_a_corrected_heading_does_not_end_its_entry,
        test_a_correction_of_a_section_in_another_budget_part_is_listed,
        test_a_repointed_link_takes_the_references_line_with_it,
        test_a_section_a_correction_replaced_in_another_part_loses_its_writer,
        test_a_section_written_and_retired_in_one_drain_leaves_no_writer,
        test_a_copy_dropped_from_the_carried_file_loses_its_writer,
        test_a_retired_heading_takes_its_writer_with_it_while_the_file_stays_and_a_fabric_slice_routes_through_the_real_report,
        test_anchors_that_could_not_be_rendered_or_are_banned_are_refused_or_dropped,
        test_a_real_reports_section_writers_route_a_flag_to_the_agent_that_wrote_the_section,
        test_retiring_a_section_nobody_holds_is_said_and_writes_nothing_on_every_drain,
        test_a_retire_reaches_a_section_in_another_part_of_a_split_topic,
        test_a_retitle_replaces_only_the_sections_that_share_its_cue,
        test_two_headings_share_a_cue_when_more_than_half_of_the_shorter_ones_tokens_are_common,
        test_an_empty_body_without_a_merge_target_is_no_retire,
        test_keep_both_is_remembered_on_the_next_drain,
        test_another_topic_in_the_flat_class_file_is_not_this_topic_s_rival,
        test_a_collision_inside_a_two_topic_flat_file_is_still_stopped,
        test_drop_on_a_shared_topic_keeps_it_in_every_owner_s_index,
        test_supersede_retires_the_section_in_the_part_that_holds_it,
        test_a_retired_sibling_already_indexed_this_run_is_re_listed_by_what_remains,
        test_a_retired_sibling_loses_its_collision_record_and_clips_its_cue,
        test_each_colliding_claim_has_its_own_decision_key,
        test_non_english_slice_is_rejected_by_the_assembler,
        test_lint_detects_index_drift,
        test_scratchpad_references_are_normalized,
        test_a_tracked_scratchpad_path_is_left_alone,
        test_same_named_temp_artifacts_stay_distinct,
        test_lint_rejects_a_session_temp_crossref_key,
        test_a_bundle_that_cannot_be_read_is_refused_in_one_line,
        test_a_malformed_hygiene_list_stops_the_drain_in_one_line,
        test_a_name_scoped_others_stays_in_its_own_projects_slices_only,
        test_a_name_scoped_own_is_withheld_in_its_own_projects_slices_only,
        test_the_memories_skipped_for_no_roles_class_are_named_in_the_committed_report,
        test_a_held_slice_takes_its_retitles_out_of_the_report,
        test_a_memory_rewritten_under_a_heading_with_no_shared_cue_replaces_its_single_claim,
        test_one_memory_under_a_new_topic_replaces_its_own_section_in_the_flat_and_the_directory_shape,
        test_a_section_writer_key_is_checked_at_its_own_root_and_goes_with_its_heading,
        test_a_report_still_holding_section_writers_migrates_to_the_writers_files_without_loss,
        test_a_section_writer_key_of_a_moved_slice_is_rekeyed_to_where_the_slice_lives,
        test_the_keys_of_an_operator_tree_outside_the_engine_resolve_as_they_did_inside_it,
        test_a_rerun_of_the_stamp_replaces_the_oversized_entries_of_the_claims_it_wrote,
        test_an_oversized_entry_that_names_no_claim_heading_is_carried_by_the_same_stamp_merge,
        test_a_held_back_slice_is_neither_written_nor_reported_as_the_drains,
        test_a_flat_file_moved_in_is_deduplicated_by_text_and_restamped,
        test_every_role_the_project_binds_with_domain_slices_gets_an_index,
        test_a_run_re_indexes_every_role_directory_the_project_holds,
        test_a_correction_retitling_a_carried_files_only_section_renames_its_cue,
        test_a_withheld_name_in_a_topic_reaches_no_note,
        test_two_stores_of_one_account_keep_two_watermarks,
        test_a_harvest_naming_another_accounts_store_is_refused_before_any_write,
        test_holding_a_shared_slice_keeps_the_notes_of_a_role_slice_under_the_same_key,
        test_a_held_slice_is_drained_again_once_released,
        test_a_role_id_that_is_no_slug_is_refused_before_anything_is_written,
        test_a_flat_file_written_by_this_stamp_keeps_its_own_topic,
        test_a_flat_file_that_gains_a_second_topic_moves_into_its_directory,
        test_a_merge_target_in_a_flat_file_is_followed_when_the_class_moves_in,
        test_a_link_to_a_memory_written_into_another_slice_is_pointed_at_the_slice,
        test_an_older_flat_file_without_a_recorded_topic_moves_in_as_the_carried_file_for_a_new_topic,
        test_a_link_is_pointed_only_at_the_slice_of_its_own_roles_memory,
        test_a_claim_differing_only_in_a_link_target_is_still_a_collision,
        test_a_refused_drain_does_not_point_the_links_on_disk,
        test_a_linking_memory_harvested_again_with_its_correction_is_no_collision,
        test_the_pre_pass_points_a_link_once_as_the_write_does,
    ]
    # THE REGISTRY IS THE TRAP THIS GUARDS. Cases run because they are
    # listed here, not because they are named test_*, so a case that is
    # written and not listed passes silently and forever — it never
    # runs. Two were added that way and only a mutation that should have
    # failed, and did not, revealed it.
    declared = {
        name for name, obj in sorted(globals().items())
        if name.startswith("test_") and callable(obj)
    }
    listed = {case.__name__ for case in cases}
    missing = sorted(declared - listed)
    if missing:
        print(f"  FAIL registry: defined but never run: {missing}")
        return 1

    failures = skipped = 0
    for case in cases:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                case(tmp)
                print(f"  ok   {case.__name__}")
            except OperatorAbsent as exc:   # before AssertionError's clause: a skip is neither a pass nor a failure
                skipped += 1
                print(skip_line(case.__name__, exc))
            except AssertionError as exc:
                failures += 1
                print(f"  FAIL {case.__name__}: {exc}")
    print(f"\n{len(cases) - failures - skipped}/{len(cases)} passed" + (f", {skipped} skipped" if skipped else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
