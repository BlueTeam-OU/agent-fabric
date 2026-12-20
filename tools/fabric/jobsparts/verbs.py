"""tools/fabric/jobsparts/verbs.py — one function per verb of fabric-jobs, and the `next` verdict.
A part of tools/fabric/jobs.py, whose docstring is the contract."""
from __future__ import annotations

import json
import os
import sys
import time
from fabric_jobs import vcs
from fabric_jobs.settle import settle
from fabric_jobs.leave_sweep import after_leaving
from fabric_jobs.leave_targets import clean_targets
from fabric_jobs import branching
from fabric_jobs.branching import choose
from fabric_jobs import blockers as bl
from fabric_jobs.base import MESSAGE_ID, Job, hold_view, NothingQueued, OPEN, POOL_ID, PRIORITIES, Refused, TERMINAL, identity, mutate, work
from fabric_jobs.ranking import effective_priority, named, queue_order, stored_priority, waiters
from fabric_jobs.records import active, current_project, fetch_message, find, listed_request, named_working_copy, new_job, registered, require_registered, request_id_of, request_job, SENDER_ADD_LABEL, session_id, session_worked, transition
from fabric_jobs.queue import stream_waits
from fabric_jobs.pool import Unanswered, ask_pool, claim_generation, claimed_job, pool_job, pool_line, pool_offer, printable
from fabric_jobs import needs
from fabric_jobs.handover_verbs import settle_all
from fabric_jobs.render import blockers_note, line, show, summary


def decide(doc: dict, nxt: dict, session: str | None) -> dict:
    """Whether `nxt` continues in this session or needs a fresh one: a
    session that has already worked a job always needs a fresh one, so each
    job reads the fabric anew (the owner, 2026-10-11, ADR-037 rule 3)."""
    worked = session_worked(doc, session)
    return {"job": nxt["id"], "fresh": bool(worked), "worked": worked, "reason": "worked" if worked else None}


def standing() -> str | None:
    """Where this session stands, as the job copy guard reads a directory: the real path of the cwd's git toplevel, the cwd itself
    in no checkout. None when that cannot be told (git missing or hung, the cwd gone): read before the job list is locked, since
    it runs git."""
    try:
        cwd = os.getcwd()
        return os.path.realpath(vcs.toplevel(cwd) or cwd)
    except (OSError, vcs.VcsError):
        return None


def outside_copy(job: dict, here: str | None) -> dict | None:
    """The verdict's second reason for a fresh session: this one has worked no job, yet stands (`here`, from `standing`) where
    the job copy guard refuses every commit of `job` (ADR-037 rule 3), so taking it in place would strand the session. None when
    it stands inside, or when the job records no copy at all (the guard asks there, decision 8).
    "Inside" is the guard's own, runtime/claude-code/hooks/job-copy-guard.py: equal to, or under, a real path of the job's
    working_copy or worktree. A place that cannot be read (`here` None) counts as outside: a false fresh costs one launch, a
    false in-place leaves a session that cannot commit."""
    copies = [os.path.realpath(os.path.expanduser(c)) for c in dict.fromkeys(job.get(k) for k in ("working_copy", "worktree")) if c]
    if not copies:
        return None
    if here is not None and any(here == c or here.startswith(c.rstrip("/") + "/") for c in copies):
        return None
    return {"fresh": True, "reason": "outside_copy" if here is not None else "place_unreadable", "here": here, "copies": copies}


held_refusal = needs.held_refusal


def add(args) -> int:
    """add: a queued job, or one made from a GZCoord request (--request)."""
    # The sender's add of a REQUEST carries the id the message's headers named, which is no one's to refuse: nothing a REQUEST carries is a
    # reason not to queue it (jobs.py), and the receiver's half queues the same message whatever the id.
    if not (args.owner and request_id_of(args.title or "")):
        require_registered(args.project)
    args.project = current_project(args.project)
    if args.request:
        if args.title:
            raise Refused("--request takes its title from the message; give one or the other")
        msg = fetch_message(args.request)
        job = mutate(lambda doc: request_job(doc, msg, topic=args.topic, project=args.project,
                                             working_copy=args.working_copy, auto=args.auto,
                                             priority=args.priority))
        if job:
            print(f"added {line(job)}")
        elif args.auto:
            return 0
    else:
        if not args.title:
            raise Refused("add needs a title, or --request <MESSAGE-ID>")
        source = {"kind": "owner", "from": args.owner} if args.owner else None

        def add_titled(doc: dict) -> tuple[Job, bool]:
            # A title that names a REQUEST already on the list adds nothing: the
            # sender's jobs-add reaches here at the same moment the addressee's
            # inbox queues the same message, and only this check, under the lock,
            # can see both.
            if (mid := request_id_of(args.title)) and (listed := listed_request(doc, mid)):
                return listed, False
            return new_job(doc, args.title, topic=args.topic, project=args.project,
                           working_copy=args.working_copy, source=source, priority=args.priority,
                           project_from=((SENDER_ADD_LABEL if args.owner and request_id_of(args.title) else "--project")
                                         if args.project else None),
                           who="jobs-add" if args.owner else "add"), True

        job, added = mutate(add_titled)
        print(f"{'added' if added else 'already listed'} {line(job)}")
        if not added:
            return 0
        if not job.get("working_copy"):
            print(f"  no working copy of {job.get('project') or 'its project'} found beside this one: "
                  f"fabric-fresh would start it in the wrong directory; name one with fabric-jobs project {job['id']} {job.get('project') or '<project>'} --working-copy DIR",
                  file=sys.stderr)
    return 0


