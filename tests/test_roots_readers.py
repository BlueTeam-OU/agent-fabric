#!/usr/bin/env python3
"""The readers moved onto roots (agent-fabric ADR-045 §5 rules 1-3) follow
AGENT_FABRIC_OPERATOR and, with it unset, read the login's operator clone
(move-plan step D), never a tree inside the engine.
Each case builds its instance files under the test's own temp dir, with
names no engine file carries, so a reader that still joined the engine's tree
could not pass."""
from __future__ import annotations

import json
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from instance_fixtures import OPERATOR, OperatorAbsent, code_tree, live, login_home_at, skip_line  # noqa: E402
import roots  # noqa: E402
from test_roots_seam import operator  # noqa: E402


# What a runner exports to name the operator: the tree, and (the operator repository's CI after move-plan step D) the repository
# and ref a git reader asks. A case that means "no operator" drops all of them: _GIT/_REF left in point lint's git reader at the
# exported repository while it reads the copy's operator/ tree (j241).
NO_OPERATOR_VARS = ("AGENT_FABRIC_ROOT", "AGENT_FABRIC_OPERATOR", *roots.OPERATOR_GIT_VARS)


def without_operator(environ: dict) -> dict:
    return {k: v for k, v in environ.items() if k not in NO_OPERATOR_VARS}


def write(path: str, doc: object) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(doc if isinstance(doc, str) else json.dumps(doc))


# A home whose operator clone is never there: an unset case must not read the live login's clone.
NO_HOME = os.path.join(os.sep, "nonexistent", "test-roots-readers-home")


class unset_operator:
    """No operator, no engine override: the readers' default, the clone in `home` (the login's home, standing in for
    the password database's), NO_HOME unless a case gives one that holds a clone."""
    def __init__(self, home: str = NO_HOME):
        self.home_at = login_home_at(roots, home)

    def __enter__(self):
        self.saved = {k: os.environ.pop(k, None) for k in NO_OPERATOR_VARS}
        self.home_at.__enter__()

    def __exit__(self, *exc):
        self.home_at.__exit__(*exc)
        for k, v in self.saved.items():
            if v is not None:
                os.environ[k] = v


def case_relay_reads_integrations_from_the_operator() -> None:
    import relay
    with tempfile.TemporaryDirectory() as tmp:
        op = os.path.join(tmp, "op")
        write(os.path.join(op, "projects", "opproj", "integration", "gzcoord", "config.json"),
              {"relay_url": "https://op.example", "channel": "op-chan"})
        with operator(op):
            assert relay.channels(["opproj"], {}) == ([("https://op.example", "op-chan")], [])
        login = os.path.join(tmp, "login")
        with unset_operator(login):
            assert relay.config_path("opproj") == os.path.join(roots.operator_clone(login), "projects", "opproj", "integration",
                                                                "gzcoord", "config.json")


def case_install_agent_files_finds_the_locale_worker_in_the_operator() -> None:
    import install_agent_files
    with tempfile.TemporaryDirectory() as tmp:
        engine, op = os.path.join(tmp, "engine"), os.path.join(tmp, "op")
        rel = os.path.join("identities", "roles", "language-culture", "locale", "xx", "worker.md")
        write(os.path.join(op, rel), "from the operator")
        os.makedirs(engine)
        for root_env, expect in ((operator(op), [b"from the operator"]), (unset_operator(), [])):
            put = []
            inst = install_agent_files.Installer("claude", True, root=engine)
            inst.put = lambda dest, content: put.append(content)
            with root_env:
                inst.locale_worker(os.path.join(tmp, "home"), "language-culture", "xx")
            assert put == expect, (put, expect)
        # An engine tree's operator/ is no operator since step D; the login's clone is.
        write(os.path.join(engine, "operator", rel), "from the engine")
        login = os.path.join(tmp, "login")
        write(os.path.join(roots.operator_clone(login), rel), "from the clone")
        put = []
        inst = install_agent_files.Installer("claude", True, root=engine)
        inst.put = lambda dest, content: put.append(content)
        with unset_operator(login):
            inst.locale_worker(os.path.join(tmp, "home"), "language-culture", "xx")
        assert put == [b"from the clone"], put


