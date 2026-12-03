# `states --follow` ends when the carrier changes (j209)

Measured by python-dev-03 (sections 1–3, sent in REPLY 01a23955-a49c) and by fabric-coordinator (section 4),
2026-12-03, on develop-qzapp. Fix: agent-fabric #766.

## What failed

The owner saw the Fleet Deck lose its state dots and notifications. The Deck's follower,
`ctl_entry.py all states --follow --json` (pid 187057, child of fabric-deck), was started on 2026-12-01 at 23:36 under
`dual`. #762 (merged 2026-12-02 20:17Z) set `control_carrier` to InterWeave alone. The follower had chosen its reader once,
at start, so it kept reading the relay channel, where no control agent posts any more.
`FABRIC_CONTROL_CARRIER=dual fabric-ctl all states` gave 33 of 33 `unknown`; without the override, all 33 answered.

## The fix, read back (python-dev-03)

Run as python-dev-03 from the j209 working copy, with `FABRIC_CONTROL_CONFIG` naming a scratch copy of
`runtime/control/config.json` (the live file untouched; the fleet runs `interweave`).

1. Copy with `control_carrier: "dual"`; `fabric-ctl all states --follow --json` started. After 12 s: 33 rows,
   33 `unknown` (31 develop-qzapp, 2 fabric-h2): the Deck's failure, the relay read while nobody posts to it.
2. The copy rewritten to `interweave`. Within one 55 s relay wait the follower printed on stderr
   `fabric-ctl: control_carrier moved from 'dual': the state readers' choice changed (relay -> op) — exiting to be restarted`
   and exited 3. That wording is from the branch's head at the time of the run. The merged #766 says
   `fabric-ctl: the control config changed under control_carrier …: state readers relay -> op — exiting to be restarted`,
   with the same exit 3.
3. The restart a parent does, `fabric-ctl all states --follow --json` under the copy now `interweave`: 35 rows (rows, not
   accounts: a changed state prints again) in 25 s,
   27 `idle`, 7 `working`, 1 `none`, none `unknown`; fabric-h2: 1 `idle`, 1 `none`.

## The Deck restarts its child (fabric-coordinator)

4. Before #766, on the live Deck: `kill -TERM 187057` (by exact pid). Within a second fabric-deck (pid 186758) had started
   pid 2718951, the same command line, as `WATCH_BACKOFF_S` in herdr's `fleet-deck/fabric_deck.py` says. A 20 s
   `fabric-ctl all states --follow --json` then printed rows (a row is printed again when an account's state changes,
   so these are rows, not accounts): develop-qzapp 6 `working`, 26 `idle`, and fabric-h2 1 `idle`
   (operator-fabric-h2) and 1 `none` (fabric-probe-h2), none `unknown`. The restart therefore holds for both hosts. Any exit of the
   follower is enough for the Deck to restart it, and #766 makes the follower exit on a carrier change.

## What this decides

A long-lived state reader never outlives a carrier switch: it exits, and its parent restarts it under the new choice.
The exit on a change is #766's (merged as 55295f5d, distributed 2026-12-03); the Deck's follower was restarted onto
that code at 03:14. Not measured: #766's own exit under the live Deck. That comes at the next carrier change.
