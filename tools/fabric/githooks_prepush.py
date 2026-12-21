#!/usr/bin/env python3
"""The decision behind policies/githooks/pre-push: may these refs be pushed?

A managed project's arm.json may carry a `direct` block (tools/fabric/github/
arm.py documents it): a holder of one of its roles pushes straight to the
project's default branch, except for a change to a file matching
`direct.pr_paths`, or to a decision record matching `direct.record_paths`
(a rename by both names, a deletion too), which still arrives as a pull
request with the blind review (agent-fabric ADR-019 §5 rule 1). fabric-pr arm never sees a direct
push, so this hook, at the keyboard, is the only place the rule is enforced.

Before any of that, in every project: a push that adds a commit, tag or file
holding a value of the account's own secrets is refused, the variable named
and never the value (tools/fabric/guards/secret_values.py, ADR-012 §5 rule 9):
the commit hooks judged each commit made here, but not one made with
--no-verify, on another machine or before the check existed. A push that
adds an unsigned commit is
refused (tools/fabric/guards/ban_unsigned_commits.py), except one a tip
policies/signing.json lists as imported for the repository reaches (ADR-057
§5 rule 10); and the timestamp
proofs of the commits it adds go with it (ADR-057 §5 rule 4): the ones still
waiting in the account's spool become notes under refs/notes/fabric-ots, and
that ref, merged with the remote's, is pushed. A push of that ref alone is
the hook's own doing and is admitted untouched. A push that adds a commit
writing a memory corpus where its project keeps it in the operator, or
removing that pointer, is refused by the predicate pre-commit asks
(tools/fabric/guards/corpus_guard.py, agent-fabric ADR-075 §5 rule 5).

Before them all: with no operator named (AGENT_FABRIC_OPERATOR) and no clone
of the login's operator repository (roots.operator_root, ADR-045 step D), the
push is refused, the path named: the signing policy, the registry and arm.json
are the operator's, and read from nowhere each would default to a pass.

A project that is not managed, or whose arm.json has no `direct` key, gets
no direct-push rule from here: exit 0, silent unless it adds an unsigned
commit. Every other doubt about a managed
direct project refuses, because a boundary this hook could not read must not
read as absent. The one exception is a working copy whose project marker is
unusable: the project, and so the default branch, is unknown, so only a push
to main or master is refused there and every other ref passes.

A direct push must also be a fast-forward of the remote's tip, and it may not
add or change an executable file (mode 100755) whatever its name: pr_paths
matches names, the mode is what makes a file run.

Usage (git runs the hook with the remote's name and URL, ref lines on stdin):
    githooks_prepush.py <remote-name> <remote-url> < refs
Exit codes: 0 admitted, 1 refused (the reason on stderr)."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import roots  # noqa: E402
from guards import ban_unsigned_commits, corpus_guard, secret_values  # noqa: E402
from signing import notes as proofs, proof as proof_store  # noqa: E402
import workingcopy  # noqa: E402

FABRIC_ROOT = os.path.dirname(os.path.dirname(HERE))
ZERO = re.compile(r"^0+\Z")
GIT_TIMEOUT_S = 60
BINDING_TIMEOUT_S = 10
EXECUTABLE = "100755"
# Without a project there is no registry default_branch to compare with, so
# both names git hosts use for it stand in.
UNKNOWN_PROJECT_DEFAULTS = ("refs/heads/main", "refs/heads/master")


class Refused(Exception):
    pass


def _git(*args: str) -> str:
    try:
        p = subprocess.run(["git", *args], capture_output=True, text=True, timeout=GIT_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as e:
        raise Refused(f"git {args[0]} could not run ({type(e).__name__}: {e})") from None
    if p.returncode != 0:
        raise Refused(f"git {' '.join(args)} failed: {p.stderr.strip() or p.stdout.strip()}")
    return p.stdout


def _held_role() -> str:
    # The binding is read by identity.py alone, as pre-commit does, so the
    # hook and the commit fence cannot disagree about who holds which role.
    try:
        p = subprocess.run([sys.executable, os.path.join(FABRIC_ROOT, "runtime", "identity.py"), "--role"],
                           capture_output=True, text=True, check=False, timeout=BINDING_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        raise Refused(f"the session's role binding could not be read within {BINDING_TIMEOUT_S}s") from None
    return p.stdout.strip() if p.returncode == 0 else ""


def _direct_rules(project: str) -> dict | None:
    """The project's `direct` block, None when it has none (no arm.json
    included: such a project is not direct)."""
    path = roots.project_integration(project, "gh", "arm.json")
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        raise Refused(f"{path} cannot be read ({type(e).__name__}: {e})") from None
    direct = doc.get("direct") if isinstance(doc, dict) else None
    if direct is None:
        return None
    try:
        roles = direct["roles"]
        pr_paths = re.compile(direct["pr_paths"], re.I)
        # Absent is "no record rule"; present but unusable (null included) refuses like the rest of the block.
        record_paths = re.compile(direct["record_paths"], re.I) if "record_paths" in direct else None
    except (KeyError, TypeError, re.error) as e:
        raise Refused(f"{path}: direct is not usable ({type(e).__name__}: {e})") from None
    if not isinstance(roles, list) or not all(isinstance(r, str) for r in roles):
        raise Refused(f"{path}: direct.roles must list role names")
    return {"roles": roles, "pr_paths": pr_paths, "record_paths": record_paths}


def _fast_forward(branch: str, local: str, remote: str) -> None:
    # The diff of two tips says nothing about ancestry: a force push that
    # rewrites main would be judged only by what differs, so history that
    # the remote has and the push drops must be refused here.
    try:
        known = subprocess.run(["git", "cat-file", "-e", f"{remote}^{{commit}}"], capture_output=True,
                               timeout=GIT_TIMEOUT_S).returncode == 0
        if not known:
            raise Refused(f"the remote's {branch} ({remote[:12]}) is not in this clone: fetch first")
        rc = subprocess.run(["git", "merge-base", "--is-ancestor", remote, local], capture_output=True,
                            timeout=GIT_TIMEOUT_S).returncode
    except (OSError, subprocess.SubprocessError) as e:
        raise Refused(f"git could not check that the push fast-forwards {branch} ({type(e).__name__}: {e})") from None
    if rc != 0:
        raise Refused(f"this push does not fast-forward {branch} (the remote's {remote[:12]} is not an ancestor "
                      "of what is pushed): a direct push never rewrites the default branch")


def _changed(remote_name: str, branch: str, local: str, remote: str) -> list[tuple[str, str, bool]]:
    """(path, new mode, deleted) of every file the pushed range touches. Renames are not detected
    (--no-renames), so a rename is a deletion of the old name and an addition of the new one: both
    names are judged, which direct.record_paths needs (a record renamed out of its path is a change
    to a record). A deleted file's mode is the zero mode."""
    if ZERO.match(remote):
        # A branch the remote does not have yet: what it adds is measured
        # from where it leaves the remote's default branch. Without that
        # ref nothing says what is new, and a guess could admit a PR path.
        tracking = f"refs/remotes/{remote_name}/{branch}"
        try:
            base = _git("merge-base", tracking, local).strip()
        except Refused:
            raise Refused(f"cannot tell what a new {branch} adds: no merge base with {tracking} "
                          "(fetch the remote first)") from None
    else:
        base = remote
    out = _git("diff", "--raw", "--no-renames", "-z", f"{base}..{local}").split("\0")
    changed = []
    # -z --raw: ":<old mode> <new mode> <old sha> <new sha> <status>" NUL path NUL
    for meta, path in zip(out[0::2], out[1::2]):
        fields = meta.lstrip(":").split()
        if len(fields) == 5:
            changed.append((path, fields[1], fields[4][:1] == "D"))
    return changed


