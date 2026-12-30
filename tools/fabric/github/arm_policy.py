"""tools/fabric/github/arm_policy.py — a repository's arming policy: how a pull request reaches the default branch,
how many work commits arm it at the review gate, and the GitHub settings that enforce the rest, as one document
whose shape is identities/schemas/arming.schema.json (the coordinator's). Step A (#196) made arm.py and pr_gate.py
read the 8 and the 16 through it; step C (this) makes it the schema's document, reads it for the repository's client,
and maps it onto GitHub for tools/fabric/github/repo_policy.py (fabric-repo-policy plan|verify|apply) and arm.py's drift
refusal.

WHERE A POLICY IS. Two layers, the second over the first:
  fleet     policies/arming.json in the fabric's tree (absent: DEFAULT below)
  repo      repos/<repo>.json in the settings repository of the repository's client, read from that repository's
            default branch through gh.py's contents API: never from a pull request's head or a working copy, so a PR
            cannot change the rules it is armed under. The client is projects/registry.json's `client` of the project
            whose remote is the repository (as workingcopy.canonical_remote compares them); the settings repository
            is projects/clients.json's `settings_repo` for it. A repository no registered project has, or no file
            for it (HTTP 404 with the settings repository itself answering): the fleet policy applies. A
            registered project whose client is missing, unknown or has no settings_repo is an error. Any other failure to
            read it — no answer, a refusal, a file that is not JSON, a settings repository that cannot be read —
            is PolicyUnavailable: an unreadable policy is never the default, because a default more permissive than
            the repository's own would arm what the repository meant to hold.
Objects merge recursively, scalars and lists replace. The fetched file is cached by the caller for one run
(`cache=`), never between runs. validate() holds the schema's shape and refuses what it does not allow: a typo must
not fall to the default.

commits.boundary_authority (a role slug; absent: none) names the role whose holder may authorize arming a
security-boundary change under boundary_min in the owner's place (arm.py --authorization, or a session that holds the
role); the review gate still applies. commits.below_min_authority (a role slug; absent: none) is the same for a PR under
its minimum that is no boundary change: the owner's word, said by a holder of that role. commits.authority_own_prs
(true or false; absent: false) is whether an authority may arm a PR of its own authorship: false refuses it, the owner's
word staying the only one there; true lets the session holding the role arm its own, for a repository whose authority
is also the role that opens most of its PRs.

commits.boundary_min. A security-boundary change not waived is judged against max(commits.min, commits.boundary_min):
the owner's word it needs under that many work commits is about the security boundary, not about the count of
commits (the owner, 2026-10-11, through fabric-coordinator's REPLY 01a12ab1). The fleet's value is the floor: a
repository's file may raise it and never lowers it below the fleet's, which load() enforces after the merge.

armed_status (a status context; null: off) ties an arming to one head on GitHub's side. fabric-pr arm posts it,
state success, on the head its gates read before it enables auto-merge, and render() makes the ruleset of an auto
repository require it, so a head pushed after the arming waits for an arming of its own whatever a workflow did with
auto-merge (audit F02). It is its own key, not an entry of required_checks: a repository's list replaces the fleet's,
and every repository that names its own checks would drop it. Its one name is fabric/armed: disarm-on-push reads that
context on the PR's head and cannot read a repository's policy, so another name would be an arming it takes off
(review of #454, F2).

threshold() IS THE ORDER OF SPECIFICITY: a stated class whose regex every file matches (commits.classes), then the
author's role (commits.roles; arm.py takes it only when presence reports the branch's login bound to it), then
commits.min; a boundary change gets the floor above and nothing lowers it.
render() IS THE MAPPING to GitHub: the repository fields and the ruleset body.
"""
from __future__ import annotations

import base64
import binascii
import copy
import json
import datetime
import os
import re
import sys
from typing import Any, Callable, Mapping, NamedTuple

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import gh  # noqa: E402
import roots  # noqa: E402
import workingcopy  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "guards"))
import branch_size  # noqa: E402  the count and its thresholds' cache have one definition (ADR-019 §5 rule 4)

REPO_NAME = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
ROLE_SLUG = re.compile(r"[a-z][a-z0-9-]*")
MODES = ("queue", "auto", "direct", "owner-only")
METHODS = ("merge", "squash", "rebase")
BELOW_MIN = ("owner-word", "refuse")
# Absent from DEFAULT on purpose: absent is "no authority", which a default role slug would not be.
AUTHORITY_KEYS = ("boundary_authority", "below_min_authority")
GROUPING = ("allgreen", "headgreen")
ARMED_STATUS = "fabric/armed"
UPDATE_TYPES = ("patch", "minor", "major")
# GitHub's repository fields for the merge methods: the merge commit's is the odd one out.
REPO_FIELD = {"merge": "allow_merge_commit", "squash": "allow_squash_merge", "rebase": "allow_rebase_merge"}
# Every repository field the policy decides (repository_fields), in the order fabric-repo-policy reports them.
REPOSITORY_FIELDS = ("allow_auto_merge", *REPO_FIELD.values(), "delete_branch_on_merge")
# The integration id of an App by its slug, for a ruleset's required check; one not here is asked of GitHub
# (apps/<slug>) by repo_policy.resolve_apps. github-actions is 15368 everywhere.
APP_IDS = {"github-actions": 15368}
# GitHub's own defaults for a merge queue, for what a policy leaves out.
QUEUE_DEFAULTS = {"grouping": "allgreen", "build": 5, "merge_max": 5, "merge_min": 1, "wait_minutes": 5, "check_timeout_minutes": 60}
RULESET_PARAMETERS = {"build": "max_entries_to_build", "merge_max": "max_entries_to_merge", "merge_min": "min_entries_to_merge",
                      "wait_minutes": "min_entries_to_merge_wait_minutes", "check_timeout_minutes": "check_response_timeout_minutes"}