def pool_list(args) -> int:
    """pool-list: the open jobs of a role's pool."""
    said = ask_pool("pool-list", *([args.role] if args.role else []))
    answer = said["answer"]
    if answer.get("status") != "ok":
        raise Refused(f"{said['holder']} refused: {printable(answer.get('reason') or answer.get('status'))}")
    if args.json:
        print(json.dumps(answer, ensure_ascii=False, indent=2))
    elif not answer.get("jobs"):
        print(f"the {printable(answer.get('role'))} pool is empty")
    else:
        print("\n".join(pool_line(j) for j in answer["jobs"]))
    return 0


def pool_claim(args) -> int:
    """pool-claim: claim a pool job onto this list."""
    if not POOL_ID.fullmatch(args.id):
        raise Refused(f"a pool job id is p<n> (fabric-jobs pool-list), not {args.id!r}")
    try:
        said = ask_pool("pool-claim", args.id)
    except Unanswered as e:
        # Sent and unanswered is not unsent: the holder may have
        # recorded it, and the same claim again hands it back.
        raise Refused(f"{e}; if the claim reached the holder, {args.id} may be claimed for you — "
                      f"fabric-jobs pool-claim {args.id} again lands it or says whose it is")
    answer, holder = said["answer"], said["holder"]
    if answer.get("status") != "claimed":
        raise Refused(f"{holder} refused: {printable(answer.get('reason') or answer.get('status'))}")
    claimed = claimed_job(answer, args.id)
    generation = claim_generation(answer)
    try:
        job, added = mutate(lambda doc: pool_job(doc, claimed, holder, again=answer.get("again") is True, generation=generation,
                                                 topic=args.topic, working_copy=args.working_copy))
    except Refused as e:
        raise Refused(f"{args.id} is claimed at {holder}, but this list did not take it ({e}); "
                      f"fix that and run fabric-jobs pool-claim {args.id} again — it is yours")
    print(f"{'claimed' if added else 'already listed'} {line(job)}")
    return 0


def list_jobs(args) -> int:
    """list: the open jobs (--all: closed ones too)."""
    if not (args.stored or args.cached):
        settle_all()     # where the blockers are refreshed: a handover the taker answered, or that ran out, is settled first
    doc = identity.read_jobs()
    jobs = [j for j in doc["jobs"] if args.all or j["state"] in OPEN]
    waits, stale = stream_waits(doc, stored=args.stored)
    # Checkable blockers are re-checked here (cached: at most once per 10 minutes each); --stored and --cached read
    # the cache and check nothing (except a clock, which only reads now()), which is what the control agent's `jobs` op and a hook want.
    cache = bl.refresh(bl.all_specs(doc), check=not (args.stored or args.cached))
    if args.json:
        # The effective rank is the reader's, never stored: it is only
        # as true as the stream it was read from.
        print(json.dumps([{**j, "effective_priority": effective_priority(j, waits),
                           "waited_by": waiters(j, waits),
                           "stale_waiters": {a: stale[a] for a in waiters(j, waits) if a in stale},
                           **({"blockers": bl.states_of(j, cache), "cleared": bl.cleared_flag(j, cache)} if bl.specs_of(j) else {})}
                          for j in jobs], ensure_ascii=False, indent=2))
    elif not jobs:
        print("no open jobs" if not args.all else "no jobs")
    else:
        # A job whose blockers have all cleared is ranked first: the agent moves it on itself.
        first = sorted(jobs, key=lambda j: 0 if bl.cleared_flag(j, cache) is True else 1)
        print("\n".join(line(j, waits, stale, cache) for j in first))
    return 0


def show_job(args) -> int:
    """show: one job."""
    job = find(identity.read_jobs(), args.id)
    if args.field:
        print(job.get(args.field) or "")
    else:
        cache = bl.refresh(bl.specs_of(job), check=False)     # show reads the cache: it is also the launcher's call
        print(json.dumps({**job, **({"blockers": bl.states_of(job, cache), "cleared": bl.cleared_flag(job, cache)} if bl.specs_of(job) else {})},
                         ensure_ascii=False, indent=2) if args.json else summary(job) if args.line else show(job, cache))
    return 0


def last_worked(doc: dict, session: str | None) -> dict | None:
    """The job this session worked most recently: the one whose latest log entry written in `session` is newest. With no
    session id (an unlaunched shell) the job that last left `active`, as session_worked reads it."""
    if session is None:
        return next((j for j in doc["jobs"] if doc.get("last") == j["id"]), None)
    # Stamps have one-second resolution: of jobs touched in the same second, the one that last left `active` (doc["last"]) is
    # the one just worked, else the later in the list.
    stamped = [(max(e.get("at", "") for e in j.get("log", []) if e.get("session") == session), j)
               for j in reversed(doc["jobs"]) if any(e.get("session") == session for e in j.get("log", []))]
    return max(stamped, key=lambda p: (p[0], p[1]["id"] == doc.get("last")))[1] if stamped else None


