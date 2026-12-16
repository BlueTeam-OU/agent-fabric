"""tools/fabric/gzcoord/carrier/main.py — `gzcoord-carrier`, the InterWeave
carrier of GZCOORD/1 (agent-fabric ADR-064; contract in
communication/gzcoord/docs/CARRIER-CONTRACT.md).

CONTRACT
  argv    run [--profile P]    the carrier: one long-lived process per
                               account, the program of InterWeave's client
                               unit template (`interweave-client@gzcoord`),
                               which passes `--profile %i`: refused unless P
                               is the roster's profile
          status               the carrier's outstanding deliveries, counters
                               and connection, as JSON lines on stdout
          abandon <message-id> <recipient-login>
                               the operator ends a delivery (ADR-064 rule 7),
                               recorded with this login as who
          parity --window START END (--arrivals FILE... --senders DIR...
                 [--journal DB...] | --collected PATH)
                 [--carrier-drill START END LOGIN] [--host HOST]
                                 the ADR-064 rule 11 parity report as Markdown
                                 on stdout, computed from the files the
                                 accounts keep (parity.py); START/END are
                                 YYYY-MM-DDTHH:MM:SSZ. --collected reads what
                                 `fabric-ctl <login|all> interweave-evidence`
                                 gathered from the accounts: its --out directory
                                 (one directory per account) or a file of its
                                 --json lines; it is refused when any account's
                                 collection is incomplete or does not cover the
                                 window. It measures, the owner decides
          control-parity --window START END --operator LOGIN --arrivals LOGIN=FILE...
                 [--drill START END] [--json]
                                 the control plane's parity report (ADR-029
                                 rule 18) from the operator's control-arrivals.jsonl
                                 (control_parity.py): per request and addressee
                                 the carriers its reply came by, p50 and p95 per
                                 carrier, each pair the second carrier did not
                                 deliver with its cause, and the interweave-stop
                                 drill marked
          self-start           the account's own login starts its own carrier and daemon units, with no
                               operator's signature, only when both are down and enabled, the programs
                               are the pin's and no earlier self-start's failure mark stands (ADR-064
                               rule 14; control/carrier_selfstart.py has the whole contract). Prints the
                               reply as one JSON line on stdout
          render-config [--write PATH]
                               the profile's config.yaml rendered from the
                               roster for THIS agent; to stdout, or atomically
                               to PATH (0600). Refuses when this agent has no
                               valid roster row, or its row is on another host than
                               its identity address's (a row without host is on the
                               coordinator's host), or when the committed holders list
                               (policies/authority.json) cannot be read whole. A fabric-coordinator
                               holder's profile also carries the daemon-wide direct bucket
                               (ADR-064 rule 2, A 2026-12-15)
          roster-row           in the login's account (ADR-064 rule 3): refuses unless
                               the transportctl in ~/.local/bin (where the release's
                               install.sh puts it, never a PATH lookup) reports the version
                               runtime/interweave/release.json pins; mints the profile's
                               key only when it has none; prints this login's row as JSON,
                               without port and countersignature, its identity_show signed
                               by the login's signing subkey (admit.py)
          roster-admit ROW.json --port N
                               in the coordinator's account: judges the row as the reader
                               will, adds the port, countersigns it and replaces the
                               roster file atomically; refuses a collision on agent id,
                               login, PeerId or port, and a port outside the range
                               ROW.json may carry `host` (a row on a second host; it is
                               countersigned with the row); never the coordinator's own
  env     XDG_RUNTIME_DIR (required: the data socket and the adapter socket
          live under it), GZCOORD_JOURNAL=off (the carrier refuses to run: it
          receives, and a journal-off receive is refused, ADR-064 rule 8), AGENT_FABRIC_ROOT /
          AGENT_FABRIC_OPERATOR / AGENT_FABRIC_STATE_DIR (as every GZCoord
          tool reads them), AGENT_FABRIC_HOSTS_REGISTRY (the hosts registry, read
          only when a roster row names a host; else the operator tree's),
          GZCOORD_CARRIER_ROSTER (a roster file other than
          runtime/interweave/roster.json: a test), GZCOORD_CARRIER_RELEASE (a
          release.json other than runtime/interweave/release.json: a test)
  stdout  `status`'s JSON; `render-config`'s YAML; `roster-row`'s JSON; `self-start`'s reply as one JSON line
  stderr  every other line, prefixed `gzcoord-carrier:`; no secret, no body
  exit    0 done (run: stopped by SIGTERM/SIGINT; self-start: started); 1 usage; 2 refused to run
          (journal off, own row is on another host than the identity address's,
          another carrier already holds the record or the socket, no XDG_RUNTIME_DIR); 3 the carrier is not
          reachable (status, abandon); 4 roster-row, roster-admit: the agent's key is not committed on
          origin/main yet (commit identities/keys/ and merge it, new-agent step 5; waiting converges, no
          other refusal does); 5 self-start failed after it began: the units did not come up and were stopped again
          with the failure mark standing, or the check passed and the mark could not be removed, or the stop
          did not take (the reply's reason says which; a refusal is 2, with nothing touched)

The carrier never opens the admin socket and never carries fabric:control
(ADR-064 rules 5, 12).
"""
from __future__ import annotations

