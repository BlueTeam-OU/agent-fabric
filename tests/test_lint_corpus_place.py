#!/usr/bin/env python3
"""tools/fabric/lint_rules/corpus.py: where each project's memory corpus is declared to be, held to the trees (agent-fabric
ADR-075 §5 rules 1-3 and 5). Each case builds a throwaway agent-fabric root with tests/test_lint.py's make_base, its operator
named in AGENT_FABRIC_OPERATOR, and runs lint on it. **Each names the mutation it kills**:

  clean_operator_form         <- any rule firing on a well-declared operator-held project (a false finding)
  malformed_pointer           <- pointer_findings not wired, or Misdeclared swallowed
  value_neither_form          <- registry_form accepting any value
  foreign_client              <- the client rule dropped, or passing when the operator's own client is unknown
  orphan_corpus               <- the scan limited to registry ids, or skipped for the default form
  stale_slices_named          <- the named working copy's tree not walked
  stale_slices_found_only     <- a sibling the run did not name judged as if named (decision: named only)
  no_pointer                  <- an operator-form project's named tree without a pointer passing
  pointer_against_default     <- a pointer beside a registry default passing
  own_root_pointer            <- lint's own checkout never held to the registry (only --working-copy trees judged)
  own_root_in_transition      <- lint's own checkout judged whole: slices or no pointer red every PR between copy and deletion
  own_client_on_default       <- rule 2's move unwarned, warned as a finding, or warned for the operator's own tree or a
                                 customer's project
  held_taxonomy_unread        <- an operator-held project with no checkout in this run called unbound, its skip unsaid,
                                 or the skip widened to a held project whose checkout the run has (lint.py, j447)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

from instance_fixtures import FIXTURE_CLIENT, own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
from git_env import git_env  # noqa: E402
from test_lint import LINT, OP, PROJECT, REUSE_OK, _write_license_layout, make_base, run_lint, wc_demo, write  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import corpus_place  # noqa: E402
from lint_rules.docs import OPERATOR_PROJECT_ID  # noqa: E402

FABRIC_PROJECT_ID = "agent-fabric"   # layout.FABRIC_PROJECT_ID: lint's own checkout's project

OTHER_CLIENT = "fixture-other-client"


def setup(root: str, memory: str | None, client: str = FIXTURE_CLIENT, own_client: str | None = FIXTURE_CLIENT) -> str:
    """A fabric whose registry holds the demo project (its `memory` as given, absent for None) and, when `own_client`
    is set, the operator's own project of that client."""
    fabric = make_base(root)
    entry = {"client": client, "license": "Apache-2.0", **({"memory": memory} if memory is not None else {})}
    projects = {PROJECT: entry}
    if own_client:
        projects[OPERATOR_PROJECT_ID] = {"client": own_client, "license": "Apache-2.0"}
    _write_license_layout(fabric, {"version": 1, "projects": projects}, REUSE_OK, clients=False)
    write(OP(fabric, "projects", "clients.json"), json.dumps({"version": 1, "clients": {
        FIXTURE_CLIENT: {"settings_repo": "fixture-org/settings"}, OTHER_CLIENT: {"settings_repo": "fixture-org/settings"}}}))
    os.makedirs(os.path.join(wc_demo(fabric), ".agent-fabric"), exist_ok=True)
    return fabric


def pointer(fabric: str, text: str | None = None) -> None:
    write(corpus_place.pointer_file(wc_demo(fabric)), (text or corpus_place.pointer_line(PROJECT)) + "\n")


def held_corpus(fabric: str) -> None:
    os.makedirs(OP(fabric, "projects", PROJECT, "memory"), exist_ok=True)


def lint_lines(fabric: str, *extra: str) -> tuple[int, list[str]]:
    code, out = run_lint(fabric, *extra)
    return code, [ln for ln in out.splitlines() if "ADR-075" in ln or "pointer" in ln]


def case_clean_operator_form() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, corpus_place.operator_value(PROJECT))
        held_corpus(fabric)
        pointer(fabric)
        code, lines = lint_lines(fabric)
        assert not lines, lines
        assert code == 0, run_lint(fabric)[1]


def case_malformed_pointer() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, corpus_place.operator_value(PROJECT))
        held_corpus(fabric)
        pointer(fabric, "somewhere else")
        code, lines = lint_lines(fabric)
        assert code == 1 and any("is the pointer to the operator's corpus" in ln for ln in lines), lines


def case_value_neither_form() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, "memory/elsewhere")
        code, lines = lint_lines(fabric)
        assert code == 1 and any("registry `memory` is 'memory/elsewhere'" in ln for ln in lines), lines


def case_foreign_client() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, corpus_place.operator_value(PROJECT), client=OTHER_CLIENT)
        held_corpus(fabric)
        pointer(fabric)
        code, lines = lint_lines(fabric)
        assert code == 1 and any("is not the operator's own" in ln for ln in lines), lines
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, corpus_place.operator_value(PROJECT), own_client=None)
        held_corpus(fabric)
        pointer(fabric)
        code, lines = lint_lines(fabric)
        assert code == 1 and any("is not the operator's own (None" in ln for ln in lines), lines