def discard(choice) -> None:
    """Take back a branch and worktree `choose` made for a switch that then refused: they are empty, and the job does not record them."""
    if choice.kind != "new" or not choice.worktree or not choice.branch:
        return
    try:
        top = vcs.text(choice.worktree, "rev-parse", "--git-common-dir")
        main = os.path.dirname(os.path.realpath(os.path.join(choice.worktree, top))) if top else None
        if main:
            vcs.run(main, "worktree", "remove", "--force", choice.worktree, check=False)
            vcs.run(main, "branch", "-D", choice.branch, check=False)
    except vcs.VcsError:
        pass


def session_start(doc: dict, session: str | None) -> float | None:
    """When this session first touched the list: its earliest log entry; None without a session id or an entry."""
    if not session:
        return None
    stamps = [e["at"] for j in doc["jobs"] for e in j.get("log", []) if e.get("session") == session and isinstance(e.get("at"), str)]
    import calendar     # lazy: see settle.py
    try:
        return calendar.timegm(time.strptime(min(stamps), "%Y-%m-%dT%H:%M:%SZ")) if stamps else None
    except ValueError:
        return None


def switch_job(args) -> int:
    """switch (and its alias next): settle the job being left with its evidence, start the next, choose its branch."""
    # Read before the lock: the stream is a relay call, and the list's
    # lock is every writer's.
    settle_all()
    listed = identity.read_jobs()
    no_memory = " ".join((args.no_memory or "").split())
    if args.no_memory is not None and not no_memory:
        raise Refused("--no-memory needs the reason: fabric-jobs switch --no-memory \"<why the reflection found nothing to write>\"")
    # Rule 13: a hold, or a hold file that cannot be read, starts nothing; the job being left is still settled (rule 10 step 1).
    hold = hold_view.read(identity)
    waits, stale = ({}, {}) if args.id or hold else stream_waits(listed)
    cache = {} if args.id or hold else bl.refresh(bl.all_specs(listed), check=True)

    def cleared(doc):
        """The blocked jobs whose blockers have all cleared, the highest stored priority first, then the oldest."""
        ready = [(i, j) for i, j in enumerate(doc["jobs"]) if j["state"] == "blocked" and bl.cleared_flag(j, cache) is True]
        return [j for _, j in sorted(ready, key=lambda q: (PRIORITIES.index(stored_priority(q[1]) or "normal"), q[0]))]

    def pick(doc):
        current = active(doc)
        ready = cleared(doc)
        if current:
            note = (f"; blocker cleared on {', '.join(j['id'] for j in ready)} ({'; '.join(j['blocked_on'] for j in ready if j.get('blocked_on'))})"
                    if ready else "")
            raise Refused(f"{current['id']} is still active ({current['title']}); deliver, block, "
                          f"finish, pause or drop it first, then switch{note}")
        if hold:
            return None
        if args.id:
            nxt = find(doc, args.id)
            # The table's rows for `start` and `switch` are one (rule 14, R4): a delivered job is taken by either.
            if nxt["state"] not in work.table.takes("switch", "active"):
                raise Refused(f"{nxt['id']} is {nxt['state']}; switch takes a job that is {work.listed(work.table.takes('switch', 'active'))}")
        elif ready:
            nxt = ready[0]       # its wait is over: it goes first, ahead of anything queued
        else:
            nxt = next(iter(queue_order(doc, waits)), None)
            if nxt is None:
                raise NothingQueued("no queued job")
        return nxt

    nothing_queued = False
    try:
        nxt = pick(listed)
    except NothingQueued:
        # Not a refusal before the leaving: like a hold, an empty queue starts nothing but the job just left is still settled and
        # its build output cleared (rule 10 step 1). Refusing first left j288's 62 GB target on 2026-11-17: the last job of the
        # day has no successor to switch to, and the daily tidy was then the only thing that ever removed it.
        nxt, nothing_queued = None, True
    session = session_id()
    old = last_worked(listed, session)
    settled = None
    swept: list[str] = []
    # The job just left is the one taken again (a blocker that cleared at once, a job paused and resumed): nothing was left.
    if old and (nxt is None or old["id"] != nxt["id"]):
        try:
            here = vcs.toplevel(os.getcwd())
        except vcs.VcsError as e:
            raise Refused(f"could not tell which checkout this is ({e})") from None
        places = list(dict.fromkeys(p for p in (old.get("working_copy"), old.get("worktree"), here) if p))
        evidence, problems = settle(old, places, session_start(listed, session), no_memory)
        if problems:
            raise Refused(f"cannot leave {old['id']} ({old['state']}) yet; fix:\n" + "\n".join(f"  - {p}" for p in problems))
        settled = f"{old['state']}: " + "; ".join(evidence)
        # Before the next job's worktree is made: the sweep would take a fresh one for finished (clean, on the remote). Said, never
        # a reason to stay: what it cannot do it reports.
        swept = after_leaving(old.get("working_copy"), here)
    if nxt is None:
        # Held: the job left is settled and its build output cleared as for any switch; nothing is started, no fresh session printed.
        if old and not args.keep_targets:
            others = tuple(p for j in listed["jobs"] if j["id"] != old["id"] for p in (j.get("working_copy"), j.get("worktree")))
            swept = clean_targets(old.get("worktree"), old.get("working_copy"), others) + swept
        for said in swept:
            print(said, file=sys.stderr)
        left_note = f"; {old['id']} left ({settled})" if settled else ""
        if nothing_queued:
            raise Refused(f"no queued job; {pool_offer()}{left_note}")
        raise Refused(held_refusal(hold, "no job started") + left_note)
    choice = choose(nxt, kind=args.type, needs_merged=args.needs_merged, repoint=args.repoint)
    verdict_for = {}
    stands = standing()

    def commit(doc):
        again = pick(doc)
        if again["id"] != nxt["id"]:
            raise Refused(f"the list changed while the branch was prepared ({again['id']} is now first, not {nxt['id']}): run switch again")
        # The hold may have been set while the branch was prepared (a fetch can take seconds): read again, under the list's lock,
        # which set_hold shares. A Refused discards the prepared branch.
        late = hold_view.read(identity)
        if late:
            raise Refused(held_refusal(late, "no job started"))
        job = find(doc, nxt["id"])
        if choice.repointed and job["state"] != "paused":
            # `choose` read the state before the lock; the re-point is for a paused job only.
            raise Refused(f"{job['id']} is {job['state']} now, not paused: --repoint takes a paused job; run switch again")
        verdict = decide(doc, job, session)
        who = waiters(job, waits)
        was_cleared = blockers_note(job, cache) if job["state"] == "blocked" and bl.cleared_flag(job, cache) is True else ""
        resumed = job.get("reason") if job["state"] == "paused" else None
        unpushed = job.get("unpushed") if job["state"] == "paused" else None      # the transition drops it; the reminder is said below
        where = f"branch {choice.branch}" if choice.branch else f"no branch ({choice.note})"
        if choice.branch:
            # The open pull request's branch is shared by design (one open pull request per agent), but never silently.
            sharing = [j["id"] for j in doc["jobs"] if j["id"] != job["id"] and j["state"] not in TERMINAL and j.get("branch") == choice.branch]
            if sharing:
                where += f" (also recorded by {', '.join(sharing)})"
                verdict_for["sharing"] = sharing
        mark = f"switch from {old['id']} ({settled}); {where}" if settled else f"switch; {where}"
        if choice.conflict:
            # In front of the whole note, not of `where`: the launcher puts only the first 400 characters of the job's last note in the
            # fresh session's prompt, and the evidence of the job just left, which `mark` carries before `where`, has no bound.
            mark = f"{choice.merge_with} conflicts: merge it first; {mark}"
        if choice.kind == "blocked":
            on = f"pr:{choice.repo}#{choice.pr}"
            was_blocked = job["state"] == "blocked"
            before = (job.get("blocked_on"), list(job.get("blockers") or []))
            if was_blocked and not before[1]:
                # Its only gate is words (an owner's decision): a checkable blocker added beside it would clear on its own and
                # let the job be taken while the decision is still awaited.
                raise Refused(f"{job['id']} is blocked on {before[0]!r}, which nothing can check: resolve that before it is blocked on a pull request")
            # A job already blocked keeps its blockers and waits_on: the pull request is added, never substituted.
            fields = {"blocked_on": (before[0] if on in before[1] else f"{before[0]}; {on}") if was_blocked and before[0] else on, "note": mark,
                      "blockers": list(dict.fromkeys(before[1] + [on])) if was_blocked else [on]}
            transition(doc, job, "blocked", "switch-blocked", needs.prove(job, "switch-blocked", "blocked", fields), **fields)
        else:
            fields = {"note": mark, "branch": choice.branch, "worktree": choice.worktree}
            transition(doc, job, "active", "switch", needs.combine(verdict_for["world"], needs.prove(job, "switch", "active", fields, asking=needs.LOCAL)), **fields)
        if settled:
            find(doc, old["id"]).setdefault("log", []).append(
                {"at": identity.now_iso(), "kind": "switch", "note": f"switch to {job['id']}: {settled}; {where}"})   # no `state`: fleet.log_times reads the state of an entry as a transition
        if choice.conflict:
            # Always the fresh one, whatever this session worked or where it stands: the merge is the launched session's to make, never this one's.
            verdict.update(fresh=True, reason="conflict")
        elif not verdict["fresh"] and choice.kind != "blocked":
            verdict.update(outside_copy(job, stands) or {})
        verdict_for.update(verdict=verdict, who=who, was_cleared=was_cleared, resumed=resumed, unpushed=unpushed, job=dict(job))
    try:
        # What the row asks of the world (a blocked job's blockers cleared) is asked without the list's lock; the owner refuses the
        # proof if the job changed meanwhile. A refusal here discards the prepared branch like any other.
        if choice.kind != "blocked":
            verdict_for["world"] = needs.prove(nxt, "switch", "active", {"branch": choice.branch, "worktree": choice.worktree}, asking=needs.WORLD)
        mutate(commit)
    except Refused:
        discard(choice)
        if choice.hooks:
            print(f"  +  {choice.hooks}", file=sys.stderr)
        raise
    verdict, job = verdict_for["verdict"], verdict_for["job"]
    # Only now: the job has really been left (a refusal above leaves it, and its targets, as they were). The sweep above has had its
    # turn first; a worktree it removed is gone and has nothing to clear.
    if old and old["id"] != nxt["id"] and not args.keep_targets:
        others = tuple(p for j in listed["jobs"] if j["id"] != old["id"] for p in (j.get("working_copy"), j.get("worktree")))
        # The next job may be on the very branch the old one was (an open pull request, its own branch): `choose` then hands it the
        # old worktree, which the snapshot of the list above does not yet show as its own.
        others += (choice.worktree,)
        swept = clean_targets(old.get("worktree"), old.get("working_copy"), others) + swept
    if args.json:
        for said in swept:
            print(said, file=sys.stderr)      # stdout is the one JSON object
        if choice.hooks:
            print(f"  +  {choice.hooks}", file=sys.stderr)
        held = verdict_for["unpushed"]
        if isinstance(held, dict) and held.get("branch") and held.get("head"):
            print(f"push branch {held['branch']} (head {held['head']}) first: it was paused with commits the push fence refused", file=sys.stderr)
        print(json.dumps({**verdict, "branch": choice.branch, "worktree": choice.worktree, "branch_kind": choice.kind, "settled": settled,
                          "note": choice.note, "sharing": verdict_for.get("sharing", [])},
                         ensure_ascii=False, indent=2))
        return 0
    print(line(job) + verdict_for["was_cleared"])
    if choice.hooks:
        print(f"  +  {choice.hooks}")
    if choice.kind == "blocked":
        print(f"  blocked, not started: {choice.note}. It waits on pr:{choice.repo}#{choice.pr}; run fabric-jobs switch again for another job.")
        for said in swept:
            print(f"    {said}")
        return 0
    if verdict_for["resumed"]:
        print(f"  resumes paused work: {verdict_for['resumed']}")
    held = verdict_for["unpushed"]
    if isinstance(held, dict) and held.get("branch") and held.get("head"):
        print(f"  paused with commits not pushed (the push fence refused them): push branch {held['branch']} (head {held['head']}) first, from the job's checkout")
    if settled:
        print(f"  left {old['id']}: {settled}")
        for said in swept:
            print(f"    {said}")
    print(f"  branch {choice.branch} ({choice.note}) in {choice.worktree}")
    if verdict_for.get("sharing"):
        print(f"  note: {', '.join(verdict_for['sharing'])} also record{'s' if len(verdict_for['sharing']) == 1 else ''} this branch")
    if verdict_for["who"] and stored_priority(job) != "blocking":
        print(f"  ranked blocking: {named(verdict_for['who'], stale)} {'waits' if len(verdict_for['who']) == 1 else 'wait'} on its request "
              f"(stored {stored_priority(job)})")
    if verdict["fresh"]:
        if choice.conflict:
            print(f"fresh session: {choice.conflict}; the merge is left for the fresh session, which merges {choice.merge_with} into the branch by hand "
                  f"(git merge {choice.merge_with} in {choice.worktree}), resolves it and commits before the job's work.")
        elif verdict["reason"] == "outside_copy":
            print(f"fresh session: this one has worked no job, but stands in {verdict['here']}, outside the copies of {job['id']} "
                  f"({', '.join(verdict['copies'])}); the job copy guard refuses a commit from there (ADR-037 rule 3).")
        elif verdict["reason"] == "place_unreadable":
            # Not the guard's refusal: it asks on a git timeout and reads the cwd as itself when git is missing.
            print(f"fresh session: this one has worked no job, but could not tell where it stands (git gave no answer, or the directory "
                  f"is gone), so it cannot be told to be inside the copies of {job['id']} ({', '.join(verdict['copies'])}); a fresh one is the safe answer.")
        else:
            print(f"fresh session: this one has already worked {verdict['worked']}; every job starts in a fresh one.")
        # The agent runs it, never the person: an agent once handed this line to the owner as a
        # "! command" instead of running it (the owner, 2026-10-11: "should not ask, should do").
        print(f"  run it yourself, now, once your work is committed (never hand it to the owner): fabric-fresh --job {job['id']}")
    else:
        print("continue here: this session has worked no job yet, so it is already fresh.")
    return 0


