"""tools/fabric/jobsparts/branching.py — the branch a job starts on, chosen before any work (ADR-037 rule 10, step 3).
A part of tools/fabric/jobs.py, whose docstring is the contract.

The order: the for/ branch a supply job's request names (job["deliver_to"]), unless a pull request from it merged; else the job's own
recorded branch, always: a job that records a branch is resumed on it (its worktree recreated from the branch when gone) and is never
given another job's, so a branch that has landed or is gone from this clone and origin is refused, said, never replaced (the one
exception: a paused job asked to --repoint is taken from a landed branch to this agent's one open pull request, which may be armed
if it is in no merge queue and the repository disarms on push); a blocked job whose recorded branch landed counts as one with no branch; only a job
with no branch gets one: the branch of another login that the job's working copy, a linked worktree, has checked out (a supply
job commits onto a merging contributor's branch, which no for/ name of this login can name, j294); else this agent's open pull request in the repository, when it is still addable; else, for a job that needs that
pull request merged first, a block on it; else a new branch off the freshly fetched default branch. Whatever is chosen is not behind
the default branch unless the merge conflicts: an existing branch gets the default merged into it, locally and unpushed, in a worktree
of its own, and a conflicting merge is undone and handed to the fresh session (Choice.conflict, j258)."""
from __future__ import annotations

import os
import re
import sys
from typing import NamedTuple
from fabric_jobs import vcs
from fabric_jobs.base import FABRIC_ROOT, HERE, Refused, _load, identity

TYPES = ("feat", "fix", "docs", "chore", "test", "refactor")


class Choice(NamedTuple):
    kind: str                  # "own", "open-pr", "new" or "blocked"
    branch: str | None
    worktree: str | None
    pr: int | None = None
    repo: str | None = None
    note: str = ""
    repointed: bool = False    # a paused job's landed branch replaced by the open pull request's (--repoint)
    conflict: str = ""         # origin/<default> did not merge into the branch: undone, left for the fresh session to merge by hand
    merge_with: str = ""       # the ref that conflicted, origin/<default>: the repository's default branch is not always main
    hooks: str = ""            # the line that says core.hooksPath was written into the job's clone (ensure_hooks); empty when it was not


def slug_of(job: dict) -> str:
    """The job id and the first words of its title, without the parenthetical tail ("(REQUEST …)") a request adds."""
    title = re.sub(r"\([^)]*\)", " ", job["title"])
    words = re.findall(r"[a-z0-9]+", title.lower(), re.ASCII)[:6]
    return "-".join([job["id"], *words])[:48].rstrip("-")


def branch_name(job: dict, kind: str) -> str:
    return f"{identity.current_host()}/{identity.current_agent()}/{kind}/{slug_of(job)}"


def _worktree_path(wc: str, branch: str) -> str:
    return f"{os.path.realpath(vcs.main_checkout(wc))}-{branch.rsplit('/', 1)[-1]}"


def _checkout(wc: str, branch: str) -> str:
    """The worktree that has `branch` checked out, made beside the working copy when there is none."""
    have = vcs.worktree_of(wc, branch)
    if have and not os.path.isdir(have):
        # A swept worktree stays registered until pruned, and `worktree add` refuses a branch it still shows checked out there.
        vcs.run(wc, "worktree", "prune")
        have = None
    if have:
        return have
    path = _worktree_path(wc, branch)
    if os.path.exists(path):
        raise Refused(f"{path} exists but does not have {branch} checked out: move it away, or check the branch out there")
    if vcs.local_branch_exists(wc, branch):
        vcs.run(wc, "worktree", "add", path, branch)
    else:
        vcs.run(wc, "worktree", "add", "--track", "-b", branch, path, f"origin/{branch}")
    return path


class MergeConflict(Refused):
    """origin/<default> does not merge into the branch. The merge is already undone; `path` is the branch's worktree. Not a refusal
    of the switch: the job's copy is where the guard allows the merge (ADR-037 rule 3), and the session that ended a job stands
    outside it, so the merge is handed to the fresh session (j258: a refusal here left only fabric-fresh --job by hand)."""
    def __init__(self, message: str, path: str, ref: str):
        super().__init__(message)
        self.path = path
        self.ref = ref


def _up_to_date(kind: str, wc: str, branch: str, default: str, pr: int | None = None, repo: str | None = None, note: str = "") -> Choice:
    try:
        return Choice(kind, branch, bring_up_to_date(wc, branch, default), pr, repo, note)
    except MergeConflict as e:
        return Choice(kind, branch, e.path, pr, repo, note, conflict=str(e), merge_with=e.ref)