def case_routing_reads_policy_and_profiles_from_the_operator() -> None:
    import routing
    with tempfile.TemporaryDirectory() as tmp:
        op = os.path.join(tmp, "op")
        write(os.path.join(op, "routing", "policies", "review-grade.json"), {"capability": "op-cap", "models": ["op/model"]})
        write(os.path.join(op, "routing", "profiles.json"), {"version": 2, "defaults": {"op-provider": {}}})
        with operator(op):
            assert routing.load_review_grade()["capability"] == "op-cap"
            assert "op-provider" in routing.load_profiles()["defaults"]
        with unset_operator():
            assert routing.load_review_grade()["capability"] == "code-review"
            assert "op-provider" not in routing.load_profiles()["defaults"]
            # An engine tree's operator/ is no operator since step D, and the reader takes no tree to be handed one:
            # refused, never ignored.
            for call in (lambda: routing.load_review_grade(tmp), lambda: routing.load_profiles(tmp)):
                try:
                    call()
                except TypeError:
                    continue
                raise AssertionError("a routing reader of the operator's files took a tree")
        login = os.path.join(tmp, "login")
        write(roots.routing_policy("review-grade.json", root=roots.operator_clone(login)), {"capability": "op-cap", "models": ["op/model"]})
        write(roots.routing_profiles(root=roots.operator_clone(login)), {"version": 2, "defaults": {"op-provider": {}}})
        with unset_operator(login):
            assert routing.load_review_grade()["capability"] == "op-cap"
            assert routing.load_profiles()["defaults"].get("op-provider") == {}


def case_adr_reads_records_and_the_registry_from_the_operator() -> None:
    import adr
    with tempfile.TemporaryDirectory() as tmp:
        op = os.path.join(tmp, "op")
        write(os.path.join(op, "docs", "adr", "DIGEST.md"), "| Topic | Record |\n|---|---|\n| opdigest | ADR-000 |\n\n### ADR-000 x\n")
        write(os.path.join(op, "projects", "registry.json"), {"projects": {"opproj": {}, "agent-fabric": {}}})
        with operator(op):
            assert adr.adr_dir() == os.path.join(op, "docs", "adr")
            assert "opdigest" in adr.cmd_lookup(None, [])[0]
            assert adr.foreign_projects(None) == {"opproj"}
            assert adr.tree(None) == op
        # No operator: the login's clone, never the tree the code is in.
        eng, login = os.path.join(tmp, "engine"), os.path.join(tmp, "login")
        write(os.path.join(eng, "operator", "projects", "registry.json"), {"projects": {"wrongproj": {}}})
        write(roots.projects_registry(root=roots.operator_clone(login)), {"projects": {"engproj": {}, "agent-fabric": {}}})
        with code_tree(eng, adr), unset_operator(login):
            assert adr.adr_dir() == os.path.join(roots.operator_clone(login), "docs", "adr")
            assert adr.foreign_projects(None) == {"engproj"}
            assert adr.check() == [f"{adr.ADR_DIR}: missing"]                # the records are read from the same default tree
            assert adr.adr_dir(op) == os.path.join(op, "docs", "adr")      # --root still names the tree


def case_adr_lookup_reads_the_operators_digest_and_the_engines() -> None:
    """move-plan §3 step A: the engine's own records stay when the organisational ones move, so a lookup with no root
    reads both DIGESTs; one tree is read once, a root names only itself, and a tree without a DIGEST is skipped."""
    import adr
    entry = lambda n, word: f"| Topic | Record |\n|---|---|\n| {word} | ADR-{n} |\n\n### ADR-{n} — x (Accepted)\n- {word} marker\n"  # noqa: E731
    with tempfile.TemporaryDirectory() as tmp:
        op, eng = os.path.join(tmp, "op"), os.path.join(tmp, "engine")
        write(os.path.join(op, "docs", "adr", "DIGEST.md"), entry("901", "opword"))
        write(os.path.join(eng, "docs", "adr", "DIGEST.md"), entry("902", "engword"))
        with code_tree(eng, adr), operator(op):
            hits = adr.cmd_lookup(None, ["marker"])
            assert [h.split(" ")[1] for h in hits] == ["ADR-901", "ADR-902"], hits     # the operator's first
            tables = adr.cmd_lookup(None, [])
            assert len(tables) == 2 and "opword" in tables[0] and "engword" in tables[1], tables
            assert [h.split(" ")[1] for h in adr.cmd_lookup(op, ["marker"])] == ["ADR-901"]   # --root: that tree alone
        with code_tree(eng, adr), operator(eng):
            assert [h.split(" ")[1] for h in adr.cmd_lookup(None, ["marker"])] == ["ADR-902"]   # one tree, once
        # With no operator exported, the operator's records are the login's clone's.
        login = os.path.join(tmp, "login")
        write(os.path.join(roots.operator_clone(login), "docs", "adr", "DIGEST.md"), entry("903", "inword"))
        with code_tree(eng, adr), unset_operator(login):
            assert [h.split(" ")[1] for h in adr.cmd_lookup(None, ["marker"])] == ["ADR-903", "ADR-902"]
        os.remove(os.path.join(eng, "docs", "adr", "DIGEST.md"))
        with code_tree(eng, adr), operator(op):
            assert [h.split(" ")[1] for h in adr.cmd_lookup(None, ["marker"])] == ["ADR-901"]   # no engine DIGEST: skipped


