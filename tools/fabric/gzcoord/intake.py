"""tools/fabric/gzcoord/intake.py — a REQUEST addressed to a login is work
that login has, so it is on that login's job list without anyone
remembering to put it there (agent-fabric ADR-037 §5 rule 11, the owner,
2026-10-09).

Two halves, both best effort — a REQUEST that cannot be queued is a line
on stderr, never a failed delivery or a failed post. The inbox, though, is told
(queue_received `failed`): a watch that showed such a REQUEST says so on stdout
and exits 8, and one whose engine checkout changed since it started (engine_moved)
holds the REQUEST back unacknowledged instead of queueing it with mixed module versions:

  receiver  queue_received(): the inbox, for each REQUEST it delivers whose
            TO is this login's own address, adds a queued job to this
            login's list through jobs.py: source the REQUEST (MESSAGE-ID,
            sender, seq), project as `add --request` reads it (--project, else the project the
            registry maps REPOSITORY to, else PROJECT), title "<SUBJECT> (REQUEST
            <MESSAGE-ID>)". A project with no working copy here is still
            the job's project (what jobs-add does); the job then carries no
            working copy. A message already on the list — a job with that
            MESSAGE-ID as its source, or "(REQUEST <MESSAGE-ID>)" in its
            title — adds no job, so a redelivery and a second watch are
            one job; it only gains the branch its DELIVER-TO names when it is
            still queued, has none and has not begun on a branch of its own,
            and, while queued, the "project from" reason the sender's
            title-only add could not give (only on a label that add wrote
            itself, or on a job the owner added with none, and never beside
            another project than the one the registry names).
  sender    queue_for_addressee(): gzcoord-send, once a REQUEST TO a login
            is posted, when the sender is the operator of the addressee's
            host or the registry's coordinator (runtime/hosts/registry.json), asks the control plane's
            jobs-add for the same job under the same title — unless the
            addressee's list already shows it (a live watch is usually
            first) or the relay answered "deduplicated" (a resend). This
            reaches a session whose watch has lapsed at its next start. The
            id is in the title because jobs-add takes nothing else (control
            plane frozen, ADR-040 §7), and it is the only thing the two
            halves share. The sender's check is only a courtesy that spares
            a control round trip: the check that makes it one job is
            `fabric-jobs add`'s own, under the list's lock (jobs.py
            listed_request), which a title naming a listed REQUEST passes
            as "already listed jN" and adds nothing — so the order the two
            halves run in, or running at once, gives one job.

Not TO-ROLE, not BROADCAST, not any other type: only an assignment names
one login (SPEC §13), and only an assignment is work.

A third thing, answered_lines(): a REPLY or DECISION to this login that
answers a REQUEST a job of its list stands on (a request: blocker, or the job
queued from it) prints what the answer made of that job below the delivery.
It adds and closes nothing."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from typing import Any, Callable

from . import paths
from registry_id import REGISTRY_ID as PROJECT_SLUG  # noqa: E402 — paths put tools/fabric on sys.path; one grammar with jobs-add and the job list

CTL = os.path.join(paths.CHECKOUT, "bin", "fabric-ctl")
CTL_TIMEOUT_S = 30
_ADDED = re.compile(r"\b(added|listed)\s+(j[1-9][0-9]*)\b", re.ASCII)
MESSAGE_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.ASCII)   # jobs.py's


_ENGINE_TREES = ("tools", "runtime")
_started: dict[str, Any] = {}


def _engine_stamp() -> tuple:
    """(path, mtime_ns, size) of every .py the engine checkout holds under tools/ and runtime/. What an upgrade
    replaces is files, so a changed, added or removed .py moves this. It never raises, because it runs at the watch's start,
    where a raise would end a watch that was about to serve (a dangling symlink, a file unlinked by the upgrade in progress):
    what cannot be read is a row saying so ((path, errno, None)), so the same unreadable spot reads alike twice and a
    spot that became readable, or unreadable, moves the stamp."""
    rows: list[tuple] = []

    def unreadable(e: OSError) -> None:
        rows.append((e.filename, e.errno, None))
    for tree in _ENGINE_TREES:
        for top, dirs, files in os.walk(os.path.join(paths.CHECKOUT, tree), onerror=unreadable):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            for f in sorted(files):
                if f.endswith(".py"):
                    p = os.path.join(top, f)
                    try:
                        st = os.lstat(p)
                    except OSError as e:
                        rows.append((p, e.errno, None))
                    else:
                        rows.append((p, st.st_mtime_ns, st.st_size))
    return tuple(rows)


def stamp_engine() -> None:
    """Remember the engine this process's modules came from; the first call wins (the watch's start)."""
    _started.setdefault("stamp", _engine_stamp())


def engine_moved() -> bool:
    """Has the engine checkout changed since stamp_engine()? A watch imports modules lazily, so after an upgrade a
    delivery would run the new tree's code against modules already loaded from the old one (j276: work/ called the old
    roots.py with a keyword it did not have). A spot whose readability changed moves the stamp (see _engine_stamp); one
    unreadable at both reads compares equal, its contents being unknown both times: taking it as moved would hold every
    REQUEST, on every re-arm, for as long as it stays unreadable. A process that never stamped (a drain) has no older engine."""
    if "stamp" not in _started:
        return False
    return _engine_stamp() != _started["stamp"]


def requests_to(classified: list[dict], address: Any) -> list[dict]:
    """The deliveries queue_received would act on: a REQUEST, to this login, addressed here."""
    return [c for c in classified
            if c.get("isMine") and is_request_to(((c.get("msg") or {}).get("metadata") or {}), address, (c.get("msg") or {}).get("type"))]


def _jobs():
    """tools/fabric/jobs.py, in this process, loaded when the first REQUEST needs it."""
    tools = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import jobs  # noqa: E402 — the sibling module
    return jobs


def is_request_to(meta: dict, address: str, mtype: Any) -> bool:
    return mtype == "REQUEST" and isinstance(meta, dict) and meta.get("TO") == address


def _work() -> Any:
    """The work package (tools/fabric/work), the owner of the REQUEST title, loaded by path as the job tool loads it."""
    tools = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import by_path  # noqa: E402 — the sibling module
    return by_path.load_package("fabric_work", os.path.join(tools, "work"))


def title_for(subject: str, message_id: str) -> str:
    """The title of a REQUEST's job, whichever path adds it (work/request_title.py, F11)."""
    return _work().request_title(subject, message_id)


