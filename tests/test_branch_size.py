#!/usr/bin/env python3
"""tools/fabric/guards/branch_size.py: the branch count and the Owner-Word rule of agent-fabric ADR-019 §5 rule 4
(A 2026-11-24), on throwaway repositories, and where the thresholds come from."""
from __future__ import annotations

import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric", "guards"))
import branch_size  # noqa: E402

# Every scratch directory goes however the run ends: the suite names what a test leaves behind.
_SCRATCH: list[str] = []
atexit.register(lambda: [shutil.rmtree(d, ignore_errors=True) for d in _SCRATCH])


def scratch(prefix: str) -> str:
    d = tempfile.mkdtemp(prefix=prefix)
    _SCRATCH.append(d)
    return d

ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def commit(repo: str, subject: str, *trailers: str) -> str:
    msg = subject + ("\n\n" + "\n".join(trailers) if trailers else "")
    git(repo, "commit", "-q", "--allow-empty", "--no-verify", "-m", msg)
    return git(repo, "rev-parse", "HEAD")


def repo() -> str:
    d = scratch("branch-size-")
    git(d, "init", "-q", "-b", "main")
    commit(d, "root", "Kind: work")
    git(d, "switch", "-q", "-c", "feat")
    return d


def cases() -> list[tuple[str, bool]]:
    out = []
    r = repo()
    for i in range(3):
        commit(r, f"w{i}", "Kind: work")
    commit(r, "fix", "Answers: F1", "Kind: review-fix")
    commit(r, "answers only", "Answers: F2")
    commit(r, "undeclared")
    rows = branch_size.walk("main", "HEAD", cwd=r)
    out.append(("work, a fix, an Answers-only fix and an undeclared commit count 3,3,3,4 at the end",
                [x.count for x in rows] == [1, 2, 3, 3, 3, 4]))
    out.append(("count() agrees with walk(): an undeclared commit is work there too",
                branch_size.count("main", ["HEAD"], cwd=r) == 4))
    out.append(("under refuse_over nothing is an offender", branch_size.offenders(rows, 4) == []))
    bad = branch_size.offenders(rows, 2)
    out.append(("past refuse_over the work commits are offenders, the fixes never",
                [x.count for x in bad] == [3, 4] and all(x.work for x in bad)))

    r = repo()
    commit(r, "w1", "Kind: work")
    commit(r, "w2", "Kind: work", 'Owner-Word: 2026-11-24 "go on"')
    rows = branch_size.walk("main", "HEAD", cwd=r)
    out.append(("an Owner-Word trailer admits the commit", branch_size.offenders(rows, 1) == []))
    commit(r, "w3", "Kind: work", "Owner-Word: yes")
    rows = branch_size.walk("main", "HEAD", cwd=r)
    out.append(("a malformed Owner-Word does not", [x.count for x in branch_size.offenders(rows, 1)] == [3]))

    # A fold: a contributor's branch of 3 work commits merged into an integrator's branch of 2.
    r = repo()
    commit(r, "i1", "Kind: work")
    commit(r, "i2", "Kind: work")
    git(r, "switch", "-q", "-c", "supply", "main")
    for i in range(3):
        commit(r, f"s{i}", "Kind: work")
    git(r, "switch", "-q", "feat")
    git(r, "merge", "-q", "--no-ff", "--no-verify", "-m", "fold supply", "supply")
    rows = branch_size.walk("main", "HEAD", cwd=r)
    merge = rows[-1]
    out.append(("a fold counts its commits at its merge", merge.merge and merge.count == 5 and merge.parent_count == 2))
    bad = branch_size.offenders(rows, 4)
    out.append(("a fold that crosses refuse_over is judged once, at its merge", [x.sha for x in bad] == [merge.sha]))
    git(r, "commit", "-q", "--amend", "--no-verify", "-m", 'fold supply\n\nOwner-Word: 2026-11-24 "fold it"')
    out.append(("the merge's Owner-Word admits the fold",
                branch_size.offenders(branch_size.walk("main", "HEAD", cwd=r), 4) == []))
    commit(r, "after", "Answers: F1", "Kind: review-fix")
    out.append(("a review fix past the line is never refused",
                branch_size.offenders(branch_size.walk("main", "HEAD", cwd=r), 4) == []))
    out.append(("check() exits 1 on an offender and 0 without",
                branch_size.check("main", "HEAD", 1, cwd=r) == 1 and branch_size.check("main", "HEAD", 9, cwd=r) == 0))

    out += sync_cases()

    # The commit-msg hook's judgement, against a remote-tracking default branch and the built-in 16/32 replaced by a
    # fleet file of 2/3.
    out += hook_cases()

    # Thresholds: the account's copy first, then the fleet file, then the built-in default.
    state = scratch("branch-size-state-")
    fleet = os.path.join(state, "arming.json")
    with open(fleet, "w") as f:
        json.dump({"commits": {"advice_over": 10, "refuse_over": 20}}, f)
    old = os.environ.get("AGENT_FABRIC_STATE_DIR")
    os.environ["AGENT_FABRIC_STATE_DIR"] = state
    try:
        a, rr, src = branch_size.thresholds("o/r", fleet)
        out.append(("no copy: the fleet file, said so", (a, rr) == (10, 20) and "no copy" in src))
        path = branch_size.cache_path("o/r")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as f:
            json.dump({"repository": "o/r", "read_at": "2026-11-24T00:00:00Z", "advice_over": 5, "refuse_over": 7}, f)
        a, rr, src = branch_size.thresholds("o/r", fleet)
        out.append(("a copy answers with its read time", (a, rr) == (5, 7) and "2026-11-24" in src))
        with open(path, "w") as f:
            json.dump({"repository": "o/r", "advice_over": 7, "refuse_over": 7}, f)
        out.append(("a copy with refuse_over not above advice_over is no source",
                    branch_size.thresholds("o/r", fleet)[:2] == (10, 20)))
        with open(fleet, "w") as f:
            json.dump({"commits": {"advice_over": 16}}, f)
        out.append(("a fleet file without refuse_over gets the built-in 32", branch_size.fleet(fleet)[:2] == (16, 32)))
        out.append(("an unreadable fleet file gets the built-in default, said so",
                    "unreadable" in branch_size.fleet(os.path.join(state, "none.json"))[2]))
    finally:
        if old is None:
            os.environ.pop("AGENT_FABRIC_STATE_DIR", None)
        else:
            os.environ["AGENT_FABRIC_STATE_DIR"] = old
    for bad_name in ("../x", "o/..", "o"):
        try:
            branch_size.cache_path(bad_name)
            out.append((f"cache_path refuses {bad_name!r}", False))
        except ValueError:
            out.append((f"cache_path refuses {bad_name!r}", True))
    return out


