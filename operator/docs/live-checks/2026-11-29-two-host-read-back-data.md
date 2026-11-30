# 2026-11-29 — the two-host read-back: messages cross between develop-qzapp and fabric-h2 both ways; control does not yet

**Decides:** GZCoord messages travel over InterWeave between a login
on develop-qzapp and one on fabric-h2, in both directions. Each one
reaches its addressee's inbox with its receipt returned, and the relay
plays no part. fabric-h2 cannot reach the relay at all. The return path
rides the connection develop-qzapp opened, as ADR-064 rule 1 designs:
fabric-h2 dials nobody. This was the run's first measurement (ADR-069
rule 2), and it passes.

`fabric:control` does **not** yet reach the fabric-h2 login. Its agentd
receives develop-qzapp's control requests and drops each one, because a
second copy of the old hostless-row rule survives in the control link
(below). So W10's leftover and D9 are half met: data passes, and control
waits on that fix.

**Who, from where:** fabric-coordinator (`user` on develop-qzapp). The
fabric-h2 side ran as `fabric-probe-h2` (agent 01a226fd, role
python-dev, no Claude session), placed by #733 and given its roster row
by #735, through `fabric-host fabric-h2 run --as fabric-probe-h2`.
Main was c97b801da on both hosts: op's checkout, the probe's clone and
the coordinator's.

## Setup that the run needed

- **The probe's carrier.** `new_agent.py fabric-probe-h2 python-dev
  --no-claude-account --host fabric-h2` exited 0 after #735 merged:
  `7d. roster row valid`, `7e. agent-fabric-agentd and the carrier's
  units started`. On fabric-h2 its daemon listens on `0.0.0.0:47132`.
- **develop-qzapp's running daemon learned the new row only by hand.**
  A daemon started before the row merged keeps its old config:
  `fabric-ctl all upgrade fabric` does not re-render a running pair's
  config until python-dev-01's #727 lands. So the coordinator ran:

      gzcoord-carrier render-config --write ~/.config/interweave/profiles/gzcoord/config.yaml
      systemctl --user restart interweave-daemon@gzcoord.service

  The diff against the old config added the new row's dial,
  `/ip4/195.69.140.18/tcp/47132/p2p/12D3KooWQ4dg…`, to `peers`; the
  renderer also adds its PeerId to `allowed_peers`, a line this record
  did not quote. The carrier came
  back as `up as develop-qzapp/user, profile gzcoord, 32 valid roster
  row(s)` at 16:20:41Z. Before this, at 16:10Z, a control send to the
  probe had been refused by the daemon as `peer-untrusted`.
- **Runs as the account need XDG_RUNTIME_DIR.** `fabric-host … --as`
  does not set it, so `gzcoord-carrier status` refused ("XDG_RUNTIME_DIR
  is not set") until `export XDG_RUNTIME_DIR=/run/user/$(id -u)`.

## The run

1. **Control: fabric-h2 cannot reach the relay.** At 16:18:55Z, as
   `fabric-probe-h2` on fabric-h2,
   `curl -s -o /dev/null -w %{http_code} -m 5 http://127.0.0.1:8765/`
   printed `000` and exited 7. Its
   agentd logs `relay unreachable at http://127.0.0.1:8765 … Connection
   refused`. Whatever reaches the probe came over InterWeave.
2. **develop-qzapp → fabric-h2.** INFO `01a2281c-232b-7b23-94b3-5524c3e911f1`,
   `TO: fabric-h2/fabric-probe-h2`, was sent at 16:21:14Z
   (`gzcoord-send … --force`, since the probe runs no session; the
   presence check said the probe's control agent "did not answer within
   6 s"). Afterwards the probe's carrier counted `received: 1`,
   `receipts_out: 1`, and the coordinator's counted `receipts_in: 1`,
   `outstanding: []`.
3. **fabric-h2 → develop-qzapp.** INFO `01a2281d-1b37-791a-a88e-ac4c92dc2985`,
   composed and sent as `fabric-probe-h2` on fabric-h2 at 16:22:24Z
   (`FROM: fabric-h2/fabric-probe-h2`, `ROLE: python-dev`), was
   delivered by the coordinator's inbox watch at 16:22:27Z, three
   seconds after the send ("InterWeave, from fabric-h2/fabric-probe-h2").
   Both carriers then counted `received: 1`, `receipts_in: 1`,
   `receipts_out: 1`, `outstanding: []`.
4. **Control: no answer.** `fabric-ctl fabric-probe-h2 status` at
   16:23:06Z and 16:24:51Z printed `fabric-probe-h2  no answer` (exit
   1). The probe's agentd log, read on fabric-h2 with
   `sudo journalctl _UID=<its uid>` because the account cannot read its
   own journal, shows one line per request:

       agentd: interweave: dropped a message from a PeerId the roster does not hold (12D3KooWKtavJDsdJ65uM6z9GZr8mHnBPEmLYEHYi3HKwfdqNKDa)

   That PeerId is the coordinator's own hostless roster row (`user`).
   The probe's send in step 3 also warned that presence is unknown:
   "not sent to develop-qzapp/user (no roster row)".

## Why control fails, read from the code (not run)

`tools/fabric/gzcoord/carrier/control_link.py`, `Directory._load`,
builds each row's address as
`f"{r.get('host') or self._host}/{r['login']}"`. A hostless row is put
on the reader's own host. On fabric-h2 that makes the coordinator's
row `fabric-h2/user`, which no host places, so nothing is mapped. #729
moved `roster.row_host` to the coordinator's host (ADR-064 A
2026-11-29), but this second copy of the rule did not move with it.
The fix is python-dev's (REQUEST 01a22821 to python-dev-03). Once it is
distributed, the control half is re-run and recorded beside this one.

## What was not verified

- Control in either direction: it fails as above, so `fabric-status`
  run as the probe reading its inbox from the carrier was not taken as
  a control result.
- A message between fabric-h2 and any develop-qzapp login other than
  the coordinator's. Those daemons still run their pre-#735 configs and
  hold no dial or allowlist entry for the probe until #727 or a
  restart.
- The journal import's "!" line from python-dev-03's list. W15
  (50a144b3c) deleted the import and its bootstrap step, so there is no
  such line to read.
- The Fleet Deck tab for the probe: agent-fabric-fleetdeck#65 is
  merged but not installed on this host.

## What follows

- **The control-link fix (python-dev-03), then the control half re-run.**
- **#727 (python-dev-01).** Until it lands, every new roster row needs
  each running daemon re-rendered and restarted by hand.
- **The runbooks.** The new-host and new-agent runbooks (j1156, j1157)
  take three steps from this run: the manual re-render, the
  XDG_RUNTIME_DIR for `--as`, and reading an account's journal as root.