def case_workingcopy_reads_the_operators_registry_and_arm_follows() -> None:
    import subprocess
    import workingcopy
    from github import arm, local
    with tempfile.TemporaryDirectory() as tmp:
        op = os.path.join(tmp, "op")
        write(os.path.join(op, "projects", "registry.json"), {"version": 1, "projects": {"opproj": {"remotes": ["git@github.com:op-org/op-repo.git"]}}})
        # a working copy beside the "checkout", with a memory dir and a marker naming the operator's project
        checkout, sibling = os.path.join(tmp, "checkout"), os.path.join(tmp, "sibling")
        os.makedirs(checkout)
        write(os.path.join(sibling, ".agent-fabric", "memory", "keep"), "")
        write(os.path.join(sibling, workingcopy.MARKER), "opproj")
        subprocess.run(["git", "-C", sibling, "init", "-q"], check=True)
        with operator(op):
            assert "opproj" in workingcopy.load_registry()["projects"]
            assert workingcopy.sibling_working_copies(checkout) == {"opproj": sibling}
            real = local.toplevel
            local.toplevel = lambda: sibling
            try:
                assert arm.config_path() == os.path.join(op, "projects", "opproj", "integration", "gh", "arm.json")
            finally:
                local.toplevel = real
        eng, login = os.path.join(tmp, "engine"), os.path.join(tmp, "login")
        write(roots.projects_registry(root=roots.operator_clone(login)), {"projects": {"engproj": {}}})
        with code_tree(eng, workingcopy, attr="FABRIC_ROOT"), unset_operator(login):
            assert "opproj" not in workingcopy.load_registry()["projects"]
            assert "engproj" in workingcopy.load_registry()["projects"]
            # an explicit path is still read as given
            assert "opproj" in workingcopy.load_registry(os.path.join(op, "projects", "registry.json"))["projects"]


def case_layout_places_memory_roles_and_registry_in_the_operator() -> None:
    import layout
    with tempfile.TemporaryDirectory() as tmp:
        op = os.path.join(tmp, "op")
        write(os.path.join(op, "projects", "registry.json"), {"projects": {"opproj": {}}})
        write(os.path.join(op, "policies", "hygiene.json"), {})
        with operator(op):
            assert layout.project_ids() == ["opproj"]
            assert layout.roles_dir() == os.path.join(op, "identities", "roles")
            assert layout.catalog_path() == os.path.join(op, "identities", "roles", "catalog.json")
            assert layout.domain_dir("d") == os.path.join(op, "memory", "domains", "d")
            assert layout.shared_dir() == os.path.join(op, "memory", "shared")
            assert layout.agent_memory_dir("a") == os.path.join(op, "memory", "agents", "a")
            assert layout.project_taxonomy_path("opproj") is None
            write(os.path.join(op, "projects", "opproj", "taxonomy.json"), {})
            assert layout.project_taxonomy_path("opproj") == os.path.join(op, "projects", "opproj", "taxonomy.json")
        with unset_operator():
            own = roots.operator_clone(NO_HOME)    # step D: the login's clone, never operator/ inside the engine tree
            assert layout.roles_dir() == os.path.join(own, "identities", "roles")
            assert layout.domain_dir("d") == os.path.join(own, "memory", "domains", "d")
            assert "opproj" not in layout.project_ids()