def sync_cases() -> list[tuple[str, bool]]:
    """An upstream sync (agent-fabric-fleetdeck#68): a line of its own off the base, longer than refuse_over, merged in.
    Its commits are judged at the merge, never one by one (ADR-019 §5 rule 4, A 2026-12-05)."""
    out = []
    word = 'Owner-Word: 2026-12-05 "sync it"'

    def upstream(r: str, n: int, inner_merge: bool = False) -> str:
        git(r, "switch", "-q", "-c", "upstream", "main")
        for i in range(n):
            commit(r, f"u{i}", "Kind: work")
        if inner_merge:  # upstream's own merge, unworded, as upstream makes them
            git(r, "switch", "-q", "-c", "side", "upstream~1")
            commit(r, "side", "Kind: work")
            git(r, "switch", "-q", "upstream")
            git(r, "merge", "-q", "--no-ff", "--no-verify", "-m", "upstream's own merge", "side")
        return git(r, "rev-parse", "upstream")

    r = repo()
    commit(r, "i1", "Kind: work")
    commit(r, "i2", "Kind: work")
    up = upstream(r, 6, inner_merge=True)
    git(r, "switch", "-q", "feat")
    git(r, "merge", "-q", "--no-ff", "--no-verify", "-m", "sync upstream", up)
    rows = branch_size.walk("main", "HEAD", cwd=r)
    merge = rows[-1]
    off = [x for x in rows if not x.mainline]
    out.append(("an upstream sync: its line, inner merge included, is off the branch's line; the merge is on it",
                merge.mainline and len(off) == 8 and max(x.count for x in off) == 7 and merge.count == 9))
    out.append(("an unworded sync over refuse_over: the merge is the one offender, never upstream's commits",
                [x.sha for x in branch_size.offenders(rows, 4)] == [merge.sha]))
    git(r, "commit", "-q", "--amend", "--no-verify", "-m", "sync upstream\n\n" + word)
    rows = branch_size.walk("main", "HEAD", cwd=r)
    out.append(("the merge's Owner-Word admits the whole sync", branch_size.offenders(rows, 4) == []))
    after = commit(r, "after", "Kind: work")
    out.append(("work on the branch after the sync still needs its own word",
                [x.sha for x in branch_size.offenders(branch_size.walk("main", "HEAD", cwd=r), 4)] == [after]))
    # Head named every way a caller names it: the line, and so the judgement, is the same. An annotated tag is peeled.
    git(r, "tag", "-a", "-m", "t", "vt", "HEAD")
    line = [x.mainline for x in branch_size.walk("main", "HEAD", cwd=r)]
    out.append(("a sha, an annotated tag and a branch name as head mark the same line as HEAD",
                all([x.mainline for x in branch_size.walk("main", h, cwd=r)] == line
                    for h in (after, after[:9], "vt", "refs/heads/feat"))))
    out.append(("an empty range walks to no rows", branch_size.walk("feat", "main", cwd=r) == []
                and branch_size.walk("main", "main", cwd=r) == []))

    # The merge made the other way round: upstream's line is the first parent, the branch's own work the second.
    r = repo()
    commit(r, "i1", "Kind: work")
    commit(r, "i2", "Kind: work")
    upstream(r, 6)
    git(r, "merge", "-q", "--no-ff", "--no-verify", "-m", "reversed", "feat")
    rows = branch_size.walk("main", "upstream", cwd=r)
    bad = branch_size.offenders(rows, 4)
    out.append(("a reversed merge: upstream's line is the branch's line, so its commits and the merge offend",
                rows[-1].sha in [x.sha for x in bad] and len(bad) == 3))

    # A sync fast-forwarded onto the branch has no merge to carry the word: every commit past the line is judged.
    r = repo()
    up = upstream(r, 6)
    git(r, "switch", "-q", "feat")
    git(r, "merge", "-q", "--ff-only", up)
    rows = branch_size.walk("main", "HEAD", cwd=r)
    out.append(("a fast-forwarded sync is not rescued: each commit past refuse_over offends",
                all(x.mainline for x in rows) and [x.count for x in branch_size.offenders(rows, 4)] == [5, 6]))
    return out