# The fleet default, as policies/arming.json has it: what a tree without that file gets. codex is additional (agent-fabric
# ADR-055 rule 8): its review counts when present, and with neither a review nor an unavailable marker on the head it
# is absent and the arm proceeds on the required reviews (#264 F1).
DEFAULT: dict[str, Any] = {
    "mode": "auto",
    "method": "merge",
    "required_checks": [],
    "signatures": True,
    "protect": {"deletion": True, "force_push": True},
    "delete_branch_on_merge": False,
    "queue": {},
    "commits": {"min": 8, "advice_over": 16, "refuse_over": 32, "boundary_min": 8, "below_min": "owner-word", "roles": {}, "classes": {}},
    "reviews": ["claude"],
    "boundary_reviews": ["claude"],
    "additional_reviews": ["codex"],
    "bots": {},
    "github": {"ruleset": "fabric arming policy"},
    "armed_status": ARMED_STATUS,
}
# The review engines (agent-fabric ADR-053 rule 6): "claude" is the review class's `fabric-pr post-review ... --model
# fable`; "codex" is one posted with `--model codex`.
ENGINES = ("claude", "codex")
# `description` is for the reader of the file (the schema allows it, a non-empty string, and nothing else beside the keys).
IGNORED_KEYS = ("description",)


class PolicyError(ValueError):
    """A policy document that is not one: the message names the file and the key."""


class PolicyUnavailable(Exception):
    """The repository's policy could not be read at all (not: it has none). Never answered with the default."""


def is_repo_name(v: Any) -> bool:
    """An <owner>/<name> as GitHub spells one; `.` and `..` are no owner or name, and they are what a path walks by."""
    return isinstance(v, str) and REPO_NAME.fullmatch(v) is not None and all(part not in (".", "..") for part in v.split("/"))


def _int(v: Any, low: int = 1) -> bool:
    """A whole number of at least `low`: JSON's `1.0` is the integer 1 to the schema, and is here."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and v not in (float("inf"), float("-inf")) \
        and int(v) == v and v >= low


def _whole(table: dict, key: str) -> None:
    if key in table:
        table[key] = int(table[key])


def merge(base: Any, over: Any) -> Any:
    """Objects merge recursively; anything else in `over` replaces `base`."""
    if isinstance(base, dict) and isinstance(over, dict):
        out = dict(base)
        for k, v in over.items():
            out[k] = merge(base[k], v) if k in base else copy.deepcopy(v)
        return out
    return copy.deepcopy(over)


def normalize_classes(raw: Any, where: str = "classes", legacy: bool = False) -> dict[str, dict]:
    """{name: {paths, min}} as the schema has it, names lower-cased as a PR body's `Class:` line is read. `legacy`
    is a project's arm.json (with_classes): there {name: regex} is also a class, = {paths, min: 1}, and `min` may
    be left out. A policy file is the schema's: both keys, an object."""
    if not isinstance(raw, dict):
        raise PolicyError(f"{where} is not an object of class names")
    out = {}
    for name, spec in raw.items():
        name = str(name).lower()
        if not name or "\n" in name:
            raise PolicyError(f"{where}: {name!r} is not a class name")
        if legacy and isinstance(spec, str):
            spec = {"paths": spec, "min": 1}
        required = {"paths"} if legacy else {"paths", "min"}
        if not isinstance(spec, dict) or set(spec) - {"paths", "min"} or required - set(spec) or not isinstance(spec.get("paths"), str) or not spec["paths"]:
            raise PolicyError(f"{where}.{name} is not an object with `paths` and `min`")
        floor = spec.get("min", 1)
        if not _int(floor):
            raise PolicyError(f"{where}.{name}.min is not a whole number of at least 1")
        try:
            re.compile(spec["paths"])
        except re.error as e:
            raise PolicyError(f"{where}.{name}.paths is not a regex ({e})") from None
        if name in out:
            raise PolicyError(f"{where}: class {name!r} is named twice")
        out[name] = {"paths": spec["paths"], "min": int(floor)}
    return out


def _only_keys(value: Any, allowed: tuple, where: str) -> dict:
    if not isinstance(value, dict) or set(value) - set(allowed):
        raise PolicyError(f"{where} is not an object of {', '.join(allowed)}")
    return value