def repoint(args) -> int:
    """project: the receiver's correction of a job whose headers named the wrong project, or whose working copy was not found."""
    def edit(doc):
        job = find(doc, args.id)
        if job["state"] in TERMINAL:
            raise Refused(f"{job['id']} is {job['state']}; a closed job is not re-pointed")
        # The one-job guard and the sweep key on these: a job with work in a checkout is that checkout's.
        held = [f"{k} {job[k]}" for k in ("branch", "worktree") if job.get(k)]
        require_registered(args.project)
        args.project = current_project(args.project)
        if args.forget_checkout:
            # The one repair of a record that holds another repository's branch (j164): the worktree must be shown to be of another
            # repository than DIR, and DIR not shown to be of another repository than the project it is named with, so a job's own
            # branch is not dropped by a DIR that is itself foreign. Where the registry cannot say, only the first proof stands.
            target = named_working_copy(args.project, args.working_copy)
            if branching.checkout_of_project(target, args.project) is False:
                raise Refused(f"{target} is not a checkout of {args.project}'s repository: it cannot show that {job['id']}'s record is foreign")
            if not held:
                raise Refused(f"{job['id']} records no branch or worktree: nothing to forget")
            if vcs.same_repo(job.get("worktree"), target) is not False:
                raise Refused(f"{job['id']}'s worktree {job.get('worktree') or '-'} is not shown to be a checkout of another repository than "
                              f"{target or 'the working copy named'}: only a record from another repository is cleared")
            forgot = [f"{k} {job.pop(k)}" for k in ("branch", "worktree") if job.get(k)]
            held = []
        # Its own worktree is no other checkout: naming it syncs the two fields a job's record had drifted on (j474).
        own = bool(job.get("worktree") and args.working_copy
                   and os.path.realpath(os.path.expanduser(args.working_copy)) == os.path.realpath(job["worktree"]))
        # …but only to sync those fields: a different project would leave the record at odds with the repository its branch is in.
        own = own and args.project == current_project(job.get("project"))
        # A recorded id the registry does not hold (a typo or a retired name) names no repository, so what the work sits in is judged by
        # the remote alone: re-pointed when the worktree and the working copy named are one repository that the target's registry entry lists.
        unnamed = (held and not own and registered(job.get("project")) is False and args.working_copy
                   and vcs.same_repo(job.get("worktree"), named_working_copy(args.project, args.working_copy)) is True
                   and branching.checkout_of_project(named_working_copy(args.project, args.working_copy), args.project) is True)
        if held and not own and not unnamed:
            raise Refused(f"{job['id']} has {' and '.join(held)}: its work is in that project's checkout, so it is not re-pointed")
        old = job.get("project")
        now = identity.now_iso()
        job["updated"] = now
        if own:
            # Nothing was re-pointed: the project and where it came from stay, only the working copy follows the worktree.
            job["working_copy"] = job["worktree"]
            note = f"working copy synced to its worktree {job['worktree']}"
        else:
            working_copy = named_working_copy(args.project, args.working_copy)
            job["project"], job["working_copy"], job["project_from"] = args.project, working_copy, "re-pointed"
            note = (f"project re-pointed from {old or '-'} to {args.project}" + (f"; working copy {working_copy}" if working_copy else "; no working copy")
                    + (f"; forgot {' and '.join(forgot)}" if args.forget_checkout else ""))
        # No `state`: fleet.log_times reads the state of an entry as a transition.
        job.setdefault("log", []).append({"at": now, "kind": "project", "note": note})
        return job
    job = mutate(edit)
    print(line(job))
    if not job.get("working_copy"):
        print(f"  no working copy of {job['project']} found beside this one: re-run with --working-copy DIR before starting it", file=sys.stderr)
    return 0


