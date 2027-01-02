#!/usr/bin/env python3
"""tools/fabric/roots.py — the engine root, the operator root, and where
instance data lives under the latter.

agent-fabric is being split into a public ENGINE (code, tests, the
schemas, the default dictionary) and a private OPERATOR repository (what
describes one fleet: roles, registries, policies, routing overlays,
memory, decisions, keys). Since move-plan step D the operator's files are
a repository of their own, cloned beside the engine; this module is the
one place that knows which is which, so a reader of instance data asks it.

    engine_root()    the checkout this file is in, never the environment
                     (ADR-045 §5 rule 1, A 2026-12-31: the transition that
                     honoured AGENT_FABRIC_ROOT here ended after move-plan
                     step D). A fixture that needs another engine tree runs
                     a copy of the code from that tree, or passes a
                     helper's explicit engine; an instance fixture exports
                     AGENT_FABRIC_OPERATOR.
    code_root()      the same checkout. Kept as a name of its own for the
                     readers that always took their own tree (results,
                     usage, new_agent, resume, fresh, ...).
    checkout_root()  AGENT_FABRIC_ROOT, else <home>/projects/agent-fabric: the account's clone, for the control
                     plane's readers that answer for the account and not for the tree their code was loaded from.
    operator_root()  AGENT_FABRIC_OPERATOR when set and non-empty, else
                     <home>/projects/blueteam-fabric, the clone of the login
                     the process runs as, its home from the password database
                     (step D of docs/split/move-plan.md). No engine tree selects it.
    checkout_operator(engine)
                     the same variable, else the clone beside `engine`: for a
                     root-run or host-provisioning reader, which has no login's
                     clone to ask (sudo runs it as root).

Every helper below takes `environ` (a mapping, default os.environ: the
launcher reads the environment of the session it builds, not its own),
and `root` (an explicit operator tree, which wins over everything: a tool's
--root names the tree it means). A helper never creates
or reads anything; it returns a path (operator_root() asks the password
database for the login's home). The exceptions are operator_git(),
which asks git whether a commit holds the operator's tree: what a git-object
reader reads depends on the commit, not on any tree on disk;
managed_install_line(), which asks the engine's commit the same to name
the install command a message prints, never reading the operator's
repository; and operator_checks_elsewhere(), which asks whether the operator
tree is a directory where the run's marker says the operator's checks run
elsewhere. A missing root is a path that does not exist, not a fallback to
another tree.

The instance data (the lists are the owner's, 2026-10-07):
    identities/roles/catalog.json, identities/roles/<role>/
    identities/personas/
    identities/keys/, identities/recovery.asc
    projects/registry.json, projects/clients.json, projects/<id>/integration/
    runtime/hosts/registry.json   (AGENT_FABRIC_HOSTS_REGISTRY overrides)
    policies/{arming,authority,auto-mode,host-load,hygiene,signing}.json
                                  (the nine engine exception lists are not
                                  instance data: docs/split/move-plan.md §1)
    routing/profiles.json         (the overlays; capabilities stay engine)
    routing/policies/
    memory/{domains,shared,agents}/
    docs/adr/                     (the organisational records; the engine's
                                  stay: engine_adr_dir)
    docs/live-checks/
"""
from __future__ import annotations

import os
import pwd
import subprocess
import time
from collections.abc import Mapping
from typing import NamedTuple

