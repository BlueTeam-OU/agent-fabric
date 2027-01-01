#!/usr/bin/env python3
"""tools/fabric/guards/agent_fabric_dir_authority.py — `.agent-fabric/` is
written by the fabric-coordinator ROLE (ADR-040 Wave 2;
policies/check_agent_fabric_dir_authority.sh is its shim).

CONTRACT, frozen from the bash (ADR-040 §5 rule 3):
  argv      none; extra arguments are ignored, as the bash ignored them
  cwd       anywhere inside the repository to check; the guard works at its
            toplevel
  env       AGENT_FABRIC_CHARTER_BASE (the base ref, tried first),
            GITHUB_BASE_REF (origin/<it>, <it>, then one shallow fetch of it),
            AGENT_FABRIC_OPERATOR (the operator tree whose
            policies/authority.json names the owner role in a managed
            project; default the login's clone, and with none the default
            owner, said on stdout),
            AGENT_FABRIC_OPERATOR_GIT (the operator repository whose committed
            authority.json the engine reads once its base keeps no operator
            tree; default <home>/projects/blueteam-fabric, home from the
            password database), AGENT_FABRIC_OPERATOR_REF (the ref read there;
            default origin/main)
  stdin     not read
  stdout    every verdict that is not a failure: OK, not enforced, and one
            line per commit a carve-out admitted
  stderr    the failure (`FAIL: ...`, the commits, the reason); a refusal to
            examine, prefixed `check_agent_fabric_dir_authority: `
  exit      0 nothing under .agent-fabric/ changed, or every such commit
            declares the role, or no base ref is resolvable (not a violation)
            1 a commit changed .agent-fabric/ without declaring the role
            2 invocation problem (cannot reach the repo root) — and, where the
            bash passed silently, a guard that could not read: git missing,
            a rev-list that failed on a base it had resolved, a git call that
            timed out; an authority.json read at the base that cannot run
            4 the engine on a base with no operator tree, whose operator
            repository cannot show its authority.json (a missing or empty
            repository, no such ref): refused, never narrowed, under a status
            of its own (common.OPERATOR_UNREADABLE), so a run whose authority
            gate is elsewhere sets aside this refusal and no other
            (tests/run.py)

`.agent-fabric/` in a repository is written by the fabric-coordinator
ROLE. It holds the project's distilled knowledge (`memory/<role>/`,
written by the drain) and nothing another role may edit by hand: a
`backend-dev` session that changes a slice is asserting something about
the system with no evidence behind it, outside the role that owns the
corpus. This fails when a commit that changes `.agent-fabric/` does not
declare that role.

THE ROLE, NOT THE LOGIN. Which account committed is irrelevant; what
matters is whether the session had the role BOUND when it committed.
That binding is machine-local (runtime/identity.py), and the one place
it can be checked for real is the keyboard: policies/githooks/pre-commit
refuses the commit unless the binding holds the role, and commit-msg
then writes what it verified into the message as a trailer:

    Fabric-Role: fabric-coordinator

This check reads that trailer on every commit the branch adds that
touches `.agent-fabric/**`. In CI it is a TRIPWIRE: the trailer is
text anyone can type, so it stops the accident — a session that never
bound the role and never ran the hooks — and makes a deliberate change
visible in review; it does not stop a session that means to route
around it. The same limit check_charter_authority.sh states for the
branch name. A merge commit is judged on what it changes itself — where
its tree differs from the clean three-way merge of its parents
(merge_own_change) — so a fold of main passes and a hand edit carried in
a merge does not.

RUNS IN ANY REPOSITORY. In agent-fabric ITSELF — recognised by the
engine's own code committed at the base (contributors.ENGINE_MARKER,
which the engine keeps after move-plan step D and no project has), or by the
operator's policies/authority.json in the tree or the base
(`operator/policies/authority.json` at the toplevel, or where the exported
operator sits inside it; the old top-level path is only a symlink since the
move) — EVERY commit the branch adds must declare the role: the control
plane is read-only for every other role (AGENTS.md, policies/AUTHORITY.md).
In a managed project only the commits touching `.agent-fabric/**` must. The
role name comes from the base's authority.json in agent-fabric itself
(contributors.fabric_authority: the base's operator tree, the pre-move path
for a base from before the move, or, once the base keeps none, the operator
repository's main), else, in a project, from the operator's
policies/authority.json (the exported operator's, else the engine
checkout's), else it is fabric-coordinator.

guards: .agent-fabric/**
guards: ** (in agent-fabric itself)

  0  also when no base ref is resolvable (not a violation)

THE TRAILER IS READ THE WAY THE BASH READ IT: `git interpret-trailers
--parse` over the commit's message, then the LAST line whose key, split at
the first `:` and the spaces after it (awk -F': *'), is `fabric-role` in any
case; its value is what lies up to the NEXT colon, spaces kept on the right.
So `Fabric-Role: a:b` declares `a`, and `Fabric-Role: fabric-coordinator ` (a
trailing space) declares something else. Replicated, not fixed.

THE OWNER ROLE IS THE BASE'S. In agent-fabric itself the role's name is
read from policies/authority.json as the base has it, as the charter guard
reads its holders: read from the working tree, as the bash did, a branch
that edited that file named its own owner for this check. A managed
project has no such file of its own, and reads the fabric's.

WHAT DIFFERS FROM THE BASH, on purpose, each the direction of a refusal: the
git failures named under `exit` above; a `role` that is not a non-empty
string is skipped, as an empty one was (the bash printed `None` or a list's
repr and required the trailer to spell that).
"""
from __future__ import annotations

