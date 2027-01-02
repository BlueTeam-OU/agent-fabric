"""tools/fabric/gzcoord/inbox.py — GZCoord's inbox: what the carrier holds for
THIS session, delivered the way SPEC §17 says a recipient receives — a
body read only when it is addressed to it. Ported from
communication/gzcoord/scripts/inbox.mjs (agent-fabric ADR-040 §7, Wave
7); that path is now a shim that runs this.

CONTRACT, frozen from the Node:
  argv      (none)              drain: one cursor page, return at once
            --follow            the watch: block for the life of the
                                session, print each delivery as it lands,
                                never return on a quiet spell
            --until-delivery    the watch a session arms as a background
                                command (Bash run_in_background, 2 h
                                cap): block silently through quiet spells
                                and other people's traffic, print the
                                first delivery addressed here exactly as
                                --follow would, and exit 0 so the harness
                                wakes the session once per delivery; the
                                session reads it and runs this again. A
                                held inbox is waited out as in --follow.
                                Whatever ends it other than a delivery,
                                the harness's timeout, a second watch's
                                refusal, the --deadline quiet exit or the
                                session-ended exit (below) is an exit other than 0 with its reason on STDOUT (a
                                background command's output reaches the
                                session only at exit): 7 an internal
                                error or GZCOORD_JOURNAL=off (a receive
                                the carrier does not run without). The
                                carrier never gives up the watch: it is
                                retried to the deadline. The session runs it again only
                                after exit 0 or its own timeout, except
                                the exit 0 below that is a refusal and
                                not a delivery: its line says not to.
                                One watch per login: --follow and
                                --until-delivery hold an exclusive flock
                                (inbox_parts/watchlock.py) for the
                                process's life; a second one prints one
                                line naming the first's pid and start on
                                STDOUT and exits 0. Every other mode
                                takes no lock.
                                A watch ends with its session
                                (inbox_parts/session.py): it records, at
                                start, the process it serves (its nearest
                                `claude` ancestor, else its parent) and,
                                once a second while it waits, ends when
                                that process is gone or its own parent
                                changed, printing `gzcoord-inbox: the
                                session this watch served (pid N) has
                                ended; the watch ends with it` on STDOUT
                                and exiting 0; what a slice had fetched
                                and not shown is unacknowledged, shown to
                                the next watch. The lock file holds, after
                                its pid and start time, that session's pid,
                                start time and kind. A watch that loses the
                                lock to a holder whose session is gone
                                (recorded session dead, or, for a file of
                                two lines from an older watch, a holder
                                hanging from init or systemd --user through
                                shells only) ends it with SIGTERM — by the
                                pid /proc/locks gives for the flock, after
                                checking through /proc that it is this
                                login's gzcoord-inbox watch — waits up to
                                5 s for the flock, names both pids on
                                STDERR and takes over; a holder whose
                                session is alive is refused as above.
                                --replace (with --until-delivery or
                                --follow): when the lock is held by a
                                gzcoord-inbox watch of this uid that the
                                lock file names and that serves THIS
                                session (same session pid, start time
                                and kind), or serves no live session
                                (its session has ended, it is detached,
                                or an older file recorded none and it
                                hangs from init or systemd), end it
                                with SIGTERM by its pid, wait up to 5 s
                                for the flock, name both pids on STDERR
                                and take its place: how a session undoes
                                a watch it armed by hand. Any other
                                holder (another live session's, another
                                user's, one the file does not name, a
                                session recorded without a start time or
                                with lines this code does not know, an
                                older file's holder under a live parent)
                                is refused with one line on STDOUT naming
                                it, exit 0, nothing signalled; --replace
                                without a watch flag, or with --replay,
                                --history or --held, is a usage line,
                                exit 1 (on STDOUT when --until-delivery
                                is given, else STDERR).
                                --deadline S (default 6900, under the
                                harness's 2 h cap, which kills the watch
                                and can leave an orphan that blocks the
                                next arm): a watch that has delivered
                                nothing after S seconds prints exactly
                                `gzcoord inbox: quiet for <N> min,
                                nothing delivered; run the watch again`
                                on STDOUT (after the carrier's own line
                                naming the failure, when a carrier primary
                                is still not answering), releases its lock and exits 0.
                                Only with --until-delivery; a bad value
                                is a usage line, exit 1 (STDOUT with
                                --until-delivery, else STDERR).
            --wait [S]          block up to S seconds (Number(S), else
                                1800) and return the moment a message
                                addressed here lands. (--keyword is
                                retired: a carrier lists only what is
                                addressed here, so no message passes to
                                match; the flag is refused, exit 1)
            --replay <message-id> [--json]
                                re-read ONE message from this account's
                                journal (the carrier keeps no past of its
                                own); a body not addressed here is not
                                shown; one the journal does not hold, or a
                                reference that is no MESSAGE-ID, is one
                                line and exit 1. --json: one object
                                (addressed, seq, sender, when, type,
                                metadata, text, carrier, sender_verified,
                                and for a journal row state)
            --history           one line per message addressed here, from
                                the journal; bodies stay with --replay;
                                the cursor does not move. A number after it
                                keeps the rows with a carrier seq at or
                                above it, which only a retired carrier set
            --held              is this account's inbox held (planning)?
  env       no relay setting, token or transport mode is read (W15 of the
            transport cutover plan). AGENT_FABRIC_ROOT, AGENT_FABRIC_STATE_DIR,
            AGENT_FABRIC_HOLD_DIR, GZCOORD_JOURNAL=off,
            GZCOORD_TEST_BUS_ANY=1, XDG_RUNTIME_DIR, HOME,
            GZCOORD_DEFAULT_LOCALE_ONLY
  stdout    deliveries (below one, a `queued as jN: <title>` line for each
            REQUEST to this login it put on the job list, and a line for each
            job an answering REPLY or DECISION concerns, intake.py), the
            drain's listing, replay/history output, the
            watch's carrier-down/back lines, the
            journal's held-messages line (--follow) and, under GZCOORD_JOURNAL=off,
            one bypass warning per page. --follow runs under a Monitor,
            which turns each line into a notification as it is printed, so
            its carrier-down/back lines are stdout. --until-delivery runs
            under a background Bash, whose output reaches the session once,
            at exit: it prints the one delivery (or, on exit 7, the
            reason) and no carrier-down/back lines (a carrier still silent at the
            deadline adds one line, the failure, before the quiet line).
            A watch whose engine checkout changed since it started (an upgrade), given a
            REQUEST to queue, shows and acknowledges nothing: it prints ENGINE_MOVED and exits 0
            (run it again), and the next watch delivers the page and queues it with the new code.
                        a second watch's refusal line (watchlock.py), the --deadline
            quiet line and the session-ended line, which exit 0 without
            being a delivery.
  stderr    every start-up and refusal line (under --until-delivery, the
            refusals that end it go to stdout instead); the hold's
            held/released
  exit      0 drained, delivered, a second watch refused (one per login), --until-delivery quiet to its
            --deadline, a watch whose session ended, a watch that held a REQUEST back for a moved engine (run it again), nothing for you, a carrier that does not
            answer on a drain or wait;
            1 a usage line, replay of no such message, an unreadable
            journal, the --held "not held", the retired --keyword; 2 replay not addressed (--json too);
            8 --until-delivery showed a REQUEST it could not put on the job list (stdout names it and the
            `fabric-jobs add --request` that queues it, or, for a REQUEST whose MESSAGE-ID is no id,
            says to add it by title; the delivery was acknowledged);
            7
            --until-delivery's last resort. Anything unforeseen is
            `gzcoord inbox: <why>`, exit 0 for every mode but
            --until-delivery (7): the whole contract of a session start is
            one line and exit 0.

THE SHOWN LEDGER (agent-fabric ADR-064, CARRIER-CONTRACT.md):
what a session sees is decided by `<state>/agents/<login>/gzcoord-shown.jsonl`
(carrier/ledger.py): a message shown is not shown again, even when the carrier lists it again. A showing that died between its two
ledger lines is shown once more, flagged "may repeat". The arrivals the carrier journaled
come in the watch's page, titled from the roster's address. The watch log (gzcoord-watch.jsonl) gets a line when a --follow or --until-delivery watch starts and one when it
ends, with the reason (delivery, quiet, session-ended, engine-moved, not-queued); a watch killed from outside writes no end line. A ledger that cannot be opened is
said on stderr and the carrier's messages wait: they are never shown without it.

The rest of the Node's header — the modes, the hold, the addressee rule —
is kept where each applies: below, or in the part that holds it
(inbox_parts/). A watch is one consumer per address, run once per session
(under a Monitor for --follow, a background Bash for --until-delivery).
Never blocks a session start: carrier down, no catalogue — each is
one line on stderr and exit 0.

THE JOURNAL (ADR-041 rule 4), in this process now: a page's messages
addressed to this session are kept in its own journal before the page is
acknowledged; one the journal cannot take is neither acknowledged nor
shown. The Node ran episodic.py as a process per page, and that crossing
is where the journal's edge cases kept appearing (#78, #84, #88) — the
reason Wave 7 moved this file. The order is the protocol's and is kept.
GZCOORD_JOURNAL=off skips the journal, never the record: each of those
messages gets a line in journal-bypass.jsonl (gzcoord/bypass.py) before it
is shown or acknowledged, and a line that cannot be written holds the page
as a journal that cannot keep it does. --replay and --history leave no
bypass line, journal on or off: they show what the journal
already holds and acknowledge nothing, and the journal is only read by them
(episodic.open_readonly), in either mode.
"""
from __future__ import annotations

