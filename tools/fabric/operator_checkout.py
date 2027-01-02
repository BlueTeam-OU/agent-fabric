#!/usr/bin/env python3
"""tools/fabric/operator_checkout.py — the operator's checkout beside the engine, and the engine pin it carries
(agent-fabric ADR-045 §6, docs/split/move-plan.md §2 item 3).

Every account holds two checkouts: the engine, <projects>/agent-fabric, and the operator repository,
<projects>/blueteam-fabric (BlueTeam-OU/blueteam-fabric, private). Nothing resolves THROUGH the second yet
(step B is later); this module only provisions it, keeps it current, and reads the one thing the operator
decides for the engine: its version.

THE PIN (the owner's decision, 2026-11-12; its file named by ADR-045 §5 rule 8): `engine-ref` at the operator
repository's root, one line, the full 40-hex engine commit. Never `.agent-fabric/fabric-ref`: that is ADR-011's CI
pin, which the drain writes, and reading it held three accounts at a stale engine. One reader, `engine_plan`,
serves the control agent's `upgrade fabric`, the launcher's pull and moveto's entry refresh: the engine
fast-forwards TO the pin and never past it. The pin is read from the operator checkout's refs/remotes/origin/main
as its last fetch left it, whatever branch is checked out (ADR-045 rule 8, 2026-12-31): never HEAD, a local
branch, an unpushed commit or the working tree, so none of those is a pin. Offline, the pin last fetched holds.

  absent          no checkout, no commit and no origin/main, or no engine-ref on origin/main: behaviour is
                  today's (the engine tracks origin/main) with one line saying no pin is in force. An absent pin that froze the engine
                  would stop every upgrade until step D, so absence never holds anything back.
  malformed       present but unreadable, not a regular file, or not exactly one 40-hex id: REFUSED, said;
                  so is a checkout with commits and no origin/main, which cannot tell whether a pin exists.
                  Unknown is not absent: a pin nobody can read is a pin somebody meant.
  pinned          the engine moves to the pin when HEAD is an ancestor of it and the pin is on origin/main.
                  A pin the engine does not have after its fetch, one not on origin/main, one behind HEAD, or
                  one HEAD has diverged from, leaves the engine where it is and says why.

A missing operator checkout is reported and never replaced by the engine's tree (roots: a missing root is a
path that does not exist). An unreachable operator remote is said and is never fatal to the engine half.

Command line (stdout: nothing, except `bundle`'s bundle; stderr: the report lines; the callers parse the exit status only):
  operator_checkout.py ensure  --projects DIR [--dry-run]   clone when absent, fast-forward when present
  operator_checkout.py refresh --engine DIR --projects DIR  sync the operator, then move the engine to the pin
                                                            (or origin/main with no pin); moveto's entry
  operator_checkout.py bundle  --operator DIR               the parent's side of a new account's seed: fetch the
                                                            operator (its checkout fast-forwarded as `ensure` does, said), then its origin/main as an armoured git bundle
                                                            on stdout (new_agent step 5)
  operator_checkout.py seed    --projects DIR               the account's side: the bundle on stdin becomes
                                                            <projects>/blueteam-fabric, never over a path that exists
  exit  0 done or said-and-carried-on; 1 the engine could not be moved, or a bundle could not be made or seeded
        (the line says why); 2 bad argument.
Standard library only; git through git.py.
"""
from __future__ import annotations

import base64
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass

import importlib.util

HERE = os.path.dirname(os.path.realpath(__file__))