import os
import posixpath
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import git  # noqa: E402
import roots  # noqa: E402
from guards import common, contributors  # noqa: E402
from guards.common import Refused, err, say  # noqa: E402

NAME = "check_agent_fabric_dir_authority"

# tools/fabric/guards/commit_hooks.py's pattern, which the commit hooks
# use; tests/test_agent_fabric_dir_authority.py reads that
# file and fails if the two drift.
LOCALE_PATH = re.compile(r"(?:operator/(?=identities/roles/))?identities/(roles/([a-z][a-z0-9-]*)|prompt)/locale/([a-z][a-z0-9-]*)/[^/]+")
# The shared prompt pieces' translations (identities/prompt/locale/<lang>/,
# ADR-060 stage 3) belong to no one role: every role renders them, and the
# holder of language-culture named for <lang> writes them, as it did when
# they lived under its own locale directory.
PROMPT_LOCALE_ROLE = "language-culture"

WORKFLOWS = ".github/workflows/"

REFUSAL = """
agent-fabric is read-only for every role but {role} — except a
locale's translations, identities/roles/<role>/locale/<suffix>/, which
the holder of <role> commits declaring its own role (the shared prompt
pieces' identities/prompt/locale/<suffix>/ are language-culture's), and a contributor
role's entry in policies/authority.json (`contributors`); in a managed
project, .agent-fabric/ (the project's distilled knowledge) is. A commit
there is made with that role bound (bin/fabric-role bind {role},
from a login shell, then a relaunch) and the
agent-fabric git hooks installed (bootstrap.sh sets core.hooksPath): the
pre-commit hook checks the binding, the commit-msg hook records it as
the Fabric-Role trailer this check reads. The login that committed is
irrelevant. A wrong slice is corrected at the memory it was drained
from, or by a memory of the same class carrying merge_target with the
stale section's heading; the next drain puts it in place — never a hand
edit.
See agent-fabric policies/AUTHORITY.md."""


def locale_carve_out_role(paths: list[str]) -> tuple[str, str] | None:
    """Do these paths fall, all of them, under one locale's translations:
    identities/roles/<role>/locale/<suffix>/, or the shared prompt pieces'
    identities/prompt/locale/<suffix>/ (language-culture's)? (role, suffix)
    when they do; None for any other path, two roles, two suffixes, a path
    deeper than the locale directory, or no path at all."""
    found: tuple[str, str] | None = None
    for p in paths:
        m = LOCALE_PATH.fullmatch(p)
        if not m:
            return None
        here = (m.group(2) or PROMPT_LOCALE_ROLE, m.group(3))
        if found is None:
            found = here
        elif found != here:
            return None
    return found