def _branch_lines(lines: list[str]) -> list[str]:
    """The ref lines that are not the proof notes: a note commit is made by
    git notes, unsigned, and is judged by the proof it holds, not by a signature."""
    # Both ends must be the notes ref: a branch pushed AS that ref name is
    # arbitrary history, unsigned, and is checked like any other push.
    return [l for l in lines if not (len(l.split()) == 4 and l.split()[0] == proofs.REF == l.split()[2])]


def _dry_run() -> bool:
    """git runs the hook for `push --dry-run` too, and a dry run changes
    nothing, here or on the remote: the proofs are neither attached nor
    pushed. The hook is told nothing, so the parent git's argv is read;
    where that cannot be read (not Linux) the answer is no."""
    try:
        with open(f"/proc/{os.getppid()}/cmdline", "rb") as f:
            argv = f.read().split(b"\0")
    except OSError:
        return False
    # git takes any unique prefix of a long option: `--dr` is the shortest that is not ambiguous with `--delete`.
    return any((len(a) >= 4 and b"--dry-run".startswith(a)) or (a.startswith(b"-") and not a.startswith(b"--") and b"n" in a[1:])
               for a in argv[1:])


def _scope(local: str, remote: str) -> list[str]:
    # What a push adds: see _signed, which says why a new branch is measured
    # against every remote-tracking ref.
    return [local, "--not", "--remotes"] if ZERO.match(remote) else [f"{remote}..{local}"]


