"""tools/fabric/launcher/currency.py — the checkouts kept current: git's answers and the working copy's fast-forward.
A part of tools/fabric/launch.py, whose docstring is the contract."""
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
import tempfile
from fabric_launcher.base import git, FETCH_TIMEOUT_S, HERE, say

# By path like the rest of the launcher's imports (base.py says why); the operator's checkout and the pin it
# carries are one reader's, shared with `upgrade fabric` and moveto (operator_checkout.py).
def _load_operator():
    spec = importlib.util.spec_from_file_location("fabric_operator_checkout", os.path.join(HERE, "operator_checkout.py"))
    m = importlib.util.module_from_spec(spec)
    # Registered before it runs: a dataclass in a module loaded by path looks its own module up by name.
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


operator = _load_operator()


# git's answers for the currency checks; why the fabric must be current
# is said above keep_fabric_current, in launch.py.
def git_status_ok(repo: str, *args: str, timeout: float = git.TIMEOUT_S) -> bool:
    try:
        return git.run(repo, *args, check=False, timeout=timeout).returncode == 0
    except git.GitError:
        return False


def ff_dry_run_ok(repo: str, target: str) -> bool:
    """Whether git would take HEAD to `target` over this working tree: the two-tree update `merge --ff-only` makes,
    run with -n on a throwaway copy of the index. The copy is refreshed first because merge refreshes and read-tree
    does not: a file that was only touched would otherwise fail here and pull fine. The real index is never written,
    so this is safe under `launch --print`. Any failure to ask is "no" (the caller refuses), never a guess."""
    try:
        real = git.out(repo, "rev-parse", "--path-format=absolute", "--git-path", "index")
        with tempfile.TemporaryDirectory(prefix="ff-dry-run-") as tmp:
            copy = os.path.join(tmp, "index")
            shutil.copyfile(real, copy)
            env = {**os.environ, "GIT_INDEX_FILE": copy}
            # update-index exits 1 when a file needs merging or differs; what matters is the dry run's answer.
            git.run(repo, "update-index", "-q", "--refresh", check=False, env=env)
            return git.run(repo, "read-tree", "-m", "-u", "--dry-run", "HEAD", target, check=False, env=env).returncode == 0
    except (git.GitError, OSError):
        return False


def git_text(repo: str, *args: str) -> str | None:
    try:
        r = git.run(repo, *args, check=False)
    except git.GitError:
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def behind_count(repo: str, rng: str) -> int:
    try:
        return int(git_text(repo, "rev-list", "--count", rng) or 0)
    except ValueError:
        return 0


def pull_ff(repo: str, target: str = "origin/main") -> tuple[str, str]:
    """("ok" | "failed" | "timeout", git's first fatal:/error: line, else its last). A fast-forward to
    the origin/main the verdict was judged on, not a `pull`: a pull fetches
    again, so a second network failure (a blip between the two, a ref lock
    another fetch holds) was reported as "cannot fast-forward" on a checkout
    that was clean and could (j224, python-dev-03's relaunch of 2026-11-09,
    mended by an upgrade that merges). The caller fetched just before; a
    pull ended by the bound is a different cause, said differently."""
    try:
        r = git.run(repo, "merge", "-q", "--ff-only", target, check=False)
    except git.GitError as exc:
        return ("timeout" if "no answer within" in exc.reason else "failed"), exc.reason
    if r.returncode == 0:
        return "ok", ""
    lines = [l for l in r.stderr.strip().splitlines() if l.strip() and not l.startswith("hint:")]
    # git ends an overwrite refusal with advice and a bare "Aborting"; the cause is the first fatal:/error: line.
    cause = [l for l in lines if l.startswith(("fatal:", "error:"))]
    return "failed", (cause or lines or [f"git exit {r.returncode}"])[0 if cause else -1]


# ── the fabric checkout's verdict ───────────────────────────────────
# One judgement for the launcher (which acts on it, keep_fabric_current in
# launch.py) and for fabric-fresh (which only asks): a session ended by
# fabric-fresh is relaunched by this same launcher, and a launcher that
# dies on a checkout it cannot bring current leaves the agent with no
# session at all (devex-tooling, 2026-10-11). The question is read-only
# but for the fetches, and for the operator checkout's fast-forward unless
# merge=False (fabric-fresh and `launch --print` pass it: ADR-017 §5 rule 8).
class Verdict:
    """kind: "skip" (not a git checkout with an origin), "offline",
    "current", "behind" (a fast-forward may mend it), "blocked" (a fast-forward
    cannot succeed; `reason` says why), or "pin-refused" (the operator's pin is
    malformed: nothing moves, `reason` says why). `target` is the ref the
    fast-forward goes to: origin/main, or the operator's pin; `notes` are the
    report lines the pin's reader had (no pin in force, a pin the engine
    stays short of)."""
    def __init__(self, kind: str, behind: int = 0, reason: str = "", target: str = "origin/main",
                 notes: list[str] | None = None) -> None:
        self.kind, self.behind, self.reason = kind, behind, reason
        self.target, self.notes = target, notes or []


