"""tools/fabric/jobsparts/handover.py — a job being handed over: what the journal says of the taker's answer, and the needs of the
three rows that make it (agent-fabric ADR-037 rule 14: R11 hand, R12 and R13 the handover's settling). A part of
tools/fabric/jobs.py, whose docstring is the contract.

A handing-over job stays on the giver's list with `handover` = {request, to, since, expires}: the REQUEST's MESSAGE-ID, the taker's
<host>/<login>, when it was handed and the UTC time after which the wait is over. It leaves the list only on the taker's word.

THE VERDICT, read of this login's own journal (the one reader's door, episodic.open_readonly):
  accepted  a REPLY that answers the REQUEST, from the taker, whose REPLY section starts with the word ACCEPTED
  declined  the same with DECLINED
  expired   no verdict, and the stored `expires` is not after now()
  unclear   the taker answered, with neither word, and the time is not up: said once, the job stays handing-over (a guessed
            verdict from free text is the silent default this must not have); past the expiry it is expired
  waiting   none of those
  unknown   the journal, the stored record or the clock could not be read: never settles, in either direction
The first verdict in the journal's order is final: a later opposite REPLY is ignored.

WHOSE WORD. The row's `sender` must equal the taker's address AND `sender_verified` must be 1, which only a carrier in process
writes (episodic.inbound: the roster's address). A sender that is only the content's FROM is a claim, and a REPLY from anyone else is
no answer of the taker's. A taker's job record is deliberately not read: intake queues one on delivery, before anyone accepted,
so it proves delivery only. A bare delivery is not acceptance.

The words ACCEPTED and DECLINED are a convention (GZCoord SEMANTICS.md), not a grammar change; `fabric-jobs accept|decline` write them.
"""
from __future__ import annotations

import os
import re
import sqlite3
from typing import NamedTuple

from fabric_jobs import blockers as bl
from fabric_jobs.base import FABRIC_ROOT, MESSAGE_ID, Refused, _load

DEFAULT_HOURS = 48
ADDRESS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[a-z0-9][a-z0-9_-]{0,63}", re.ASCII)
_SECTION = re.compile(r"^REPLY:[ \t]*", re.MULTILINE)
VERDICT = re.compile(r"(ACCEPTED|DECLINED)(?![A-Za-z0-9_])", re.ASCII)
_FIELDS = ("request", "to", "since", "expires")


class Verdict(NamedTuple):
    kind: str                  # accepted, declined, expired, unclear, waiting or unknown
    detail: str
    reply: str | None = None   # the answering message's id, where there is one


def _episodic():
    return _load("fabric_episodic", os.path.join(FABRIC_ROOT, "tools", "fabric", "episodic.py"))


def stored(job: dict) -> dict | None:
    """The job's `handover` when every field is of the shape the writer gave it, else None: a hand-edited or damaged record is unknown."""
    h = job.get("handover")
    if not isinstance(h, dict) or any(not isinstance(h.get(k), str) for k in _FIELDS):
        return None
    if not MESSAGE_ID.fullmatch(h["request"]) or not ADDRESS.fullmatch(h["to"]) or bl.clock_epoch(f"clock:{h['expires']}") is None:
        return None
    return h


def verb_of(content: str) -> str | None:
    """ACCEPTED or DECLINED when the message's REPLY section starts with it, else None."""
    body = content.replace("\r\n", "\n").partition("\n\n")[2]
    m = _SECTION.search(body)
    v = VERDICT.match(body[m.end():].lstrip()) if m else None
    return v.group(1) if v else None


def verdict(job: dict) -> Verdict:
    h = stored(job)
    if h is None:
        return Verdict("unknown", f"{job.get('id')} holds no readable handover record")
    try:
        episodic = _episodic()
        path = episodic.db_path()
        # `hand` needed the REQUEST in this journal, so a journal that is gone now is unreadable, not a taker that said nothing.
        conn = episodic.open_readonly(path)
        try:
            rows = conn.execute("SELECT message_id, content, type, sender, sender_verified FROM episodes WHERE direction='inbound' "
                                "AND lower(in_reply_to)=? ORDER BY happened_at, recorded_at, id", (h["request"],)).fetchall()
        finally:
            conn.close()
    except Exception as e:  # noqa: BLE001 — an unreadable journal is unknown, never a traceback in a listing
        return Verdict("unknown", f"journal: {e}"[:160])
    unclear = None
    for mid, content, kind, sender, verified in rows:
        if str(kind).upper() != "REPLY" or sender != h["to"] or verified != 1:
            continue
        word = verb_of(str(content or ""))
        if word:
            return Verdict("accepted" if word == "ACCEPTED" else "declined", f"{word} in {mid}", str(mid))
        unclear = unclear or str(mid)
    # The expiry is read before the unclear answer is let to hold the job: an answer that is no verdict must not switch the clock
    # off, or the job stays handing-over for good with no verb that takes it out.
    left = bl.clock_epoch(f"clock:{h['expires']}") - bl.now()
    if left <= 0:
        return Verdict("expired", f"no verdict by {h['expires']}" + (f" ({h['to']} answered without one in {unclear})" if unclear else ""))
    if unclear:
        return Verdict("unclear", f"{h['to']} answered without a verdict ({unclear})", unclear)
    return Verdict("waiting", f"no answer yet, until {h['expires']}")


# ── the needs ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _request_sent_to_taker(job: dict, fields: dict, who: str) -> list[str]:
    h = fields.get("handover")
    if not isinstance(h, dict) or not MESSAGE_ID.fullmatch(str(h.get("request"))) or not ADDRESS.fullmatch(str(h.get("to"))):
        raise Refused(f"{job['id']}: a handover names the REQUEST (a MESSAGE-ID) and the taker (<host>/<login>)")
    episodic = _episodic()
    try:
        conn = episodic.open_readonly(episodic.db_path())
        try:
            rows = conn.execute("SELECT content FROM episodes WHERE direction='outbound' AND state='accepted' AND lower(message_id)=?",
                                (h["request"],)).fetchall()
        finally:
            conn.close()
    except (episodic.JournalError, sqlite3.Error, OSError) as e:
        raise Refused(f"cannot tell whether REQUEST {h['request']} was sent to {h['to']}: journal: {e}"[:200]) from None
    for (content,) in rows:
        try:
            kind, meta = episodic.parse_header(str(content))
        except episodic.JournalError:
            continue
        if kind == "REQUEST" and meta.get("TO") == h["to"]:
            return [f"REQUEST {h['request']} sent to {h['to']}"]
    raise Refused(f"{job['id']}: this login's journal holds no REQUEST {h['request']} that it sent to {h['to']} and the carrier accepted "
                  "(send the REQUEST first; the job is handed over only to the one it was sent to)")


def _taker_accepted(job: dict, fields: dict, who: str) -> list[str]:
    v = verdict(job)
    if v.kind != "accepted":
        raise Refused(f"{job['id']}: the taker has not accepted ({v.kind}: {v.detail})")
    return [v.detail]


def _taker_declined_or_expired(job: dict, fields: dict, who: str) -> list[str]:
    v = verdict(job)
    if v.kind not in ("declined", "expired"):
        raise Refused(f"{job['id']}: the taker has not declined and the handover has not expired ({v.kind}: {v.detail})")
    return [v.detail]


NEEDS = {"request_sent_to_taker": _request_sent_to_taker, "taker_accepted": _taker_accepted,
         "taker_declined_or_expired": _taker_declined_or_expired}
