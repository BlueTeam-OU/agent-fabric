# 2026-11-29 — the two-host read-back, control half: fabric-ctl reaches the fabric-h2 login over InterWeave

**Decides:** `fabric:control` from develop-qzapp reaches an agentd on
fabric-h2 and is answered, over InterWeave alone. fabric-h2 cannot
reach the relay, so no answer could have come any other way. With the
data half (`2026-11-29-two-host-read-back-data.md`), W10's leftover and
D9 are met: a login on fabric-h2 sends to and receives from one on
develop-qzapp, and fabric-ctl reaches it.

**Who, from where:** fabric-coordinator (`user` on develop-qzapp), as
in the data half. Main was 887dc4fe4 on every account and on fabric-h2.
That is #736 (python-dev-03's j195), merged on fabric-coordinator's
word and distributed with `fabric-ctl all upgrade fabric`. op's
checkout and fabric-probe-h2's clone were pulled by hand: control did
not reach the probe yet, so the upgrade could not. The probe's agentd
was restarted with `systemctl --user restart agent-fabric-agentd`, run
as the account.

## What was fixed between the halves

The data half found the probe's agentd dropping every control request
with "dropped a message from a PeerId the roster does not hold". The
reason was that `control_link.Directory` put a hostless roster row on
the reader's own host. #736 makes it take the host from `roster.row_host`
(ADR-064 A 2026-11-29). Two suite cases fail on the old line.
python-dev-03 found no other hand-built `<host>/<login>` in
`tools/fabric/`.

## The run

1. **The upgrade itself, 17:0x Z.** `fabric-ctl all upgrade fabric`
   upgraded the 31 develop-qzapp accounts. fabric-probe-h2 printed
   `no answer`, because it was then on the pre-#736 code. The run also
   logged "the operator's agentd closed the connection", since the
   coordinator's agentd restarts onto new code after the upgrade.
2. **Status, 17:16:19Z.** `fabric-ctl fabric-probe-h2 status` printed:

       fabric-probe-h2  ok  -  no-credentials  python-dev  -  887dc4fe4  claude 2.1.322  managed DRIFTED

   `no-credentials` is expected: the throwaway has no Claude account.
   `managed DRIFTED` is fabric-h2's managed snapshot, which is at
   ea9eff5dd while main has moved on (ADR-043; the owner's root
   install).
3. **The probe's side.** Its agentd log, read as root on fabric-h2
   (`sudo journalctl _UID=<uid>`; fabric-h2's clock is UTC+4), shows
   one answer per request and no drop:

       agentd: answered identity for develop-qzapp/user (01a22846) (via interweave)
       agentd: answered deaf for develop-qzapp/user (01a22846) (via interweave)
       agentd: answered secrets-sync for develop-qzapp/user (01a22849): synced
       agentd: answered status for develop-qzapp/user (01a2284e) (via interweave)

   The secrets-sync was the upgrade's own step, so the action ops
   signed by the coordinator's key are accepted on fabric-h2 as well
   as the read ops.

## What was not verified

- An action signed by fabric-h2's own operator key (`op`, A
  2026-11-29), ordered from fabric-h2.
- The two `gateway` answers in the log carry no "(via interweave)".
  Where they went is not traced. They are answers to the same requests
  as the lines beside them.
- Control from any develop-qzapp login other than the coordinator's.
  Their daemons still ran configs without the probe until #727 or a
  restart (see "After #727").

## After #727

#727 merged at 17:51Z and the coordinator ran `fabric-ctl all upgrade
fabric` twice (the first ended 17:56Z, the second ran 17:58-18:05Z).
python-dev-01 read its own account back (REPLY 01a2287f): its gzcoord
`config.yaml` holds fabric-probe-h2's PeerId twice (`grep -c`: 2), its
mtime is 18:00:52Z, and `interweave-daemon@gzcoord` has been active
since 18:00:53Z. So the second upgrade re-rendered it and restarted
the daemon. The upgrade table did not show it (#738). The other
develop-qzapp accounts were not read back.

## What follows

- **The report to the owner** of what remains before agents live on
  fabric-h2, as it stood before "After #727": #727, the ADR-048 ssh staging (j1154), the Fleet Deck
  install, op's managed snapshot, the VM's size, and the runbooks
  (j1156, j1157).
- **python-dev-03 and python-dev-04's re-pointed jobs** (j158, j147,
  j148; j127) can run against fabric-probe-h2 now.
