"""tools/fabric/jobsparts/handover_verbs.py — the verbs of a transactional job handover and the settling that runs beside the blocker
refresh. A part of tools/fabric/jobs.py, whose docstring is the contract; handover.py says what an answer is.

  hand <id> --to <host>/<login> --request <MESSAGE-ID> [--expires <UTC>]   the giver: queued or blocked -> handing-over (R11)
  accept <request>                                                          the taker: the job on the list, then the REPLY "ACCEPTED jN"
  decline <request> --reason "<text>"                                       the taker: the REPLY "DECLINED jN", then the job dropped
  settle_all()                                                              handing-over -> dropped on ACCEPTED, -> queued on DECLINED or
                                                                            expiry (R12, R13); called where the blockers are refreshed

The taker's verbs send the REPLY with gzcoord-compose and gzcoord-send, the commands a person would use, so the REPLY is journaled and
verified the one way every message is. Free text such as "Undertaken as j12" is not a verdict (handover.py).
"""
from __future__ import annotations

import datetime
import os
import subprocess
import sys
import tempfile

from fabric_jobs import blockers as bl
from fabric_jobs import handover, needs
from fabric_jobs.base import FABRIC_ROOT, MESSAGE_ID, Refused, TERMINAL, identity, mutate
from fabric_jobs.records import current_project, fetch_message, find, listed_request, request_job
from fabric_jobs.render import line

COMPOSE = os.path.join(FABRIC_ROOT, "bin", "gzcoord-compose")
SEND = os.path.join(FABRIC_ROOT, "bin", "gzcoord-send")
TOOL_TIMEOUT_S = 120


def _stamp(epoch: float) -> str:
    when = datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc)
    return f"{when.year:04d}-{when:%m-%dT%H:%M:%S}Z"


def hand(args) -> int:
    """hand: keep the job on this list and wait for the taker's word, which settle_all reads."""
    mid = args.request.strip().lower()
    if not MESSAGE_ID.fullmatch(mid):
        raise Refused(f"--request takes the REQUEST's MESSAGE-ID (a UUID), not {args.request!r}")
    if not handover.ADDRESS.fullmatch(args.to):
        raise Refused(f"--to takes the taker's address, <host>/<login>, not {args.to!r}")
    now = bl.now()
    if args.expires is None:
        expires = _stamp(now + handover.DEFAULT_HOURS * 3600)
    else:
        epoch = bl.clock_epoch(bl.normalise(f"clock:{args.expires.strip()}"))
        if epoch is None or epoch <= now:
            raise Refused(f"--expires {args.expires!r} is not a time still to come (a UTC time: YYYY-MM-DDTHH:MM[:SS]Z)")
        expires = _stamp(epoch)
    record = {"request": mid, "to": args.to, "since": identity.now_iso(), "expires": expires}
    note = f"handing over to {args.to} (REQUEST {mid}), until {expires}"
    job = needs.advance(args.id, "handing-over", "hand", lambda job: {"handover": record, "note": note})
    print(line(job))
    return 0


