#!/usr/bin/env python3
"""Tests for tools/fabric/roots.py: the two roots and every data helper under
the operator root. (A Node twin, runtime/control/roots.mjs, was held to the
same matrix of environments until the Node control plane was deleted.)"""
from __future__ import annotations

import os
import pwd
import sys

ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import roots  # noqa: E402

J = os.path.join
E, O = "/e", "/o"
# The fallback operator since move-plan step D: the clone in the password database's home of this login, which the
# cases name and never read (a helper returns a path).
CLONE = J(pwd.getpwuid(os.getuid()).pw_dir, "projects", "blueteam-fabric")

# (helper, python call, the path under the operator root)
HELPERS = (
    ("roleCatalog", lambda **k: roots.role_catalog(**k), "identities/roles/catalog.json"),
    ("rolesDir", lambda **k: roots.roles_dir(**k), "identities/roles"),
    ("roleDir", lambda **k: roots.role_dir("python-dev", **k), "identities/roles/python-dev"),
    ("localeDir", lambda **k: roots.locale_dir("language-culture", "it", **k), "identities/roles/language-culture/locale/it"),
    ("keysDir", lambda **k: roots.keys_dir(**k), "identities/keys"),
    ("recoveryKey", lambda **k: roots.recovery_key(**k), "identities/recovery.asc"),
    ("projectsRegistry", lambda **k: roots.projects_registry(**k), "projects/registry.json"),
    ("projectsDir", lambda **k: roots.projects_dir(**k), "projects"),
    ("projectIntegration", lambda **k: roots.project_integration("gzapp", "gh", "arm.json", **k), "projects/gzapp/integration/gh/arm.json"),
    ("hostsRegistry", lambda **k: roots.hosts_registry(**k), "runtime/hosts/registry.json"),
    ("policy", lambda **k: roots.policy("hygiene.json", **k), "policies/hygiene.json"),
    ("policiesDir", lambda **k: roots.policies_dir(**k), "policies"),
    ("routingProfiles", lambda **k: roots.routing_profiles(**k), "routing/profiles.json"),
    ("routingPolicy", lambda **k: roots.routing_policy("review-grade.json", **k), "routing/policies/review-grade.json"),
    ("memoryDir", lambda **k: roots.memory_dir("domains", **k), "memory/domains"),
    ("adrDir", lambda **k: roots.adr_dir(**k), "docs/adr"),
)

ENVS = (
    {},
    {"AGENT_FABRIC_ROOT": E},
    {"AGENT_FABRIC_ROOT": ""},
    {"AGENT_FABRIC_OPERATOR": O},
    {"AGENT_FABRIC_OPERATOR": ""},
    {"AGENT_FABRIC_ROOT": E, "AGENT_FABRIC_OPERATOR": O},
    {"AGENT_FABRIC_ROOT": E, "AGENT_FABRIC_OPERATOR": ""},
    {"AGENT_FABRIC_ROOT": "", "AGENT_FABRIC_OPERATOR": O},
    {"AGENT_FABRIC_HOSTS_REGISTRY": "/h/reg.json", "AGENT_FABRIC_OPERATOR": O},
    {"AGENT_FABRIC_HOSTS_REGISTRY": ""},
)


def case_engine_root_is_the_checkout_whatever_is_exported() -> None:
    assert roots.code_root() == ROOT
    assert roots.engine_root() == ROOT
    for value in (E, "", None):
        saved = os.environ.get("AGENT_FABRIC_ROOT")
        if value is None:
            os.environ.pop("AGENT_FABRIC_ROOT", None)
        else:
            os.environ["AGENT_FABRIC_ROOT"] = value
        try:
            assert roots.engine_root() == ROOT, value
        finally:
            if saved is None:
                os.environ.pop("AGENT_FABRIC_ROOT", None)
            else:
                os.environ["AGENT_FABRIC_ROOT"] = saved
    # No environment to hand it: the transition's parameters are gone, so a caller that passes one fails loudly.
    for kwargs in ({"environ": {}}, {"empty_is_set": True}):
        try:
            roots.engine_root(**kwargs)
        except TypeError:
            continue
        raise AssertionError(f"engine_root() took {kwargs}")


