#!/usr/bin/env python3
"""tools/fabric/layout.py — where each kind of knowledge lives.

One module answers "where is it" so the activator, assembler, linter and
query tool agree by construction:

    identities/roles/<role>/            charter.md, recall.md, skills/, commands/
    memory/domains/<domain>/            domain slices (reusable field knowledge)
    memory/shared/                      multi-owner field slices
    memory/agents/<login>/              knowledge genuinely tied to one agent

    <working copy>/.agent-fabric/memory/<role>/
                                        PROJECT knowledge: solution, intersection,
                                        rationale, workflow, threads, crossref.json,
                                        INDEX.md — and shared/ for multi-owner
                                        project slices
    <working copy>/.agent-fabric/roles/<role>.md
                                        the role's REMIT in that project: which
                                        surfaces, stack and rules the function
                                        covers there. The charter here is the
                                        function; the remit is the project's,
                                        authored, and loads at activation with it.

Project knowledge lives IN THE PROJECT'S REPOSITORY, not here. A `solution`
slice describes the tree as of a date and loses to the tree; the only way it
stays honest is to be versioned with the tree, so a change that moves the
architecture can update the slice in the same commit series, and a checkout
at any commit carries the knowledge that was true then. It also keeps a
project's confidential knowledge under the project's own license and
access, and leaves this repository plainly Apache-2.0.

Except for a project of the operator's own client, the operator repository itself excepted (agent-fabric
ADR-075 §5 rule 2): its registry
entry's `memory` is then `projects/<id>/memory`, the corpus lives in the
operator repository there, and the project's tree holds at
.agent-fabric/memory a one-line pointer FILE instead (corpus_place.py). A
slice keeps its logical name `.agent-fabric/memory/<role>/…` either way
(corpus_key, corpus_file); project_memory_root is the one place that says
where its file is.

`.agent-fabric/` in a managed repository is fabric-coordinator's to write
(policies/AUTHORITY.md): the drain writes it, every other role reads it.

The working copy for a project comes from, in order: an explicit
`set_working_copy()` (a tool's --working-copy); for agent-fabric as a
managed project of its own, this checkout, whatever else names another; then
`$AGENT_FABRIC_WORKING_COPY`, and the agent's runtime binding (the
session-start hook records the working copy it started in). Links written
into a project's INDEX.md are relative to the working copy root; a slice of
the operator's tree (charter, domain, memory/shared) is linked as
`../blueteam-fabric/<path>`, the operator's clone, and an engine file as
`../agent-fabric/<path>`: the sibling-checkout layout provisioning makes
(link_rel; an index rendered before move-plan step D keeps the older
spelling until a drain renders it again, legacy_link_rels).

A project's memory is never under this repository: `memory/projects/`
was the pre-migration location, honoured by a runtime branch until
2026-09-16 (no project had used it for days; lint refuses the directory).

Domain ids currently equal role ids: the extracted corpus filed domain
knowledge per role, and renaming domains was not part of the extraction.
A domain may be split or renamed later without touching this contract.
"""
from __future__ import annotations

import json
import os
import sys


sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import corpus_place  # noqa: E402
import roots  # noqa: E402
import workingcopy  # noqa: E402

FABRIC_ROOT = roots.engine_root()

# The project-side directory, and how a project's INDEX.md reaches back
# into this repository.
PROJECT_DIRNAME = ".agent-fabric"
# The literal rather than PROJECT_DIRNAME: the seam scan
# (tests/test_roots_seam.py) tells a project's own .agent-fabric/ tree
# from the operator's corpus by that literal in the join. Both name the
# same directory.
PROJECT_MEMORY_SUBDIR = os.path.join(".agent-fabric", "memory")
PROJECT_ROLES_SUBDIR = os.path.join(PROJECT_DIRNAME, "roles")
FABRIC_LINK_PREFIX = "../agent-fabric"
# How a project's INDEX.md reaches a file of the operator's tree since move-plan step D: through the operator's clone
# beside the engine's (roots.operator_clone), the engine keeping neither operator/ nor step B's shims. An index
# rendered before then reaches the same file through FABRIC_LINK_PREFIX (bare, in agent-fabric's own index), and
# keeps that spelling until a drain renders it again: every reader of a link takes both (legacy_link_rels).
OPERATOR_LINK_PREFIX = "../" + os.path.basename(roots.operator_clone(""))
FABRIC_PROJECT_ID = "agent-fabric"

# charter: the function; brief: how the role works day to day, in any
# project (written by fabric-coordinator from the holders' own accounts,
# 2026-09-15, and read to every session in its launch prompt); recall:
# where its knowledge lives. All three are authored, never distilled.
IDENTITY_CLASSES = ("charter", "brief", "recall")
# The sections every launch prompt carries after the role's own files:
# identities/prompt/<name>.md, plain markdown with `{role}` substituted.
# Not slices — no frontmatter, no provenance, no index line — so lint
# checks them by name (`prompt_template_findings`).
PROMPT_DIR_NAME = os.path.join("identities", "prompt")
PROMPT_TEMPLATES = ("team.md", "memory.md")            # appended after the role's files, in this order
# Every template under identities/prompt/ and the placeholders each must
# carry: the header names the login; the shared sections the role; the
# missing-brief line none. launch_prompt.py renders them; lint budgets them
# together — every session pays for these bytes (the header and the
# missing-brief line were code until 2026-09-17, and always paid).
PROMPT_TEMPLATE_PLACEHOLDERS = {"header.md": ("{agent}", "{host}", "{role}"), "brief-missing.md": ("{role}",),
                                "team.md": ("{role}",), "memory.md": ("{role}",)}