def _added(local: str, remote: str, base: str, since: str, excludes: list[str] = ()) -> list[str]:
    """The commits a push adds that rule 5 judges, as CI has them: ^base so a branch rebased onto, or merged with,
    the default branch is not judged for the default branch's commits. The exclusions come BEFORE _scope's output:
    a new branch's scope holds a `--not`, after which a bare `^x` reads as positive again and would add base's and
    since's own history to the range; so do the imported tips'."""
    return _git("rev-list", f"^{base}", f"^{since}", *excludes, *_scope(local, remote)).split()


def _attach_proofs(lines: list[str]) -> None:
    """Each pushed commit's waiting proof becomes its note. A commit whose
    proof cannot be found is not refused here: the checker judges proofs; old
    commits have none. A note that holds another signature's proof, with
    none waiting to replace it, is removed: it is never published."""
    spool = proof_store.Spool.of(dict(os.environ))
    for line in lines:
        fields = line.split()
        if len(fields) != 4 or ZERO.match(fields[1]):
            continue
        _, local, _, remote = fields
        try:
            for rev in _git("rev-list", *_scope(local, remote)).split():
                # Twice: the first may attach, the second drops the spool
                # entry once the note is seen to equal it (notes.ensure_note).
                proofs.ensure_note(".", rev, spool)
                status, commit = proofs.ensure_note(".", rev, spool)
                if status is proofs.Status.STALE:
                    proofs.git(".", "notes", f"--ref={proofs.REF}", "remove", commit)
                    print(f"pre-push: the note on {commit} held another signature's proof and none was waiting "
                          "for this one; removed", file=sys.stderr)
        except (Refused, proofs.NotesError) as e:
            raise Refused(f"the timestamp proofs of the pushed commits could not be attached ({e})") from None


def _push_proofs(remote_name: str) -> None:
    try:
        proofs.sync_and_push(".", remote_name)
    except proofs.NotesError as e:
        raise Refused(f"{proofs.REF} could not be pushed with the branch ({e}); the proofs of the new commits "
                      "are checked on the remote") from None


def _secret_values(lines: list[str]) -> None:
    """Every object the refs add, by _scope, before anything is written: a value that reached the remote is to be rotated, not
    removed."""
    try:
        ns = secret_values.needles(secret_values.load())
        found: list[str] = []
        for line in lines:
            fields = line.split()
            if len(fields) == 4 and not ZERO.match(fields[1]):
                found += secret_values.scan_objects(_scope(fields[1], fields[3]), ns)
    except (secret_values.CannotJudge, OSError, subprocess.SubprocessError) as e:
        raise Refused(f"the pushed objects could not be checked for this account's secret values ({e})") from None
    if found:
        raise Refused(secret_values.refusal("this push", found))


def _excludes(env: dict[str, str]) -> list[str]:
    """The `^tip` rev args of the history policies/signing.json admits as imported for this
    repository (an import strips signatures: ADR-045 step C), by ban_unsigned_commits'
    own reading of the policy. Read on every push, signed or not: a tip the clone lacks
    refuses here, since "no tip found" must never read as "nothing to exempt"."""
    try:
        _, entry = ban_unsigned_commits.policy_entry(env)
        return ban_unsigned_commits.imported_excludes(".", entry["imported"])
    except ban_unsigned_commits.signing_policy.PolicyError as e:
        raise Refused(f"the signing policy cannot be used: {e}") from None
    except (ban_unsigned_commits.git.GitError, OSError, ValueError) as e:
        raise Refused(f"the signing policy's imported history could not be read ({e})") from None