def _check_description(doc: dict, where: str) -> None:
    if "description" in doc and not (isinstance(doc["description"], str) and doc["description"]):
        raise PolicyError(f"{where}: description is not a non-empty string")


def validate(doc: Any, where: str = "the policy") -> dict:
    """The document, completed from the default and checked against the schema's shape (a copy). Raises
    PolicyError naming `where` and the key."""
    if not isinstance(doc, dict):
        raise PolicyError(f"{where} is not an object")
    unknown = sorted(set(doc) - set(DEFAULT) - set(IGNORED_KEYS))
    if unknown:
        raise PolicyError(f"{where}: unknown key(s) {', '.join(unknown)}; the keys are {', '.join(DEFAULT)}")
    _check_description(doc, where)
    p = merge(DEFAULT, {k: v for k, v in doc.items() if k not in IGNORED_KEYS})
    if p["mode"] not in MODES:
        raise PolicyError(f"{where}: mode is {p['mode']!r}, not one of {', '.join(MODES)}")
    if p["method"] not in METHODS:
        raise PolicyError(f"{where}: method is {p['method']!r}, not one of {', '.join(METHODS)}")
    checks = p["required_checks"]
    if not isinstance(checks, list):
        raise PolicyError(f"{where}: required_checks is not a list")
    seen = set()
    for c in checks:
        if not isinstance(c, dict) or set(c) - {"context", "app"} or not isinstance(c.get("context"), str) or not c["context"]:
            raise PolicyError(f"{where}: required_checks: {c!r} is not {{\"context\": a check name, \"app\": an App slug}}")
        if "app" in c and not (isinstance(c["app"], str) and c["app"]):
            raise PolicyError(f"{where}: required_checks: app {c['app']!r} is not an App's name")
        key = (c["context"], c.get("app"))
        if key in seen:
            raise PolicyError(f"{where}: required_checks names {c['context']!r} twice")
        seen.add(key)
    if not isinstance(p["signatures"], bool) or not isinstance(p["delete_branch_on_merge"], bool):
        raise PolicyError(f"{where}: signatures and delete_branch_on_merge are true or false")
    protect = _only_keys(p["protect"], ("deletion", "force_push"), f"{where}: protect")
    if not all(isinstance(v, bool) for v in protect.values()):
        raise PolicyError(f"{where}: protect.deletion and protect.force_push are true or false")
    q = _only_keys(p["queue"], tuple(QUEUE_DEFAULTS), f"{where}: queue")
    if q.get("grouping", "allgreen") not in GROUPING:
        raise PolicyError(f"{where}: queue.grouping is one of {', '.join(GROUPING)}")
    for k in QUEUE_DEFAULTS:
        if k != "grouping" and k in q:
            if not _int(q[k]):
                raise PolicyError(f"{where}: queue.{k} is not a whole number of at least 1")
            _whole(q, k)
    c = _only_keys(p["commits"], (*DEFAULT["commits"], *AUTHORITY_KEYS, "authority_own_prs"), f"{where}: commits")
    for key in AUTHORITY_KEYS:
        if key in c and not (isinstance(c[key], str) and ROLE_SLUG.fullmatch(c[key])):
            raise PolicyError(f"{where}: commits.{key} is not a role slug")
    if "authority_own_prs" in c and not isinstance(c["authority_own_prs"], bool):
        raise PolicyError(f"{where}: commits.authority_own_prs is true or false")
    for k in ("min", "advice_over", "refuse_over", "boundary_min"):
        if not _int(c[k]):
            raise PolicyError(f"{where}: commits.{k} is not a whole number of at least 1")
        _whole(c, k)
    # After the merge with the default, so a repository that sets only one of the two is judged against the other's value.
    if c["refuse_over"] <= c["advice_over"]:
        raise PolicyError(f"{where}: commits.refuse_over ({c['refuse_over']}) is not above commits.advice_over "
                          f"({c['advice_over']}): a branch is advised to land before it is refused")
    if c["below_min"] not in BELOW_MIN:
        raise PolicyError(f"{where}: commits.below_min is {c['below_min']!r}, not one of {', '.join(BELOW_MIN)}")
    if not isinstance(c["roles"], dict):
        raise PolicyError(f"{where}: commits.roles is not an object of role slugs")
    for slug, spec in c["roles"].items():
        if not ROLE_SLUG.fullmatch(str(slug)):
            raise PolicyError(f"{where}: commits.roles: {slug!r} is not a role slug")
        if not isinstance(spec, dict) or set(spec) != {"min"} or not _int(spec["min"]):
            raise PolicyError(f"{where}: commits.roles.{slug} is not {{\"min\": a whole number of at least 1}}")
        _whole(spec, "min")
    c["classes"] = normalize_classes(c["classes"], f"{where}: commits.classes")
    for key in ("reviews", "boundary_reviews"):
        engines = p[key]
        if not isinstance(engines, list) or not engines or any(e not in ENGINES for e in engines) or len(set(engines)) != len(engines):
            raise PolicyError(f"{where}: {key} is a non-empty list of distinct engines drawn from {', '.join(ENGINES)}")
    extra = p["additional_reviews"]
    if not isinstance(extra, list) or any(e not in ENGINES for e in extra) or len(set(extra)) != len(extra):
        raise PolicyError(f"{where}: additional_reviews is a list of distinct engines drawn from {', '.join(ENGINES)}")
    # An engine the change requires is required, whichever list also names it (additional_engines): a repository
    # that makes codex required over a fleet that lists it as additional must not also have to empty that list.
    bots = _only_keys(p["bots"], ("dependabot",), f"{where}: bots")
    if "dependabot" in bots:
        d = _only_keys(bots["dependabot"], ("arm", "ecosystems"), f"{where}: bots.dependabot")
        if "arm" not in d or not isinstance(d["arm"], list) or any(x not in UPDATE_TYPES for x in d["arm"]) or len(set(d["arm"])) != len(d["arm"]):
            raise PolicyError(f"{where}: bots.dependabot.arm is a list drawn from {', '.join(UPDATE_TYPES)}")
        eco = d.get("ecosystems", [])
        if not isinstance(eco, list) or not all(isinstance(x, str) and x for x in eco) or len(set(eco)) != len(eco):
            raise PolicyError(f"{where}: bots.dependabot.ecosystems is a list of distinct package ecosystems")
    g = _only_keys(p["github"], ("ruleset", "branch"), f"{where}: github")
    for k, v in g.items():
        if not isinstance(v, str) or not v:
            raise PolicyError(f"{where}: github.{k} is not a name")
    # One name: disarm-on-push keeps an arming only when the head carries this very context, and reads no policy.
    a = p["armed_status"]
    if a not in (None, ARMED_STATUS):
        raise PolicyError(f"{where}: armed_status is {ARMED_STATUS!r} (the context disarm-on-push reads) or null")
    return p


