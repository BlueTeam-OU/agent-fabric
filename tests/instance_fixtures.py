"""Instance data a test builds for itself, never the checkout's live files
(agent-fabric ADR-045 §5 rules 2-3): what more than one test needs, kept in
one place. Each fixture holds only what its readers read. The live readers
(OPERATOR, live, live_json, live_glob) are the one way a test reads the
operator's own data, and they fail naming the path when it is absent, except
where the run says the operator's checks run elsewhere (OperatorAbsent)."""
from __future__ import annotations

import glob
import json
import os
import shutil
import sys
import unittest

# The project ids tools/fabric/adr.py reads from projects/registry.json, to
# tell another project's cited ADR ("gzapp's ADR-075") from this one's. The
# decision records name gzapp alone; a record that comes to cite another
# project fails the clean-corpus cases ("cites ADR-NNN, which does not
# exist") until its id is added here. fixture-proj is in no live registry:
# a case cites it, so adr.py reading the live registry fails that case.
ADR_REGISTRY = {"projects": {"agent-fabric": {}, "gzapp": {}, "fixture-proj": {}}}


# Lint judges every registry with projects (ADR-045 §5 rule 5): each names a
# client that clients.json beside it defines. A fixture registry gets this one.
FIXTURE_CLIENT = "fixture-client"


def with_client(doc: dict) -> dict:
    """`doc` with FIXTURE_CLIENT on each project that names no client."""
    projects = doc.get("projects")
    if not isinstance(projects, dict):
        return doc
    return {**doc, "projects": {pid: ({"client": FIXTURE_CLIENT, **e} if isinstance(e, dict) else e)
                                for pid, e in projects.items()}}


def write_clients(directory: str) -> str:
    """<directory>/clients.json defining FIXTURE_CLIENT; its path."""
    return write_json(os.path.join(directory, "clients.json"), {"version": 1, "clients": {FIXTURE_CLIENT: {"settings_repo": "fixture-org/agent-fabric-settings"}}})


def write_registry(directory: str, doc: dict = ADR_REGISTRY) -> str:
    """<directory>/registry.json holding `doc` with a client on each project,
    and the clients.json that defines it; the registry's path."""
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "registry.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(with_client(doc), fh)
    write_clients(directory)
    return path


# A projects registry for the tests that classify secret names or look a
# project's remote up: what secretstore/reserved.py, secrets_sync.py,
# new_agent.py, results.py and commit_class.py read from it, and no more.
# Names are the managed ones the cases assert on (OPENAI_API_KEY, the gzapp
# port offset); fixture-proj is in no live registry, so a reader that took
# the live one finds neither it nor its remote.
SECRETS_REGISTRY = {
    "version": 1,
    "agent_env": {"OPENAI_API_KEY": "a fixture key, one per login",
                  "OPENROUTER_API_KEY": "a fixture key, one per login",
                  "CLAUDE_CODE_OAUTH_TOKEN": "the Claude account's token, a fixture",
                  "FABRIC_CONTROL_SIGNING_KEY": "the operator's signing key, store only"},
    "projects": {
        "gzapp": {"remotes": ["git@github.com:fixture-org/gzapp.git", "https://github.com/fixture-org/gzapp"],
                  "agent_env": {"GZAPP_PORT_OFFSET": "the login stack's port offset"},
                  "plain_env": ["GZAPP_PORT_OFFSET"]},
        "agent-fabric": {"remotes": ["git@github.com:fixture-org/agent-fabric.git",
                                     "https://github.com/fixture-org/agent-fabric"]},
        "fixture-proj": {"remotes": ["git@github.com:fixture-org/fixture-proj.git"]},
    },
}

# A hosts registry: one host, one placed login, the logins' kinds as ADR-044
# reads them (a login `kinds` does not name is an agent).
HOSTS_REGISTRY = {"version": 1, "hosts": {}, "placement": {"fixture-login": "fixture-host"}, "kinds": {}}


# The operator tree the runner named, read once at import: own_instance_tree() pops AGENT_FABRIC_OPERATOR (and _GIT, _REF) for
# the suites that hand a tool a fixture fabric, and a case that checks the operator's own data must still find it.
# The first import is before any such pop (the importer calls it after importing this module).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "fabric"))
import roots as _roots  # noqa: E402

# With no operator exported, the login's clone (move-plan step D): the engine keeps no operator tree to read, and an
# AGENT_FABRIC_ROOT a session exports at another checkout does not move the data under test.
OPERATOR = _roots.operator_root()
# The operator repository and its ref the runner exported (AGENT_FABRIC_OPERATOR_GIT, _REF: the operator repository's CI
# after move-plan step D), read here for the same reason, else None: own_instance_tree() pops them too, and a case
# that reads the live operator's committed data as install does (test_managed_settings' own-HEAD snapshot) must still
# ask the repository the runner named, not fall back to the login's clone.
OPERATOR_GIT = os.environ.get(_roots.ENV_OPERATOR_GIT) or None
OPERATOR_REF = os.environ.get(_roots.ENV_OPERATOR_REF) or None


