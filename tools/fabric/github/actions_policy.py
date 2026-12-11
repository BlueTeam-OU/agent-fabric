"""tools/fabric/github/actions_policy.py — an organisation's Actions policies against what GitHub holds: `fabric-repo-policy
actions plan` says what GitHub would have to change to match the file, `verify` fails when it differs, `apply` writes it.

  fabric-repo-policy actions plan   <org> [--json]         exit 0; the differences, or that GitHub matches
  fabric-repo-policy actions verify <org> [--json]         exit 0 when GitHub matches the file, 1 on any difference
                                                           (an unmanaged policy is one), 2 for what could not be read
                                                           and when there is no file
  fabric-repo-policy actions apply  <org> [--yes] [--json] the plan; with --yes, POSTs a policy GitHub lacks and PUTs one
                                                           that differs, then reads back. exit 0 when the read-back
                                                           matches (or with no --yes), 1 when a write was refused or
                                                           the read-back still differs, 2 as verify. An unmanaged policy
                                                           is reported and left alone, and does not make apply exit 1:
                                                           apply never deletes, so it cannot be what apply failed to fix.

WHERE THE FILE IS. orgs/<org>.json, <org> spelled as the registry's remotes spell it (org_home), in the default branch
of the settings repository of the client whose registered projects' first remote is in <org> (settings_repo_of_org);
never a working copy or a pull request's head. No such file (404 while the settings repository itself answers) is its
own outcome, neither a match nor a difference: plan says there is no file and lists GitHub's policies as unmanaged (exit
0); verify exits 2, not 1, because 1 says apply would remove the difference and apply cannot write without the file;
apply refuses (exit 2, nothing written). --json carries "policy_file": "absent" and "drift": null; with a file,
"present". A file that cannot be read, is not JSON or fails problems() is an error (2), never "no file".

THE FILE. {"description": str, "actions_policies": [ {name, description, enforcement, conditions, rules} ]}, shape in
problems(). `description` (the file's and each policy's) is ours: it is never sent to GitHub. Unknown keys are refused
at every level this module knows, so a typo does not fall through to GitHub's default: the file, each policy, its
conditions, each rule, and the parameters of restrict_action_events (allowed_events only). Another rule type's
parameters are GitHub's to define and are only checked to be an object.

What is compared, matched by name: the policy's presence on GitHub and, GitHub's side, absence from the file; its
enforcement; each of the conditions repository_name and workflow_path, include and exclude, as sets (an absent condition
is {"include": [], "exclude": []}); its rules by type, a rule GitHub has that the file does not want and one the file
wants that GitHub lacks, and for each rule the parameters the file states, a list as a set. GitHub adds fields of its
own (id, node_id, timestamps, links): not differences. A read that fails is an error, never "no difference".

GitHub's API version for this endpoint is 2026-03-10 (X-GitHub-Api-Version), which gh.api cannot send, so this module
carries its own small caller.
"""
from __future__ import annotations

import base64
import binascii
import json
import os
import re
import sys
from typing import Any, Callable

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import gh  # noqa: E402
import workingcopy  # noqa: E402
from github import arm_policy  # noqa: E402

API_VERSION = "2026-03-10"
ENFORCEMENTS = ("active", "disabled", "evaluate")
CONDITION_KEYS = ("repository_name", "workflow_path")
# What GitHub calls an organisation's login; it forms a request path, so nothing else may.
ORG_LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
UNMANAGED = "(unmanaged)"


class Unreadable(Exception):
    """The file or GitHub's side could not be read or judged: nothing is known of the difference."""