import contextlib
import io
import math
import os
import sys
import threading
import time
from typing import Any, Callable

from .carrier import CARRIER_LABEL, arrivals
from . import bypass, gzmsg, i18n, intake, paths, transport
from .transport import carrier as carrier_transport
from . import jsvalues as js
from .gzmsg import en  # noqa: F401 — send.py calls inbox.en()

# The default dictionary's printer for a caller that passes none: a test,
# another tool. main() resolves the login's once and passes it down.

# Every name the parts define, from here as before: the GZCoord tools and
# tests reach them as inbox.<name>. _episodic, which tests replace, stays
# here with run_episodic and journal_inbound, which call it; it is the one
# name a test can replace here: the parts call one another directly, so
# replacing any other name on inbox changes main() and nothing it calls.
from .inbox_parts.config import CARRIER_ONLY_CHANNEL  # noqa: F401
from .inbox_parts.config import git_toplevel  # noqa: F401
from .inbox_parts.config import inbox_root  # noqa: F401
from .inbox_parts.tokens import identity, for_me  # noqa: F401
from .inbox_parts.records import _when, one_line, _parse_quiet, HISTORY_WINDOW  # noqa: F401
from .inbox_parts.records import MESSAGE_ID, JournalUnreadable, history_journal, journal_record, replay_journal_row  # noqa: F401
from .inbox_parts.records import REPLAY_CMD  # noqa: F401
from .inbox_parts.hold import hold_dir, pid_start, pid_alive, hold_status, HOLD_POLL_MS  # noqa: F401
from .inbox_parts.render import NOTIFICATION_CAP, MAX_FLAG_LINES, _SECTION, cut_at_line  # noqa: F401
from .inbox_parts.render import _drop_final_newline, split_message, render  # noqa: F401
from .inbox_parts.watch import JOURNAL_RETRY_MS, bypass_inbound, wait_loop  # noqa: F401
from .inbox_parts.watchlock import take_or_report  # noqa: F401
from .inbox_parts import session as watch_session