def branch_here() -> dict:
    """The branch checked out where `pause` runs, with its checkout; nothing when that is the default branch, detached, or not
    a checkout: a paused job names the branch holding its work or switch refuses it."""
    here = vcs.toplevel(os.getcwd())
    if not here:
        return {}
    try:
        name = vcs.run(here, "symbolic-ref", "-q", "--short", "HEAD", check=False).stdout.strip()
        return {} if not name or name == vcs.default_branch(here) else {"branch": name, "worktree": here}
    except vcs.VcsError:
        return {}


def evidence_only(args, field: str, value) -> Job:
    """`deliver` or `done --no-artifact` on a job that is done: evidence added, the job stays closed (rule 14's first paragraph:
    no transition). `deliver` never removes an artifact; a wrong one is taken out with `retract`."""
    def edit(doc):
        job = find(doc, args.id)
        if job["state"] != "done":
            raise Refused(f"{job['id']} is {job['state']}, no longer done: run it again")
        job[field] = value(job)
        job["updated"] = identity.now_iso()
        return job
    return mutate(edit)


def more_artifacts(args) -> Job:
    """`deliver` on a job that is delivered already: its artifacts grow, and it is the same transition's evidence, not another (no row
    takes delivered to delivered). What is added is held to R7's need all the same, an artifact that is open, so a delivered job is
    never left holding nothing but what is not one."""
    first = find(identity.read_jobs(), args.id)
    arts = list(dict.fromkeys((first.get("artifacts") or []) + args.artifacts))
    needs.NEEDS["artifact_open"]({**first, "artifacts": arts}, {}, "deliver")

    def edit(doc):
        job = find(doc, args.id)
        if job["state"] != "delivered" or list(job.get("artifacts") or []) != list(first.get("artifacts") or []):
            raise Refused(f"{job['id']} changed while its artifacts were checked: run it again")
        job["artifacts"] = arts
        job["updated"] = identity.now_iso()
        return job
    return mutate(edit)


