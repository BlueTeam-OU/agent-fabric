"""tools/fabric/jobsparts/settle.py — the evidence `switch` asks of the job being left (ADR-037 rule 10, step 1).
A part of tools/fabric/jobs.py, whose docstring is the contract.

settle() returns what it checked and every thing that failed, so the refusal names all of them at once. A check that
cannot be told (gh, git or the journal did not answer) is a failure too, said as such: unknown is never settled."""
from __future__ import annotations

import glob
import json
import os
import re
import time
from fabric_jobs import blockers as bl
from fabric_jobs import vcs
from fabric_jobs.base import FABRIC_ROOT, _load, identity
from fabric_jobs.records import push_fenced, working_copy_of

from fabric_jobs import artifacts
from fabric_jobs.artifacts import BRANCH_PREFIX, MESSAGE_ID, PR_BARE, PR_FULL, PR_URL, REPLY, SHA  # noqa: F401 — the readers' patterns, named here as they always were
# What a blocked job's free text must say to count as an owner's decision (rule 10: the one blocker no tool can check).
OWNER_DECISION = re.compile(r"\s*(?:owner(?:'s)?\s+decision|owner:|the owner(?:'s)?\s+decision)", re.IGNORECASE)
EVIDENCE_FORMS = "a pull request (owner/repo#N, #N or its URL), a commit sha, a branch on origin or reply:<MESSAGE-ID> (the reply's id or the id it answers)"
# A branch artifact is a ref name (or origin/<ref>) holding a slash. The pattern keeps a leading dash out of git's argv; whether a
# candidate is a branch at all is asked of git, so a path or a repo name that matches is no evidence and no failure.
BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_.-]+)+", re.ASCII)


def artifacts_of(job: dict, repo: str | None) -> dict[str, list]:
    """What the job's artifacts name: {"prs": [(repo, n)], "shas": [...], "replies": [...]}. A bare #N is in `repo`, the job's own
    repository; "<project> #N" is in the project's, through the registry (artifacts.py is the one reader, for sweep as well)."""
    repos, _ = artifacts.registry_repos()
    return artifacts.read(job, repos, artifacts.project_pattern(list(repos)), repo)[0]


def branches_of(job: dict) -> list[str]:
    """The ref names the job's artifacts hold (origin/<ref> without the prefix): candidates until git knows them."""
    names = []
    for art in job.get("artifacts") or []:
        bare = PR_URL.sub(" ", PR_FULL.sub(" ", BRANCH_PREFIX.sub(" ", MESSAGE_ID.sub(" ", str(art)))))
        for word in bare.split():
            m = BRANCH.fullmatch(word.strip(".,;:()[]'\""))
            if m:
                names.append(m.group(0)[len("origin/"):] if m.group(0).startswith("origin/") else m.group(0))
    return list(dict.fromkeys(names))


def checkout_of(job: dict) -> str | None:
    """The directory git is asked in for a job's artifacts: its working copy, which is its worktree once switch made one (j474) and
    goes with that worktree when the leave sweep removes it after delivery; then this login's checkout of the job's project, so a
    delivered job's branch or commit is still found on origin and the sweep can close it."""
    wc = job.get("working_copy")
    if wc and os.path.isdir(wc):
        return wc
    return (working_copy_of(job["project"]) if job.get("project") else None) or wc