QUIET_LINE = "gzcoord inbox: quiet for {minutes} min, nothing delivered; run the watch again"
DEFAULT_DEADLINE_S = 6900.0
REPLACE_USAGE = "gzcoord inbox: --replace goes with --until-delivery or --follow, and with no --replay, --history or --held"
DEADLINE_USAGE = "gzcoord inbox: --deadline takes a number of seconds above 0 and goes with --until-delivery"


# How long --until-delivery rides out a carrier that does not answer before it says so on stderr; it never exits for it (the
# carrier is a local daemon that comes back by itself) and retries to its --deadline. --follow never gives up either.
UNTIL_DELIVERY_DOWN_S = float(os.environ.get("GZCOORD_UNTIL_DELIVERY_DOWN_S") or 900)
# Seconds between tries while the carrier does not answer. The environment is a seam for tests, which wait for the retry's
# event rather than out a fixed 30 s; a test of the default reads this constant.
RETRY_S = float(os.environ.get("GZCOORD_RETRY_S") or 30)


def _episodic():
    """tools/fabric/episodic.py — its own CLI, run in this process: the
    same exit codes and the same one-line reasons it gave as a process."""
    tools = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import episodic  # noqa: E402 — the sibling module, loaded when a page needs it
    return episodic


def pin_version() -> None:
    """Load, at the watch's start, every module the delivery path imports
    late. A watch outlives `fabric-ctl all upgrade fabric`: a module first
    imported at a delivery is read from the NEW tree by a process whose
    other modules are the OLD one ("module 'jobs' has no attribute
    'deliver_branch'"). Loaded now, the modules a watch imports by name are
    the version it started on, and the next arming runs the new."""
    # A module that will not load must not stop the delivery of messages: the
    # REQUEST that needs it says so (intake), as it did before.
    for load in (_episodic, paths.identity, pin_workingcopy):
        try:
            load()
        except Exception as e:  # noqa: BLE001 — said once, the watch goes on
            print(f"gzcoord-inbox: {load.__name__.strip('_')} did not load at start: {e}", file=sys.stderr)