def block_fields(args) -> tuple[dict, list[str], bool]:
    """(the fields `block` sets, the blockers it names, whether to hint that free text could be a checkable blocker)."""
    mid = args.on_request.strip().lower() if args.on_request is not None else None
    if mid is not None and not MESSAGE_ID.fullmatch(mid):
        raise Refused(f"--on-request takes a MESSAGE-ID (a UUID), not {args.on_request!r}")
    specs = list(dict.fromkeys([bl.normalise(s) for s in (args.on_spec or [])] + ([f"request:{mid}"] if mid else [])))
    for spec in specs:
        at = bl.clock_epoch(spec)
        if at is not None and at <= bl.now():
            raise Refused(f"{spec} has already passed: a time that has gone by is no wait")
    for spec in specs:
        if spec.startswith("request:") and (why := bl.unreadable_request(spec.split(":", 1)[1])):
            raise Refused(f"{spec} cannot be waited on: {why}")
    text = " ".join(args.on.split()) if (args.on or "").strip() else None
    if text is None and not specs:
        raise Refused("block needs what the job waits on: free text, --on <blocker> or --on-request <MESSAGE-ID>")
    # The words the agent gave, else the blockers; a lone --on-request keeps its old wording.
    on = text or (f"request {mid}" if mid and len(specs) == 1 else ", ".join(specs))
    # A request waited on is also kept as waits_on, which the state stream reads (rule 8).
    requests = [s.split(":", 1)[1] for s in specs if s.startswith("request:")]
    fields = {"blocked_on": on, "note": on, "blockers": specs or None, "waits_on": requests[0] if requests else None}
    return fields, specs, text is not None and not specs and bl.names_a_checkable(text)