def armed_status(policy: dict) -> str | None:
    """The context fabric-pr arm posts on the head it arms, or None where the repository turns it off."""
    return policy.get("armed_status")


def _read_json_file(path: str) -> Any:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        raise PolicyError(f"{path} cannot be read ({type(e).__name__}: {e})") from None


def fleet_policy(root: str | None = None) -> dict:
    """DEFAULT, with policies/arming.json over it when the fabric has one."""
    path = roots.policy("arming.json", root=root)
    doc = _read_json_file(path)
    if doc is None:
        return validate({})
    return validate(doc, path)


def default() -> dict:
    """The built-in policy, for a caller with no repository to load for."""
    return validate({})


def project_of(registry: Any, repo: str) -> tuple[str, dict] | None:
    """The registry project whose remote is `repo` ("<owner>/<name>", compared without case), or None."""
    projects = registry.get("projects") if isinstance(registry, dict) else None
    if not isinstance(projects, dict):
        raise PolicyUnavailable("projects/registry.json has no projects map")
    # The registry's own comparison (workingcopy.canonical_remote): the scheme, the user, a trailing .git or space,
    # a host's case are not part of which repository a remote names. A second reading of remotes could miss a
    # registered project, and a registered project must never be given the fleet policy by a spelling.
    want = workingcopy.canonical_remote(f"https://github.com/{repo}")
    for pid, spec in projects.items():
        for remote in (spec.get("remotes") if isinstance(spec, dict) else None) or []:
            if want and workingcopy.canonical_remote(str(remote)) == want:
                return pid, spec
    return None


def settings_repo_of(registry: Any, clients: Any, repo: str) -> str | None:
    """The settings repository of `repo`'s client; None when the repository is not a registered project's (then the
    fleet policy applies). A registered project whose client is missing, unknown or names no settings repository
    is an error, said loudly: the policy of a repository the fabric knows is somewhere, and falling back to the
    fleet's would arm it by rules its owner did not write."""
    found = project_of(registry, repo)
    if found is None:
        return None
    pid, spec = found
    client = spec.get("client")
    if not isinstance(client, str) or not client:
        raise PolicyError(f"projects/registry.json: project {pid} (the remote of {repo}) names no client, so its settings repository is unknown")
    entry = clients.get("clients", {}).get(client) if isinstance(clients, dict) and isinstance(clients.get("clients"), dict) else None
    if not isinstance(entry, dict):
        raise PolicyError(f"projects/clients.json has no client {client!r}, which project {pid} ({repo}) names")
    value = entry.get("settings_repo")
    if value is None:
        raise PolicyError(f"projects/clients.json: client {client!r} (project {pid}, {repo}) has no settings_repo")
    if not is_repo_name(value):
        raise PolicyError(f"projects/clients.json: {client}'s settings_repo is not an <owner>/<name>")
    return value