import fcntl
import json
import os
import signal
import sqlite3
import sys
import threading
import time

HERE = os.path.dirname(os.path.realpath(__file__))
TOOLS = os.path.dirname(os.path.dirname(HERE))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gzcoord.carrier import CARRIER_NAME, admit, arrivals, engine, ipc, record, roster, server  # noqa: E402

ADMIT_LOCK_WAIT = 30.0
USAGE = ("usage: gzcoord-carrier run [--profile P] | status | abandon <message-id> <recipient-login> | "
         "render-config [--write PATH] | self-start | roster-row | roster-admit ROW.json --port N | parity --window START END (--arrivals FILE... --senders DIR... "
         "[--journal DB...] | --collected PATH) [--carrier-drill START END LOGIN] [--host HOST] | "
         "control-parity --window START END --operator LOGIN --arrivals LOGIN=FILE... [--drill START END] [--json]")


def say(msg: str) -> None:
    print(f"gzcoord-carrier: {msg}", file=sys.stderr, flush=True)


def iso_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _checkout() -> str:
    from gzcoord import paths
    return paths.CHECKOUT


def roster_path() -> str:
    return os.environ.get("GZCOORD_CARRIER_ROSTER") or os.path.join(_checkout(), "runtime", "interweave", "roster.json")


def hosts_registry_path() -> str:
    import roots
    return roots.hosts_registry()


def runtime_dir() -> str:
    rd = os.environ.get("XDG_RUNTIME_DIR")
    if not rd or not os.path.isabs(rd):
        raise SystemExit(_refuse("XDG_RUNTIME_DIR is not set: the sockets have no safe place to live"))
    return rd


NO_KEY_EXIT = 4   # not 3: that is "the carrier is not reachable"; 4 is only "wait for the committed key"


def _refuse(why: str) -> int:
    say(why)
    return 2


def _refuse_admit(e: Exception) -> int:
    if isinstance(e, admit.NoCommittedKey):
        say(str(e))
        return NO_KEY_EXIT
    return _refuse(str(e))


def _state() -> str:
    import episodic
    return episodic.state_dir()


def make_me() -> engine.Me:
    """Who this agent is NOW. The role is read per call: a relaunch rebinds it
    and the carrier outlives sessions."""
    import episodic
    from gzcoord import gzmsg, paths
    from gzcoord.inbox_parts.tokens import identity
    who = gzmsg.whoami()
    tax_path = gzmsg.find_taxonomy(paths.operator_root())
    taxonomy = gzmsg.load_taxonomy(tax_path) if tax_path else None
    me = identity(who, taxonomy)
    agent_id = episodic.own_agent_id()
    if not agent_id:
        raise roster.RosterError("this account has no agent id (ADR-039): no roster row can be its own")
    return engine.Me(agent_id, me["instance"], me["address"], me.get("slug"))