# 1800 until 2026-09-18, when the owner's two rules on who owns a change
# and when a PR is armed joined team.md: ~200 tokens every session pays
# so that no holder has to learn them from a message.
PROMPT_TEMPLATE_BUDGET_TOKENS = 2500   # 2100 until 2026-09-19: one open PR per agent and its exceptions, and the clean-up-after-tests rule joined team.md (the owner); MAX_CHARS in launch_prompt.py moves with it
DOMAIN_CLASSES = ("domain",)
PROJECT_CLASSES = ("solution", "intersection", "rationale", "workflow", "threads")
# Tier-1 knowledge, in load order: the charter, the project index, the
# project workflow slices. Everything else waits for a cue from the index.
TIER1 = ("charter.md", "INDEX.md", "workflow")

_WORKING_COPIES: dict[str, str] = {}


def memory_slug(directory: str) -> str:
    """The name Claude Code gives a launch directory under
    ~/.claude/projects/: the absolute path with every character that is
    not a letter or a digit turned into `-` — `/` and `.` alike, read
    back on 2026-09-17 (`~/projects/foo.bar` is `-home-…-projects-foo-bar`).
    Two directories that differ only in such a character share a slug;
    the harness does not tell them apart either. One rule, used by the
    harvester, fabric-status, the control plane and the launch prompt."""
    import re
    return re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(directory))


def main_checkout(directory: str) -> str:
    """The directory whose memory Claude Code uses for a session launched in
    `directory`: for a git worktree, the main checkout's toplevel, else the
    directory itself. Read on 2.1.332 (docs/live-checks/2026-12-08-
    worktree-memory-dir.md): the transcript stays under the worktree's own
    slug, the memory directory is the main checkout's. Files are read, not
    `git` run: this is called from status lines and the launch prompt, and a
    missing git must not change the answer. Anything unrecognised (a
    submodule, a bare main repository, an unreadable link) is the directory
    itself, the rule before 2.1.322."""
    directory = os.path.abspath(directory)
    try:
        with open(os.path.join(directory, ".git"), encoding="utf-8", errors="replace") as fh:
            first = fh.readline().rstrip("\n")
        if not first.startswith("gitdir: "):
            return directory
        gitdir = os.path.join(directory, first[len("gitdir: "):])
        with open(os.path.join(gitdir, "commondir"), encoding="utf-8", errors="replace") as fh:
            common = os.path.normpath(os.path.join(gitdir, fh.readline().rstrip("\n")))
    except OSError:      # not a file `.git` (a plain checkout is a directory), or no commondir (a submodule)
        return directory
    return os.path.dirname(common) if os.path.basename(common) == ".git" else directory


def default_memory_dir(working_copy: str) -> str:
    """The memory directory Claude Code keeps for a launch directory. A
    location, not an identity — the same agent has one such directory per
    checkout it has launched from; a worktree shares its main checkout's."""
    return os.path.expanduser(f"~/.claude/projects/{memory_slug(main_checkout(working_copy))}/memory")


def project_ids() -> list[str]:
    """Every project the registry knows, sorted — the set whose hygiene
    lists a slice is held to, since a slice travels into every one."""
    try:
        with open(roots.projects_registry(), encoding="utf-8") as fh:
            return sorted((json.load(fh).get("projects") or {}).keys())
    except (OSError, ValueError):
        return []


_REGISTRY_READ: dict[str, tuple[tuple[int, int], dict]] = {}


def _registry() -> dict | None:
    """The projects registry, re-read only when its file changes: a memory index asks once per anchor. None when it cannot be read."""
    path = roots.projects_registry()
    try:
        st = os.stat(path)
        stamp = (st.st_mtime_ns, st.st_size)
        if _REGISTRY_READ.get(path, (None,))[0] != stamp:
            _REGISTRY_READ[path] = (stamp, workingcopy.load_registry(path))
        return _REGISTRY_READ[path][1]
    except (OSError, ValueError):
        return None


def current_project(project: str | None) -> str | None:
    """`project` as the registry names it now: an old id (`renamed_from`) is the project it became, and anything else is
    returned as given — an id the registry does not hold, or a registry that cannot be read, is for the caller to judge."""
    if not project:
        return project
    registry = _registry()
    return (workingcopy.canonical_project(project, registry) if registry is not None else None) or project


def project_aliases(project: str) -> list[str]:
    """The current id of `project` and every id it was renamed from, current first; just `[project]` when the registry does not know it.
    For a reader of rows recorded under the id of their day."""
    now = current_project(project) or project
    olds = sorted(old for old, new in workingcopy.renamed_ids(_registry() or {}).items() if new == now)
    return [now, *olds]


def known_project_ids() -> list[str]:
    """`project_ids` and every id they were renamed from: the ids an anchor or a slice's origin may still carry, as stored
    where nobody rewrites it. Only readers that resolve what they find use it (`current_project`); nothing emits an old id."""
    registry = _registry() or {}
    return sorted(set(project_ids()) | set(workingcopy.renamed_ids(registry)))


def roles_dir() -> str:
    return roots.roles_dir()


def prompt_dir() -> str:
    return os.path.join(FABRIC_ROOT, PROMPT_DIR_NAME)


def prompt_template_path(name: str) -> str:
    return os.path.join(prompt_dir(), name)


def role_dir(role: str) -> str:
    return os.path.join(roles_dir(), role)


def catalog_path() -> str:
    return roots.role_catalog()


def list_roles() -> list[str]:
    base = roles_dir()
    if not os.path.isdir(base):
        return []
    return sorted(d for d in os.listdir(base)
                  if os.path.isfile(os.path.join(base, d, "charter.md")))


def domain_dir(domain: str) -> str:
    return roots.memory_dir("domains", domain)


def shared_dir() -> str:
    return roots.memory_dir("shared")


def agent_memory_dir(agent: str) -> str:
    return roots.memory_dir("agents", agent)


# --- project homes ----------------------------------------------------------

def set_working_copy(project: str, path: str | None) -> None:
    """Tell the layout where a project's working copy is for this run."""
    if path:
        _WORKING_COPIES[project] = os.path.abspath(path)
    else:
        _WORKING_COPIES.pop(project, None)