def pin_workingcopy() -> None:
    """runtime/identity.py execs tools/fabric/workingcopy.py from disk
    whenever its version changes, a loader and not an import, so a REQUEST
    after a pull would run the replaced file against the roots module
    loaded at start. The
    jobs module's identity is the one a delivery resolves through: its
    loader is made to return the file read now."""
    ident = intake._jobs().identity   # also loads jobs.py, the module a REQUEST queues through
    loaded = ident._workingcopy()
    ident._workingcopy = lambda: loaded
    intake.stamp_engine()       # after the pins: the stamp is the engine this process holds, and never stands between it and them


def run_episodic(args: list[str], stdin: str) -> dict:
    """{status, stdout, stderr} of `episodic.py <args>` with stdin, in this
    process. An exception that escapes it is a journal that did not answer;
    an interrupt or an exit is not."""
    out, err = io.StringIO(), io.StringIO()
    saved = sys.stdin
    try:
        sys.stdin = io.StringIO(stdin)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = _episodic().main(args)
    except (KeyboardInterrupt, SystemExit):
        # Read as "journal failed", a forwarded SIGINT left the watch running.
        raise
    except BaseException as e:  # noqa: BLE001 — anything the journal raised is its non-answer
        status, err = 1, io.StringIO(err.getvalue() + f"episodic: {type(e).__name__}: {e}\n")
    finally:
        sys.stdin = saved
    return {"status": status if isinstance(status, int) else 1, "stdout": out.getvalue(), "stderr": err.getvalue()}


def journal_inbound(records: list[dict], who: dict | None, run: Callable[[list[str], str], dict] = run_episodic) -> dict:
    where = [*(["--project", who["project"]] if who and who.get("project") else []),
             *(["--working-copy", who["working_copy"]] if who and who.get("working_copy") else [])]
    lines = [js.stringify({"content": r.get("content"),
                           "seq": js.coalesce(js.get(r, "seq"), None),
                           "ts": js.coalesce(js.get(r, "ts_full"), js.get(r, "timestamp"), js.get(r, "ts"), None)})
             for r in records]
    r = run(["gzcoord-in", *where], "\n".join(lines) + "\n")
    said = [x for x in str(r.get("stderr") or "").strip().split("\n") if x]
    if r.get("status") != 0:
        return {"ok": False, "reason": said[-1] if said else f"episodic: the journal did not answer (exit {r.get('status')})"}
    return {"ok": True, "said": said}


# ── the command ──────────────────────────────────────────────────────

KEYWORD_RETIRED = ("gzcoord inbox: --keyword is retired: a carrier lists only what is addressed to this login, so no message "
                   "passes by to match; it ended a wait with exit 3, which nothing reaches now")


def deadline_arg(argv: list[str]) -> float | None:
    """The --deadline seconds; None when absent. Raises ValueError for a value
    that is not a positive finite number, or one given without --until-delivery."""
    if "--deadline" not in argv:
        return None
    n = js.number(_arg_after(argv, "--deadline"))
    if "--until-delivery" not in argv or not math.isfinite(n) or n <= 0:
        raise ValueError(DEADLINE_USAGE)
    return n


def replace_arg(argv: list[str]) -> bool:
    """Is --replace given? Raises ValueError for it without a watch to replace the holder of."""
    if "--replace" not in argv:
        return False
    if not {"--follow", "--until-delivery"} & set(argv) or {"--replay", "--history", "--held"} & set(argv):
        raise ValueError(REPLACE_USAGE)
    return True


def _arg_after(argv: list[str], flag: str) -> Any:
    i = argv.index(flag) if flag in argv else -1
    return (argv[i + 1] if i + 1 < len(argv) else js.UNDEFINED) if i >= 0 else None


def show_page(res: dict, write: Callable[[], None]) -> None:
    """Write a delivered page to the session while the shown ledger's lock is held
    (wait_loop took it), then record the showing; if the write fails the lock is
    released with the pending lines standing, which is how an interrupted showing is
    found (the message is then shown once more, flagged)."""
    held = res.get("ledger")
    try:
        write()
        # stdout is block-buffered when piped: without this the bytes leave only at exit, after the ledger is
        # finished and the page acknowledged, so a reader that closed early would lose a message already settled.
        sys.stdout.flush()
    except BaseException:
        if held:
            held.release()
        raise
    if held:
        try:
            held.finish()
        except OSError as e:
            print(f"gzcoord: the shown ledger could not be written ({e.strerror or e}); the message may repeat", file=sys.stderr)
    if res.get("ack_later"):
        res["ack_later"]()          # after the lock is released: the carrier's acknowledgement may be a call