def __getattr__(name: str) -> Any:
    # jobs-add refuses a title longer than this (tools/fabric/control/jobs.py TITLE_MAX); the owner of the title holds it.
    if name == "TITLE_MAX":
        return _work().TITLE_MAX
    raise AttributeError(name)


def named_in(title: str, message_id: str) -> bool:
    """records.request_id_of's rule on a listing row: the id is the title's last words, never one in the subject."""
    return title.rstrip().endswith(f"(REQUEST {message_id})")


def queue_received(classified: list[dict], me: dict, *, jobs: Any = None, err: Any = None,
                   failed: list[tuple[str | None, str]] | None = None) -> list[str]:
    """The lines to print with a delivery: `queued as jN` for each job this
    call added. `classified` is wait_loop's list ({rec, msg, isMine});
    `me` the inbox's identity (its address). A REQUEST that could not be queued is a stderr line here and, when the
    caller passes `failed`, a (MESSAGE-ID, reason) in it (MESSAGE-ID None when the header is no id: nothing to add by): the delivery stands, but the caller can tell it from a queued one."""
    err = err or sys.stderr
    out: list[str] = []
    failed = failed if failed is not None else []
    for c in classified:
        msg, rec = c.get("msg"), c.get("rec") or {}
        meta = (msg or {}).get("metadata") or {}
        if not c.get("isMine") or not is_request_to(meta, me.get("address"), (msg or {}).get("type")):
            continue
        mid = meta.get("MESSAGE-ID")
        if not isinstance(mid, str) or not MESSAGE_ID.fullmatch(mid):
            err.write(f"gzcoord: a REQUEST to you was not queued on your job list: its MESSAGE-ID is not an id ({str(mid)[:60]!r})\n")
            failed.append((None, f"its MESSAGE-ID is not an id: {str(mid)[:60]!r}"))
            continue
        try:
            jobs = jobs or _jobs()
            # An arrival over the second carrier is attributed to the address its authenticated
            # PeerId maps to (ADR-064 rule 9), never to the FROM it claims.
            sender = rec.get("sender") if c.get("iw") else (meta.get("FROM") or rec.get("sender"))
            source = {"kind": "request", "message_id": mid, "from": sender, "seq": rec.get("seq")}
            # The project the work is in, as `add --request` reads it: REPOSITORY over the sender's directory (j372).
            project, project_from = jobs.request_project(meta, None)
            if project is not None and not PROJECT_SLUG.fullmatch(str(project)):
                raise ValueError(f"its project {str(project)[:60]!r} is not a registry id")
            title = title_for(meta.get("SUBJECT") or f"message {mid}", mid)

            deliver_to = jobs.deliver_branch(msg)

            def add(doc: dict, source: dict = source, project: Any = project, title: str = title, mid: str = mid,
                    deliver_to: Any = deliver_to, project_from: Any = project_from) -> Any:
                held = jobs.listed_request(doc, mid)
                if held:
                    # The sender's title-only add may have come first and carries no DELIVER-TO: the branch is filled in, never replaced.
                    # Only a job not yet taken: one that began on its own branch keeps it, or switch would leave its work behind.
                    if deliver_to and not held.get("deliver_to") and not held.get("branch") and held.get("state") == "queued":
                        held["deliver_to"] = deliver_to
                    # The sender's jobs-add could only say it was given --project, or nothing: the resolver says why that project, and
                    # only fills in a label the sender's add wrote itself, and only while queued: a job taken since has begun on the
                    # project it was given, and a reason written after that would claim a choice nobody made. A job filed under another project than the resolver names
                    # keeps no reason: a label naming REPOSITORY beside a project it did not choose would contradict itself.
                    if project_from and held.get("state") == "queued" and (
                            (held.get("project") == project and held.get("project_from") == jobs.SENDER_ADD_LABEL)
                            or (not held.get("project_from") and (held.get("source") or {}).get("kind") == "owner"
                                and (project is None or held.get("project") == project))):
                        held["project_from"] = project_from
                    return None
                return jobs.new_job(doc, title, project=project, source=source, deliver_to=deliver_to, project_from=project_from, who="intake")

            job = jobs.mutate(add)
        except BaseException as e:  # noqa: BLE001 — any failure is a line; the delivery stands (SystemExit: identity's refusals)
            if isinstance(e, KeyboardInterrupt):
                raise
            err.write(f"gzcoord: REQUEST {mid} was not queued on your job list: {e}\n")
            failed.append((mid, " ".join(str(e).split())[:200]))
            continue
        if job:
            out.append(f"queued as {job['id']}: {job['title']}")
    return out