def _binding_working_copy(project: str) -> str | None:
    """The working copy this agent's runtime binding names, if it is for
    `project` (runtime/identity.py owns where the binding lives)."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "fabric_identity", os.path.join(FABRIC_ROOT, "runtime", "identity.py"))
        identity = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(identity)  # type: ignore[union-attr]
        binding = identity.binding_record()
    except Exception:  # noqa: BLE001
        return None
    # The caller's id is resolved (working_copy_for); a binding written before a rename names the old one.
    if current_project(binding.project) == project and binding.working_copy:
        return binding.working_copy
    return None


def explicit_working_copies() -> dict[str, str]:
    """The working copies this run was told about (set_working_copy)."""
    return dict(_WORKING_COPIES)


def working_copy_for(project: str) -> str | None:
    """The checkout holding `project`'s .agent-fabric/, if this run knows one. An old id (`renamed_from`) is asked as the
    current one."""
    if project in _WORKING_COPIES:
        return _WORKING_COPIES[project]
    project = current_project(project)
    if project in _WORKING_COPIES:
        return _WORKING_COPIES[project]
    # The fabric's own .agent-fabric/ is in the checkout that is running,
    # never the one a session is bound to: from a worktree of the fabric the
    # binding named the main clone, and lint read the worktree's index
    # against it as drift (python-dev-01, seq 10894).
    if project == FABRIC_PROJECT_ID:
        return FABRIC_ROOT
    env = os.environ.get("AGENT_FABRIC_WORKING_COPY")
    if env and _project_of_env_working_copy(env) == project:
        return os.path.abspath(env)
    bound = _binding_working_copy(project)
    if bound:
        return bound
    return None


def _project_of_env_working_copy(path: str) -> str | None:
    """$AGENT_FABRIC_WORKING_COPY names a directory, not a project; resolve
    it through the registry the same way the session-start hook does."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "fabric_workingcopy", os.path.join(FABRIC_ROOT, "tools", "fabric", "workingcopy.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        return mod.resolve(path).get("project")
    except Exception:  # noqa: BLE001
        return None


# corpus_place's, so the hooks and a reader whose layout did not load raise the one class every caller catches.
CorpusElsewhere = corpus_place.CorpusElsewhere


def registry_memory_form(project: str) -> str | None:
    """corpus_place.OPERATOR or WORKING_COPY as the registry declares `project`'s corpus, None when the registry cannot be
    read or does not hold the project. corpus_place.Misdeclared (a ValueError) for a value that is neither form."""
    project = current_project(project) or project
    registry = _registry()
    if registry is None or project not in (registry.get("projects") or {}):
        return None
    return corpus_place.registry_form(registry["projects"][project], project)


def project_memory_place(project: str, working_copy: str | None = None) -> tuple[str, str]:
    """(the directory holding a project's <role>/ subtrees, corpus_place.OPERATOR or WORKING_COPY): agent-fabric ADR-075
    §5 rules 1 and 3. The registry is asked first, and the operator form needs no working copy. `working_copy` is the
    checkout a caller stands in (a session's, a job copy's); without one, working_copy_for's. A pointer in that checkout
    with the registry saying anything else is CorpusElsewhere, and a malformed declaration on either side is a
    LookupError naming it: unknown is never the working copy, which is where a public tree's leak would land."""
    project = current_project(project) or project
    try:
        form = registry_memory_form(project)
    except corpus_place.Misdeclared as exc:
        raise LookupError(str(exc)) from None
    if form == corpus_place.OPERATOR:
        return roots.project_memory(project), corpus_place.OPERATOR
    wc = working_copy or working_copy_for(project)
    if not wc:
        raise LookupError(
            f"project {project!r}: no working copy known (its memory lives in the project's "
            f"repository under {PROJECT_MEMORY_SUBDIR}/); pass --working-copy, set "
            "AGENT_FABRIC_WORKING_COPY, or activate from inside the working copy")
    try:
        named = corpus_place.read_pointer(wc)
    except corpus_place.Misdeclared as exc:
        raise CorpusElsewhere(str(exc)) from None
    if named is not None:
        said = ("cannot be read" if form is None and _registry() is None else
                "does not hold the project" if form is None else f"says {corpus_place.DEFAULT!r}")
        raise CorpusElsewhere(
            f"project {project!r}: {corpus_place.pointer_file(wc)} points to the operator's "
            f"{corpus_place.operator_value(named)}, and the registry {roots.projects_registry()} {said}; no corpus is "
            f"read or written in the working copy. Pull the operator clone, or declare `\"memory\": "
            f"\"{corpus_place.operator_value(project)}\"` for {project!r} there (agent-fabric ADR-075 §5 rule 3)")
    return os.path.join(wc, PROJECT_MEMORY_SUBDIR), corpus_place.WORKING_COPY


def operator_held_projects() -> list[str]:
    """The registered projects whose corpus the registry keeps in the operator; one misdeclared is not among them."""
    held = []
    for pid in project_ids():
        try:
            if registry_memory_form(pid) == corpus_place.OPERATOR:
                held.append(pid)
        except corpus_place.Misdeclared:
            continue
    return held


def project_memory_root(project: str, working_copy: str | None = None) -> str:
    """The directory holding <role>/ subtrees for a project (project_memory_place)."""
    return project_memory_place(project, working_copy)[0]


def project_of_corpus(corpus: str) -> str | None:
    """The project whose operator-held corpus `corpus` is (roots.project_memory(<id>)), else None. Read from the path's
    place in the operator's tree, so a reader handed only a corpus root still finds the project's own checkout."""
    corpus = os.path.realpath(corpus)
    parent = os.path.dirname(corpus)
    if os.path.basename(corpus) != "memory" or os.path.dirname(parent) != os.path.realpath(roots.projects_dir()):
        return None
    return os.path.basename(parent)