# No timeout on the git and lint children below: a lint takes ~25 s alone and several minutes on a host at load 100, so
# any wall budget the test picks either fails a slow run that is still healthy or is longer than the suite runner's own
# (run_python_suites.SUITE_TIMEOUT_S), which ends a hung suite with everything it started and says so. main() flushes each
# case's line so that the runner's output, cut off by that kill, still shows the last case that passed.
def case_lint_reads_catalogue_and_authority_from_the_operator() -> None:
    import lint
    with tempfile.TemporaryDirectory() as tmp:
        op, engine = os.path.join(tmp, "op"), os.path.join(tmp, "engine")
        os.makedirs(engine)
        write(os.path.join(op, "identities", "roles", "catalog.json"), {"roles": [{"id": "op-role"}]})
        write(os.path.join(op, "policies", "authority.json"), {"contributors": "not a list"})
        with operator(op):
            assert lint._catalog_roles() == {"op-role"}
            assert lint.contributor_findings(engine) == ["policies/authority.json: `contributors` is not a list"]
        with unset_operator():
            assert lint._catalog_roles() is None          # the login's clone holds no catalogue either
            assert lint.contributor_findings(engine) == []
            write(os.path.join(engine, "operator", "identities", "roles", "catalog.json"), {"roles": [{"id": "engine-role"}]})
            assert lint._catalog_roles() is None   # an engine tree's operator/ is no operator since step D
        login = os.path.join(tmp, "login")
        write(roots.role_catalog(root=roots.operator_clone(login)), {"roles": [{"id": "clone-role"}]})
        with unset_operator(login):
            assert lint._catalog_roles() == {"clone-role"}   # the control: the login's clone is read


def case_the_no_operator_environment_drops_every_variable_a_runner_exports() -> None:
    """Held without a runner exporting anything: the lint cases build their no-operator environment with
    without_operator(), and a variable it lets through (the repository or the ref the operator's CI exports after move-plan
    step D) is read by lint's git reader against the copy's operator/ tree. A runner whose ref the copy lacks fails those
    cases only there, so the ref is not left to the environment the suite happens to run in (j241)."""
    runner = {"AGENT_FABRIC_ROOT": "/x/root", "AGENT_FABRIC_OPERATOR": "/x/op", "AGENT_FABRIC_OPERATOR_GIT": "/x/op/.git",
              "AGENT_FABRIC_OPERATOR_REF": "refs/heads/not-in-the-copy", "PATH": "/usr/bin"}
    assert without_operator(runner) == {"PATH": "/usr/bin"}, without_operator(runner)    # the control: the rest passes through
    for var in roots.OPERATOR_GIT_VARS:
        assert var in runner, var      # a variable roots adds to OPERATOR_GIT_VARS and this fixture lacks is a hole in it