def answered_lines(classified: list[dict], me: dict, *, read_jobs: Any = None, refresh: Any = None, err: Any = None) -> list[str]:
    """The lines to print with a delivery that answers a REQUEST a job of this login stands on: a REPLY (or a DECISION,
    which answers as a REPLY does) to this login whose IN-REPLY-TO is that REQUEST.

    A `request:<id>` blocker is checked at once, not at the next ten-minute look: the answer is in the journal by now (the
    journal comes first), so the job's listing already says what the answer made of it (cleared, or re-pointed at the
    job the answerer made of the request). A job QUEUED FROM that REQUEST is only named, never closed: a REPLY from the
    REQUEST's sender can withdraw the work or only answer a question about it, and a message cannot tell which, so
    the receiver decides and `drop`s it with the reason. Best effort like queue_received: a list that cannot be read is
    a line on stderr, never a failed delivery."""
    err = err or sys.stderr
    answers: list[tuple[str, str, str]] = []
    for c in classified:
        msg = c.get("msg") or {}
        meta = msg.get("metadata") or {}
        rid = meta.get("IN-REPLY-TO")
        if (c.get("isMine") and msg.get("type") in ("REPLY", "DECISION") and meta.get("TO") == me.get("address")
                and isinstance(rid, str) and MESSAGE_ID.fullmatch(rid.lower())):
            # The REPLY's MESSAGE-ID is its sender's text (gzmsg only warns on a bad one): only an id is repeated, as queue_received does.
            mid = meta.get("MESSAGE-ID")
            sender = str((c.get("rec") or {}).get("sender") or meta.get("FROM"))[:80]
            answers.append((rid.lower(), f"the answer {mid}" if isinstance(mid, str) and MESSAGE_ID.fullmatch(mid) else "an answer", sender))
    if not answers:
        return []
    out: list[str] = []
    try:
        jobs = _jobs()
        doc = (read_jobs or jobs.identity.read_jobs)()
        for rid, mid, sender in answers:
            for job in doc.get("jobs") or []:
                if job.get("state") not in jobs.OPEN:   # the list's own notion of open: delivered (a PR up, not merged) is open
                    continue
                spec = f"request:{rid}"
                if spec in [b for b in (job.get("blockers") or []) if isinstance(b, str)]:
                    entry = ((refresh or jobs.blockers.refresh)([spec], decide=True) or {}).get(spec) or {}
                    if entry.get("state") == "cleared":
                        out.append(f"{job['id']}: blocker {spec} cleared by {mid} from {sender}")
                    elif entry.get("became"):
                        out.append(f"{job['id']}: {spec} answered by {mid} from {sender}; now waiting on {entry['became']}")
                    else:
                        out.append(f"{job['id']}: {mid} from {sender} answers {spec}, which still reads {entry.get('state', 'unknown')}"
                                   f" ({entry.get('detail') or 'no detail'})")
                if (job.get("source") or {}).get("message_id") == rid or named_in(str(job.get("title", "")), rid):
                    out.append(f"{job['id']} was queued from REQUEST {rid}, and {mid} from {sender} answers it: read it, and if it "
                               f"settles the request, drop {job['id']} with the reason (fabric-jobs drop)")
    except BaseException as e:  # noqa: BLE001 — any failure is a line; the delivery stands
        if isinstance(e, KeyboardInterrupt):
            raise
        err.write(f"gzcoord: a REPLY to a REQUEST of yours could not be matched against your job list: {e}\n")
    return out


