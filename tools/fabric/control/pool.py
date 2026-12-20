"""tools/fabric/control/pool.py — a role's open pool of jobs (agent-fabric
ADR-037 rule 9), held by one control agent so that one process orders
every claim: ported from runtime/control/pool.mjs (ADR-040 Wave 8;
deleted in step s8).

THE HOLDER is config.json's `pool_holder` when set; otherwise, with one
host in runtime/hosts/registry.json, that host's operator; but the registry's `coordinator` entry (ADR-009 rule 10), when
it has one, whatever the host count. Without that entry, with several
hosts and none configured no account holds it, and every pool op says
so: which agentd orders the claims is never guessed.

THE FILE is <state>/agents/<holder login>/pool.json, {seq, jobs: [...], generation},
written whole through a temporary file and a rename, as JSON.stringify
(doc, null, 2) lays it out: persisted state is frozen with the wire, and
a Node and a Python agentd read each other's. A file that cannot be read
is an error, never an empty pool: claims recorded in it would be handed
out again.

THE OPS. `pool-add` is an ACTION (sign.ACTION_OPS): the owner's job for a
role, a closed argument set — role, title, topic, project, priority — as
jobs-add checks it. `pool-list` and `pool-claim` are PUBLIC: any placed
account asks, for itself.

A CLAIM is checked against the claimant's binding as ITS control agent
reports it — the role in its newest state record on the state channel —
never a role the request names (the owner, 2026-10-08). No record from it
within STATES_STALE_MS (or within the newest STATES_REPLAY records, when
they reach back less) is a binding unknown, and the claim is refused. A
job has one claimant: a claim of a job another account holds is refused;
the same account claiming again gets it again. The pool's `generation` (a random token stamped at its first write, after the Node's bytes)
answers every claim, so the claimant names a claim by (generation, id): ids restart with a recreated file.

THE POOL'S OWN END (ADR-037 rule 14, rows R2c and R2d; A 2026-11-09): a claim is closed once its claimant's fresh state record reports its
job done or dropped, and opened again a day after it was made when that record reports its claims and none is this one; `reconcile` is
the holder's half, run by its control agent every POOL_CLAIMS_EVERY_S, and tools/fabric/work/claims.py the only code that changes a claim.
A closed claim stays in the file with when and how it closed, and `pool-claim` refuses it to everyone, its claimant included. A record
that is missing, stale, unreadable or reports no claims is unknown, and unknown moves nothing.

SERIALIZED, by a lock: every change to the file is one read-modify-write
under flock on `pool.json.lock` (`_locked`). It is not serial by
construction: pool-add is an action that agentd starts in a thread of its
own and pool-claim is answered in the loop (or in one, where the claimant's
state is asked of the account), so two requests can read the same pool; and the holder's account may answer through more than one
process. The kernel drops the lock with its holder; a holder that does not
let go within POOL_LOCK_WAIT_S is a refusal the asker reads, never a write
over what it has not seen. What the relay verifies about a sender
is nothing: the fence is that a claim lands only on the claimant's own
list, written by its own fabric-jobs (rule 1).

CONTRACT, frozen from pool.mjs: POOL_FILE, POOL_ID, ROLE_SLUG,
pool_holder, read_pool (PoolError for a file that cannot be read),
by_priority, roles, check_pool_args, pool_add, pool_list,
role_from_stream, pool_claim — each answering {status, ...}, "refused"
with the reason the asker reads.

WHAT IS NOT NODE'S: the file's path is the caller's (Node's default was
upgrade.mjs's stateDir(), another port's), and so are STATES_REPLAY and
STATES_STALE_MS, ctl.mjs's, which this module states at their values
until ctl's port holds them. A write that fails is refused with
Python's text of the error (Node said "EACCES: permission denied, open
'…'"; Python "[Errno 13] Permission denied: '…'"). The file is read as
UTF-8 with bad bytes replaced, as Node's 'utf8' reads it. A pool or a
registry of a shape Node never writes is refused or names no holder
here: a job that is not an object (Node threw reading it), hosts that
is not an object or a host that is not one (Node named "0/user" for a
list, and threw for a null host).
"""
from __future__ import annotations

import contextlib
import errno
import fcntl
import functools
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from typing import Callable

# Run as a script, this directory would lead sys.path and its queue.py
# shadow the standard library's for any module importing it: replaced.
if sys.path and os.path.realpath(sys.path[0] or ".") == os.path.dirname(os.path.realpath(__file__)):
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
else:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
import by_path  # noqa: E402
import roots  # noqa: E402
from control import gzcoord, js  # noqa: E402
from control.jobs import PRIORITIES, check_job_args  # noqa: E402
from control.sessions import date_parse  # noqa: E402

