#!/usr/bin/env python3
"""tools/fabric/github/pr_gate.py — my open pull requests: how many commits,
and what stands between each and main (ADR-040 Wave 1;
`fabric-pr gate` runs it). --in-flight and --overlap were
pr-gate-inflight.sh, sourced by the bash; they are in_flight() here.

CONTRACT, frozen from the bash (ADR-040 §5 rule 3):
  argv      [<pr>…] [--all] [--json] [--in-flight] [--overlap <pr|branch>]
            [--path <prefix>]… [-h|--help]
  env       AGENT_FABRIC_PR_REVIEW_STATUS (the review reader, run as a
            program), AGENT_FABRIC_PR_SESSION (<host>/<login>),
            AGENT_FABRIC_ROOT, AGENT_FABRIC_PR_BASE (--in-flight's base)
  stdout    the rows (three to five lines each), or with --json the rows
            as data (a MERGED row is identity, "state", the split and the
            verdict only: none of the open row's checks, review,
            unresolved_threads, armed, queue_position, merge_state, draft
            or awaiting_supply); --in-flight a header and one line per branch, or an
            object with its rows
  stderr    every `pr-gate: ` note — a skipped number, a failed fetch,
            the 500-PR cap, a refusal
  exit      0 listed; 2 gh, git or the repository could not be read, a
            usage error (--in-flight/--overlap: also a failed fetch or an
            unreadable PR list, said first, or a clone whose origin is not
            the repository, refused before any row)

The review is asked of pr-review-status as a PROGRAM, by path, and read
from its --json (blind.rows, per engine, as fabric-pr arm reads it): the
path is the seam the oracle mocks.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import gh  # noqa: E402
import git  # noqa: E402
import roots  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "guards"))
import branch_size  # noqa: E402  the one definition of a branch's count and of the Owner-Word rule
from github import arm_policy, arm_rules, commit_class, common, evidence, landed, local, pr_review_status  # noqa: E402, F401  (commit_class: the unit suite reaches it here)
from github.review_status.base import listed, obj  # noqa: E402
# What was split out of this module stays importable from here: the unit
# suite, pr_compliance and the other callers reach it as pr_gate.<name>.
from github.pr_gate_base import (  # noqa: E402, F401
    INFLIGHT_PATHS_CAP, LIST_CAP, Usage, alt, jq_str, note, succeeds)
from github.pr_in_flight import in_flight  # noqa: E402
from github.pr_split import count_commits, merged_commits, split_range  # noqa: E402, F401

FABRIC = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))

HELP = """My open pull requests: how many commits, and what stands between each
and main.

THE QUESTION IT ANSWERS. "Show my open PRs, how many commits, is it
mergeable?" needed four tools and a head count by hand: fabric-pr sessions
for the list, git rev-list for the commits, gh pr checks for the
checks, fabric-pr review-status for the review, and the owner's arming rule
applied on top — commits.min or more WORK commits arm at the gate, a security
boundary too; under it the arming authority the policy names is
asked by REQUEST, the owner where it names none; a branch at or over
commits.advice_over should have landed before more was added (said, and
no block); a commit on the branch's first-parent line past
commits.refuse_over that raised its count needs its own Owner-Word
trailer (a fold or a sync at its merge), which blocks. One line
per PR now carries all of it, and a verdict.