def with_queued(shown: str, classified: list[dict], me: dict, failed: list[tuple[str | None, str]] | None = None) -> str:
    """A delivery, and below it a line for each REQUEST to this login it put
    on the job list and for each job an answering REPLY or DECISION concerns (intake.py). After the journal; the carrier's acknowledgement
    follows the showing (show_page): a job the list could not take never makes a message unshown. It is a stderr line and, in the
    delivery itself, a NOT_QUEUED line (and the watch's exit 8, `failed` being how it learns): a stderr line alone reads as handled."""
    failed = failed if failed is not None else []
    lines = intake.queue_received(classified, me, failed=failed) + intake.answered_lines(classified, me)
    lines += [NOT_QUEUED_LINE.format(mid=mid, why=why) if mid else NOT_QUEUED_NO_ID.format(why=why) for mid, why in failed]
    return shown + "".join(f"\n{x}" for x in lines)


# The exit --until-delivery ends with after showing a REQUEST it could not queue: the delivery is on stdout and acknowledged, the job
# is not on the list. Never 0, which a session reads as "delivered, run it again".
EXIT_NOT_QUEUED = 8
NOT_QUEUED_LINE = "gzcoord-inbox: REQUEST {mid} is NOT on your job list ({why}); add it with `fabric-jobs add --request {mid}`, then run the watch again"
# A REQUEST whose MESSAGE-ID is no id cannot be added by `add --request` (it reads the journal by id): the line gives no command
# and carries the sender's text only as the repr intake made of it.
NOT_QUEUED_NO_ID = "gzcoord-inbox: a REQUEST to you is NOT on your job list ({why}); read it as delivered above, add it with `fabric-jobs add -- <title>` if it is work, then run the watch again"
# The watch found the engine checkout changed since it started, with a REQUEST to queue: nothing of the page is shown or acknowledged,
# so the watch run again delivers it and queues it with the new code. Exit 0, the same "run it again" as the quiet line.
ENGINE_MOVED = "gzcoord-inbox: the engine checkout changed since this watch started (an upgrade); a REQUEST to you is held, not shown; run the watch again and it is delivered and queued"

SESSION_ENDED = "gzcoord-inbox: the session this watch served (pid {pid}) has ended; the watch ends with it"