# The owner of the claims in a pool (ADR-037 rule 14, ADR-067), loaded by path as the job tool loads it.
work = by_path.load_package("fabric_work", os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "work"))
claims = work.claims

POOL_FILE = "pool.json"
POOL_ID = re.compile(r"p[1-9][0-9]{0,8}")              # matched whole
GENERATION = re.compile(r"[0-9a-f]{32}")                # matched whole
ROLE_SLUG = re.compile(r"[a-z][a-z0-9-]{0,62}")         # matched whole
# ctl.mjs's, until its port holds them (tests/test_control_pool.py holds
# them to ctl.mjs's values).
STATES_REPLAY = 500
STATES_STALE_MS = 2 * 10 * 60 * 1000


POOL_LOCK_WAIT_S = 5.0


class PoolError(Exception):
    """The pool file cannot be read, is not JSON, or is not a pool."""


def _default_registry() -> str:
    return roots.hosts_registry(empty_is_set=True)


def pool_holder(cfg: dict | None = None, registry: str | None = None) -> str | None:
    """The address that holds the pool, or None when none can be named."""
    cfg = cfg or {}
    if isinstance(cfg.get("pool_holder"), str) and cfg["pool_holder"]:
        return cfg["pool_holder"]
    try:
        with open(_default_registry() if registry is None else registry, encoding="utf-8", errors="replace") as fh:
            doc = js.json_parse(fh.read())
        # The registry's coordinator (ADR-009 rule 10) holds the pool: the host operator's work moves with it, and a
        # fleet of several hosts names its holder without a config pool_holder.
        coordinator = doc.get("coordinator") if isinstance(doc, dict) else None
        if isinstance(coordinator, dict) and isinstance(coordinator.get("address"), str) and coordinator["address"]:
            return coordinator["address"]
        hosts = doc.get("hosts") if isinstance(doc, dict) else None
        # A registry Node never writes (hosts not an object, a host that is
        # not one) names no holder here: never guessed.
        if not isinstance(hosts, dict):
            return None
        names = js.keys(hosts)
        if len(names) != 1 or not isinstance(hosts[names[0]], dict):
            return None
        op = hosts[names[0]].get("operator")
        return f"{names[0]}/{js.string('user' if op is None else op)}"
    except (OSError, ValueError, AttributeError):
        return None