def bring_up_to_date(wc: str, branch: str, default: str) -> str:
    """The worktree of `branch`, with origin/<default> merged into it unless it already holds it. A worktree with changes, a
    branch that cannot fast-forward to its origin are refused; a conflicting merge is undone and raised as MergeConflict."""
    path = _checkout(wc, branch)
    if vcs.dirty(path):
        raise Refused(f"{path} has uncommitted changes on {branch}: commit them before the branch is brought up to date")
    if vcs.remote_tip(wc, branch) and not vcs.question(path, "merge-base", "--is-ancestor", f"origin/{branch}", "HEAD"):
        if vcs.run(path, "merge", "--ff-only", f"origin/{branch}", check=False).returncode != 0:
            raise Refused(f"{branch} and origin/{branch} have diverged in {path}: reconcile them first")
    if not vcs.question(path, "merge-base", "--is-ancestor", f"origin/{default}", "HEAD"):
        r = vcs.run(path, "merge", "--no-edit", f"origin/{default}", check=False, timeout=120)
        if r.returncode != 0:
            undone = vcs.run(path, "merge", "--abort", check=False).returncode == 0
            if not undone:
                # Half-merged is never handed on: the fresh session would start in a conflicted tree.
                raise Refused(f"origin/{default} does not merge into {branch} cleanly in {path} and the merge could NOT be undone: "
                              "run git merge --abort there, then switch again")
            raise MergeConflict(f"origin/{default} does not merge into {branch} cleanly in {path} (merge undone)", path, f"origin/{default}")
    return path


def _my_open_prs(repo: str) -> list[dict]:
    prefix = f"{identity.current_host()}/{identity.current_agent()}/"
    rows = vcs.gh.pr_list(["number", "headRefName", "isDraft"], repo=repo)
    return [r for r in rows if isinstance(r, dict) and str(r.get("headRefName", "")).startswith(prefix)]


def _row(repo: str, number: int) -> dict:
    counts = _load("fabric_pr_counts", os.path.join(FABRIC_ROOT, "tools", "fabric", "github", "pr_counts.py"))
    rows = counts.count_rows([f"{repo}#{number}"])
    return rows[0] if rows else {}


def _advice_over(repo: str) -> int:
    """commits.advice_over of `repo`: a branch at it is landed, not added to. Read through branch_size.thresholds, which
    falls back to the fleet's number for a repository whose own policy this account has not read yet."""
    size = _load("fabric_branch_size", os.path.join(HERE, "guards", "branch_size.py"))
    return size.thresholds(repo)[0]


def _judge(row: dict, repo: str, number: int, held_ok: bool = False) -> str | None:
    """None when the pull request `row` describes can take another commit, else why not. `held_ok`: an armed pull request that is in no
    merge queue takes one (its first push disarms it; whether the repository does is _no_disarm's to say); a queued one never does, a push races the queue."""
    if not row.get("ok") or row.get("state") != "open" or not isinstance(row.get("work"), int):
        return f"{repo}#{number} could not be read ({row.get('error') or row.get('line') or 'no row'})"
    if row.get("armed") != "unarmed" and not (held_ok and row.get("armed") == "armed"):
        return f"{repo}#{number} is {row.get('armed')}"
    # The branch's own count, as the commit-msg hook and the gate read it, not the arming count (review of #703, F8).
    size = row.get("branch_work")
    if not isinstance(size, int):
        return f"{repo}#{number}: its branch's size could not be read"
    if size >= _advice_over(repo):
        return f"{repo}#{number} holds {size} work commits"
    return None


def _addable(repo: str, number: int) -> str | None:
    return _judge(_row(repo, number), repo, number)


def _landed(wc: str, repo: str, branch: str) -> bool:
    """Whether a pull request from `branch` merged: its delivery is on the default branch and the name is spent."""
    return bool(vcs.gh.pr_list(["number"], repo=repo, state="merged", search=f"head:{branch}"))