def corpus_tree(corpus: str) -> str | None:
    """The checkout a project corpus's repository paths are relative to: the working copy holding a
    .agent-fabric/memory, or, for a corpus held in the operator, its project's working copy when this run knows one.
    None for any other directory, and for an operator-held corpus whose project has no checkout here."""
    pid = project_of_corpus(corpus)
    if pid:
        return working_copy_for(pid)
    corpus = os.path.abspath(corpus)
    parent = os.path.dirname(corpus)
    if os.path.basename(corpus) == "memory" and os.path.basename(parent) == PROJECT_DIRNAME:
        return os.path.dirname(parent)
    return None


# A slice's logical name, the same wherever its file is (ADR-075 §5 rule 4): drain-report keys, `p:` ids, section
# writers, horizons and marks all spell it, so moving a corpus re-keys none of them.
CORPUS_KEY = corpus_place.DEFAULT


def corpus_key(path: str, project: str | None) -> str | None:
    """`path`'s logical name `.agent-fabric/memory/<rest>` when it lies in `project`'s corpus, else None."""
    if not project:
        return None
    try:
        root = os.path.abspath(project_memory_root(project))
    except LookupError:
        return None
    path = os.path.abspath(path)
    if os.path.commonpath([path, root]) != root:
        return None
    rest = os.path.relpath(path, root)
    return CORPUS_KEY if rest == os.curdir else f"{CORPUS_KEY}/{rest.replace(os.sep, '/')}"


def corpus_file(project: str | None, key: str) -> str | None:
    """The file a logical name `.agent-fabric/memory/<rest>` denotes in `project`'s corpus (corpus_key's inverse); None
    for any other name, or when the corpus has no place this run can say."""
    if not project or not (key == CORPUS_KEY or key.startswith(CORPUS_KEY + "/")):
        return None
    try:
        root = project_memory_root(project)
    except LookupError:
        return None
    rest = key[len(CORPUS_KEY) + 1:]
    return os.path.join(root, *rest.split("/")) if rest else root


def project_remit_path(project: str, role: str) -> str | None:
    """The role's authored remit in the project's working copy, if the
    working copy is known (None otherwise; a project need not have one)."""
    wc = working_copy_for(project)
    return os.path.join(wc, PROJECT_ROLES_SUBDIR, f"{role}.md") if wc else None


def project_taxonomy_path(project: str) -> str | None:
    """A project's binding rules (which roles apply to which paths and
    keywords): <working copy>/.agent-fabric/taxonomy.json when the working
    copy is known, else projects/<id>/taxonomy.json here (the fabric's own,
    or a project not yet moved). None when neither exists."""
    wc = working_copy_for(project)
    if wc:
        candidate = os.path.join(wc, PROJECT_DIRNAME, "taxonomy.json")
        if os.path.isfile(candidate):
            return candidate
    here = os.path.join(roots.projects_dir(), project, "taxonomy.json")
    return here if os.path.isfile(here) else None


def project_hygiene_path(project: str) -> str | None:
    """A project's own banned-pattern list, in its working copy: what must
    never appear in a slice because it names the deployment, a sibling
    project, or anything else that is that project's to keep. The fabric
    carries only the generic patterns (credentials, language, and the
    shapes in HYGIENE_GENERIC)."""
    wc = working_copy_for(project)
    return os.path.join(wc, PROJECT_DIRNAME, "hygiene.json") if wc else None


class HygieneError(ValueError):
    """A hygiene list that cannot be read or is malformed. It withholds
    nothing, so nothing may proceed as if it did: skipped, it once let
    every name it lists into the corpus without a word."""


HYGIENE_SCOPES = ("others", "own")
HYGIENE_ENTRY_KEYS = {"pattern", "label", "flags", "refer_as", "scope", "literals"}
# The engine's generic patterns (addresses, home and scratch paths, share links, GitHub owners): shapes, not anyone's
# literals, so they ship with the code and hold with no operator present (ADR-050 §5 rule 12, A 2026-12-12). Beside this
# file, never under policies/, which ADR-045 §5 rule 2 makes the operator's.
HYGIENE_GENERIC = os.path.join(os.path.dirname(os.path.realpath(__file__)), "hygiene-generic.json")