ENV_ENGINE = "AGENT_FABRIC_ROOT"
ENV_OPERATOR = "AGENT_FABRIC_OPERATOR"
ENV_HOSTS_REGISTRY = "AGENT_FABRIC_HOSTS_REGISTRY"
# The operator repository named as git objects (CI's deploy-key checkout of its main), and the ref read there.
ENV_OPERATOR_GIT = "AGENT_FABRIC_OPERATOR_GIT"
ENV_OPERATOR_REF = "AGENT_FABRIC_OPERATOR_REF"
OPERATOR_REF = "origin/main"
# Set to "1" by two things: agent-fabric's CI probes (ci.yml, stripped-nightly.yml), once origin/main or the head under
# test keeps no operator tree (move-plan step D, its own pull request included), and tests/stripped_run.py for each file
# it runs on its operator-less copy. Either way this run
# has no operator by design, and the checks that read operator data run in the operator repository's CI against the
# engine at its engine-ref (ADR-045, the owner's choice A of 2026-12-12). operator_checks_elsewhere() is its one reader.
ENV_CHECKS_ELSEWHERE = "AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE"
# The engine's own code at a fixed path: what agent-fabric keeps after move-plan step D, when it holds no operator
# tree, and what the operator repository and no managed project carries.
ENGINE_MARKER = "tools/fabric/roots.py"
# policies/authority.json at a tree's top: the layout main had before step B, files at their old place.
PRE_MOVE_MARKER = "policies/authority.json"
# What a git hook or a suite exports that would point a git call at another repository than the one named.
REPO_POINTING = ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")

# tools/fabric/roots.py -> the checkout. Real path: the commands are links
# in ~/.local/bin, and a link's directory is not the checkout's.
_CODE_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))