def main(argv: list[str]) -> int:
    wait_given = "--wait" in argv
    follow = "--follow" in argv
    until_delivery = "--until-delivery" in argv
    replay_given = "--replay" in argv
    replay_which = _arg_after(argv, "--replay")
    history_given = "--history" in argv
    history_arg = _arg_after(argv, "--history")
    history_from = js.number(history_arg) if history_given and history_arg is not js.UNDEFINED \
        and not history_arg.startswith("--") else None
    wait_total = 0.0
    if wait_given:
        n = js.number(_arg_after(argv, "--wait"))
        wait_total = n if js.truthy_number(n) else 1800.0
    deadline_s = deadline_arg(argv) or DEFAULT_DEADLINE_S
    # Who this session is (the login) and which project it works in — the
    # second names the project whose catalogue and roster are read, in the
    # project's WORKING COPY.
    who = gzmsg.whoami()
    # From here every line is this login's: English, or the locale its name
    # ends in when that locale has an active dictionary (i18n).
    t = i18n.t_for(who)
    reminder = i18n.locale_reminder(who)
    if replay_given and not replay_which:
        print(t("replay.usage"), file=sys.stderr)
        return 1
    if history_given and history_from is not None and not js.is_integer(history_from):
        print(t("history.usage"), file=sys.stderr)
        return 1
    if "--held" in argv:
        h = hold_status(t=t)
        unknown = t("held.unknown")
        if h["held"]:
            sessions = ", ".join(t("held.session", {"session": x["session_id"] if x["session_id"] is not None else unknown,
                                                    "pid": x["pid"],
                                                    "since": x["since"] if x["since"] is not None else unknown})
                                 for x in h["sessions"])
            print(t("held.held", {"agent": who["agent"], "sessions": sessions}))
        else:
            print(t("held.not-held", {"reason": h["reason"]}))
        return 0 if h["held"] else 1
    root = inbox_root(who)
    channel = CARRIER_ONLY_CHANNEL      # what a delivery's header names where the relay's channel was
    refusal_out = sys.stdout if until_delivery else sys.stderr

    def own_identity() -> dict:
        tax_path = gzmsg.find_taxonomy(root)
        return identity(who, gzmsg.load_taxonomy(tax_path) if tax_path else None)

    def journal_unreadable(e: JournalUnreadable) -> int:
        print(f"gzcoord-inbox: your journal could not be read: {e}", file=sys.stderr)
        return 1

    # --replay is answered from this account's journal: the carrier keeps no past of its own, and the relay's seqs are no longer
    # asked. A message the journal does not hold, or a reference that is not a MESSAGE-ID, is a refusal in one line.
    if replay_which:
        if not MESSAGE_ID.fullmatch(replay_which):
            # Echoed bounded and escaped: the argument may have been copied out of a message body (mode.effective's convention).
            shown = replay_which if len(replay_which) <= 40 and replay_which.isprintable() \
                else replay_which[:40].encode("unicode_escape").decode("ascii") + "..."
            print(f"gzcoord inbox: --replay takes a MESSAGE-ID, and {shown} is not one (a relay seq is no longer read)",
                  file=sys.stderr)
            return 1
        try:
            row = journal_record(_episodic(), replay_which)
        except JournalUnreadable as e:
            return journal_unreadable(e)
        if row is not None:
            return replay_journal_row(row, own_identity(), t, "--json" in argv)
        print(f"gzcoord inbox: no message {replay_which} in your journal", file=sys.stderr)
        return 1

    def history_from_journal() -> int:
        try:
            return history_journal(_episodic(), history_from, own_identity(), t)
        except JournalUnreadable as e:
            return journal_unreadable(e)

    if history_given:
        return history_from_journal()
    tax_path = gzmsg.find_taxonomy(root)
    taxonomy = gzmsg.load_taxonomy(tax_path) if tax_path else None
    me = identity(who, taxonomy)
    if me.get("roleError"):
        print(t("start.error", {"detail": me["roleError"]}), file=sys.stderr)

    # Drain mode spends 1 s on the cursor page and lists everything; wait
    # mode chains slices until a message ADDRESSED TO THIS SESSION lands,
    # passing others' traffic through acknowledged and unprinted.
    def held() -> bool:
        return hold_status(t=t)["held"]

    # Each key literally beside its t(: the i18n suite reads the source for
    # them, and a key built in an expression is one its guard cannot see.
    def on_hold(h: bool) -> None:
        print(t("watch.held") if h else t("watch.hold-released"), file=sys.stderr, flush=True)

    off = bypass.is_off()
    journal = bypass_inbound if off else (lambda recs: journal_inbound(recs, who))
    ep = _episodic()
    try:
        tp = transport.open_transport(me=me, journal_off=off, state_dir=ep.state_dir(), iso_now=ep.now)
    except transport.ModeError as e:      # receiving with GZCOORD_JOURNAL=off
        print(f"gzcoord-inbox: {e}", file=refusal_out)
        return 7
    primary = tp.primary
    cause = {"reason": None}

    def primary_down_line(kind: str) -> str:
        """What the watch says of the carrier being down, gone for good, or back."""
        fix = carrier_transport.fix_line(t, me["address"])
        # Each key literally beside its t(: the i18n suite reads the source for them.
        if kind == "down":
            return t("watch.carrier-down", {"carrier": CARRIER_LABEL, "fix": fix})
        if kind == "gave-up":   # unreachable under --until-delivery since j266 (a carrier is retried to the deadline); the key stays until it is retired
            return t("watch.carrier-gave-up", {"carrier": CARRIER_LABEL, "minutes": f"{UNTIL_DELIVERY_DOWN_S / 60:g}", "fix": fix})
        return t("watch.carrier-back", {"carrier": CARRIER_LABEL})

    def held_line(reason: str, n: int) -> str:
        if off:
            return (f"gzcoord: {n} message(s) addressed to you are held, not shown: {reason}; the journal is"
                    " bypassed only with a record of it, and they are shown once it can be written (ADR-041)")
        return (f"gzcoord: {n} message(s) addressed to you are held, not shown: your journal could not keep them"
                f" ({reason}); they are shown once it can (ADR-041), or with GZCOORD_JOURNAL=off")

    def on_journal_fail(reason: str, n: int) -> None:
        # The journal speaks for itself, untranslated, on stdout in the
        # watch, so the held messages reach the session.
        if reason == cause["reason"]:
            return
        cause["reason"] = reason
        print(held_line(reason, n), flush=True)

    def mine_fn(msg: dict) -> bool:
        return for_me(msg, me)

    if follow or until_delivery:
        # The watch. Each arm waits an hour of slices (under --until-delivery
        # the time left to the deadline, when that is less); a delivery is
        # printed and the next arm starts at once; a quiet hour starts the next
        # arm silently. A carrier that does not answer is one line each way.
        # --until-delivery is the same loop that returns after the first
        # delivery: a Monitor is capped at 30 minutes and every expiry rings
        # the Fleet Deck, a background command is capped at 2 hours and ends
        # by delivering or, quiet, at its --deadline (the owner, 2026-10-10). Its output reaches the
        # session only when it exits, so a carrier that stays down is said once and the watch
        # keeps retrying to its deadline (the carrier is a local daemon that comes back by itself).
        down = False
        down_since = 0.0
        # When the primary last answered a slice. An arm lasts up to an hour of slices and returns only at its end, so `down`
        # (reset after an arm returns) outlives a recovery: without this the next restart is measured from the first
        # failure of the previous outage and the watch gives up at once (j169, every fleet upgrade).
        answered = {"at": 0.0}
        carrier_bound_said = {"v": False}
        # The last failure of the primary, said at the deadline when the carrier is still not answering.
        last_failure: dict[str, Any] = {"e": None}

        def fetch_noting(slice_s: int, abort: threading.Event) -> Any:
            page = tp.fetch_page(slice_s, abort)
            answered["at"] = time.monotonic()
            return page
        started = time.monotonic()
        deadline = started + deadline_s

        # The same record run() gave the lock: a pure reading of /proc, so main keeps its one argument (a test and the shim
        # call it so) and a watch started through main alone serves its session as one started through run.
        session = watch_session.current()

        # The watch's own start and end, for the deaf-watch report (carrier/arrivals.WatchLog, read by control/deaf.py): written beside the
        # shown ledger because nothing else says a watch ran. A log
        # that cannot be written is said once and never ends the watch: it is evidence, not a part of what the watch does.
        watch_log = arrivals.WatchLog(os.path.join(ep.state_dir(), "gzcoord-watch.jsonl"), iso_now=ep.now)
        said = {"v": False}

        def log_watch(write: Callable[..., None], *args: Any) -> None:
            try:
                write(*args)
            except OSError as e:
                if not said["v"]:
                    said["v"] = True
                    print(f"gzcoord-inbox: the watch log {watch_log.path} cannot be written ({e}); the deaf-watch report will not hold this watch",
                          file=sys.stderr, flush=True)

        def ended(reason: str, code: int) -> int:
            log_watch(watch_log.append_end, os.getpid(), reason, code)
            return code

        log_watch(watch_log.append_start, os.getpid())
        intake.stamp_engine()       # a no-op after pin_version; a watch started through main alone is stamped here. Never raises.

        def session_gone() -> bool:
            return watch_session.gone(session)
        while True:
            # Checked before each arm, so a carrier that was down at the
            # deadline, or a hold that outlasted it, ends the watch as a quiet one.
            left = deadline - time.monotonic()
            if until_delivery and left <= 0:
                if down and last_failure["e"] is not None:
                    # Still down at the deadline: said before the quiet line, so the session that re-runs the watch knows why it was quiet.
                    # The failure itself, not the "waiting for it" line: the watch is ending.
                    print(primary.explain(last_failure["e"], t)["line"], flush=True)
                print(QUIET_LINE.format(minutes=int((time.monotonic() - started) // 60)), flush=True)
                return ended("quiet", 0)
            try:
                r = wait_loop(fetch_noting, tp.ack, min(3600, math.ceil(left)) if until_delivery else 3600,
                              mine_fn, held=held, on_hold=on_hold, journal=journal,
                              on_journal_fail=on_journal_fail,
                              deadline=deadline if until_delivery else None,
                              session_gone=session_gone, iw=tp.iw, ledger=tp.ledger)
            except Exception as e:  # noqa: BLE001 — every failure of an arm is the carrier's, said once
                last_failure["e"] = e
                if until_delivery and down and answered["at"] > down_since:
                    # It answered after the outage began: that outage is over and this failure is a new one. Only the give-up
                    # bound reads the clock, so --follow, which has none, keeps its lines exactly as they were.
                    down = False
                    carrier_bound_said["v"] = False
                if not down:
                    if not until_delivery:
                        print(primary_down_line("down"), flush=True)
                    down = True
                    down_since = time.monotonic()
                    carrier_bound_said["v"] = False
                elif until_delivery:
                    # The carrier is a local daemon that comes back by itself (a restart, an upgrade: the 2026-11-18 fleet upgrades
                    # that deafened eight idle sessions): exiting 5 left a session that waits to be re-run, deaf until someone restarted
                    # it. The watch keeps retrying to its --deadline and ends quiet (exit 0, run it again) if the carrier never returns.
                    if not carrier_bound_said["v"] and time.monotonic() - down_since >= UNTIL_DELIVERY_DOWN_S:
                        carrier_bound_said["v"] = True
                        print(f"gzcoord-inbox: the {CARRIER_LABEL} carrier has not answered for {UNTIL_DELIVERY_DOWN_S / 60:g} minutes; "
                              "the watch keeps retrying until its deadline", file=sys.stderr, flush=True)
                # The RETRY_S between tries, shortened under --until-delivery to the time left before the --deadline (never
                # negative: sleep refuses that): a carrier that does not answer must not carry the watch past the deadline it
                # promised.
                time.sleep(max(0.0, min(RETRY_S, deadline - time.monotonic())) if until_delivery else RETRY_S)
                continue
            if r.get("sessionEnded"):
                print(SESSION_ENDED.format(pid=session.pid), flush=True)
                return ended("session-ended", 0)
            # An arm the deadline cut short asked and heard nothing (watch.py returns out_of_time without an error): it is no answer.
            if down and answered["at"] > down_since:
                if not until_delivery:
                    print(primary_down_line("back"), flush=True)
                down = False
            if r["delivered"]:
                cause["reason"] = None
                if r.get("ledger") is not None and intake.requests_to(r["classified"], me.get("address")) and intake.engine_moved():
                    # Released with its pending lines standing and no acknowledgement sent: the carrier lists the page again, and
                    # the next watch, which runs the new engine, shows it once more (flagged "may repeat") and queues it.
                    r["ledger"].release()
                    print(ENGINE_MOVED, flush=True)
                    return ended("engine-moved", 0)
                failed: list[tuple[str | None, str]] = []
                show_page(r, lambda: print(with_queued(render(r, me, channel, taxonomy, cap=NOTIFICATION_CAP, t=t,
                                                                reminder=reminder), r["classified"], me, failed), flush=True))
                if until_delivery:
                    if failed:
                        return ended("not-queued", EXIT_NOT_QUEUED)
                    return ended("delivery", 0)

    try:
        res = wait_loop(tp.fetch_page, tp.ack, wait_total, mine_fn,
                        journal=journal, on_journal_fail=on_journal_fail, iw=tp.iw, ledger=tp.ledger)
    except Exception as e:  # noqa: BLE001
        x = primary.explain(e, t)
        print(x["line"], file=sys.stderr)
        return x["code"]
    if not res["delivered"] and wait_given:
        print(t("wait.nothing", {"channel": channel, "waited": res["waited"], "others_passed": res["othersPassed"]}))
    if not res["delivered"]:
        return 0
    show_page(res, lambda: print(with_queued(render(res, me, channel, taxonomy, t=t, reminder=reminder),
                                             res["classified"], me)))
    return 0


def run(argv: list[str]) -> int:
    """The command: main(), with the Node's last resort — NOT through the
    dictionary, since what failed may BE the dictionary — one line and exit
    0, on a path whose whole contract is one line and exit 0 (blind review
    F1 on PR #28)."""
    lock = None
    try:
        # Before the lock: a refused flag starts no watch, so it neither
        # rewrites the mark nor is answered by another watch's refusal line.
        # --keyword is refused rather than ignored: a caller that still passes it would wait believing it is armed
        # (the transport cutover plan under docs/proposals/, "alerts on others' traffic": given up).
        if "--keyword" in argv:
            # stdout under --until-delivery: a background command's stderr may not reach the session, and the contract says
            # whatever ends that watch has its reason on stdout.
            print(KEYWORD_RETIRED, file=sys.stdout if "--until-delivery" in argv else sys.stderr)
            return 1
        try:
            deadline_arg(argv)
            replace = replace_arg(argv)
        except ValueError as e:
            # Same rule as --keyword above: a usage error that ends an --until-delivery watch is read on stdout.
            print(e, file=sys.stdout if "--until-delivery" in argv else sys.stderr)
            return 1
        # One watch per login (inbox_parts/watchlock.py): the drain, replay,
        # history, wait and held modes take none. A second watch says so and
        # exits 0, so the harness's background call ends clean.
        if ({"--follow", "--until-delivery"} & set(argv)
                and not {"--replay", "--history", "--held"} & set(argv)):
            lock = take_or_report(gzmsg.whoami()["agent"], watch_session.current(), replace=replace)
            if lock is not None and not lock.acquired:
                lock = None
            elif lock is None:
                return 0
            pin_version()
        return main(argv)
    except KeyboardInterrupt:
        return 130
    except Exception as e:  # noqa: BLE001 — the contract's last resort
        # A session running the watch reads stdout, and exit 0 there means
        # "run it again": the same failure would loop it.
        if "--until-delivery" in argv:
            print(f"gzcoord inbox: {e}", flush=True)
            return 7
        print(f"gzcoord inbox: {e}", file=sys.stderr)
        return 0
    finally:
        if lock is not None:
            lock.release()


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