def load_hygiene_patterns(projects: list[str] | None = None, for_project: str | None = None,
                          carried_from: str | None = None) -> list[tuple]:
    """Compiled (pattern, label, refer_as) triples: the credential ones, the
    fabric's own list (policies/hygiene.json, the operator's), the engine's
    generic patterns (HYGIENE_GENERIC), then every listed project's
    (from <working copy>/.agent-fabric/hygiene.json, when that working copy
    is known). Entries: {"pattern": <regex>, "label": <what it is>,
    "flags": "i"?, "refer_as": <what the corpus says instead>?,
    "scope": "others" | "own"?, "literals": [<word>...]?}. `literals`, in
    the fabric's own list only, names the words the entry bans, which
    fabric-hygiene export-hashes hashes into the engine (ADR-050 §5 rule
    12); the pattern alone is what this applies. The assembler replaces a hit with
    refer_as, or "[redacted]" without one; lint refuses a committed hit
    either way. Both scopes are for a project's list only (a "scope" in
    policies/hygiene.json raises HygieneError); no scope holds everywhere.

    "scope": "others" marks a name that is the listing project's own: it
    is withheld from the fabric's slices and from every other project's,
    and allowed in that project's own.
    "scope": "own" is the reverse: the entry holds in the listing
    project's own slices only (its role classes and its shared/) and is
    left out of every other project's and of agent-fabric's (an app's
    knowledge must stay valid wherever it runs, so its corpus names no
    place; another project's corpus may, about a situation there; owner,
    2026-11-19; ADR-013 rule 10). `for_project` names the project whose
    slices the patterns are for. `carried_from` names the project a claim
    was read under when it is re-homed into `for_project`: the claim is
    that project's knowledge still, so its "own" entries hold for it
    there too (fabric-coordinator, 2026-11-26, j1012). Without `for_project` every entry applies,
    everywhere (the strictest set): that is what the fabric's own field
    slices (domain classes) are held to, because they are read in every
    project, so an "own" name must not leak into them either.

    A project's list may also carry, beside "patterns", "other_projects":
    {"allow": [<project id>...]?, "label": <str>?, "refer_as": <str>?}: one
    entry derived from the projects registry at each load, withholding
    every other registered project's names (id, `renamed_from` ids, the
    repository name of each `remotes` and `moved_from` URL) as whole
    tokens, longest first; the listing project, agent-fabric, the operator,
    the project's own client's settings project (clients.json
    `settings_repo`) and each `allow`ed id are exempt, and so is any name
    one of them shares.
    It holds in the listing project's own slices only (`for_project` is the
    listing project): not in the strictest set, not in another project's,
    not through `carried_from` (_other_projects_pattern). In the fabric's
    list or the generic one it raises HygieneError, as does an unknown key
    in it, an `allow` id the registry does not hold, or a registry that
    cannot be read while a list carries it.

    A list that exists but cannot be read, does not parse, or holds an
    entry that is not a pattern this reads raises HygieneError, naming the
    file and the entry: an absent list is no list, a broken one is an
    error."""
    import re
    # Secrets by shape: known token prefixes, key material, and any
    # password / api key / token ASSIGNED a value that looks like one (a
    # sentence about a token is fine; `token=abc123…` is not). A finding
    # here is a leak into every clone that installs the payload.
    out: list[tuple] = [
        (re.compile(r"\bghp_[A-Za-z0-9]{10,}"), "credential", None),
        (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"), "credential", None),
        (re.compile(r"\bsk-[A-Za-z0-9-]{20,}"), "credential", None),
        (re.compile(r"\bxox[bp]-[A-Za-z0-9-]{10,}"), "credential", None),
        (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "credential (AWS access key)", None),
        (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "credential (private key)", None),
        (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"), "credential (JWT)", None),
        (re.compile(r"\bdp\.(?:st|pt|sa|ct|scim|audit)\.[A-Za-z0-9_.-]{10,}"), "credential (Doppler token)", None),
        (re.compile(r"\bBearer\s+[A-Za-z0-9_\-.=]{20,}"), "credential (bearer token)", None),
        (re.compile(r"(?i)\b(?:api[_-]?key|secret[_-]?key|client[_-]?secret|password|passwd|auth[_-]?token|access[_-]?token|api[_-]?token|token|secret)\s*[:=]\s*[\"']?(?![\"']?[<$%{]|[\"']?(?:redacted|none|null|\.\.\.|xxx+))[A-Za-z0-9_\-./+]{8,}"),
         "credential (a password, key or token assigned a value)", None),
    ]
    # The fabric's own list first (policies/hygiene.json: people by role,
    # never by name — a privacy rule, so it holds in every project), then
    # the engine's generic patterns, then each project's. The order is the
    # drain's substitution order, and it is the order these had while the
    # generic ones sat at the end of the fabric's list: a handle in a home
    # path is rewritten as the handle first, as it was.
    sources: list[tuple[str, str, str | None]] = [
        (roots.policy("hygiene.json"), "fabric hygiene", None),
        (HYGIENE_GENERIC, "generic hygiene", None)]
    for pid in projects or []:
        path = project_hygiene_path(pid)
        if path:
            sources.append((path, f"{pid} hygiene", pid))
    for path, default_label, owner in sources:
        if not os.path.lexists(path):
            if path == HYGIENE_GENERIC:
                # The engine's own file, shipped with this code: an absent one would pass every address and home path.
                raise HygieneError(f"{path}: missing; the engine's generic hygiene patterns ship beside layout.py")
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except OSError as exc:
            raise HygieneError(f"{path}: cannot be read ({exc.strerror or exc})") from None
        except ValueError as exc:
            raise HygieneError(f"{path}: does not parse ({exc})") from None
        if not isinstance(doc, dict) or not isinstance(doc.get("patterns"), list):
            raise HygieneError(f"{path}: not an object with a \"patterns\" list")
        for i, entry in enumerate(doc["patterns"]):
            where = f"{path}: patterns[{i}]"
            if not isinstance(entry, dict):
                raise HygieneError(f"{where} is not an object")
            unknown = sorted(set(entry) - HYGIENE_ENTRY_KEYS)
            if unknown:
                raise HygieneError(f"{where} has keys this does not read: {', '.join(unknown)}")
            pattern = entry.get("pattern")
            if not isinstance(pattern, str) or not pattern:
                raise HygieneError(f"{where} has no pattern")
            for key in ("label", "flags", "refer_as"):
                if entry.get(key) is not None and not isinstance(entry[key], str):
                    raise HygieneError(f"{where}: {key} is not a string")
            if entry.get("flags") not in (None, "", "i"):
                # "I" or "x" was read as no flag: a pattern meant to ignore
                # case let every other casing through.
                raise HygieneError(f"{where}: flags is {entry['flags']!r}; the one flag is \"i\"")
            scope = entry.get("scope")
            if scope is not None and scope not in HYGIENE_SCOPES:
                raise HygieneError(f"{where}: scope is {scope!r}; the scopes are \"others\" and \"own\"")
            if scope is not None and owner is None:
                raise HygieneError(f"{where}: scope {scope!r} belongs in a project's list, not the fabric's")
            literals = entry.get("literals")
            if literals is not None and (owner is not None or path == HYGIENE_GENERIC):
                raise HygieneError(f"{where}: literals belong in the fabric's own list, whose hashes the engine keeps")
            if literals is not None and (not isinstance(literals, list) or not literals
                                         or not all(isinstance(x, str) and x.strip() for x in literals)):
                raise HygieneError(f"{where}: literals is not a list of non-empty strings")
            try:
                compiled = re.compile(pattern, re.I if "i" in (entry.get("flags") or "") else 0)
            except re.error as exc:
                raise HygieneError(f"{where}: the pattern does not compile ({exc})") from None
            if scope == "others" and owner == for_project:
                continue   # this project's own name, in this project's own slices
            if scope == "own" and for_project is not None and owner not in (for_project, carried_from):
                continue   # held in its listing project's slices only, and in what is re-homed out of them
            out.append((compiled, entry.get("label") or default_label, entry.get("refer_as")))
        if "other_projects" in doc:
            if owner is None:
                raise HygieneError(f"{path}: other_projects belongs in a project's list, not the fabric's")
            # Validated and expanded in every view, not only the one it holds in: a broken key must refuse the run that
            # never applies it too, or lint's strictest pass would accept a list the owner's own drain then refuses.
            derived = _other_projects_pattern(path, owner, doc["other_projects"])
            # Held in the listing project's own slices only. Unlike "scope": "own", not in the strictest set: the
            # fabric's domain slices are its text, read in every project, and may name a project; nor in what is
            # re-homed out of the project (`carried_from`), since the control plane may name one there.
            if derived is not None and owner == for_project:
                out.append(derived)
    return out


OTHER_PROJECTS_KEYS = {"allow", "label", "refer_as"}
OTHER_PROJECTS_LABEL = "another managed project's name"
OTHER_PROJECTS_REFER_AS = "another project"
# The operator's own repository, exempt as the fabric's is. lint_rules/docs.py OPERATOR_PROJECT_ID spells it; that
# module imports this one, so here it is taken from the place provisioning clones the operator into.
OPERATOR_PROJECT_ID = os.path.basename(roots.operator_clone(""))


def _repo_name(remote: str) -> str:
    """git@host:owner/name.git, https://host/owner/name -> name (as hygiene.repo_name, which imports this module)."""
    tail = remote.strip().rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1]
    return tail[:-4] if tail.endswith(".git") else tail


def _own_settings_projects(project: str, projects: dict) -> set[str]:
    """The registry ids whose remotes are `project`'s client's settings repository (projects/clients.json
    `settings_repo`, <owner>/<repo>, matched in any case). Empty when the project names no client, the clients file
    does not list it or gives it no settings repository, or the file cannot be read: what is not found here stays
    withheld, the safe side, and settings_repo_findings in lint is what holds the two files to each other."""
    client = (projects.get(project) or {}).get("client")
    if not isinstance(client, str) or not client:
        return set()
    try:
        with open(roots.clients_registry(), encoding="utf-8") as fh:
            entry = ((json.load(fh).get("clients") or {}).get(client)) or {}
    except (OSError, ValueError, AttributeError):
        return set()
    repo = entry.get("settings_repo") if isinstance(entry, dict) else None
    if not isinstance(repo, str) or not repo.strip():
        return set()
    wanted = repo.strip().strip("/").removesuffix(".git").lower()
    found = set()
    for pid, e in projects.items():
        for url in e.get("remotes") or []:
            parsed = workingcopy.parse_remote(url) if isinstance(url, str) else None
            if parsed and parsed["path"].lower() == wanted:
                found.add(pid)
    return found


def _other_projects_pattern(path: str, owner: str, spec: object) -> tuple | None:
    """A project list's "other_projects": one (pattern, label, refer_as) triple matching, as a whole token in any case,
    every name of every registered project but the listing one, the fabric, the operator, the listing project's own
    client's settings project and the `allow`ed: its id, its
    `renamed_from` ids, and the repository name of each `remotes` and `moved_from` URL. Derived from the registry at
    every load, so a project registered tomorrow is withheld without anyone editing a hand list. None when no name is
    left to withhold."""
    import re
    where = f"{path}: other_projects"
    if not isinstance(spec, dict):
        raise HygieneError(f"{where} is not an object")
    unknown = sorted(set(spec) - OTHER_PROJECTS_KEYS)
    if unknown:
        raise HygieneError(f"{where} has keys this does not read: {', '.join(unknown)}")
    for key in ("label", "refer_as"):
        if spec.get(key) is not None and not isinstance(spec[key], str):
            raise HygieneError(f"{where}: {key} is not a string")
    allow = spec.get("allow", [])
    if not isinstance(allow, list) or not all(isinstance(a, str) and a.strip() for a in allow):
        raise HygieneError(f"{where}: allow is not a list of non-empty strings")
    # Read here, strictly, not through _registry() or project_ids(): both answer an absent registry as an empty one,
    # and a list that asks to withhold every other project must not withhold none because the registry went missing.
    registry_path = roots.projects_registry()
    try:
        with open(registry_path, encoding="utf-8") as fh:
            registry = json.load(fh)
    except OSError as exc:
        raise HygieneError(f"{where} needs the projects registry, which cannot be read at {registry_path} "
                           f"({exc.strerror or exc})") from None
    except ValueError as exc:
        raise HygieneError(f"{where} needs the projects registry, which does not parse at {registry_path} ({exc})") from None
    projects = registry.get("projects") if isinstance(registry, dict) else None
    if not isinstance(projects, dict) or not all(isinstance(e, dict) for e in projects.values()):
        raise HygieneError(f"{where} needs the projects registry, and {registry_path} has no \"projects\" object of objects")
    # names() reads these as lists: a string there would be iterated letter by letter and withhold "a" everywhere.
    for pid, entry in projects.items():
        for field in ("renamed_from", "remotes", "moved_from"):
            if entry.get(field) is not None and not isinstance(entry[field], list):
                raise HygieneError(f"{where} needs the projects registry, and {registry_path} gives {pid!r} a "
                                   f"{field} that is not a list")
    # Current ids only: an old id allowed would be the stale spelling this key exists to stop trusting.
    strays = [a for a in allow if a not in projects]
    if strays:
        raise HygieneError(f"{where}: allow names {', '.join(map(repr, strays))}, which the projects registry does not hold")

    def names(pid: str) -> set[str]:
        entry = projects.get(pid) or {}
        found = {pid}
        found |= {old for old in entry.get("renamed_from") or [] if isinstance(old, str)}
        found |= {_repo_name(u) for u in (entry.get("remotes") or []) + (entry.get("moved_from") or []) if isinstance(u, str)}
        return {n for n in found if n}

    self_id = workingcopy.canonical_project(owner, registry) or owner
    # The project's own client's settings repository holds the project's own arming policy: naming it describes the
    # project's control plane, not a neighbour. Another client's settings project stays withheld.
    exempt_ids = {owner, self_id, FABRIC_PROJECT_ID, OPERATOR_PROJECT_ID, *allow, *_own_settings_projects(self_id, projects)}
    # A name an exempt project shares (its repository named as another's id) is that project's own too: never withheld.
    exempt = {n.lower() for pid in exempt_ids for n in names(pid)}
    # Not the `programs` exemption project_name_findings reads: a program may be spelled as a project's id, and a
    # project that really uses another says so in `allow` rather than inherit a silent hole.
    withheld: dict[str, str] = {}
    for pid in projects:
        if pid in exempt_ids:
            continue
        for n in names(pid):
            if n.lower() not in exempt:
                withheld.setdefault(n.lower(), n)
    if not withheld:
        return None
    # Longest first: an alternation takes the first alternative that matches, so a dotted or hyphenated name is
    # withheld whole before a shorter name that begins it would leave its tail behind.
    ordered = sorted(withheld.values(), key=lambda n: (-len(n), n.lower()))
    alternatives = []
    for n in ordered:
        # A withheld name that is a token of an exempt one ("alpha" in the listing project's own "alpha.docs") stays where
        # the text around it spells the exempt name: refusing equal names alone left "another project.docs" behind.
        guards = []
        for e in sorted(exempt):
            for m in re.finditer(r"(?<![a-z0-9_])" + re.escape(n.lower()) + r"(?![a-z0-9_])", e):
                head, tail = e[:m.end()], e[m.end():]
                guards.append(f"(?!(?<={re.escape(head)}){re.escape(tail)}(?![A-Za-z0-9_]))")
        alternatives.append(re.escape(n) + "".join(guards))
    # "_" is a token character as it is to \b in the engine's own patterns: an identifier or a path segment that only
    # contains a project's name (beta_client, tools/gtfs_beta/) is code, not a citation (memory/README.md, Hygiene).
    compiled = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(alternatives) + r")(?![A-Za-z0-9_])", re.I)
    return (compiled, spec.get("label") or OTHER_PROJECTS_LABEL, spec.get("refer_as") or OTHER_PROJECTS_REFER_AS)