def _env(environ: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if environ is None else environ


def code_root() -> str:
    return _CODE_ROOT


def engine_root() -> str:
    # No `environ`: in production AGENT_FABRIC_ROOT named this same checkout, and anywhere else it let a variable
    # choose which engine's data the running code read. The account-level readers that still take the variable
    # are checkout_root() and sibling_checkout(): they answer for the account, not for this code.
    return _CODE_ROOT


def account_clone(home: str, *parts: str) -> str:
    """<home>/projects/agent-fabric[/parts]: where provisioning clones the fabric into an ACCOUNT's home. A place in
    a home directory, not a tree to choose among: `home` is the account's, never the session's environment."""
    return os.path.join(home, "projects", "agent-fabric", *parts)


def operator_clone(home: str, *parts: str) -> str:
    """<home>/projects/blueteam-fabric[/parts]: where provisioning clones the operator repository into an ACCOUNT's
    home (operator_checkout.OPERATOR_DIR; ADR-045 §6). After docs/split/move-plan.md step D the engine keeps no
    operator tree, and a reader of the operator's committed data on this account reads this clone's git objects.
    As for account_clone, `home` is the account's, never the session's environment."""
    return os.path.join(home, "projects", "blueteam-fabric", *parts)


def operator_beside(engine: str) -> str:
    """The operator's clone beside an engine checkout, <dirname(engine)>/blueteam-fabric, where provisioning places
    the two (account_clone, operator_clone). For a reader that must take the operator from its own code's checkout
    and never from the environment (the git hooks' owner role): the place, as `<engine>/operator` was before
    move-plan step D. On an account it is operator_clone(login_home())."""
    return os.path.join(os.path.dirname(os.path.abspath(engine)), os.path.basename(operator_clone("")))


def checkout_operator(engine: str, environ: Mapping[str, str] | None = None) -> str:
    """AGENT_FABRIC_OPERATOR when set and non-empty, else operator_beside(engine): the operator of a reader that runs
    from an engine checkout with no login of its own to ask. `sudo` resets the environment and runs as root, whose
    home holds no clone (fabric-host persist's persist_host_settings.py and install_cpu_shims.py, ssh_host.py
    provision), and a host's provisioning worker runs from the checkout the hosts registry names, which may sit
    outside ~/projects, with the clone bootstrap and upgrade put beside it. `engine` is the checkout the reader's own
    file is in, never AGENT_FABRIC_ROOT; the variable stays first for a test, as it was before move-plan step D."""
    return _env(environ).get(ENV_OPERATOR) or operator_beside(engine)


def sibling_checkout(working_copy: str, environ: Mapping[str, str] | None = None) -> str:
    """AGENT_FABRIC_ROOT when exported (non-empty), else the fabric checkout beside a working copy
    (<working copy>/../agent-fabric): the workspace's layout, for a tool that runs inside a project and has no
    code of the fabric's own to ask."""
    return _env(environ).get(ENV_ENGINE) or os.path.join(working_copy, "..", "agent-fabric")


def checkout_root(home: str, environ: Mapping[str, str] | None = None, *, empty_is_set: bool = False) -> str:
    """The fabric checkout a control-plane account runs on: AGENT_FABRIC_ROOT when exported, else the clone
    provisioning puts at <home>/projects/agent-fabric. Not engine_root(): that is always the checkout this
    file is in, and the control plane's readers (agentd, the control ops, fabric-ctl) answer for the ACCOUNT's
    checkout whatever tree their own code was loaded from. Empty counts as unset, except for the readers that took
    the variable by `??` (`empty_is_set`): there it names a root that does not exist, and says so."""
    value = _env(environ).get(ENV_ENGINE)
    if value is None or (value == "" and not empty_is_set):
        return account_clone(home)
    return value


def operator_root(environ: Mapping[str, str] | None = None) -> str:
    """AGENT_FABRIC_OPERATOR when set and non-empty, else the operator clone of the login this process runs as,
    operator_clone(login_home()) (move-plan step D). Never a tree inside the engine: the engine keeps none, and a
    fixture or a tool handed an engine tree names its operator by the variable or a helper's `root`. A clone that
    is not there is still this path, which its reader reports missing. ValueError when the login has no home in the
    password database: there is no clone to name, and the session's $HOME is not asked."""
    value = _env(environ).get(ENV_OPERATOR)
    if value:
        return value
    return operator_clone(login_home())


def operator_named(environ: Mapping[str, str] | None = None) -> bool:
    """Whether operator_root() is the exported AGENT_FABRIC_OPERATOR, not the
    login's clone it falls back on: for a reader that holds a named operator to
    more than a tree it merely fell back on (ban_unsigned_commits, CI's gate)."""
    return bool(_env(environ).get(ENV_OPERATOR))


def operator_checks_elsewhere(environ: Mapping[str, str] | None = None, *, root: str | None = None) -> bool:
    """Whether a check that reads operator data is to say it was skipped rather than run or fail: the marker
    (ENV_CHECKS_ELSEWHERE) is exactly "1" AND the operator tree (`root`, else operator_root()) is no directory.
    Keyed on the tree, never on one file: with an operator present, a file it lacks is still the check's failure,
    marker or not; with no marker, an absent operator is still the loud failure it was. An exported
    AGENT_FABRIC_OPERATOR that does not exist counts as absent here, unlike reads_operator_repository(): this asks
    whether there is a tree to read, not which repository a git reader asks. The one helper besides operator_git
    that looks at the disk."""
    if _env(environ).get(ENV_CHECKS_ELSEWHERE) != "1":
        return False
    return not os.path.isdir(operator_root(environ) if root is None else root)


def _under(root: str | None, environ: Mapping[str, str] | None, *parts: str) -> str:
    return os.path.join(operator_root(environ) if root is None else root, *parts)


def role_catalog(root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "identities", "roles", "catalog.json")


def personas(name: str, root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    """identities/personas/<name>: the surname list and the claims (agent-fabric ADR-056), the operator's data."""
    return _under(root, environ, "identities", "personas", name)


def roles_dir(root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "identities", "roles")


def role_dir(role: str, root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "identities", "roles", role)


def locale_dir(role: str, suffix: str, root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "identities", "roles", role, "locale", suffix)


def keys_dir(root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "identities", "keys")


def recovery_key(root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "identities", "recovery.asc")


def projects_registry(root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "projects", "registry.json")


def clients_registry(root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "projects", "clients.json")


def projects_dir(root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "projects")


def project_integration(project: str, *parts: str, root: str | None = None,
                        environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "projects", project, "integration", *parts)


def project_memory(project: str, *parts: str, root: str | None = None,
                   environ: Mapping[str, str] | None = None) -> str:
    """A project's memory corpus when its registry entry keeps it in the operator (agent-fabric ADR-075)."""
    return _under(root, environ, "projects", project, "memory", *parts)


def hosts_registry(root: str | None = None, environ: Mapping[str, str] | None = None,
                   *, empty_is_set: bool = False) -> str:
    """AGENT_FABRIC_HOSTS_REGISTRY (a test, a one-off fleet) outranks the
    tree; an explicit `root` outranks neither: a tool handed a root and
    an exported registry has always read the registry. Set but empty is
    unset, except for the control plane's Node readers, which took `??`:
    there it names a registry that does not exist, and says so."""
    override = _env(environ).get(ENV_HOSTS_REGISTRY)
    if override or (override is not None and empty_is_set):
        return override
    return _under(root, environ, "runtime", "hosts", "registry.json")


def policy(name: str, root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "policies", name)


def policies_dir(root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "policies")


def routing_profiles(root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "routing", "profiles.json")


def routing_policy(name: str, root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "routing", "policies", name)


def memory_dir(*parts: str, root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "memory", *parts)


def adr_dir(root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "docs", "adr")


def engine_adr_dir(engine: str | None = None) -> str:
    """The engine's own decision records, which stay when the organisational ones move (move-plan §1). Never the
    operator's: `fabric-adr lookup` reads this and adr_dir() both. `engine` names another engine tree (a tool's
    --root, a fixture); without it, this code's own."""
    return os.path.join(engine_root() if engine is None else engine, "docs", "adr")


def live_checks_dir(root: str | None = None, environ: Mapping[str, str] | None = None) -> str:
    return _under(root, environ, "docs", "live-checks")


# What leaves for the operator repository (docs/split/move-plan.md §1), as the
# leading path parts of each item. A reader of git objects (`git show
# <rev>:<path>`, cat-file, archive) cannot follow a symlink shim, so it asks
# for the path as the repository stores it. Engine paths are refused rather
# than answered: a reader that asked for one would be told the operator's
# prefix for a file that never moves.
# handoff-grants (ADR-076) was born in the operator repository after step D: it
# moved nowhere, so no step B shim and no step C filter names it, only this list.
_POLICY_FILES = ("arming", "authority", "auto-mode", "handoff-grants", "host-load", "hygiene", "signing")
_MOVING = (
    ("identities", "roles"), ("identities", "personas"), ("identities", "keys"),
    ("identities", "agents", "README.md"), ("identities", "recovery.asc"),
    ("projects", "registry.json"), ("projects", "clients.json"), ("runtime", "hosts", "registry.json"),
    *(("policies", f"{name}.json") for name in _POLICY_FILES),
    # The forge keys signing.json lists sit beside it: the list and the keys it
    # names are one trust decision, so they live in one repository (precondition 5).
    ("policies", "forge-keys"),
    ("routing", "profiles.json"), ("routing", "policies"),
    ("memory", "domains"), ("memory", "shared"), ("memory", "agents"),
    ("docs", "live-checks"), ("docs", "legal"),
)


def operator_prefix(base: str, environ: Mapping[str, str] | None = None) -> str:
    """The operator's tree relative to `base`, with a trailing "/", or "" when
    it is `base` itself (AGENT_FABRIC_OPERATOR equal to it: a fixture tree laid
    out as the old layout). Unset or empty it is `operator/`: where an engine
    commit from move-plan step B to step D keeps the operator, which is what a
    reader of the engine's history asks with environ={} (operator_git's layout
    probe, the decision records' pathspecs). It is not where operator_root()
    falls back since step D: that clone is a repository of its own, read through
    operator_git(). An operator outside `base` has no
    repository-relative path there: ValueError, never a guess."""
    value = _env(environ).get(ENV_OPERATOR)
    if not value:
        return "operator/"
    # realpath on both: the repository's toplevel is what git reports, and
    # the operator may be exported through a differently spelled link to it.
    rel = os.path.relpath(os.path.realpath(value), os.path.realpath(base))
    if rel == os.curdir:
        return ""
    if rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.isabs(rel):
        raise ValueError(f"{ENV_OPERATOR} {value!r} is not under {base!r}: no repository-relative path")
    return rel.replace(os.sep, "/") + "/"


def _moving(parts: tuple[str, ...]) -> str:
    """`parts` joined with "/", ValueError for a path that is not an item of the move list."""
    if not parts or any(not p or p in (os.curdir, os.pardir) or "/" in p for p in parts):
        raise ValueError(f"not a path of the move list: {parts!r}")
    # projects/<id>/ moves; projects/schemas/ is the engine's shape of a project.
    project_dir = parts[0] == "projects" and len(parts) > 1 and parts[1] not in ("schemas", "registry.json", "clients.json")
    if not project_dir and not any(parts[:len(item)] == item for item in _MOVING):
        raise ValueError(f"{'/'.join(parts)} is not on the move list: it stays in the engine")
    return "/".join(parts)


def git_path(*parts: str, base: str, environ: Mapping[str, str] | None = None) -> str:
    """The path of a move-list item as `git show <rev>:<path>` in the
    repository at `base` spells it: the operator prefix, then `parts`.
    ValueError for a path that is not an item of the move list.

    It assumes the repository at `base` holds the operator's tree, which is
    true only until move-plan step D: a reader of a committed file asks
    operator_git() instead, which also answers when the operator is a
    repository of its own."""
    return operator_prefix(base, environ) + _moving(parts)


class OperatorGit(NamedTuple):
    """Where the operator's committed data is read as git objects: `git -C <git_dir> show <ref>:<prefix><path>`.
    `foreign` says git_dir is the operator's own repository, not the one the caller asked about: read it with
    env(), so a hook's GIT_DIR cannot answer for it."""
    git_dir: str
    ref: str
    prefix: str
    foreign: bool

    def path(self, *parts: str) -> str:
        """A move-list item as this repository stores it; ValueError for a path that stays in the engine."""
        return self.prefix + _moving(parts)

    def env(self) -> dict[str, str] | None:
        """The environment for a git call on git_dir: None (inherit) for the repository asked about; for the
        operator's own, none of the variables that point git elsewhere, no prompt, and a ceiling above it, so a
        directory that is no repository is said rather than answered by a checkout around it."""
        if not self.foreign:
            return None
        env = {k: v for k, v in os.environ.items() if k not in REPO_POINTING}
        env["GIT_CEILING_DIRECTORIES"] = os.path.dirname(os.path.abspath(self.git_dir))
        env["GIT_TERMINAL_PROMPT"] = "0"
        return env


def login_home() -> str:
    """The home directory of the login this process runs as, from the password database: never $HOME, which
    a session sets. ValueError when the login has none."""
    try:
        return pwd.getpwuid(os.getuid()).pw_dir
    except KeyError:
        raise ValueError("this login has no home directory in the password database") from None


def _git_probe(top: str, spec: str, timeout: float) -> bool:
    """Whether git at `top` holds `spec`; False when git cannot run. subprocess.TimeoutExpired is raised, for a
    caller with a budget to tell "no" from "no answer in time"."""
    # None of the variables that point git elsewhere: a hook's or a linked worktree's GIT_DIR would otherwise
    # answer for another repository than `top`, and the layout read would not be top's.
    env = {k: v for k, v in os.environ.items() if k not in REPO_POINTING}
    try:
        return subprocess.run(["git", "-C", top, "cat-file", "-e", spec], capture_output=True,
                              timeout=timeout, check=False, env=env).returncode == 0
    except OSError:
        return False


def _git_has(top: str, spec: str) -> bool:
    try:
        return _git_probe(top, spec, 60)
    except subprocess.SubprocessError:
        return False


def operator_repository(environ: Mapping[str, str] | None = None, *, home: str | None = None) -> OperatorGit:
    """The operator's own repository, wherever an engine stands: the checkout AGENT_FABRIC_OPERATOR_GIT names,
    else the login's clone (operator_clone(<home>), `home` standing in for login_home()), at
    AGENT_FABRIC_OPERATOR_REF else origin/main, its paths at its root. For a reader handed no engine to ask, or
    the operator/ of an engine checkout that keeps none (reads_operator_repository); operator_git answers the
    same for an engine commit that keeps no operator tree."""
    env = _env(environ)
    named = env.get(ENV_OPERATOR_GIT)
    where = os.path.abspath(named) if named else operator_clone(login_home() if home is None else home)
    return OperatorGit(where, env.get(ENV_OPERATOR_REF) or OPERATOR_REF, "", True)


def reads_operator_repository(root: str, environ: Mapping[str, str] | None = None) -> bool:
    """Whether a reader handed the operator `root` reads operator_repository() instead: AGENT_FABRIC_OPERATOR_GIT
    is named (CI's checkout), or no AGENT_FABRIC_OPERATOR names it and `root` is the login's clone
    (operator_root()'s fallback since move-plan step D), or <engine>/operator, absent, of an engine checkout that is
    there (holds ENGINE_MARKER): an engine whose tree lacks operator/, a caller still handed that path. An exported operator that does not exist is not that case: the reader's git says so, and the login's
    clone never stands in for the tree it names. Nor is a root missing for another reason, an AGENT_FABRIC_ROOT
    naming a directory that is not there, or empty: ValueError, said, never read as "after step D", where the
    login's clone would answer for an engine nobody has."""
    env = _env(environ)
    if env.get(ENV_OPERATOR_GIT):
        return True
    if env.get(ENV_OPERATOR):
        return False
    # The login's clone, operator_root()'s own fallback since step D, there or not: it is the operator repository
    # operator_repository() names, read at its main, and a clone that is missing is said by its reader.
    if root and os.path.abspath(root) == os.path.abspath(operator_root(env)):
        return True
    if root and os.path.exists(root):
        return False
    if not root:
        raise ValueError("no operator root to read: the engine root is empty (AGENT_FABRIC_ROOT set to nothing?)")
    # Before abspath: "" would be the working directory, which could be an engine.
    engine, leaf = os.path.split(os.path.abspath(root))
    if leaf == "operator" and os.path.isfile(os.path.join(engine, ENGINE_MARKER)):
        return True
    raise ValueError(f"{root} does not exist and is not the operator/ of an engine checkout "
                     f"(AGENT_FABRIC_ROOT naming a directory that is not there?)")


def operator_git(top: str, ref: str, environ: Mapping[str, str] | None = None, *,
                 home: str | None = None) -> OperatorGit:
    """Where a reader of the operator's COMMITTED data reads it, for a reader that would have read
    `<ref>:<git_path(...)>` in the repository at `top` (its toplevel, the engine's in production). The one
    helper here that asks git: whether `ref` holds the operator's tree decides which repository is read, and
    only the commit can say (a symlink shim, a working tree, an exported variable cannot). In order:

      AGENT_FABRIC_OPERATOR_GIT set (CI's checkout of the operator's main): that repository, at
      AGENT_FABRIC_OPERATOR_REF else origin/main, its paths at its root ("").

      AGENT_FABRIC_OPERATOR set: as git_path always answered, `top` at `ref` under the operator's prefix there
      ("" when it is `top`), and ValueError when it is outside `top` (refused, never guessed).

      neither, and `top` at `ref` holds operator/ (move-plan steps B to D), or `ref` does not resolve there
      (the caller's own read then says so, as it did): `top`, `ref`, "operator/".

      neither, and `top` at `ref` is no engine (no ENGINE_MARKER: the operator repository itself, a fixture of
      it) or keeps the pre-move layout (main before step B): `top`, `ref`, "", the files at their old place.

      neither, and the engine at `ref` keeps no operator tree (after step D): the operator clone of this login,
      roots.operator_clone(<home>), at AGENT_FABRIC_OPERATOR_REF else origin/main, "". `home` stands in for the
      login's own (login_home(), never the session's $HOME). A clone that is not there is still this path: a
      missing root is a path that does not exist, and the reader's git says so; the engine never stands in.
    """
    env = _env(environ)
    if env.get(ENV_OPERATOR_GIT):
        return operator_repository(environ, home=home)
    prefix = operator_prefix(top, environ)
    if env.get(ENV_OPERATOR):
        return OperatorGit(top, ref, prefix, False)
    layout = _layout(ref, prefix, lambda spec: _git_has(top, spec))
    if layout == "split":
        return operator_repository(environ, home=home)
    return OperatorGit(top, ref, prefix if layout == "nested" else "", False)


def _layout(ref: str, prefix: str, has) -> str:
    """Which layout the engine commit `ref` keeps, `has(spec)` answering whether git holds `spec`: "nested"
    (operator/ under `prefix`, steps B to D, or a ref that does not resolve, whose reader's own read says so),
    "flat" (no engine, or the pre-move layout) or "split" (an engine with no operator tree: after step D).
    operator_git and managed_install_line both ask it, so the line printed and the tree read cannot disagree."""
    # The common case first, one git process: the ref holds the operator's tree.
    if has(f"{ref}:{prefix.rstrip('/')}") or not has(f"{ref}^{{commit}}"):
        return "nested"
    if not has(f"{ref}:{ENGINE_MARKER}") or has(f"{ref}:{PRE_MOVE_MARKER}"):
        return "flat"
    return "split"


# The variables that name the operator's repository as git objects: the only ones a reader of what git STORES
# takes from the environment (lint._operator_base, branch_size). AGENT_FABRIC_OPERATOR names a working tree, which
# says nothing about what a commit holds.
OPERATOR_GIT_VARS = (ENV_OPERATOR_GIT, ENV_OPERATOR_REF)


def operator_git_environ(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """The environment with only OPERATOR_GIT_VARS, each when set and non-empty."""
    env = _env(environ)
    return {k: env[k] for k in OPERATOR_GIT_VARS if env.get(k)}


# What a printed install line says in place of the operator's sha: ADR-043 rule 9 has the operator read it from the
# remote, as the engine's, never from a clone the login can write (#874 F2).
OPERATOR_SHA_PLACEHOLDER = "<the operator repository's main sha, by git ls-remote>"
# The whole of managed_install_line's git, every call together: `engine` is the login's clone, whose config the
# login writes (an [include] of a FIFO blocks git), and the line is printed on a refusal path with its own bound
# (#874 F1).
INSTALL_LINE_BUDGET_S = 2.0


def managed_install_line(engine: str, command: str = "fabric-managed", sha: str = "<main sha>") -> str:
    """The `fabric-managed install` an operator runs as root (ADR-043 rule 9), for a message that tells them to:
    `sudo <command> install --sha <sha>` while the engine at `engine`'s origin/main keeps operator/ (until ADR-045
    step D), and with `--operator-sha <OPERATOR_SHA_PLACEHOLDER>` once it keeps none, without which the install
    refuses. Both shas stay placeholders: rule 9 has the operator name each from its remote's main, and a sha read
    from a clone here would be one the login can move. No operator repository is read.

    Step D is decided from the engine's commit alone, no variable asked: CI's AGENT_FABRIC_OPERATOR_GIT would
    answer "after" before it, and the snapshot's AGENT_FABRIC_OPERATOR hook_entry sets for a guard "before"
    after it. Git that does not answer within INSTALL_LINE_BUDGET_S gives the line with --operator-sha: install
    takes it on either side of step D (before it, the operator sha is said and not read)."""
    line = f"sudo {command} install --sha {sha}"
    deadline = time.monotonic() + INSTALL_LINE_BUDGET_S

    def has(spec: str) -> bool:
        left = deadline - time.monotonic()
        if left <= 0:
            raise subprocess.TimeoutExpired("git", INSTALL_LINE_BUDGET_S)
        return _git_probe(engine, spec, left)
    try:
        split = _layout(OPERATOR_REF, operator_prefix(engine, {}), has) == "split"
    except subprocess.SubprocessError:
        split = True
    return f"{line} --operator-sha {OPERATOR_SHA_PLACEHOLDER}" if split else line