def pull_blocker(repo: str, target: str = "origin/main") -> str | None:
    """Why `merge --ff-only <target>` is predicted to fail, or None. A
    prediction, for the message and for fabric-fresh (which ends a session
    only on None); the launcher still lets git decide, since a file staged
    with exactly the incoming content is "blocked" here and pulls fine. A pull ended by the bound is not predictable and not here."""
    anc = git_status_ok(repo, "merge-base", "--is-ancestor", "HEAD", target)
    if not anc:
        return f"it has local commits that {target} does not contain"
    try:
        # --no-renames: a rename's old path is a change the pull makes too.
        # --untracked-files=all: the default folds a new directory into one
        # `?? dir/` entry, which names none of the files a pull would write.
        incoming = git.run(repo, "diff", "--name-only", "--no-renames", "-z", "HEAD", target, check=False)
        status = git.run(repo, "status", "--porcelain", "-z", "--untracked-files=all", check=False)
    except git.GitError:
        return None
    if incoming.returncode != 0 or status.returncode != 0:
        return None
    touched = set(filter(None, incoming.stdout.split("\0")))
    # A -z status entry is "XY path"; a rename or copy is followed by its
    # source as a field of its own, with no status prefix: also a dirty path.
    fields = iter(f for f in status.stdout.split("\0") if f)
    dirty: set[str] = set()
    for entry in fields:
        dirty.add(entry[3:])
        if "R" in entry[:2] or "C" in entry[:2]:
            dirty.add(next(fields, ""))
    # A file where the pull needs a directory, or the reverse, collides too.
    hit = sorted(d for d in dirty if any(d == t or t.startswith(d + "/") or d.startswith(t + "/") for t in touched))
    return f"uncommitted changes would be overwritten ({', '.join(hit[:3])})" if hit else None


def fabric_verdict(fabric_root: str, *, merge: bool = True) -> Verdict:
    if not (git_status_ok(fabric_root, "rev-parse", "--is-inside-work-tree")
            and git_status_ok(fabric_root, "remote", "get-url", "origin")):
        return Verdict("skip")
    if not git_status_ok(fabric_root, "fetch", "-q", "origin", "main", timeout=FETCH_TIMEOUT_S):
        return Verdict("offline")
    # The operator's checkout sits beside the engine's; its pin (ADR-045 §6) is where the engine may go.
    # An unreachable operator remote is said by the reader and keeps the pin the checkout last held.
    op = operator.path(os.path.dirname(os.path.realpath(fabric_root)))
    notes = []
    synced = operator.sync(op, fetch_timeout=FETCH_TIMEOUT_S, merge=merge)
    if synced.line and synced.state not in ("absent", "not-a-checkout"):
        notes.append(synced.line)
    plan = operator.engine_plan(fabric_root, operator.read_pin(op))
    if plan.refusal:
        return Verdict("pin-refused", reason=plan.refusal, notes=notes)
    notes += plan.notes or []
    if not plan.target:
        return Verdict("current", target="HEAD", notes=notes)
    behind = behind_count(fabric_root, f"HEAD..{plan.target}")
    if behind <= 0:
        return Verdict("current", target=plan.target, notes=notes)
    why = pull_blocker(fabric_root, plan.target)
    return (Verdict("blocked", behind, why, plan.target, notes) if why
            else Verdict("behind", behind, target=plan.target, notes=notes))


# ── the working copy the session starts in ──────────────────────────
# Its CLAUDE.md and rules are binding the moment the session loads them,
# and a clone left on a week-old main gave a session instructions its
# project had already replaced (a retired review flow, followed live on
# a managed project's PR). The same fetch as keep_fabric_current's (launch.py), but this checkout is the
# session's own work, never the launcher's to refuse: on the default
# branch with nothing uncommitted it is fast-forwarded; on any other
# branch, or with changes, it is left alone and the gap is said, here
# and again to the session by the SessionStart hook.
def keep_working_copy_current(wc: str, fabric_root: str, *, print_only: bool = False) -> None:
    if not wc or os.path.realpath(wc) == os.path.realpath(fabric_root):
        return
    if not git_status_ok(wc, "remote", "get-url", "origin"):
        return
    default = git_text(wc, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD") or "origin/main"
    default = default[len("origin/"):] if default.startswith("origin/") else default
    if not git_status_ok(wc, "fetch", "-q", "origin", default, timeout=FETCH_TIMEOUT_S):
        say(f"launch: could not fetch origin/{default} for {wc} (offline?); its CLAUDE.md is what is checked out.")
        return
    behind = behind_count(wc, f"HEAD..origin/{default}")
    if behind <= 0:
        return
    branch = git_text(wc, "symbolic-ref", "-q", "--short", "HEAD") or "(detached)"
    clean = branch == default and git_status_ok(wc, "diff", "--quiet") and git_status_ok(wc, "diff", "--cached", "--quiet")
    if clean and print_only:
        # The fetch above stays (it moves no checkout); the merge is what a launch does and --print must not.
        say(f"launch: {wc} is {behind} commit(s) behind origin/{default}; a launch would fast-forward it (--print moved nothing).")
    elif clean and git_status_ok(wc, "merge", "-q", "--ff-only", f"origin/{default}"):
        head = git_text(wc, "rev-parse", "--short", "HEAD") or ""
        say(f"launch: {wc} was {behind} commit(s) behind origin/{default}; fast-forwarded to {head}.")
    else:
        say(f"launch: WARNING — {wc} ({branch}) lacks {behind} commit(s) of origin/{default}; "
            "its CLAUDE.md and rules may be older than the project's. Nothing was changed.")
        # Another checkout of the fabric: its hooks and .claude/settings.json are its own and run as the session's, while the
        # code is the verified root's (launch.py exports it). A feature worktree behind main is normal work, so this only says.
        if os.path.isfile(os.path.join(wc, "tools", "fabric", "launch.py")):
            say(f"launch: {wc} is an agent-fabric checkout other than the fabric root: its hooks and .claude/settings.json "
                f"are its own, and the fabric root is {fabric_root}.")


def toplevel(cwd: str) -> str:
    """The launch directory's repository, or "" when it is in none."""
    try:
        return git.toplevel(cwd) or ""
    except git.GitError:
        return ""