def change(args) -> int:
    """prio, start, pause, block, deliver, retract, done, drop: one job changed under the lock. A verb that moves a job to another
    state is a row of rule 14's table (work/table.py) and goes through needs.advance; `prio` and `retract`, and evidence added to a
    closed job, are field edits."""
    said: dict = {}

    if args.cmd in ("prio", "retract"):
        def edit(doc):
            job = find(doc, args.id)
            if args.cmd == "prio":
                if job["state"] in TERMINAL:
                    raise Refused(f"{job['id']} is {job['state']}; a closed job has no place in the queue")
                job["priority"] = args.priority
                job["updated"] = identity.now_iso()
                return job
            arts = list(job.get("artifacts") or [])
            if args.artifact not in arts:
                raise Refused(f"{job['id']} has no artifact {args.artifact!r}; its artifacts: " + (", ".join(repr(a) for a in arts) or "none"))
            job["artifacts"] = [a for a in arts if a != args.artifact]
            now = identity.now_iso()
            job["updated"] = now
            # No `state`: fleet.log_times reads the state of an entry as a transition, and settle dates the job's start by its last `active` one.
            job.setdefault("log", []).append({"at": now, "kind": "retract", "note": f"retracted artifact {args.artifact}"})
            return job
        job = mutate(edit)
    elif args.cmd == "deliver" and find(identity.read_jobs(), args.id)["state"] == "done":
        job = evidence_only(args, "artifacts", lambda j: list(dict.fromkeys((j.get("artifacts") or []) + args.artifacts)))
    elif args.cmd == "deliver" and find(identity.read_jobs(), args.id)["state"] == "delivered":
        job = more_artifacts(args)
    elif args.cmd == "done" and args.artifacts and find(identity.read_jobs(), args.id)["state"] == "done":
        # A closed job takes evidence through `deliver`, which records it; here the names would be dropped without a word.
        raise Refused(f"{args.id} is already done: add artifacts with fabric-jobs deliver {args.id} <artifact>...")
    elif args.cmd == "done" and args.no_artifact is not None and find(identity.read_jobs(), args.id)["state"] == "done":
        why = " ".join(args.no_artifact.split())
        if not why:
            raise Refused("--no-artifact needs a reason: fabric-jobs done <id> --no-artifact \"<what was done>\"")
        job = evidence_only(args, "no_artifact", lambda j: why)
    else:
        job = move(args, said)
    if said.get("specs"):
        # The first look, outside the lock, from a clean cache entry: a blocker that is already over is said at once.
        bl.forget(said["specs"])
        cache = bl.refresh(said["specs"], check=True)
        print(line(job, cache=cache))
    else:
        print(line(job))
    if said.get("hint"):
        print(f"fabric-jobs: a blocker that names a pull request or a message can clear by itself: --on {bl.FORMS}", file=sys.stderr)
    return 0


def _references(job_id: str, name: str) -> list[str]:
    """What one argv string reads as: its branch candidates, then the pull requests, commits and replies in it. Asked only of a string
    of several words: one word is one artifact however its parts read (the hex run of "fix/revert-9241ea2d", a "base..tip" range, a
    commit URL), and is judged as it always was. The shared reader is not narrowed for this: done, deliver and sweep read through it."""
    job = {**find(identity.read_jobs(), job_id), "artifacts": [name]}
    found = needs.st.artifacts_of(job, needs.st.own_repo(job))
    return needs.st.branches_of(job) + ["#".join(n) if isinstance(n, tuple) else n for k in ("prs", "shas", "replies") for n in found[k]]


def _unlanded(job_id: str, names: list[str]) -> list[str]:
    """Why `names`, taken as the job's artifacts, are not evidence that it is done; empty when they are."""
    problems: list[str] = []
    # done_evidence adds a problem whenever it finds no evidence, so an empty `problems` is a pass.
    needs.st.done_evidence({**find(identity.read_jobs(), job_id), "artifacts": names, "topic": None, "no_artifact": None}, problems)
    return problems


