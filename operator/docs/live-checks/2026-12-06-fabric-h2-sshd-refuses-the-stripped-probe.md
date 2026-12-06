# fabric-h2: sshd refuses the stripped fabric-probe-h2 (2026-12-06, j54)

**Measured by:** fabric-coordinator as `operator-fabric-h2` on fabric-h2,
fabric-h2's operator login, reading sshd's journal and configuration as
root through `fabric-host fabric-h2 run --as root`. The host's clock is
+04; every time below is UTC.
**Decides:** that fabric-probe-h2's strip on fabric-h2 is finished. The
2026-12-05 strip (j7) locked the account but left two ways in that sshd
still honoured. `ssh_host.py provision` closed both. A login's strip
therefore ends with a restage by `ssh_host.py` once its placement is
gone; a hand `rm` under `/etc/ssh` is not the way.

## Before

- 2026-12-05 ~20:55Z, j7 stripped fabric-probe-h2 the way op was
  stripped: uid 1001 kept, password locked, shell `/sbin/nologin`.
- Two things were missed:
  - `/etc/ssh/authorized_keys/fabric-probe-h2`, root-owned, so a
    `find -user` sweep does not see it. It held the deck's key
    (`SHA256:8RrfcD2O…`), forced to `enter-ssh`.
  - `AllowUsers` in `/etc/ssh/sshd_config.d/50-agent-fabric.conf`,
    which `ssh_host.py` writes from the placement.
- sshd's journal from the strip to the restage shows 3864
  `Accepted publickey for fabric-probe-h2 from 10.10.10.2` lines, all
  with that key. The first is at 21:01:10Z, the last at 04:02:39Z on
  12-06, about ten a minute at first. `nologin` closed each session.
  None followed after 04:02:39Z: the deck stopped trying before the
  restage, for a reason not read back here.

## Steps

1. The restage (j58, requested by develop-qzapp/user in REQUEST
   01a24ad3). At 10:28Z, `tools/fabric/provisioning/ssh_host.py
   provision` ran as root from origin/main 2a38b0be1 and kept its
   change. The journal shows sshd stopped and restarted at 10:28:45Z,
   `Server listening on 192.168.200.79 port 22`.
   Its proof came 16 s after the restart:
   `Accepted publickey for operator-fabric-h2 from 10.10.10.2` with the
   deck's operator key, `SHA256:1M6QTE3I…`.
2. What sshd honours now, read back at 13:21Z:
   - `sshd -T`: `allowusers operator-fabric-h2`,
     `authorizedkeysfile /etc/ssh/authorized_keys/%u`,
     `listenaddress 192.168.200.79:22`.
   - `50-agent-fabric.conf`: `AllowUsers operator-fabric-h2`.
   - `/etc/ssh/authorized_keys/` holds `operator-fabric-h2` alone, with
     mtime 10:28Z. `sync_keys` removed `fabric-probe-h2`.
   - `/home/fabric-probe-h2/.ssh` does not exist. `passwd -S`: `L`,
     shell `/sbin/nologin`.
3. The refusal, active, at 13:21:49Z. From operator-fabric-h2, the same
   `ssh -o BatchMode=yes -o IdentitiesOnly=yes` was run to
   `192.168.200.79` with no usable key, once as each login:
   - As `fabric-probe-h2`: `User fabric-probe-h2 from 192.168.200.79 not
     allowed because not listed in AllowUsers`, then `Connection closed
     by invalid user fabric-probe-h2 … [preauth]`. sshd refused the login
     before any key was looked at.
   - The control, as `operator-fabric-h2`: `Connection closed by
     authenticating user operator-fabric-h2 … [preauth]`. Here sshd took
     the login and looked for a key. So the refusal above is AllowUsers
     and nothing the client did.
   Both clients exited 255 with `Permission denied (publickey)`. The
   client cannot tell the two cases apart; only the journal can.

## Not verified

- Why the deck stopped connecting as the probe at 04:02:39Z. A deck tab
  that still holds the probe now meets the refusal of step 3. No such
  attempt from 10.10.10.2 was seen in the journal.
- That no other login on fabric-h2 has a root-owned key file the j7
  sweep would also have missed. `/etc/ssh/authorized_keys/` now has one
  file only, but other hosts were not read.