def fetch_contents_at(settings: str, path: str, where: str, api: Callable[..., Any]) -> tuple[Any] | None:
    """The contents API's answer for `path` in the settings repository's default branch, in a 1-tuple (an answer may
    itself be None, which is not absence), or None when it has none (404 while the settings repository itself
    answers). Every other failure raises PolicyUnavailable, naming `where`. One rule for every file kept there, so
    two readers never disagree on what absent means."""
    try:
        # No `ref`: the contents API reads the default branch, which is the point.
        return (api(f"repos/{settings}/contents/{path}"),)
    except gh.GhError as e:
        if e.status != 404:
            raise PolicyUnavailable(f"{where} could not be read ({e.reason})") from None
        # A 404 is also what a token that cannot see a private repository, or a repository that is not there,
        # gets: the file is absent only if the repository itself answers.
        try:
            api(f"repos/{settings}")
        except gh.GhError as e2:
            raise PolicyUnavailable(f"{settings} cannot be read ({e2.reason}); {where} is not known to be absent") from None
        return None


def _fetch_contents(settings: str, repo: str, suffix: str, api: Callable[..., Any]) -> tuple[Any, str] | None:
    """(the contents API's answer, a label for messages) for repos/<repo name><suffix> in the settings repository's
    default branch, or None when it has none. One reader for the policy and the repository's git.md, so the two
    never disagree on what absent means."""
    if not is_repo_name(repo):
        raise PolicyUnavailable(f"{repo!r} is not an <owner>/<name>")
    name = repo.split("/", 1)[1]
    where = f"{settings} repos/{name}{suffix}"
    got = fetch_contents_at(settings, f"repos/{name}{suffix}", where, api)
    return None if got is None else (got[0], where)


def fetch_repo_policy(settings: str, repo: str, api: Callable[..., Any] = gh.api) -> dict | None:
    """repos/<repo name>.json from the settings repository's default branch, or None when it has none (404 while the
    settings repository itself answers). Every other failure raises PolicyUnavailable."""
    got = _fetch_contents(settings, repo, ".json", api)
    if got is None:
        return None
    answer, where = got
    try:
        if not isinstance(answer, dict) or answer.get("type") != "file" or answer.get("encoding") != "base64":
            raise ValueError("not a file")
        doc = json.loads(base64.b64decode(answer["content"], validate=False).decode("utf-8"))
    except (ValueError, KeyError, TypeError, binascii.Error, UnicodeDecodeError) as e:
        raise PolicyUnavailable(f"{where} is not a JSON file ({type(e).__name__})") from None
    if not isinstance(doc, dict):
        raise PolicyUnavailable(f"{where} is not an object")
    return doc


# One bound for a git.md: the fetch refuses a longer one, and git_rules reads the copy and each layer file under the same
# number, so a text the fetch would not take is not given to a session by hand-writing it either.
GIT_MD_LIMIT = 256 * 1024


def fetch_repo_git_md(settings: str, repo: str, api: Callable[..., Any] = gh.api) -> str | None:
    """repos/<repo name>.git.md, the repository's own git rules (agent-fabric ADR-019 §5 rule 9), from the settings
    repository's default branch: its text, or None when it has none. PolicyUnavailable for every other outcome,
    an empty file included: a file that says nothing is not the owner's rules."""
    got = _fetch_contents(settings, repo, ".git.md", api)
    if got is None:
        return None
    answer, where = got
    try:
        if not isinstance(answer, dict) or answer.get("type") != "file" or answer.get("encoding") != "base64":
            raise ValueError("not a file")
        text = base64.b64decode(answer["content"], validate=False).decode("utf-8")
    except (ValueError, KeyError, TypeError, binascii.Error, UnicodeDecodeError) as e:
        raise PolicyUnavailable(f"{where} is not a text file ({type(e).__name__})") from None
    if len(text.encode("utf-8")) > GIT_MD_LIMIT:
        raise PolicyUnavailable(f"{where} is over {GIT_MD_LIMIT} bytes")
    if not text.strip():
        raise PolicyUnavailable(f"{where} is empty")
    return text


def _registry_and_clients(root: str | None, registry: Any, clients: Any) -> tuple[Any, Any]:
    """The registry and the clients file, each as given or read; one reader for every way of finding a policy, so
    two of them can never see different registries."""
    if registry is None:
        try:
            registry = workingcopy.load_registry()
        except (OSError, ValueError) as e:
            raise PolicyUnavailable(f"projects/registry.json cannot be read ({e})") from None
    if clients is None:
        clients = _read_json_file(os.path.join(roots.projects_dir(root=root), "clients.json")) or {}
    return registry, clients


def _compose(fleet: dict, doc: dict | None, settings: str | None, repo: str) -> dict:
    policy = fleet
    if doc is not None:
        where = f"{settings} repos/{repo.split('/', 1)[1]}.json"
        # The merge below leaves IGNORED_KEYS out of the policy, so validate() never sees the description: check it here.
        _check_description(doc, where)
        policy = validate(merge(fleet, {k: v for k, v in doc.items() if k not in IGNORED_KEYS}), where)
        # A repository may raise the boundary's minimum and never lower it below the fleet's.
        policy["commits"]["boundary_min"] = max(policy["commits"]["boundary_min"], fleet["commits"]["boundary_min"])
    return policy