def operator_of(address: str, hosts: Any) -> str | None:
    """The login that operates the host an address names, from the hosts registry."""
    host = address.split("/", 1)[0] if "/" in address else None
    table = hosts.get("hosts") if isinstance(hosts, dict) else None
    entry = table.get(host) if isinstance(table, dict) and host else None
    op = entry.get("operator") if isinstance(entry, dict) else None
    return op if isinstance(op, str) and op else None


def coordinator_of(hosts: Any) -> str | None:
    """The address the hosts registry names as the coordinator (ADR-009 rule 10), or None when it names none."""
    entry = hosts.get("coordinator") if isinstance(hosts, dict) else None
    address = entry.get("address") if isinstance(entry, dict) else None
    return address if isinstance(address, str) and address else None


def addressee_lists(login: str, message_id: str, run: Callable[..., Any]) -> bool:
    """Does the addressee's list already show this REQUEST (its open jobs,
    as `fabric-ctl jobs --json` prints them, one JSON row per account)? A
    list that cannot be read says False: the add is the sender's purpose and
    the check only spares a duplicate."""
    try:
        r = run([CTL, login, "jobs", "--json"], capture_output=True, text=True, timeout=CTL_TIMEOUT_S)
        if r.returncode != 0:
            return False
        for line in (r.stdout or "").splitlines():
            row = json.loads(line)
            if any(named_in(str(j.get("title", "")), message_id) for j in (((row.get("jobs") or {}).get("jobs")) or [])):
                return True
    except Exception:  # noqa: BLE001 — see above: cannot tell is not a reason to skip the add
        return False
    return False


def queue_for_addressee(msg: dict, *, sender: str, hosts: Any, run: Callable[..., Any] = subprocess.run,
                        err: Any = None, sender_host: str | None = None) -> str | None:
    """Ask the addressee's control agent for the job; the id of the job it
    added, or None (nothing added: not asked, already listed, or failed). Only
    the host's operator or the registry's coordinator signs a control action
    (ADR-009 rule 10), so any other sender asks nothing. `sender` is a login;
    the coordinator is an address, so it counts only with the sender's host."""
    err = err or sys.stderr
    meta = msg.get("metadata") or {}
    to, mid = meta.get("TO"), meta.get("MESSAGE-ID")
    if msg.get("type") != "REQUEST" or not isinstance(to, str) or not isinstance(mid, str) or "/" not in to:
        return None
    try:
        coordinator = coordinator_of(hosts)
        is_coordinator = sender_host is not None and coordinator == f"{sender_host}/{sender}"
        if operator_of(to, hosts) != sender and not is_coordinator:
            return None
        login = to.split("/", 1)[1]
        if addressee_lists(login, mid, run):
            return None
        # The same answer the receiver half gives, so whichever half adds the job first names the same project.
        project, _ = _jobs().request_project(meta, None)
        if project is not None and not PROJECT_SLUG.fullmatch(str(project)):
            raise ValueError(f"its project {str(project)[:60]!r} is not a registry id")
        argv = [CTL, login, "jobs-add", *(["--project", project] if project is not None else []),
                "--", title_for(meta.get("SUBJECT", ""), mid)]
        r = run(argv, capture_output=True, text=True, timeout=CTL_TIMEOUT_S)
        found = _ADDED.search(r.stdout or "")
        if r.returncode != 0 or not found:
            said = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
            raise RuntimeError(said[-1] if said else f"fabric-ctl exit {r.returncode}")
        return found.group(2) if found.group(1) == "added" else None
    except subprocess.TimeoutExpired:
        why = f"fabric-ctl did not answer in {CTL_TIMEOUT_S} s"
    except OSError as e:
        why = str(e.strerror or e)
    except Exception as e:  # noqa: BLE001 — the post has succeeded: whatever this was, it is a line
        why = str(e)
    err.write(f"gzcoord: REQUEST {mid} was not queued on {to}'s list: {why}\n")
    return None
