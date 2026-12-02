# 2026-12-01 — fabric-h2's sshd is ADR-048's: ssh_host.py provision, proved and kept

**Decides:** ADR-048 rule 6's off-Qubes procedure (A 2026-12-01) is
live on fabric-h2. sshd there now offers public keys only. It admits
`op` with the coordinator's key from 10.10.10.2, and `fabric-probe-h2`
with the deck's key forced to `enter-ssh`. The host keys pinned in the
registry did not change. The deck's path into `fabric-probe-h2` was
exercised later the same night, from the owner's deck tab (the last
section below).

**Who, from where:** the owner ran the root steps from develop-qzapp
(`/run/user/1000/j1154/h2-sshd.sh`, fabric-coordinator's j1154).
fabric-coordinator (`user`) made the read-back. op's checkout on
fabric-h2 was at main 32b50c237, which holds #737 (ssh_host.py, 2 work
and 5 fix commits). fabric-h2's clock is local time, UTC+4.

## Before

- `$SSH_CLIENT` in a `fabric-host fabric-h2 run` read `10.10.10.2`.
  sshd's journal held 145 accepted publickey logins for op over 14 days,
  all from 10.10.10.2. ADR-048's 2026-11-11 amendment note says
  10.10.10.3; the run used the address read live.
- `ssh_host.py provision --dry-run`, run as op, printed `AllowUsers op
  fabric-probe-h2` and `ListenAddress 192.168.200.79`. It refused one
  thing: `no /usr/local/share/moveto/enter`.
- The day's earlier note (j1153) recorded that sshd offered password and
  gssapi.

## The run

1. `sudo runtime/provisioning/moveto/install.sh` printed `moveto
   installed to /usr/local`.
2. `sudo /usr/bin/python3 -I tools/fabric/provisioning/ssh_host.py
   provision --from 10.10.10.2 …` waited for a fresh login of op with
   key `SHA256:1M6QTE3I9ObbSSE05ofRLBihOIMQHFvvOdoVniM8GR8`. At +30 s
   the script ran `fabric-host fabric-h2 check`, which printed
   `answers as fabric-h2`. Provision then printed `ssh_host: done` and
   exited 0.

## After

- `fabric-host fabric-h2 check` printed `answers as fabric-h2` again.
- On fabric-h2, `bin/fabric-ssh-hosts check fabric-h2` printed `match`
  and exited 0. The host-key pin holds.
- `systemctl is-active sshd` printed `active`.
- `/usr/local/libexec/agent-fabric/enter-ssh` (0755) and
  `enter-ssh.conf` (0644) are root-owned, as is
  `/usr/local/share/moveto/enter`.
- From develop-qzapp, `ssh -o PreferredAuthentications=none` as
  `nobody` and as `op` both got `Permission denied (publickey)`. Only
  publickey is offered; password and gssapi are gone.

## Not verified

- A deck pane into `fabric-probe-h2` through `enter-ssh`, at the time
  of this run: the owner's agent-loaded `fabric_deck` key was not in the
  coordinator's session. Measured later the same night (the last
  section).
- Whether any other ssh path into fabric-h2 existed before this run.
  The auto-mode classifier refused a sudo read of other accounts' key
  files. From now on, sshd admits no login that `AllowUsers` does not
  name.

## Later the same night: the deck tab

- `fleet-deck/install` (the owner, herdr 7c7160f3) handed over the deck
  server only. The controller that builds the tabs kept running from
  09:11 with the old tab list, so no `fabric-probe-h2` tab was made. The
  owner's `fleet-deck restart` brought the tab.
- The tab entered over ssh. Its harness pane then printed `moveto: no
  harness unit here: /usr/local/bin/agent-fabric-fleetdeck is not
  installed` and the connection closed. On fabric-h2 the account's
  `agent-fabric-harness.service` was enabled, but its
  `ConditionPathExists` was unmet.
- The coordinator copied develop-qzapp's binary (0.10.0, sha256
  3e9b1073…) to the operator by scp. It needs glibc 2.39, and fabric-h2
  has 2.39. The owner then ran `install_fleetdeck.py --from` it as root,
  and `systemctl --user start` as the account: `active`.
- The tab's harness pane then showed the account's harness, Ori, at its
  OpenRouter sign-in. That is the deck entering an account on another
  host through ADR-048's sshd and `enter-ssh`, end to end. Runbook step
  20 now lists the binary first.
- Aside: develop-qzapp's own `/usr/local/bin/agent-fabric-fleetdeck`
  (2026-11-02) does not match its manifest (2026-10-31, build
  6548d1a8). It was replaced outside `install_fleetdeck.py`.