def verified_roster() -> tuple[roster.Roster, list[dict]]:
    from gzcoord import paths
    r = roster.with_hosts(roster.load(roster_path()), hosts_registry_path())
    good, refused = roster.valid_rows(r, roster.GitMainKeys(paths.operator_root()))
    for x in refused:
        say(f"roster row of {x.login or x.agent_id} counts for nothing: {x.reason}")
    return r, good


def journal_inbound(text: str, ts: str, sender: str) -> str:
    import episodic
    conn = episodic.connect()
    try:
        counts = episodic.inbound(conn, [{"content": text, "seq": None, "ts": ts, "sender": sender}], carrier=CARRIER_NAME)
    finally:
        conn.close()
    return "written" if counts["written"] else "same"


def parse(text: str):
    import episodic
    try:
        return episodic.parse_header(text)
    except episodic.JournalError as e:
        raise ValueError(str(e)) from None


def stop_on_signals(stop: threading.Event) -> None:
    stopping = False

    def on_stop(*_: object) -> None:
        nonlocal stopping
        # A plain flag, not stop.is_set(), says a stop has begun: a group INT is followed at once by TERM, whose handler
        # can run nested inside this one's stop.set(). Event.set() holds its non-reentrant lock before the flag is true, so
        # a nested handler that checked is_set() called set() again and deadlocked the main thread (the shape #645 fixed
        # in tests/run_python_suites.py, j863).
        if stopping:
            return
        stopping = True
        stop.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, on_stop)


def cmd_run(profile: str | None = None) -> int:
    if os.environ.get("GZCOORD_JOURNAL") == "off":
        return _refuse("GZCOORD_JOURNAL=off: the carrier receives, and a journal-off receive is refused (ADR-064 rule 8, ADR-041 rule 10)")
    import episodic
    from gzcoord.inbox_parts.tokens import for_me
    rd = runtime_dir()
    try:
        me = make_me()
        state = os.path.join(_state(), CARRIER_NAME)
        r, good = verified_roster()
    except (roster.RosterError, episodic.JournalError, OSError) as e:
        return _refuse(str(e))
    # The unit's instance name (%i) is the profile it believes it serves; a unit for any other profile would
    # hold the gzcoord lease on a socket the roster does not name.
    if profile is not None and profile != r.profile:
        return _refuse(f"--profile {profile}: the roster's profile is {r.profile}")
    host = me.address.split("/")[0]
    own = next((row for row in good if row["agent_id"] == me.agent_id), None)
    if own is not None:
        try:
            roster.check_own_host(own, r, host)
        except roster.RosterError as e:
            return _refuse(str(e))
    data_socket = os.path.join(rd, "interweave", f"{r.profile}.sock")
    try:
        box = record.Outbox(state, iso_now=iso_now)
    except record.RecordError as e:
        return _refuse(str(e))
    spool = arrivals.Spool(state, os.path.join(_state(), "gzcoord-shown.jsonl"), iso_now=iso_now)
    log = arrivals.ArrivalLog(os.path.join(_state(), "gzcoord-arrivals.jsonl"), iso_now=iso_now)

    def stamp() -> object:
        try:
            st = os.stat(roster_path())
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    carrier = engine.Carrier(
        me_fn=make_me, roster_fn=verified_roster, outbox=box, spool=spool, arrival_log=log,
        connect=lambda: ipc.Session.open(data_socket, endpoint=r.endpoint, kind="automated-client"),
        journal=journal_inbound, parse=parse, for_me=for_me, host=host, iso_now=iso_now, roster_stamp=stamp)
    try:
        srv = server.Server(server.socket_path(rd), carrier.handle_request)
    except OSError as e:
        box.close()
        return _refuse(str(e))
    stop_on_signals(carrier.stop)
    say(f"up as {me.address}, profile {r.profile}, {len(good)} valid roster row(s)")
    try:
        carrier.run()
    finally:
        srv.close()
        box.close()
    return 0