def move(args, said: dict) -> Job:
    """The verbs that make a transition: the row is rule 14's, its needs are asked by needs.prove, the change is the owner's."""
    if args.cmd == "start":
        held = find(identity.read_jobs(), args.id).get("unpushed")
        despite = list(dict.fromkeys(args.despite or []))
        why = " ".join((args.why or "").split())
        if despite and not why:
            raise Refused(f"{args.id}: --despite needs the reason: fabric-jobs start {args.id} --despite <job:login/jN> \"<why>\"")
        if why and not despite:
            raise Refused(f"{args.id}: a reason is given for nothing; start takes one only with --despite")
        job = needs.advance(args.id, "active", "start", lambda job: {"despite": despite, "note": why} if despite else {})
        if isinstance(held, dict) and held.get("branch") and held.get("head"):
            # The pausing session could not push (j744): the commits are in this checkout's branch and nowhere else.
            print(f"fabric-jobs: {args.id} was paused with commits not pushed (the push fence refused them): push branch "
                  f"{held['branch']} (head {held['head']}) first, from the job's checkout", file=sys.stderr)
        return job
    if args.cmd == "pause":
        paused_branch = branch_here()

        def paused(job: dict) -> dict:
            why = " ".join(args.why.split())
            # The branch the paused work is on, read from where this command runs: pause asks that it is pushed.
            # The branch `switch` recorded stays unless this runs in its checkout: another directory's branch is not the job's.
            keep = bool(job.get("branch")) and paused_branch.get("worktree") != job.get("worktree")
            # Nor the branch of a checkout of another repository: a session whose directory is another project's clone paused j170
            # with j168's branch and worktree (j164), and switch then resumed it there. Only a checkout that is told to be of the
            # job's own repository is adopted; one that cannot be told is not (the branch is then named by the job's own start).
            adopt = paused_branch
            if not keep and paused_branch and vcs.same_repo(paused_branch["worktree"], job.get("working_copy") or job.get("worktree")) is not True:
                adopt = {}
            fields = {"reason": why, "note": why, **({} if keep else adopt)}
            if left:
                note = f"{why} (not pushed, the push fence refuses it: branch {left['unpushed']['branch']} at {left['unpushed']['head']})"
                fields.update(left, note=note)
            return fields
        # Read once, outside the list's lock (it runs git): what a pause leaves unpushed when the push fence is the only reason.
        left: dict = {}
        first = find(identity.read_jobs(), args.id)
        if first["state"] == "active":
            left = needs.fenced_unpushed({**first, **{k: v for k, v in paused(first).items() if v is not None and k != "note"}})
        return needs.advance(args.id, "paused", "pause", paused)
    if args.cmd == "block":
        fields, specs, hint = block_fields(args)
        said["specs"], said["hint"] = specs, hint
        return needs.advance(args.id, "blocked", "block", lambda job: fields)
    if args.cmd == "deliver":
        return needs.advance(args.id, "delivered", "deliver",
                             lambda job: {"artifacts": list(dict.fromkeys((job.get("artifacts") or []) + args.artifacts))})
    if args.cmd == "done":
        why = " ".join(args.no_artifact.split()) if args.no_artifact is not None else None
        if args.no_artifact is not None and not why:
            raise Refused("--no-artifact needs a reason: fabric-jobs done <id> --no-artifact \"<what was done>\"")
        for name in args.artifacts:
            # One argument, one artifact: "branch #7" read whole would let a pull request excuse the branch beside it in the same
            # string, which the retry below allows only across arguments (#542 F1).
            read = _references(args.id, name) if len(name.split()) > 1 else []
            if len(read) > 1:
                raise Refused(f"{name!r} reads as {len(read)} artifacts ({', '.join(read)}): give each as its own argument")
            # Each name must land on its own: the done test passes a job when any one artifact landed, and would otherwise record
            # a closed pull request or a word that is no commit beside a merged one.
            problems = _unlanded(args.id, [name])
            if problems:
                # A squash-merged branch is excused only by the merged pull request that ended at its tip, which the job may name
                # beside it. Only that one refusal is retried with every name: any other would be excused by an unrelated landed
                # artifact, and a name beside it that fails is refused on its own turn.
                if len(args.artifacts) > 1 and any(needs.st.NO_PR_AT_TIP in p for p in problems):
                    together = _unlanded(args.id, args.artifacts)
                    if together:
                        # Not blamed on this name alone: the leftovers may be another branch's or a pull request's.
                        raise Refused(f"{name} with the names beside it is not recorded: " + "; ".join(together))
                    problems = []
            if problems:
                raise Refused(f"{name} did not land, so it is not recorded: " + "; ".join(problems))
        # Artifacts named on the verb are recorded with the close: a pull request that merged before `deliver` was run is refused by
        # `deliver` (done, not delivered), and this is the one way to keep it as the job's evidence.
        return needs.advance(args.id, "done", "done", lambda job: {"no_artifact": why, **({"artifacts": list(dict.fromkeys((job.get("artifacts") or []) + args.artifacts))} if args.artifacts else {})})
    return needs.advance(args.id, "dropped", "drop", lambda job: {"reason": " ".join(args.why.split()), "note": args.why})