def _signed(lines: list[str], excludes: list[str]) -> None:
    """Every commit the refs add carries a signature git can read, in every
    project (ban_unsigned_commits says why), but those an imported tip reaches:
    `excludes` are their ^tip args (ADR-057 §5 rule 10). Before the direct-push rules,
    which most projects do not have; this one is for all."""
    found: list[tuple[str, str]] = []
    for line in lines:
        fields = line.split()
        if len(fields) != 4 or ZERO.match(fields[1]):
            continue
        _, local, _, remote = fields
        # A new branch adds what no remote-tracking ref already has: every
        # one, not only remote_name's, because a push to a URL (or to a remote
        # with no tracking refs) names no remote, and then the whole history
        # would be walked, root commit included.
        try:
            found += ban_unsigned_commits.unsigned(".", *excludes, *_scope(local, remote))
        except ban_unsigned_commits.git.GitError as e:
            raise Refused(f"the signatures of the pushed commits could not be read ({e})") from None
    if found:
        raise Refused(ban_unsigned_commits.refusal(found))


def _default_tip(remote_name: str, slug: str | None) -> str | None:
    """The remote-tracking ref of the repository's default branch: the
    registry's default_branch of the project that has `slug` as a remote,
    else the remote's HEAD symref. None when neither resolves to a commit."""
    candidates: list[str] = []
    try:
        projects = (workingcopy.load_registry(roots.projects_registry(environ=os.environ)).get("projects") or {}).values()
    except (OSError, ValueError):
        projects = []
    for entry in projects:
        slugs = [ban_unsigned_commits.signing_policy.slug_of(u, workingcopy.parse_remote) for u in entry.get("remotes") or []]
        if slug and slug.lower() in (s.lower() for s in slugs if s) and entry.get("default_branch"):
            candidates.append(f"refs/remotes/{remote_name}/{entry['default_branch']}")
    p = subprocess.run(["git", "symbolic-ref", "-q", f"refs/remotes/{remote_name}/HEAD"], capture_output=True,
                       text=True, timeout=GIT_TIMEOUT_S)
    if p.returncode == 0 and p.stdout.strip():
        candidates.append(p.stdout.strip())
    for ref in candidates:
        if subprocess.run(["git", "rev-parse", "-q", "--verify", f"{ref}^{{commit}}"], capture_output=True,
                          timeout=GIT_TIMEOUT_S).returncode == 0:
            return ref
    return None


def _rule5(remote_name: str, lines: list[str], excludes: list[str]) -> None:
    """The judgement CI applies (ban_unsigned_commits.main) to the commits
    the refs add, once the repository's policies/signing.json entry has a
    `since`; with none, nothing is judged here."""
    env = dict(os.environ)
    try:
        slug, entry = ban_unsigned_commits.policy_entry(env)
    except ban_unsigned_commits.signing_policy.PolicyError as e:
        raise Refused(f"the signing policy cannot be read: {e}") from None
    except ban_unsigned_commits.git.GitError as e:
        raise Refused(f"the signing policy's repository could not be found ({e})") from None
    since = entry.get("since")
    if not since:
        return
    base = _default_tip(remote_name, slug)
    if base is None:
        raise Refused(f"{slug} is cut over (since {since[:12]}) and its default branch is not known in this clone: "
                      f"fetch {remote_name} first")
    judged: list[str] = []
    try:
        ban_unsigned_commits.require_since_on(base, since)
        for line in lines:
            fields = line.split()
            if len(fields) != 4 or ZERO.match(fields[1]):
                continue
            _, local, _, remote = fields
            judged += [s for s in _added(local, remote, base, since, excludes) if s not in judged]
    except ban_unsigned_commits.git.GitError as e:
        raise Refused(f"{slug} is cut over and the pushed range cannot be read: {e}") from None
    judge = None
    try:
        judge = ban_unsigned_commits.Judge(env, entry["format"])
        refused = judge.refusals(".", judged)
    except (ban_unsigned_commits.git.GitError, OSError, subprocess.SubprocessError) as e:
        raise Refused(f"the signatures could not be judged: {e}") from None
    finally:
        if judge is not None:
            judge.close()
    if refused:
        raise Refused("\n  ".join([f"{len(refused)} of {len(judged)} pushed commit(s) refused under agent-fabric "
                                    f"ADR-057 §5 rule 5 ({slug}, since {since[:12]}):", *refused]))