def declared_role(message: str, interpreted: str) -> str:
    """The Fabric-Role a commit declares, from `git interpret-trailers
    --parse`'s output for its message; "" when none."""
    declared = ""
    for line in common.lines_of(interpreted):
        fields = re.split(": *", line)
        if fields[0].lower() == "fabric-role" and len(fields) > 1:
            declared = fields[1]
    return declared


def is_fabric_itself(top: str, base: str, env: dict[str, str] | None = None) -> bool:
    """Whether this is agent-fabric itself, where every commit is guarded.
    The engine's code at the base says so (contributors.carries_engine; a
    branch that adds it to a project moves nothing): after move-plan step D
    the engine has no authority.json, and a test of that file alone would
    narrow the check to .agent-fabric/** without a word. Either side's
    operator authority.json says so too, for a tree
    with the operator still in it; read from the working tree alone, as the
    bash did, a branch that deleted the file narrowed the check and its
    other commits passed with no trailer (review of #72). A git that cannot
    say reads as the stricter scope."""
    if contributors.carries_engine(top, base):
        return True
    # The operator's path on both sides, never the pre-move fallback: a project
    # with a top-level policies/authority.json is not the fabric (pinned by
    # test_agent_fabric_dir_authority), and the branch that moves the fabric
    # has the file at the operator's path in its own tree.
    rel = contributors.authority_git_path(top, env)
    if os.path.isfile(os.path.join(top, rel)):
        return True
    try:
        r = git.run(top, "cat-file", "-e", f"{base}:{rel}", check=False)
    except git.GitError:
        return True
    return r.returncode == 0


def fabric_authority(top: str, base: str, env: dict[str, str] | None) -> str | None:
    """The base's authority.json text (contributors.fabric_authority); None
    when the base's own operator tree holds none. Unreadable where only the
    operator repository could answer, it is a refusal."""
    try:
        return contributors.fabric_authority(top, base, env).text
    except contributors.OperatorUnreadable as e:
        raise common.OperatorRefused(str(e)) from None
    except contributors.AuthorityUnreadable as e:
        raise Refused(str(e)) from None


def owner_role_of(top: str, env: dict[str, str], base: str) -> str:
    if is_fabric_itself(top, base, env):
        # agent-fabric itself: the base's file, never the branch's.
        text = fabric_authority(top, base, env)
        role = common.role_of(text) if text is not None else None
        return role or common.DEFAULT_ROLE
    # No operator tree at all: the default owner stands in for a policy this run cannot read, so it is said. Not a
    # refusal, as commit_hooks.owner_role's is (#890 F1): a managed project's CI checks out the engine alone, and a
    # refusal here would turn every one of its pull requests red at its next fabric-ref move, guarded or not (j1489).
    try:
        tree = roots.operator_root(env)
    except ValueError as e:
        tree, why = None, f"no operator clone can be named ({e})"
    else:
        why = f"no operator clone at {tree}"
    if tree is None or not os.path.isdir(tree):
        say(f"check_agent_fabric_dir_authority: the owner role is {common.DEFAULT_ROLE} by default: {why} "
            "(ADR-045), whose policies/authority.json names it")
        return common.DEFAULT_ROLE
    # The guard's own environment, so an exported operator's authority.json is the one read.
    for f in (roots.policy("authority.json", environ=env),):
        if not os.path.isfile(f):
            continue
        try:
            with open(f, encoding="utf-8", errors="surrogateescape") as fh:
                role = common.role_of(fh.read())
        except OSError:
            continue
        if role:
            return role
    return common.DEFAULT_ROLE


def base_authority(top: str, base: str, env: dict[str, str] | None = None) -> str:
    """The base's policies/authority.json, "" when it has none: what a
    branch may do is what main says, never what the branch wrote."""
    text = fabric_authority(top, base, env)
    return "" if text is None else text