def project_link_root(project: str) -> str:
    """The directory INDEX.md links for this project are relative to."""
    return working_copy_for(project) or FABRIC_ROOT


def project_dir(project: str, role: str) -> str:
    return os.path.join(project_memory_root(project), role)


def project_report_path(project: str) -> str:
    """Where a drain leaves its report for this project."""
    return os.path.join(project_memory_root(project), "last-drain-report.json")


DRAIN_WRITERS_NAME = "drain-writers.json"   # drain_writers.NAME and review_coverage.WRITERS_NAME: the gate checks the file by this name


def project_writers_path(project: str) -> str:
    """The drain writers file of a project's own keys (drain_writers, j360): beside its report, in the same corpus, so the two are
    committed in one repository and the review gate finds it at layout.PROJECT_MEMORY_SUBDIR (review_coverage.writers_files_for)."""
    return os.path.join(project_memory_root(project), DRAIN_WRITERS_NAME)


def fabric_writers_path() -> str:
    """The drain writers file of the operator repository's keys (the report's `operator/<path>`): at the root of its field corpus,
    roots.memory_dir, which is where review_coverage.writers_files_for looks in the operator's repository."""
    return roots.memory_dir(DRAIN_WRITERS_NAME)


def shared_home(klass: str, project: str | None = None) -> str:
    """Where a slice owned by several roles lives: field knowledge under
    memory/shared/, project knowledge under that project's shared/."""
    if klass in DOMAIN_CLASSES:
        return shared_dir()
    if not project:
        raise ValueError(f"shared {klass!r} is project-scoped; no project given")
    return os.path.join(project_memory_root(project), "shared")