def case_lint_with_an_operator_copy_says_what_it_says_without_one() -> None:
    """The whole corpus lint over an operator tree that is a copy of the
    operator's (instance_fixtures.OPERATOR, since move-plan step D a repository
    of its own) prints what it prints over the operator itself: the index links
    and labels resolve in the copy as in the original (review of #125: 183 false
    drift findings)."""
    import re
    import shutil
    import subprocess
    # The operator tree here is the runner's, cloned below, and the probe slice is its: live data. Absent, the case
    # fails naming it, or, where the run has no operator by design, is said not run.
    live(roots.memory_dir("domains", "python-dev", "domain", "dead-pid-fixture-must-exceed-pid-max.md", root=OPERATOR))
    base = without_operator(os.environ)
    def among_neighbours(box: str, like: str = OPERATOR) -> str:
        """The path of a tree to clone into `box`, named as `like` is and with its neighbours linked beside it. The
        staleness pass judges a path a slice cites in another project's working copy (an origin's `../<working_copy>`, or a
        `../NAME/...` citation) only when that checkout is beside the tree, and leaves it unchecked, silent, when not; a login with
        sibling checkouts counted more warnings for this checkout than for a copy in a lone directory (j157). Linked, not copied: the
        temporary directory's removal unlinks them and never reaches the originals."""
        name, beside = os.path.basename(os.path.abspath(like)), os.path.dirname(os.path.abspath(like))
        for entry in os.listdir(beside):
            if entry != name:
                os.symlink(os.path.join(beside, entry), os.path.join(box, entry))
        return os.path.join(box, name)
    with tempfile.TemporaryDirectory() as box, tempfile.TemporaryDirectory() as probe_box:
        tmp = among_neighbours(box)
        # A whole checkout, not a few directories: the staleness pass (ADR-050 rule 2) judges the paths and anchors a
        # slice cites in the tree the corpus lies in, and an operator tree is that — a clone, with its history.
        git_env = {**{k: v for k, v in base.items() if not k.startswith("GIT_")}, "GIT_CONFIG_GLOBAL": os.devnull}
        git = lambda *argv, **kw: subprocess.run(["git", *argv], check=True, env=git_env, **kw)  # noqa: E731
        git("clone", "-q", "--local", "--no-hardlinks", OPERATOR, tmp)
        # The operator as it is, uncommitted edits and new files included: what lint reads there, it must read here.
        diff = subprocess.run(["git", "-C", OPERATOR, "diff", "HEAD", "--binary"], check=True, env=git_env,
                              capture_output=True).stdout
        if diff:
            git("-C", tmp, "apply", "--whitespace=nowarn", input=diff)
        untracked = subprocess.run(["git", "-C", OPERATOR, "ls-files", "-o", "--exclude-standard", "-z"], check=True,
                                   env=git_env, capture_output=True).stdout.decode("utf-8", "surrogateescape").split("\0")
        for rel in filter(None, untracked):
            os.makedirs(os.path.dirname(os.path.join(tmp, rel)), exist_ok=True)
            shutil.copy2(os.path.join(OPERATOR, rel), os.path.join(tmp, rel), follow_symlinks=False)
        def run_together(*envs: dict) -> list:
            """One lint per env, started together: each takes ~25 s alone and they read, never write; the order of the
            answers is the order of the envs."""
            procs = [subprocess.Popen([sys.executable, os.path.join(ROOT, "tools", "fabric", "lint.py"), "--no-siblings"],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env) for env in envs]
            done = []
            try:
                for proc in procs:
                    out, err = proc.communicate()
                    done.append(subprocess.CompletedProcess(proc.args, proc.returncode, out, err))
            finally:
                for proc in procs:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()
            return done
        # Positive control for the equality below, which also holds when lint ignores the operator: a second operator tree
        # with a slice that exists only there, citing a path no tree holds, is one more staleness warning when lint reads it.
        probed_tree = among_neighbours(probe_box)     # its own directory: a neighbour called <checkout>-probe cannot be in the way
        shutil.copytree(tmp, probed_tree, symlinks=True)
        try:
            probe = os.path.join(probed_tree, "memory", "domains", "python-dev", "domain", "dead-pid-fixture-must-exceed-pid-max.md")
            with open(probe, "a", encoding="utf-8") as fh:
                fh.write("\n## A section only the operator tree has\n\nSee `tools/fabric/no_such_module_for_the_probe.py`.\n\n"
                         "*Observed 2026-10-01 (python-dev)*\n")
            # Each lint names its tree as the operator repository too, at that tree's own HEAD. Left to the login's clone
            # (step D's fallback), a tree elsewhere is one lint says it cannot compare (#870 F2), a finding on every run of
            # a runner whose clone is not the tree (operator CI, j1499); HEAD, not origin/main, because a CI checkout or a
            # clone of one may keep no main, and the three then compare alike: each against its own commit.
            reads = lambda tree: {**base, "AGENT_FABRIC_OPERATOR": tree, roots.ENV_OPERATOR_GIT: tree,  # noqa: E731
                                  roots.ENV_OPERATOR_REF: "HEAD"}
            plain, over, probed = run_together(reads(OPERATOR), reads(tmp), reads(probed_tree))
        finally:
            shutil.rmtree(probed_tree, ignore_errors=True)
        # A failing lint prints its findings on stderr and nothing on stdout, so the two stdouts alone read '' vs '' (j157).
        said = lambda r: f"rc {r.returncode}\nstdout: {r.stdout[-600:]}\nstderr: {r.stderr[-600:]}"  # noqa: E731
        assert plain.returncode == 0, f"lint over the operator is not clean: {said(plain)}"
        # The two outputs differ by lines the last 600 characters of each cannot show (a login where only this case is red, j157):
        # say which lines, and where the lint read them from.
        import difflib
        said_diff = lambda a, b: "\n".join(list(difflib.unified_diff(a.splitlines(), b.splitlines(), "without", "with the operator", lineterm="", n=0))[:60])  # noqa: E731
        assert (over.returncode, over.stdout) == (plain.returncode, plain.stdout), \
            (f"with the operator: {said(over)}\nwithout: {said(plain)}\nstdout diff:\n{said_diff(plain.stdout, over.stdout)}"
             f"\nstderr diff:\n{said_diff(plain.stderr, over.stderr)}\noperator tree: {tmp}")
        count = lambda r: int(re.findall(r"(\d+) warning", r.stdout)[-1])  # noqa: E731
        assert probed.returncode == 0 and count(probed) == count(plain) + 1, \
            f"lint did not follow the operator's memory: {said(probed)}\nwithout: {said(plain)}"


