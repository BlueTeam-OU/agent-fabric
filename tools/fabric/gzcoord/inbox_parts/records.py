"""tools/fabric/gzcoord/inbox_parts/records.py — the records read: replay, history.
A part of tools/fabric/gzcoord/inbox.py, whose docstring is the contract."""
from __future__ import annotations

import os
import re
import sqlite3
import sys
from typing import Any
from .. import gzmsg
from .. import i18n
from .. import jsvalues as js
from ..gzmsg import en
from .tokens import for_me


def _records(page: Any) -> Any:
    """page.messages ?? page — the relay's page, or a bare list."""
    if isinstance(page, dict) and not js.nullish(page.get("messages", js.UNDEFINED)):
        return page["messages"]
    return page


def _when(rec: dict) -> Any:
    return js.coalesce(js.get(rec, "timestamp"), js.get(rec, "ts"), "")


def one_line(msg: dict, t: i18n.Printer | None = None) -> str:
    """The addressing half is the WIRE's vocabulary — TO, TO-ROLE,
    broadcast, the type — matched by name across locales and never
    translated; only the missing-id placeholder is."""
    t = t or en()
    m = msg["metadata"]
    to = f"TO {m['TO']}" if m.get("TO") else f"TO-ROLE {m['TO-ROLE']}" if m.get("TO-ROLE") else "broadcast"
    line = f"{m['MESSAGE-ID'] if 'MESSAGE-ID' in m else t('inbox.no-id')}  {msg['type']}  {to}  {m.get('SUBJECT', '')}"
    return re.sub(f"[{js.JS_SPACE}]+$", "", line)


def _parse_quiet(text: Any) -> dict | None:
    try:
        return gzmsg.parse(gzmsg.normalize(text))
    except (gzmsg.NotGzcoord, AttributeError, TypeError):
        return None


def replay(page: Any, channel: str, which: str, me: dict, t: i18n.Printer | None = None,
           as_json: bool = False, from_journal: bool = False) -> int:
    """Re-read one message already past this session's cursor — the case a
    read was piped through something that dropped the body. The recent
    history, no consumer id, so no cursor moves; the body only when it is
    addressed here: SPEC §17 does not stop applying because it is a replay.
    By relay seq, or by the MESSAGE-ID inside the body (the relay's own id
    is a transport detail nobody quotes). `page` is that history, read by the caller."""
    t = t or en()
    lst = _records(page)

    def mid_of(r: dict) -> Any:
        m = _parse_quiet(r.get("content"))
        return m["metadata"].get("MESSAGE-ID") if m else None

    rec = next((r for r in lst if js.string(js.get(r, "seq")) == js.string(which) or r.get("id") == which
                or mid_of(r) == which), None)
    if rec is None:
        print(t("replay.no-message", {"which": which, "n": len(lst), "channel": channel}), file=sys.stderr)
        return 1
    text = gzmsg.normalize(rec["content"])
    when = _when(rec)
    try:
        msg = gzmsg.parse(text)
    except gzmsg.NotGzcoord:
        msg = None
    if as_json:
        addressed = bool(msg and for_me(msg, me))
        # The relay's record is a claim (ADR-064 rule 9): never verified, whatever fields the record carries. Only a page the
        # caller says is the journal's (`from_journal`, the carrier's `newest`) carries what the carrier verified.
        print(js.stringify({"addressed": addressed, "seq": rec.get("seq"), "sender": rec.get("sender"), "when": when,
                            "type": msg["type"], "metadata": msg["metadata"], "text": text,
                            "carrier": rec.get("carrier") if from_journal else RELAY_CARRIER,
                            "sender_verified": rec.get("sender_verified") is True if from_journal else False}
                           if addressed else {"addressed": addressed, "seq": rec.get("seq")}))
        return 0 if addressed else 2
    if not msg or not for_me(msg, me):
        print(t("replay.not-addressed", {"seq": js.get(rec, "seq"), "sender": js.get(rec, "sender"), "when": when,
                                         "address": me["address"]}))
        if msg:
            print(f"  {one_line(msg, t)}")
        return 2
    print(t("replay.title", {"seq": js.get(rec, "seq"), "sender": js.get(rec, "sender"), "when": when}))
    print("```text")
    print(text[:-1] if text.endswith("\n") else text)
    print("```")
    return 0