def sets_policy(doc: dict | None) -> bool:
    """Whether a repos/<name>.json carries any policy key. A file of only IGNORED_KEYS (a description) states no
    policy, so it is no owner's word: applying the fleet default for it would replace the repository's queue and
    required checks exactly as for an absent file."""
    return doc is not None and any(k not in IGNORED_KEYS for k in doc)


def load_with_file(repo: str, *, root: str | None = None, registry: Any = None, clients: Any = None,
                   api: Callable[..., Any] = gh.api) -> tuple[dict, str | None, dict | None]:
    """(the policy, the settings repository, the repos/<name>.json document or None when absent) for `repo`, from ONE
    fetch of that file, so what a caller is told of the source is what the policy was built from. (policy, None, None)
    for a repository that is no registered project's, which gets the fleet's policy by definition. Not cached (load
    has the cache)."""
    fleet = fleet_policy(root)
    registry, clients = _registry_and_clients(root, registry, clients)
    settings = settings_repo_of(registry, clients, repo)
    doc = fetch_repo_policy(settings, repo, api) if settings else None
    return _compose(fleet, doc, settings, repo), settings, doc


def load_with_source(repo: str, *, root: str | None = None, registry: Any = None, clients: Any = None,
                     api: Callable[..., Any] = gh.api) -> tuple[dict, str | None, bool]:
    """(the policy, the settings repository, whether its repos/<name>.json sets a policy) for `repo`.
    (policy, None, False) for a repository that is no registered project's; (fleet, settings, False) for a registered
    one whose file is absent or only describes, which is not the same: its owner wrote a policy that is not there
    yet, and the fleet's would replace its queue and required checks."""
    policy, settings, doc = load_with_file(repo, root=root, registry=registry, clients=clients, api=api)
    return policy, settings, sets_policy(doc)


def load(repo: str | None, *, root: str | None = None, registry: Any = None, clients: Any = None,
         api: Callable[..., Any] = gh.api, cache: dict | None = None) -> dict:
    """The policy for `repo` ("<owner>/<name>"; None: the fleet's). `cache` is the caller's dict, for one run: a
    repository's file is fetched once. PolicyError for a document that is not valid, PolicyUnavailable when the
    repository's file could not be read."""
    fleet = fleet_policy(root)
    if not repo:
        return fleet
    if cache is not None and repo in cache:
        return copy.deepcopy(cache[repo])
    registry, clients = _registry_and_clients(root, registry, clients)
    settings = settings_repo_of(registry, clients, repo)
    doc = fetch_repo_policy(settings, repo, api) if settings else None
    policy = _compose(fleet, doc, settings, repo)
    if settings:
        write_threshold_cache(repo, policy, git_md_state(settings, repo, api))
    if cache is not None:
        cache[repo] = copy.deepcopy(policy)
    return policy


def git_md_state(settings: str, repo: str, api: Callable[..., Any]) -> dict:
    """What this read found of the repository's git.md, for the account's copy: {"state": "present", "text": …},
    {"state": "absent"} or {"state": "unreadable", "why": …}. Never raises: the policy was read, and a git.md that
    cannot be is said in the copy, where the renderer turns it into a line (ADR-019 §5 rule 9)."""
    try:
        text = fetch_repo_git_md(settings, repo, api)
    except PolicyUnavailable as e:
        return {"state": "unreadable", "why": str(e)}
    except Exception as e:  # noqa: BLE001 — a caller's api (pr_counts' budgeted one) raises what GhError is not
        return {"state": "unreadable", "why": f"{type(e).__name__}: {e}"}
    return {"state": "absent"} if text is None else {"state": "present", "text": text}


def write_copy(repo: str, policy: dict, git_md: dict | None = None) -> None:
    """Leave this account's reading of the repository's merged policy, and of its git.md, where the commit-msg hook,
    the session-start line and the git-rules renderer find them without a GitHub call. One file, one atomic
    replace: the policy and the text a session is given were read together. advice_over and refuse_over stay at
    the top, beside `policy`, because branch_size (the guards' code, not this module's to change) reads them there.
    Atomic, so a hook never reads half a file. The copy's one writer: OSError, ValueError, RuntimeError or KeyError
    for a copy that could not be written, which write_threshold_cache says and refresh_copy turns into its refusal."""
    path = branch_size.cache_path(repo)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    doc = {"repository": repo, "read_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "advice_over": policy["commits"]["advice_over"], "refuse_over": policy["commits"]["refuse_over"],
           "policy": policy, "git_md": git_md if git_md is not None else {"state": "unreadable", "why": "not read"}}
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_threshold_cache(repo: str, policy: dict, git_md: dict | None = None) -> None:
    """write_copy for the load: a failure is said and never fails it, since the policy itself was read."""
    try:
        write_copy(repo, policy, git_md)
    except (OSError, ValueError, RuntimeError, KeyError) as e:
        print(f"arm_policy: the branch-size copy for {repo} was not written: {e}", file=sys.stderr)


class Refreshed(NamedTuple):
    settings: str
    policy_file: str  # "present", "absent" or "describes only" (sets_policy's distinction)
    git_md: dict