def api(path: str, *, method: str = "GET", body: dict | list | None = None, paginate: bool = False,
        items_key: str | None = None) -> Any:
    """gh.api with the API-version header, which gh.api cannot add (gh.py is not this module's to change). The same
    contract: the answer's JSON; a non-JSON answer is a transient GhError, since the call was accepted and its outcome
    is unread; with `paginate`, every page's list under `items_key` as one list."""
    what = f"gh api {method} {path.split('?')[0]}"
    args = ["api", path, "--method", method, "-H", f"X-GitHub-Api-Version: {API_VERSION}"]
    if paginate:
        args += ["--paginate", "--slurp"]
    if body is not None:
        args += ["--input", "-"]
    out = gh.run(args, input=json.dumps(body) if body is not None else None, what=what)
    try:
        data = json.loads(out) if out.strip() else None
    except ValueError:
        raise gh.GhError(what, "the answer is not JSON", transient=True) from None
    if paginate and isinstance(data, list):
        items: list = []
        for page in data:
            if isinstance(page, dict) and items_key and isinstance(page.get(items_key), list):
                items += page[items_key]
            else:
                raise gh.GhError(what, f"a page has no {items_key!r} list")
        return items
    return data


def _is_str_list(v: Any, nonempty: bool = False) -> bool:
    return isinstance(v, list) and (bool(v) or not nonempty) and all(isinstance(x, str) and x for x in v)


def _object_keys(v: Any, allowed: tuple, where: str, out: list[str]) -> bool:
    """False, with the problem recorded, when `v` is no object or has a key outside `allowed`."""
    if not isinstance(v, dict):
        out.append(f"{where} is not an object")
        return False
    unknown = sorted(set(v) - set(allowed))
    if unknown:
        out.append(f"{where}: unknown key(s) {', '.join(map(str, unknown))}; the keys are {', '.join(allowed)}")
    return True


def _rule_problems(rule: Any, where: str, out: list[str]) -> str | None:
    """The rule's type when it has one."""
    if not _object_keys(rule, ("type", "parameters"), where, out):
        return None
    kind = rule.get("type")
    if not isinstance(kind, str) or not kind:
        out.append(f"{where}: type is not a non-empty string")
        return None
    params = rule.get("parameters")
    if "parameters" in rule and not isinstance(params, dict):
        out.append(f"{where}: parameters is not an object")
    elif kind == "restrict_action_events":
        if not _is_str_list((params or {}).get("allowed_events"), nonempty=True):
            out.append(f"{where}: restrict_action_events needs parameters.allowed_events, a non-empty list of event "
                       "names")
        # A typo beside the real key would otherwise pass as stated and reach GitHub's default.
        if params is not None:
            _object_keys(params, ("allowed_events",), f"{where}: parameters", out)
    return kind


def _policy_problems(p: Any, where: str, out: list[str]) -> str | None:
    """The policy's name when it has one."""
    if not _object_keys(p, ("name", "description", "enforcement", "conditions", "rules"), where, out):
        return None
    name = p.get("name")
    if not isinstance(name, str) or not name:
        out.append(f"{where}: name is not a non-empty string")
        name = None
    if not isinstance(p.get("description"), str) or not p.get("description"):
        out.append(f"{where}: description is not a non-empty string")
    if p.get("enforcement") not in ENFORCEMENTS:
        out.append(f"{where}: enforcement is {p.get('enforcement')!r}, not one of {', '.join(ENFORCEMENTS)}")
    conditions = p.get("conditions")
    if _object_keys(conditions, CONDITION_KEYS, f"{where}: conditions", out):
        if not conditions:
            out.append(f"{where}: conditions names neither {' nor '.join(CONDITION_KEYS)}")
        for key, cond in conditions.items():
            at = f"{where}: conditions.{key}"
            # Both lists stated, as GitHub holds them: a half-stated condition would leave the other to a default.
            if _object_keys(cond, ("include", "exclude"), at, out):
                for side in ("include", "exclude"):
                    if not _is_str_list(cond.get(side)):
                        out.append(f"{at}.{side} is not a list of non-empty strings")
    rules = p.get("rules")
    if not isinstance(rules, list) or not rules:
        out.append(f"{where}: rules is not a non-empty list")
    else:
        seen: set[str] = set()
        for i, r in enumerate(rules):
            kind = _rule_problems(r, f"{where}: rules[{i}]", out)
            # Rules are matched by type: two of one type would compare one of them with nothing.
            if kind is not None and kind in seen:
                out.append(f"{where}: rules names {kind!r} twice")
            seen.add(kind or "")
    return name


