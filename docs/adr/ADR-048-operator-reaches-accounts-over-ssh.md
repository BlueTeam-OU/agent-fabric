# ADR-048 — The operator reaches agent accounts over ssh

**Date:** 2026-10-09
**Status:** Accepted
**Ratified:** owner, 2026-10-13, in the session ("record adr accepted", answering which Proposed records to accept)
**Decision Makers:** the owner (ssh for the deck's panes, the forced command, the Qubes split); drafted by fabric-coordinator
**Scope:** `runtime/provisioning/moveto/enter-ssh`, `runtime/provisioning/platform/qubes/ssh-template.sh`, `runtime/provisioning/platform/qubes/ssh-operator.sh`, `runtime/provisioning/platform/qubes/ssh-restore.sh`, `tools/fabric/provisioning/ssh_host.py`, `tools/fabric/provisioning/ssh_add_login.py`, `tools/fabric/ssh_hosts.py`, `bin/fabric-ssh-hosts`, the harness pane's `--wait` and its one `--resume` exception (`tools/fabric/control/harness_pane.py`, `tools/fabric/control/harness_restart.py`), the `sshd` property of a host in `runtime/hosts/registry.json`; how the operator's panes enter an account
**Pillar:** P3
**Class:** engine
**Evidence:** docs/live-checks/2026-10-09-ssh-operator.md, docs/live-checks/2026-11-04-harness-restart.md

## 1. Context and Problem

The operator, the owner at the `user` login's Fleet Deck, enters an
agent account for three kinds of pane: a shell, the harness (`--wait`,
`--resume`) and the status pane (`--watch`). Today every one of them is
`moveto`, which is `sudo -n -u <login>` from `user`. That makes the deck's
every pane depend on `user`'s unrestricted sudo, gives the entered process
sudo's reset environment rather than the account's own (`enter` is a
login shell, so the account's login files do run).

Every account of the fleet lives on one host today, a Qubes AppVM
(`develop-qzapp`, Fedora), where only `/rw` (`/home`, `/rw/config`,
`/usr/local`) persists and `/etc` and `/usr` come back from the
TemplateVM at every boot. openssh-server is not installed there.

## 2. Decision

The operator reaches each agent account over ssh to the loopback address,
with one operator key whose every use is fenced by a forced command,
`enter-ssh`, that does one of five things and nothing else. sshd takes
keys only from a root-owned directory, so no agent can add a key to its
own account. The host key is pinned in the host registry from a read on
the host, and `known_hosts` is generated from the registry. sudo stays as
the break-glass path. On Qubes the package comes from the TemplateVM and
everything else is saved under `/rw/config` and restored at boot.

## 3. Alternatives Considered

- **Keep sudo for the panes.** Rejected: every pane rides the operator's
  full sudo, and the entered shell gets sudo's reset environment rather
  than the account's own.
- **A restricted sudoers rule per account** (`user ALL=(<login>) NOPASSWD:
  /usr/local/share/moveto/enter`). Rejected: sudo still resets the
  environment, and sudoers lives in `/etc`,
  which needs the same `/rw` restore as sshd without sshd's per-key fence.
- **`~/.ssh/authorized_keys` in each account.** Rejected: the account owns
  that file, so an agent could add a key of its own to itself, or drop
  the `restrict` from the operator's.
- **`ssh-keyscan` to fill `known_hosts`.** Rejected: it trusts whatever
  answers on the first contact, which is what pinning exists to refuse.
- **Installing openssh-server from the AppVM.** Rejected: `/usr` is reset
  at boot; a package installed there is gone on the next one.
- **Reusing the registry's `ssh` property** for the host's sshd. Rejected:
  `ssh` is already the coordinator's destination for a host's operator
  account, and `null` there means "the host this registry is read on"
  (fleet, new-agent and lint read it so); giving the local host an object
  would turn it into a remote one. The host's sshd is its own property,
  `sshd`.

## 4. Rationale

A forced command in a root-owned `authorized_keys` file is the fence ssh
gives per key: whatever the client asks, sshd runs that command, with the
request in `SSH_ORIGINAL_COMMAND`, and `restrict` turns off every
forwarding, the agent, X11, user-rc and the pty for that key even if the
server configuration were loosened, and `pty` gives back the one the panes
need. Accepting five exact words, compared whole,
leaves no parsing to get wrong. The argument reaches `enter` as a
positional parameter of a login shell, so it is never shell text.

The forced command, and the `enter` it runs, are root-owned installed
copies, never an account's checkout, which is the agent's to write.
`enter-ssh` is installed `root:root 0755` in
`/usr/local/libexec/agent-fabric/`, and it runs the `enter` named by the
one line of the root-owned `enter-ssh.conf` beside it, moveto's
installed `/usr/local/share/moveto/enter` (`install.sh`); it refuses to
run unless both are owned by root and not writable by group or others. A
file, not an environment variable, names it: nothing a client sends
reaches it, and a test installs its own copy beside its own conf. Without
moveto installed the provisioning refuses; it never falls back to a
checkout's `enter`.

The account's login files (`~/.bash_profile`, `~/.bashrc`) run first, in
the login shell, before `enter`, and may replace it. What the root-owned
pair guarantees is only that the operator's key opens one of the five
modes through that login shell; the pane then shows what the account makes
it show, as on the sudo path, and so does its checkout's bootstrap. The
operator treats an agent's pane as that agent's, never as a trusted
channel.

Loopback-only listening keeps the single-host deployment unreachable from
the network: the fence is the address, then `AllowUsers`, then the key,
then the forced command.

## 5. Binding Rules

1. sshd on a single-host deployment listens on `127.0.0.1` only. It takes
   public keys only: no password, no keyboard-interactive, no root login.
   No forwarding of any kind (TCP, stream-local, agent, X11), no tunnel,
   no gateway ports. `AllowUsers` names exactly the logins the registry
   places on that host. Loopback is exempt from OpenSSH's per-source
   penalties (`PerSourcePenaltyExemptList 127.0.0.1,::1`) and
   `MaxStartups` admits the deck's burst (100): every client is local and
   authenticates by key alone, so a penalty would only lock the deck out
   (A 2026-10-13). The settings live in one drop-in,
   `/etc/ssh/sshd_config.d/50-agent-fabric.conf`, and `sshd -t` passes
   before sshd is enabled or restarted.
   A host reached over `ssh` is the exception to
   loopback (A 2026-11-11). Its sshd listens on the address its
   registry entry's `sshd` names, and it also carries the coordinator's
   way to the operator account (the entry's `ssh`). The drop-in there
   adds the operator login to `AllowUsers`. Its keys file holds the
   coordinator's key with `restrict` and a `from=` naming
   the network the coordinator's host's address is drawn from, as that
   host sees it (A 2026-12-13): an address leased on that network moves,
   and a `from=` naming one address refuses the coordinator the day it
   does. The network is the narrowest that holds every address the
   coordinator's host is leased there, never any address; `ssh_host.py
   --from` takes it, an address or a CIDR network (#886). The keys line
   has no forced command, because hostexec runs a command line. The operator MAY also
   be a login placed there (A 2026-12-02): `AllowUsers` names it once,
   and its one keys file holds two lines, the coordinator's line first
   and then the deck's line of rule 3. sshd takes the first offered key
   that matches either line, so hostexec is to offer the coordinator's
   key alone, and no deck key is the coordinator's. `ssh_host.py` has
   merged the two lines since #752, and hostexec passes
   `IdentitiesOnly` since #756, which keeps out the keys an agent
   holds; without a named identity (`-i`) ssh still offers the
   client's default-path keys, so a deck key kept under one of those
   names is offered too.
   No per-source penalty
   exemption goes beyond loopback. Until the drop-in is applied there,
   the entry's `sshd` pins the host keys of the distribution's own sshd,
   and nothing enters an account through it, placed or not
   (A 2026-12-01): an account placed there is entered by `moveto` alone
   until rule 6's apply has run and been proved.
2. `AuthorizedKeysFile` is `/etc/ssh/authorized_keys/%u`: a directory
   `root:root 0755`, one file per placed login, `root:root 0644`. No
   account's own `~/.ssh/authorized_keys` is read.
3. Each file holds the one operator key, with
   `command="/usr/local/libexec/agent-fabric/enter-ssh",restrict,pty`;
   only an operator's own file adds the coordinator's line before it,
   as rule 1 says (A 2026-12-02). That
   `enter-ssh` and its `enter-ssh.conf` are `root:root` (0755, 0644); the
   conf names moveto's installed `enter`, and no path in a forced command
   or a conf is in an account's home.
   The operator key is made by the owner as `user`
   (`ssh-keygen -t ed25519 -f ~/.ssh/fabric_deck`), with a passphrase,
   loaded into ssh-agent; the provisioning script takes its public half
   as an argument and never generates a key.
4. `enter-ssh` accepts exactly one of `--wait`, `--watch`, `shell`,
   `--resume`, `attach` in `SSH_ORIGINAL_COMMAND`, compared whole: nothing
   else, no second word, no metacharacter, no newline. It runs `enter` in a
   login shell of the account (`bash -lc`) with the word passed as a
   positional parameter, never placed in the command string; `attach`
   reaches `enter` as its mode `--attach`, which draws the pane of the
   account's own FleetDeck server (`agent-fabric-harness.service`) instead
   of starting a session, so the session outlives the connection. That
   pane runs `enter --wait`, at a boot, a crash restart and `harness-start`
   alike, with one exception (A 2026-11-04): after `fabric-ctl <login|all>
   harness-restart`, which restarts the unit only when every session of the
   account is idle and one account at a time, the one pane step that follows
   runs `--resume`. The account itself writes the one-shot marker in its own
   state directory (`harness_pane.py mark-resume`); the step consumes it, a
   marker older than ten minutes or unreadable reads as none, and a restart
   that fails removes it, or, when that removal fails too, leaves it to lapse
   ten minutes after it was written. Anything else is one line on stderr and
   exit 2.
5. A host's sshd is `sshd` in its registry entry: `null` (or absent) until
   provisioned, then `{"address", "port", "host_keys"}`, `host_keys` the
   host's public keys as `<type> <base64>`. The keys are read on the host
   from `/etc/ssh/ssh_host_*_key.pub` (the provisioning script prints
   them) and pinned by fabric-coordinator; `fabric-ssh-hosts check <host>`
   compares the pin with the host and fails on any difference.
   `known_hosts` is generated from the registry
   (`fabric-ssh-hosts known-hosts`), never from `ssh-keyscan`. The shape
   is held by the hosts schema.
6. On Qubes the split is by what persists, and provisioning is two
   phases, because openssh-server reaches the AppVM only with the restart
   that follows the template's change, and that restart is the test.
   The TemplateVM gets the package only (`ssh-template.sh`: `dnf install
   -y openssh-server`, then sshd explicitly disabled, since the
   distribution's preset may enable it), never our configuration and
   never a running sshd, so no other AppVM on that template changes.
   Phase one, `ssh-operator.sh` in the AppVM, runs no package manager and
   needs no sshd: it stages under `/rw/config/agent-fabric-ssh/`
   (root-only) the drop-in, one keys file per placed login, the AppVM's
   host keys, `enter-ssh` with its conf, and a root-owned copy of
   `ssh-restore.sh`, installs one marked, idempotent block in
   `/rw/config/rc.local`, and runs the restore once: it installs
   `enter-ssh` into `/usr/local/libexec/agent-fabric/` (`/usr/local`
   persists on Qubes, through `/rw/usrlocal`) and goes on to sshd only
   when sshd is already there. At every boot the restore reinstalls
   `enter-ssh` and its conf when either is absent or differs from the
   staged copy. The host keys are made once with
   `ssh-keygen` and never regenerated by a re-run: ed25519, ecdsa and
   rsa, all three, because Fedora's sshd-keygen fills any missing type
   at every start of sshd, and `/etc` is fresh at every boot, so a type
   not staged would be a new, unpinned key each time. Phase two, at
   every boot, restores the staged files into `/etc/ssh` with their
   owners and modes (private host keys 0600 root, group `ssh_keys` where
   it exists), runs `sshd -t`, and only then enables and starts sshd;
   with sshd absent it logs one line and does nothing. The key is pinned
   from phase one's output before the restart, and the restart proves it.
   Off Qubes `/etc` persists, and there is one phase
   (A 2026-12-01). `ssh_host.py provision`, run as root on a host
   reached over `ssh`, stages under `/etc/agent-fabric-ssh/` (`root`,
   0700) the drop-in of rule 1's exception, one keys file per placed
   login, the operator's keys file apart in `coordinator_keys/`,
   which apply alone merges into an operator's own placed file, the
   coordinator's line first since #752 (A 2026-12-02),
   `enter-ssh` with its conf, a copy of itself and a `restore.sh` that
   runs it with the distribution's `/usr/bin/python3`; nothing staged
   lives in an account's home, and nothing under `/rw`. It refuses a
   host with no placed login, or one without moveto's `enter`
   installed. Its apply installs `enter-ssh` and its conf, keeps what
   `/etc/ssh` held, writes the drop-in and every keys file into
   `/etc/ssh/authorized_keys/`, runs `sshd -t` and checks the
   effective settings with `sshd -T`, restarts sshd and waits for its
   banner on the pinned address; under `provision` it then waits for a
   fresh publickey login of the operator from the coordinator's
   address with the coordinator's key, read from sshd's journal after
   the restart, which the owner makes from the coordinator's host. The
   apply `restore.sh` runs (for `ssh_add_login.py`) stops at the
   banner, with no such proof. Any failure on the way,
   an interrupt included, puts the kept files back and restarts sshd on
   them; a rollback that itself fails exits 3. Host keys are never made
   or touched there: the registry pins the ones the host has. There is
   no boot step; `ssh_add_login.py` reads the same staging for a newly
   placed login and runs its `restore.sh`.
7. sudo (`moveto`) stays the break-glass path: nothing here removes it,
   and a pane that cannot reach sshd is entered through it.
8. Agents' own ssh keys to fabric accounts stay future (ADR-038): no agent login holds an
   ssh key that reaches another account, and no key but the operator's
   is placed under `/etc/ssh/authorized_keys/`, except, on a host reached
   over `ssh`, the coordinator's key for the operator login, as rule 1
   says (A 2026-11-11); and a `platform-ops` holder's keys to the
   operating account of a project's platform host, which is no fabric
   host and holds no agent account, under ADR-074 §5 rules 3, 4 and 6
   (A 2026-12-13).

## 6. Consequences

- The deck's panes run as the account's login, after its own start-up
  files, without the operator's sudo.
- One more daemon on the host, loopback only; its configuration is
  reapplied at boot on Qubes and checked with `sshd -t`.
- The operator key's passphrase and the host-key pin are the owner's and
  the coordinator's hands; nothing pins a key on its own.
- A new placed login needs the script re-run (its `AllowUsers` and its
  keys file).

## 7. Future Evolution

- `moveto --via ssh|sudo` (ssh by default once provisioned) and the deck
  recognising an ssh pane, with `docs/fleet-deck/tab-states.md` amended.
- moveto's `install.sh` installing `enter-ssh` and its conf beside
  `enter`, under its manifest, so `fabric-status` reports a stale copy;
  until then ssh-operator.sh and its restore install them.
- More than one host: the second host's sshd is rule 1's exception
  (A 2026-11-11), provisioned off Qubes as rule 6 says (A 2026-12-01);
  live on fabric-h2 (`docs/live-checks/2026-12-01-fabric-h2-sshd-off-qubes.md`). Agents' own keys stay with ADR-038.

## 8. Decision Status

Accepted (the header names the owner's word). The live check's read-back is docs/live-checks/2026-10-09-ssh-operator.md.

## References

- ADR-010 (hosts, placement, hostexec), ADR-029 (the control plane),
  ADR-038 (an agent's own keys), ADR-044 (the deck's operator).
- `runtime/provisioning/moveto/enter`, `runtime/provisioning/platform/qubes/agent-fabric-accounts.rc`.
- `docs/live-checks/2026-10-09-ssh-operator.md`.

## Amendments

The body above reads current; each change's full note is in [history/ADR-048-amendments.md](history/ADR-048-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-10-13 | loopback exempt from per-source penalties; MaxStartups above the deck's burst | §5 rule 1 |
| 2026-10-31 | `attach`, the fifth word: the deck attaches to the account's harness pane | §5 rule 4 |
| 2026-11-04 | the harness pane's one `--resume`: after an idle account's `harness-restart` | §5 rule 4 |
| 2026-11-11 | A host reached over ssh listens beyond loopback; the coordinator's key on its operator | §5 rules 1 and 8; §7 |
| 2026-11-12 | rule 1's ssh exception names no host | §5 rule 1: "`fabric-h2` the first" and "develop-qzapp's address" read "a host reached over ssh" and "the coordinator's host" |
| 2026-12-01 | off Qubes: one phase, staged under `/etc/agent-fabric-ssh/`, applied with a lockout guard | §5 rules 1 and 6; §7; Scope |
| 2026-12-02 | an operator that is also a placed login: one keys file, the coordinator's line then the deck's | §5 rules 1, 3 and 6 |
| 2026-12-13 | the coordinator's `from=` names a network, not one address | §5 rule 1 |
| 2026-12-13 | rule 8: platform-ops' keys to a project's platform hosts (ADR-074) | §5 rule 8 |