def fabric_sides() -> list[str]:
    """The trees an index reaches back into: the operator's (instance data:
    slices, charters, briefs; ADR-045 rule 2) first, then this checkout. Two
    trees, the operator's being roots.operator_root() (the login's clone unless
    one is exported); one only for a fixture laid out as the old layout."""
    engine = os.path.abspath(FABRIC_ROOT)
    operator = os.path.abspath(roots.operator_root())
    return [operator] if operator == engine else [operator, engine]


def _operator_side() -> str | None:
    """The operator's tree when it is not the engine's (fabric_sides), else None: a fixture laid out as the old layout."""
    sides = fabric_sides()
    return sides[0] if len(sides) > 1 else None


def link_rel(path: str, project: str | None = None) -> str:
    """A path as an index writes it. Relative to the project's link root; a
    fabric-side path seen from a project's repository is linked through the
    sibling checkout that holds it: `../blueteam-fabric/...` for the
    operator's tree, `../agent-fabric/...` for the engine's. With no project,
    a file of the operator's tree is labelled as its place in this checkout
    (`identities/...`), the fabric's own view, which fabric_path() finds again."""
    path = os.path.abspath(path)
    fabric = os.path.abspath(FABRIC_ROOT)
    operator = _operator_side()
    in_operator = operator is not None and os.path.commonpath([path, operator]) == operator
    # Not when the operator's tree is the project's own working copy: its slices are linked from where it stands,
    # like any project's (re-review of #125).
    base = os.path.abspath(project_link_root(project)) if project else fabric
    if in_operator and project and operator != base:
        return os.path.join(OPERATOR_LINK_PREFIX, os.path.relpath(path, operator))
    if in_operator and operator != base:
        path = os.path.join(fabric, os.path.relpath(path, operator))
    # The fabric first, when it is not the base itself: a checkout of the
    # fabric may sit INSIDE the working copy (CI checks it out under the
    # workspace), and a fabric slice is still reached through the sibling
    # prefix, never through wherever this run happened to put the checkout.
    if base != fabric and os.path.commonpath([path, fabric]) == fabric:
        return os.path.join(FABRIC_LINK_PREFIX, os.path.relpath(path, fabric))
    return os.path.relpath(path, base)