def case_operator_root_is_the_logins_clone_unless_exported() -> None:
    assert roots.operator_root({}) == CLONE
    assert roots.operator_root({"AGENT_FABRIC_ROOT": E}) == CLONE, "the engine root never selects the operator"
    assert roots.operator_root({"AGENT_FABRIC_ROOT": ""}) == CLONE
    assert roots.operator_root({"AGENT_FABRIC_OPERATOR": O}) == O
    assert roots.operator_root({"AGENT_FABRIC_OPERATOR": O, "AGENT_FABRIC_ROOT": E}) == O
    assert roots.operator_root({"AGENT_FABRIC_OPERATOR": "", "AGENT_FABRIC_ROOT": E}) == CLONE


def case_the_clones_home_is_the_password_databases_not_the_sessions() -> None:
    saved = os.environ.get("HOME")
    os.environ["HOME"] = "/session-home"
    try:
        assert roots.operator_root({"HOME": "/session-home"}) == CLONE
    finally:
        if saved is None:
            del os.environ["HOME"]
        else:
            os.environ["HOME"] = saved
    real = roots.login_home
    roots.login_home = lambda: "/home/acct"
    try:
        assert roots.operator_root({}) == J("/home/acct", "projects", "blueteam-fabric") == roots.operator_clone("/home/acct")
    finally:
        roots.login_home = real


def case_a_login_with_no_home_names_no_operator() -> None:
    real = roots.pwd.getpwuid

    def none(uid):
        raise KeyError(uid)
    roots.pwd.getpwuid = none
    try:
        try:
            roots.operator_root({})
        except ValueError:
            pass
        else:
            raise AssertionError("a login with no home in the password database answered an operator")
        assert roots.operator_root({"AGENT_FABRIC_OPERATOR": O}) == O, "an exported operator needs no home"
    finally:
        roots.pwd.getpwuid = real


def case_every_helper_is_under_the_operator_root() -> None:
    for name, call, rel in HELPERS:
        if name == "hostsRegistry":
            continue
        assert call(environ={"AGENT_FABRIC_OPERATOR": O, "AGENT_FABRIC_ROOT": E}) == J(O, rel), name
        assert call(environ={"AGENT_FABRIC_ROOT": E}) == J(CLONE, rel), name
        assert call(environ={}) == J(CLONE, rel), name


def case_an_explicit_root_wins_over_both_roots() -> None:
    env = {"AGENT_FABRIC_OPERATOR": O, "AGENT_FABRIC_ROOT": E}
    for name, call, rel in HELPERS:
        if name == "hostsRegistry":
            continue
        assert call(root="/x", environ=env) == J("/x", rel), name


def case_no_helper_takes_an_engine_tree_for_the_operator() -> None:
    # Before step D a handed engine tree selected its operator/; a caller still passing one would read a tree the
    # engine no longer keeps, so the keyword is refused rather than ignored.
    for call in (lambda: roots.policy("x.json", engine="/g"), lambda: roots.operator_root({}, engine="/g"),
                 lambda: roots.hosts_registry(engine="/g"), lambda: roots.memory_dir(engine="/g"),
                 lambda: roots.operator_checks_elsewhere({}, engine="/g")):
        try:
            call()
        except TypeError:
            continue
        raise AssertionError("a helper took engine=")


