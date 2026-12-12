#!/usr/bin/env python3
"""roots.operator_git: where a reader of the operator's committed data reads it, in each layout the fabric
passes through (docs/split/move-plan.md): the operator's tree inside the engine (steps B to D), the operator a
repository of its own (after step D: the login's clone, or CI's checkout named by AGENT_FABRIC_OPERATOR_GIT),
an exported AGENT_FABRIC_OPERATOR, and a base from before step B. Every repository is a fixture; the login's
home is a temporary directory, never the live operator clone."""
from __future__ import annotations

import os
import sys
import tempfile

ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import roots  # noqa: E402
from instance_fixtures import git_commit, login_home_at, nested_fabric, split_fabric  # noqa: E402

KEYS = {"identities/keys/lineage.json": "{}\n"}


def case_nested_reads_the_engine_under_operator() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        nested = nested_fabric(tmp, KEYS)
        og = roots.operator_git(nested, "origin/main", {}, home=os.path.join(tmp, "nowhere"))
        assert og == roots.OperatorGit(nested, "origin/main", "operator/", False), og
        assert og.path("identities", "keys", "lineage.json") == "operator/identities/keys/lineage.json"
        assert og.env() is None, "the repository asked about is read with the caller's environment"


def case_a_repository_pointing_variable_does_not_answer_the_probe() -> None:
    """A hook or a linked worktree exports GIT_DIR: the probe still reads `top`, not that repository."""
    with tempfile.TemporaryDirectory() as tmp:
        nested = nested_fabric(tmp, KEYS)
        engine, home, _ = split_fabric(os.path.join(tmp, "split"), KEYS)
        saved = os.environ.get("GIT_DIR")
        os.environ["GIT_DIR"] = os.path.join(engine, ".git")
        try:
            og = roots.operator_git(nested, "origin/main", {}, home=home)
        finally:
            if saved is None:
                os.environ.pop("GIT_DIR", None)
            else:
                os.environ["GIT_DIR"] = saved
        assert og == roots.OperatorGit(nested, "origin/main", "operator/", False), og


def case_split_reads_the_login_clone() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        engine, home, clone = split_fabric(tmp, KEYS)
        og = roots.operator_git(engine, "origin/main", {}, home=home)
        assert og == roots.OperatorGit(clone, "origin/main", "", True), og
        assert og.path("identities", "keys", "lineage.json") == "identities/keys/lineage.json"
        env = og.env()
        assert env["GIT_CEILING_DIRECTORIES"] == os.path.dirname(clone) and "GIT_DIR" not in env, env
        og = roots.operator_git(engine, "origin/main", {"AGENT_FABRIC_OPERATOR_REF": "main"}, home=home)
        assert og.ref == "main", og
        with login_home_at(roots, home):
            assert roots.operator_git(engine, "origin/main", {}).git_dir == clone, \
                "unhanded, the home is the login's (login_home), here the fixture's"


def case_split_missing_clone_is_said_never_the_engine() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        engine, _, _ = split_fabric(tmp, KEYS)
        empty = os.path.join(tmp, "empty-home")
        og = roots.operator_git(engine, "origin/main", {}, home=empty)
        assert og.git_dir == roots.operator_clone(empty) and not os.path.exists(og.git_dir) and og.foreign, \
            ("a missing clone is a path that does not exist, never the engine", og)


def case_named_operator_git_wins() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        nested = nested_fabric(tmp, KEYS)
        ci = os.path.join(tmp, "ci-checkout")
        og = roots.operator_git(nested, "origin/main", {"AGENT_FABRIC_OPERATOR_GIT": ci,
                                                        "AGENT_FABRIC_OPERATOR_REF": "abc123"})
        assert og == roots.OperatorGit(ci, "abc123", "", True), og


def case_exported_operator_keeps_git_path_answer() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        engine, home, _ = split_fabric(tmp, KEYS)
        # Inside the repository: its prefix there, as git_path answered, no git asked.
        og = roots.operator_git(engine, "origin/main", {"AGENT_FABRIC_OPERATOR": engine}, home=home)
        assert og == roots.OperatorGit(engine, "origin/main", "", False), og
        og = roots.operator_git(engine, "origin/main", {"AGENT_FABRIC_OPERATOR": os.path.join(engine, "op")}, home=home)
        assert og.prefix == "op/" and og.git_dir == engine, og
        try:
            roots.operator_git(engine, "origin/main", {"AGENT_FABRIC_OPERATOR": os.path.join(tmp, "elsewhere")}, home=home)
            raise AssertionError("an exported operator outside the repository is refused, not guessed")
        except ValueError as e:
            assert "not under" in str(e), e


def case_no_engine_is_the_operator_itself() -> None:
    """The operator repository handed in as the tree (a reader whose operator_root() is the clone): no
    operator/ and no engine marker, so its files are at its root."""
    with tempfile.TemporaryDirectory() as tmp:
        flat = os.path.join(tmp, "flat")
        git_commit(flat, KEYS)
        og = roots.operator_git(flat, "origin/main", {}, home=os.path.join(tmp, "nowhere"))
        assert og == roots.OperatorGit(flat, "origin/main", "", False), og


def case_pre_move_base_reads_the_old_place() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        old = os.path.join(tmp, "old")
        git_commit(old, {"tools/fabric/roots.py": "", "policies/authority.json": "{}", **KEYS})
        og = roots.operator_git(old, "origin/main", {}, home=os.path.join(tmp, "nowhere"))
        assert og == roots.OperatorGit(old, "origin/main", "", False), og


def case_unresolvable_ref_is_left_to_the_reader() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        engine, home, _ = split_fabric(tmp, KEYS)
        og = roots.operator_git(engine, "no-such-ref", {}, home=home)
        assert og == roots.OperatorGit(engine, "no-such-ref", "operator/", False), \
            ("a ref the engine cannot resolve: the reader's own read says so, as it did", og)


def case_path_refuses_engine_paths() -> None:
    og = roots.OperatorGit("/x", "origin/main", "", True)
    try:
        og.path("tools", "fabric", "roots.py")
        raise AssertionError("an engine path is refused")
    except ValueError:
        pass


def main() -> int:
    cases = [v for k, v in globals().items() if k.startswith("case_")]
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
