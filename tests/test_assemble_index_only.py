#!/usr/bin/env python3
"""j441: `assemble.py --index-only`, the INDEX.md lines of a drain half that was held whole, landed without its slices.

A drain runs one assemble per project. A role's domain slices land in the operator tree, but every project whose taxonomy
binds the role lists each of them in its own INDEX.md, so a project's half discarded after the operator's landed leaves the
project's index drifted (lint: "does not list ... the index has drifted"). The fixtures are test_assemble.py's own, imported.

Stdlib only; runnable as `python3 test_assemble_index_only.py`.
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
from instance_fixtures import own_instance_tree  # noqa: E402
own_instance_tree()

P, Q = ta.PROJECT, "other"   # two projects binding one role, R
R = "alpha"
NO_DOMAIN = "gamma"   # bound by both, with no domain slice: no index is due
DOMAIN_ONE = {"class": "domain", "topic": "one", "title": "First field fact", "body": "b", "evidence": ["h1"]}
DOMAIN_TWO = {"class": "domain", "topic": "two", "title": "Second field fact", "body": "A different body.", "evidence": ["h3"]}   # its own memory: it stands beside `one`
PROJECT_CLAIM = {"class": "workflow", "topic": "w", "title": "How it is done here", "body": "b", "evidence": ["h2"]}


def wc(out: str, project: str) -> str:
    return ta.working_copy(out) if project == P else os.path.join(out, "wc-" + project)


def memory(out: str, project: str) -> str:
    return os.path.join(wc(out, project), ".agent-fabric", "memory")


def set_up_projects(out: str) -> None:
    """Both projects bind R; Q is a checkout beside P's, with the hygiene list and taxonomy a real one holds."""
    for project in (P, Q):
        os.makedirs(os.path.join(wc(out, project), ".agent-fabric"), exist_ok=True)
        with open(os.path.join(wc(out, project), ".agent-fabric", "hygiene.json"), "w", encoding="utf-8") as fh:
            json.dump(ta.HYGIENE, fh)
        with open(os.path.join(wc(out, project), ".agent-fabric", "taxonomy.json"), "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "project": project, "roles": [{"id": R}, {"id": NO_DOMAIN}]}, fh)
    ta.lint_inputs(out)
    os.makedirs(os.path.join(out, "identities", "roles"), exist_ok=True)
    with open(os.path.join(out, "identities", "roles", "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "roles": [{"id": R, "title": "Alpha"}]}, fh)
    with open(ta.ident(out, R, "charter.md"), "w", encoding="utf-8") as fh:
        fh.write(f"---\nrole: {R}\nclass: charter\ndescription: d\ntier: 1\ndistilled_at: 2026-01-01\n---\n\n# {R}\n")


def drain_for(tmp: str, out: str, drain: str, project: str, items: list[dict], *extra: str) -> subprocess.CompletedProcess:
    claims_dir = os.path.join(tmp, "claims-" + project)
    os.makedirs(claims_dir, exist_ok=True)
    with open(os.path.join(claims_dir, R + ".json"), "w", encoding="utf-8") as fh:
        json.dump(ta.claims(R, items), fh)
    return subprocess.run([sys.executable, ta.ASSEMBLE, "--claims", claims_dir, "--drain", drain, "--fabric", out, "--project", project,
                           "--working-copy", wc(out, project), "--stamp", "2026-01-01", *extra], capture_output=True, text=True)


def index_only(out: str, project: str, *extra: str, stamp: str = "2026-01-02") -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, ta.ASSEMBLE, "--index-only", "--fabric", out, "--project", project,
                           "--working-copy", wc(out, project), "--stamp", stamp, *extra], capture_output=True, text=True)


def drift(out: str) -> list[str]:
    """What lint says of a drifted index, over both checkouts, with the operator tree being `out` as test_assemble.lint_run lays it."""
    env = {**os.environ, "AGENT_FABRIC_OPERATOR": out}
    proc = subprocess.run([sys.executable, ta.LINT, "--fabric", out, "--working-copy", f"{P}={wc(out, P)}",
                           "--working-copy", f"{Q}={wc(out, Q)}"], capture_output=True, text=True, env=env)
    return [line for line in (proc.stdout + proc.stderr).splitlines() if "the index has drifted" in line]


def tree(root: str) -> dict[str, bytes]:
    found: dict[str, bytes] = {}
    for dirpath, _d, names in os.walk(root):
        for n in names:
            path = os.path.join(dirpath, n)
            with open(path, "rb") as fh:
                found[os.path.relpath(path, root)] = fh.read()
    return found


def baseline(tmp: str) -> tuple[str, str]:
    """Both projects drained once with the domain slice `one`: every index current. Returns the fabric and the drain directory."""
    drain, _claims, out = ta.build(tmp, {})
    ta.with_agents(drain, {"h1": "dev-01", "h2": "dev-01", "h3": "dev-01"})
    set_up_projects(out)
    for project in (P, Q):
        proc = drain_for(tmp, out, drain, project, [DOMAIN_ONE, PROJECT_CLAIM])
        assert proc.returncode == 0, proc.stderr
    assert drift(out) == [], "positive control: the baseline is lint-clean"
    return out, drain


def test_a_held_half_whose_tree_was_discarded_is_brought_current_by_index_only_and_nothing_else_moves(tmp: str) -> None:
    out, drain = baseline(tmp)
    p_base = os.path.join(tmp, "p-base")
    shutil.copytree(wc(out, P), p_base)          # P's checkout as it is before the drain whose half is held
    # One drain: a new domain slice of R (operator tree) and a project claim, for P then Q. P's half is then discarded.
    assert drain_for(tmp, out, drain, P, [DOMAIN_TWO, PROJECT_CLAIM]).returncode == 0
    assert drain_for(tmp, out, drain, Q, [DOMAIN_TWO, PROJECT_CLAIM]).returncode == 0
    shutil.rmtree(wc(out, P))
    shutil.copytree(p_base, wc(out, P))
    findings = drift(out)
    # `one` moved from a flat file into the domain's directory beside `two`: P's base lists neither new path.
    assert len(findings) == 2 and all(f.strip().startswith(f"{P}:") and "does not list" in f for f in findings) \
        and any("domain/two.md" in f for f in findings), findings
    before = tree(wc(out, P))
    operator_before = tree(os.path.join(out, "memory"))
    proc = index_only(out, P)
    assert proc.returncode == 0, proc.stderr
    after = tree(wc(out, P))
    changed = sorted(k for k in after if after[k] != before.get(k)) + sorted(k for k in before if k not in after)
    assert changed == [os.path.join(".agent-fabric", "memory", R, "INDEX.md")], changed
    assert proc.stdout.strip().splitlines() and all(line.endswith("INDEX.md") for line in proc.stdout.strip().splitlines()), proc.stdout
    assert tree(os.path.join(out, "memory")) == operator_before, "the operator tree is not touched"
    assert drift(out) == [], "the drift is cleared"
    index = ta.read(os.path.join(memory(out, P), R, "INDEX.md"))
    assert "domain/one.md" in index and "domain/two.md" in index, ("a slice that stood is kept beside the new one", index)


def test_index_only_on_a_current_project_writes_nothing_and_says_so_even_under_a_later_stamp(tmp: str) -> None:
    out, _drain = baseline(tmp)
    before = tree(out)
    proc = index_only(out, P, stamp="2027-05-05")
    assert proc.returncode == 0, proc.stderr
    assert tree(out) == before, "byte-identical: the stamp alone moves nothing"
    assert "current; nothing written" in proc.stdout and P in proc.stdout, proc.stdout


def test_index_only_creates_the_role_directory_where_one_is_due_and_no_crossref(tmp: str) -> None:
    out, drain = baseline(tmp)
    shutil.rmtree(os.path.join(memory(out, P), R))
    assert not os.path.exists(os.path.join(memory(out, P), R)), "positive control: the directory is gone"
    proc = index_only(out, P)
    assert proc.returncode == 0, proc.stderr
    assert sorted(os.listdir(os.path.join(memory(out, P), R))) == ["INDEX.md"], "the index alone: no crossref, no slice"
    assert not os.path.exists(os.path.join(memory(out, P), NO_DOMAIN)), "a bound role whose domain holds no slice gets no directory"
    assert drift(out) == []


def test_index_only_takes_no_drain_and_refuses_the_flags_of_one(tmp: str) -> None:
    out, _drain = baseline(tmp)
    ok = index_only(out, P)
    assert ok.returncode == 0, ok.stderr
    for flag in (("--claims", tmp), ("--drain", tmp), ("--bundle", "-"), ("--hold", os.path.join(tmp, "h.json")),
                 ("--collision-decisions", os.path.join(tmp, "c.json")), ("--commit-message", os.path.join(tmp, "m")),
                 ("--reads-state", os.path.join(tmp, "r.json")), ("--budget", "5"), ("--budget", "1800"), ("--flags",)):
        proc = index_only(out, P, *flag)
        last = proc.stderr.strip().splitlines()[-1]    # argparse's usage line names every option: only the error line says which was refused
        assert proc.returncode == 2 and last.startswith("assemble.py: error: --index-only reads no drain") \
            and last.endswith("not with " + flag[0]), (flag, proc.stderr)
    broken = os.path.join(wc(out, P), ".agent-fabric", "taxonomy.json")
    with open(broken, "w", encoding="utf-8") as fh:
        fh.write("{broken")
    proc = index_only(out, P)
    assert proc.returncode == 1 and "taxonomy cannot be read" in proc.stderr and "Traceback" not in proc.stderr, proc.stderr


def test_holding_a_slice_with_hold_still_lands_the_projects_index_with_the_new_domain_links(tmp: str) -> None:
    """The safe way to hold (item 3 of the request): --hold names the project's own slice, the run still lands the tree, and the
    project's INDEX lists the operator's new domain slice."""
    out, drain = baseline(tmp)
    hold = os.path.join(tmp, "hold.json")
    held = {**PROJECT_CLAIM, "topic": "held", "title": "Held for a ruling"}
    with open(hold, "w", encoding="utf-8") as fh:
        json.dump([f"{R}/workflow:held"], fh)
    proc = drain_for(tmp, out, drain, P, [DOMAIN_TWO, held], "--hold", hold)
    assert proc.returncode == 0, proc.stderr
    assert drain_for(tmp, out, drain, Q, [DOMAIN_TWO, PROJECT_CLAIM]).returncode == 0
    index = ta.read(os.path.join(memory(out, P), R, "INDEX.md"))
    assert "Second field fact" in index and "domains/alpha/" in index, index
    assert "Held for a ruling" not in index, "the held slice is not listed: it is not on disk"
    assert not any("held" in n for n in tree(memory(out, P))), "positive control: the held slice is not written"
    assert drift(out) == [], drift(out)


def test_a_role_directory_the_taxonomy_does_not_bind_is_re_indexed_as_a_drain_would(tmp: str) -> None:
    out, drain = baseline(tmp)
    with open(os.path.join(wc(out, P), ".agent-fabric", "taxonomy.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "project": P, "roles": [{"id": NO_DOMAIN}]}, fh)
    assert drain_for(tmp, out, drain, Q, [DOMAIN_TWO, PROJECT_CLAIM]).returncode == 0
    assert any(P in f for f in drift(out)), "positive control: the directory P keeps for R has drifted"
    proc = index_only(out, P)
    assert proc.returncode == 0 and proc.stdout.strip().endswith("INDEX.md"), proc.stdout + proc.stderr
    assert drift(out) == [], "never 'current' while lint still reports the project"


def test_a_copy_of_the_re_homed_role_a_drain_would_retire_is_left_alone_and_said(tmp: str) -> None:
    out, _drain = baseline(tmp)
    copy_dir = os.path.join(memory(out, P), "fabric-coordinator")
    os.makedirs(copy_dir)
    stale = os.path.join(copy_dir, "INDEX.md")
    with open(stale, "w", encoding="utf-8") as fh:
        fh.write("stale\n")
    proc = index_only(out, P)
    assert proc.returncode == 0, proc.stderr
    assert ta.read(stale) == "stale\n", "the copy is not re-indexed"
    assert "fabric-coordinator" in proc.stderr and "left as it is" in proc.stderr, proc.stderr
    assert "a drain would keep" in proc.stdout and "nothing written" in proc.stdout, proc.stdout
    with open(os.path.join(wc(out, P), ".agent-fabric", "taxonomy.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "project": P, "roles": [{"id": R}, {"id": "fabric-coordinator"}]}, fh)
    assert index_only(out, P).returncode == 0
    assert ta.read(stale) != "stale\n", "positive control: a project that binds the role has its directory re-indexed"


def main() -> int:
    cases = [test_a_copy_of_the_re_homed_role_a_drain_would_retire_is_left_alone_and_said,
             test_a_role_directory_the_taxonomy_does_not_bind_is_re_indexed_as_a_drain_would,
             test_a_held_half_whose_tree_was_discarded_is_brought_current_by_index_only_and_nothing_else_moves,
             test_index_only_on_a_current_project_writes_nothing_and_says_so_even_under_a_later_stamp,
             test_index_only_creates_the_role_directory_where_one_is_due_and_no_crossref,
             test_index_only_takes_no_drain_and_refuses_the_flags_of_one,
             test_holding_a_slice_with_hold_still_lands_the_projects_index_with_the_new_domain_links]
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
