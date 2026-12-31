"""tools/fabric/last_session.py — the account's last session, and whether it was interrupted: decided once for the launcher
and for fabric-resume (ADR-009 §5 rule 4, A 2026-12-27, j1680).

The launcher (launcher/session.py interrupted_resume) resumes the last session on a launch with no resume flag when this says
"interrupted", and `fabric-resume` (resume.py plan) takes the session id it resumes from the same reading, so the two cannot
name different sessions. It is standard library only; the launcher loads it by path, as the code it runs (a fixture fabric on
sys.path cannot answer for it), and fabric-resume imports it from its own directory.

What an interrupted session leaves, read back on Claude Code 2.1.332 (2026-12-27, docs/live-checks/):

    /exit             SessionEnd, reason "prompt_input_exit"; the hook removes the session's entry.
    SIGTERM, hangup   SessionEnd runs, reason "other"; the hook keeps the entry (hooks/session-state.py ENDED_CLEAN), so a
                      reboot, which stops claude with SIGTERM, is not read as clean.
    SIGKILL           no SessionEnd; the entry stays, as it always did.

So the rule is the entry's: **the last session, the binding's `session`, has an entry in session-state.json whose process is
gone** — and not a restart marker that says fabric-fresh ended it on purpose. An entry whose process is alive is a session
running, never an interrupted one; no entry is a clean exit; an entry that names no process, or a file that cannot be read, is
unknown, and unknown is never "interrupted": the launch starts fresh, as it did before this rule, and says why. An
interrupted session whose entry named no pid leaves no entry (the hook drops it) and reads as a clean end.

The record must be read before the new session starts: its SessionStart hook rewrites the binding's `session` and prunes the dead
entries of session-state.json.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from typing import NamedTuple

# The harness's session id; tools/fabric/control/sessions.py SESSION_ID is the same pattern. Anything else in a binding is no
# session, never a path. Matched whole (fullmatch): `$` would take a trailing newline, and a session id is a path component.
SESSION_RE = re.compile(r"[A-Za-z0-9-]{8,64}")

SESSIONS_FILE = "session-state.json"
RESTART_FILE = "restart.json"


def as_int(v: object) -> object:
    """JSON's numbers as sessions.mjs reads them: 12.0 is an integer."""
    return int(v) if isinstance(v, float) and v.is_integer() else v


def records_process(pid: object) -> bool:
    pid = as_int(pid)
    return isinstance(pid, int) and not isinstance(pid, bool)


def alive(pid: object, start: object, proc: str = "/proc") -> bool:
    """sessions.mjs's alive() for an entry that records a process: alive
    while /proc has it with the recorded start time (field 22), which tells
    a reused pid apart."""
    pid, start = as_int(pid), as_int(start)
    try:
        with open(f"{proc}/{pid}/stat", encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
    except OSError:
        return False
    fields = raw[raw.rfind(")") + 2:].split(" ")
    if not isinstance(start, int) or isinstance(start, bool):
        return True
    return len(fields) > 19 and fields[19] == str(start)


# A NamedTuple, not a dataclass: the launcher loads this file by path without registering it in sys.modules, where a dataclass
# under `from __future__ import annotations` fails resolving its own module.
class Last(NamedTuple):
    """`session` is the binding's session id, "" when it names none; `interrupted` says it ended without a clean exit; `why`
    is the clause that tells a person what was read; `unknown` says the record could not tell (an unreadable or misshapen
    file, an entry that names no process), which a launch says and a clean exit, which it does not, is not."""
    session: str
    interrupted: bool
    why: str
    unknown: bool = False


def _json(path: str) -> tuple[object, str]:
    """(document, ""), or (None, "") for a file that is not there, or (None, the reason) for one that is and cannot be read."""
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh), ""
    except FileNotFoundError:
        return None, ""
    except (OSError, ValueError, RecursionError) as exc:
        return None, str(exc) or type(exc).__name__