WHAT A ROW SAYS
  #N  <owner> [(me)]  commits=T (W work, F fix, M merge[, R netted by a revert])  checks=<green|red:<names>|pending:<k>|none-yet|?>
      review=<[head reviewed: ]claude ✓ codex ✓|unavailable (<reason>)|absent (head <sha8>)|?>  threads=<u>  armed=<yes|no>
      queue=<pos>  verdict

  owner  the session that opened it — <host>/<login> from the branch
         prefix, never the PR author (every session pushes as one
         GitHub user); "(me)" marks this session's. With --all, the
         repository's open PRs by owner: whose gate each one is at.
  commits all commits over the base, then the split: WORK ones are neither merges nor review fixes
         nor netted — a revert and the commit it reverts, both in the
         range, count in no column (git's "This reverts commit <sha>"
         line is the fact; each commit nets once, so a revert-then-
         reapply leaves the original as work) —
         (a fix is a commit carrying an "Answers: <labels>" trailer —
         the primary signal — or, without one, whose subject opens
         with "review" or names a review AND says it answers one —
         "review F4: …", "…: address the blind review", "re-review
         nits: …"; a fix(scope): bug fix is WORK — the count rule
         excludes fixes; the subjects counted as fix are printed so
         the split can be checked; commit_class.py is the classifier)
  checks green when every reported check passed; red names the failed
         ones; pending counts the ones still running; none-yet when no
         check has reported (seconds after a push); ? when they could
         not all be read, which blocks
  review each review engine the repository's arming policy requires
         (`reviews`), marked ✓ when its review is on the CURRENT head:
         the check fabric-pr arm makes, from fabric-pr review-status
         --json. "head reviewed: " opens it only when every one is
         there. Engines only a security boundary adds (`boundary_reviews`)
         are marked "(boundary only)" and not required here: arm judges
         the boundary. An additional engine (`additional_reviews`) is
         marked ✓, "unavailable (<reason>)" when its marker for the
         head stands in, or absent with neither, which never blocks.
         When a boundary also requires it, no marker stands in: "✗
         (boundary only)" replaces absent, or follows "unavailable
         (<reason>)". An unreadable policy
         requires every engine; ? is a reader that could not answer
  verdict one of:
    MERGEABLE — arm (commits.min or more work commits, below commits.advice_over, gate met:
    post the basis, arm)
    MERGEABLE — ask <authority> by REQUEST (under commits.min work commits, gate met;
    the policy names commits.below_min_authority)
    MERGEABLE — ask the owner (under commits.min work commits, gate met; the policy
    names no authority)
    MERGEABLE — the branch holds N work commits (arming count W), at or over
    commits.advice_over: it lands before more is added; arm on the basis (advice, no
    block). N is the branch's own count, folds included, as the Owner-Word rule reads
    it; W is the arming count above
    MERGEABLE — commits unknown (the base is not fetched; count by hand)
    MERGEABLE — record (owner's ruling): on a direct repository, a PR whose every
    file is a record under arm.json's direct.record_paths, as fabric-pr arm
    reads it (agent-fabric ADR-019 rule 1, A 2026-11-05) — no review is asked
    and no missing review blocks it; arm on the owner's word (--json:
    "record": true)
    ARMED and clear / ARMED but held: <what> / QUEUED — nothing to do
    BLOCKED: <what> — a draft, red checks, pending checks, no check yet,
    checks unread,
    a required engine with no review of the head, unresolved threads, a conflict,
    awaiting supply, a commit over commits.refuse_over with no Owner-Word trailer
    (each sha named), the branch's size could not be read
  A pull request given by number that is MERGED is one row: its commit split
  over <merge>^1..<merge>^2 (as pr-compliance reads it), marked MERGED and
  "not at any gate"; with no merge commit to count from it says the commits
  cannot be counted, never a zero. One that is CLOSED unmerged is said and skipped.

Usage:
  fabric-pr gate              # every open PR of this session (branch prefix <host>/<login>/)
  fabric-pr gate 861 877      # these PRs, whoever opened them
  fabric-pr gate --all        # every open PR in the repository
  fabric-pr gate --json       # rows as data
  fabric-pr gate --repo <project> 861   # another repository's PRs (commits counted only in its clone;
                                        #   --in-flight/--overlap refuse outside one, exit 2)
  fabric-pr gate --in-flight [--path <prefix>]...   # every job in flight
  fabric-pr gate --overlap <PR number | branch>     # what shares its paths

IN FLIGHT. Before assigning a job, starting one, or relying on another
agent's branch, the question is what already exists; a job waiting for
a merge sits on a pushed branch with no PR, where the verdict rows above
never look (2026-09-26: an assignment withdrawn three minutes in, an
hour lost, the job on such a branch since 09-21; 62 of them against 3
open PRs that day). --in-flight lists every branch on origin not merged
into the base, PR or not: owner (the <host>/<login> prefix, else
"unattributed" -- never the GitHub author), PR number or "no PR",
commits ahead, last commit time, and the paths it changes against its
merge base with the base (what it changes, not what anyone declared).
--path keeps the rows changing something under a prefix; --overlap keeps
the rows sharing a changed path with the named PR or branch, and lists
the shared paths. It reserves nothing: a row says "this exists", and
"shares paths" is not "conflicts" -- fabric-pr trial-merge answers that.

Exit codes:
  0  listed
  2  gh, git or the repository could not be read (--in-flight/--overlap:
     also a failed fetch, said first -- the rows are what origin last showed)

