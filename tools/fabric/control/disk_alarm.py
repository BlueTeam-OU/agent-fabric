#!/usr/bin/env python3
"""tools/fabric/control/disk_alarm.py — say a full /home to the coordinator, once per filesystem and episode (j206, j204).

  disk_alarm.py [--to <host/login>] [--dry-run]

Run on the coordinator's account by agent-fabric-disk-alarm.timer, the deaf alarm's twin (deaf_alarm.py, whose ledger, pending-file and
send rules this reuses: the j190 lesson on gzcoord-send's exit 3 holds here as it does there). It asks every account's control agent for
its newest state record (`fabric-ctl all state --json`), whose `disk_low` says whether the filesystem holding the account's $HOME has
less than 10 % free (control/space.py, the rule), and sends one INFO to --to (default: this login) for each filesystem that has a low
account and that the ledger does not hold. WHY the state record and not a section of its own: it is already kept by every control agent
and read by `fabric-ctl all state` under any carrier, so the alarm needs no new verb; the status `space` section carries the numbers.

ONE FILESYSTEM, ONE EVENT (j204). 31 accounts share /home on a host, and its filling sent 31 INFOs. The state record's `disk_fs` is the
identity of the filesystem ("major:minor" of $HOME's st_dev), and the rows are grouped by (host, disk_fs): one message per group and
episode, naming every low account in it. A row without `disk_fs` (a control agent from before it, or one that could not read it) is
grouped by its host alone: an unknown filesystem is never guessed to be the same as, or different from, another's.

THE LEDGER, <state>/disk-alarm.json: {group: "low"}, the group being "<host>|<disk_fs>" or "<host>|" without one. One episode lasts from
the first record of the group that says low to the first time no record of it says low and one says not low: a message per poll of a
full disk is a message per five minutes, and a disk stays full for hours.
  - recorded only after gzcoord-send took the message, so a failed send is retried by the next run;
  - a group in which a record says `disk_low` false and none says true is dropped, so its next fill is a new episode;
  - an account that did not answer, has no record, or whose record carries no `disk_low` (a control agent from before it, or a
    filesystem that could not be asked) says nothing: unknown is not recovered, and is not an alarm either;
  - the ledger before j204 was {account: "low"}. Such an entry holds the episode of the group its account is now low in (the owner was
    told once; no second message for the same fill) and stays beside the group's entry until its account says not low: the group's key
    changes from "<host>|" to "<host>|<fs>" when a control agent starts to say disk_fs, and then only the account entries still hold
    the episode. One whose account says not low is dropped, as it always was; one whose account says nothing stays until a group of its
    host recovers. A "<host>|" entry that no row names any more, once the host's records name a filesystem and no row of the host
    says nothing, is dropped; a group entry whose filesystem no row names
    any more (the home moved) stays: it holds nothing back, since another filesystem is another key.

EXIT  0 read; each new episode's message sent (or, with --dry-run, printed)
      3 the accounts could not be read, or a message could not be confirmed sent (the others still went)
      2 bad command line
STDOUT one line per message sent; STDERR the reasons for exit 3. The message names the host and the accounts and says what to do; no secret."""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from typing import Callable

LEDGER = "disk-alarm.json"
PENDING = "disk-alarm-pending"
EPISODE = "low"
DISK_FS = re.compile(r"[0-9]{1,10}:[0-9]{1,10}")


def record_of(row: dict) -> dict | None:
    """The row's own account's state record, or None. The reply is a peer's word: it counts only as the row's own account's record
    (the address it answers must be the row's)."""
    s = row.get("state")
    if row.get("status") != "ok" or not isinstance(s, dict) or s.get("address") != f"{row.get('host')}/{row.get('account')}":
        return None
    rec = s.get("state")
    if not isinstance(rec, dict) or rec.get("kind") != "state" or rec.get("from") != s["address"]:
        return None
    return rec


def verdict(row: dict) -> bool | None:
    """True when the account's record says its disk is low, False when it says not, None when it says nothing the alarm may act on."""
    rec = record_of(row)
    flag = rec.get("disk_low") if rec else None
    return flag if isinstance(flag, bool) else None


def group_of(row: dict) -> str:
    """"<host>|<disk_fs>", or "<host>|" when the record names no filesystem (or one that is not major:minor)."""
    rec = record_of(row) or {}
    fs = rec.get("disk_fs")
    return f"{row.get('host')}|{fs if isinstance(fs, str) and DISK_FS.fullmatch(fs) else ''}"