def _no_disarm(repo: str, default: str) -> str | None:
    """None when `repo` is known to disarm an armed pull request on a push (the workflow disarm-on-push.yml on its default branch, or a
    ruleset on it requiring fabric/armed, so a head pushed later waits for its own arming), else why that is not known. Fail closed: a
    read that fails or an answer of another shape is "not known", never "does": the note "the first push disarms it" is printed only
    where this holds, and elsewhere an armed pull request would keep its arming on a head nobody reviewed (coordinator, 2026-11-09)."""
    reasons = []
    try:
        found = vcs.gh.api(f"repos/{repo}/contents/.github/workflows/disarm-on-push.yml?ref={default}")
        if isinstance(found, dict) and found.get("type") == "file":
            return None
        reasons.append("the workflow answer is not a file")
    except vcs.gh.GhError as e:
        reasons.append("no disarm-on-push.yml on " + default if e.status == 404 else f"the workflow could not be read ({e.reason})")
    try:
        rules = vcs.gh.api(f"repos/{repo}/rules/branches/{default}")
        if not isinstance(rules, list):
            reasons.append("the rules could not be read (not a list)")
        elif any(isinstance(r, dict) and r.get("type") == "required_status_checks"
                 and any(isinstance(c, dict) and c.get("context") == "fabric/armed"
                         for c in ((r.get("parameters") or {}).get("required_status_checks") or []))
                 for r in rules):
            return None
        else:
            reasons.append(f"no rule on {default} requires fabric/armed")
    except (vcs.gh.GhError, AttributeError, TypeError) as e:
        reasons.append(f"the rules could not be read ({getattr(e, 'reason', e)})")
    return "; ".join(reasons)


def _repoint(wc: str, repo: str, job: dict, landed: str, default: str) -> Choice:
    """A paused job whose branch a pull request landed, taken to this agent's one open pull request in the repository (j641): the work
    continued there. Never a pick among several, and never a pull request that cannot take more commits: the refusal says which."""
    mine = _my_open_prs(repo)
    if len(mine) != 1:
        found = f"{len(mine)} open pull requests of this login in {repo}" + (f" ({', '.join('#' + str(p['number']) for p in mine)})" if mine else "")
        raise Refused(f"{job['id']} records branch {landed}, which a pull request has landed, and --repoint needs exactly one open pull request "
                      f"of this login to take it to: {found}; close {job['id']} (fabric-jobs done or drop), or switch to another job by its id")
    number, head = int(mine[0]["number"]), str(mine[0]["headRefName"])
    row = _row(repo, number)     # one read: the verdict and the armed note must describe the same pull request
    why = _judge(row, repo, number, held_ok=True)
    if why is not None:
        raise Refused(f"{job['id']} records branch {landed}, which a pull request has landed, and the one open pull request cannot take it: {why}")
    if row.get("armed") == "armed":
        unsafe = _no_disarm(repo, default)
        if unsafe is not None:
            raise Refused(f"{job['id']} records branch {landed}, which a pull request has landed, and the one open pull request #{number} is armed "
                          f"and {repo} is not known to disarm it on push: {unsafe}; unarm it, or close {job['id']} (fabric-jobs done or drop)")
    armed = "; it is armed (held, in no merge queue): the first push disarms it" if row.get("armed") == "armed" else ""
    return _up_to_date("open-pr", wc, head, default, number, repo,
                       f"re-pointed from {landed}, which a pull request landed, to your open pull request #{number}{armed}")._replace(repointed=True)


def _repoint_offer(job: dict, repo: str) -> str:
    """The refusal's third way out beside done and drop (j641): `--repoint`, named when this login has the one open pull request it takes the
    job to. With none or several there is nothing to offer, and none is made; a lookup that fails offers nothing either, since the refusal
    stands without it."""
    try:
        mine = _my_open_prs(repo)
    except vcs.gh.GhError:
        return ""
    if len(mine) != 1:
        return ""
    return f"; or take it to your open pull request #{mine[0]['number']}: fabric-jobs switch {job['id']} --repoint"


def checkout_of_project(path: str | None, project: str | None) -> bool | None:
    """Whether `path` is a checkout of `project`, by the registry's own resolver over every remote it lists for each project: True when
    origin names `project`, False only when it names another registered project, None when that cannot be told (no project, no origin,
    a remote no project lists). Both the configured URL and the one insteadOf resolves it to are asked, as an alias names the repository
    only as resolved and a mirror only as configured. The registry, not the job's record, is the witness: a pause before j164
    overwrote the job's working copy with the foreign worktree, so the record alone agrees with itself."""
    if not project or not path or not os.path.isdir(path):
        return None
    wc = _load("fabric_workingcopy", os.path.join(FABRIC_ROOT, "tools", "fabric", "workingcopy.py"))
    try:
        registry = wc.load_registry()
        urls = [vcs.run(path, *ask, check=False) for ask in (("config", "--get", "remote.origin.url"), ("remote", "get-url", "origin"))]
    except (vcs.VcsError, OSError, ValueError):
        return None
    named = {wc.project_for_remote(r.stdout.strip(), registry) for r in urls if r.returncode == 0 and r.stdout.strip()} - {None}
    if wc.canonical_project(project, registry) in named:
        return True
    return False if named else None


