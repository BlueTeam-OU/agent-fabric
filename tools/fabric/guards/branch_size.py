#!/usr/bin/env python3
"""tools/fabric/guards/branch_size.py — how big a branch is, and how big it may grow (agent-fabric ADR-019 §5 rule 4,
A 2026-11-24). One definition of the count, read by the commit-msg hook, CI (`check` below), fabric-pr gate and the
session-start jobs line: none of them re-implements it.

THE COUNT at a commit is the work commits among its ancestors that are not on the default branch, folded commits
included. A commit is work by its declaration (rule 3): `Kind: work`; `Kind: review-fix`, or an `Answers:` trailer with
no Kind, is a fix; a merge is a merge; a commit that declares nothing is work. Rule 3's subject heuristics are not
read here: every commit made since the hook began stamping (2026-10-08) declares, and a guard that judged by subject
words would refuse or admit by guesswork. commit_class.py's "another PR's review fix is this PR's work" needs GitHub and
is the gate's refinement, not the branch's.

THE RULE. A commit on the branch's own line (head's first-parent chain) whose count is over refuse_over AND over its
first parent's (a work commit, or a merge that brings work) carries `Owner-Word: <YYYY-MM-DD> "<the owner's words>"`.
A fix and a merge that brings no work never need it. A commit off that line came in through a merge on it, and is
judged once, at that merge (ADR-019 §5 rule 4, A 2026-12-05): an upstream sync's commits form a line of their own whose
counts climb past refuse_over on their own (agent-fabric-fleetdeck#68, 42 of them), and no word on the branch can sit
on them. Nothing over the line escapes: the merge's ancestry holds the folded commit's, so its count is at least that
commit's, and it brings it, so it is over its first parent's. A sync fast-forwarded onto the branch has no merge to
carry the word and puts its commits on the line, each judged: a sync over refuse_over is merged with --no-ff.

THE THRESHOLDS (thresholds()): the repository's commits.advice_over and refuse_over as this account last read them from
GitHub (arm_policy.load writes cache_path(repo) after each read), else the fleet's policies/arming.json in the operator repository, else
FLEET below: a clone without the file, or with one of an unusable shape. No operator tree at all (operator_missing) is
a refusal of a work commit in the hook, and the default said everywhere else (#890 F1, j1489). The hook makes no
GitHub call: a commit must not wait on the network, and a copy one read old is the owner's chosen trade (2026-11-24).
Which source answered is always said.

CLI (CI's leg, and a by-hand check):
  branch_size.py ci                                      the pull request's range (GITHUB_EVENT_PATH), as ci() says
  branch_size.py check <base> <head> [--refuse-over N]   exit 1 and one line per commit lacking the trailer; 0 otherwise
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from typing import NamedTuple

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import roots  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "runtime"))
import identity  # noqa: E402  the state dir has one owner (ADR-003 rule 1)

# What a tree without commits.refuse_over in its arming.json gets: the owner's numbers of 2026-11-24.
FLEET = {"advice_over": 16, "refuse_over": 32}
OWNER_WORD = re.compile(r'\d{4}-\d{2}-\d{2} +"[^"]*\S[^"]*"')  # fullmatch only
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


class Row(NamedTuple):
    sha: str
    count: int
    parent_count: int
    work: bool
    merge: bool
    owner_word: str
    mainline: bool = True  # on head's first-parent chain; False: judged at the merge that brought it


def _git(*args: str, cwd: str | None = None) -> str:
    out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {out.stderr.strip()}")
    return out.stdout


def cache_path(repository: str) -> str:
    """The account's copy of `repository`'s thresholds, as arm_policy.load last read them. Under the agent's state dir,
    never the tree: it is one account's reading, not policy."""
    if not (REPO.fullmatch(repository) and all(p not in (".", "..") for p in repository.split("/"))):
        raise ValueError(f"not an <owner>/<name>: {repository!r}")
    owner, name = repository.split("/")
    return os.path.join(identity.agent_state_dir(), "arming-cache", owner, name + ".json")


def _pair(doc: object) -> tuple[int, int] | None:
    """advice_over and refuse_over from a document that holds them, or None when either is not a whole number >= 1 or
    refuse_over is not above advice_over: a malformed copy is no source, and the next one answers."""
    if not isinstance(doc, dict):
        return None
    a, r = doc.get("advice_over"), doc.get("refuse_over")
    ok = all(isinstance(v, int) and not isinstance(v, bool) and v >= 1 for v in (a, r))
    return (a, r) if ok and r > a else None


