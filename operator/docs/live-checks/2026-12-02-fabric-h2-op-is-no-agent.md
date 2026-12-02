# 2026-12-02 — fabric-h2's op is no agent: a local console account

**Decides:** ADR-069 A 2026-12-02 (§5 rule 2): `op`, fabric-h2's old
operator and the VM's install-time login, stays a local console
account for a person, not a placed login (no ADR-044 kind), and holds
nothing of an agent's on the host, as far as the reads below go. Its
sudoers file, agent and ssh keys, synced secrets and checkout are off
the host; its store takes no write and is archived. It keeps the account, `wheel` and a password the
owner set.

**Who, from where:** the owner ran the root steps from develop-qzapp
(`/run/user/1000/j1216/retire-op.sh`, fabric-coordinator's j1216),
through `operator-fabric-h2`'s passwordless sudo. fabric-coordinator
(`user`) read the host before and after and made the GitHub changes.

## Before (~10:30Z)

- `id op`: uid 1000, groups `op` and `wheel`; `passwd -S op`: a
  password set at install, which nobody held; root's password locked.
- Sessions: op on tty1 (seat0) since 2026-11-11, its user manager, and
  four sshd sessions with no terminal (54, 68, 82, 229), the last of
  them holding gpg-agent, scdaemon and keyboxd.
- `/etc/sudoers.d/agent-fabric-op`: `op ALL=(ALL) NOPASSWD: ALL`.
- `/home/op`: `.gnupg` (op's agent key), `.ssh` (`authorized_keys` of
  2026-11-11, the store key pair, `known_hosts`),
  `.config/agent-fabric/{secrets.env,env.sh}`,
  `.local/share/agent-fabric/secrets`, `.local/state/agent-fabric`,
  `.local/state/gh`, `.cache/j1154`, `projects/agent-fabric`; `.bashrc`
  sourcing `env.sh`. `/run/user/1000/gnupg`.
- GitHub: op's store, `BlueTeam-OU/fabric-agent-01a22669-…`, private,
  not archived, one write deploy key (171471304, made 2026-11-29).
- sshd already refused op (AllowUsers since the operator's apply,
  `2026-12-02-fabric-h2-operator-is-operator-fabric-h2.md`).

## The run

1. By fabric-coordinator: the deploy key deleted
   (`gh api -X DELETE …/keys/171471304`) and the store archived
   (`gh repo archive`).
2. By the owner: a new password for op, read on develop-qzapp without
   echo and given to `chpasswd` over ssh's stdin (the coordinator's key
   is `restrict`, so `passwd` had no terminal: the first attempt stopped
   there with "PTY allocation request failed", having changed nothing).
3. By the owner, as root on fabric-h2: `gpgconf --kill all` as op; each
   op session with no terminal terminated; the files above removed; the
   `env.sh` line taken out of `.bashrc`; the sudoers file removed;
   `visudo -c` valid.

## After

- `ls /etc/sudoers.d/`: `agent-fabric-operator-fabric-h2` only.
- `id op`: unchanged (uid 1000, `wheel`); `passwd -S op`:
  `P 2026-12-02`. `sudo -l -U op`: `(ALL) ALL`, wheel's rule, which asks
  for that password.
- Sessions: tty1 and the user manager; 82 and 229 in state `closing`
  with no process of their own. `ps -u op`: the user manager, sd-pam,
  the tty1 shell and the user's dbus broker; no gpg-agent, scdaemon or
  keyboxd.
- `/home/op`: `.bash_logout`, `.bash_profile`, `.bashrc`, and empty
  `.cache`, `.config`, `.local/share`, `.local/state`; no `.ssh`, no
  `.gnupg`; `grep -c agent-fabric .bashrc`: 0. `/run/user/1000`: `bus`
  and `systemd`.
- GitHub: the store `isArchived: true`, deploy keys 0.

## The rest of the host (~12:30Z to 12:50Z, after review rounds 1 to 3)

- `findmnt -t xfs,ext4,vfat,tmpfs,btrfs` (12:50Z): `/`, `/boot` and
  `/home` are xfs; `/dev/shm`, `/run`, `/run/user/{1000,1001,1002}` and
  two `/run/credentials/…` are tmpfs. No separate `/tmp` or `/var`.
- `find / -user op` across every filesystem, pruning only `/proc`,
  `/sys`, `/home/op` and `/run/user/1000` (12:50Z): `/dev/tty1` (its
  open console), `/var/spool/mail/op` (0 bytes, `wc -c`, 12:46Z) and
  `/var/tmp/dnf-op-…/` (dnf's cache: logs, a lock,
  `expired_repos.json`); nothing of the fabric's.
- `crontab -l -u op`: none. `loginctl show-user op -p Linger`: `no`;
  `/var/lib/systemd/linger/`: `fabric-probe-h2`, `operator-fabric-h2`.
- `find /usr/local /etc -lname '/home/op/*'`: nothing.

## Not verified

- A console login with the new password: the owner's to try, on the
  Proxmox console.
- op's key stays in `identities/keys/lineage.json`: a birth record. No
  code path was read for whether a store write signed by a retired key
  would still verify; the key's only copy on the host is gone, and its
  store takes no write.