def case_no_reader_takes_a_tree_it_would_ignore() -> None:
    # The same rule for the readers above roots: a parameter that selected the operator's tree before step D, and that
    # nothing reads since, is gone, so a caller still passing one is refused rather than served the login's clone.
    import fleet
    import launch  # noqa: F401 — loads the fabric_launcher package
    from fabric_launcher import holder
    import lint
    import routing
    import status
    from assembler import links
    from control import account_switch
    from github import trial_merge
    from lint_rules import docs, shape
    from provisioning import persist_host_settings as phs
    from secretstore import reserved
    calls = {
        "reserved.registry_agent_env(engine=)": lambda: reserved.registry_agent_env(None, "/g"),
        "reserved.reserved(engine=)": lambda: reserved.reserved("X", None, "/g"),
        "fleet.load_registry(root)": lambda: fleet.load_registry("/g"),
        "fleet.load_placements(root)": lambda: fleet.load_placements("/g"),
        "fleet.ssh_hosts(root)": lambda: fleet.ssh_hosts("/g"),
        "links._is_field(path, fabric_root)": lambda: links._is_field("/p", "/g"),
        "links.unresolved_sections(files, bases, fabric_root, project_root)": lambda: links.unresolved_sections([], [], "/g", "/p"),
        "account_switch._policy_file(root)": lambda: account_switch._policy_file("/g"),
        "trial_merge.project_trial_config(top, fabric)": lambda: trial_merge.project_trial_config("/t", "/g"),
        "holder.policy(fabric_root, role)": lambda: holder.policy("/g", "r"),
        "holder._locale_path(fabric_root, tag)": lambda: holder._locale_path("/g", "en"),
        "holder.read(fabric_root, ...)": lambda: holder.read("/g", "a", "r", "/s"),
        "holder.resolve_locale(fabric_root, ...)": lambda: holder.resolve_locale("/g", "/s", False),
        "lint._catalog_roles(root)": lambda: lint._catalog_roles("/g"),
        "lint.OperatorRules(root)": lambda: lint.OperatorRules("/g"),
        "docs.client_findings(root)": lambda: docs.client_findings("/g"),
        "docs._registry_projects(root)": lambda: docs._registry_projects("/g"),
        "docs.project_rename_findings(root)": lambda: docs.project_rename_findings("/g"),
        "docs.declared_programs(root)": lambda: docs.declared_programs("/g"),
        "docs.settings_repo_findings(root)": lambda: docs.settings_repo_findings("/g"),
        "docs.key_lineage_findings(root)": lambda: docs.key_lineage_findings("/g"),
        "shape.candidate_role_findings(root, ...)": lambda: shape.candidate_role_findings("/g", None, {}),
        "routing.load_review_grade(root)": lambda: routing.load_review_grade("/g"),
        "routing.load_profiles(root)": lambda: routing.load_profiles("/g"),
        "routing.layers(..., root)": lambda: routing.layers(None, None, None, "/g"),
        "routing.review_grade_ok(model, root, provider)": lambda: routing.review_grade_ok("m", "/g", "anthropic"),
        "routing.operator_checks_elsewhere(root)": lambda: routing.operator_checks_elsewhere("/g"),
        "status.placement_of(ctx, root, environ)": lambda: status.placement_of({}, "/g", {}),
        "fleet.agent_count(ctx)": lambda: fleet.agent_count(None),
    }
    took = []
    for name, call in calls.items():
        try:
            call()
        except TypeError:
            continue
        except (Exception, SystemExit):  # noqa: BLE001 — a call that got past its arguments took the tree
            pass
        took.append(name)
    assert not took, f"took a tree it would ignore: {took}"
    # The root-run readers' `root` is no such parameter: it names the checkout whose clone beside it they read.
    assert phs.host_entry.__code__.co_varnames[:3] == ("env", "root", "host")


def case_the_hosts_registry_override_outranks_the_tree() -> None:
    assert roots.hosts_registry(environ={"AGENT_FABRIC_HOSTS_REGISTRY": "/h/r.json", "AGENT_FABRIC_OPERATOR": O}) == "/h/r.json"
    assert roots.hosts_registry(root="/x", environ={"AGENT_FABRIC_HOSTS_REGISTRY": "/h/r.json"}) == "/h/r.json"
    assert roots.hosts_registry(environ={"AGENT_FABRIC_HOSTS_REGISTRY": "", "AGENT_FABRIC_OPERATOR": O}) == J(O, "runtime/hosts/registry.json")
    assert roots.hosts_registry(environ={"AGENT_FABRIC_HOSTS_REGISTRY": ""}, empty_is_set=True) == ""