# Read once at import, as OPERATOR is: a suite may drop AGENT_FABRIC_* from its own environment before a case reads.
# True only with roots.ENV_CHECKS_ELSEWHERE=1 (agent-fabric's CI probes after move-plan step D, and tests/stripped_run.py's ci_env for every file it runs) AND no operator tree at all.
CHECKS_ELSEWHERE = _roots.operator_checks_elsewhere(root=OPERATOR)


class OperatorAbsent(unittest.SkipTest):
    """A live-data read in a run that has no operator by design (CHECKS_ELSEWHERE): the case is skipped, never
    passed. A SkipTest, so unittest counts it as a skip; a hand runner catches it by name (skip_line) before its
    AssertionError or Exception, or the case would read as a failure."""


def skip_line(case: str, exc: OperatorAbsent) -> str:
    """The line a hand runner prints for a case that raised OperatorAbsent."""
    return f"  SKIP {case}: {exc}"


def live(path: str) -> str:
    """`path` (built with a roots helper on OPERATOR) when it exists; else the failure a live-data case needs:
    it names the path and the tree it looked in. A live-data case never passes on a tree without the data.
    The one other answer is OperatorAbsent, where CHECKS_ELSEWHERE: there is no operator tree here by design and
    the operator repository's CI reads the data. It prints the path first, so the run's log names what was
    not read (unittest prints no skip reason unless verbose)."""
    if not os.path.exists(path):
        if CHECKS_ELSEWHERE:
            why = (f"operator data not read: {path} (no operator tree at {OPERATOR!r}; {_roots.ENV_CHECKS_ELSEWHERE}=1: "
                   "the operator repository's CI runs this check)")
            print(f"SKIP {why}", flush=True)
            raise OperatorAbsent(why)
        raise AssertionError(f"operator data not found: {path} (operator tree {OPERATOR!r}; "
                             f"AGENT_FABRIC_OPERATOR names the tree that holds the live instance data)")
    return path


def live_glob(directory: str, pattern: str) -> list[str]:
    """The sorted matches of `pattern` in `directory`, which must exist and match something: a glob that
    matches nothing is a missing tree, not a clean scan."""
    found = sorted(glob.glob(os.path.join(live(directory), pattern)))
    if not found:
        raise AssertionError(f"operator data not found: {os.path.join(directory, pattern)} matches nothing "
                             f"(operator tree {OPERATOR!r})")
    return found


def live_json(path: str):
    with open(live(path), encoding="utf-8") as fh:
        return json.load(fh)


def own_instance_tree() -> None:
    """A test builds the fabric tree it runs a tool on, and that tree holds the
    instance data (ADR-045 rule 3): an AGENT_FABRIC_OPERATOR the runner exports
    outranks the engine tree the tool is handed (tools/fabric/roots.py: AGENT_FABRIC_ROOT,
    --fabric, --root), so the tool would read, and write, the operator's data, not the
    fixture's. AGENT_FABRIC_OPERATOR_GIT (with its _REF) outranks even an operator the
    case names itself: a git reader then asks that repository (roots.reads_operator_repository),
    which is how the operator repository's CI runs these suites after move-plan step D. A
    suite that hands a tool such a tree, or names its own fixture operator, starts without
    all three (tests/test_own_instance_tree.py finds the first kind by scan and holds the
    helper to all three); a case that means an operator sets it itself (tests/test_roots_seam.py
    `operator`). The cases that read the operator's own data on purpose go through live*,
    on OPERATOR (and OPERATOR_GIT, OPERATOR_REF), read above before any pop (test_hosts_registry's
    committed key, test_workingcopy's registry, test_managed_settings' own-HEAD snapshot): they need
    a real operator when one is exported."""
    for name in (_roots.ENV_OPERATOR, _roots.ENV_OPERATOR_GIT, _roots.ENV_OPERATOR_REF):
        os.environ.pop(name, None)


def write_json(path: str, doc: dict) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    return path


def write_secrets_instance(tree: str) -> None:
    """SECRETS_REGISTRY and HOSTS_REGISTRY at their places in an operator
    or fabric tree."""
    write_registry(os.path.join(tree, "projects"), SECRETS_REGISTRY)
    write_json(os.path.join(tree, "runtime", "hosts", "registry.json"), HOSTS_REGISTRY)


