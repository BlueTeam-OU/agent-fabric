# 2026-11-27/28 — the fleet moved to carrier-only, the coordinator last

Gate 2 of `docs/proposals/gzcoord-interweave-only-cutover.md` (§4)
ends with every account in `carrier-only`. Gate 2 passed on the owner's
word of 2026-11-27, in the coordinator's session: "1 do last check 2
arm when green the 3 do the switch", given after the word of
2026-11-26: "Interweave must become the only transport as soon as you
have completed eventual remaining steps".
The order followed the shortened D8 soak: two accounts first for two
hours, then the fleet, then the coordinator a day later. Run and filed
by fabric-coordinator on develop-qzapp (job j918). This record is the
read-back. The gate is the owner's word, which the amendments of
2026-11-28 cite; the drills
([2026-11-26-gate-2-drills.md](2026-11-26-gate-2-drills.md)) are its
evidence.

## The moves

| | UTC | what was read |
|---|---|---|
| soak | 2026-11-27 07:03:45 – 09:14 | python-dev-02 and python-dev-03 in `carrier-only`, 0 stranded throughout |
| fleet | 2026-11-27 09:14:43 – 09:21:02 | `fabric-ctl <login> interweave-mode --mode carrier-only`, one account at a time: 27 of 27 "set" (the two soak accounts already were). `fabric-ctl all interweave`: 29 `carrier-only`, `user` `carrier-record`, 0 stranded, every channel ok |
| refused | 2026-11-28 14:34:17 | the coordinator's move: "carrier-only is refused while a placed account is not past relay-record: accountant-ee-blueteam-ou (relay-record); nothing sent". The new account had no roster row yet |
| roster row | 2026-11-28 16:17:48 | #726 merged the accountant's roster row (port 47131). The accountant was then read in `carrier-only` |
| W15-A | 2026-11-28 16:59:34 | #723 merged: `mode.DEFAULT` is `carrier-only`, and `open_transport` builds the carrier alone |
| coordinator | 2026-11-28 21:45:08 | `fabric-ctl user interweave-mode --mode carrier-only`: "set carrier-record -> carrier-only". `fabric-ctl all interweave`: 31 of 31 `carrier-only`, 0 stranded, every channel ok |
| distribution | 2026-11-28 ~21:50 | `fabric-ctl all upgrade fabric`: 31 of 31 on 5904fb199 (22 upgraded, 9 already current) |

## A new roster row reached no peer

`fabric-ctl all status`, run before the upgrade, printed "InterWeave:
not sent to develop-qzapp/accountant-ee-blueteam-ou (the daemon refused
it: peer-untrusted); the relay carries those".

- **Cause.** The coordinator's `config.yaml` (the profile's, dated
  2026-11-26 20:16) did not hold the accountant's PeerId. A fresh
  `gzcoord-carrier render-config` from the same tree held it twice.
  Every other account's file had also been rendered before #726. Only
  an `interweave-start` renders the file; neither `upgrade fabric` nor
  the new account's provisioning does.
- **Fix.** `fabric-ctl user interweave-start` answered "re-rendered;
  daemon active, client active", and the client logged "31 valid roster
  row(s)". The next `fabric-ctl accountant-ee-blueteam-ou presence` had
  no "relay only" line.
- **Control.** The same presence before the fix read "relay only". The
  accountant's InterWeave replies to the earlier asks arrived together
  at 21:48:16Z as `no-waiter` (the coordinator's
  `control-arrivals.jsonl`): queued while untrusted, delivered after the
  restart. `fabric-ctl accountant-ee-blueteam-ou interweave-start`
  answered "already running": its own file was current.
- **Fleet.** `fabric-ctl all interweave-start` re-rendered 29 pairs. The
  coordinator and the accountant were already current. The read-back
  afterwards: 31 `carrier-only`, channel ok, 0 stranded. `fabric-ctl all
  presence` answered with no relay-only line.

Still open: the accountant's relay replies read `unauthenticated`.
Its signing key is the owner's step from its registration. The relay
carries control only now, so this does not affect the data plane.

The raw read-backs are kept in the coordinator's state, under
`j918-switch-2026-11-27/` and `j918-switch-2026-11-28/`.