def read(session: object, state_dir: str, proc: str = "/proc") -> Last:
    """The last session of the account whose state directory this is, and whether it was interrupted. `session` is the binding's
    (identity.binding_record(...).session: the binding is identity.py's to read, ADR-067 rule 1), which a caller that
    cannot read it passes as None."""
    if not isinstance(session, str) or not SESSION_RE.fullmatch(session):
        return Last("", False, "the binding records no session")
    sessions, broken = _json(os.path.join(state_dir, SESSIONS_FILE))
    if broken:
        return Last(session, False, f"{SESSIONS_FILE} cannot be read ({broken}), so how session {session} ended is unknown", True)
    if sessions is None:
        return Last(session, False, f"no {SESSIONS_FILE}: session {session} ended cleanly or was never recorded")
    entries = sessions.get("sessions") if isinstance(sessions, dict) else None
    if not isinstance(entries, dict):
        # The hook writes {"sessions": {…}} and nothing else: another shape is unknown, never "no entry".
        return Last(session, False, f"{SESSIONS_FILE} is not the session-state hook's shape, so how session {session} ended is unknown", True)
    entry = entries.get(session)
    if entry is None:
        return Last(session, False, f"session {session} has no entry in {SESSIONS_FILE}: it ended cleanly")
    if not isinstance(entry, dict) or not records_process(entry.get("pid")):
        return Last(session, False, f"session {session}'s entry names no process, so whether it ended is unknown", True)
    if alive(entry.get("pid"), entry.get("start"), proc):
        return Last(session, False, f"session {session} is still running (process {as_int(entry['pid'])})")
    marker, _ = _json(os.path.join(state_dir, RESTART_FILE))
    # A marker naming another session is the launcher's kept start for that one (kept_fresh), not an end of this session by fabric-fresh.
    if isinstance(marker, dict) and marker.get("fresh") and marker.get("session") in (None, session):
        # bin/fabric-fresh stopped the session on purpose and its launcher died before it read the marker (it removes the
        # marker once read): the session finished its job, and resuming it would reopen exactly that conversation.
        return Last(session, False, f"session {session} was ended by fabric-fresh ({RESTART_FILE} says fresh)")
    ended = entry.get("ended")
    how = f"its SessionEnd said {ended!r}" if isinstance(ended, str) and ended else "it sent no SessionEnd"
    return Last(session, True, f"session {session} ended without a clean exit (process {as_int(entry['pid'])} is gone; {how})")


def kept_fresh(session: object, state_dir: str) -> dict | None:
    """The fresh start the launcher kept for this session (launch.py keep_fresh_intent), or None. The marker names the session
    it ended: fabric-fresh's own marker names none and is read by the launcher that is alive for it, and a marker for another
    session is stale. `read` above answers "interrupted" for the same file; this answers what to start instead."""
    if not isinstance(session, str) or not SESSION_RE.fullmatch(session):
        return None
    marker, _ = _json(os.path.join(state_dir, RESTART_FILE))
    if isinstance(marker, dict) and marker.get("fresh") is True and marker.get("session") == session:
        return marker
    return None


# jobsparts' ids are j<number>. A job or note read from restart.json reaches a jobs.py command line, an environment value
# and a terminal: a NUL byte is a ValueError the launcher does not catch, and a C0, C1 or DEL byte is a control sequence.
_JOB_ID = re.compile(r"(j[0-9]{1,9})?")


def fresh_fields(marker: dict) -> tuple[str, str]:
    """(job, note) of a fresh marker as the launcher passes them on: no ':' in the job, the note's whitespace collapsed and cut.
    One reading for the launcher and for fabric-resume, so the line the second says is what the first does."""
    job = str(marker.get("job") or "").replace(":", "")
    note = " ".join(str(marker.get("note") or "").split())[:300]
    return job, note


def fresh_text_ok(job: str, note: str) -> bool:
    # Cs: a lone surrogate decodes from JSON and cannot be encoded into an environment value, which raises where nobody catches it.
    return _JOB_ID.fullmatch(job) is not None and not any(unicodedata.category(c) in ("Cc", "Cs") for c in note)