def operator_missing(environ=None) -> str | None:
    """Why the fleet's arming.json has no operator tree to be read from, or None when there is one: the variable names
    what is not a directory, no clone can be named (no home in the password database), or the login's clone is not
    there. Keyed on the tree, never the file, as commit_hooks.owner_role and the pre-push hook are (#890 F1): a clone
    that lacks arming.json, or holds one of an unusable shape, is the built-in default as it always was."""
    if roots.operator_named(environ):
        named = roots.operator_root(environ)
        return None if os.path.isdir(named) else f"{roots.ENV_OPERATOR} names {named}, which is not a directory"
    try:
        root = roots.operator_root(environ)
    except ValueError as e:
        return f"no operator clone can be named ({e})"
    return None if os.path.isdir(root) else f"no operator clone at {root}"


def fleet(path: str | None = None) -> tuple[int, int, str]:
    if path is None:
        missing = operator_missing()
        if missing:
            return FLEET["advice_over"], FLEET["refuse_over"], f"built-in default ({missing})"
        path = roots.policy("arming.json")
    try:
        with open(path, encoding="utf-8") as f:
            commits = json.load(f).get("commits", {})
    except (OSError, ValueError, AttributeError):
        return FLEET["advice_over"], FLEET["refuse_over"], "built-in default (fleet policy unreadable)"
    merged = {**FLEET, **{k: commits[k] for k in FLEET if k in commits}}
    pair = _pair(merged)
    if pair is None:
        return FLEET["advice_over"], FLEET["refuse_over"], f"built-in default ({path} malformed)"
    return pair[0], pair[1], "fleet policy"


def own_copy(repository: str | None) -> tuple[int, int, str] | None:
    """The account's copy of `repository`'s thresholds, with where it came from; None when there is none usable."""
    if not repository:
        return None
    try:
        path = cache_path(repository)
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (ValueError, OSError):
        doc = None
    pair = _pair(doc)
    if pair is not None and doc.get("repository") == repository:
        return pair[0], pair[1], f"{repository}'s policy as read {doc.get('read_at', 'at an unknown time')}"
    return None


def thresholds(repository: str | None, fleet_path: str | None = None) -> tuple[int, int, str]:
    """(advice_over, refuse_over, source); source names the copy and when it was read, or the fleet. Never refuses:
    the session-start line and fabric-jobs say the default they fell to; the commit-msg hook is the one that refuses
    where the fleet's copy has no operator tree (hook)."""
    copy = own_copy(repository)
    if copy is not None:
        return copy
    a, r, src = fleet(fleet_path)
    return a, r, src + (f" (no copy of {repository}'s own read yet)" if repository else "")


