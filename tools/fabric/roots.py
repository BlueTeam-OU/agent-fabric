#!/usr/bin/env python3
"""tools/fabric/roots.py — the engine root, the operator root, and where
instance data lives under the latter.

agent-fabric is being split into a public ENGINE (code, tests, the
schemas, the default dictionary) and a private OPERATOR repository (what
describes one fleet: roles, registries, policies, routing overlays,
memory, decisions, keys). Since move-plan step B the operator's files sit
in this checkout's operator/ (old paths are symlink shims until step D);
this module is the one place that knows which is which, so a reader of
instance data asks it and each later step is a change here.

    engine_root()    AGENT_FABRIC_ROOT when set (a test, a fixture, the
                     launcher's exports), else the checkout this file is
                     in. Not every reader honoured it before this module:
                     those that took their tree from their own location
                     (results, usage, new_agent, resume, ...) pass
                     `engine=code_root()` and keep doing so. Empty
                     counts as unset, as the Python readers took it;
                     `empty_is_set=True` is the one reader that took it
                     as set (gzcoord's paths.fabric_root, after
                     paths.mjs's `??`): an empty root names nothing found.
    code_root()      the checkout this file is in, never the environment:
                     what ships with the code (fresh.py's bash took its
                     own tree, not AGENT_FABRIC_ROOT).
    checkout_root()  the same variable, else <home>/projects/agent-fabric: the account's clone, for the control
                     plane's readers that answer for the account and not for the tree their code was loaded from.
    operator_root()  AGENT_FABRIC_OPERATOR when set and non-empty, else
                     <engine_root()>/operator (step B of docs/split/move-plan.md:
                     the instance data sits in operator/ inside the engine
                     checkout until step D gives it a repository of its own).

Every helper below takes `environ` (a mapping, default os.environ: the
launcher reads the environment of the session it builds, not its own),
`root` (an explicit operator tree, which wins over everything: a tool's
--root names the tree it means) and `engine` (the engine tree the caller
was handed; it stands in for the environment's engine root, and an
exported AGENT_FABRIC_OPERATOR still outranks it). A helper never creates
or reads anything; it returns a path. The exceptions are operator_git(),
which asks git whether a commit holds the operator's tree: what a git-object
reader reads depends on the commit, not on any tree on disk; and
managed_install_line(), which asks it the same and reads the operator's
main to name the install command a message prints. A missing root
is a path that does not exist, not a fallback to another tree.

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
from collections.abc import Mapping
from typing import NamedTuple

ENV_ENGINE = "AGENT_FABRIC_ROOT"
ENV_OPERATOR = "AGENT_FABRIC_OPERATOR"
ENV_HOSTS_REGISTRY = "AGENT_FABRIC_HOSTS_REGISTRY"
# The operator repository named as git objects (CI's deploy-key checkout of its main), and the ref read there.
ENV_OPERATOR_GIT = "AGENT_FABRIC_OPERATOR_GIT"
ENV_OPERATOR_REF = "AGENT_FABRIC_OPERATOR_REF"
OPERATOR_REF = "origin/main"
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


def engine_root(environ: Mapping[str, str] | None = None, *, empty_is_set: bool = False) -> str:
    value = _env(environ).get(ENV_ENGINE)
    if value is None or (value == "" and not empty_is_set):
        return _CODE_ROOT
    return value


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


def sibling_checkout(working_copy: str, environ: Mapping[str, str] | None = None) -> str:
    """AGENT_FABRIC_ROOT when exported (non-empty), else the fabric checkout beside a working copy
    (<working copy>/../agent-fabric): the workspace's layout, for a tool that runs inside a project and has no
    code of the fabric's own to ask."""
    return _env(environ).get(ENV_ENGINE) or os.path.join(working_copy, "..", "agent-fabric")


def checkout_root(home: str, environ: Mapping[str, str] | None = None, *, empty_is_set: bool = False) -> str:
    """The fabric checkout a control-plane account runs on: AGENT_FABRIC_ROOT when exported, else the clone
    provisioning puts at <home>/projects/agent-fabric. Not engine_root(): that falls back to the checkout this
    file is in, and the control plane's readers (agentd, the control ops, fabric-ctl) answer for the ACCOUNT's
    checkout whatever tree their own code was loaded from. Empty counts as unset, except for the readers that took
    the variable by `??` (`empty_is_set`): there it names a root that does not exist, and says so."""
    value = _env(environ).get(ENV_ENGINE)
    if value is None or (value == "" and not empty_is_set):
        return account_clone(home)
    return value


