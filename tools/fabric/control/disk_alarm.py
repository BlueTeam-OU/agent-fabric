#!/usr/bin/env python3
"""tools/fabric/control/disk_alarm.py — say a full /home to the coordinator, once per account and episode (j206).

  disk_alarm.py [--to <host/login>] [--dry-run]

Run on the coordinator's account by agent-fabric-disk-alarm.timer, the deaf alarm's twin (deaf_alarm.py, whose ledger, pending-file and
send rules this reuses: the j190 lesson on gzcoord-send's exit 3 holds here as it does there). It asks every account's control agent for
its newest state record (`fabric-ctl all state --json`), whose `disk_low` says whether the filesystem holding the account's $HOME has
less than 10 % free (control/space.py, the rule), and sends one INFO to --to (default: this login) for each account that is low and
that the ledger does not hold. WHY the state record and not a section of its own: it is already kept by every control agent and read
by `fabric-ctl all state` under any carrier, so the alarm needs no new verb; the status `space` section carries the numbers.

THE LEDGER, <state>/disk-alarm.json: {account: "low"}. One episode lasts from the first record that says low to the first that says
not low: a message per poll of a full disk is a message per five minutes, and a disk stays full for hours.
  - recorded only after gzcoord-send took the message, so a failed send is retried by the next run;
  - an account whose record says `disk_low` false is dropped, so its next fill is a new episode;
  - an account that did not answer, has no record, or whose record carries no `disk_low` (a control agent from before it, or a
    filesystem that could not be asked) keeps its entry: unknown is not recovered, and is not an alarm either.

EXIT  0 read; each new episode's message sent (or, with --dry-run, printed)
      3 the accounts could not be read, or a message could not be confirmed sent (the others still went)
      2 bad command line
STDOUT one line per message sent; STDERR the reasons for exit 3. The message names the account and says what to do; no secret."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from typing import Callable

LEDGER = "disk-alarm.json"
PENDING = "disk-alarm-pending"
EPISODE = "low"


def verdict(row: dict) -> bool | None:
    """True when the account's record says its disk is low, False when it says not, None when it says nothing the alarm may act on.
    The reply is a peer's word: it counts only as the row's own account's record (the address it answers must be the row's)."""
    s = row.get("state")
    if row.get("status") != "ok" or not isinstance(s, dict) or s.get("address") != f"{row.get('host')}/{row.get('account')}":
        return None
    rec = s.get("state")
    if not isinstance(rec, dict) or rec.get("kind") != "state" or rec.get("from") != s["address"]:
        return None
    flag = rec.get("disk_low")
    return flag if isinstance(flag, bool) else None


def message(account: str, d: dict) -> tuple[str, str, str]:
    context = (f"The filesystem that holds {account}'s home has less than 10 % free (its state record says disk_low). "
               "When it is full every agent on that host stops at once: builds fail with \"No space left on device\".")
    notes = (f"`fabric-ctl {account} status` shows the figure (the DISK LOW cell) and `fabric-ctl {account} disk` the largest entries and the "
             "target/ directories under ~/projects. `fabric-jobs tidy --dry-run` as that account says what it would free and why it keeps the rest "
             "(a target a process stands over or holds open is never removed). One message per episode: it is not repeated while the disk stays low. "
             "Rule: tools/fabric/control/space.py.")
    return f"{account}: the disk holding its home is under 10% free", context, notes


def alarm(rows: list[dict], ledger: dict[str, str], to: str, dry_run: bool = False,
          send_one: Callable[[str, dict, str], None] | None = None, pending_dir: str | None = None,
          save: Callable[[dict[str, str]], None] | None = None) -> tuple[dict[str, str], list[str], list[str]]:
    """(the new ledger, the lines said, the failures). Apart from `send_one` its only effect is removing a recovered account's pending file."""
    from control import deaf_alarm
    new = dict(ledger)
    said: list[str] = []
    failed: list[str] = []
    for row in sorted(rows, key=lambda r: r["account"]):
        account = row["account"]
        low = verdict(row)
        if low is None:
            continue
        if not low:
            new.pop(account, None)
            if pending_dir and not dry_run:
                try:
                    deaf_alarm.drop_pending(pending_dir, account)
                except OSError as e:
                    failed.append(f"{account}: its pending file cannot be removed: {e}")
            continue
        if new.get(account) == EPISODE:
            continue
        if not dry_run:
            try:
                (send_one or (lambda a, d, t: deaf_alarm.send(a, d, t, pending_dir=pending_dir, message=message)))(account, {"episode": EPISODE}, to)
            except (RuntimeError, OSError, subprocess.SubprocessError) as e:
                failed.append(f"{account}: {e}")
                continue
            new[account] = EPISODE
            if save:
                try:
                    save(new)      # after each confirmed send: a run stopped part-way must not send these again
                except OSError:
                    pass      # main's final write covers it, and reports when that fails too
        said.append(f"{account}: disk under 10% free -> {to}")
    return new, said, failed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="disk_alarm.py", description="One INFO to the coordinator per account whose home's disk is low, per episode.")
    ap.add_argument("--to", help="the address told (default: this login)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    from control import deaf_alarm
    from control.ops import util
    to = a.to
    if not to:
        from gzcoord import gzmsg
        who = gzmsg.whoami()
        to = who.get("address") if isinstance(who, dict) and isinstance(who.get("address"), str) else None
        if not to:
            print("disk_alarm: this login's address cannot be read; pass --to", file=sys.stderr)
            return 3
    path = os.path.join(util.state_dir(), LEDGER)
    try:
        ledger = deaf_alarm.read_ledger(path)
        rows = deaf_alarm.read_rows(op="state")
    except (RuntimeError, ValueError, OSError) as e:
        print(f"disk_alarm: {e}", file=sys.stderr)
        return 3
    pending_dir = os.path.join(util.state_dir(), PENDING)
    new, said, failed = alarm(rows, ledger, to, a.dry_run, pending_dir=pending_dir, save=lambda s: deaf_alarm.write_ledger(path, s))
    for line in said:
        print(line)
    # A dry run only prints: alarm() still drops a recovered account from `new`, and that must not reach the file.
    if new != ledger and not a.dry_run:
        try:
            deaf_alarm.write_ledger(path, new)
        except OSError as e:
            print(f"disk_alarm: the ledger cannot be written ({e}); the next run sends these again", file=sys.stderr)
            return 3
    for f in failed:
        print(f"disk_alarm: not confirmed sent: {f}", file=sys.stderr)
    return 3 if failed else 0


if __name__ == "__main__":
    # Run as a script, sys.path[0] is control/, whose secrets.py and tools.py would shadow the standard library's (ctl_entry.py says the same).
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    sys.exit(main())