def _call(req: dict) -> dict | None:
    try:
        return server.call(server.socket_path(runtime_dir()), req)
    except OSError as e:
        say(f"the carrier is not reachable: {e}")
        return None


def cmd_status() -> int:
    out = _call({"op": "status"})
    if out is None:
        return 3
    print(json.dumps(out, sort_keys=True))
    return 0 if out.get("ok") else 3


def cmd_abandon(mid: str, recipient: str) -> int:
    import pwd
    out = _call({"op": "abandon", "message_id": mid, "recipient": recipient,
                 "by": pwd.getpwuid(os.getuid()).pw_name})
    if out is None:
        return 3
    print(json.dumps(out, sort_keys=True))
    return 0 if out.get("ok") and out.get("abandoned") else 3


def cmd_render(path: str | None) -> int:
    try:
        r, good = verified_roster()
        me = make_me()
        from gzcoord import paths
        holders = roster.GitMainKeys(paths.operator_root()).coordinator_holders()
        text = roster.render_config(r, good, me.agent_id, own_host=me.address.split("/")[0], coordinator_holders=holders)
    except (roster.RosterError, OSError) as e:
        return _refuse(str(e))
    if path:
        roster.write_config(path, text)
    else:
        sys.stdout.write(text)
    return 0


def release_path() -> str:
    return os.environ.get("GZCOORD_CARRIER_RELEASE") or os.path.join(_checkout(), "runtime", "interweave", "release.json")


def cmd_self_start() -> int:
    from control import carrier_selfstart
    reply = carrier_selfstart.carrier_selfstart()
    print(json.dumps(reply, sort_keys=True))
    if reply["status"] != "started":
        say(f"self-start {reply['status']}: {reply.get('reason', '')}")
    return {"started": 0, "refused": 2}.get(reply["status"], 5)


def cmd_roster_row() -> int:
    import pwd
    from gzcoord import paths
    try:
        r = roster.load(roster_path())
        row = admit.make_row(rost=r, keys=roster.GitMainKeys(paths.operator_root()), agent_id=make_me().agent_id,
                             login=pwd.getpwuid(os.getuid()).pw_name, release_path=release_path())
    except (roster.RosterError, admit.AdmitError, OSError) as e:
        return _refuse_admit(e)
    print(json.dumps(row, sort_keys=True, indent=2))
    return 0