def operator_root(environ: Mapping[str, str] | None = None, *, empty_is_set: bool = False,
                  engine: str | None = None) -> str:
    """`engine` is for a caller that was handed its engine tree (status.py's
    `root`, a launcher's fabric_root): with no operator exported, that tree's
    operator/ is the operator's, not the environment's engine's."""
    value = _env(environ).get(ENV_OPERATOR)
    if value:
        return value
    tree = engine if engine is not None else engine_root(environ, empty_is_set=empty_is_set)
    # An empty engine root names nothing found (empty_is_set): joining would turn it into the
    # relative path "operator", which the working directory could answer.
    return os.path.join(tree, "operator") if tree else tree


def operator_named(environ: Mapping[str, str] | None = None) -> bool:
    """Whether operator_root() is the exported AGENT_FABRIC_OPERATOR, not the
    engine's operator/ fallback: for a reader that holds a named operator to
    more than a tree it merely fell back on (ban_unsigned_commits, CI's gate)."""
    return bool(_env(environ).get(ENV_OPERATOR))


def _under(root: str | None, environ: Mapping[str, str] | None, engine: str | None, *parts: str) -> str:
    return os.path.join(operator_root(environ, engine=engine) if root is None else root, *parts)


def role_catalog(root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "identities", "roles", "catalog.json")