def refresh_copy(repo: str, *, root: str | None = None, registry: Any = None, clients: Any = None,
                 api: Callable[..., Any] = gh.api) -> Refreshed:
    """Read `repo`'s policy and git.md as load does and replace the account's copy through write_copy, the
    copy's one writer. PolicyUnavailable, the copy left as it was, for a read that fails and for a repository that is no
    registered project's (load writes none for it either, and there is no copy to refresh). A git.md that cannot be read fails the refresh:
    load records it as unreadable so a run goes on, but a command asked to refresh must not replace a good text with
    the absence of one."""
    policy, settings, doc = load_with_file(repo, root=root, registry=registry, clients=clients, api=api)
    if not settings:
        raise PolicyUnavailable(f"no copy is kept for {repo}: it is no registered project's")
    git_md = git_md_state(settings, repo, api)
    if git_md["state"] == "unreadable":
        raise PolicyUnavailable(f"{git_md.get('why', 'no reason recorded')}")
    try:
        write_copy(repo, policy, git_md)
    except (OSError, ValueError, RuntimeError, KeyError) as e:
        raise PolicyUnavailable(f"the copy could not be written ({type(e).__name__}: {e})") from None
    return Refreshed(settings, "absent" if doc is None else "present" if sets_policy(doc) else "describes only", git_md)


def with_classes(policy: dict, classes: dict[str, str]) -> dict:
    """The policy with a project's older arm.json classes ({name: regex}) added under the policy's own: a class
    the policy states wins."""
    out = copy.deepcopy(policy)
    out["commits"]["classes"] = {**normalize_classes(classes, "arm.json classes", legacy=True), **policy["commits"]["classes"]}
    return out


def threshold(policy: dict, role: str | None, cls: str | None, boundary: bool) -> int:
    """The work commits at which this pull request arms at the review gate. `cls` is the stated class whose
    regex every changed file matches (the caller checked), or empty; `boundary` is a security-boundary change not
    waived. Most specific first: class, role, repository; a boundary change gets max(commits.min,
    commits.boundary_min) and nothing lowers it."""
    c = policy["commits"]
    if boundary:
        return max(c["min"], c["boundary_min"])
    if cls:
        if cls not in c["classes"]:
            raise PolicyError(f"the policy has no class {cls!r}")
        return c["classes"][cls]["min"]
    spec = c["roles"].get(role) if role else None
    return spec["min"] if spec else c["min"]


def required_engines(policy: dict, boundary: bool) -> list[str]:
    """The review engines this pull request needs, in ENGINES order: the policy's `reviews`, and for a security-boundary
    change not waived also its `boundary_reviews` (a waived boundary is judged as no boundary, as for the count)."""
    wanted = set(policy["reviews"]) | (set(policy["boundary_reviews"]) if boundary else set())
    return [e for e in ENGINES if e in wanted]


def additional_engines(policy: dict, boundary: bool) -> list[str]:
    """The engines this pull request asks for beyond the required ones, in ENGINES order: each is satisfied by its
    review of the head or, when it could not run, by its unavailable marker for that head (engines_unavailable); with
    neither it is absent and never blocks the arm (arm.check_engines).
    One that required_engines names for this change is required there, not additional, whichever list names it too."""
    required = required_engines(policy, boundary)
    return [e for e in ENGINES if e in policy["additional_reviews"] and e not in required]


def engines_unavailable(rows: Any, head: str) -> dict[str, str]:
    """{engine: reason} from pr-review-status --json's unavailable.rows: the markers naming `head` in full, on a
    review object of that head (a marker for another head, or one re-anchored onto this one, says nothing of it)."""
    return {r["engine"]: str(r.get("reason") or "") for r in rows or []
            if isinstance(r, dict) and isinstance(r.get("engine"), str) and r.get("head") == head and head
            and r.get("commit_sha8") == head[:8]}


def engines_on_head(rows: Any, head: str) -> set[str]:
    """The engines with a review of `head` among pr-review-status --json's blind.rows: the reading fabric-pr arm gates
    on, and the gate and counts report. A row with no engine is the review class's: reviews posted before the field
    existed were all Claude's."""
    return {r.get("engine", "claude") for r in rows or [] if isinstance(r, dict) and r.get("commit_sha8") == head[:8]}


# What a summary opens with when every required engine has reviewed the head, and only then: three PRs were reported
# ready from a gate line that said it while one of the two engines the arm requires had not (REQUEST 01a13693).
HEAD_REVIEWED = "head reviewed"