def case_orphan_corpus() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, None)
        held_corpus(fabric)
        code, lines = lint_lines(fabric)
        assert code == 1 and any(f"projects/{PROJECT}/memory: a corpus in the operator" in ln for ln in lines), lines
        os.makedirs(OP(fabric, "projects", "renamed-away", "memory"))
        shutil.rmtree(OP(fabric, "projects", PROJECT, "memory"))
        code, lines = lint_lines(fabric)
        assert code == 1 and any("projects/renamed-away/memory" in ln for ln in lines), lines


def case_stale_slices_named() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, corpus_place.operator_value(PROJECT))
        held_corpus(fabric)
        write(os.path.join(wc_demo(fabric), ".agent-fabric", "memory", "web-dev", "INDEX.md"), "# Index\n")
        code, lines = lint_lines(fabric)
        assert code == 1 and any("still holds 1 file(s)" in ln for ln in lines), lines


def case_stale_slices_found_only() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, corpus_place.operator_value(PROJECT))
        held_corpus(fabric)
        # A sibling the run finds beside the fabric (a git checkout its marker names), never named to it.
        wc = wc_demo(fabric)
        pointer(fabric)
        os.remove(corpus_place.pointer_file(wc))
        write(os.path.join(wc, ".agent-fabric", "memory", "web-dev", "INDEX.md"), "# Index\n")
        write(os.path.join(wc, ".agent-fabric-project"), PROJECT)
        subprocess.run(["git", "-C", wc, "init", "-q"], check=True, env=git_env())
        proc = subprocess.run([sys.executable, LINT, "--fabric", fabric], capture_output=True, text=True,
                              env={**os.environ, "AGENT_FABRIC_OPERATOR": OP(fabric)})
        out = proc.stdout + proc.stderr
        assert "still holds" not in out and "has no pointer" not in out, out
        proc = subprocess.run([sys.executable, LINT, "--fabric", fabric, "--working-copy", f"{PROJECT}={wc}"],
                              capture_output=True, text=True, env={**os.environ, "AGENT_FABRIC_OPERATOR": OP(fabric)})
        assert "still holds" in proc.stdout + proc.stderr, "the control: named, the same tree is a finding"


def case_no_pointer() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, corpus_place.operator_value(PROJECT))
        held_corpus(fabric)
        code, lines = lint_lines(fabric)
        assert code == 1 and any("has no pointer" in ln for ln in lines), lines


def case_pointer_against_default() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, None)
        pointer(fabric)
        code, lines = lint_lines(fabric)
        assert code == 1 and any("keeps 'demo''s corpus in the working copy" in ln for ln in lines), lines


def own_root_registry(fabric: str, memory: str | None) -> None:
    """The demo project as setup() leaves it, and the fabric's own project (lint's root) with `memory` as given."""
    entry = {"client": FIXTURE_CLIENT, "license": "Apache-2.0", **({"memory": memory} if memory is not None else {})}
    _write_license_layout(fabric, {"version": 1, "projects": {
        PROJECT: {"client": FIXTURE_CLIENT, "license": "Apache-2.0"},
        OPERATOR_PROJECT_ID: {"client": FIXTURE_CLIENT, "license": "Apache-2.0"}, FABRIC_PROJECT_ID: entry}},
        REUSE_OK, clients=False)


def case_own_root_pointer() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, None)
        own_root_registry(fabric, None)
        write(corpus_place.pointer_file(fabric), corpus_place.pointer_line(FABRIC_PROJECT_ID) + "\n")
        code, lines = lint_lines(fabric)
        assert code == 1 and any(f"keeps '{FABRIC_PROJECT_ID}''s corpus in the working copy" in ln for ln in lines), lines


def case_own_root_in_transition() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, None)
        own_root_registry(fabric, corpus_place.operator_value(FABRIC_PROJECT_ID))
        os.makedirs(OP(fabric, "projects", FABRIC_PROJECT_ID, "memory"), exist_ok=True)
        write(os.path.join(fabric, ".agent-fabric", "memory", "web-dev", "INDEX.md"), "# Index\n")
        code, lines = lint_lines(fabric)
        assert not any(FABRIC_PROJECT_ID in ln and ("still holds" in ln or "has no pointer" in ln) for ln in lines), lines
        # The control: named, the same tree is judged whole.
        code, lines = lint_lines(fabric, "--working-copy", f"{FABRIC_PROJECT_ID}={fabric}")
        assert any("still holds 1 file(s)" in ln for ln in lines), lines