# What replay says of a record the relay (not a journal row) supplied. episodic.DEFAULT_CARRIER is the journal's
# name for it; kept in step by tests/test_gzcoord_journal_replay.py.
RELAY_CARRIER = "claude-bridge"

# gzcoord-send's MESSAGE-ID: a UUIDv7. Anything else given to --replay is a relay seq (or a relay's own id), which only the
# relay can answer.
MESSAGE_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.ASCII)


class JournalUnreadable(Exception):
    """The journal exists and could not be read (a foreign owner, a newer schema, a locked or damaged file). Never an
    absent row: an unreadable journal is not "the message is not there"."""


def _journal_select(ep: Any, sql: str, params: tuple) -> list:
    """Rows of one SELECT on the journal, read through episodic.open_readonly: no write lock, no migration, no row written.
    No journal file yet is no rows; every other failure is JournalUnreadable, said and never read as an absent message."""
    try:
        present = os.path.exists(ep.db_path())
    except (OSError, ValueError, ep.JournalError) as e:
        raise JournalUnreadable(f"where the journal is could not be found: {e}") from None
    if not present:
        return []
    try:
        conn = ep.open_readonly()
        try:
            conn.row_factory = sqlite3.Row
            cols = {r[1] for r in conn.execute("PRAGMA table_info(episodes)")}
            # A journal older than schema 3 has no sender_verified (a reader migrates nothing): every sender there is a claim.
            return conn.execute(sql.replace("{verified}", "sender_verified" if "sender_verified" in cols
                                            else "NULL AS sender_verified"), params).fetchall()
        finally:
            conn.close()
    except (ep.JournalError, sqlite3.Error) as e:
        raise JournalUnreadable(str(e)) from None


def _typed(row: sqlite3.Row) -> sqlite3.Row:
    """SQLite stores any value in any column: a row whose content is not text or whose carrier_seq is not an integer is a
    damaged journal, said as one."""
    if (not isinstance(row["content"], str) or not isinstance(row["happened_at"], str)
            or not (row["sender"] is None or isinstance(row["sender"], str))
            or not (row["carrier_seq"] is None or type(row["carrier_seq"]) is int)):
        raise JournalUnreadable(f"an episode row ({row['message_id']}) holds a value of the wrong type")
    return row


def journal_record(ep: Any, which: str) -> dict | None:
    """The journal's row for a MESSAGE-ID as the relay's record shape plus what the journal knows of it, or None when the
    journal holds none. An inbound row wins over an outbound one (a message to oneself has both); an outbound row that
    never left (state failed) is not a message anyone holds. `carrier` is the carrier that FIRST carried the row, never
    the verifier of its sender (a verified copy leaves it as it was), and None where the journal has none (a send still
    pending)."""
    rows = _journal_select(ep, "SELECT content, sender, happened_at, carrier, carrier_seq, state, direction, message_id, "
                           "{verified} FROM episodes WHERE message_id=? AND NOT (direction='outbound' AND state='failed') "
                           "ORDER BY direction='inbound' DESC, recorded_at DESC LIMIT 1", (which,))
    if not rows:
        return None
    row = _typed(rows[0])
    return {"seq": row["carrier_seq"], "sender": row["sender"], "timestamp": row["happened_at"], "content": row["content"],
            "carrier": row["carrier"], "sender_verified": bool(row["sender_verified"]), "journal": True,
            "state": row["state"], "direction": row["direction"]}


def journal_newest(ep: Any, limit: int) -> list[dict]:
    """The carrier's record of the channel, as `Primary.newest` answers it: the newest `limit` rows this account's journal
    holds, received and sent, oldest first, in the relay's record shape (`id` is the MESSAGE-ID, `seq` the carrier's seq
    or None). A send that never left (state failed) is no message anyone holds. Nobody holds the whole channel: this is
    what this account sent and what was addressed to it."""
    rows = _journal_select(ep, "SELECT content, sender, happened_at, carrier, carrier_seq, message_id, {verified} FROM episodes "
                           "WHERE NOT (direction='outbound' AND state='failed') ORDER BY happened_at DESC, recorded_at DESC "
                           "LIMIT ?", (limit,))
    return [{"id": r["message_id"], "seq": r["carrier_seq"], "sender": r["sender"], "timestamp": r["happened_at"],
             "content": r["content"], "carrier": r["carrier"], "sender_verified": bool(r["sender_verified"])}
            for r in (_typed(r) for r in reversed(rows))]