def review_summary(have: set[str], required: list[str], head: str, boundary_only: list[str] = (), unread: str = "",
                   additional: list[str] = (), unavailable: dict[str, str] | None = None) -> str:
    """"claude ✓ codex absent (head 6bc0ad18)", one mark per engine, opened by "head reviewed: " when every required
    engine has reviewed. `boundary_only` engines (a policy's boundary_reviews beyond its reviews, for a reader that
    does not judge the boundary) are marked and not required. `additional` engines are marked "✓", "unavailable
    (<reason>)" when `unavailable` has their marker for this head, or "absent" with neither. When `boundary_only`
    names one too, arm requires its review of a boundary and no marker stands in: "✗ (boundary only)" replaces
    "absent", or follows "unavailable (<reason>)". They never block, so the line opens "head reviewed" when every
    required engine is "✓" (#264 F1: the gate must not show blocked what arm arms).
    `unread` is why the policy could not be read, when every engine was required for that reason: said on the line,
    or a missing engine reads as the repository's own requirement."""
    unavailable = unavailable or {}
    marks = [f"{e} {'✓' if e in have else '✗'}" for e in required]
    extra = [e for e in additional if e not in required]

    def additional_mark(e: str) -> str:
        if e in have:
            return "✓"
        said = f"unavailable ({unavailable[e]})" if e in unavailable else None
        # A boundary's engine is not stood in for by its marker (arm requires its review there): the line says so.
        if e in boundary_only:
            return f"{said} ✗ (boundary only)" if said else "✗ (boundary only)"
        return said or "absent"
    marks += [f"{e} {additional_mark(e)}" for e in extra]
    marks += [f"{e} {'✓' if e in have else '✗'} (boundary only)" for e in boundary_only if e not in required and e not in extra]
    line = f"{' '.join(marks)} (head {head[:8]}{f'; policy unread, every engine required: {unread}' if unread else ''})"
    met = all(e in have for e in required)
    return f"{HEAD_REVIEWED}: {line}" if met else line


def is_head_reviewed(summary: str) -> bool:
    return summary.startswith(f"{HEAD_REVIEWED}:")


def ruleset_name(policy: dict) -> str:
    return policy["github"]["ruleset"]


def repository_fields(policy: dict) -> dict:
    """The repository fields the policy decides (REPOSITORY_FIELDS): auto-merge by the mode, delete-branch-on-merge,
    and only the policy's merge method allowed. The one source for them: render() asks them of GitHub, and
    fabric-repo-settings writes them, which once stated its own and allowed all three methods (REQUEST 01a139bb)."""
    p = validate(policy)
    return {"allow_auto_merge": p["mode"] in ("auto", "queue"),
            **{field: m == p["method"] for m, field in REPO_FIELD.items()},
            "delete_branch_on_merge": p["delete_branch_on_merge"]}


def render(policy: dict, apps: Mapping[str, int] | None = None) -> dict:
    """What the policy asks of GitHub: {"repository": the repository fields, "ruleset": the ruleset body or None}.
    `apps` maps an App slug to its integration id (APP_IDS by default; repo_policy asks GitHub for the rest). The
    mode decides: auto and queue turn auto-merge on, owner-only and direct off; direct has no server-side rule, so
    no ruleset."""
    p = validate(policy)
    ids = {**APP_IDS, **(apps or {})}
    repository = repository_fields(p)
    if p["mode"] == "direct":
        return {"repository": repository, "ruleset": None}
    rules: list[dict] = []
    if p["protect"].get("deletion"):
        rules.append({"type": "deletion"})
    if p["protect"].get("force_push"):
        rules.append({"type": "non_fast_forward"})
    rules.append({"type": "pull_request", "parameters": {
        "allowed_merge_methods": [p["method"]], "dismiss_stale_reviews_on_push": False, "require_code_owner_review": False,
        "require_last_push_approval": False, "required_approving_review_count": 0, "required_review_thread_resolution": False}})
    entries = []
    for c in p["required_checks"]:
        entry: dict[str, Any] = {"context": c["context"]}
        if "app" in c:
            if c["app"] not in ids:
                raise PolicyError(f"no integration id is known for the App {c['app']!r} (repo_policy asks GitHub for it)")
            entry["integration_id"] = ids[c["app"]]
        entries.append(entry)
    # Auto alone: a queue merges its own merge-group commit, which carries no arming's status, and an owner-only
    # repository is merged by the owner's hand with nothing posting it; required there, it would hold every merge.
    # Any App: arm posts it with the session's own token, which is no App's.
    armed = armed_status(p)
    if armed and p["mode"] == "auto" and all(e["context"] != armed for e in entries):
        entries.append({"context": armed})
    if entries:
        rules.append({"type": "required_status_checks", "parameters": {
            "strict_required_status_checks_policy": False, "do_not_enforce_on_create": False, "required_status_checks": entries}})
    if p["mode"] == "queue":
        q = {**QUEUE_DEFAULTS, **p["queue"]}
        rules.append({"type": "merge_queue", "parameters": {
            "merge_method": p["method"].upper(), "grouping_strategy": q["grouping"].upper(),
            **{RULESET_PARAMETERS[k]: q[k] for k in RULESET_PARAMETERS}}})
    if p["signatures"]:
        rules.append({"type": "required_signatures"})
    branch = p["github"].get("branch")
    return {"repository": repository,
            "ruleset": {"name": ruleset_name(p), "target": "branch", "enforcement": "active",
                        "conditions": {"ref_name": {"include": [f"refs/heads/{branch}" if branch else "~DEFAULT_BRANCH"], "exclude": []}},
                        "bypass_actors": [], "rules": rules}}
