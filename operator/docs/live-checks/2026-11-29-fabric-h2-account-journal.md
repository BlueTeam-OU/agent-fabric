# 2026-11-29 — a fabric-h2 account runs as itself and reads its own journal, after #739 and one flush by hand

**Decides:** two of the gaps the two-host read-back found on fabric-h2
are closed for running accounts. `fabric-host <host> run --as <login>`
gives the account its user manager without an export by hand. An
account reads its own journal once `fabric-host <host> persist` has
run and journald has been flushed to `/var/log/journal`. On a fresh
host the flush was still by hand: persist's restart alone did not do
it (REQUEST 01a22916 to python-dev-03). #740 (python-dev-03's j198)
merged after this run and makes persist flush; it has not been run on
a host yet.

**Who, from where:** fabric-coordinator (`user` on develop-qzapp). Main
was 1c1d1872a, which holds #739 (python-dev-03's j196, merged
18:57Z on fabric-coordinator's word). It was distributed with
`fabric-ctl all upgrade fabric`: every account `upgraded` or `current`
at 1c1d1872a, fabric-probe-h2 included. op's checkout on fabric-h2 was
pulled by hand to the same commit. fabric-h2's clock is local time,
UTC+4.

## The run

1. `fabric-host fabric-h2 run --as fabric-probe-h2 -- bash -c 'echo
   XDG=$XDG_RUNTIME_DIR; systemctl --user is-active
   interweave-daemon@gzcoord.service; journalctl --user -n1'`:
   - `XDG=/run/user/1001`, `active`: the user manager is reached with
     no export. Before #739 the same `systemctl --user` refused.
   - `No journal files were opened due to insufficient permissions.`
     The control for step 3: persist had not run yet.
2. `fabric-host fabric-h2 persist`, as fabric-coordinator, through op's
   sudo; no owner step. The sysctl and firewall lines say `already`.
   The journal line says `systemd-journald restarted and did not open
   /var/log/journal/614e3220…: accounts still have no journal of their
   own`. After it:
   - `/var/log/journal` exists, root:systemd-journal, `drwxr-sr-x`,
     empty. SELinux is enforcing; the directory's label is `var_log_t`.
   - `systemd-analyze cat-config systemd/journald.conf` shows the
     drop-in read: `Storage=persistent`, `SplitMode=uid`.
   - journald's own log after the restart says `Runtime Journal
     (/run/log/journal/…)` and shows no flush request. At boot on
     2026-11-11 it had logged `Received client request to flush runtime
     journal`, which systemd-journal-flush.service sends; a restart
     does not send it.
   - systemd 257 (257-23.el10_2.1.alma.1). `getfacl` is not installed,
     so no ACL was read.
3. `sudo -n journalctl --flush`, through op: exit 0.
   `/var/log/journal/614e3220…/` then holds `system.journal` and
   `user-1000.journal` (op).
4. As fabric-probe-h2: `journalctl --user -n1` says `-- No entries --`,
   with no permission error. One line written with `systemd-cat -t
   j196-check` is read back with `journalctl --user -t j196-check`, and
   `user-1001.journal` appears in the directory.

## What it does not show

- persist on a host that has no `/var/log/journal` ending with the
  journal open by itself. #740 does it since; not yet run on a host.
- A reboot of fabric-h2: the flush is at boot there anyway, so the
  journal should stay persistent. Not measured.
- linger: persist printed no linger line in this run. The placement's
  linger was reported by `new_agent.py` step 1 when it was provisioned.