def commits_to_examine(top: str, base: str, env: dict[str, str] | None = None) -> tuple[str, list[str]]:
    if is_fabric_itself(top, base, env):
        scope, args = "agent-fabric itself", ["rev-list", "--no-merges", f"{base}..HEAD"]
    else:
        scope, args = ".agent-fabric/", ["rev-list", "--no-merges", f"{base}..HEAD", "--", ".agent-fabric/**"]
    r = git.run(top, *args, check=False)
    if r.returncode != 0:
        lines = [l for l in r.stderr.strip().splitlines() if l.strip()]
        raise Refused(f"cannot list {base}..HEAD ({(lines or [f'exit {r.returncode}'])[-1]}) — "
                      "a change under .agent-fabric/ could pass unexamined")
    return scope, common.lines_of(r.stdout)


def merge_own_change(top: str, commit: str, prefix: str) -> list[str]:
    """The paths a merge commit changes ITSELF: where its tree differs from
    the clean three-way merge of its parents (git merge-tree --write-tree),
    under the guarded prefix. A fold of main changes nothing, even when both
    sides moved the guarded tree; a conflict resolution or a hand edit is
    exactly the paths it touched. The commit hook judges a merge the same
    way (policies/githooks/guarded-change.sh); the two must agree. An
    octopus merge, or a merge-tree that cannot run, is judged against
    EVERY parent — what differs from any of them counts — so an
    `-s ours` merge is not waved through. Renames are off: a move out of
    a guarded path shows its source, as diff-tree does for a commit
    (review of #96: a rename into a locale passed the carve-out)."""
    scope = ["--", prefix] if prefix else []
    parents = git.run(top, "rev-parse", f"{commit}^@", check=False).stdout.split()
    if not parents:
        return ["(a merge with no parent to compare)"]
    against: list[str] = []
    if len(parents) == 2:
        r = git.run(top, "merge-tree", "--write-tree", parents[0], parents[1], check=False)
        if r.returncode in (0, 1):   # 1: conflicts; the tree still carries every clean path
            head = (r.stdout.splitlines() or [""])[0].strip()
            if re.fullmatch(r"[0-9a-f]{40,64}", head):
                against = [head]
    changed: set[str] = set()
    for a in against or parents:
        changed.update(common.lines_of(git.run(top, "diff", "--no-renames", "--name-only", a, commit, *scope,
                                               check=False).stdout))
    return sorted(changed)


def merges_to_examine(top: str, base: str) -> list[str]:
    r = git.run(top, "rev-list", "--merges", f"{base}..HEAD", check=False)
    if r.returncode != 0:
        lines = [l for l in r.stderr.strip().splitlines() if l.strip()]
        raise Refused(f"cannot list the merges in {base}..HEAD ({(lines or [f'exit {r.returncode}'])[-1]}) — "
                      "a change under .agent-fabric/ could pass unexamined")
    return common.lines_of(r.stdout)


def base_links(top: str, base: str) -> dict[str, str]:
    """The BASE's symlinks inside the repository: link path -> the path it names, normalised from the link's own
    directory. ADR-045 step B left one at each old path of what moved into operator/ (docs/legal ->
    operator/docs/legal). A link whose target is absolute, or leaves the repository, is no link to judge through
    and is left out. The base's, never the branch's: a branch that adds a link cannot move what its paths mean."""
    links: dict[str, str] = {}
    for entry in git.run(top, "ls-tree", "-r", "-z", base, check=False).stdout.split("\0"):
        meta, _, path = entry.partition("\t")
        fields = meta.split()
        if len(fields) != 3 or fields[0] != "120000":
            continue
        target = git.run(top, "cat-file", "blob", fields[2], check=False).stdout
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
        if target and not target.startswith("/") and resolved != "." and not resolved.startswith("../") \
                and resolved != "..":
            links[path] = resolved
    return links