def repository_of(cwd: str | None = None) -> str | None:
    """<owner>/<name> of the checkout's origin, as GitHub spells it; None for a remote that is not GitHub's."""
    try:
        url = _git("remote", "get-url", "origin", cwd=cwd).strip()
    except RuntimeError:
        return None
    m = re.search(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/?$", url)
    return m.group(1) if m and REPO.fullmatch(m.group(1)) else None


def default_base(cwd: str | None = None) -> str | None:
    """origin's default branch as a ref, or None when the checkout has no remote-tracking default."""
    try:
        target = _git("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", cwd=cwd).strip()
        # origin/HEAD outlives a renamed default branch (master to main, then a pruning fetch): a target that is gone
        # is no base, and counting from it would refuse every commit (review of #703, F1).
        _git("rev-parse", "--verify", "--quiet", target, cwd=cwd)
        return target
    except RuntimeError:
        pass
    for ref in ("refs/remotes/origin/main", "refs/remotes/origin/master"):
        try:
            _git("rev-parse", "--verify", "--quiet", ref, cwd=cwd)
            return ref
        except RuntimeError:
            continue
    return None


def _work(kind: str, answers: str, merge: bool) -> bool:
    if merge:
        return False
    kinds = [k.strip() for k in kind.splitlines() if k.strip() in ("work", "review-fix")]
    if kinds:
        return kinds[-1] == "work"
    return not answers.strip()


def walk(base: str, head: str = "HEAD", cwd: str | None = None) -> list[Row]:
    """Every commit of base..head, oldest first, with its count and its first parent's."""
    sep, end = "\x1f", "\x1e"
    fmt = sep.join(["%H", "%P", "%(trailers:key=Kind,valueonly,separator=%x0a)",
                    "%(trailers:key=Answers,valueonly,separator=%x20)",
                    "%(trailers:key=Owner-Word,valueonly,separator=%x0a)"]) + end
    out = _git("log", "--topo-order", "--reverse", f"--format={fmt}", f"{base}..{head}", cwd=cwd)
    commits: dict[str, tuple[list[str], bool, str]] = {}
    order: list[str] = []
    for rec in out.split(end):
        rec = rec.strip("\n")
        if not rec:
            continue
        sha, parents, kind, answers, word = (rec.split(sep) + [""] * 5)[:5]
        ps = parents.split()
        merge = len(ps) > 1
        commits[sha] = (ps, _work(kind, answers, merge), word.strip().splitlines()[-1].strip() if word.strip() else "")
        order.append(sha)
    # count(c) = |work commits in ancestors(c) ∩ range|; sets, since a fold shares ancestors with its integrator.
    seen: dict[str, frozenset[str]] = {}
    rows = []
    for sha in order:
        ps, work, word = commits[sha]
        anc: set[str] = set()
        for p in ps:
            anc |= seen.get(p, frozenset())
        if work:
            anc.add(sha)
        seen[sha] = frozenset(anc)
        first = len(seen.get(ps[0], frozenset())) if ps else 0
        rows.append(Row(sha, len(anc), first, work, len(ps) > 1, word))
    # The first-parent chain from head, from the parents already read: it stops where a first parent leaves the range.
    # Head is resolved explicitly (^{commit} peels a tag), not read from the last row, so the chain does not rest on
    # log order. A non-empty range whose head is not among its rows would mark no line and judge nothing: said, loudly.
    line: set[str] = set()
    at = _git("rev-parse", "--verify", "--quiet", f"{head}^{{commit}}", cwd=cwd).strip() if order else None
    while at in commits and at not in line:
        line.add(at)
        ps = commits[at][0]
        at = ps[0] if ps else None
    if order and not line:
        raise RuntimeError(f"{head} is not among the commits of {base}..{head}: its first-parent line cannot be read")
    return [r._replace(mainline=r.sha in line) for r in rows]


def offenders(rows: list[Row], refuse_over: int) -> list[Row]:
    """The commits on the branch's own line over refuse_over, over their first parent, without a well-formed Owner-Word."""
    return [r for r in rows if r.mainline and r.count > refuse_over and r.count > r.parent_count
            and not OWNER_WORD.fullmatch(r.owner_word)]


def count(base: str, heads: list[str], cwd: str | None = None) -> int:
    """Work commits reachable from any of `heads` and not from `base`: the count a commit with those parents starts from."""
    if not heads:
        return 0
    out = _git("log", "--no-merges", "--format=%(trailers:key=Kind,valueonly,separator=%x0a)%x1f"
               "%(trailers:key=Answers,valueonly,separator=%x20)%x1e", *heads, f"^{base}", cwd=cwd)
    n = 0
    for rec in out.split("\x1e"):
        # strip("\n") only: str.strip() takes \x1f for whitespace, and would drop every commit that declares nothing,
        # which rule 3 counts as work (found by #703's round-3 fixture).
        rec = rec.strip("\n")
        if not rec:
            continue
        kind, _, answers = rec.partition("\x1f")
        n += _work(kind, answers, False)
    return n


def _trailers(msg_path: str, cwd: str | None = None) -> list[tuple[str, str]]:
    out = _git("interpret-trailers", "--parse", msg_path, cwd=cwd)
    return [(k.strip().lower(), v.strip()) for k, sep, v in (t.partition(":") for t in out.splitlines()) if sep]


def hook(msg_path: str, amend: bool, merge_head: str = "", cwd: str | None = None) -> tuple[int, list[str]]:
    """The commit-msg hook's judgement of the commit being made, after the Kind: stamp: (1, why) to refuse, (0, lines to
    say) otherwise. Nothing to judge (no remote default branch, no HEAD yet, on the default branch itself): (0, [])."""
    base = default_base(cwd)
    try:
        head = _git("rev-parse", "--verify", "--quiet", "HEAD", cwd=cwd).strip()
    except RuntimeError:
        return 0, []
    if not base:
        return 0, []
    branch = _git("rev-parse", "--abbrev-ref", "HEAD", cwd=cwd).strip()
    if branch == base.rsplit("/", 1)[-1]:
        return 0, []
    if amend:
        heads = _git("rev-list", "--parents", "-n", "1", head, cwd=cwd).split()[1:]
    else:
        heads = [head] + ([merge_head] if merge_head else [])
    merging = len(heads) > 1
    pairs = _trailers(msg_path, cwd)
    kinds = [v for k, v in pairs if k == "kind"]
    work = not merging and _work("\n".join(kinds), " ".join(v for k, v in pairs if k == "answers"), False)
    before = count(base, heads[:1], cwd)
    after = count(base, heads, cwd) + work
    repository = repository_of(cwd)
    # The fleet's rung with no operator tree under it: FLEET would stand in for a refuse_over the operator may have
    # lowered, without a word. Only a commit that brings work is refused, the one refuse_over decides; a fix or a merge
    # that brings none never needs the word, so it is made and the missing clone said (#890 F1, j1489).
    missing = operator_missing() if own_copy(repository) is None else None
    if missing:
        why = (f"{missing} (ADR-045): commits.refuse_over is read from its policies/arming.json, and this account "
               f"holds no copy of {repository or 'this repository'}'s own")
        if after > before:
            return 1, [f"commit-msg: {why} — not committed. Clone the operator repository there, or name one with "
                       f"{roots.ENV_OPERATOR}."]
        return 0, [f"commit-msg: {why}; this commit brings no work, so no threshold is asked."]
    advice, refuse, src = thresholds(repository)
    words = [v for k, v in pairs if k == "owner-word"]
    if after > refuse and after > before and not (words and OWNER_WORD.fullmatch(words[-1])):
        return 1, [f"commit-msg: this commit takes the branch to {after} work commits, over commits.refuse_over {refuse} "
                   f"({src}). Land the branch first; past {refuse} a commit needs the owner's word in it, as a trailer",
                   "  Owner-Word: <YYYY-MM-DD> \"<the owner's words>\"",
                   "(agent-fabric ADR-019 §5 rule 4). A review fix (Answers:) is never refused."]
    # Advice, never a refusal: between advice_over and refuse_over the branch still arms (the owner, 2026-11-30). But
    # one plain line was read as noise: a project's PR of 2026-11-30 (j1059's finding) took 17 more work commits past
    # 16 with this said on every one, and opened at about 38. So it is worded as the instruction it is, with what is
    # left before the refusal. The commit-msg hook has checks after this one, so the line never says the commit is made.
    if after >= advice:
        if after > refuse:
            arms = (f"  2. take the review and arm it — it arms, every commit past commits.refuse_over {refuse} "
                    "carrying its own Owner-Word: trailer;")
            left = (f"Past {refuse}: each further work commit is refused without an Owner-Word: trailer "
                    "(agent-fabric ADR-019 §5 rule 4).")
        else:
            arms = f"  2. take the review and arm it — it still arms, up to commits.refuse_over {refuse} work commits;"
            left = (f"{refuse - after} work commit(s) left before each one is refused without an Owner-Word: trailer "
                    "(agent-fabric ADR-019 §5 rule 4).")
        return 0, [f"commit-msg: STOP ADDING WORK — the branch holds {after} work commits, at or over "
                   f"commits.advice_over {advice} ({src}). Its next step is landing:",
                   "  1. open its pull request now if it has none;",
                   arms,
                   "  3. only review fixes (Answers:) and supplies already delivered go on it now; new work waits "
                   "for a new branch after it merges.",
                   left]
    return 0, []


def check(base: str, head: str, refuse_over: int | None = None, cwd: str | None = None) -> int:
    if refuse_over is None:
        _, refuse_over, src = fleet()
    else:
        src = "given"
    bad = offenders(walk(base, head, cwd=cwd), refuse_over)
    for r in bad:
        print(f"{r.sha[:12]}: work commit {r.count} of the branch, over commits.refuse_over {refuse_over} ({src}), "
              f"with no Owner-Word: <YYYY-MM-DD> \"<the owner's words>\" trailer (agent-fabric ADR-019 §5 rule 4)",
              file=sys.stderr)
    return 1 if bad else 0


class OperatorUnreadable(Exception):
    """The fleet's arming.json is the operator repository's, and it could not be read: ci() refuses."""


def _base_refuse_over(top: str, base: str, environ) -> tuple[int, str]:
    """(refuse_over, where it came from) as the BASE holds the fleet's arming.json. Until move-plan step D the base
    commit holds it under operator/; after it the engine's base holds none, and the operator repository's main
    does (roots.operator_git: the checkout AGENT_FABRIC_OPERATOR_GIT names, else the login's clone). A file the
    engine's base lacks is the built-in default as it always was. An operator repository that cannot be read, or
    cannot be named, raises OperatorUnreadable: FLEET standing in would pass a branch over a limit the operator
    lowered (review of #870, F1). Asked with the operator git variables only, as lint._operator_base asks: an
    exported AGENT_FABRIC_OPERATOR names a working tree, and git reads what git stores; inside the engine it once
    passed on the built-in default, outside it refused a base whose operator/ was there (j1447)."""
    try:
        og = roots.operator_git(top, base, roots.operator_git_environ(environ))
        rel = og.path("policies", "arming.json")
    except ValueError as e:
        raise OperatorUnreadable(f"cannot name the fleet's arming.json: {e}") from None
    if og.foreign:
        try:
            r = subprocess.run(["git", "-C", og.git_dir, "show", f"{og.ref}:{rel}"], capture_output=True, text=True,
                               timeout=60, env=og.env())
        except (OSError, subprocess.SubprocessError) as e:
            raise OperatorUnreadable(f"cannot read {rel} at {og.ref} in the operator repository {og.git_dir} ({e})") from e
        if r.returncode != 0:
            why = (r.stderr.strip().splitlines() or [f"git exit {r.returncode}"])[-1]
            raise OperatorUnreadable(f"cannot read {rel} at {og.ref} in the operator repository {og.git_dir} ({why})")
        text, at = r.stdout, f"{rel} at {og.ref} in {og.git_dir}"
    else:
        try:
            text, at = _git("show", f"{base}:{rel}"), f"{rel} at the base"
        except RuntimeError:
            text, at = None, ""
    try:
        doc = json.loads(text) if text is not None else None
    except ValueError:
        doc = None
    commits = doc.get("commits", {}) if isinstance(doc, dict) else {}
    pair = _pair({**FLEET, **{k: commits[k] for k in FLEET if k in commits}}) if isinstance(doc, dict) else None
    return (pair[1], at) if pair else (FLEET["refuse_over"], "built-in default")


def ci(environ=os.environ) -> int:
    """CI's leg: the PR's range from the event payload, judged against the fleet's refuse_over, never as the PR's head
    holds it, so a PR cannot raise its own limit: until move-plan step D as the BASE commit holds it (operator/ in
    the engine), after it as the operator repository's main holds it (_base_refuse_over). That repository unread
    is a refusal with the authority guards' status, common.OPERATOR_UNREADABLE (4), and a line naming what was
    not read. A workflow token cannot read a settings repository, so a repository's own override is the gate's to
    hold (ADR-019 §5 rule 4). No range: said, and passed, as the attribution guard does."""
    import ban_generated_by_attribution as attribution
    import common  # OPERATOR_UNREADABLE; only CI's leg needs it, so the hook, gate and session-start load no more
    rng = attribution.resolve_range(environ)
    if rng is None:
        print("branch_size: no commit range to judge (not a pull request, or a shallow clone): NOT ENFORCED here")
        return 0
    base, head = rng
    # A merge queue's run judges GitHub's own merge of the PR onto the queue base: that commit carries no trailer and
    # brings every work commit at once, so it is judged by the PR it merges, its second parent (review of #703, F5).
    if environ.get("GITHUB_EVENT_NAME") == "merge_group":
        parents = _git("rev-list", "--parents", "-n", "1", head).split()[1:]
        if len(parents) == 2:
            head = parents[1]
    top = _git("rev-parse", "--show-toplevel").strip()
    try:
        refuse, src = _base_refuse_over(top, base, environ)
    except OperatorUnreadable as e:
        print(f"branch_size: {e}: the fleet's refuse_over is unknown: refused, never judged by the built-in "
              f"default (exit {common.OPERATOR_UNREADABLE})", file=sys.stderr)
        return common.OPERATOR_UNREADABLE
    rows = walk(base, head)
    print(f"branch_size: {max((r.count for r in rows), default=0)} work commits in {base[:12]}..{head[:12]}, "
          f"refuse_over {refuse} ({src})")
    return check(base, head, refuse)


def main(argv: list[str]) -> int:
    if argv == ["ci"]:
        try:
            return ci()
        except RuntimeError as e:
            print(f"branch_size: {e}", file=sys.stderr)
            return 1
    if len(argv) >= 3 and argv[0] == "check":
        n = None
        if len(argv) == 5 and argv[3] == "--refuse-over" and argv[4].isdigit():
            n = int(argv[4])
        elif len(argv) != 3:
            print("usage: branch_size.py check <base> <head> [--refuse-over N]", file=sys.stderr)
            return 2
        try:
            return check(argv[1], argv[2], n)
        except RuntimeError as e:
            print(f"branch_size: {e}", file=sys.stderr)
            return 1
    print("usage: branch_size.py check <base> <head> [--refuse-over N]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