def hook_cases() -> list[tuple[str, bool]]:
    out = []
    state = scratch("branch-size-hook-")
    fleet = os.path.join(state, "arming.json")
    with open(fleet, "w") as f:
        json.dump({"commits": {"advice_over": 2, "refuse_over": 3}}, f)
    real = branch_size.fleet
    branch_size.fleet = lambda path=None: real(fleet)
    # The operator tree the fleet's rung reads from is there: no-clone is operator_cases'.
    real_missing = branch_size.operator_missing
    branch_size.operator_missing = lambda environ=None: None
    try:
        r = repo()
        git(r, "update-ref", "refs/remotes/origin/main", "main")
        msg = os.path.join(state, "msg")

        def judge(text: str, amend: bool = False, merge_head: str = "") -> tuple[int, list[str]]:
            with open(msg, "w") as f:
                f.write(text)
            return branch_size.hook(msg, amend, merge_head, cwd=r)

        out.append(("the first work commit: nothing said", judge("a\n\nKind: work\n") == (0, [])))
        commit(r, "w1", "Kind: work")
        rc, lines = judge("b\n\nKind: work\n")
        out.append(("at advice_over: admitted with the land-it line", rc == 0 and "advice_over 2" in lines[0]))
        commit(r, "w2", "Kind: work")
        commit(r, "w3", "Kind: work", 'Owner-Word: 2026-11-24 "ok"')
        rc, lines = judge("c\n\nKind: work\n")
        out.append(("past refuse_over without the word: refused", rc == 1 and "refuse_over 3" in lines[0]))
        out.append(("with the word: admitted", judge('c\n\nKind: work\nOwner-Word: 2026-11-24 "go"\n')[0] == 0))
        out.append(("a review fix past it: admitted", judge("d\n\nAnswers: F1\nKind: review-fix\n")[0] == 0))
        out.append(("an amend of the last work commit keeps its count: admitted",
                    judge('w3\n\nKind: work\nOwner-Word: 2026-11-24 "ok"\n', amend=True)[0] == 0))
        git(r, "switch", "-q", "main")
        out.append(("on the default branch itself: nothing judged", judge("e\n\nKind: work\n") == (0, [])))
        # A dangling origin/HEAD (the default branch renamed, the old ref pruned) is no base: the hook falls back to
        # origin/main instead of refusing every commit (review of #703, F1).
        git(r, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/master")
        out.append(("a dangling origin/HEAD falls back to origin/main", branch_size.default_base(r) == "refs/remotes/origin/main"))
        git(r, "symbolic-ref", "--delete", "refs/remotes/origin/HEAD")
        git(r, "switch", "-q", "-c", "small")
        git(r, "switch", "-q", "-c", "sup")
        for i in range(4):
            commit(r, f"s{i}", "Kind: work")
        sup = git(r, "rev-parse", "HEAD")
        git(r, "switch", "-q", "small")
        rc, lines = judge("Merge branch 'sup'\n", merge_head=sup)
        out.append(("a fold that crosses refuse_over: refused at its merge", rc == 1))
        out.append(("the same fold with the word: admitted",
                    judge('Merge sup\n\nOwner-Word: 2026-11-24 "fold"\n', merge_head=sup)[0] == 0))
        # CI's leg: the payload's range, judged against the BASE commit's fleet file, which says 1.
        os.makedirs(os.path.join(r, "operator", "policies"))
        git(r, "switch", "-q", "main")
        with open(os.path.join(r, "operator", "policies", "arming.json"), "w") as f:
            json.dump({"commits": {"advice_over": 1, "refuse_over": 2}}, f)
        git(r, "add", "-A")
        base = commit(r, "policy", "Kind: work")
        git(r, "switch", "-q", "-c", "pr")
        for i in range(3):
            commit(r, f"p{i}", "Kind: work")
        head = git(r, "rev-parse", "HEAD")
        event = os.path.join(state, "event.json")
        with open(event, "w") as f:
            json.dump({"pull_request": {"base": {"sha": base}, "head": {"sha": head}}}, f)
        here = os.getcwd()
        os.chdir(r)
        try:
            env = {"GITHUB_EVENT_PATH": event}
            out.append(("ci(): the payload's range over the base's refuse_over is refused", branch_size.ci(env) == 1))
            with open(os.path.join(r, "operator", "policies", "arming.json"), "w") as f:
                json.dump({"commits": {"advice_over": 8, "refuse_over": 9}}, f)
            git(r, "add", "-A")
            commit(r, "raise my own limit", "Kind: work", 'Owner-Word: 2026-11-24 "x"')
            with open(event, "w") as f:
                json.dump({"pull_request": {"base": {"sha": base}, "head": {"sha": git(r, "rev-parse", "HEAD")}}}, f)
            out.append(("ci(): a PR that raises refuse_over in its own head is still judged by the base's",
                        branch_size.ci(env) == 1))
            # A merge queue's run: GitHub's merge of the PR onto the base carries no trailer; it is judged by the PR it
            # merges (its second parent), so a PR whose commits all carry their words passes (review of #703, F5).
            git(r, "switch", "-q", "-c", "worded", base)
            for i in range(3):
                commit(r, f"q{i}", "Kind: work", *(['Owner-Word: 2026-11-24 "q"'] if i >= 2 else []))
            pr_head = git(r, "rev-parse", "HEAD")
            git(r, "switch", "-q", "--detach", base)
            git(r, "merge", "-q", "--no-ff", "--no-verify", "-m", "Merge pull request #1", pr_head)
            queue = git(r, "rev-parse", "HEAD")
            with open(event, "w") as f:
                json.dump({"merge_group": {"base_sha": base, "head_sha": queue}}, f)
            out.append(("ci(): a merge_group run judges the queued PR, not GitHub's unworded merge",
                        branch_size.ci({**env, "GITHUB_EVENT_NAME": "merge_group"}) == 0))
            out.append(("ci(): the same range read as a plain push still sees the merge (the control)",
                        branch_size.ci(env) == 1))
        finally:
            os.chdir(here)
    finally:
        branch_size.fleet = real
        branch_size.operator_missing = real_missing
    return out


def operator_cases() -> list[tuple[str, bool]]:
    """No operator tree under the fleet's rung: the hook refuses a work commit naming what is missing, and makes a fix
    (#890 F1, j1489); a clone without arming.json keeps the built-in default, and an account copy of the repository's
    own policy needs no clone. Mutation: hook() without its operator_missing refusal passes the first case."""
    sys.path.insert(0, ROOT)
    import roots
    from tests.instance_fixtures import login_home_at
    out = []
    state = scratch("branch-size-op-")
    home = os.path.join(state, "home")
    os.makedirs(home)
    r = repo()
    git(r, "update-ref", "refs/remotes/origin/main", "main")
    msg = os.path.join(state, "msg")
    saved = {k: os.environ.get(k) for k in (roots.ENV_OPERATOR, "AGENT_FABRIC_STATE_DIR")}
    os.environ.pop(roots.ENV_OPERATOR, None)
    os.environ["AGENT_FABRIC_STATE_DIR"] = os.path.join(state, "state")

    def judge(text: str) -> tuple[int, list[str]]:
        with open(msg, "w") as f:
            f.write(text)
        return branch_size.hook(msg, False, cwd=r)

    try:
        with login_home_at(roots, home):
            clone = roots.operator_root()
            rc, lines = judge("a\n\nKind: work\n")
            out.append(("no clone: a work commit is refused, the clone named",
                        rc == 1 and f"no operator clone at {clone} (ADR-045)" in "".join(lines[:1]), lines))
            rc, lines = judge("b\n\nAnswers: F1\nKind: review-fix\n")
            out.append(("no clone: a review fix is made, the clone said", rc == 0 and "no operator clone" in "".join(lines[:1]), lines))
            out.append(("no clone: thresholds() says the default it fell to, never refuses",
                        f"no operator clone at {clone}" in branch_size.thresholds(None)[2]))
            os.environ[roots.ENV_OPERATOR] = os.path.join(state, "nowhere")
            rc, lines = judge("a\n\nKind: work\n")
            out.append(("a named operator that is not a directory: refused, the name said",
                        rc == 1 and "which is not a directory" in "".join(lines[:1]), lines))
            os.environ.pop(roots.ENV_OPERATOR)
            os.makedirs(clone)
            rc, lines = judge("a\n\nKind: work\n")
            out.append(("the control: a clone without arming.json keeps the built-in default", (rc, lines) == (0, []), lines))
            os.rmdir(clone)
            git(r, "remote", "add", "origin", "https://github.com/o/r.git")
            path = branch_size.cache_path("o/r")
            os.makedirs(os.path.dirname(path))
            with open(path, "w") as f:
                json.dump({"repository": "o/r", "read_at": "2027-01-01T00:00:00Z", "advice_over": 5, "refuse_over": 7}, f)
            out.append(("no clone, but the account's copy of the repository's own: admitted",
                        judge("a\n\nKind: work\n") == (0, [])))
        saved_home = roots.login_home
        def no_home():
            raise ValueError("this login has no home directory in the password database")
        roots.login_home = no_home
        try:
            git(r, "remote", "remove", "origin")  # takes refs/remotes/origin/* with it: the base put back
            git(r, "update-ref", "refs/remotes/origin/main", "main")
            rc, lines = judge("a\n\nKind: work\n")
            out.append(("no clone can be named: refused, said so", rc == 1 and "can be named" in "".join(lines[:1]), lines))
        finally:
            roots.login_home = saved_home
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return out


def split_cases() -> list[tuple[str, bool]]:
    """CI's leg after move-plan step D: the engine keeps no operator/, so the fleet's arming.json is the operator
    repository's (the login's clone, or the checkout AGENT_FABRIC_OPERATOR_GIT names). Fixtures only: the login's
    home is a scratch directory, never the live clone."""
    import io
    from contextlib import redirect_stderr, redirect_stdout
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    import roots
    from instance_fixtures import login_home_at, nested_fabric, split_fabric
    out = []
    tmp = scratch("branch-size-split-")
    engine, home, clone = split_fabric(tmp, {"policies/arming.json": json.dumps({"commits": {"advice_over": 1, "refuse_over": 2}})})
    base = git(engine, "rev-parse", "HEAD")
    git(engine, "switch", "-q", "-c", "pr")
    for i in range(3):
        commit(engine, f"p{i}", "Kind: work")
    event = os.path.join(tmp, "event.json")
    with open(event, "w") as f:
        json.dump({"pull_request": {"base": {"sha": base}, "head": {"sha": git(engine, "rev-parse", "HEAD")}}}, f)
    env = {"GITHUB_EVENT_PATH": event}
    here = os.getcwd()
    os.chdir(engine)
    try:
        def run(environ: dict, at: str) -> tuple[int, str, str]:
            o, e = io.StringIO(), io.StringIO()
            with login_home_at(roots, at), redirect_stdout(o), redirect_stderr(e):
                rc = branch_size.ci(environ)
            return rc, o.getvalue(), e.getvalue()
        rc, o, _ = run(env, home)
        out.append(("split: ci() judges by the operator clone's arming.json (refuse_over 2), not the built-in 32",
                    rc == 1 and "refuse_over 2" in o))
        rc, o, _ = run({**env, "AGENT_FABRIC_OPERATOR_GIT": clone}, os.path.join(tmp, "nowhere"))
        out.append(("split: ...and by the checkout AGENT_FABRIC_OPERATOR_GIT names", rc == 1 and "refuse_over 2" in o))
        rc, o, e = run(env, os.path.join(tmp, "nowhere"))
        # The operator's 2 is unknown, and the built-in 32 would pass these 3 commits: exit 4, never 0 (#870 F1).
        out.append(("split: an operator it cannot read is a refusal of its own (exit 4) naming it, never the built-in 32",
                    rc == 4 and "nowhere" in e and "refuse_over 32" not in o))
        # An exported AGENT_FABRIC_OPERATOR names a working tree, which says nothing of what git stores: read as
        # lint._operator_base reads it, with the operator git variables only (j1447, review of #870).
        rc, o, e = run({**env, "AGENT_FABRIC_OPERATOR": os.path.join(tmp, "elsewhere")}, home)
        out.append(("split: an exported operator outside the engine is not asked: the clone's 2 judges, never exit 4",
                    rc == 1 and "refuse_over 2" in o, (rc, o, e)))
        rc, o, e = run({**env, "AGENT_FABRIC_OPERATOR": os.path.join(engine, "operator")}, home)
        out.append(("split: an exported operator inside the engine is not asked: the clone's 2 judges, never the "
                    "built-in 32", rc == 1 and "refuse_over 2" in o and "refuse_over 32" not in o, (rc, o, e)))
    finally:
        os.chdir(here)
    nested = nested_fabric(os.path.join(tmp, "n"),
                           {"policies/arming.json": json.dumps({"commits": {"advice_over": 1, "refuse_over": 2}})})
    nbase = git(nested, "rev-parse", "HEAD")
    git(nested, "switch", "-q", "-c", "pr")
    for i in range(3):
        commit(nested, f"p{i}", "Kind: work")
    with open(event, "w") as f:
        json.dump({"pull_request": {"base": {"sha": nbase}, "head": {"sha": git(nested, "rev-parse", "HEAD")}}}, f)
    os.chdir(nested)
    try:
        rc, o, e = run({**env, "AGENT_FABRIC_OPERATOR": os.path.join(tmp, "elsewhere")}, os.path.join(tmp, "nowhere"))
        out.append(("nested: an exported operator outside the engine is not asked: the base's operator/ 2 judges, "
                    "never exit 4", rc == 1 and "refuse_over 2" in o, (rc, o, e)))
    finally:
        os.chdir(here)
    return out


def main() -> int:
    results = cases() + operator_cases() + split_cases()
    fails = sum(not ok for _, ok, *_ in results)
    for label, ok, *why in results:
        print(f"  {'ok  ' if ok else 'FAIL'} {label}" + (f": {why[0]}" if why and not ok else ""))
    print(f"{len(results) - fails}/{len(results)} passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