def legacy_link_rels(path: str, project: str | None = None) -> list[str]:
    """The spellings an index rendered before move-plan step D used for `path`, other than link_rel's: a file of
    the operator's tree at its old place in the engine, behind FABRIC_LINK_PREFIX, or bare in agent-fabric's own
    index. Empty for any other path. A reader that matches an index's links takes these too, until the first
    drain after step E renders every index again."""
    path = os.path.abspath(path)
    operator = _operator_side()
    if not project or operator is None or os.path.commonpath([path, operator]) != operator:
        return []
    base = os.path.abspath(project_link_root(project))
    if base == operator:
        return []
    fabric = os.path.abspath(FABRIC_ROOT)
    rel = os.path.relpath(path, operator)
    old = rel if base == fabric else os.path.join(FABRIC_LINK_PREFIX, rel)
    return [old] if old != link_rel(path, project) else []


def resolve_link(link: str, project: str | None = None) -> str:
    """The absolute path an index link denotes (the inverse of link_rel). A
    link spelled before move-plan step D (legacy_link_rels) resolves to the
    operator's file it meant, now that no shim serves it in the engine."""
    sides = fabric_sides()
    if link.startswith(OPERATOR_LINK_PREFIX + "/"):
        return os.path.join(sides[0], link[len(OPERATOR_LINK_PREFIX) + 1:])
    if link.startswith(FABRIC_LINK_PREFIX + "/"):
        rel = link[len(FABRIC_LINK_PREFIX) + 1:]
        # The operator's tree holds what an index links to; a file found only
        # in the engine's (a template) is the engine's.
        return next((os.path.join(t, rel) for t in sides if os.path.exists(os.path.join(t, rel))),
                    os.path.join(sides[0], rel))
    base = project_link_root(project) if project else FABRIC_ROOT
    here = os.path.join(base, link)
    # agent-fabric's own index linked the operator's files bare, through step B's shims.
    operator = _operator_side()
    if (operator is not None and not os.path.lexists(here)
            and os.path.abspath(base) == os.path.abspath(FABRIC_ROOT) and os.path.exists(os.path.join(operator, link))):
        return os.path.join(operator, link)
    return here


def fabric_path(rel: str) -> str:
    """The file a fabric-relative path (link_rel's label for the fabric's own
    view) names: in the operator's tree when it is there, else this checkout's."""
    sides = fabric_sides()
    return next((os.path.join(t, rel) for t in sides if os.path.exists(os.path.join(t, rel))),
                os.path.join(sides[0], rel))


def root_rel(path: str) -> str:
    """A fabric-side path relative to the tree it lies in (lint labels,
    provenance): the operator's or this checkout's, so a label reads the same
    whichever holds the file."""
    path = os.path.abspath(path)
    for tree in fabric_sides():
        if os.path.commonpath([path, tree]) == tree:
            return os.path.relpath(path, tree)
    return os.path.relpath(path, FABRIC_ROOT)


def list_projects() -> list[str]:
    """Projects whose memory this run can see: every project whose corpus (project_memory_root) is a directory here,
    one in a known working copy and every registered one the operator keeps, working copy or not (the operator's own
    CI lints those with no project checkout). A project whose corpus's place cannot be said is not listed."""
    found: set[str] = set()
    candidates = set(_WORKING_COPIES) | {FABRIC_PROJECT_ID} | set(operator_held_projects())
    env = os.environ.get("AGENT_FABRIC_WORKING_COPY")
    if env:
        pid = _project_of_env_working_copy(env)
        if pid:
            candidates.add(pid)
    for pid in candidates:
        if pid in found:
            continue
        try:
            if os.path.isdir(project_memory_root(pid)):
                found.add(pid)
        except LookupError:
            continue
    return sorted(found)


def class_home(klass: str, role: str, project: str | None = None) -> str:
    """The directory a slice of `klass` for `role` belongs in."""
    if klass in IDENTITY_CLASSES:
        return role_dir(role)
    if klass in DOMAIN_CLASSES:
        return domain_dir(role)
    if klass in PROJECT_CLASSES or klass == "index":
        if not project:
            raise ValueError(f"class {klass!r} is project-scoped; no project given")
        return project_dir(project, role)
    raise ValueError(f"unknown knowledge class {klass!r}")


def slices_of(base: str, name: str) -> list[str]:
    """Paths (relative to `base`) for one tier-1 entry.

    Two shapes are accepted: a file (`<name>` or `<name>.md`) or a directory
    of `.md` slices, sorted by name. Naming only `workflow.md` once meant the
    directory shape — the one every role actually uses — never matched, and
    28 tier-1 slices loaded nowhere while nothing said so.
    """
    as_dir = os.path.join(base, name)
    if os.path.isdir(as_dir):
        return [os.path.join(name, e) for e in sorted(os.listdir(as_dir)) if e.endswith(".md")]
    for candidate in (name, f"{name}.md"):
        if os.path.isfile(os.path.join(base, candidate)):
            return [candidate]
    return []


def tier1_paths(role: str, project: str | None) -> list[str]:
    """The absolute paths a role's tier-1 classes resolve to, in order.
    No hook loads them: loading workflow slices at session start was
    measured and rejected (ADR-013 §7), and a session is given the
    charter, brief, remit and the index pointer instead. Kept because
    its tests pin where a role's charter, remit and project memory live.
    A role with nothing of a class, or no project context, simply yields
    fewer paths."""
    found = [os.path.join(role_dir(role), p) for p in slices_of(role_dir(role), "charter.md")]
    if project:
        remit = project_remit_path(project, role)
        if remit and os.path.isfile(remit):
            found.append(remit)
        try:
            base = project_dir(project, role)
        except LookupError:
            return found  # no working copy known: the project's memory is out of reach
        for name in TIER1[1:]:
            found += [os.path.join(base, p) for p in slices_of(base, name)]
    return found