def case_fabric_labels_do_not_depend_on_the_checkouts_name() -> None:
    """With an operator exported, a fabric-side slice is labelled relative to
    the tree it lies in, and fabric_path() finds it there, whatever the engine
    checkout is called (review of #125: labels became ../agent-fabric/... and
    lint opened them through the engine checkout's sibling name)."""
    from lint_rules.slices import lint_slices
    from lint_rules import base as rules_base
    layout = rules_base.layout   # the rules load their own copy of layout.py by path
    role = "fixture-role"
    saved = layout.FABRIC_ROOT
    try:
        layout.FABRIC_ROOT = "/nonexistent/checkout-under-another-name"
        with tempfile.TemporaryDirectory() as op, operator(op):
            for name in ("charter.md", "brief.md"):
                os.makedirs(os.path.join(op, "identities", "roles", role), exist_ok=True)
                with open(os.path.join(op, "identities", "roles", role, name), "w", encoding="utf-8") as fh:
                    fh.write(f"# {name}\n")
            labels = lint_slices(os.path.join(op, "identities", "roles", role), f"identities/roles/{role}",
                                 None, [], {}, {})
            assert labels and all(l.startswith(f"identities/roles/{role}/") for l in labels), labels
            assert all(os.path.isfile(layout.fabric_path(l)) for l in labels), labels
    finally:
        layout.FABRIC_ROOT = saved


def case_a_project_whose_working_copy_is_the_operator_links_its_own_slices() -> None:
    """A project registered at the operator's root links its own slices from
    where it stands; only another project reaches the operator's files through
    the sibling prefix (re-review of #125, P3 1)."""
    import layout
    with tempfile.TemporaryDirectory() as tmp:
        op = os.path.join(tmp, "op")
        slice_ = os.path.join(op, ".agent-fabric", "memory", "fabric-coordinator", "x.md")
        write(slice_, "x")
        write(os.path.join(op, "projects", "registry.json"), {"projects": {"opproj": {}, "other": {}}})
        try:
            layout.set_working_copy("opproj", op)
            layout.set_working_copy("other", os.path.join(tmp, "other"))
            with operator(op):
                assert layout.link_rel(slice_, "opproj") == ".agent-fabric/memory/fabric-coordinator/x.md"
                assert layout.link_rel(slice_, "other") == \
                    f"{layout.OPERATOR_LINK_PREFIX}/.agent-fabric/memory/fabric-coordinator/x.md"
        finally:
            layout.set_working_copy("opproj", None)
            layout.set_working_copy("other", None)


def case_lint_reads_role_files_only_the_operator_holds() -> None:
    """Lint over an engine that holds no role files, with this checkout as the
    operator: the identity slices and the locales' sources are read from the
    operator's tree (re-review of #125, P3 2). What stays is what an engine
    must hold itself: the prompt templates and the harness text."""
    import subprocess
    # The operator here is this checkout's own: with no role files there, every assertion below holds vacuously, so
    # the tree is asked for first (a failure naming it, or a skip where the run has no operator by design).
    live(roots.roles_dir(root=OPERATOR))
    base = without_operator(os.environ)
    with tempfile.TemporaryDirectory() as engine:
        os.makedirs(os.path.join(engine, "identities"))
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "fabric", "lint.py"), "--fabric", engine,
                            "--no-siblings"], capture_output=True, text=True,
                           env={**base, "AGENT_FABRIC_OPERATOR": OPERATOR})
        out = r.stdout + r.stderr
        assert "Traceback" not in out, out[-1500:]
        assert "identities/roles/" not in "".join(l for l in out.splitlines(keepends=True) if "does not exist" in l
                                                  and "its source identities/roles/" in l), out[-1500:]
        assert "identities/prompt/header.md: missing" in out, out[-1500:]   # the control: the engine's own gap