def message(group: str, d: dict) -> tuple[str, str, str]:
    host = str(d.get("host") or group.split("|", 1)[0])
    accounts = [str(a) for a in d.get("accounts") or []]
    n = len(accounts)
    first = accounts[0] if accounts else "<account>"
    context = (f"The filesystem that holds the homes of {n} account{'s' if n != 1 else ''} on {host} has less than 10 % free "
               f"(their state records say disk_low): {', '.join(accounts)}. "
               "When it is full every agent on that host stops at once: builds fail with \"No space left on device\".")
    notes = (f"`fabric-ctl {first} status` shows the figure (the DISK LOW cell) and `fabric-ctl {first} disk` the largest entries and the "
             "target/ directories under ~/projects. `fabric-jobs tidy --dry-run` as an account says what it would free and why it keeps the rest "
             "(a target a process stands over or holds open is never removed). One message per filesystem and episode: it is not repeated while the "
             "disk stays low, and not sent again for an account that fills the same filesystem later. Rule: tools/fabric/control/space.py.")
    return f"{host}: /home under 10% free ({n} account{'s' if n != 1 else ''})", context, notes


def alarm(rows: list[dict], ledger: dict[str, str], to: str, dry_run: bool = False,
          send_one: Callable[[str, dict, str], None] | None = None, pending_dir: str | None = None,
          save: Callable[[dict[str, str]], None] | None = None) -> tuple[dict[str, str], list[str], list[str]]:
    """(the new ledger, the lines said, the failures). Apart from `send_one` its only effect is removing pending files: a recovered group's, and those the
    code before j204 kept under an account's key."""
    from control import deaf_alarm
    new = dict(ledger)
    said: list[str] = []
    failed: list[str] = []
    groups: dict[str, dict[str, list[str]]] = {}      # group -> {"low": [accounts], "ok": [accounts]}
    silent: dict[str, list[str]] = {}      # host -> accounts whose row says nothing this run
    for row in sorted(rows, key=lambda r: r["account"]):
        low = verdict(row)
        if low is None:
            silent.setdefault(str(row.get("host")), []).append(row["account"])
            continue
        groups.setdefault(group_of(row), {"low": [], "ok": []})["low" if low else "ok"].append(row["account"])
    def drop_account_pending(account: str) -> None:
        """A message kept under an account's key by the code before j204 is that account's; the group's message now says it."""
        if pending_dir and not dry_run:
            try:
                deaf_alarm.drop_pending(pending_dir, account)
            except OSError as e:
                failed.append(f"{account}: its pending file cannot be removed: {e}")

    for key in sorted(groups):
        lows, oks = groups[key]["low"], groups[key]["ok"]
        for account in oks:
            new.pop(account, None)      # a pre-j204 entry whose account says not low: dropped, as it always was
            drop_account_pending(account)
        if not lows:
            new.pop(key, None)
            for account in silent.get(key.split("|", 1)[0], []):
                new.pop(account, None)      # the episode is over: a pre-j204 entry of an account that said nothing must not hold the next fill
            # (the entry of a "<host>|" group that has no row says nothing about the host either way: see the cleanup below)
            if pending_dir and not dry_run:
                try:
                    deaf_alarm.drop_pending(pending_dir, key)
                except OSError as e:
                    failed.append(f"{key}: its pending file cannot be removed: {e}")
            continue
        held_before = [a for a in lows if new.get(a) == EPISODE]
        if new.get(key) == EPISODE or held_before:
            if not dry_run:
                # The account entries stay (until their account says not low): the group's key changes from "<host>|" to "<host>|<fs>"
                # when a control agent starts to say disk_fs, and only the account entries still hold the episode across that change.
                new[key] = EPISODE
                for a in lows:
                    drop_account_pending(a)
            continue
        host = key.split("|", 1)[0]
        if not dry_run:
            try:
                (send_one or (lambda g, d, t: deaf_alarm.send(g, d, t, pending_dir=pending_dir, message=message)))(
                    key, {"episode": EPISODE, "host": host, "accounts": lows}, to)
            except (RuntimeError, OSError, subprocess.SubprocessError) as e:
                failed.append(f"{key}: {e}")
                continue
            new[key] = EPISODE
            for a in lows:
                drop_account_pending(a)
            if save:
                try:
                    save(new)      # after each confirmed send: a run stopped part-way must not send these again
                except OSError:
                    pass      # main's final write covers it, and reports when that fails too
        said.append(f"{host}: disk under 10% free, {len(lows)} account{'s' if len(lows) != 1 else ''} ({', '.join(lows)}) -> {to}")
    named = {k.split("|", 1)[0] for k in groups if not k.endswith("|")}
    for key in [k for k in new if k.endswith("|") and k not in groups and k.split("|", 1)[0] in named and k.split("|", 1)[0] not in silent]:
        # "<host>|" entries made while no record named a filesystem: the host's records now do, and a stale one would hold back a real new
        # fill. Not while a row of the host says nothing: that row may be the one holding it, and unknown is not recovered.
        del new[key]
    return new, said, failed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="disk_alarm.py", description="One INFO to the coordinator per filesystem whose accounts' homes are low, per episode.")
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