def problems(doc: Any, where: str) -> list[str]:
    """Every way `doc` is not an orgs/<org>.json, each prefixed with `where`; [] when it is one."""
    out: list[str] = []
    if not _object_keys(doc, ("description", "actions_policies"), where, out):
        return out
    if not isinstance(doc.get("description"), str) or not doc.get("description"):
        out.append(f"{where}: description is not a non-empty string")
    if "actions_policies" in doc:
        listed = doc["actions_policies"]
        if not isinstance(listed, list):
            out.append(f"{where}: actions_policies is not a list")
        else:
            names: set[str] = set()
            for i, p in enumerate(listed):
                name = _policy_problems(p, f"{where}: actions_policies[{i}]", out)
                if name is not None and name in names:
                    out.append(f"{where}: actions_policies names {name!r} twice")
                names.add(name or "")
    return out


def settings_repo_of_org(org: str, registry: Any, clients: Any) -> str:
    """The one settings repository of the clients whose registered projects' first remote is in `org`. Several
    distinct ones, or none, are errors: the file's home is not guessed."""
    return org_home(org, registry, clients)[1]


def org_home(org: str, registry: Any, clients: Any) -> tuple[str, str]:
    """(the organisation as the registry's remotes spell it, settings_repo_of_org). `org` matches in any case, as
    GitHub's logins do, but the contents API is case-sensitive in a file path: orgs/<org>.json is named by the
    registered spelling, never the typed one, or a lowercase `org` reads a 404 for a file that is there. Remotes
    spelling it two ways are an error: which file name is meant is not guessed."""
    projects = registry.get("projects") if isinstance(registry, dict) else None
    if not isinstance(projects, dict):
        raise Unreadable("projects/registry.json has no projects map")
    found: set[str] = set()
    spellings: set[str] = set()
    for spec in projects.values():
        remotes = spec.get("remotes") if isinstance(spec, dict) else None
        parsed = workingcopy.parse_remote(str(remotes[0])) if isinstance(remotes, list) and remotes else None
        if parsed is None or parsed["host"] != "github.com":
            continue
        repo = parsed["path"]
        if not arm_policy.is_repo_name(repo) or repo.split("/", 1)[0].lower() != org.lower():
            continue
        spellings.add(repo.split("/", 1)[0])
        try:
            found.add(arm_policy.settings_repo_of(registry, clients, repo))
        except (arm_policy.PolicyError, arm_policy.PolicyUnavailable) as e:
            raise Unreadable(str(e)) from None
    if not found:
        raise Unreadable(f"no registered project's first remote is in {org}, so its settings repository is unknown")
    if len(spellings) > 1:
        raise Unreadable(f"the registered remotes spell {org} {len(spellings)} ways ({', '.join(sorted(spellings))}): "
                         f"which orgs/<org>.json is meant is not guessed")
    org = spellings.pop()
    if len(found) > 1:
        raise Unreadable(f"the projects in {org} name {len(found)} settings repositories ({', '.join(sorted(found))}): "
                         f"which one holds orgs/{org}.json is not guessed")
    return org, found.pop()


def fetch(settings: str, org: str, api: Callable[..., Any] = api) -> dict | None:
    """orgs/<org>.json from the settings repository's default branch, or None when it has none (404 while the
    settings repository itself answers). Unreadable for every other outcome, a file problems() refuses included."""
    path = f"orgs/{org}.json"
    where = f"{settings} {path}"
    try:
        got = arm_policy.fetch_contents_at(settings, path, where, api)
    except arm_policy.PolicyUnavailable as e:
        raise Unreadable(str(e)) from None
    if got is None:
        return None
    answer = got[0]
    try:
        if not isinstance(answer, dict) or answer.get("type") != "file" or answer.get("encoding") != "base64":
            raise ValueError("not a file")
        doc = json.loads(base64.b64decode(answer["content"], validate=False).decode("utf-8"))
    except (ValueError, KeyError, TypeError, binascii.Error, UnicodeDecodeError) as e:
        raise Unreadable(f"{where} is not a JSON file ({type(e).__name__})") from None
    found = problems(doc, where)
    if found:
        raise Unreadable("; ".join(found))
    return doc