def _load_git():
    # By path, never from sys.path: the launcher loads this module from the fabric being launched, and a
    # directory on its path would answer for the launcher's other imports (launcher/base.py says why).
    spec = importlib.util.spec_from_file_location("fabric_git", os.path.join(HERE, "git.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


git = _load_git()

OPERATOR_DIR = "blueteam-fabric"
# SSH, as every account clones its private projects: the repository is private, so an https URL would ask for
# a credential this account may not hold.
DEFAULT_CLONE_URL = "git@github.com:BlueTeam-OU/blueteam-fabric.git"
CLONE_URL_ENV = "AGENT_FABRIC_OPERATOR_CLONE_URL"
PIN_PATH = "engine-ref"
FETCH_TIMEOUT_S = 60
CLONE_TIMEOUT_S = 180
_SHA = re.compile(r"[0-9a-f]{40}")
# git's words for a remote that exists and has no such branch: an empty repository (blueteam-fabric today),
# which is a state of the operator, not an unreachable remote.
_NO_REMOTE_MAIN = "couldn't find remote ref"


def path(projects: str) -> str:
    return os.path.join(projects, OPERATOR_DIR)


def clone_url(environ: dict[str, str] | None = None) -> str:
    env = os.environ if environ is None else environ
    return env.get(CLONE_URL_ENV) or DEFAULT_CLONE_URL


def _noninteractive() -> dict[str, str]:
    # A clone or fetch that asks for a password hangs a bootstrap that nobody is watching.
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    return env


def cause(stderr: str, code: int) -> str:
    """git ends a refusal with advice ("and the repository exists."); the cause is its first fatal:/error:/ssh: line."""
    lines = [l for l in stderr.strip().splitlines() if l.strip() and not l.startswith("hint:")]
    named = [l for l in lines if l.startswith(("fatal:", "error:", "ssh:"))]
    return (named or lines or [f"git exit {code}"])[0 if named else -1]


def is_checkout(op: str) -> bool:
    if not os.path.isdir(op):
        return False
    try:
        top = git.out(op, "rev-parse", "--show-toplevel")
    except git.GitError:
        return False
    return os.path.realpath(top) == os.path.realpath(op)


# ── the operator checkout ───────────────────────────────────────────

@dataclass
class Sync:
    # absent | not-a-checkout | cloned | would-clone | would-update | current | updated | empty | offline | left
    # | present | refused | seeded  (seed's: a path already there, a bundle or git refused, made)
    state: str
    line: str


def absent_line(op: str) -> str:
    return f"operator checkout {op} is absent; no engine pin is in force, the engine tracks origin/main"


def sync(op: str, fetch_timeout: float = FETCH_TIMEOUT_S, *, merge: bool = True) -> Sync:
    """Bring a present operator checkout to its origin/main; never forced. Says what it did not do.
    merge=False is the dry run (`launch --print`, fabric-fresh's question): the fetch into PIN_REF stays, since the pin is read
    from that ref and not from the working tree, and a checkout a merge would have moved is "would-update"."""
    if not os.path.lexists(op):
        return Sync("absent", absent_line(op))
    if not is_checkout(op):
        return Sync("not-a-checkout", f"operator checkout {op} exists but is not a git checkout of its own; left as it is")
    try:
        # An explicit destination: `fetch origin main` updates origin/main only through the clone's configured
        # refspec, and a single-branch or hand-narrowed clone would fetch successfully and still have no pin to read.
        r = git.run(op, "fetch", "-q", "origin", f"+refs/heads/main:{PIN_REF}", check=False, env=_noninteractive(), timeout=fetch_timeout)
    except git.GitError as e:
        return Sync("offline", f"operator checkout {op}: {e.reason}; not refreshed")
    if r.returncode != 0:
        if _NO_REMOTE_MAIN in r.stderr:
            return Sync("empty", f"operator repository at {op} has no main branch yet")
        return Sync("offline", f"operator checkout {op}: remote unreachable ({cause(r.stderr, r.returncode)}); not refreshed")
    try:
        branch = git.out(op, "symbolic-ref", "-q", "--short", "HEAD", check=False)
        # A clone made while the remote was empty has an unborn HEAD, and rev-list on it fails: left alone it
        # would stay empty for ever (its working tree; the pin is read from origin/main, which this fetch just set).
        if git.run(op, "rev-parse", "-q", "--verify", "HEAD^{commit}", check=False).returncode != 0:
            return _fill_unborn(op, branch, merge)
        behind = int(git.out(op, "rev-list", "--count", "HEAD..origin/main"))
    except (git.GitError, ValueError) as e:
        return Sync("left", f"operator checkout {op}: cannot tell how far behind it is ({e}); left as it is")
    if behind == 0:
        return Sync("current", "")
    if branch != "main":
        return Sync("left", f"operator checkout {op} is on {branch or 'a detached HEAD'}, not main, and {behind} commit(s) behind; left as it is")
    if not merge:
        return Sync("would-update", f"operator checkout {op} is {behind} commit(s) behind origin/main; a launch would fast-forward it (--print moved nothing)")
    try:
        git.run(op, "merge", "-q", "--ff-only", "origin/main", env=_noninteractive())
    except git.GitError as e:
        return Sync("left", f"operator checkout {op} cannot fast-forward ({e.reason}); left as it is")
    return Sync("updated", f"operator checkout {op} fast-forwarded {behind} commit(s)")


def _fill_unborn(op: str, branch: str, merge: bool) -> Sync:
    if branch != "main":
        return Sync("left", f"operator checkout {op} has no commits and is on {branch or 'a detached HEAD'}, not main; left as it is")
    if not merge:
        return Sync("would-update", f"operator checkout {op} has no commits; a launch would fill it from origin/main (--print moved nothing)")
    try:
        # merge, not checkout: it refuses to overwrite an untracked file, so a person's files are never lost.
        git.run(op, "merge", "-q", "--ff-only", "origin/main", env=_noninteractive())
    except git.GitError as e:
        return Sync("left", f"operator checkout {op} has no commits and cannot be filled from origin/main ({e.reason}); left as it is")
    return Sync("updated", f"operator checkout {op} had no commits and was filled from origin/main")


def clone(projects: str, url: str, *, dry_run: bool = False) -> Sync:
    """Clone the operator repository beside the engine when it is not there. Never into a path that exists."""
    op = path(projects)
    if os.path.lexists(op):
        return sync(op)
    if dry_run:
        return Sync("would-clone", f"operator checkout {op} would be cloned from {url}")
    try:
        r = git.run(projects, "clone", "-q", url, op, check=False, env=_noninteractive(), timeout=CLONE_TIMEOUT_S)
    except git.GitError as e:
        return Sync("offline", f"operator checkout {op} not cloned from {url}: {e.reason}")
    if r.returncode != 0:
        return Sync("offline", f"operator checkout {op} not cloned from {url}: {cause(r.stderr, r.returncode)}")
    return Sync("cloned", f"operator checkout {op} cloned from {url}")


# ── the seed: a new account's first operator clone, carried by its parent ──

# Why it exists: the account's take-bundle (new_agent step 5) reads the store's writers from this clone's
# origin/main, and the clone is made over SSH at step 6c with the key that very bundle brings. trust.on_main
# keeps refusing a missing clone (no clone is never first contact), so the parent carries its own origin/main.
BUNDLE_BEGIN = "-----BEGIN AGENT-FABRIC OPERATOR BUNDLE-----"
BUNDLE_END = "-----END AGENT-FABRIC OPERATOR BUNDLE-----"
BUNDLE_TIMEOUT_S = 300


def make_bundle(op: str) -> tuple[str, str]:
    """(armoured bundle of op's origin/main, "") or ("", why). Fetched first: a stale origin/main would seed an
    account with a lineage the parent has since moved past, and an unreachable remote is unknown, not current."""
    s = sync(op)
    if s.state in ("absent", "not-a-checkout", "offline", "empty"):
        return "", s.line or absent_line(op)
    # sync may have fast-forwarded the parent's own working tree: said, not silent.
    if s.line:
        print(s.line, file=sys.stderr)
    try:
        if git.run(op, "rev-parse", "-q", "--verify", f"{PIN_REF}^{{commit}}", check=False).returncode != 0:
            return "", f"operator checkout {op} has no origin/main to carry"
        with tempfile.TemporaryDirectory(prefix="operator-bundle-") as tmp:
            path = os.path.join(tmp, "operator.bundle")
            git.run(op, "bundle", "create", "-q", path, PIN_REF, timeout=BUNDLE_TIMEOUT_S)
            with open(path, "rb") as fh:
                body = base64.encodebytes(fh.read()).decode("ascii")
    except (git.GitError, OSError) as e:
        return "", f"operator checkout {op}: no bundle made ({getattr(e, 'reason', e)})"
    return f"{BUNDLE_BEGIN}\n{body}{BUNDLE_END}\n", ""


def _unarmour(text: str) -> bytes:
    lines = [l.strip() for l in text.strip().splitlines()]
    if len(lines) < 3 or lines[0] != BUNDLE_BEGIN or lines[-1] != BUNDLE_END:
        raise ValueError("not an operator bundle (no armour)")
    try:
        return base64.b64decode("".join(lines[1:-1]), validate=True)
    except ValueError as e:
        raise ValueError(f"not an operator bundle ({e})") from None


def seed(projects: str, text: str, url: str) -> Sync:
    """<projects>/blueteam-fabric from a parent's bundle: main checked out at the bundle's origin/main, origin
    the SSH URL, so step 6c finds a checkout and only fast-forwards it. A path that exists is never touched.
    Built beside its place and renamed into it, so an interruption leaves no half-made clone to be taken for one."""
    op = path(projects)
    if os.path.lexists(op):
        return Sync("present", f"operator checkout {op} already exists; not seeded")
    try:
        data = _unarmour(text)
    except ValueError as e:
        return Sync("refused", f"operator checkout {op} not seeded: {e}")
    env = _noninteractive()
    try:
        work = tempfile.mkdtemp(prefix=".operator-seed-", dir=projects)
    except OSError as e:
        return Sync("refused", f"operator checkout {op} not seeded: {e.strerror or e}")
    try:
        bundle_file, repo = os.path.join(work, "operator.bundle"), os.path.join(work, "repo")
        with open(bundle_file, "wb") as fh:
            fh.write(data)
        heads = git.run(work, "bundle", "list-heads", bundle_file, check=False)
        refs = [l.split()[-1] for l in heads.stdout.splitlines() if l.strip()]
        # One ref and no other: the seed makes origin/main and nothing the parent did not mean to carry.
        if heads.returncode != 0 or refs != [PIN_REF]:
            return Sync("refused", f"operator checkout {op} not seeded: the bundle must hold {PIN_REF} and nothing else")
        git.run(work, "init", "-q", "-b", "main", repo, env=env)
        git.run(repo, "fetch", "-q", "--no-tags", bundle_file, f"+{PIN_REF}:{PIN_REF}", env=env, timeout=BUNDLE_TIMEOUT_S)
        git.run(repo, "remote", "add", "origin", url, env=env)
        git.run(repo, "merge", "-q", "--ff-only", "origin/main", env=env)
        git.run(repo, "branch", "-q", "--set-upstream-to=origin/main", "main", env=env)
        # Checked again at the last moment: another seed or a clone may have come while this one was built.
        if os.path.lexists(op):
            return Sync("present", f"operator checkout {op} already exists; not seeded")
        os.rename(repo, op)
    except (git.GitError, OSError) as e:
        return Sync("refused", f"operator checkout {op} not seeded: {getattr(e, 'reason', None) or getattr(e, 'strerror', None) or e}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return Sync("seeded", f"operator checkout {op} seeded from the parent's origin/main; origin is {url}")


# ── the pin ─────────────────────────────────────────────────────────

@dataclass
class Pin:
    kind: str          # "absent" | "pinned" | "malformed"
    sha: str = ""
    why: str = ""      # for absent and malformed: the reason, in the words a line carries


PIN_REF = "refs/remotes/origin/main"


def read_pin(op: str) -> Pin:
    if not os.path.lexists(op):
        return Pin("absent", why=absent_line(op))
    if not is_checkout(op):
        return Pin("absent", why=f"operator checkout {op} is not a git checkout of its own; no engine pin is in force, the engine tracks origin/main")
    try:
        if git.run(op, "rev-parse", "-q", "--verify", f"{PIN_REF}^{{commit}}", check=False).returncode != 0:
            if git.run(op, "rev-parse", "-q", "--verify", "HEAD^{commit}", check=False).returncode != 0:
                return Pin("absent", why=f"operator checkout {op} has no commits; no engine pin is in force, the engine tracks origin/main")
            # Unknown is not absent: a checkout with history and no origin/main may be hiding a pin it never fetched.
            return Pin("malformed", why=f"{PIN_PATH} in {op} cannot be read: the checkout has commits and origin/main is missing")
        entry = git.out(op, "ls-tree", PIN_REF, "--", PIN_PATH)
        if not entry:
            return Pin("absent", why=f"operator checkout {op} has no {PIN_PATH} on origin/main; no engine pin is in force, the engine tracks origin/main")
        mode = entry.split(None, 1)[0]
        if mode not in ("100644", "100755"):
            return Pin("malformed", why=f"{PIN_PATH} in {op} is not a regular file (mode {mode})")
        size = int(git.out(op, "cat-file", "-s", f"{PIN_REF}:{PIN_PATH}"))
        # The byte count is checked beside the text: git.run decodes in text mode, which folds a CRLF into a
        # newline, so only the size tells "sha\r\n" from "sha\n".
        if size not in (40, 41):
            return Pin("malformed", why=f"{PIN_PATH} in {op} is not one full 40-hex commit id ({size} bytes)")
        raw = git.run(op, "cat-file", "blob", f"{PIN_REF}:{PIN_PATH}", errors="replace").stdout
    except (git.GitError, ValueError) as e:
        return Pin("malformed", why=f"{PIN_PATH} in {op} cannot be read ({e})")
    line = raw[:-1] if raw.endswith("\n") else raw
    if not _SHA.fullmatch(line):
        return Pin("malformed", why=f"{PIN_PATH} in {op} is not one full 40-hex commit id")
    return Pin("pinned", sha=line)


# ── the one reader ──────────────────────────────────────────────────

@dataclass
class EnginePlan:
    """target: where to fast-forward the engine to (a commit under a pin, the ref origin/main without one), "" to
    leave it where it is. refusal: set when the pin
    is malformed (a verdict, not a plan). notes: lines for the caller to say."""
    target: str = ""
    refusal: str = ""
    notes: list[str] | None = None

    def __post_init__(self) -> None:
        if self.notes is None:
            self.notes = []


def engine_plan(engine: str, pin: Pin) -> EnginePlan:
    """Where the engine may move, once its own fetch is done. Without a pin that is origin/main as it is today.
    With one it is the pin: reachable, on origin/main, not behind HEAD, a descendant of it. Nothing here moves anything."""
    if pin.kind == "malformed":
        return EnginePlan(refusal=pin.why)
    if pin.kind == "absent":
        # A ref name, not a commit: with no pin the callers go where they always went, and say so.
        return EnginePlan(target="origin/main", notes=[pin.why])
    try:
        have = git.run(engine, "cat-file", "-e", f"{pin.sha}^{{commit}}", check=False).returncode == 0
        if not have:
            return EnginePlan(notes=[f"the operator pins engine {pin.sha[:12]}, which this checkout does not have after its fetch; the engine stays where it is"])
        if git.ok(engine, "merge-base", "--is-ancestor", "HEAD", pin.sha):
            # A commit the checkout merely holds (a fetched contributor branch) is not distributed: ADR-045 rule 8 (A 2026-12-30).
            if not git.ok(engine, "merge-base", "--is-ancestor", pin.sha, "origin/main"):
                return EnginePlan(notes=[f"the operator pins engine {pin.sha[:12]}, which is not on origin/main; the engine stays where it is"])
            return EnginePlan(target=pin.sha)
        if git.ok(engine, "merge-base", "--is-ancestor", pin.sha, "HEAD"):
            return EnginePlan(notes=[f"the engine is ahead of the operator's pin {pin.sha[:12]}; the engine stays where it is"])
    except git.GitError as e:
        return EnginePlan(notes=[f"the pin {pin.sha[:12]} cannot be compared with the engine ({e.reason}); the engine stays where it is"])
    return EnginePlan(notes=[f"the engine has diverged from the operator's pin {pin.sha[:12]}; the engine stays where it is"])


# With a caller's budget the operator fetch gets this share and the engine fetch the next one; the rest is
# local git and process start. The engine half is the one the caller needs, so the operator, whose
# unreachability is never fatal, is the one bounded small.
OPERATOR_SHARE, ENGINE_SHARE = 0.3, 0.5


def refresh(engine: str, projects: str, budget: float | None = None) -> tuple[int, list[str]]:
    """moveto's entry: sync the operator, fetch the engine, fast-forward it to the plan's target. (status, lines).
    `budget` is the seconds the caller will wait for the whole refresh; without it each fetch has its own bound."""
    lines: list[str] = []
    op = path(projects)
    op_timeout = FETCH_TIMEOUT_S if budget is None else min(FETCH_TIMEOUT_S, budget * OPERATOR_SHARE)
    engine_timeout = FETCH_TIMEOUT_S if budget is None else min(FETCH_TIMEOUT_S, budget * ENGINE_SHARE)
    s = sync(op, op_timeout)
    # absent and not-a-checkout are said once, by the pin's own note below.
    if s.line and s.state not in ("absent", "not-a-checkout"):
        lines.append(s.line)
    try:
        git.run(engine, "fetch", "-q", "origin", "main", env=_noninteractive(), timeout=engine_timeout)
    except git.GitError as e:
        return 1, lines + [f"engine git fetch: {e.reason}"]
    plan = engine_plan(engine, read_pin(op))
    if plan.refusal:
        return 1, lines + [plan.refusal]
    lines += plan.notes or []
    if not plan.target:
        return 0, lines
    try:
        git.run(engine, "merge", "-q", "--ff-only", plan.target)
    except git.GitError as e:
        return 1, lines + [e.reason]
    return 0, lines


def main(argv: list[str]) -> int:
    def usage(msg: str) -> int:
        print(f"operator_checkout: {msg}", file=sys.stderr)
        return 2
    if not argv or argv[0] not in ("ensure", "refresh", "bundle", "seed"):
        return usage("usage: ensure --projects DIR [--dry-run] | refresh --engine DIR --projects DIR [--budget SECONDS] "
                     "| bundle --operator DIR | seed --projects DIR")
    if argv[0] == "bundle":
        if len(argv) != 3 or argv[1] != "--operator" or not argv[2]:
            return usage("bundle needs --operator DIR and nothing else")
        text, why = make_bundle(argv[2])
        if why:
            print(why, file=sys.stderr)
            return 1
        sys.stdout.write(text)
        sys.stdout.flush()
        return 0
    if argv[0] == "seed":
        if len(argv) != 3 or argv[1] != "--projects" or not os.path.isdir(argv[2]):
            return usage("seed needs --projects DIR naming a directory and nothing else")
        # Read to the end first: a writer whose reader stops early dies of SIGPIPE and fails the pipeline.
        try:
            text = sys.stdin.buffer.read().decode("ascii")
        except UnicodeDecodeError:
            text = ""
        r = seed(argv[2], text, clone_url())
        print(r.line, file=sys.stderr)
        return 1 if r.state == "refused" else 0
    opts: dict[str, str] = {}
    dry = False
    rest = iter(argv[1:])
    for a in rest:
        if a == "--dry-run" and argv[0] == "ensure":
            dry = True
        elif a in ("--projects", "--engine", "--budget") and (argv[0] == "refresh" or a == "--projects"):
            v = next(rest, None)
            if not v:
                return usage(f"{a} needs a value")
            opts[a] = v
        else:
            return usage(f"unknown argument {a}")
    projects = opts.get("--projects")
    if not projects or not os.path.isdir(projects) or (argv[0] == "refresh" and not opts.get("--engine")):
        return usage("--projects names no directory" if not projects or not os.path.isdir(projects or "") else "--engine is required")
    if argv[0] == "ensure":
        s = clone(projects, clone_url(), dry_run=dry)
        if s.line:
            print(s.line, file=sys.stderr)
        return 0
    budget: float | None = None
    if "--budget" in opts:
        try:
            budget = float(opts["--budget"])
        except ValueError:
            budget = 0.0
        if not (budget > 0 and budget < float("inf")):
            return usage("--budget needs a positive number of seconds")
    rc, lines = refresh(opts["--engine"], projects, budget)
    for l in lines:
        print(l, file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