def _operator_present(env: dict[str, str]) -> None:
    """Refuses when no operator is named and the login has no clone (ADR-045 step D): the signing policy and the
    registry and arm.json the direct-push rules read are the operator's, and each reader turns an absent file into
    its permissive default (FLEET_DEFAULT with no since, no project, no direct block), so the push would pass with
    rule 5 and the direct-push rules unjudged and nothing said. The CI marker (roots.ENV_CHECKS_ELSEWHERE) is not
    asked: CI runs no pre-push, and a skip here would be that silent pass under another name. A named operator that
    is not a directory is refused the same way: its readers would fall to the same defaults."""
    if roots.operator_named(env):
        named = roots.operator_root(env)
        if not os.path.isdir(named):
            raise Refused(f"{roots.ENV_OPERATOR} names {named}, which is not a directory (ADR-045): the signing and "
                          "direct-push rules read it")
        return
    try:
        root = roots.operator_root(env)
    except ValueError as e:
        raise Refused(f"no operator clone can be named ({e}) (ADR-045): the signing and direct-push rules read it") from None
    if not os.path.isdir(root):
        raise Refused(f"no operator clone at {root} (ADR-045): the signing and direct-push rules read it; clone "
                      f"the operator repository there, or name one with {roots.ENV_OPERATOR}")


def _corpus_location(lines: list[str]) -> None:
    """Each commit the refs add, against its first parent, by the predicate pre-commit asks (guards/corpus_guard.py,
    agent-fabric ADR-075 §5 rule 5): on a public repository the push is the publication, so a commit made with --no-verify,
    in a worktree without hooks or on another machine is judged here. The registry is the operator's this push already
    requires (_operator_present); in the operator repository each commit's own registry decides its corpora."""
    commits: list[str] = []
    for line in lines:
        fields = line.split()
        if len(fields) == 4 and not ZERO.match(fields[1]):
            # Not what any remote-tracking ref holds: a fold of main brings main's commits into remote..local, and those
            # were judged, or are history, where they landed.
            commits += _git("rev-list", fields[1], *([] if ZERO.match(fields[3]) else [f"^{fields[3]}"]),
                            "--not", "--remotes").split()
    if not commits:
        return
    top = _git("rev-parse", "--show-toplevel").strip()
    form, project = corpus_guard.form_of(roots.projects_registry(), top)
    operator = roots.operator_root()
    here = os.path.realpath(_git("rev-parse", "--git-common-dir").strip())
    # Relative to the operator's own directory, as git answers it there (no --path-format: an older git echoes it).
    there = subprocess.run(["git", "-C", operator, "rev-parse", "--git-common-dir"], capture_output=True, text=True,
                           timeout=GIT_TIMEOUT_S) if os.path.isdir(operator) else None
    in_operator = bool(there and there.returncode == 0
                       and os.path.realpath(os.path.join(operator, there.stdout.strip())) == here) \
        or corpus_guard.is_operator_checkout(top, operator)
    pointer = corpus_guard.POINTER
    for commit in dict.fromkeys(commits):
        parents = _git("rev-list", "--parents", "-n", "1", commit).split()[1:]
        old = parents[0] if parents else None
        try:
            if len(parents) > 1:
                changes, old = corpus_guard.own_changes(parents, commit)
            elif parents:
                changes = corpus_guard.name_status("diff-tree", "-r", parents[0], commit)
            else:
                changes = corpus_guard.name_status("diff-tree", "-r", "--root", "--no-commit-id", commit)
        except corpus_guard.CannotJudge as e:
            raise Refused(f"cannot tell whether {commit[:12]} writes a memory corpus ({e})") from None
        if not any(p == pointer or p.startswith(corpus_guard.CORPUS_PREFIX) or corpus_guard.OPERATOR_CORPUS.match(p)
                   for _s, p in changes):
            continue
        before = old is not None and corpus_guard.is_pointer(f"{old}:{pointer}")
        after = corpus_guard.is_pointer(f"{commit}:{pointer}")
        forms = corpus_guard.commit_registry_forms(commit) if in_operator else None
        why = corpus_guard.refusals(changes, before, after, form, project, forms)
        if why:
            raise Refused(f"commit {commit[:12]}: " + "\n  ".join(why))