def read_live(org: str, api: Callable[..., Any] = api) -> list[dict]:
    """Each policy the organisation holds, in full (the list answer carries neither conditions nor rules)."""
    base = f"orgs/{org}/actions/policies"
    try:
        listed = api(base, paginate=True, items_key="policies")
        if not isinstance(listed, list):
            raise ValueError("an answer of another shape")
        out = []
        for item in listed:
            pid = item.get("id") if isinstance(item, dict) else None
            if not isinstance(pid, int) or isinstance(pid, bool):
                raise ValueError("a listed policy carries no id")
            detail = api(f"{base}/{pid}")
            if not isinstance(detail, dict) or not isinstance(detail.get("name"), str):
                raise ValueError(f"the policy {pid} of another shape")
            out.append({**detail, "id": pid})
    except gh.GhError as e:
        raise Unreadable(f"{org}'s Actions policies cannot be read ({e.reason})") from None
    except ValueError as e:
        raise Unreadable(f"{org}'s Actions policies cannot be read ({e})") from None
    names = [p["name"] for p in out]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise Unreadable(f"{org} holds two Actions policies named {dup[0]!r}: they cannot be matched by name")
    return out


def _canon(v: Any) -> Any:
    """A value in which a list is compared as a set (order is no difference), nested lists too."""
    if isinstance(v, list):
        return sorted((_canon(x) for x in v), key=lambda x: json.dumps(x, sort_keys=True))
    if isinstance(v, dict):
        return {k: _canon(x) for k, x in v.items()}
    return v


def _condition(conditions: Any, key: str) -> dict[str, list]:
    cond = (conditions.get(key) if isinstance(conditions, dict) else None) or {}
    return {side: _canon(cond.get(side) or []) for side in ("include", "exclude")}


def _policy_differences(want: dict, have: dict) -> list[str]:
    n = want["name"]
    out = []
    if have.get("enforcement") != want["enforcement"]:
        out.append(f"policy {n!r} enforcement is {have.get('enforcement')!r}, the file wants {want['enforcement']!r}")
    for key in CONDITION_KEYS:
        w, h = _condition(want["conditions"], key), _condition(have.get("conditions"), key)
        for side in ("include", "exclude"):
            if w[side] != h[side]:
                out.append(f"policy {n!r} conditions.{key}.{side} is {h[side]!r}, the file wants {w[side]!r}")
    by_want = {r["type"]: r for r in want["rules"]}
    by_have = {r.get("type"): r for r in have.get("rules") or [] if isinstance(r, dict)}
    for t in sorted(by_want):
        if t not in by_have:
            out.append(f"policy {n!r} rule {t} is missing")
            continue
        for k, v in (by_want[t].get("parameters") or {}).items():
            got = (by_have[t].get("parameters") or {}).get(k)
            if _canon(got) != _canon(v):
                out.append(f"policy {n!r} rule {t}: {k} is {_canon(got)!r}, the file wants {_canon(v)!r}")
    for t in sorted(set(by_have) - set(by_want), key=str):
        out.append(f"policy {n!r} rule {t} is on the policy, and the file does not want it")
    return out


def differences(desired: list[dict], live: list[dict]) -> list[str]:
    """What GitHub holds that the file does not ask for, and what the file asks that GitHub does not hold, one line
    each: the file's policies in its order, then GitHub's unmanaged ones by name. An unmanaged line ends
    `(unmanaged)`."""
    have = {p.get("name"): p for p in live}
    out = []
    for want in desired:
        if want["name"] not in have:
            out.append(f"policy {want['name']!r} is missing on GitHub")
        else:
            out += _policy_differences(want, have[want["name"]])
    wanted = {p["name"] for p in desired}
    for name in sorted(set(have) - wanted, key=str):
        out.append(f"policy {name!r} is on GitHub and not in the file {UNMANAGED}")
    return out


def blocking(found: list[str]) -> list[str]:
    """The differences a write can remove: all but the unmanaged ones, which apply never deletes."""
    return [line for line in found if not line.endswith(UNMANAGED)]