def _is_link_in(top: str, rev: str, path: str) -> bool:
    return git.run(top, "ls-tree", rev, "--", path, check=False).stdout.startswith("120000 ")


def _has_path(top: str, rev: str, path: str) -> bool:
    return git.run(top, "cat-file", "-e", f"{rev}:{path}", check=False).returncode == 0


def through_base_links(top: str, commit: str, touched: list[str], links: dict[str, str]) -> list[str]:
    """The paths a commit touched, each spelled where the BASE keeps it now: a commit made before ADR-045 step B
    wrote docs/legal/x, which main reaches through its link docs/legal at operator/docs/legal/x, and the
    contributor entries name only that spelling (j1287). A path is read through a link L only when the commit
    was made where L was no link: no parent has a symlink at L (a commit that writes under or over a link
    replaces it, and is judged as written), and the commit's own tree has nothing at L's target (where it does,
    the moved tree is beside the commit's path, and the commit's path is not the moved one: the owner replaced
    the link and the contributor wrote into what replaced it). Every other path is returned as it was."""
    if not links:
        return touched
    parents = git.run(top, "rev-parse", f"{commit}^@", check=False).stdout.split()
    out: list[str] = []
    for p in touched:
        link = max((l for l in links if p == l or p.startswith(l + "/")), key=len, default=None)
        if link is None or any(_is_link_in(top, par, link) for par in parents) \
                or _has_path(top, commit, links[link]):
            out.append(p)
        else:
            out.append(links[link] + p[len(link):])
    return out


def log1(top: str, commit: str, fmt: str) -> str:
    """One field of a commit, as `$(git log -1 --format=...)` has it: only
    trailing newlines stripped."""
    return git.run(top, "log", "-1", f"--format={fmt}", commit).stdout.rstrip("\n")