def _compose_and_send(to: str, request: str, subject: str, text: str) -> str:
    """Compose a REPLY to `to` answering `request`, put `text` in its REPLY section and send it; the message's id."""
    with tempfile.TemporaryDirectory(prefix="fabric-jobs-reply-") as d:
        path = os.path.join(d, "reply.txt")
        try:
            made = subprocess.run([COMPOSE, "REPLY", "--to", to, "--subject", subject, "--in-reply-to", request, "--reply-expected", "no", "-o", path],
                                  capture_output=True, text=True, timeout=TOOL_TIMEOUT_S, stdin=subprocess.DEVNULL, check=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Refused(f"cannot compose the REPLY: {e}"[:200]) from None
        if made.returncode != 0:
            raise Refused("cannot compose the REPLY: " + ((made.stderr.strip().splitlines() or ["gzcoord-compose failed"])[-1])[:200])
        with open(path, encoding="utf-8") as fh:
            message = fh.read()
        if "\nREPLY:\n" not in message:
            raise Refused("cannot compose the REPLY: gzcoord-compose wrote no REPLY section")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(message.replace("\nREPLY:\n", f"\nREPLY:\n{text}\n", 1))
        try:
            sent = subprocess.run([SEND, path], capture_output=True, text=True, timeout=TOOL_TIMEOUT_S, stdin=subprocess.DEVNULL, check=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Refused(f"the REPLY may not have been sent ({e}): look at fabric-history before sending it again"[:240]) from None
        if sent.returncode != 0:
            raise Refused("the REPLY was not sent: " + ((sent.stderr.strip().splitlines() or ["gzcoord-send failed"])[-1])[:200])
        return sent.stdout.strip().splitlines()[-1] if sent.stdout.strip() else "sent"


def _request_message(which: str) -> tuple[dict, str, str]:
    """(the message, its MESSAGE-ID, its sender): a REQUEST addressed to this login, read as `add --request` reads it."""
    msg = fetch_message(which)
    meta = msg.get("metadata") or {}
    mid = str(meta.get("MESSAGE-ID") or "").lower()
    if msg.get("type") != "REQUEST" or not MESSAGE_ID.fullmatch(mid):
        raise Refused(f"{which} is not a REQUEST with a MESSAGE-ID: only a request is accepted or declined")
    giver = str(msg.get("sender") or "")
    if not handover.ADDRESS.fullmatch(giver):
        raise Refused(f"REQUEST {mid} has no sender to answer")
    return msg, mid, giver


def _subject(verb: str, mid: str, msg: dict) -> str:
    original = " ".join(str((msg.get("metadata") or {}).get("SUBJECT") or "").split())
    return f"{verb} {mid[:8]}: {original}"[:150]


def accept(args) -> int:
    """accept: the request's job is on this list (made, or kept), then ACCEPTED goes to the giver. In that order: a giver that sees
    ACCEPTED closes its job, so the taker's must exist by then."""
    msg, mid, giver = _request_message(args.request)
    project = current_project(None)

    def ensure(doc: dict) -> dict:
        job = listed_request(doc, mid)
        if job is None:
            return request_job(doc, msg, project=project)
        if job["state"] in TERMINAL:
            raise Refused(f"{job['id']} for REQUEST {mid} is {job['state']}: a closed job is not accepted again")
        return job
    job = mutate(ensure)
    said = _compose_and_send(giver, mid, _subject("ACCEPTED", mid, msg), f"ACCEPTED {job['id']}")
    print(f"{said}\n{line(job)}")
    return 0


def decline(args) -> int:
    """decline: DECLINED goes to the giver, then the job the request became, if it has one that is no work yet, is dropped (its
    REQUEST is answered by then, which drop asks)."""
    why = " ".join((args.reason or "").split())
    if not why:
        raise Refused('decline needs the reason: fabric-jobs decline <request> --reason "<why>"')
    msg, mid, giver = _request_message(args.request)
    job = listed_request(identity.read_jobs(), mid)
    if job is not None and job["state"] not in TERMINAL and job["state"] not in ("queued", "paused", "blocked"):
        raise Refused(f"{job['id']} for REQUEST {mid} is {job['state']}: only a job not worked yet is declined; drop or finish it first")
    said = _compose_and_send(giver, mid, _subject("DECLINED", mid, msg), f"DECLINED {job['id'] if job else '-'}\n{why}")
    print(said)
    if job is not None and job["state"] not in TERMINAL:
        try:
            dropped = needs.advance(job["id"], "dropped", "drop", lambda j: {"reason": why, "note": f"declined: {why}"})
        except Refused as e:
            print(f"fabric-jobs: DECLINED is sent, but {job['id']} is still on the list: {e}", file=sys.stderr)
            return 1
        print(line(dropped))
    return 0


# ── settling ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _settle_one(job: dict) -> None:
    v = handover.verdict(job)
    h = handover.stored(job) or {}
    who = "settle-handover"
    if v.kind == "accepted":
        why = f"handed over to {h['to']}, who accepted it ({v.detail}), REQUEST {h['request']}"
        done = needs.advance(job["id"], "dropped", who, lambda j: {"reason": why, "note": why})
        print(f"fabric-jobs: {done['id']} {why}", file=sys.stderr)
    elif v.kind in ("declined", "expired"):
        why = f"handover to {h['to']} {'declined' if v.kind == 'declined' else 'expired'} ({h['request']}); {v.detail}"
        back = needs.advance(job["id"], "queued", who, lambda j: {"note": why})
        print(f"fabric-jobs: {back['id']} is queued again: {why}", file=sys.stderr)
    elif v.kind == "unclear":
        def once(doc: dict) -> bool:
            held = find(doc, job["id"])
            if held["state"] != "handing-over" or (held.get("handover") or {}).get("unclear") == v.reply:
                return False
            held["handover"]["unclear"] = v.reply
            held.setdefault("log", []).append({"at": identity.now_iso(), "kind": "handover", "note": v.detail})     # no `state`: not a transition
            return True
        if mutate(once):
            print(f"fabric-jobs: {job['id']}: {v.detail}; it stays handing-over (the REPLY section starts with ACCEPTED or DECLINED)", file=sys.stderr)
    elif v.kind == "unknown":
        print(f"fabric-jobs: {job['id']}: handover not settled, {v.detail}", file=sys.stderr)


def settle_all() -> None:
    """Settle every handing-over job of this list that its answer or its expiry decides. Never raises: a job that cannot be settled
    now (a changed list, an unreadable journal) is said and left as it is, and the listing that called goes on."""
    try:
        doc = identity.read_jobs()
    except SystemExit:
        return
    for job in doc["jobs"]:
        if isinstance(job, dict) and job.get("state") == "handing-over":
            try:
                _settle_one(job)
            except Refused as e:
                print(f"fabric-jobs: {job.get('id')}: handover not settled: {e}", file=sys.stderr)
            except Exception as e:  # noqa: BLE001 — one job's failure never stops the listing or the switch that settles
                print(f"fabric-jobs: {job.get('id')}: handover not settled: {type(e).__name__}: {e}"[:240], file=sys.stderr)