def _resume(wc: str, repo: str, job: dict, default: str, repoint: bool) -> Choice:
    """The job's recorded branch, prepared. One that is on neither this clone nor origin, or that a pull request landed, is refused
    and said: replacing it would hand the job a branch that is another's work (j511 got j513's). A paused job asked to `repoint` is the
    one exception for a landed branch."""
    own = job["branch"]
    # A recorded worktree of another repository than the job's working copy is another project's work (j164: j170 held j168's
    # branch and worktree): never resumed, and `fabric-jobs project <id> <project> --forget-checkout` clears the record.
    there = job.get("worktree")
    if there and (vcs.same_repo(there, wc) is False or checkout_of_project(there, job.get("project")) is False):
        # A working copy that is itself the foreign checkout (what a pause before j164 left) cannot name the repair: that command is
        # refused for a DIR of another project, so a checkout of the job's own project is asked for.
        dir_for_repair = f"<a checkout of {job.get('project')}>" if checkout_of_project(wc, job.get("project")) is False else wc
        raise Refused(f"{job['id']} records branch {own} and worktree {there}, a checkout of another repository than {wc}, the job's "
                      f"working copy or the project's: it is not resumed there; clear the record with fabric-jobs project {job['id']} "
                      f"{job.get('project') or '<project>'} --working-copy {dir_for_repair} --forget-checkout")
    # Landed is asked first: a merged branch is usually deleted too, and "restore it" would be the wrong advice for it.
    if _landed(wc, repo, own):
        if repoint and job["state"] == "paused":
            return _repoint(wc, repo, job, own, default)
        offer = (_repoint_offer(job, repo) if job["state"] == "paused"
                 else f"; --repoint was asked and applies only to a paused job ({job['id']} is {job['state']})" if repoint else "")
        raise Refused(f"{job['id']} records branch {own}, which a pull request has landed: it is not replaced; close {job['id']} "
                      f"(fabric-jobs done or drop), or switch to another job by its id{offer}")
    if not (vcs.local_branch_exists(wc, own) or vcs.remote_tip(wc, own)):
        raise Refused(f"{job['id']} records branch {own}, which is on neither this clone nor origin: it is not replaced; restore the branch, "
                      f"or drop {job['id']} and add its work again")
    return _up_to_date("own", wc, own, default, note="the job's own branch, work already begun")


def _foreign_checked_out(wc: str, default: str) -> str | None:
    """The branch `wc` has checked out when `wc` is a linked worktree on a branch that is neither the default nor one of this
    login's but shaped as another login's (<host>/<login>/<type>/…), else None: a job added with --working-copy on another login's branch is meant to work on it (j294). A main checkout is not asked: it sits
    on whatever the last command left, and a job added from it is not thereby aimed at that branch. A detached HEAD names no branch."""
    top = vcs.toplevel(wc)
    if not top or os.path.realpath(vcs.main_checkout(top)) == os.path.realpath(top):
        return None
    r = vcs.run(top, "symbolic-ref", "-q", "--short", "HEAD", check=False)
    if r.returncode not in (0, 1):      # 1 is a detached HEAD under -q; anything else is git failing, which is not "no branch"
        raise vcs.VcsError(f"git symbolic-ref HEAD in {top}: exit {r.returncode}: {(r.stderr.strip().splitlines() or [''])[-1]}")
    branch = r.stdout.strip() if r.returncode == 0 else ""
    # A login's branch is <host>/<login>/<type>/<what> (branch_name, the for/ names): other three-part names (dependabot/…, a fork's
    # user/fix/x) are no login's work to continue.
    parts = branch.split("/")
    if (not branch or branch == default or len(parts) < 4 or parts[2] not in (*TYPES, "for")
            or branch.startswith(f"{identity.current_host()}/{identity.current_agent()}/")):
        return None
    return branch