def read_pool(file: str) -> dict:
    try:
        with open(file, encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
    except FileNotFoundError:
        return {"seq": 0, "jobs": []}
    except OSError as e:
        code = errno.errorcode.get(e.errno) if e.errno else None
        raise PoolError(f"the pool cannot be read ({code or e})") from None
    try:
        doc = js.json_parse(raw)
    except ValueError:
        raise PoolError("the pool file is not JSON") from None
    if (not isinstance(doc, dict) or not isinstance(doc.get("jobs"), list) or not js.is_integer(doc.get("seq"))
            or not all(isinstance(j, dict) for j in doc["jobs"])
            or ("generation" in doc and not (isinstance(doc["generation"], str) and GENERATION.fullmatch(doc["generation"])))):
        # A job that is not an object: Node's ops threw reading it ("Cannot
        # read properties of null"), a refusal too; here it is said once.
        raise PoolError("the pool file is not a pool")
    return doc


@contextlib.contextmanager
def _locked(file: str):
    """Every read-modify-write of the pool runs under this (see SERIALIZED above). A lock file beside the
    pool, not on its directory: the directory is the account's state directory, whose flock is the action
    ledger's. O_NOFOLLOW: a symlink planted there is an error, not somebody else's file locked."""
    os.makedirs(os.path.dirname(file) or ".", exist_ok=True)
    path = f"{file}.lock"
    try:
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    except OSError as e:
        raise PoolError(f"the pool cannot be locked ({errno.errorcode.get(e.errno or 0) or e})") from None
    try:
        deadline = time.monotonic() + POOL_LOCK_WAIT_S
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise PoolError("the pool is locked by another writer; nothing changed, ask again") from None
                time.sleep(0.02)
        yield
    finally:
        os.close(fd)


def _write_pool(file: str, doc: dict) -> None:
    # dirname of a bare name is "", which Node's path.dirname gives as ".".
    os.makedirs(os.path.dirname(file) or ".", exist_ok=True)
    data = (js.stringify(doc, indent=2) + "\n").encode("utf-8")
    # A name of its own per write (mkstemp, mode 0600): a fixed name shared by two writers is one file.
    fd, tmp = tempfile.mkstemp(prefix=os.path.basename(file) + ".", suffix=".tmp", dir=os.path.dirname(file) or ".")
    done = False
    try:
        try:
            # Every byte, or an error: one os.write() may write part of it (a
            # full disk, a file-size limit) and return, and a short pool
            # renamed over the good one loses every claim (review of d441507c, F1).
            view = memoryview(data)
            while view:
                view = view[os.write(fd, view):]
        finally:
            os.close(fd)
        os.replace(tmp, file)
        done = True
    finally:
        # However the write ends — an error, an interrupt — no temporary
        # file is left beside the pool.
        if not done and os.path.exists(tmp):
            os.unlink(tmp)


def _index(priority) -> int:
    return PRIORITIES.index(priority) if isinstance(priority, str) and priority in PRIORITIES else -1


def _by_priority(a: dict, b: dict) -> float:
    d = _index(a.get("priority")) - _index(b.get("priority"))
    if d:
        return d
    sa, sb = a.get("seq"), b.get("seq")
    if isinstance(sa, (int, float)) and isinstance(sb, (int, float)) and not isinstance(sa, bool) and not isinstance(sb, bool):
        return sa - sb
    # Equal: as Node takes a seq that a.seq - b.seq reads as NaN (absent, an
    # object, a word). Node also coerces null, a boolean or a numeric
    # string, which pool.mjs never writes; here any seq that is not a
    # number is equal.
    return 0


# The pool's order is the queue's (tools/fabric/jobs.py queue_order):
# highest priority, then the oldest — Node's comparator, never a
# TypeError on a seq that is not a number; sorted() is stable as
# Array.prototype.sort is.
by_priority = functools.cmp_to_key(_by_priority)


def _stamp_generation(doc: dict) -> bool:
    """Give a pool that has none its generation; True when it was added (the caller writes). Pool ids restart
    with a recreated pool file, so a claim is named by (generation, id): the claimant can tell a repeat of a claim
    from a new job under an old id, whatever order the answers reached it in."""
    if "generation" in doc:
        return False
    doc["generation"] = os.urandom(16).hex()      # not `secrets`: this directory has a module of that name
    return True


def _shown(j: dict) -> dict:
    # A key the stored job lacks is undefined in Node, and JSON.stringify drops it.
    return {k: (j[k] if k in j else js.UNDEFINED) for k in ("id", "role", "title", "topic", "project", "priority", "created")}


def roles(catalog: str | None = None) -> set | None:
    try:
        return set(gzcoord.load_taxonomy(catalog or roots.role_catalog()).roles)
    except (OSError, ValueError, AttributeError, TypeError):
        return None


_UNSET = object()


def check_pool_args(args, known=_UNSET) -> str | None:
    known = roles() if known is _UNSET else known
    if not isinstance(args, dict):
        return "pool-add takes { role, title, topic, project, priority }"
    extra = [k for k in js.keys(args) if k not in ("role", "title", "topic", "project", "priority")]
    if extra:
        return f"pool-add takes only role, title, topic, project and priority, not {', '.join(extra)}"
    if not isinstance(args.get("role"), str) or not ROLE_SLUG.fullmatch(args["role"]):
        return "role is a catalogue id (lowercase, digits, dashes)"
    if not known:
        return "the role catalogue cannot be read"
    if args["role"] not in known:
        return f"no role {args['role']} in the catalogue"
    return check_job_args({k: v for k, v in args.items() if k != "role"})


def _refused(reason: str) -> dict:
    return {"status": "refused", "reason": reason}


def _not_holder(me: str, holder: str | None) -> dict | None:
    if not holder:
        return _refused("no account holds the pool: several hosts and no pool_holder in runtime/control/config.json")
    return None if me == holder else _refused(f"this account does not hold the pool; {holder} does")


def _iso_now() -> str:
    return js.iso_now()


def _squash(s: str) -> str:
    return js.SPACES.sub(" ", js.trim(s))


def pool_add(request: dict, *, me: str, holder: str | None, file: str, known=_UNSET, now: Callable[[], str] = _iso_now) -> dict:
    to = request.get("to")
    to = to if isinstance(to, list) else [to]
    if len(to) != 1 or to[0] != me:
        return _refused("pool-add names the account that holds the pool, and only it")
    no = _not_holder(me, holder)
    if no:
        return no
    bad = check_pool_args(request.get("args"), known)
    if bad:
        return _refused(bad)
    a = request["args"]
    topic = a.get("topic")
    try:
        with _locked(file):
            doc = read_pool(file)
            _stamp_generation(doc)
            doc["seq"] += 1
            job = claims.add(doc, {"id": f"p{js.string(doc['seq'])}", "seq": doc["seq"], "role": a["role"], "title": _squash(a["title"]),
                                   "topic": _squash(topic) if isinstance(topic, str) else None, "project": a.get("project"),
                                   "priority": "normal" if a.get("priority") is None else a["priority"], "created": now(),
                                   "from": js.string(request.get("from", js.UNDEFINED))})
            _write_pool(file, doc)
            return {"status": "added", "job": _shown(job)}
    except (PoolError, OSError) as e:
        return _refused(str(e))


def pool_list(request: dict, *, me: str, holder: str | None, file: str) -> dict:
    no = _not_holder(me, holder)
    if no:
        return no
    args = request.get("args")
    role = args.get("role") if isinstance(args, dict) else None
    if not isinstance(role, str) or not ROLE_SLUG.fullmatch(role):
        return _refused("pool-list takes { role }")
    try:
        open_jobs = sorted((j for j in read_pool(file)["jobs"] if isinstance(j, dict) and j.get("role") == role and claims.state_of(j) == "open"),
                           key=by_priority)
        return {"status": "ok", "role": role, "jobs": [_shown(j) for j in open_jobs]}
    except PoolError as e:
        return _refused(str(e))


def state_reader(*, call, cfg: dict, now: Callable[[], float] = lambda: datetime.now(timezone.utc).timestamp() * 1000, ask=None):
    """`state_of(address)` -> {"record": its newest state record within STATES_STALE_MS} or {"error": why there is none}: read from
    the state channel's last STATES_REPLAY records, one read for each call of state_of. A record older than the bound, none from the
    address, or a stream that cannot be read says nothing of the address (its binding, and what it holds, are unknown).
    With `ask` (state_read.ask, bound to this account) the record is asked of the account itself, as the relay's history is
    not there to read: the same bound applies to the record's own ts, and an account that does not answer is the same
    error, its binding unknown."""
    def state_of(address: str) -> dict:
        if ask is not None:
            said = ask([address])[address]
            if "error" in said:
                return said
            if not (now() - date_parse(said["record"]["ts"]) <= STATES_STALE_MS):
                return {"error": f"no state record from {address} in the last {js.string(STATES_STALE_MS / 60000)} min: its binding is unknown"}
            return said
        try:
            page = call("/api/messages?" + js.search_params({"channel": cfg.get("state_channel", js.UNDEFINED),
                                                             "limit": js.string(STATES_REPLAY), "full": "1"}))
        except Exception as e:  # noqa: BLE001 — pool.mjs's catch: any failure of the call is an answer
            return {"error": f"the state stream could not be read ({gzcoord.relay_failure(e, cfg.get('relay_url'))})"}
        rows = page.get("messages") if isinstance(page, dict) and isinstance(page.get("messages"), list) else []
        newest, oldest = None, float("nan")
        for rec in rows:
            try:
                content = rec.get("content") if isinstance(rec, dict) else None
                r = js.json_parse(content) if isinstance(content, str) else None
            except ValueError:
                continue
            if not isinstance(r, dict) or r.get("kind") != "state" or not (js.is_integer(r.get("v")) and r.get("v") == 1) \
                    or not isinstance(r.get("ts"), str):
                continue
            t = date_parse(r["ts"])
            if t == t and not (t >= oldest):   # a ts that does not parse says nothing of the span
                oldest = t
            if r.get("from") == address:
                newest = r
        # The relay gives its newest STATES_REPLAY records and pages only
        # forward: a full page that reaches back less than STATES_STALE_MS
        # has not looked at the whole bound, and says so rather than that
        # nothing came in it.
        n = now()
        if newest is None and len(rows) >= STATES_REPLAY and not (n - oldest >= STATES_STALE_MS):
            span = f"only {js.string((n - oldest) // 60000)} min" if oldest == oldest else "an unknown span"
            return {"error": f"the state stream's last {len(rows)} records reach back {span} and none is from {address}: its binding is unknown"}
        if newest is None or not (n - date_parse(newest["ts"]) <= STATES_STALE_MS):
            return {"error": f"no state record from {address} in the last {js.string(STATES_STALE_MS / 60000)} min: its binding is unknown"}
        return {"record": newest}
    return state_of


def role_from_stream(*, call, cfg: dict, now: Callable[[], float] = lambda: datetime.now(timezone.utc).timestamp() * 1000, ask=None):
    """The claimant's role as its control agent last reported it, read from
    the state channel: {"role"} or {"error"}."""
    state_of = state_reader(call=call, cfg=cfg, now=now, ask=ask)

    def role_of(address: str) -> dict:
        said = state_of(address)
        if "error" in said:
            return said
        role = said["record"].get("role")
        return {"role": role} if isinstance(role, str) and role else {"error": f"{address} reports no bound role"}
    return role_of


def reconcile(*, me: str, holder: str | None, file: str, state_of, now: Callable[[], str] = _iso_now) -> dict:
    """The holder's half of the pool's own end (rule 14, R2c and R2d): each claimed job is closed once its claimant's fresh state record
    reports that claim's job done or dropped, and opened again a day after the claim when the record reports claims and none is this
    one. Anything else, a claimant whose record is missing, stale or unreadable, or one that reports no claims, changes nothing.
    {"status": "ok", "closed": [ids], "reopened": [ids], "unknown": {id: why}} or a refusal."""
    no = _not_holder(me, holder)
    if no:
        return no
    closed, reopened, unknown, heard = [], [], {}, {}
    try:
        # The stream is read before the pool's lock is taken, as pool_claim reads its claimant's role: a claim or an add that arrives
        # meanwhile waits POOL_LOCK_WAIT_S and is refused beyond it. One read for a claimant, however many jobs it holds; a claim made
        # while the stream was read has no answer here and is left to the next tick.
        for job in read_pool(file)["jobs"]:
            if claims.state_of(job) == "claimed" and isinstance(job["claimed"], dict) and isinstance(job["claimed"].get("by"), str):
                heard.setdefault(job["claimed"]["by"], None)
        for by in heard:
            heard[by] = state_of(by)
        with _locked(file):
            doc = read_pool(file)
            generation = doc.get("generation")
            at = now()
            now_s = date_parse(at) / 1000
            for job in doc["jobs"]:
                if claims.state_of(job) != "claimed" or not isinstance(job["claimed"], dict) or not isinstance(job["claimed"].get("by"), str):
                    continue
                said = heard.get(job["claimed"]["by"])
                if said is None:
                    continue
                reported = said["record"].get("claims") if "record" in said else None
                verdict = claims.judge(job, generation, reported, fresh="record" in said, now_s=now_s)
                if verdict is None:
                    if "record" not in said or reported is None:
                        unknown[job.get("id")] = said.get("error") or "its state record reports no claims"
                elif verdict[0] == "close":
                    claims.close(job, verdict[1], at)
                    closed.append(job["id"])
                else:
                    claims.reopen(job)
                    reopened.append(job["id"])
            if closed or reopened:
                _write_pool(file, doc)
    except (PoolError, OSError) as e:
        return _refused(str(e))
    return {"status": "ok", "closed": closed, "reopened": reopened, "unknown": unknown}


def pool_claim(request: dict, *, me: str, holder: str | None, file: str, role_of=None, now: Callable[[], str] = _iso_now) -> dict:
    no = _not_holder(me, holder)
    if no:
        return no
    args = request.get("args")
    pid = args.get("id") if isinstance(args, dict) else None
    if not isinstance(pid, str) or not POOL_ID.fullmatch(pid):
        return _refused("pool-claim takes { id }, a pool job id (p<n>)")
    sender = js.string(request.get("from", js.UNDEFINED))
    if not callable(role_of):
        return _refused("this control agent reads no state stream: the claimant's role is unknown")
    bound = role_of(sender)
    try:
        with _locked(file):
            doc = read_pool(file)
            job = next((j for j in doc["jobs"] if isinstance(j, dict) and j.get("id") == pid), None)
            if job is None:
                return _refused(f"no pool job {pid}")
            if bound.get("error"):
                return _refused(bound["error"])
            if bound.get("role") != job.get("role"):
                return _refused(f"{sender} holds {js.string(bound.get('role', js.UNDEFINED))}, as its control agent reports it; {pid} is for {js.string(job.get('role', js.UNDEFINED))}")
            changed = _stamp_generation(doc)
            try:
                again = claims.claim(job, sender, now)
            except work.Refusal as e:
                return _refused(str(e))
            changed = changed or not again
            if changed:
                _write_pool(file, doc)
            return {"status": "claimed", "job": _shown(job), "generation": doc["generation"],
                    **({"again": True} if again else {})}
    except (PoolError, OSError) as e:
        return _refused(str(e))