def case_the_environment_read_is_the_one_given_not_the_process_s() -> None:
    saved = os.environ.get("AGENT_FABRIC_OPERATOR")
    os.environ["AGENT_FABRIC_OPERATOR"] = "/process"
    try:
        assert roots.operator_root({}) == CLONE
        assert roots.policy("x.json", environ={}) == J(CLONE, "policies", "x.json")
        assert roots.policy("x.json") == "/process/policies/x.json"
    finally:
        if saved is None:
            del os.environ["AGENT_FABRIC_OPERATOR"]
        else:
            os.environ["AGENT_FABRIC_OPERATOR"] = saved


def case_live_checks_dir_is_python_only_and_follows_the_operator_root() -> None:
    assert roots.live_checks_dir(environ={"AGENT_FABRIC_OPERATOR": O, "AGENT_FABRIC_ROOT": E}) == J(O, "docs", "live-checks")
    assert roots.live_checks_dir(environ={"AGENT_FABRIC_ROOT": E}) == J(CLONE, "docs", "live-checks")
    assert roots.live_checks_dir(root="/x", environ={"AGENT_FABRIC_OPERATOR": O}) == J("/x", "docs", "live-checks")


def case_the_engine_adr_dir_is_the_engines_whatever_the_operator_is() -> None:
    assert roots.engine_adr_dir() == J(ROOT, "docs", "adr")
    assert roots.engine_adr_dir(engine=E) == J(E, "docs", "adr")
    try:
        roots.engine_adr_dir(environ={})
    except TypeError:
        pass
    else:
        raise AssertionError("engine_adr_dir() took an environment")
    # the operator's records are still adr_dir()'s, so the two lookups name two trees when an operator is exported
    assert roots.adr_dir(environ={"AGENT_FABRIC_OPERATOR": O}) != roots.engine_adr_dir()


def case_checkout_root_is_the_exported_root_else_the_accounts_clone() -> None:
    home = "/home/acct"
    clone = J(home, "projects", "agent-fabric")
    assert roots.checkout_root(home, {}) == clone == roots.account_clone(home)
    assert roots.account_clone(home, "bin", "fabric-role") == J(clone, "bin", "fabric-role")
    assert roots.checkout_root(home, {"AGENT_FABRIC_ROOT": E}) == E
    assert roots.checkout_root(home, {"AGENT_FABRIC_ROOT": ""}) == clone, "empty is unset, as the `or` readers took it"
    assert roots.checkout_root(home, {"AGENT_FABRIC_ROOT": ""}, empty_is_set=True) == "", "the `??` readers: empty is set"
    assert roots.checkout_root(home, {"AGENT_FABRIC_OPERATOR": O}) == clone, "the operator root never answers for the checkout"
    saved = os.environ.get("AGENT_FABRIC_ROOT")
    os.environ["AGENT_FABRIC_ROOT"] = "/process"
    try:
        assert roots.checkout_root(home) == "/process"
        assert roots.checkout_root(home, {}) == clone
    finally:
        if saved is None:
            del os.environ["AGENT_FABRIC_ROOT"]
        else:
            os.environ["AGENT_FABRIC_ROOT"] = saved


# The §1 items of docs/split/move-plan.md, spelled as a reader of the working tree reaches them.
MOVE_LIST = (
    ("identities", "roles", "catalog.json"), ("identities", "roles", "python-dev", "charter.md"),
    ("identities", "personas", "surnames.json"), ("identities", "keys", "lineage.json"),
    ("identities", "agents", "README.md"), ("identities", "recovery.asc"),
    ("projects", "registry.json"), ("projects", "clients.json"), ("projects", "gzapp", "integration", "x"),
    ("runtime", "hosts", "registry.json"),
    *(("policies", f"{n}.json") for n in ("arming", "authority", "auto-mode", "handoff-grants", "host-load", "hygiene", "signing")),
    ("routing", "profiles.json"), ("routing", "policies", "review-grade.json"),
    ("memory", "domains", "x"), ("memory", "shared", "x"), ("memory", "agents", "x"),
    ("docs", "live-checks", "x"), ("docs", "legal", "x"),
)