def case_own_client_on_default() -> None:
    moves = "keeps its corpus in its working copy; it moves to the operator"
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, None)
        code, lines = lint_lines(fabric)
        assert code == 0, run_lint(fabric)[1]
        warned = [ln for ln in lines if moves in ln]
        assert len(warned) == 1 and "warning:" in warned[0] and repr(PROJECT) in warned[0], lines
    # The controls: the operator form, and a customer's project on the default, warn nothing; nor does the operator's own.
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, corpus_place.operator_value(PROJECT))
        held_corpus(fabric)
        pointer(fabric)
        assert not any(moves in ln for ln in lint_lines(fabric)[1]), lint_lines(fabric)[1]
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, None, client=OTHER_CLIENT)
        code, lines = lint_lines(fabric)
        assert code == 0 and not any(moves in ln for ln in lines), lines
    # The operator's own tree goes by the id its checkout resolves to, not only OPERATOR_PROJECT_ID: another operator's
    # repository has another id, and its default is still where its own corpus belongs.
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, None)
        own_id = "fixture-operator"
        _write_license_layout(fabric, {"version": 1, "projects": {
            PROJECT: {"client": FIXTURE_CLIENT, "license": "Apache-2.0"},
            OPERATOR_PROJECT_ID: {"client": FIXTURE_CLIENT, "license": "Apache-2.0"},
            own_id: {"client": FIXTURE_CLIENT, "license": "Apache-2.0"}}}, REUSE_OK, clients=False)
        subprocess.run(["git", "-C", OP(fabric), "init", "-q"], check=True, env=git_env())
        write(OP(fabric, ".agent-fabric-project"), own_id + "\n")
        code, lines = lint_lines(fabric)
        warned = [ln for ln in lines if moves in ln]
        assert code == 0 and not any(repr(own_id) in ln for ln in warned), lines
        assert any(repr(PROJECT) in ln for ln in warned), lines   # the control: the rule ran


def case_held_taxonomy_unread() -> None:
    """The operator's CI has no project checkout: an operator-held project's taxonomy, in that checkout, is unread and
    said skipped once, never a finding; given the checkout and no taxonomy there, the project is unbound."""
    with tempfile.TemporaryDirectory() as root:
        fabric = setup(root, corpus_place.operator_value(PROJECT))
        held_corpus(fabric)
        pointer(fabric)
        # Its taxonomy moves into its checkout; another project bound in the operator keeps the binding rule armed.
        os.replace(OP(fabric, "projects", PROJECT, "taxonomy.json"),
                   os.path.join(wc_demo(fabric), ".agent-fabric", "taxonomy.json"))
        write(OP(fabric, "projects", "bound-elsewhere", "taxonomy.json"),
              open(os.path.join(wc_demo(fabric), ".agent-fabric", "taxonomy.json"), encoding="utf-8").read())
        # A second held project, no checkout: one line names both.
        second = "held-second"
        registry_path = OP(fabric, "projects", "registry.json")
        registry = json.load(open(registry_path, encoding="utf-8"))
        registry["projects"][second] = {**registry["projects"][PROJECT], "memory": corpus_place.operator_value(second)}
        write(registry_path, json.dumps(registry))
        os.makedirs(OP(fabric, "projects", second, "memory"))
        unbound = f"{PROJECT}:{os.path.join('.agent-fabric', 'memory')}: no projects/{PROJECT}/taxonomy.json binds"
        proc = subprocess.run([sys.executable, LINT, "--fabric", fabric], capture_output=True, text=True,
                              env={**os.environ, "AGENT_FABRIC_OPERATOR": OP(fabric)})
        out = proc.stdout + proc.stderr
        skipped = [ln for ln in out.splitlines() if ln.startswith("corpus lint: SKIPPED the taxonomy binding of")]
        assert unbound not in out, out
        assert len(skipped) == 1 and PROJECT in skipped[0] and second in skipped[0], out
        assert f"no projects/{second}/taxonomy.json binds" not in out, out
        code, out = run_lint(fabric)
        skipped = [ln for ln in out.splitlines() if ln.startswith("corpus lint: SKIPPED the taxonomy binding of")]
        assert unbound not in out and len(skipped) == 1 and PROJECT not in skipped[0].replace(second, ""), \
            "named, its binding is read; the other is still said skipped: " + out
        os.remove(os.path.join(wc_demo(fabric), ".agent-fabric", "taxonomy.json"))
        code, out = run_lint(fabric)
        assert code == 1 and unbound in out, "named and without a taxonomy, it is unbound: " + out


def main() -> int:
    cases = [case_clean_operator_form, case_malformed_pointer, case_value_neither_form, case_foreign_client,
             case_orphan_corpus, case_stale_slices_named, case_stale_slices_found_only, case_no_pointer,
             case_pointer_against_default, case_own_root_pointer, case_own_root_in_transition,
             case_own_client_on_default, case_held_taxonomy_unread]
    failures = 0
    for case in cases:
        try:
            case()
            print(f"  ok   {case.__name__}")
        except AssertionError as exc:
            failures += 1
            print(f"  FAIL {case.__name__}: {exc}")
    print(f"\n{len(cases) - failures}/{len(cases)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