class code_tree:
    """The tree a reader takes as the checkout the code is in: each keeps it
    in a module global (provisioning.config, store_enroll, secrets_sync, adr; results
    and commit_class ask roots) or in roots. A fixture stands in for it, so a case reads no live file and
    still tells that tree from the one AGENT_FABRIC_ROOT names. Needs
    tools/fabric on sys.path."""
    def __init__(self, tree: str, *modules, attr: str = "ROOT"):
        self.tree, self.modules, self.attr = tree, modules, attr

    def __enter__(self):
        import roots
        self.saved = [(m, self.attr, getattr(m, self.attr)) for m in self.modules] + [(roots, "_CODE_ROOT", roots._CODE_ROOT)]
        for m, name, _ in self.saved:
            setattr(m, name, self.tree)

    def __exit__(self, *exc):
        for m, name, value in self.saved:
            setattr(m, name, value)


def write_operator_projects(operator: str, projects: dict[str, list[str]]) -> str:
    """An operator tree (AGENT_FABRIC_OPERATOR) whose projects/registry.json
    registers `projects`, each id with its remotes; the tree's path."""
    write_registry(os.path.join(operator, "projects"),
                   {"projects": {pid: {"remotes": remotes} for pid, remotes in projects.items()}})
    return operator


# ADR-045 §5 rule 2's instance data, as paths in a fabric tree: what a test
# that builds a fabric from the checkout (git archive HEAD) takes out before
# writing the fixtures its case needs. The roles (catalogue and roles as
# adapted) and the decision records go whole: rule 2 counts the
# organization's records as instance data, and until §6 splits them from
# the engine's, a test that needs one writes it.
INSTANCE_PATHS = ("projects/registry.json", "runtime/hosts/registry.json", "identities/roles",
                  "identities/keys", "identities/recovery.asc", "identities/personas", "routing/profiles.json", "routing/policies",
                  "memory", "docs/live-checks", "docs/adr")


def strip_instance(tree: str) -> None:
    """Remove the instance data from a fabric tree: operator/ (ADR-045 step B: where it sits since the move), the
    old top-level INSTANCE_PATHS (a shim link there is removed, dangling or not, a real directory of an old-layout
    tree too), policies/*.json and each project's integration/."""
    op = os.path.join(tree, "operator")
    # Every shim link into operator/, found in the tree and not named by a list: a
    # link left behind dangles once operator/ is gone, and a copy of the tree (copytree,
    # snapshot_entries) refuses it. Read before operator/ goes, while it is still there to resolve against.
    op_abs = os.path.realpath(op)
    for here, dirs, files in os.walk(tree):
        if os.path.realpath(here) == op_abs:
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in dirs + files:
            link = os.path.join(here, name)
            if os.path.islink(link):
                # realpath, not the link's own text: a link to a link into operator/ dangles as surely as a direct one.
                target = os.path.realpath(link)
                if target == op_abs or target.startswith(op_abs + os.sep):
                    os.remove(link)
    if os.path.isdir(op) and not os.path.islink(op):
        shutil.rmtree(op)
    for rel in INSTANCE_PATHS:
        p = os.path.join(tree, rel)
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        elif os.path.lexists(p):
            os.remove(p)
    # isdir follows links: a shim left dangling by the removal above is no directory to list.
    if os.path.isdir(os.path.join(tree, "policies")):
        for f in os.listdir(os.path.join(tree, "policies")):
            if f.endswith(".json"):
                os.remove(os.path.join(tree, "policies", f))
    if os.path.isdir(os.path.join(tree, "projects")):
        for proj in os.listdir(os.path.join(tree, "projects")):
            integration = os.path.join(tree, "projects", proj, "integration")
            if os.path.isdir(integration):
                shutil.rmtree(integration)


# A policies/auto-mode.json for a reader of the operator's policy
# (runtime/claude-code/user-settings.py, through tools/fabric/roots.py). The
# Organization text is in no live policy: a reader of the checkout's file
# writes another one.
AUTO_MODE_POLICY = {"environment": {"Organization": "the fixture operator"}, "allow": [], "soft_deny": [], "hard_deny": []}


def write_operator_policy(tmp: str, doc: dict = AUTO_MODE_POLICY) -> str:
    """<tmp>/operator/policies/auto-mode.json holding `doc`; the operator
    tree, for AGENT_FABRIC_OPERATOR."""
    operator = os.path.join(tmp, "operator")
    os.makedirs(os.path.join(operator, "policies"), exist_ok=True)
    with open(os.path.join(operator, "policies", "auto-mode.json"), "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    return operator


# The operator half of routing (the profiles overlay and the review grade):
# the frozen copy in tests/fixtures/routing-distinct, roles and agents empty.
# A test that resolves routing takes the engine's files from the checkout
# and these from here.
ROUTING_OPERATOR_IGNORE = ("profiles.json", "policies")
_ROUTING_FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "routing-distinct")