def _checkout_of(job: dict) -> str:
    """A git checkout to ask in: the job's working copy, or, for a job with a branch of its own whose worktree is gone (a sweep removed
    it), the checkout it was made beside (`_worktree_path` names a worktree <checkout>-<last segment of the branch>), where it is made again."""
    wc = job.get("working_copy")
    if wc and vcs.toplevel(wc):
        return wc
    own = job.get("branch")
    suffix = f"-{own.rsplit('/', 1)[-1]}" if own else None
    for path in (job.get("worktree"), wc):
        if suffix and path and path.endswith(suffix) and vcs.toplevel(path[:-len(suffix)]):
            return path[:-len(suffix)]
    raise Refused(f"{job['id']} has no working copy that is a git checkout ({wc or 'none recorded'}): no branch can be chosen; "
                      f"name one with fabric-jobs project {job['id']} {job.get('project') or '<project>'} --working-copy DIR")


HOOKS_REL = "policies/githooks"    # bootstrap.py's HOOKS_REL: the engine's hooks, which stamp Fabric-Role and hold the fences


def _common_dir(path: str) -> str:
    return os.path.realpath(vcs.text(path, "rev-parse", "--path-format=absolute", "--git-common-dir"))


def ensure_hooks(wc: str) -> str:
    """Wire the engine's hooks into the clone `wc` belongs to when it is a registered project's and has no core.hooksPath; the line to
    say, or "" when nothing was written. Bootstrap step 5 (working_copy_hooks) wires only projects/*, and a job worktree shares its
    clone's config: a clone outside projects/ ran no commit-msg, stamped no Fabric-Role, and CI alone refused the commits (j180).
    The rule is bootstrap's: a checkout that resolves to no registered project is left alone, the engine's own repository keeps step 4's
    relative value (an absolute one would flip on every bootstrap run, review of #86), and a value already set stays, re-pointing being
    bootstrap's. The path is anchored on the engine's MAIN checkout: a job worktree of agent-fabric is swept, and a dead hooksPath runs
    nothing, silently. A value that cannot be written, or a registry that cannot be read, refuses the switch: the commits would go
    unstamped."""
    wcmod = _load("fabric_workingcopy", os.path.join(FABRIC_ROOT, "tools", "fabric", "workingcopy.py"))
    try:
        pid = wcmod.resolve(wc, wcmod.load_registry()).get("project")
    except (SystemExit, OSError, ValueError, TypeError, AttributeError) as e:
        # SystemExit is also a marker naming a project the registry does not know: the text is the resolver's own.
        raise Refused(f"{wc}: its project could not be resolved ({getattr(e, 'code', None) or e}), so it is not known whether its "
                      "commits need the fabric's hooks; fix what that says, then switch again") from None
    if not pid:
        return ""
    try:
        if _common_dir(wc) == _common_dir(FABRIC_ROOT):
            return ""
        if vcs.run(wc, "config", "--get", "core.hooksPath", check=False).returncode == 0:
            return ""
    except vcs.VcsError as e:
        raise Refused(f"{wc} ({pid}): could not tell whether it has the fabric's hooks ({e}); its commits might carry no Fabric-Role") from None
    hooks = os.path.join(os.path.realpath(vcs.main_checkout(FABRIC_ROOT)), HOOKS_REL)
    if not os.path.isdir(hooks):
        raise Refused(f"{wc} ({pid}) has no core.hooksPath and the engine's hooks are not at {hooks}: its commits would carry no "
                      "Fabric-Role; run bootstrap from the engine's main checkout, then switch again")
    try:
        vcs.run(wc, "config", "core.hooksPath", hooks)
    except vcs.VcsError as e:
        raise Refused(f"{wc} ({pid}): core.hooksPath could not be written ({e}); its commits would carry no Fabric-Role") from None
    return f"{wc} ({pid}): core.hooksPath = {hooks}"


def choose(job: dict, *, kind: str, needs_merged: bool, repoint: bool = False) -> Choice:
    """The branch for `job`, prepared: fetched, checked out in a worktree and up to date, or with the default's conflicting merge left
    undone and named in Choice.conflict. Refused when it cannot be one."""
    wc = _checkout_of(job)
    # Before any worktree is made, not at each `worktree add`: every Choice that carries a path (new, supply, resumed, brought up to
    # date, conflicted) is a worktree of this clone and shares its config, and a refusal here leaves nothing made.
    hooks = ensure_hooks(wc)
    try:
        return _choose(wc, job, kind=kind, needs_merged=needs_merged, repoint=repoint)._replace(hooks=hooks)
    except Refused:
        # The value is written whatever happens next: a refusal is never a reason to leave it unsaid.
        if hooks:
            print(f"  +  {hooks}", file=sys.stderr)
        raise