def _put_rules(want: list[dict], have: Any) -> list[dict]:
    """The rules a PUT sends: the file's rule types, each with the live rule's parameters overlaid by the file's.

    differences() compares only the parameters the file states, so a live parameter the file does not state is never
    shown by plan; sending the file's rules verbatim would drop it if GitHub's PUT replaces the rules, and apply would
    write what plan never showed. The file's types still define the set: a live rule of a type the file does not name
    is a difference plan shows, and the PUT removes it. The overlay is per key, the granularity differences() compares
    at. POST has no live rule to keep, so it sends the file's verbatim."""
    live = {r.get("type"): r for r in have or [] if isinstance(r, dict)}
    out = []
    for rule in want:
        params = (live.get(rule["type"]) or {}).get("parameters")
        merged = {**(params if isinstance(params, dict) else {}), **(rule.get("parameters") or {})}
        out.append({"type": rule["type"], **({"parameters": merged} if merged or "parameters" in rule else {})})
    return out


def write(org: str, desired: list[dict], live: list[dict], written: list[str], possible: list[str],
          api: Callable[..., Any] = api) -> None:
    """POST each policy GitHub lacks and PUT each that differs, appending each call to `written` as it lands and a
    call whose outcome is unknown (gh.GhError transient) to `possible` before it raises. Never DELETE; never the
    file's description. gh.GhError propagates from a refused call; what was written before it stays."""
    have = {p["name"]: p for p in live}
    base = f"orgs/{org}/actions/policies"
    for want in desired:
        body = {k: want[k] for k in ("name", "enforcement", "conditions", "rules")}
        if want["name"] not in have:
            method, path = "POST", base
        elif _policy_differences(want, have[want["name"]]):
            method, path = "PUT", f"{base}/{have[want['name']]['id']}"
            body["rules"] = _put_rules(want["rules"], have[want["name"]].get("rules"))
        else:
            continue
        label = f"{method} {path} ({want['name']})"
        try:
            api(path, method=method, body=body)
        except gh.GhError as e:
            if e.transient:
                possible.append(label)
            raise
        written.append(label)


USAGE = "usage: fabric-repo-policy actions plan|verify <org> [--json] | actions apply <org> [--yes] [--json]"


def _print_plan(org: str, found: list[str], out) -> None:
    if found:
        print(f"{org}: GitHub differs from the Actions policy file in {len(found)} place(s):", file=out)
        for line in found:
            print(f"  {line}", file=out)
    else:
        print(f"{org}: GitHub matches the Actions policy file", file=out)


def run(argv: list[str], api: Callable[..., Any] = api, out=sys.stdout, err=sys.stderr, *,
        read_back_waits: tuple = (), sleep: Callable[[float], None] = lambda s: None,
        registry: Any = None, clients: Any = None) -> int:
    """The verbs after `actions`. The read-back's waits are the caller's (repo_policy.READ_BACK_WAITS): one value for
    both kinds of apply, and this module cannot import repo_policy, which imports it."""
    as_json = "--json" in argv
    yes = "--yes" in argv
    args = [a for a in argv if a not in ("--json", "--yes")]
    verb = args[0] if args else None
    if verb not in ("plan", "verify", "apply") or len(args) != 2 or args[1].startswith("-") or (yes and verb != "apply"):
        print(USAGE, file=err)
        return 2
    org = args[1]
    if not ORG_LOGIN.fullmatch(org):
        print(f"fabric-repo-policy: {org!r} is not a GitHub organisation's login", file=err)
        return 2
    try:
        try:
            registry, clients = arm_policy._registry_and_clients(None, registry, clients)
        except arm_policy.PolicyUnavailable as e:
            raise Unreadable(str(e)) from None
        # From here every path and message names the registered spelling (org_home says why).
        org, settings = org_home(org, registry, clients)
        doc = fetch(settings, org, api)
        if doc is None:
            return _absent(verb, org, settings, as_json, api, out, err)
        source = f"orgs/{org}.json in {settings}"
        desired = doc.get("actions_policies", [])
        live = read_live(org, api)
        found = differences(desired, live)
    except Unreadable as e:
        print(f"fabric-repo-policy: {e}", file=err)
        return 2
    if verb != "apply":
        if as_json:
            print(json.dumps({"organisation": org, "verb": verb, "policy_file": "present", "drift": bool(found),
                              "blocking": blocking(found), "differences": found, "policy_source": source},
                             sort_keys=True), file=out)
        else:
            print(f"policy: {source}", file=out)
            _print_plan(org, found, out)
        return 1 if (found and verb == "verify") else 0
    return _apply(org, desired, live, found, yes, as_json, source, api, out, err, read_back_waits, sleep)