def write_routing_overlay(routing_dir: str) -> None:
    """Put the fixture profiles.json and policies/ into `routing_dir`, an
    engine routing directory copied with ROUTING_OPERATOR_IGNORE."""
    shutil.copy2(os.path.join(_ROUTING_FIXTURE, "profiles.json"), os.path.join(routing_dir, "profiles.json"))
    shutil.copytree(os.path.join(_ROUTING_FIXTURE, "policies"), os.path.join(routing_dir, "policies"))


def write_gzcoord_integrations(operator: str, projects: dict[str, tuple[str, str]]) -> str:
    """An operator tree (AGENT_FABRIC_OPERATOR) holding each project's
    projects/<id>/integration/gzcoord/config.json with its (relay_url,
    channel); the tree's path. The live ones are the operator's, absent from
    a checkout without its instance data."""
    for pid, (relay_url, channel) in projects.items():
        d = os.path.join(operator, "projects", pid, "integration", "gzcoord")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "config.json"), "w", encoding="utf-8") as fh:
            json.dump({"relay_url": relay_url, "channel": channel}, fh)
    return operator


# The engine's own file every split fixture commits: what tools/fabric/roots.py takes for the engine (ENGINE_MARKER).
ENGINE_MARKER = "tools/fabric/roots.py"


def fixture_git_env() -> dict[str, str]:
    """An environment for a fixture's git: none of the caller's GIT_* or AGENT_FABRIC_* (a hook's GIT_DIR would
    write into the checkout that runs the suite), no user or system config, a fixed author."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "AGENT_FABRIC_"))}
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t",
                "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
    return env


def git_commit(path: str, files: dict[str, str | bytes | None], *, main: bool = True) -> str:
    """Write (None: delete) `files` (path -> content) in the repository at `path`, creating it on main if it is
    none yet, and commit them; with `main` that commit is its origin/main too, as a clone that fetched has it.
    The commit's id."""
    import subprocess
    env = fixture_git_env()

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", path, "-c", "commit.gpgsign=false", *args], check=True, env=env,
                              capture_output=True, text=True).stdout.strip()
    os.makedirs(path, exist_ok=True)
    if not os.path.exists(os.path.join(path, ".git")):
        git("init", "-q", "-b", "main")
    for rel, content in files.items():
        full = os.path.join(path, *rel.split("/"))
        if content is None:
            os.remove(full)
            continue
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(content.encode() if isinstance(content, str) else content)
    git("add", "-A")
    git("commit", "-q", "--allow-empty", "-m", "fixture")
    if main:
        git("update-ref", "refs/remotes/origin/main", "HEAD")
    return git("rev-parse", "HEAD")


def split_fabric(tmp: str, operator_files: dict[str, str | bytes],
                 engine_files: dict[str, str | bytes] | None = None) -> tuple[str, str, str]:
    """The fabric after move-plan step D, in `tmp`: an engine repository that commits ENGINE_MARKER and no
    operator/, and the operator repository with `operator_files` at its root, cloned where provisioning puts it
    in a login's home (roots.operator_clone). (engine, home, clone). Never the live operator: a reader under
    test is pointed at `home` (roots.login_home patched, the seam's `home=`, or AGENT_FABRIC_OPERATOR_GIT)."""
    engine = os.path.join(tmp, "engine")
    git_commit(engine, {ENGINE_MARKER: "# the engine\n", **(engine_files or {})})
    home = os.path.join(tmp, "home")
    clone = os.path.join(home, "projects", "blueteam-fabric")
    git_commit(clone, operator_files)
    return engine, home, clone


def nested_fabric(tmp: str, operator_files: dict[str, str | bytes],
                  engine_files: dict[str, str | bytes] | None = None) -> str:
    """The fabric from move-plan step B until step D, in `tmp`: one repository committing ENGINE_MARKER and
    `operator_files` under operator/. Its path."""
    nested = os.path.join(tmp, "nested")
    git_commit(nested, {ENGINE_MARKER: "# the engine\n", **(engine_files or {}),
                        **{f"operator/{k}": v for k, v in operator_files.items()}})
    return nested


class login_home_at:
    """Within the block, roots.login_home() answers `home`: the password database's answer is the live login's,
    whose operator clone a test must never read."""

    def __init__(self, roots_module, home: str) -> None:
        self.roots, self.home = roots_module, home

    def __enter__(self):
        self.saved = self.roots.login_home
        self.roots.login_home = lambda: self.home
        return self

    def __exit__(self, *exc) -> None:
        self.roots.login_home = self.saved