def check(remote_name: str, lines: list[str]) -> None:
    lines = _branch_lines(lines)
    if not lines:
        return
    _operator_present(dict(os.environ))
    _secret_values(lines)
    _corpus_location(lines)
    dry = _dry_run()
    if not dry:
        _attach_proofs(lines)
    excludes = _excludes(dict(os.environ))
    _signed(lines, excludes)
    _rule5(remote_name, lines, excludes)
    _check_direct(lines, remote_name)
    # A push that deletes anything pushes no notes: the hook runs before the
    # deletion, and the nested push would move the very ref a deletion names.
    if not dry and not any(len(f) == 4 and ZERO.match(f[1]) for f in map(str.split, lines)):
        _push_proofs(remote_name)


def _check_direct(lines: list[str], remote_name: str) -> None:
    try:
        info = workingcopy.resolve(os.getcwd())
    except SystemExit as e:
        # A bad marker hides the project, so it cannot hide a push to the
        # branch that might be a direct project's default; any other ref is
        # no business of this hook and must not be held hostage by the marker.
        if any(len(f) == 4 and f[2] in UNKNOWN_PROJECT_DEFAULTS for f in map(str.split, lines)):
            raise Refused(f"{e.code}\n  (the project is unknown, so a push to main or master cannot be "
                          "told from a direct project's default branch)") from None
        return
    project = info.get("project")
    if not project:
        return
    entry = (workingcopy.load_registry().get("projects") or {}).get(project) or {}
    rules = _direct_rules(project)
    if rules is None:
        return
    branch = entry.get("default_branch")
    if not branch:
        raise Refused(f"projects/registry.json gives {project} no default_branch")
    target = f"refs/heads/{branch}"
    for line in lines:
        fields = line.split()
        if len(fields) != 4 or fields[2] != target:
            continue
        _, local, _, remote = fields
        if ZERO.match(local):
            raise Refused(f"deleting {branch} is not a direct push: the default branch of {project} is not removed")
        held = _held_role()
        if held not in rules["roles"]:
            raise Refused(f"the direct push to {branch} is the {' / '.join(rules['roles'])} role's; this "
                          f"session's binding holds {held or '(no role bound)'}, and every other change "
                          "arrives as a pull request")
        if not ZERO.match(remote):
            _fast_forward(branch, local, remote)
        changed = _changed(remote_name, branch, local, remote)
        executable = [p for p, mode, _ in changed if mode == EXECUTABLE]
        if executable:
            raise Refused(f"these files are executable (mode {EXECUTABLE}) and go by pull request "
                          f"(agent-fabric ADR-019 §5 rule 1, {project}), not by a direct push to {branch}:\n  "
                          + "\n  ".join(executable[:20]))
        pr = [p for p, _, deleted in changed if not deleted and rules["pr_paths"].search(p)]
        if pr:
            raise Refused(f"these files go by pull request (agent-fabric ADR-019 §5 rule 1, {project}'s "
                          f"arm.json direct.pr_paths), not by a direct push to {branch}:\n  "
                          + "\n  ".join(pr[:20]) + (f"\n  … ({len(pr)} files)" if len(pr) > 20 else ""))
        # Deletions count here, unlike pr_paths: a record removed or renamed away is as much the
        # owner's ruling as one added, and arm_rules keeps records out of pr_paths.
        if rules["record_paths"] is not None:
            records = [p for p, _, _ in changed if rules["record_paths"].search(p)]
            if records:
                raise Refused(f"these decision records go by pull request for the owner's ruling "
                              f"(agent-fabric ADR-019 §5 rule 1, {project}'s arm.json direct.record_paths), "
                              f"not by a direct push to {branch}:\n  "
                              + "\n  ".join(records[:20]) + (f"\n  … ({len(records)} files)" if len(records) > 20 else ""))


def main(argv: list[str]) -> int:
    try:
        check(argv[1] if len(argv) > 1 else "origin", sys.stdin.read().splitlines())
    except Refused as e:
        print(f"pre-push: {e}", file=sys.stderr)
        return 1
    except SystemExit as e:
        # workingcopy.resolve raises SystemExit(message) on a bad marker.
        print(f"pre-push: {e.code}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as e:
        print(f"pre-push: the project's rules could not be read ({type(e).__name__}: {e})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