Environment (the self-test):
  AGENT_FABRIC_PR_REVIEW_STATUS   a program run instead of the review reader (default: this checkout's fabric-pr review-status)
  AGENT_FABRIC_PR_SESSION         the <host>/<login> prefix (default: fabric-whoami)"""

PR_FIELDS = ["number", "title", "headRefName", "headRefOid", "baseRefName", "state", "isDraft", "body", "mergeCommit"]
GATE_QUERY = """query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    mergeStateStatus mergeable headRefOid
    reviewThreads(first: 100) { nodes { isResolved } pageInfo { hasNextPage endCursor } }
    mergeQueueEntry { position state }
    autoMergeRequest { enabledAt }
    statusCheckRollup { contexts(first: 100) { pageInfo { hasNextPage endCursor } nodes {
      ... on CheckRun { name status conclusion databaseId checkSuite { app { slug } workflowRun { event workflow { databaseId } } } }
      ... on StatusContext { context state } } } } } } }"""
# The rest of the checks past GATE_QUERY's first 100. Read whole or not at
# all: a red check on page two read as "green" would let a PR be armed.
# headRefOid is asked again because the rollup is the CURRENT head's: a
# push between the pages would splice two heads' checks into one answer.
CONTEXTS_QUERY = """query($owner: String!, $name: String!, $number: Int!, $after: String) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    headRefOid
    statusCheckRollup { contexts(first: 100, after: $after) { pageInfo { hasNextPage endCursor } nodes {
      ... on CheckRun { name status conclusion databaseId checkSuite { app { slug } workflowRun { event workflow { databaseId } } } }
      ... on StatusContext { context state } } } } } } }"""
CONTEXT_PAGES = 50
RED = re.compile(r"FAILURE|ERROR|TIMED_OUT|CANCELLED|ACTION_REQUIRED|STARTUP_FAILURE")
RUNNING_STATUS = re.compile(r"IN_PROGRESS|QUEUED|PENDING|WAITING|REQUESTED")
RUNNING_STATE = re.compile(r"PENDING|EXPECTED")
AWAITING = re.compile(r"^\s*-?\s*AWAITING-SUPPLY:\s*(?P<who>\S+)")


def session_prefix() -> str:
    session = os.environ.get("AGENT_FABRIC_PR_SESSION", "")
    if session:
        return session
    whoami = os.path.join(roots.engine_root(), "bin", "fabric-whoami")
    if os.access(whoami, os.X_OK):
        try:
            r = subprocess.run([whoami, "--json"], capture_output=True, text=True, timeout=30,
                               stdin=subprocess.DEVNULL)
            me = json.loads(r.stdout)
            session = f"{jq_str(me.get('host'))}/{jq_str(me.get('agent'))}"
        except (OSError, ValueError, AttributeError, subprocess.TimeoutExpired):
            session = ""
    if not session or session == "null/null":
        host = local.probe(["hostname", "-s"])[1].strip()
        user = local.probe(["id", "-un"])[1].strip()
        session = f"{host}/{user}"
    return session


# ── commits over the base: work / review-fix / merge ─────────────────


# ── checks, threads, arming, queue, merge state ─────────────────────

def check_contexts(owner: str, name: str, num: int, after: str | None, head: str) -> list[dict]:
    """The check contexts of the PR's `head` from `after` on, page by page.
    Raises gh.GhError (or a lookup error on a malformed answer) when any
    page cannot be read, and ValueError for a continuation with no cursor
    (GitHub reads a null `after` as the first page, so it would be counted
    twice), a head that moved, or more than CONTEXT_PAGES pages."""
    nodes: list[dict] = []
    for _ in range(CONTEXT_PAGES):
        if not after:
            raise ValueError("a next page of checks with no cursor")
        data = gh.graphql(CONTEXTS_QUERY, owner=owner, name=name, number=num, after=after)
        pr = data["repository"]["pullRequest"]
        if not head or pr["headRefOid"] != head:
            raise ValueError("the head moved while its checks were read")
        page = pr["statusCheckRollup"]["contexts"]
        more = listed(page["nodes"])
        if more is None:
            raise TypeError("a page of checks that is not a list of objects")
        nodes += more
        info = obj(page.get("pageInfo"))
        if info is None:
            raise TypeError("a page of checks whose pageInfo is not an object")
        if not info.get("hasNextPage"):
            return nodes
        after = info.get("endCursor")
    raise ValueError(f"more than {CONTEXT_PAGES * 100} checks")


def gate_state(repo: str, num: int, head: str) -> dict | None:
    """The gate's reading of the PR, its checks those of `head`, the head
    its row reports: a push since the PR list was read makes them "?"."""
    owner, name = repo.split("/", 1)
    try:
        repository = obj(gh.graphql(GATE_QUERY, owner=owner, name=name, number=num).get("repository"))
    except (gh.GhError, ValueError):
        return None
    pr = repository.get("pullRequest") if repository is not None else None
    # The queue position is read, not counted: one that cannot be read
    # leaves no verdict to give, so the PR is unreadable as a whole.
    queued = obj(pr.get("mergeQueueEntry")) if isinstance(pr, dict) else None
    if not isinstance(pr, dict) or queued is None:
        return None
    rollup = obj(pr.get("statusCheckRollup"))
    contexts = obj(rollup.get("contexts")) if rollup is not None else None
    nodes = listed(contexts.get("nodes")) if contexts is not None else None
    cinfo = obj(contexts.get("pageInfo")) if contexts is not None else None
    if cinfo is None:
        nodes = None
    if not head or pr.get("headRefOid") != head:
        nodes = None
    if nodes is not None and cinfo.get("hasNextPage"):
        try:
            nodes = nodes + check_contexts(owner, name, num, cinfo.get("endCursor"), head)
        except (gh.GhError, ValueError, TypeError, KeyError, AttributeError):
            nodes = None
    checks = "?" if nodes is None else checks_of(nodes)
    page = obj(pr.get("reviewThreads"))
    threads = listed(page.get("nodes")) if page is not None else None
    info = obj(page.get("pageInfo")) if page is not None else None
    if info is None:
        threads = None
    if threads is not None and info.get("hasNextPage"):
        # Past the first 100 the count was short and read as whole (review
        # of #71): the rest are read page by page, and a rest that cannot be
        # read makes the count unknown, which blocks like any count but 0.
        # A null cursor is not a continuation: review_threads would start
        # again at the first page and count it twice.
        try:
            if not info.get("endCursor"):
                raise ValueError("a next page of review threads with no cursor")
            threads = threads + pr_review_status.review_threads(owner, name, num, after=info.get("endCursor"))
        except (gh.GhError, ValueError, TypeError, KeyError, AttributeError):
            threads = None
    queue = alt(queued.get("position"))
    return {
        "unresolved": "?" if threads is None else
                      str(sum(1 for t in threads if not alt(t.get("isResolved")))),
        "armed": "yes" if pr.get("autoMergeRequest") is not None else "no",
        "queue": "" if queue is None else jq_str(queue),
        "mstate": jq_str(alt(pr.get("mergeStateStatus"), "?")),
        "mergeable": jq_str(alt(pr.get("mergeable"), "?")),
        "checks": checks,
    }


def plain_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def latest_runs(nodes: list[dict]) -> list[dict]:
    """The latest run of each check on the head. The rollup keeps every run:
    a workflow cancelled by a reopen or re-run beside the run that replaced
    it, the old one red (FleetDeck #31). A check is its app, its workflow,
    the event that ran it and its name, so a job of the same name in two
    workflows, or in one workflow's push and pull_request runs, stays two
    checks; the latest is the highest check-run id, which a queued re-run
    already has and a startedAt does not. A run missing any of them is kept
    as it is: collapsing on a guess could hide a red behind another check's
    green. Only an app other than Actions may have no workflow run."""
    def key(n: dict) -> tuple | None:
        suite = obj(n.get("checkSuite"))
        app = obj(suite.get("app")) if suite is not None else None
        run = obj(suite.get("workflowRun")) if suite is not None else None
        workflow = obj(run.get("workflow")) if run is not None else None
        rid, slug = n.get("databaseId"), app.get("slug") if app is not None else None
        wid = workflow.get("databaseId") if workflow is not None else None
        event = run.get("event") if run is not None else None
        if not isinstance(n.get("name"), str) or not isinstance(slug, str) or not plain_int(rid):
            return None
        if not (wid is None or plain_int(wid)) or not (event is None or isinstance(event, str)):
            return None
        if slug == "github-actions" and (wid is None or event is None):
            return None
        return (slug, wid, event, n["name"])
    latest: dict[tuple, int] = {}
    for n in nodes:
        k = key(n)
        if k is not None:
            latest[k] = max(latest.get(k, n["databaseId"]), n["databaseId"])
    return [n for n in nodes if (k := key(n)) is None or n["databaseId"] == latest[k]]


def checks_of(nodes: list[dict]) -> str:
    # The arming's own status is no check of the head: fabric-pr disarm leaves it pending (GitHub deletes no status),
    # which would hold a re-arming on "pending", and fabric-pr arm's success would read a head with no CI as green.
    nodes = [n for n in latest_runs(nodes) if n.get("context") != arm_policy.ARMED_STATUS]
    red = [jq_str(alt(n.get("name"), n.get("context"))) if alt(n.get("name"), n.get("context")) is not None else ""
           for n in nodes if RED.search(str(alt(n.get("conclusion"), n.get("state"), "")))]
    pending = sum(1 for n in nodes
                  if (RUNNING_STATUS.search(str(alt(n.get("status"), ""))) or RUNNING_STATE.search(str(alt(n.get("state"), ""))))
                  and alt(n.get("conclusion"), "") == "")
    if red:
        return "red:" + ",".join(red)
    if pending:
        return f"pending:{pending}"
    if not nodes:
        return "none-yet"
    return "green"


def review_reader() -> list[str]:
    """The review reader's argv head: AGENT_FABRIC_PR_REVIEW_STATUS, a
    program of its own, else this checkout's `fabric-pr review-status`."""
    if os.environ.get("AGENT_FABRIC_PR_REVIEW_STATUS"):
        return [os.environ["AGENT_FABRIC_PR_REVIEW_STATUS"]]
    return common.fabric_pr_verb(FABRIC, "review-status")


def review_of_head(reader: list[str], num: int, head: str, required: list[str], boundary_only: list[str] = (),
                   unread: str = "", additional: list[str] = ()) -> str:
    """Each required engine's review of `head`, and each additional engine's review or unavailable marker, read as
    fabric-pr arm reads them (pr-review-status --json's blind.rows and unavailable.rows, arm_policy.engines_on_head
    and engines_unavailable) and said as arm_policy.review_summary says it: "head reviewed: ..." only when every
    required engine is there. A reader that cannot run or answer is "?", like one that could not read the PR
    — the bash read a missing reader as "none"."""
    try:
        r = subprocess.run([*reader, str(num), "-q", "--json"], capture_output=True, text=True, timeout=300,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return "?"
    if r.returncode == 2:
        return "?"
    try:
        rs = json.loads(r.stdout)
    except ValueError:
        return "?"
    blind = rs.get("blind") if isinstance(rs, dict) else None
    rows = blind.get("rows") if isinstance(blind, dict) else None
    gone = rs.get("unavailable", {}) if isinstance(rs, dict) else None
    marked = gone.get("rows", []) if isinstance(gone, dict) else None
    if not isinstance(rows, list) or not isinstance(marked, list):
        return "?"
    return arm_policy.review_summary(arm_policy.engines_on_head(rows, head), required, head, boundary_only, unread,
                                     additional, arm_policy.engines_unavailable(marked, head))


def engines_required(policy: dict | str) -> tuple[list[str], list[str], str]:
    """(the engines every PR needs, the ones only a security-boundary change adds, why the policy is unread or "").
    The gate does not judge the boundary — fabric-pr arm does, from the project's arm.json — so the second are
    shown, not required. An unreadable policy requires every engine, and says why: it is never read as the
    default, which could ask fewer."""
    if isinstance(policy, str):
        return list(arm_policy.ENGINES), [], policy
    every = arm_policy.required_engines(policy, False)
    return every, [e for e in arm_policy.required_engines(policy, True) if e not in every], ""


def engines_additional(policy: dict | str) -> list[str]:
    """The engines a policy asks beyond the required ones (additional_reviews), judged as for a change that is no
    boundary, as engines_required judges it; an unreadable policy has none, since it requires every engine."""
    return [] if isinstance(policy, str) else arm_policy.additional_engines(policy, False)


def awaiting_supply(body: str) -> list[str]:
    """An AWAITING-SUPPLY line in the body with no range line for that
    login: supply asked for and not folded (the reading fabric-pr owed-supply
    and fabric-pr arm share; #886 review F3 — the skill said this was read here
    and it was not). The login is matched literally: jq put it into the
    pattern raw."""
    logins = []
    for line in (body or "").split("\n"):
        m = AWAITING.match(line)
        if m:
            logins.append(m.group("who").split("/")[-1])
    return [l for l in logins
            if not re.search(r"[0-9a-f]{7,40}\.\.[0-9a-f]{7,40}:\s*" + re.escape(l) + r"([^A-Za-z0-9_-]|$)", body)]


MERGE_FLAG = {"merge": "--merge", "squash": "--squash", "rebase": "--rebase"}


def verdict(num: int, base: str, draft: bool, commits: dict | None, st: dict, review: str,
            awaiting: list[str], policy: dict | str | None = None, record: bool = False,
            no_word: list | str | None = None, size: int | str | None = None) -> str:
    """`policy` is the repository's arming policy (arm_policy.load), None for the default, or the reason it could
    not be read: the numbers of the count rule are its, and an unreadable one is said, never the default. `record`
    is a record PR on a direct repository (record_of): fabric-pr arm asks it no review and arms it on the owner's
    word alone, so a missing review is no block of it. `no_word` is the branch's commits that need an Owner-Word:
    and lack it (branch_size.offenders), or the reason the branch could not be read; None when it was not asked (the
    commits are unknown, which the verdict says). `size` is the branch's own count (branch_size's, folds included:
    the one the Owner-Word rule reads), which the advice line compares with commits.advice_over; the arming band
    below it stays commit_class's count. A branch that could not be walked blocks above, so it never reaches the line."""
    # Only a direct policy has a record path; an unreadable one is no policy to lift a block on.
    record = record and isinstance(policy, dict) and policy["mode"] == "direct"
    blocks = []
    if draft:
        blocks.append("a draft — mark it ready first")
    if st["mergeable"] == "CONFLICTING":
        blocks.append(f"conflicts with {base}")
    checks = st["checks"]
    if checks.startswith("red:"):
        blocks.append(f"red checks: {checks[4:]}")
    if checks.startswith("pending:"):
        blocks.append(f"{checks[8:]} check(s) pending")
    if checks == "none-yet":
        blocks.append("no check has reported yet (seconds after a push, or nothing runs on this PR)")
    if checks == "?":
        blocks.append("the checks could not all be read")
    if not record and not arm_policy.is_head_reviewed(review):
        blocks.append(f"not every required engine has reviewed the head ({review})")
    if st["unresolved"] != "0":
        blocks.append(f"{st['unresolved']} unresolved thread(s)")
    if awaiting:
        blocks.append(f"awaiting supply from {', '.join(awaiting)} (AWAITING-SUPPLY in the body, no range line yet)")
    if isinstance(no_word, str):
        blocks.append(f"the branch's size could not be read ({no_word}), so the Owner-Word rule is not known to hold")
    elif no_word:
        refuse = policy["commits"]["refuse_over"] if isinstance(policy, dict) else branch_size.FLEET["refuse_over"]
        blocks.append(f"over commits.refuse_over {refuse}, no Owner-Word: <YYYY-MM-DD> \"<the owner's words>\" trailer on "
                      + ", ".join(r.sha[:12] for r in no_word) + " (ADR-019 §5 rule 4)")
    if st["queue"]:
        return f"QUEUED (position {st['queue']}) — nothing to do"
    if st["armed"] == "yes" and not blocks:
        return "ARMED and clear — merges on the queue's run"
    if st["armed"] == "yes":
        return "ARMED but held: " + "; ".join(blocks)
    if blocks:
        return "BLOCKED: " + "; ".join(blocks)
    if commits is None:
        return "MERGEABLE — commits unknown (fetch the base); apply the count rule by hand"
    if isinstance(policy, str):
        return f"MERGEABLE — the arming policy cannot be read ({policy}); apply the count rule by hand"
    policy = policy or arm_policy.default()
    if policy["mode"] == "owner-only":
        return f"NOT ARMED BY FABRIC-PR — this repository's arming policy is owner-only: only the owner merges"
    rule = policy["commits"]
    work = commits["work"]
    # arm's commits.below_min "refuse" stands for a record too: said below, as for any PR.
    if record and not (work < rule["min"] and rule["below_min"] == "refuse"):
        return (f"MERGEABLE — record (owner's ruling): no review-class review is asked; arm with the owner's word in the"
                f" basis ({work} work commits, any count) and gh pr merge {num} {MERGE_FLAG[policy['method']]}")
    flag = MERGE_FLAG[policy["method"]]
    # A direct repository has no auto-merge to arm: fabric-pr arm merges it at once, on the same gates.
    flag += "" if policy["mode"] == "direct" else " --auto"
    # As arm reads it: a minimum above the advice size is not "too big" below the minimum.
    advice_over = max(rule["advice_over"], rule["min"])
    if isinstance(size, int) and size >= advice_over:
        return (f"MERGEABLE — the branch holds {size} work commits (arming count {work}), at or over commits.advice_over "
                f"{advice_over}: this branch lands before more is added; arm on the basis")
    if work >= rule["min"]:
        return f"MERGEABLE — arm: post the basis ({work} work commits, each engine's review on head) and gh pr merge {num} {flag}"
    if rule["below_min"] == "refuse":
        return f"MERGEABLE — {work} work commits < {rule['min']}: this repository's policy refuses below the minimum, arm will not arm it"
    # ADR-019 rule 4: where the policy names an arming authority, it is asked, never the owner; the gate does not judge
    # the boundary (arm does), so only below_min_authority is read here.
    authority = rule.get("below_min_authority")
    if authority:
        return (f"MERGEABLE — ask {authority} by REQUEST ({work} work commits < {rule['min']}; fabric-pr arm {num} --dry-run"
                f" names its holders), then arm")
    return f"MERGEABLE — ask the owner ({work} work commits < {rule['min']}), then arm"


def branch_rows(base: str, head: str) -> list | str:
    """branch_size's walk of the branch, or why it could not be walked: the one read that both the Owner-Word block and
    the advice line's count are made from."""
    try:
        return branch_size.walk(f"origin/{base}", head)
    except RuntimeError as e:
        return str(e)[:200]


def unworded(rows: list | str, policy: dict | str) -> list | str:
    """The walk's commits over the repository's live refuse_over (not the cache: the gate reads GitHub) with no
    Owner-Word:, or why the branch could not be walked. An unreadable policy judges by the built-in fleet number;
    the verdict already says the policy is unread."""
    if isinstance(rows, str):
        return rows
    refuse = policy["commits"]["refuse_over"] if isinstance(policy, dict) else branch_size.FLEET["refuse_over"]
    return branch_size.offenders(rows, refuse)


def branch_count(rows: list | str) -> int | str:
    """The branch's count: the highest of its commits' (the head's, or a fold's that a later fix did not raise)."""
    return rows if isinstance(rows, str) else max((r.count for r in rows), default=0)


def record_rules(policy: dict | str) -> tuple | None:
    """(boundary, exempt, record rules) of this project's arm.json, read only where the policy is direct, the one
    mode with a record path; None anywhere else, or when the file cannot be read (said: every PR is then judged as
    any other, the side that asks a review)."""
    if not isinstance(policy, dict) or policy["mode"] != "direct":
        return None
    try:
        path = arm_rules.config_path()
        boundary, exempt, _, _ = arm_rules.load_config(path)
        rules = arm_rules.load_record_rules(path)
    except arm_rules.Unanswered as e:
        note(f"the record path is not read ({e}): a record PR is judged as any other")
        return None
    return (boundary, exempt, rules) if rules else None


def record_of(rules: tuple | None, repo: str, num: int, head: str) -> bool:
    """Whether #num is a record PR, as fabric-pr arm decides it (arm_rules.record_pr over GitHub's file list and the
    head's tree). A list or a tree that cannot be read is said and is no record."""
    if rules is None:
        return False
    try:
        listed = evidence.PrEvidence(repo, num).files()
        if isinstance(listed, evidence.Incomplete):
            raise arm_rules.Unanswered(f"#{num}'s file list is not whole")
        return arm_rules.record_pr(listed, rules[2], rules[0], rules[1],
                                   lambda paths: arm_rules.head_modes(repo, head, paths))[0]
    except (gh.GhError, arm_rules.Unanswered, AttributeError, TypeError) as e:
        note(f"#{num}: whether it is a record PR could not be read ({getattr(e, 'reason', e)}): judged as any other")
        return False


def owner_of(branch: str) -> str:
    """The session that opened it, from the branch's <host>/<login>/
    prefix — never the PR author, since every session pushes as one GitHub
    user. A branch of another shape has no session to name and is shown
    as its first segment."""
    p = branch.split("/")
    return "/".join(p[:2]) if len(p) >= 3 else p[0]


def merged_row(p: dict, repo: str, fetched: bool, session: str) -> dict:
    """A MERGED pull request named by number: its split and nothing else
    (no check, review or thread is read), so a landing is reported with
    the counts the arming rule used. A split the clone cannot give is
    unknown, never a zero."""
    num, branch = p.get("number"), jq_str(p.get("headRefName"))
    mc = p.get("mergeCommit")
    oid = mc.get("oid") if isinstance(mc, dict) else None
    commits = merged_commits(num, repo, oid) if fetched and isinstance(oid, str) else None
    known = commits is not None
    owner = owner_of(branch)
    return {
        "number": num, "title": p.get("title"), "branch": branch, "owner": owner, "mine": owner == session,
        "state": "MERGED", "head": jq_str(p.get("headRefOid"))[:8],
        "work_commits": commits["work"] if known else None,
        "fix_commits": commits["fix"] if known else None,
        "fix_subjects": commits["fix_subjects"] if known else [],
        "merge_commits": commits["merge"] if known else None,
        "netted_commits": commits["netted"] if known else None,
        "netted_subjects": commits["netted_subjects"] if known else [],
        "commits_known": known,
        "verdict": "MERGED — not at any gate" + ("" if known else "; its commits cannot be counted "
                                                 "(this clone has no two-parent merge commit for it: a squash or rebase merge, "
                                                 "a commit not fetched, or a failed fetch)"),
    }


def render_merged(row: dict) -> str:
    out = (f"#{row['number']}  {row['owner']}{' (me)' if row['mine'] else ''}  commits={commits_text(row)}  "
           f"state=MERGED\n      {jq_str(row['title'])[0:88]}")
    if row["fix_subjects"]:
        out += "\n      counted as fix: " + "; ".join(f'"{s[0:60]}"' for s in row["fix_subjects"])
    if row["netted_subjects"]:
        out += "\n      netted by a revert: " + "; ".join(f'"{s[0:60]}"' for s in row["netted_subjects"])
    return out + f"\n      {row['verdict']}"


def commits_text(row: dict) -> str:
    if not row["commits_known"]:
        return "cannot be counted" if row.get("state") == "MERGED" else "unknown (fetch)"
    total = row["work_commits"] + row["fix_commits"] + row["merge_commits"] + row["netted_commits"]
    netted = f", {row['netted_commits']} netted by a revert" if row["netted_commits"] > 0 else ""
    return f"{total} ({row['work_commits']} work, {row['fix_commits']} fix, {row['merge_commits']} merge{netted})"


def render(row: dict) -> str:
    if row.get("state") == "MERGED":
        return render_merged(row)
    commits = commits_text(row)
    queue = f"  queue={row['queue_position']}" if row["queue_position"] != "" else ""
    out = (f"#{row['number']}  {row['owner']}{' (me)' if row['mine'] else ''}  commits={commits}  "
           f"checks={row['checks']}  review={row['review']}  threads={row['unresolved_threads']}  "
           f"armed={row['armed']}{queue}\n      {jq_str(row['title'])[0:88]}")
    if row["fix_subjects"]:
        out += "\n      counted as fix: " + "; ".join(f'"{s[0:60]}"' for s in row["fix_subjects"])
    if row["netted_subjects"]:
        out += "\n      netted by a revert: " + "; ".join(f'"{s[0:60]}"' for s in row["netted_subjects"])
    return out + f"\n      {row['verdict']}"


# ── in flight ───────────────────────────────────────────────────────
# Every branch on origin is read from git, so a pushed branch with no PR
# is a row like any other; GitHub only adds which branches have one. The
# owner is the branch's <host>/<login> prefix, because every agent pushes
# as one GitHub user and the author says nothing about who did the work.
# Nothing here writes but the fetch, which pr-gate already does.


# ── the gate ────────────────────────────────────────────────────────

def run(argv: list[str]) -> int:
    as_json = show_all = inflight = False
    nums, overlap, prefixes = [], "", []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--json":
            as_json = True
        elif a == "--all":
            show_all = True
        elif a == "--in-flight":
            inflight = True
        elif a == "--overlap":
            if i + 1 >= len(argv) or not argv[i + 1]:
                raise Usage("--overlap takes a PR number or a branch")
            inflight, overlap = True, argv[i + 1]
            i += 1
        elif a == "--path":
            if i + 1 >= len(argv) or not argv[i + 1]:
                raise Usage("--path takes a path prefix")
            prefixes.append(argv[i + 1])
            i += 1
        elif a in ("-h", "--help"):
            print(HELP)
            return 0
        elif re.fullmatch(r"[0-9]+", a):
            nums.append(a)
        else:
            raise Usage(f"unknown option '{a}' (try --help)")
        i += 1
    for tool in ("gh", "git"):
        if not shutil.which(tool):
            raise Usage(f"{tool} is required")

    try:
        repo = gh.this_repo()
    except gh.GhError as e:
        raise Usage(f"cannot read the repository: {e.reason}") from None
    session = session_prefix()

    if inflight:
        if nums or show_all:
            raise Usage("--in-flight and --overlap take no PR numbers and no --all (they read every branch)")
        return in_flight(repo, as_json, overlap, prefixes)
    if prefixes:
        raise Usage("--path goes with --in-flight or --overlap")

    # The PRs to read.
    prs = []
    if nums:
        for n in nums:
            try:
                one = json.loads(gh.run(["pr", "view", n, "--repo", repo, "--json", ",".join(PR_FIELDS)],
                                        what=f"gh pr view {n}"))
                if not isinstance(one, dict):
                    raise ValueError
            except (gh.GhError, ValueError):
                note(f"#{n} is not a pull request of {repo} (or gh could not read it)")
                continue
            if one.get("state") not in ("OPEN", "MERGED"):
                note(f"#{n} is {jq_str(one.get('state'))} — not at any gate; skipped.")
                continue
            prs.append(one)
    else:
        try:
            prs = gh.pr_list(PR_FIELDS, repo=repo, limit=LIST_CAP)
            if not isinstance(prs, list):
                raise ValueError
        except (gh.GhError, ValueError):
            raise Usage("could not list pull requests") from None
        if len(prs) >= LIST_CAP:
            note(f"{LIST_CAP} open pull requests read — the list is capped there.")
        if not show_all:
            prs = [p for p in prs if str(p.get("headRefName") or "").startswith(f"{session}/")]
    if not prs:
        if as_json:
            print("[]")
        elif nums:
            print(f"pr-gate: none of the numbers given is a pull request of {repo}.")
        elif show_all:
            print(f"pr-gate: no open pull request on {repo}.")
        else:
            print(f"pr-gate: no open pull request from {session} on {repo} (branch prefix {session}/).")
        return 0

    # A failed fetch is said, not swallowed: the counts below are read from
    # the local clone, and a stale or missing origin makes them wrong in
    # both directions (review F2 on #886).
    # The counts are read from the clone's origin, so a clone of another repository than `repo` (GH_REPO, or
    # --repo) counts nothing, or in a fork's clone counts against the wrong base (review F3 on #300).
    try:
        ours = landed.origin_is(repo)
    except git.GitError:
        ours = False
    if not ours:
        note(f"this clone's origin is not {repo} on github.com — commits are counted from a clone of it, so none "
             "is counted here (commits unknown)")
    fetched = ours and succeeds("fetch", "-q", "origin")
    if ours and not fetched:
        note("git fetch origin failed — the base is stale, so no commit count is trusted (commits unknown)")
    reader = review_reader()
    try:
        policy: dict | str = arm_policy.load(repo)
    except (arm_policy.PolicyError, arm_policy.PolicyUnavailable) as e:
        policy = str(e)
    records = record_rules(policy)
    rows = []
    for p in prs:
        if p.get("state") == "MERGED":
            rows.append(merged_row(p, repo, fetched, session))
            continue
        num, head, base = p.get("number"), jq_str(p.get("headRefOid")), jq_str(p.get("baseRefName"))
        branch = jq_str(p.get("headRefName"))
        commits = count_commits(num, repo, base, head) if fetched else None
        rows_of_branch = branch_rows(base, head) if commits is not None else None
        no_word = unworded(rows_of_branch, policy) if commits is not None else None
        size = branch_count(rows_of_branch) if commits is not None else None
        st = gate_state(repo, num, head)
        if st is None:
            note(f"could not read pull request #{num} from GitHub (the graphql read failed); nothing is invented — "
                 "run again.")
            return 2
        review = review_of_head(reader, num, head, *engines_required(policy), additional=engines_additional(policy))
        record = record_of(records, repo, num, head)
        awaiting = awaiting_supply(p.get("body") or "")
        owner = owner_of(branch)
        known = commits is not None
        rows.append({
            "number": num, "title": p.get("title"), "branch": branch, "owner": owner, "mine": owner == session,
            "head": head[:8],
            "work_commits": commits["work"] if known else None,
            "fix_commits": commits["fix"] if known else None,
            "fix_subjects": commits["fix_subjects"] if known else [],
            "merge_commits": commits["merge"] if known else None,
            "netted_commits": commits["netted"] if known else None,
            "netted_subjects": commits["netted_subjects"] if known else [],
            "commits_known": known,
            # Whole shas, for fabric-pr arm, which refuses on them; a string is why the branch could not be walked.
            "no_owner_word": no_word if isinstance(no_word, str) or no_word is None else [r.sha for r in no_word],
            "branch_work_commits": size,
            "awaiting_supply": awaiting,
            "checks": st["checks"], "review": review, "record": record, "unresolved_threads": st["unresolved"], "armed": st["armed"],
            "queue_position": st["queue"], "merge_state": st["mstate"], "draft": alt(p.get("isDraft")) is True,
            "verdict": verdict(num, base, alt(p.get("isDraft")) is True, commits, st, review, awaiting, policy, record, no_word, size),
        })
    if as_json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        for row in rows:
            print(render(row))
    return 0


def main() -> int:
    common.apply_project_env("pr-gate")
    try:
        return run(sys.argv[1:])
    except Usage as e:
        note(str(e))
        return 2
    except git.GitError as e:
        note(f"{e} — git could not be read; nothing is invented.")
        return 2


if __name__ == "__main__":
    sys.exit(main())