def case_the_memory_readers_handed_the_engine_root_ask_for_the_operators_tree() -> None:
    """links.py and memory_flagrun.py are handed a fabric_root, assembler/report.py and anchorkeep.py take
    layout.FABRIC_ROOT: all four ask roots.memory_dir(), the operator's tree whatever root they were handed: the
    exported operator, else the login's clone."""
    import dataclasses
    import memory_flagrun
    from assembler import links
    with tempfile.TemporaryDirectory() as tmp:
        eng, op = os.path.join(tmp, "engine"), os.path.join(tmp, "op")
        write(os.path.join(op, "memory", "domains", "x", "domain", "a.md"), "---\nname: a\n---\n\n## S\n\nsee [[b-of-the-operator]]\n")
        write(os.path.join(op, "memory", "domains", "x", "domain", "b-of-the-operator.md"), "---\nname: b-of-the-operator\n---\n")
        os.makedirs(os.path.join(eng, "operator", "memory"))
        rel = "memory/domains/x/domain/a.md"
        with operator(op):
            assert dataclasses.astuple(memory_flagrun.corpora_of("p", eng, None)[0])[2] == os.path.join(op, "memory")
            assert links.names_in(os.path.join(op, "memory")) >= {"b-of-the-operator"}
            rows = links.unresolved_links([rel], [op], eng, os.path.join(tmp, "no-project"), [], set())
            assert rows == [], rows
        login = os.path.join(tmp, "login")
        os.makedirs(roots.memory_dir(root=roots.operator_clone(login)))
        with unset_operator(login):
            assert dataclasses.astuple(memory_flagrun.corpora_of("p", eng, None)[0])[2] == roots.memory_dir(root=roots.operator_clone(login))
            rows = links.unresolved_links([rel], [op], eng, os.path.join(tmp, "no-project"), [], set())
            assert [r["target"] for r in rows] == ["b-of-the-operator"], rows


def case_a_references_entry_is_resolved_by_its_kind() -> None:
    """A bare ADR-NNN resolves against the records of the slice's own repository, a PR or a path is no link,
    anything else is a topic. A field slice reads the fabric's records; a [[link]] stays a memory link."""
    from assembler import links
    refs = "*References: ADR-001, ADR-002, ADR-003, #12, owner/repo#3, a/b.sql, tools/x, https://h/o/r/pull/3, real-topic, no-topic*\n"
    body = "---\nname: a\n---\n\n## S\n\nText.\n\n" + refs
    with tempfile.TemporaryDirectory() as tmp, unset_operator(os.path.join(tmp, "login")):
        eng, tree = os.path.join(tmp, "engine"), os.path.join(tmp, "proj")
        clone = roots.operator_clone(os.path.join(tmp, "login"))
        write(os.path.join(eng, "docs", "adr", "ADR-002-fabric-only.md"), "# ADR-002 — x\n")
        write(os.path.join(tree, "docs", "adr", "ADR-001-own.md"), "# ADR-001 — x\n")
        write(os.path.join(tree, "docs", "adr", "ADR-003-own.md"), "# ADR-003 — x\n")
        write(os.path.join(tree, ".agent-fabric", "memory", "p", "solution", "a.md"), body)
        write(os.path.join(tree, ".agent-fabric", "memory", "p", "solution", "real-topic.md"), "---\nname: real-topic\n---\n")
        write(os.path.join(roots.memory_dir(root=clone), "domains", "x", "domain", "f.md"),
              body.replace("## S", "## F") + "Also [[ADR-001]].\n")
        proj_root = os.path.join(tree, ".agent-fabric", "memory")
        rows = links.unresolved_links(["p/solution/a.md"], [proj_root], eng, proj_root, [], set())
        assert [(r["target"], r["why"]) for r in rows] == [("ADR-002", "no such record"), ("no-topic", "no such topic")], rows
        rel = os.path.join("memory", "domains", "x", "domain", "f.md")
        rows = links.unresolved_links([rel], [clone], eng, proj_root, [], set())
        assert [(r["target"], r["why"], r["in"]) for r in rows] == [
            ("ADR-001", "no such topic", "link"), ("ADR-001", "no such record", "references"),
            ("ADR-003", "no such record", "references"), ("real-topic", "other corpus", "references"),
            ("no-topic", "no such topic", "references")], rows
        # The records that moved to the operator are the fabric's too.
        op = os.path.join(tmp, "op")
        write(os.path.join(op, "docs", "adr", "ADR-003-moved.md"), "# ADR-003 — x\n")
        os.makedirs(os.path.join(op, "memory"))
        with operator(op):
            rel = os.path.join("memory", "f.md")
            write(os.path.join(op, rel), body.replace("## S", "## F"))
            rows = links.unresolved_links([rel], [op], eng, proj_root, [], set())
            assert [r["target"] for r in rows if r["why"] == "no such record"] == ["ADR-001"], rows
            # The fabric's own project slices sit in the fabric repository, whose records include the operator's: ADR-003 resolves
            # there; ADR-001, which no tree here holds, is still missing (the control).
            own = os.path.join(eng, ".agent-fabric", "memory")
            write(os.path.join(own, "p", "solution", "a.md"), body)
            rows = links.unresolved_links(["p/solution/a.md"], [own], eng, own, [], set())
            assert [r["target"] for r in rows if r["why"] == "no such record"] == ["ADR-001"], rows
        # An empty root names no tree: the cwd's docs/adr, which holds ADR-001, is not read for it.
        here = os.getcwd()
        os.chdir(tree)
        try:
            rows = links.unresolved_links(["p/solution/a.md"], [proj_root], eng, "", [], set())
        finally:
            os.chdir(here)
        assert ("ADR-001", "no such record") in [(r["target"], r["why"]) for r in rows], rows