def replay_journal_row(rec: dict, me: dict, t: i18n.Printer | None = None, as_json: bool = False) -> int:
    """replay() for a journal row. The lines around the message are the journal's own, untranslated, as the held-page
    lines are: the dictionaries' replay.* keys say "relay seq", which a carrier row is not."""
    text = gzmsg.normalize(rec["content"])
    when = _when(rec)
    try:
        msg = gzmsg.parse(text)
    except gzmsg.NotGzcoord:
        msg = None
    addressed = bool(msg and for_me(msg, me))
    if as_json:
        print(js.stringify({"addressed": addressed, "seq": rec["seq"], "sender": rec["sender"], "when": when,
                            "type": msg["type"], "metadata": msg["metadata"], "text": text,
                            "carrier": rec["carrier"], "sender_verified": rec["sender_verified"], "state": rec["state"]}
                           if addressed else {"addressed": addressed, "seq": rec["seq"]}))
        return 0 if addressed else 2
    # The two facts apart: whether a carrier verified the sender, and which carrier first carried the row.
    who = (f"{rec['sender']} (sender {'verified by a carrier' if rec['sender_verified'] else 'claimed, not verified'}; "
           f"first carried by {rec['carrier'] if rec['carrier'] is not None else 'no carrier yet'})")
    pending = " [pending: the send's outcome is unknown]" if rec["direction"] == "outbound" and rec["state"] == "pending" else ""
    if not addressed:
        print(f"journal row, from {who}, {when} — not addressed to {me['address']}; body not shown (SPEC §17)")
        if msg:
            print(f"  {one_line(msg, t)}")
        return 2
    print(f"--- journal row, from {who}, {when}{pending} (replay; cursor unchanged)")
    print("```text")
    print(text[:-1] if text.endswith("\n") else text)
    print("```")
    return 0


def _journal_lines(rows: list, from_seq: float | None, me: dict, t: i18n.Printer | None) -> list[str]:
    lines = []
    for row in reversed(rows):
        seq, when, sender = _typed(row)["carrier_seq"], row["happened_at"], row["sender"]
        if from_seq is not None and (seq is None or seq < from_seq):
            continue
        msg = _parse_quiet(row["content"])
        if msg is None or not for_me(msg, me):
            continue
        lines.append(f"  {'-' if seq is None else seq}  {when}  {sender}  {one_line(msg, t)}")
    return lines


# The newest rows --history reads: the journal holds more, and this is what one listing shows.
HISTORY_WINDOW = 500

_HISTORY_SQL = ("SELECT carrier_seq, happened_at, sender, content, message_id, carrier FROM episodes WHERE direction='inbound' "
                "ORDER BY happened_at DESC, recorded_at DESC LIMIT ?")


def history_journal(ep: Any, from_seq: float | None, me: dict, t: i18n.Printer | None = None) -> int:
    """--history: what this account's journal kept as received, newest HISTORY_WINDOW, the ones addressed here. `from_seq`
    filters on the carrier's seq, so a row that has none is listed only without it."""
    rows = _journal_select(ep, _HISTORY_SQL, (HISTORY_WINDOW,))
    lines = _journal_lines(rows, from_seq, me, t)
    print(f"gzcoord history for {me['address']}: {len(lines)} addressed to you in your journal's last {len(rows)} received"
          " (the cursor does not move)")
    for line in lines:
        print(line)
    if lines:
        print("the whole message: gzcoord-inbox --replay <message-id>")
    return 0


# The name on PATH, never a path through an expansion: a session told to
# run it is not asked for approval (runtime/claude-code/commands.json).
REPLAY_CMD = "gzcoord-inbox --replay"
