#!/usr/bin/env python3
"""roots.operator_git: where a reader of the operator's committed data reads it, in each layout the fabric
passes through (docs/split/move-plan.md): the operator's tree inside the engine (steps B to D), the operator a
repository of its own (after step D: the login's clone, or CI's checkout named by AGENT_FABRIC_OPERATOR_GIT),
an exported AGENT_FABRIC_OPERATOR, and a base from before step B. Every repository is a fixture; the login's
home is a temporary directory, never the live operator clone."""
from __future__ import annotations

import contextlib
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


def case_reads_operator_repository_only_for_an_engine_without_operator() -> None:
    """After step D is an engine checkout that is there and lacks operator/; a root missing because the engine
    root names nothing (a missing directory, or empty) is an error, never "after step D" (j1447)."""
    with tempfile.TemporaryDirectory() as tmp:
        engine, _, clone = split_fabric(tmp, KEYS)
        nested = nested_fabric(tmp, KEYS)
        r = roots.reads_operator_repository
        assert r(os.path.join(engine, "operator"), {}) is True
        assert r(os.path.join(nested, "operator"), {}) is False
        assert r(engine, {}) is False, "a handed engine that is there is asked by operator_git"
        assert r(os.path.join(tmp, "x"), {"AGENT_FABRIC_OPERATOR_GIT": clone}) is True
        assert r(os.path.join(tmp, "x"), {"AGENT_FABRIC_OPERATOR": os.path.join(tmp, "x")}) is False
        for root in (os.path.join(tmp, "missing-engine", "operator"), os.path.join(tmp, "missing"), ""):
            try:
                got = r(root, {})
            except ValueError as e:
                assert (root or "empty") in str(e), e
            else:
                raise AssertionError(f"a missing root {root!r} read as after step D: {got}")
        # Since step D operator_root() is the login's clone whatever the engine root names: that clone, absent, is
        # read as the operator repository (whose reader says it is missing), never refused as a stray path.
        home = os.path.join(tmp, "home")
        with login_home_at(roots, home):
            gone = {"AGENT_FABRIC_ROOT": os.path.join(tmp, "gone")}
            assert roots.operator_root(gone) == roots.operator_clone(home)
            assert r(roots.operator_root(gone), gone) is True, "the login's clone, absent, is the operator repository"


LINE = "sudo fabric-managed install --sha <main sha>"


@contextlib.contextmanager
def _exported(env: dict[str, str]):
    """os.environ with only `env` of the operator variables, as a CI job or hook_entry would export them."""
    names = ("AGENT_FABRIC_OPERATOR", "AGENT_FABRIC_OPERATOR_GIT", "AGENT_FABRIC_OPERATOR_REF")
    saved = {k: os.environ.pop(k) for k in names if k in os.environ}
    os.environ.update(env)
    try:
        yield
    finally:
        for k in names:
            os.environ.pop(k, None)
        os.environ.update(saved)


def _main_sha(repo: str) -> str:
    import subprocess
    return subprocess.run(["git", "-C", repo, "rev-parse", "origin/main"], capture_output=True, text=True,
                          check=True).stdout.strip()


def case_install_line_before_step_d_is_unchanged() -> None:
    """An engine whose main keeps operator/, and a tree that is no repository at all: the line as it always was,
    whatever operator variable a CI job or hook_entry exports."""
    with tempfile.TemporaryDirectory() as tmp:
        nested = nested_fabric(tmp, KEYS)
        _, _home, clone = split_fabric(os.path.join(tmp, "split"), KEYS)
        for env in ({}, {"AGENT_FABRIC_OPERATOR_GIT": clone}, {"AGENT_FABRIC_OPERATOR": os.path.join(tmp, "x")}):
            with _exported(env):
                got = roots.managed_install_line(nested)
            assert got == LINE, (env, got)
        assert roots.managed_install_line(os.path.join(tmp, "nowhere")) == LINE


OPERATOR_SHA = "<the operator repository's main sha, by git ls-remote>"


def case_install_line_after_step_d_names_the_operator_sha_as_a_placeholder() -> None:
    """ADR-043 rule 9: the operator names both shas from the remotes. A sha read from the login's clone, whose
    origin/main the login can move, would be a ready-to-paste command for data the login chose (#874 F2)."""
    with tempfile.TemporaryDirectory() as tmp:
        engine, home, clone = split_fabric(tmp, KEYS)
        want = f"sudo /x/bin/fabric-managed install --sha <s> --operator-sha {OPERATOR_SHA}"
        ci = os.path.join(tmp, "ci")
        git_commit(ci, KEYS)
        for env in ({}, {"AGENT_FABRIC_OPERATOR": os.path.join(tmp, "snap")}, {"AGENT_FABRIC_OPERATOR_GIT": ci}):
            with _exported(env), login_home_at(roots, home):
                got = roots.managed_install_line(engine, "/x/bin/fabric-managed", "<s>")
            assert got == want, (env, got)
            assert _main_sha(clone) not in got and _main_sha(ci) not in got, got
        # No clone at all changes nothing: the line reads no operator repository.
        with login_home_at(roots, os.path.join(tmp, "empty-home")):
            assert roots.managed_install_line(engine, "/x/bin/fabric-managed", "<s>") == want


def case_install_line_probe_is_held_to_its_budget() -> None:
    """The login writes its own clone's config: an [include] of a FIFO blocks every git there. The probe gives
    up within its budget and names both shas as placeholders, which install takes on either side of step D
    (#874 F1); it never waits out a 60 s git per question."""
    import time
    with tempfile.TemporaryDirectory() as tmp:
        nested = nested_fabric(tmp, KEYS)
        fifo = os.path.join(tmp, "fifo")
        os.mkfifo(fifo)
        with open(os.path.join(nested, ".git", "config"), "a", encoding="utf-8") as fh:
            fh.write(f"[include]\n\tpath = {fifo}\n")
        began = time.monotonic()
        got = roots.managed_install_line(nested, "/x/bin/fabric-managed", "<s>")
        took = time.monotonic() - began
        assert got == f"sudo /x/bin/fabric-managed install --sha <s> --operator-sha {OPERATOR_SHA}", got
        assert took < roots.INSTALL_LINE_BUDGET_S + 1, f"{took:.1f} s"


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