def run(env: dict[str, str]) -> int:
    top = git.toplevel(os.getcwd())
    if not top:
        err("check_agent_fabric_dir_authority: not inside a git repository")
        return 2

    base = common.resolve_base(top, env)
    if base is None:
        say("check_agent_fabric_dir_authority: NOT ENFORCED — no base ref to diff")
        say("against (shallow checkout with no GITHUB_BASE_REF). A change under")
        say(".agent-fabric/ would pass unexamined here.")
        return 0

    owner_role = owner_role_of(top, env, base)
    scope, commits = commits_to_examine(top, base, env)
    # A merge is judged on what it changes itself (merge_own_change); one
    # that only folds its parents' guarded changes is not a change at all.
    # Until 2026-10-04 merges were skipped whole, so a hand edit carried in
    # a merge (a conflict resolution, a --no-verify commit) passed unseen.
    prefix = "" if is_fabric_itself(top, base, env) else ".agent-fabric/"
    own: dict[str, list[str]] = {}
    for m in merges_to_examine(top, base):
        changed = merge_own_change(top, m, prefix)
        if changed:
            own[m] = changed
    commits = commits + list(own)
    if not commits:
        say(f"check_agent_fabric_dir_authority: OK — no commit changes {scope}.")
        return 0

    # The locale carve-out (policies/AUTHORITY.md): a commit that changes
    # nothing but identities/roles/<role>/locale/<suffix>/ may declare
    # Fabric-Role: <role> — the holder of the role a locale translates writes
    # its translations. The login is not visible here; the pre-commit hook
    # held it to the suffix at the keyboard.
    fabric_itself = scope == "agent-fabric itself"
    authority = base_authority(top, base, env) if fabric_itself else ""
    bad: list[str] = []
    roles: list[str] = []
    supply = False
    links: dict[str, str] | None = None
    for c in commits:
        message = git.run(top, "log", "-1", "--format=%B", c).stdout
        declared = declared_role(message, git.run(top, "interpret-trailers", "--parse", input=message).stdout)
        if declared:
            roles.append(declared)
        if declared == owner_role:
            continue
        touched = own[c] if c in own else common.lines_of(
            git.run(top, "diff-tree", "--no-commit-id", "--name-only", "-r", c, check=False).stdout)
        locale = locale_carve_out_role(touched)
        if locale and declared == locale[0]:
            say(f"check_agent_fabric_dir_authority: {log1(top, c, '%h')} changes only "
                f"{locale[0]}'s locale/{locale[1]}/ translations, declaring Fabric-Role: {locale[0]} "
                "— the locale carve-out.")
            continue
        # The contributor carve-out (ADR-018 §5 rule 8), in agent-fabric
        # itself only — never .agent-fabric/ in a project, which is the
        # drain's: a role the BASE's authority.json names under
        # `contributors`, within its entry's paths. The branch shape was held
        # at the keyboard; folded into the coordinator's branch it is not
        # visible here.
        # A commit admitted through `supplies` reaches main only in a pull
        # request the owner role folds it into (pull_request_problem).
        # Judged where the base keeps each path (through_base_links): a commit from before step B is admitted
        # through the base's link, one that replaces a link is judged as written.
        if fabric_itself and declared and contributors.contributors_of(authority).get(declared):
            if links is None:
                links = base_links(top, base)
            moved = through_base_links(top, c, touched, links)
        else:
            moved = touched
        if fabric_itself and declared and contributors.admitted(authority, declared, moved):
            supplied = contributors.supplies_in(authority, declared, moved)
            supply = supply or bool(supplied)
            said = sum(a != b for a, b in zip(touched, moved))
            say(f"check_agent_fabric_dir_authority: {log1(top, c, '%h')} declares Fabric-Role: {declared} "
                "and stays within its contributor entry — the contributor carve-out"
                + (f", {len(supplied)} path(s) as supply" if supplied else "")
                + (f", {said} path(s) read through the base's links from before ADR-045 step B" if said else "")
                + ".")
            continue
        # The Dependabot carve-out: Dependabot bumps the SHA-pinned actions
        # (.github/dependabot.yml) and can carry no trailer. Its commit may
        # change nothing but .github/workflows/; fabric-coordinator reviews
        # and merges the PR. The author name is text, so like the trailer
        # this is a tripwire, not a proof.
        if log1(top, c, "%an") == "dependabot[bot]" and touched \
                and all(p.startswith(WORKFLOWS) for p in touched):
            say(f"check_agent_fabric_dir_authority: {log1(top, c, '%h')} is Dependabot's and changes only "
                ".github/workflows/ — the action-pin carve-out.")
            continue
        # A contributor's commit refused for an import shadow names those paths and why: the commit's subject and its
        # paths within the entry would otherwise read as admitted (review of the j1651 branch, F4).
        entry = contributors.contributors_of(authority).get(declared) if fabric_itself and declared else None
        shadowed = [p for p in moved if contributors.shadow_reason(entry["excluding"], p)] if entry else []
        bad.append(f"{log1(top, c, '%h %s')}  [Fabric-Role: {declared or 'none'}]"
                   + (f"  import shadows: {contributors.shown_with_reasons(entry['excluding'], shadowed[:8])}"
                      if shadowed else ""))

    # Who may open the pull request (ADR-018 §5 rule 8): in a pull request's
    # CI only, where GitHub names the head branch.
    head_ref = env.get("GITHUB_HEAD_REF", "")
    pr_problem = contributors.pull_request_problem(authority, head_ref, roles, owner_role, supply) \
        if fabric_itself and head_ref else None
    if pr_problem:
        err(f"FAIL: {pr_problem}.")
        if not bad:
            return 1

    if not bad:
        say(f"check_agent_fabric_dir_authority: OK — {len(commits)} commit(s) change {scope}, "
            f"each declaring Fabric-Role: {owner_role} or admitted under a carve-out named above.")
        return 0

    err(f"FAIL: {scope} changed in {len(bad)} commit(s) that do not declare Fabric-Role: {owner_role}.")
    for b in bad:
        err(f"       {b}")
    err(REFUSAL.format(role=owner_role))
    return 1


def main() -> int:
    return common.run_main(NAME, lambda: run(dict(os.environ)))


if __name__ == "__main__":
    sys.exit(main())