def personas(name: str, root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    """identities/personas/<name>: the surname list and the claims (agent-fabric ADR-056), the operator's data."""
    return _under(root, environ, engine, "identities", "personas", name)


def roles_dir(root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "identities", "roles")


def role_dir(role: str, root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "identities", "roles", role)


def locale_dir(role: str, suffix: str, root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "identities", "roles", role, "locale", suffix)


def keys_dir(root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "identities", "keys")


def recovery_key(root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "identities", "recovery.asc")


def projects_registry(root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "projects", "registry.json")


def clients_registry(root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "projects", "clients.json")


def projects_dir(root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "projects")


def project_integration(project: str, *parts: str, root: str | None = None,
                        environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "projects", project, "integration", *parts)


def hosts_registry(root: str | None = None, environ: Mapping[str, str] | None = None,
                   engine: str | None = None, *, empty_is_set: bool = False) -> str:
    """AGENT_FABRIC_HOSTS_REGISTRY (a test, a one-off fleet) outranks the
    tree; an explicit `root` outranks neither: a tool handed a root and
    an exported registry has always read the registry. Set but empty is
    unset, except for the control plane's Node readers, which took `??`:
    there it names a registry that does not exist, and says so."""
    override = _env(environ).get(ENV_HOSTS_REGISTRY)
    if override or (override is not None and empty_is_set):
        return override
    return _under(root, environ, engine, "runtime", "hosts", "registry.json")


def policy(name: str, root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "policies", name)


def policies_dir(root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "policies")


def routing_profiles(root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "routing", "profiles.json")


def routing_policy(name: str, root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "routing", "policies", name)


def memory_dir(*parts: str, root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "memory", *parts)


def adr_dir(root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "docs", "adr")


def engine_adr_dir(environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    """The engine's own decision records, which stay when the organisational ones move (move-plan §1). Never the
    operator's: `fabric-adr lookup` reads this and adr_dir() both. `engine` stands in for the environment's engine root."""
    return os.path.join(engine_root(environ) if engine is None else engine, "docs", "adr")


def live_checks_dir(root: str | None = None, environ: Mapping[str, str] | None = None, engine: str | None = None) -> str:
    return _under(root, environ, engine, "docs", "live-checks")


# What leaves for the operator repository (docs/split/move-plan.md §1), as the
# leading path parts of each item. A reader of git objects (`git show
# <rev>:<path>`, cat-file, archive) cannot follow a symlink shim, so it asks
# for the path as the repository stores it. Engine paths are refused rather
# than answered: a reader that asked for one would be told the operator's
# prefix for a file that never moves.
_POLICY_FILES = ("arming", "authority", "auto-mode", "host-load", "hygiene", "signing")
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
    out as the old layout). Unset or empty it is `operator/`, where
    operator_root() falls back. An operator outside `base` has no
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


def _git_has(top: str, spec: str) -> bool:
    # None of the variables that point git elsewhere: a hook's or a linked worktree's GIT_DIR would otherwise
    # answer for another repository than `top`, and the layout read would not be top's.
    env = {k: v for k, v in os.environ.items() if k not in REPO_POINTING}
    try:
        return subprocess.run(["git", "-C", top, "cat-file", "-e", spec], capture_output=True,
                              timeout=60, check=False, env=env).returncode == 0
    except (OSError, subprocess.SubprocessError):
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
    is named (CI's checkout), or `root` is <engine>/operator, absent, of an engine checkout that is there (holds
    ENGINE_MARKER) and no AGENT_FABRIC_OPERATOR names it: an engine whose tree lacks operator/, after move-plan
    step D. An exported operator that does not exist is not that case: the reader's git says so, and the login's
    clone never stands in for the tree it names. Nor is a root missing for another reason, an AGENT_FABRIC_ROOT
    naming a directory that is not there, or empty: ValueError, said, never read as "after step D", where the
    login's clone would answer for an engine nobody has."""
    env = _env(environ)
    if env.get(ENV_OPERATOR_GIT):
        return True
    if env.get(ENV_OPERATOR) or (root and os.path.exists(root)):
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
    # The common case first, one git process: the ref holds the operator's tree.
    if env.get(ENV_OPERATOR) or _git_has(top, f"{ref}:{prefix.rstrip('/')}") or not _git_has(top, f"{ref}^{{commit}}"):
        return OperatorGit(top, ref, prefix, False)
    if not _git_has(top, f"{ref}:{ENGINE_MARKER}") or _git_has(top, f"{ref}:{PRE_MOVE_MARKER}"):
        return OperatorGit(top, ref, "", False)
    return operator_repository(environ, home=home)


# The variables that name the operator's repository as git objects: the only ones a reader of what git STORES
# takes from the environment (lint._operator_base, branch_size). AGENT_FABRIC_OPERATOR names a working tree, which
# says nothing about what a commit holds.
OPERATOR_GIT_VARS = (ENV_OPERATOR_GIT, ENV_OPERATOR_REF)
_SHA = frozenset("0123456789abcdef")


def operator_git_environ(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """The environment with only OPERATOR_GIT_VARS, each when set and non-empty."""
    env = _env(environ)
    return {k: env[k] for k in OPERATOR_GIT_VARS if env.get(k)}


def managed_install_line(engine: str, command: str = "fabric-managed", sha: str = "<main sha>", *,
                         environ: Mapping[str, str] | None = None, home: str | None = None) -> str:
    """The `fabric-managed install` an operator runs as root (ADR-043 rule 9), for a message that tells them to:
    `sudo <command> install --sha <sha>` while the engine at `engine`'s origin/main keeps operator/ (until ADR-045
    step D), and with `--operator-sha <the operator repository's main>` once it keeps none, without which the
    install refuses. `sha` stays the caller's placeholder: rule 9 has the operator name the engine's from the
    remote's main. When the operator repository's main cannot be read the answer says so and is no command: one
    printed without --operator-sha would refuse, and one with a guessed sha would install the wrong data.

    Step D is decided from the engine's commit alone, no variable asked: CI's AGENT_FABRIC_OPERATOR_GIT would
    answer "after" before it, and the snapshot's AGENT_FABRIC_OPERATOR hook_entry sets for a guard "before"
    after it. The operator's main is read where operator_repository() names it, with OPERATOR_GIT_VARS only."""
    line = f"sudo {command} install --sha {sha}"
    try:
        if not operator_git(engine, OPERATOR_REF, {}, home=home).foreign:
            return line
        og = operator_repository(operator_git_environ(environ), home=home)
    except ValueError as e:
        return (f"no install command can be named: {engine}'s {OPERATOR_REF} keeps no operator tree (after ADR-045 "
                f"step D) and the operator repository cannot be named ({e})")
    try:
        r = subprocess.run(["git", "-C", og.git_dir, "rev-parse", "-q", "--verify", f"{og.ref}^{{commit}}"],
                           capture_output=True, text=True, timeout=60, check=False, env=og.env())
        got = r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        got = ""
    if len(got) != 40 or not set(got) <= _SHA:
        return (f"no install command can be named: {engine}'s {OPERATOR_REF} keeps no operator tree (after ADR-045 "
                f"step D), so the install needs --operator-sha, and the operator repository {og.git_dir} has no "
                f"{og.ref} to name it from: clone or fetch it, then {line} --operator-sha <its {og.ref} sha>")
    return f"{line} --operator-sha {got}"