def case_git_path_answers_every_path_behind_a_committed_shim() -> None:
    # The move list is prose-shaped; the shims step B left in the index are what a
    # git-object reader actually meets. docs/legal was a shim the list missed (j1068),
    # so the list is held against the index rather than against a copy of it.
    import subprocess
    r = subprocess.run(["git", "-C", ROOT, "ls-files", "-s", "-z"], capture_output=True, text=True, check=False)
    if r.returncode != 0:
        return  # not a checkout (an exported tree): nothing to hold the list against
    entries = [e.split("\t", 1) for e in r.stdout.split("\0") if "\t" in e]
    shims = {path for meta, path in entries if meta.split()[0] == "120000" and not path.startswith("operator/")}
    stored = [path[len("operator/"):] for _, path in entries if path.startswith("operator/")]
    behind = [p for p in stored if any(p == s or p.startswith(s + "/") for s in shims)]
    if not behind:
        return  # a tree laid out as before step B
    missed = []
    for path in behind:
        try:
            roots.git_path(*path.split("/"), base=E, environ={})
        except ValueError:
            missed.append(path)
    assert not missed, f"behind a shim but not on roots._MOVING: {sorted(missed)[:5]}"


def case_git_path_is_the_operator_directory_when_none_is_exported() -> None:
    for env in ({}, {"AGENT_FABRIC_OPERATOR": ""}):
        for parts in MOVE_LIST:
            assert roots.git_path(*parts, base=E, environ=env) == "operator/" + "/".join(parts), (env, parts)


def case_git_path_is_the_old_layout_for_an_operator_that_is_the_base() -> None:
    # a fixture tree laid out as before step B: the exported operator is the base itself
    for env in ({"AGENT_FABRIC_OPERATOR": E}, {"AGENT_FABRIC_OPERATOR": E + "/."}):
        for parts in MOVE_LIST:
            assert roots.git_path(*parts, base=E, environ=env) == "/".join(parts), (env, parts)


def case_git_path_names_the_operator_directory_under_the_base() -> None:
    for parts in MOVE_LIST:
        assert roots.git_path(*parts, base=E, environ={"AGENT_FABRIC_OPERATOR": E + "/operator"}) == "operator/" + "/".join(parts), parts
    assert roots.operator_prefix(E, {"AGENT_FABRIC_OPERATOR": E + "/a/b/"}) == "a/b/"
    assert roots.operator_prefix(E, {"AGENT_FABRIC_OPERATOR": E + "/a/../c"}) == "c/"


def case_git_path_refuses_what_it_cannot_name() -> None:
    def refused(*parts: str, env: dict | None = None) -> None:
        try:
            roots.git_path(*parts, base=E, environ=env or {})
        except ValueError:
            return
        raise AssertionError(f"answered for {parts} under {env}")

    for outside in (O, "/", E + "/..", "/ee"):  # /ee shares E's text prefix and is not under it
        refused("policies", "authority.json", env={"AGENT_FABRIC_OPERATOR": outside})
    refused("tools", "fabric", "roots.py")                  # engine paths never move
    refused("projects", "schemas", "project.schema.json")   # engine shapes sit beside the project directories
    refused("projects", "schemas")
    refused("projects")
    refused("policies", "schema.json")                      # policies/ is the engine's but for the six
    refused()
    refused("identities", "keys/lineage.json")             # parts, not a joined path
    refused("identities", "..", "x")
    refused("")
    # positive control for the projects/ refusals: a project directory is answered.
    assert roots.git_path("projects", "gzapp", "integration", base=E, environ={}) == "operator/projects/gzapp/integration"
    # positive control for the refusals above: the same call is answered inside the base.
    assert roots.git_path("policies", "authority.json", base=E, environ={"AGENT_FABRIC_OPERATOR": E + "/o"}) == "o/policies/authority.json"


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