def _branch_tips(job: dict, problems: list[str]) -> tuple[str | None, list[tuple[str, str]]]:
    """(the default branch, [(branch, tip)]) for the branch artifacts that are branches on origin now (asked of the remote, so a
    branch deleted there is none although its tracking ref lingers); (None, []) when there are none or git could not tell
    (said in `problems`). The default branch itself and origin/HEAD are no contributor branch: a job's note that it was "merged into origin/main" is no evidence of its work."""
    wc = checkout_of(job)
    names = branches_of(job)
    if not names or not wc:
        return None, []
    try:
        vcs.fetch(wc)
        default = vcs.default_branch(wc)
        tips = []
        for name in names:
            if name in (default, "HEAD"):       # HEAD also fails remote_tip below; named so the intent does not hang on that
                continue        # by name, not by tip: a branch fast-forwarded into the default branch shares its tip and is still a branch
            r = vcs.run(wc, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{name}^{{commit}}", check=False)
            if r.returncode not in (0, 1):
                problems.append(f"could not tell whether {name} is a branch on origin (git rev-parse: exit {r.returncode})")
            elif r.returncode == 0 and vcs.remote_tip(wc, name) == r.stdout.strip():
                tips.append((name, r.stdout.strip()))
        return default, tips
    except vcs.VcsError as e:
        problems.append(f"could not tell whether a branch artifact is on origin ({e})")
        return None, []


def _journal():
    episodic = _load("fabric_episodic", os.path.join(FABRIC_ROOT, "tools", "fabric", "episodic.py"))
    path = episodic.db_path()
    if not os.path.exists(path):
        return None
    return episodic.open_readonly(path)


# An answer is a message this login sent and the carrier accepted (a failed or still pending one never reached the peer) that names
# what it answers: an empty IN-REPLY-TO names nothing, and SQLite does not count '' as NULL.
_ANSWERS = "direction='outbound' AND state='accepted' AND trim(coalesce(in_reply_to, '')) <> ''"


def replied(message_id: str) -> bool | str:
    """True when this login's journal holds a message of its own, accepted by the carrier, of any type but with a non-empty IN-REPLY-TO (a DECISION answers a REQUEST as a REPLY does), that answers `message_id` or is `message_id` (gzcoord-send prints only the
    reply's own id, so a holder cannot be asked for the answered one); False when not; a string saying why it could not be told.
    Both are UUIDv7s and only this login's accepted outbound rows with an IN-REPLY-TO are read, so neither reading can name another message."""
    try:
        conn = _journal()
        if conn is None:
            return False
        try:
            return conn.execute(f"SELECT 1 FROM episodes WHERE {_ANSWERS} "
                                "AND (lower(in_reply_to)=? OR lower(message_id)=?) LIMIT 1", (message_id, message_id)).fetchone() is not None
        finally:
            conn.close()
    except Exception as e:  # noqa: BLE001 — an unreadable journal is "could not tell", never a traceback
        return f"journal: {e}"[:160]


def owed_replies(since: float | None) -> list[dict] | str:
    """The REQUESTs and QUESTIONs addressed to this login with REPLY-EXPECTED: yes, received at or after `since` (epoch seconds;
    None: all), that have no answer from it (any accepted outbound message whose IN-REPLY-TO names them, whatever its type), oldest first: [{"id", "type", "from", "subject"}]; a string saying why the
    journal could not be read. Scoped to the job (the owner's reading, 2026-10-14): an old message of another subject does not
    hold every switch hostage."""
    me = f"{identity.current_host()}/{identity.current_agent()}"
    try:
        conn = _journal()
        if conn is None:
            return []
        try:
            answered = {str(r[0]).lower() for r in conn.execute(
                f"SELECT in_reply_to FROM episodes WHERE {_ANSWERS}")}
            rows = conn.execute("SELECT message_id, type, sender, metadata_json, recorded_at FROM episodes WHERE direction='inbound' "
                                "AND type IN ('REQUEST', 'QUESTION') AND message_id IS NOT NULL ORDER BY recorded_at, rowid").fetchall()
        finally:
            conn.close()
    except Exception as e:  # noqa: BLE001
        return f"journal: {e}"[:160]
    owed = []
    for mid, kind, sender, meta_json, received in rows:
        # Whether it was answered and whether it falls in the window are read from the row itself, so a row whose metadata cannot be
        # read still clears by a reply and by age; only what stays undetermined after them is owed.
        if str(mid).lower() in answered:
            continue
        at = None
        try:
            import calendar     # lazy: calendar costs ~25 ms of start-up and few verbs parse a stamp
            at = calendar.timegm(time.strptime(str(received), "%Y-%m-%dT%H:%M:%SZ"))
        except (ValueError, OverflowError):
            pass
        if since is not None and at is not None and at < since:
            continue
        try:
            meta = json.loads(meta_json)
        except ValueError:
            meta = None
        readable = isinstance(meta, dict)
        if readable and (str(meta.get("REPLY-EXPECTED", "")).strip().lower() != "yes" or me not in re.split(r"[\s,]+", str(meta.get("TO", "")))):
            continue
        # A row that is neither readable nor dated cannot be told from one that asks for a reply: owed, never let through.
        if not readable or (since is not None and at is None):
            # A readable record still names its subject: the owed reply is found by what it is about.
            subject = "(its record could not be read)" if not readable else f"{str(meta.get('SUBJECT', ''))[:70]} (its receipt time could not be read)"
            owed.append({"id": mid, "type": kind, "from": sender, "subject": subject})
            continue
        owed.append({"id": mid, "type": kind, "from": sender, "subject": str(meta.get("SUBJECT", ""))[:70]})
    return owed


def started_at(job: dict) -> float | None:
    """When the job last became active, as epoch seconds; its creation when it never did."""
    stamps = [e.get("at") for e in job.get("log") or [] if e.get("state") == "active"] or [job.get("created")]
    import calendar
    try:
        return calendar.timegm(time.strptime(str(stamps[-1]), "%Y-%m-%dT%H:%M:%SZ"))
    except (ValueError, TypeError):
        return None


def main_worktree(working_copy: str) -> str | None:
    """The checkout that holds the repository's .git, when `working_copy` is a linked worktree of one: Claude Code keys
    a session launched in a worktree by the directory it was launched in, which is often the main checkout. None when
    the directory is no repository or the repository is bare. Raises VcsError when git does not answer for a repository:
    the caller says so rather than let the missing candidate read as an unwritten memory."""
    # Whether a repository is there is read from the filesystem: git exits 128 alike for "no repository" and for a broken
    # one, and its message is localised.
    if not os.path.isdir(working_copy):
        return None         # a worktree swept after its job landed is gone, not a git failure
    probe = os.path.abspath(working_copy)
    while not os.path.lexists(os.path.join(probe, ".git")):
        if os.path.dirname(probe) == probe:
            return None
        probe = os.path.dirname(probe)
    common = vcs.text(working_copy, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return os.path.dirname(common) if os.path.basename(common) == ".git" else None


def memory_candidates(candidates: list[str], notes: list[str] | None = None) -> list[str]:
    """Each working copy, the main checkout of its repository, and the ancestors of both below the login's home,
    deduplicated, nearest first. The workspace CLAUDE.md invites launching in ~/projects, above the checkout; the home's
    own key is a different session's, and a directory outside the home has no ancestors to claim (the filesystem root's
    key would belong to everyone). A sibling checkout is never a candidate. A git failure is appended to `notes`."""
    home = os.path.realpath(os.path.expanduser("~"))
    found: dict[str, None] = {}
    for c in candidates:
        if not c:
            continue
        try:
            main = main_worktree(c)
        except vcs.VcsError as e:
            main = None
            if notes is not None:
                notes.append(f"git could not name the main checkout of {c} ({e})")
        for d in (os.path.abspath(c), main):
            if d is None:
                continue
            if os.path.realpath(d) != home:        # the home's own key is another session's, even when the home is itself a repository
                found[d] = None
            if not os.path.realpath(d).startswith(home + os.sep):
                continue
            while True:
                d = os.path.dirname(d)
                if not os.path.realpath(d).startswith(home + os.sep):
                    break
                found[d] = None
    return list(found)


def memory_dirs(job: dict, candidates: list[str], notes: list[str] | None = None) -> tuple[list[str], list[str]]:
    """(the memory directories that exist, every place looked for). A reflection job's lesson belongs where it applies,
    which is any project's memory of this login, not the checkout the job happened to run in."""
    layout = _load("fabric_layout", os.path.join(FABRIC_ROOT, "tools", "fabric", "layout.py"))
    tried = list(dict.fromkeys(layout.default_memory_dir(c) for c in memory_candidates(candidates, notes)))
    dirs = [d for d in tried if os.path.isdir(d)]
    if job.get("topic") == "reflection":
        every = os.path.expanduser("~/.claude/projects/*/memory")
        tried.append(every)
        dirs += [d for d in sorted(glob.glob(every)) if os.path.isdir(d) and d not in dirs]
    return dirs, tried


# The one refusal a recorded "nothing to write" lifts: a memory directory that was read and did not change. Every other problem
# (no directory, unreadable, undatable) is unknown, and a stated reason never turns unknown into a pass.
UNCHANGED = "your memory directory has not changed during"


def stranded_memory(job: dict, candidates: list[str]) -> str | None:
    """The refusal when a file written since the job started sits under a linked worktree's own slug, where the drain does not read (a reflection
    job's check globs every slug, and is refused here all the same): the harness names the main checkout's memory directory to a session in a worktree, yet
    sessions have built the path from their cwd slug instead (j136, j138). None when nothing is stranded, or when the job
    has no readable start time (memory_changed says so). Not UNCHANGED, so `--no-memory` never lifts it: the lesson exists,
    it is only in the wrong place."""
    since = started_at(job)
    if since is None:
        return None
    layout = _load("fabric_layout", os.path.join(FABRIC_ROOT, "tools", "fabric", "layout.py"))
    for wc in dict.fromkeys(os.path.abspath(c) for c in candidates if c):
        main = layout.main_checkout(wc)
        if main == wc:
            continue
        stray = os.path.expanduser(f"~/.claude/projects/{layout.memory_slug(wc)}/memory")
        try:
            entries = os.listdir(stray)
        except FileNotFoundError:
            continue        # the harness makes no memory directory under a worktree's slug: nothing is stranded there
        except OSError as e:
            return f"the memory directory {stray} could not be read ({e.strerror or e})"
        names = []
        for n in sorted(entries):
            try:
                fresh = os.stat(os.path.join(stray, n)).st_mtime >= since
            except FileNotFoundError:
                continue        # gone since the listing, or a dangling link: it holds no lesson, and it must not hide its neighbours
            except OSError as e:
                return f"{os.path.join(stray, n)} could not be read ({e.strerror or e})"
            if fresh:
                names.append(n)
        if names:
            return (f"memory written since {job['id']} started is under the worktree's own slug, which the drain does not read: "
                    f"{', '.join(names)} in {stray}; move them to {layout.default_memory_dir(wc)} "
                    "(with their MEMORY.md lines); --no-memory does not lift this")
    return None


def memory_changed(job: dict, candidates: list[str]) -> str | None:
    """None when a memory file changed since the job started; otherwise the problem."""
    stranded = stranded_memory(job, candidates)
    if stranded:
        return stranded
    notes: list[str] = []
    dirs, tried = memory_dirs(job, candidates, notes)
    if not dirs:
        return ("no memory directory was found for this job's working copy (looked in " + ", ".join(tried)
                + ")" + "".join(f"; {n}" for n in notes) + "; write what the job taught you as a memory")
    since = started_at(job)
    if since is None:
        return f"{job['id']} has no readable start time, so memory changes cannot be dated"
    newest = 0.0
    for d in dirs:
        try:
            names = os.listdir(d)
        except OSError as e:
            return f"the memory directory {d} could not be read ({e.strerror or e})"
        for name in names:
            try:
                newest = max(newest, os.stat(os.path.join(d, name)).st_mtime)
            except FileNotFoundError:
                continue        # gone since the listing, or a dangling link: not a change
            except OSError as e:
                return f"{os.path.join(d, name)} could not be read ({e.strerror or e})"
    if newest <= since and notes:
        return f"could not tell whether {job['id']} wrote a memory: " + "; ".join(notes)
    if newest <= since:
        return (f"{UNCHANGED} {job['id']}: write what it taught you (one fact per file, with a roles_class) before leaving "
                "it, or, when the reflection found nothing to write, say so: fabric-jobs switch --no-memory \"<why>\"")
    return None


def _pr_state(repo: str, number: str) -> str:
    return str(vcs.gh.pr_view(int(number), ["state"], repo=repo).get("state") or "")


def _pr_head(repo: str, number: str) -> str:
    """The commit a pull request ended at (its head when it merged); "" when gh does not say."""
    return str(vcs.gh.pr_view(int(number), ["headRefOid"], repo=repo).get("headRefOid") or "")


# `done` retries a branch refused for this reason with the other names it was given (verbs.move), so the text is one constant.
NO_PR_AT_TIP = "no merged pull request the job names ended at its tip"


def _landed(job: dict, found: dict, problems: list[str], pr_state=_pr_state, pr_head=_pr_head) -> list[str]:
    """The artifacts that show the work on the default branch, for `done`: merged PRs, commits on origin's default branch, replies.
    `pr_state(repo, number)` asks gh for a pull request's state and `pr_head` for the commit it ended at; `sweep` hands in ones that
    remember, so a PR named by many jobs is asked once."""
    landed, opened, merged = [], [], []
    wc = checkout_of(job)
    for repo, number in found["prs"]:
        try:
            state = pr_state(repo, number)
        except (vcs.gh.GhError, ValueError) as e:
            problems.append(f"could not tell whether {repo}#{number} is merged ({getattr(e, 'reason', e)})")
            continue
        (landed if state == "MERGED" else opened if state == "OPEN" else []).append(f"{repo}#{number} {state.lower()}")
        if state == "MERGED":
            merged.append((repo, number))
    if found["shas"] and wc:
        try:
            default = vcs.default_branch(wc)
            vcs.fetch(wc)
            for sha in found["shas"]:
                if vcs.question(wc, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}") and vcs.question(wc, "merge-base", "--is-ancestor", sha, f"origin/{default}"):
                    landed.append(f"{sha[:12]} on origin/{default}")
        except vcs.VcsError as e:
            problems.append(f"could not tell whether a commit is on the default branch ({e})")
    default, tips = _branch_tips(job, problems)
    unfolded = []
    for name, tip in tips:
        try:
            if vcs.question(wc, "merge-base", "--is-ancestor", tip, f"refs/remotes/origin/{default}"):
                landed.append(f"branch {name} on origin/{default}")
            else:
                unfolded.append((name, tip))
        except vcs.VcsError as e:
            problems.append(f"could not tell whether branch {name} is on the default branch ({e})")
    # A squash- or rebase-merged pull request leaves its branch un-folded, so the branch is excused only by a merged pull request
    # the job names that ended at the branch's tip: any other landed evidence says nothing of the work on this branch.
    if unfolded:
        heads, asked_ok = set(), True
        for repo, number in merged:
            try:
                heads.add(pr_head(repo, number))
            except (vcs.gh.GhError, ValueError) as e:
                asked_ok = False
                problems.append(f"could not tell where {repo}#{number} ended ({getattr(e, 'reason', e)})")
        for name, tip in unfolded:
            if tip in heads:
                landed.append(f"branch {name} carried by a merged pull request")
            elif asked_ok:
                problems.append(f"branch {name} is not on origin/{default}, and {NO_PR_AT_TIP}: it is delivered, not done (or fold it first)")
    landed += _replies(found, problems)
    if opened:
        problems.append(f"{', '.join(opened)} is still open: the job is delivered, not done (fabric-jobs deliver)")
    return landed


def done_test(job: dict, problems: list[str], *, bare_repo: str | None, repos: dict[str, str], named, pr_state=_pr_state, pr_head=_pr_head) -> list[str]:
    """Rule 10's `done` test, the one implementation (ADR-037 rule 14, rows R8 and R9): what the job's artifacts show landed, a
    reflection job's closed cursor, and in `problems` everything that keeps it from being done: an artifact still open, one that
    could not be asked, one that names no repository. `bare_repo` is the repository a bare #N means (artifacts.py); sweep hands in
    PR-state lookups that remember, so a pull request many jobs name is asked once."""
    found, unresolved = artifacts.read(job, repos, named, bare_repo)
    landed = _landed(job, found, problems, pr_state=pr_state, pr_head=pr_head) + _reflected(job, problems)
    problems += [f"unresolved: {u}" for u in unresolved]
    return landed


def _reflected(job: dict, problems: list[str]) -> list[str]:
    """A reflection pass lands no PR, sha or branch: its artifact is the fabric-reflect cursor (ADR-058). Evidence when the
    cursor of this login was closed (`fabric-reflect done`) after the job started. Keyed on the topic, which fabric-reflect-jobs
    sets, never on the title prefix a person can reword by accident. No cursor, an older one and an unreadable one are
    problems: a cursor that cannot be read is not a pass."""
    if job.get("topic") != "reflection":
        return []
    fix = "run fabric-reflect done --through <row> first"
    try:
        reflect = _load("fabric_reflect", os.path.join(FABRIC_ROOT, "tools", "fabric", "reflect.py"))
        owner = reflect.episodic.own_agent_id()
        cur = reflect.read_cursor(owner)
    except Exception as e:  # noqa: BLE001 — CursorError, JournalError, a missing id: all "could not tell", never a traceback
        # Not `fix`: fabric-reflect done reads the same cursor and fails the same way; the error already names the working remedy.
        problems.append(f"the fabric-reflect cursor could not be read: {e}")
        return []
    if not cur:
        problems.append(f"no fabric-reflect pass has been closed: {fix}")
        return []
    since = started_at(job)
    import calendar
    try:
        done = calendar.timegm(time.strptime(str(cur.get("done_at")), "%Y-%m-%dT%H:%M:%SZ"))
    except (ValueError, OverflowError):
        problems.append(f"the fabric-reflect cursor has no readable done_at; {fix}")
        return []
    if since is None:
        problems.append(f"{job['id']} has no readable start time, so the fabric-reflect cursor cannot be dated")
        return []
    if done <= since:
        problems.append(f"the fabric-reflect cursor (row {cur['row']}, {cur['done_at']}) predates {job['id']}: {fix}")
        return []
    return [f"fabric-reflect cursor at row {cur['row']}, {cur['done_at']}"]


def _replies(found: dict, problems: list[str]) -> list[str]:
    out = []
    for mid in found["replies"]:
        said = replied(mid)
        if said is True:
            out.append(f"reply {mid[:8]} sent")
        elif said is False:
            problems.append(f"reply:{mid} names no answer this login sent (a message the carrier accepted, with IN-REPLY-TO: the id gzcoord-send printed for it, or the id of the message it answers; one that failed or is pending is sent again, not named); "
                            f"if it was recorded by mistake: fabric-jobs retract <id> reply:{mid}")
        else:
            problems.append(f"could not tell whether reply:{mid} was sent ({said})")
    return out


def _live_tracking_tips(wc: str) -> dict[str, str]:
    """The tracking refs of the branches origin has now, each at the tip origin gave (ls-remote, once for every sha). The tracking
    refs alone are not asked: the fetch does not prune, so the ref of a branch deleted on origin lingers here and would pass a commit
    that origin no longer has."""
    live = {}
    for line in vcs.text(wc, "ls-remote", "--heads", "origin", timeout=vcs.FETCH_TIMEOUT_S).splitlines():
        tip, _, ref = line.partition("\t")
        live[f"refs/remotes/origin/{ref[len('refs/heads/'):]}"] = tip
    return live


def _held_by_live_branch(wc: str, commit: str, live: dict[str, str]) -> bool:
    """Whether a live branch of origin holds `commit` (a full sha): a tracking ref that contains it and sits at the tip origin gave.
    A tip that moved in the seconds since the fetch reads as not held, which the refusal's push advice survives."""
    held = vcs.text(wc, "for-each-ref", "--contains", commit, "--format=%(objectname) %(refname)", "refs/remotes/origin")
    return any(live.get(ref) == tip for tip, _, ref in (ln.partition(" ") for ln in held.splitlines()))


def _shas_on_origin(job: dict, found: dict, problems: list[str], on_default: list[str]) -> list[str]:
    """A commit counts as delivered when a branch of origin holds it, a pushed for/ branch included: the work is then somewhere
    another agent can fetch it. A commit only in this clone is refused, because the delivery would not survive the checkout. One the
    default branch already holds is done, not delivered (ADR-037 rule 10), as a branch on it is: it goes to `on_default`, no evidence."""
    if not found["shas"]:
        return []
    wc = checkout_of(job)
    if not wc:
        problems.append("could not tell whether a commit is on origin: the job has no working copy")
        return []
    out = []
    try:
        vcs.fetch(wc)
        live = _live_tracking_tips(wc)
        default = vcs.default_branch(wc)
        for sha in found["shas"]:
            if not vcs.question(wc, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}"):
                problems.append(f"commit {sha[:12]} is no commit in {wc}: name one this clone has")
                continue
            commit = vcs.text(wc, "rev-parse", f"{sha}^{{commit}}")
            if vcs.question(wc, "merge-base", "--is-ancestor", commit, f"refs/remotes/origin/{default}"):
                on_default.append(f"commit {sha[:12]} is on origin/{default}")
            elif _held_by_live_branch(wc, commit, live):
                out.append(f"commit {sha[:12]} on origin")
            else:
                problems.append(f"commit {sha[:12]} is only in this clone, on no branch of origin: push the branch that holds it, so the delivery survives this checkout")
    except vcs.VcsError as e:
        problems.append(f"could not tell whether a commit is on origin ({e})")
    return out


def _delivered(job: dict, found: dict, problems: list[str]) -> list[str]:
    opened, merged = [], []
    for repo, number in found["prs"]:
        try:
            state = str(vcs.gh.pr_view(int(number), ["state"], repo=repo).get("state") or "")
        except (vcs.gh.GhError, ValueError) as e:
            problems.append(f"could not tell whether {repo}#{number} is open ({getattr(e, 'reason', e)})")
            continue
        (opened if state == "OPEN" else merged if state == "MERGED" else []).append(f"{repo}#{number}")
    replies = _replies(found, problems)
    sha_problems: list[str] = []
    on_default: list[str] = []
    shas = _shas_on_origin(job, found, sha_problems, on_default)
    default, tips = _branch_tips(job, problems)
    for name, tip in tips:
        try:
            folded = vcs.question(checkout_of(job), "merge-base", "--is-ancestor", tip, f"refs/remotes/origin/{default}")
        except vcs.VcsError as e:
            problems.append(f"could not tell whether branch {name} is on the default branch ({e})")
            continue
        if folded and not opened:
            problems.append(f"branch {name} is on origin/{default}: the job is done, not delivered (fabric-jobs done <id> {name})")
        else:
            replies.append(f"branch {name} on origin")
    for line in on_default:
        if not opened:
            problems.append(f"{line}: the job is done, not delivered (fabric-jobs done {job['id']} {line.split()[1]})")
    if merged and not opened:
        problems.append(f"{', '.join(merged)} is merged: the job is done, not delivered (fabric-jobs done <id> {merged[0]})")
    evidence = [f"{p} open" for p in opened] + replies + shas
    # A sha that is not on origin is no evidence, and sits beside an open PR or a pushed branch without refusing it (as before):
    # it refuses the delivery only when it was the sole evidence, and then says why beside any other problem. An unknown (no
    # working copy, a failed fetch) is dropped the same way beside other evidence: that evidence is what the delivery rests on.
    if not evidence:
        problems += sha_problems
    return evidence


def _merged_by_subject(where: str, branch: str, default: str) -> bool:
    """Whether origin's default branch holds a merge commit of a pull request from `branch`. The only trace a branch leaves once the
    hygiene run deleted it locally and origin deleted it on merge: its head is the merge's second parent, on the default branch by
    construction. A squash or a fast-forward leaves none, and then the head is unknown, which the caller refuses."""
    out = vcs.text(where, "log", "--merges", "-F", f"--grep=/{branch}", "--format=%s", f"refs/remotes/origin/{default}")
    return any(re.fullmatch(rf"Merge pull request #[0-9]+ from [^/\s]+/{re.escape(branch)}", line) for line in out.splitlines())


def _peeled(where: str, ref: str) -> str | None:
    """The commit `ref` names, None when there is no such ref; any other git failure raises, so it is never read as absence."""
    if not vcs.question(where, "show-ref", "--verify", "--quiet", ref):
        return None
    return vcs.text(where, "rev-parse", f"{ref}^{{commit}}")


def _pushed(job: dict, problems: list[str], unpushed: dict | None = None) -> list[str]:
    """The evidence that the job's branch is pushed, else `problems`. When the one problem is commits origin lacks, and `unpushed`
    is a dict, it is filled with {"branch", "head"}: the local head that is not on origin (pause records it, j744)."""
    branch = job.get("branch")
    # A worktree swept after its branch landed is gone, not an error: the repository is asked from the recorded worktree while it
    # exists, else from checkout_of (the working copy, or the project's checkout when that went with the worktree), never from a directory
    # that is not there.
    where = next((d for d in (job.get("worktree"), checkout_of(job)) if d and os.path.isdir(d)), None)
    if not branch or not (job.get("worktree") or job.get("working_copy")):
        problems.append("a paused job names the branch holding its work: pause it from that branch's checkout "
                        f"(fabric-jobs pause {job['id']} \"<why>\")")
        return []
    if where is None:
        problems.append(f"could not tell whether branch {branch} is pushed: neither its checkout nor the job's working copy exists")
        return []
    try:
        vcs.fetch(where)
        default = vcs.default_branch(where)
        base = f"refs/remotes/origin/{default}"
        # The head is what is left of the branch: the local one, else origin's tracking ref a plain fetch does not prune.
        head = next((h for h in map(lambda r: _peeled(where, r), (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}")) if h), None)
        if head is not None and vcs.question(where, "merge-base", "--is-ancestor", head, base):
            return [f"branch {branch} on origin/{default}"]
        if head is None and _merged_by_subject(where, branch, default):
            return [f"branch {branch} on origin/{default} (its pull request merged)"]
        tip = vcs.remote_tip(where, branch)
        if tip is None:
            problems.append(f"branch {branch} is not on origin: push it, so the paused work survives this checkout")
            if unpushed is not None and (head := _peeled(where, f"refs/heads/{branch}")):
                unpushed.update(branch=branch, head=head)
            return []
        local = _peeled(where, f"refs/heads/{branch}")
        # Without a local branch, origin holds all of it.
        if local and not vcs.question(where, "merge-base", "--is-ancestor", local, f"refs/remotes/origin/{branch}"):
            problems.append(f"branch {branch} has commits origin does not: push it")
            if unpushed is not None:
                unpushed.update(branch=branch, head=local)
            return []
    except vcs.VcsError as e:
        problems.append(f"could not tell whether branch {branch} is pushed ({e})")
        return []
    return [f"branch {branch} pushed"]


def _blocker(job: dict, problems: list[str]) -> list[str]:
    specs = bl.specs_of(job)
    on = str(job.get("blocked_on") or "")
    if specs:
        cache = bl.refresh(specs, check=True)
        if bl.cleared_flag(job, cache) is True:
            problems.append(f"every blocker of {job['id']} has cleared ({', '.join(specs)}): it is not blocked; start it, or deliver or finish it")
            return []
        return [f"blocked on {', '.join(specs)}"]
    if OWNER_DECISION.match(on):
        return [f"blocked on {on[:80]}"]
    problems.append(f"{job['id']} is blocked on free text: name what it waits on with --on pr:<owner/repo>#<n>, request:<message-id>, "
                    "job:<login>/j<n> or clock:<YYYY-MM-DDTHH:MM[:SS]Z> (or --on-request), or state the owner's decision as \"owner: <what is awaited>\"")
    return []


def own_repo(job: dict) -> str | None:
    """The repository the job's own checkout is of: what a bare #N in its artifacts means to a person standing there."""
    if not checkout_of(job):
        return None
    try:
        return vcs.gh.this_repo(checkout_of(job))
    except vcs.gh.GhError:
        return None


def done_evidence(job: dict, problems: list[str]) -> list[str]:
    """What `done` needs of `job` as it stands (rule 14, row R9; step 1 of rule 10 asks it again of the job it leaves): the artifacts
    landed (done_test), or, for work that leaves no repository artifact, the reason the job recorded. Problems say what is missing."""
    repos, _ = artifacts.registry_repos()
    evidence = done_test(job, problems, bare_repo=own_repo(job), repos=repos, named=artifacts.project_pattern(list(repos)))
    if not evidence and not problems:
        reason = str(job.get("no_artifact") or "").strip()
        if reason and job.get("artifacts"):
            # A named artifact that did not land (a closed unmerged pull request, a sha off the default branch) raises no
            # problem above; a reason must not paper over it.
            problems.append(f"{', '.join(job['artifacts'])} did not land on the default branch: a reason does not stand in for an artifact the job names "
                            f"(retract it with fabric-jobs retract {job['id']} <artifact> if it was a mistake)")
        elif reason:
            # Housekeeping leaves no PR, commit, branch or reply: the recorded reason is the evidence, and only for a job
            # that names no artifact at all.
            evidence = [f"no artifact: {job['no_artifact']}"]
        else:
            problems.append(f"done needs evidence it landed: deliver {EVIDENCE_FORMS} that is merged or on the default branch, "
                            f"name it on the verb: fabric-jobs done {job['id']} <artifact>, or record why there is none: fabric-jobs done {job['id']} --no-artifact \"<what was done>\"")
    return evidence


def delivered_evidence(job: dict, problems: list[str]) -> list[str]:
    """What `delivered` needs of `job` as it stands (rule 14, row R7): an artifact that is open. A pull request already merged is
    done, not delivered."""
    repos, _ = artifacts.registry_repos()
    # A delivery is judged by what is open: a number that names no repository is not one, and is no reason to refuse.
    found, _ = artifacts.read(job, repos, artifacts.project_pattern(list(repos)), own_repo(job))
    evidence = _delivered(job, found, problems)
    if not evidence and not problems:
        problems.append(f"delivered needs an artifact that is open: fabric-jobs deliver {job['id']} {EVIDENCE_FORMS}")
    return evidence


def settle(job: dict, places: list[str], session_start: float | None = None, no_memory: str = "") -> tuple[list[str], list[str]]:
    """(the evidence found, the problems) for leaving `job` in the state it is in. `places` are the working copies whose
    state and memory count: the job's own and the one this command runs in. `no_memory` is the reason a reflection found nothing
    to write (switch --no-memory): it replaces the evidence of a changed memory, only when the directory was read and had not changed."""
    problems: list[str] = []
    state = job["state"]
    # From the job's start, or this session's, whichever is earlier: a message that arrived while it worked is owed.
    starts = [t for t in (started_at(job), session_start) if t is not None]
    duty_since = min(starts) if starts else None
    if state == "done":
        evidence = done_evidence(job, problems)
    elif state == "delivered":
        evidence = delivered_evidence(job, problems)
    elif state == "blocked":
        evidence = _blocker(job, problems)
    elif state == "paused":
        found: dict = {}
        evidence = _pushed(job, problems, found)
        # A pause the push fence excused (j744) is left the same way: the record must still be true of the branch, and the fence still hold.
        if problems and found and job.get("unpushed") == found and push_fenced(identity.read_jobs()) is not None:
            problems.clear()
            evidence = [f"paused: branch {found['branch']} not pushed, the push fence refuses it here (head {found['head'][:12]} recorded)"]
    elif state == "dropped":
        evidence = [f"dropped: {job['reason']}"] if str(job.get("reason") or "").strip() else []
        if not evidence:
            problems.append("a dropped job needs a reason: fabric-jobs drop <id> \"<why>\"")
    else:
        evidence = []
        problems.append(f"{job['id']} is {state}: settle it first (done, delivered, blocked, paused or dropped)")
    for place in places:
        if not os.path.isdir(place):
            continue        # a worktree swept after its job landed has nothing uncommitted; a directory that exists and cannot be read is still unknown
        try:
            lines = vcs.dirty(place)
        except vcs.VcsError as e:
            problems.append(f"could not tell whether {place} has uncommitted changes ({e})")
            continue
        if lines:
            problems.append(f"{place} has uncommitted changes ({lines[0].strip()[:60]}{', …' if len(lines) > 1 else ''}): commit them")
    owed = owed_replies(duty_since)
    if isinstance(owed, str):
        problems.append(f"could not tell whether every reply you owe was sent ({owed})")
    else:
        for m in owed:
            problems.append(f"unanswered, REPLY-EXPECTED: yes, from {m['from']}: {m['subject']} ({m['id']}); answer it with gzcoord-send")
    why = memory_changed(job, places)
    nothing = bool(why and no_memory and why.startswith(UNCHANGED))
    if why and not nothing:
        problems.append(why)
    if not problems:
        evidence += ["working copy clean", "replies answered",
                     f"memory: nothing to write ({no_memory})" if nothing else "memory written"]
    return evidence, problems