def _absent(verb: str, org: str, settings: str, as_json: bool, api: Callable[..., Any], out, err) -> int:
    """No orgs/<org>.json: neither a match nor a difference, so never "matches" and never drift false. plan says so
    and lists what GitHub holds (exit 0, as plan always is); verify and apply exit 2 (module docstring)."""
    source = f"orgs/{org}.json is not in {settings}"
    if verb == "plan":
        found = differences([], read_live(org, api))
        if as_json:
            print(json.dumps({"organisation": org, "verb": verb, "policy_file": "absent", "drift": None, "blocking": [],
                              "differences": found, "policy_source": source}, sort_keys=True), file=out)
        else:
            print(f"policy: none ({source})", file=out)
            print(f"{org}: no Actions policy file to compare; GitHub holds {len(found)} policy(ies), none managed",
                  file=out)
            for line in found:
                print(f"  {line}", file=out)
        return 0
    if as_json:
        print(json.dumps({"organisation": org, "verb": verb, "policy_file": "absent", "drift": None,
                          **({"written": []} if verb == "apply" else {}), "policy_source": source},
                         sort_keys=True), file=out)
    print(f"fabric-repo-policy: {source}; {verb} needs the file"
          f"{': nothing written' if verb == 'apply' else ''}", file=err)
    return 2


def _apply(org, desired, live, found, yes, as_json, source, api, out, err, waits, sleep) -> int:
    written: list[str] = []
    possible: list[str] = []
    after: list[str] = found
    notes = [line for line in found if line.endswith(UNMANAGED)]
    rc = 0
    if blocking(found) and yes:
        try:
            write(org, desired, live, written, possible, api)
        except gh.GhError as e:
            if e.transient:
                print(f"fabric-repo-policy: the outcome of {e.what} is unknown ({e.reason}): it may have been written; "
                      f"run: fabric-repo-policy actions verify {org}", file=err)
            else:
                print(f"fabric-repo-policy: GitHub refused {e.what}: {e.reason}", file=err)
            if written:
                print("fabric-repo-policy: what was written before it stays; a rerun is safe", file=err)
            if as_json:
                print(json.dumps({"organisation": org, "verb": "apply", "policy_file": "present", "written": written,
                                  "possibly_written": possible, "error": f"{e.what}: {e.reason}",
                                  "policy_source": source}, sort_keys=True), file=out)
            elif possible:
                print(f"possibly written (outcome unknown): {', '.join(possible)}", file=out)
            return 1
        try:
            after = differences(desired, read_live(org, api))
            for wait in waits:
                if not blocking(after):
                    break
                sleep(wait)
                after = differences(desired, read_live(org, api))
        except Unreadable as e:
            print(f"fabric-repo-policy: written {written}, then the read-back failed: {e}", file=err)
            return 2
        # An unmanaged policy stays by design, so it is no failure of the write.
        rc = 1 if blocking(after) else 0
    if as_json:
        print(json.dumps({"organisation": org, "verb": "apply", "policy_file": "present", "written": written,
                          "after": after, "drift": bool(found), "blocking": blocking(found), "differences": found, "notes": notes,
                          "possibly_written": possible, "policy_source": source}, sort_keys=True), file=out)
    else:
        print(f"policy: {source}", file=out)
        _print_plan(org, found, out)
        if blocking(found) and not yes:
            print("re-run with --yes to write", file=out)
        for w in written:
            print(f"wrote {w}", file=out)
        if yes and blocking(found):
            if blocking(after):
                print(f"still differs after the write, in {len(blocking(after))} place(s):", file=out)
                for line in blocking(after):
                    print(f"  {line}", file=out)
            else:
                print("GitHub now matches the Actions policy file", file=out)
        if notes:
            print("unmanaged policies are left alone (apply never deletes)", file=out)
    return rc