def _choose(wc: str, job: dict, *, kind: str, needs_merged: bool, repoint: bool) -> Choice:
    try:
        vcs.fetch(wc)
        default = vcs.default_branch(wc)
        own = job.get("branch")
        repo = vcs.gh.this_repo(wc)
        supply = job.get("deliver_to")
        # A job that began on another branch keeps it: the name may have been recorded after its work started.
        if supply and (not own or own == supply) and not _landed(wc, repo, supply):
            if vcs.local_branch_exists(wc, supply) or vcs.remote_tip(wc, supply):
                return _up_to_date("own", wc, supply, default, note="the for/ branch the request names, the job's to deliver on")
            path = _worktree_path(wc, supply)
            if os.path.exists(path):
                raise Refused(f"{path} exists but does not have {supply} checked out: move it away, or check the branch out there")
            vcs.run(wc, "worktree", "add", "--no-track", "-b", supply, path, f"origin/{default}")
            return Choice("new", supply, path, note=f"the for/ branch the request names, new off origin/{default}")
        # A blocked job waited on something and its branch has since landed (the usual case: it was blocked on its own pull
        # request): the work on that branch is on the default branch, so the job is one with no branch (rule 10 step 3). A paused
        # or active job is not: its branch is work in hand, and a landed one is refused as before.
        # --repoint asked of it is still refused (the flag applies to a paused job only), as it always was.
        if own and job["state"] == "blocked" and not repoint and _landed(wc, repo, own):
            own = None
        if own:
            return _resume(wc, repo, job, default, repoint)
        theirs = _foreign_checked_out(wc, default)
        if theirs:
            # Never replaced by this login's open pull request: that is another job's branch, and the guard (ADR-037 rule 3) would refuse
            # the commits the job was added to make.
            if _landed(wc, repo, theirs):
                raise Refused(f"{job['id']}'s working copy {wc} has {theirs} checked out, which a pull request has landed: it is not "
                              f"replaced; check another branch out there, or close {job['id']} (fabric-jobs done or drop)")
            return _up_to_date("own", wc, theirs, default, note="the branch the working copy has checked out")
        mine = _my_open_prs(repo)
        if len(mine) > 1:
            raise Refused(f"{len(mine)} open pull requests of this login in {repo} ({', '.join('#' + str(p['number']) for p in mine)}): "
                          "one is allowed; land or close the others first")
        if mine:
            number, head = int(mine[0]["number"]), str(mine[0]["headRefName"])
            why = _addable(repo, number)
            if why is None:
                return _up_to_date("open-pr", wc, head, default, number, repo, f"your open pull request #{number}")
            if needs_merged:
                return Choice("blocked", None, None, number, repo, f"{why}; the job needs it merged")
        # A branch of the generated name may exist: one a pull request landed that no job records, or one a refused
        # switch left. A new name is made beside it, never a refusal the agent has no command to clear.
        base = branch_name(job, kind)
        name = next((n for n in [base] + [f"{base}-{i}" for i in range(2, 10)]
                     if not (vcs.local_branch_exists(wc, n) or vcs.remote_tip(wc, n) or os.path.exists(_worktree_path(wc, n)))), None)
        if name is None:
            raise Refused(f"branches {base} to {base}-9 or their worktrees exist: remove the ones that are finished")
        path = _worktree_path(wc, name)
        vcs.run(wc, "worktree", "add", "--no-track", "-b", name, path, f"origin/{default}")
        return Choice("new", name, path, note=f"a new branch off origin/{default}")
    except vcs.EmptyRemote as e:
        # Not created here: the first push to a new repository is its owner's or its project's, never a side effect of a switch.
        raise Refused(f"origin ({e.url}) has no branches yet: push the repository's first commit to its default branch "
                      "(git push origin HEAD:<branch> from a clone with one: the branch the remote's HEAD names, main unless it was set up otherwise), "
                      "then switch again") from None
    except vcs.VcsError as e:
        raise Refused(f"the branch for {job['id']} could not be chosen: {e}") from None
    except vcs.gh.GhError as e:
        raise Refused(f"the branch for {job['id']} could not be chosen: {e.reason}") from None
    except ValueError as e:        # gh printed something that is not JSON
        raise Refused(f"the branch for {job['id']} could not be chosen: gh's answer was not readable ({e})") from None