def cmd_roster_admit(args: list[str]) -> int:
    from gzcoord import paths
    if len(args) != 3 or args[1] != "--port" or not args[2].isdigit():
        print(USAGE, file=sys.stderr)
        return 1
    path = roster_path()
    try:
        with open(args[0], encoding="utf-8") as fh:
            row_in = json.load(fh)
        # One admit at a time: two read-modify-replace runs would each write only their own row over the
        # old file and one row would vanish. The lock is on the directory, which the replace does not swap.
        dfd = os.open(os.path.dirname(os.path.abspath(path)), os.O_RDONLY)
        try:
            deadline = time.monotonic() + ADMIT_LOCK_WAIT
            while True:
                try:
                    fcntl.flock(dfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() > deadline:
                        return _refuse(f"another roster-admit has held {os.path.dirname(os.path.abspath(path))} for "
                                       f"{ADMIT_LOCK_WAIT:g} s: nothing admitted")
                    time.sleep(0.1)
            # force: the row being admitted may be the first to name a host
            r = roster.with_hosts(roster.load(path), hosts_registry_path(), force=isinstance(row_in, dict) and roster.HOST_KEY in row_in)
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
            out = admit.admit_row(doc=doc, rost=r, keys=roster.GitMainKeys(paths.operator_root()), row_in=row_in,
                                  port=int(args[2]))
            admit.write_roster(path, out)
        finally:
            os.close(dfd)
    except (roster.RosterError, admit.AdmitError, OSError, ValueError) as e:
        return _refuse_admit(e)
    say(f"admitted {row_in['login']} at port {args[2]}")
    return 0


def cmd_parity(args: list[str]) -> int:
    import argparse
    from gzcoord.carrier import parity
    p = argparse.ArgumentParser(prog="gzcoord-carrier parity", add_help=False, allow_abbrev=False)
    p.add_argument("--window", nargs=2, required=True)
    p.add_argument("--arrivals", nargs="+", default=[])
    p.add_argument("--senders", nargs="+", default=[])
    p.add_argument("--journal", nargs="+", default=[])
    p.add_argument("--collected")
    p.add_argument("--carrier-drill", nargs=3)
    p.add_argument("--host", default="")
    try:
        a = p.parse_args(args)
        window = (parity.parse_t(a.window[0]), parity.parse_t(a.window[1]))
        carrier_drill = (parity.parse_t(a.carrier_drill[0]), parity.parse_t(a.carrier_drill[1]), a.carrier_drill[2]) if a.carrier_drill else None
        if carrier_drill and a.collected is None:
            raise ValueError("--carrier-drill reads the account's shown ledger, which only --collected holds")
        if a.collected is None and not (a.arrivals and a.senders):
            raise ValueError("--collected PATH, or --arrivals and --senders")
        if a.collected is not None and (a.arrivals or a.senders or a.journal):
            raise ValueError("--collected does not go with --arrivals, --senders or --journal")
    except (SystemExit, ValueError) as e:
        print(USAGE, file=sys.stderr)
        say(f"bad arguments: {e}")
        return 1
    lines: list[dict] = []
    if a.collected is not None:
        try:
            lines, senders, kinds, journals = parity.load_collected(a.collected, window)
            rep = parity.compute(lines, senders, kinds, window, host=a.host, mirror=parity.load_mirror(a.collected))
            if carrier_drill:
                rep["carrier_outage"] = parity.carrier_outage(lines, senders, parity.load_shown(a.collected, carrier_drill[2]), carrier_drill[:2], carrier_drill[2])
        except parity.CollectedError as e:
            return _refuse(f"cannot compute the report: {e}")
        rep["accounts"] = journals
        sys.stdout.write(parity.render_markdown(rep))
        return 0
    try:
        for f in a.arrivals:
            with open(f, encoding="utf-8") as fh:
                lines += [json.loads(x) for x in fh if x.strip()]
        kinds: dict[str, str] = {}
        for db in a.journal:
            kinds.update(parity.kinds_from_journal(db))
        senders = {os.path.basename(os.path.dirname(d.rstrip("/"))) or d: record.read_deliveries(d) for d in a.senders}
        rep = parity.compute(lines, senders, kinds, window, host=a.host)
    except (OSError, ValueError, KeyError, sqlite3.Error) as e:
        return _refuse(f"cannot compute the report: {type(e).__name__}: {e}")
    sys.stdout.write(parity.render_markdown(rep))
    return 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(USAGE, file=sys.stderr)
        return 0 if argv else 1
    cmd, rest = argv[0], argv[1:]
    if cmd == "run" and not rest:
        return cmd_run()
    if cmd == "run" and len(rest) == 2 and rest[0] == "--profile":
        return cmd_run(rest[1])
    if cmd == "status" and not rest:
        return cmd_status()
    if cmd == "abandon" and len(rest) == 2:
        return cmd_abandon(rest[0], rest[1])
    if cmd == "self-start" and not rest:
        return cmd_self_start()
    if cmd == "roster-row" and not rest:
        return cmd_roster_row()
    if cmd == "roster-admit":
        return cmd_roster_admit(rest)
    if cmd == "parity":
        return cmd_parity(rest)
    if cmd == "control-parity":
        from gzcoord.carrier import control_parity
        return control_parity.cmd(rest)
    if cmd == "render-config" and (not rest or (len(rest) == 2 and rest[0] == "--write")):
        return cmd_render(rest[1] if rest else None)
    print(USAGE, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