class _Stop(Exception):
    pass


def case_the_drain_report_and_anchor_keeper_read_the_operators_corpus() -> None:
    """assembler/report.py review_horizons and anchorkeep.corpus_of take layout.FABRIC_ROOT, the engine root; with an operator
    exported the field corpus they judge is the operator's memory/, with none it is the engine's. What they hand on is captured
    at the first call that receives the corpus, so nothing past it runs."""
    import types
    import memory_check
    import memory_horizons
    from assembler import anchorkeep, report
    from assembler.core import layout
    saved = (layout.project_memory_root, report.reads_state_path, memory_horizons.load_state,
             memory_horizons.rows_of, memory_check.tree_of)
    seen: dict[str, str] = {}

    def rows_of(corpora, key_of):
        seen["report"] = corpora["f"]
        raise _Stop

    def tree_of(corpus):
        seen["anchorkeep"] = corpus
        raise _Stop
    layout.project_memory_root = lambda project: "/nowhere/" + project
    report.reads_state_path = lambda run: "/nowhere/state.json"
    memory_horizons.load_state = lambda path: ({}, "ok")
    memory_horizons.rows_of = rows_of
    memory_check.tree_of = tree_of
    run = types.SimpleNamespace(project="p", args=types.SimpleNamespace(stamp="2026-11-12T00:00:00Z"))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            op = os.path.join(tmp, "op")
            for want, env in ((os.path.join(op, "memory"), operator(op)), (roots.memory_dir(root=roots.operator_clone(NO_HOME)), unset_operator())):
                with env:
                    for name, call in (("report", lambda: report.review_horizons(run, {})),
                                       ("anchorkeep", lambda: anchorkeep.corpus_of(run, os.path.join(tmp, "elsewhere.md")))):
                        try:
                            call()
                        except _Stop:
                            pass
                        assert os.path.abspath(seen[name]) == want, (name, seen[name], want)
    finally:
        (layout.project_memory_root, report.reads_state_path, memory_horizons.load_state,
         memory_horizons.rows_of, memory_check.tree_of) = saved


def main() -> int:
    cases = [v for k, v in globals().items() if k.startswith("case_")]
    failures = skipped = 0
    for case in cases:
        try:
            case()
            print(f"  ok   {case.__name__}", flush=True)
        except OperatorAbsent as exc:   # before AssertionError's clause: a skip is neither a pass nor a failure
            skipped += 1
            print(skip_line(case.__name__, exc), flush=True)
        except AssertionError as exc:
            failures += 1
            print(f"  FAIL {case.__name__}: {exc}", flush=True)
    print(f"\n{len(cases) - failures - skipped}/{len(cases)} passed" + (f", {skipped} skipped" if skipped else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
