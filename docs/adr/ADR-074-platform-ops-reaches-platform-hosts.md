# ADR-074 — platform-ops: an agent's own ssh keys reach a project's platform hosts; the hypervisor account is fenced with production

**Date:** 2026-12-13
**Status:** Accepted
**Ratified:** owner, 2026-12-13, in the coordinator's session ("ADR-074 accepted")
**Decision Makers:** the owner (the role, its login and host, its hypervisor remit, the production gate as a fence; on 2026-12-14 the hypervisor account, and devex-tooling's token of it, behind the same fence; on 2026-12-30 the one account unscoped, its token held by two holders and not rotated; on 2026-12-31 a secret that is no ssh key held opened in the kernel keyring); drafted by fabric-coordinator
**Scope:** the `platform-ops` role (`identities/roles/platform-ops/`, `identities/roles/catalog.json`); its holders' ssh keys to a project's platform hosts and the hypervisor credential beside them; the exception this makes to ADR-048 §5 rule 8; what a host must hold before such a key or credential is unlocked there
**Pillar:** P3
**Class:** engine

## 1. Context and Problem

gzapp's services are to run on two virtual machines, `gzapp-staging-h3`
and `gzapp-production-h4`, guests of one hypervisor node that also
carries `fabric-h2`, the agents' host (gzapp's ADR-044 §2.8; the node's
tenant list of 2026-11-05 names "a fleet-agents VM, edge-hosting first",
and edge-hosting is placed on fabric-h2). gzapp has already decided how
those machines are entered: each has one operating account, reached over
ssh from the agents' host only, by a key, for "the agent role that
operates the VM", and never from the other environment's VM (gzapp's
ADR-044 §5 rule 10). It has also decided where that key rests: on the
agents' host only under encryption whose passphrase the owner holds off
the node, unlocked after a node reboot into a key agent that keeps it in
memory, and never in the fabric's ordinary secret synchronisation, which
leaves a plain file (gzapp's ADR-044 §5 rule 13, §2.8). Its gap paragraph of 2026-12-10
says the operating agent's login does not exist.

Three things in the fabric stand in the way. No role operates a host:
edge-hosting's charter stops before a request reaches an origin, and its
load-bearing idea, that what reports on a system shares nothing with it,
argues against one role running both the edge and the origin. No agent
holds an ssh key that reaches another account (ADR-048 §5 rule 8), the
only exception being the coordinator's key on a reached host's operator.
And the hypervisor layer, which the owner gave a new role on 2026-11-05,
has no role: devex-tooling holds an API token of the same account in its
own store, with which it created `fabric-h2` (its j320), loaded whenever
its sessions run.

The agents' host is not ready for such a key either: read on
2026-12-13, fabric-h2's swap is a plain LVM volume and systemd-coredump
stores dumps, both of which gzapp's ADR-044 §2.8 forbids where the key
is held unlocked.

## 2. Decision

A new role, `platform-ops`, operates a project's platform: the virtual
machines its services run on, entered through each one's operating
account, and the hypervisor layer that carries them, kept apart from
them. Its first holder is `platform-ops-gzapp`, placed on fabric-h2,
reaching the operating account `gzops` on `gzapp-staging-h3` and
`gzapp-production-h4`; `op` on each is the owner's own administrative
login, not the operating account. Those two are reached hosts, not
placements: nothing of the fabric is installed on them.

The holder makes one ssh key per platform host in its own account. A key
rests only as gzapp's ADR-044 §5 rule 13 says, and is used from a key
agent that holds it in memory. A secret that is no ssh key, a platform
host's volume key or the hypervisor credential, rests as a file of its
own under the owner's passphrase for its fence, and after the owner
opens it once, what is held is the opened secret, never the passphrase,
in the holder's kernel keyring (rule 3). Staging is free. Production is
gated on the owner's word, and the gate is a fence, not only a rule: the
production host's key is added to the agent, and its volume key to the
keyring, for the piece of work the word names, and removed when it
ends. The hypervisor account reaches
production too, and the agents' host, so its credential is behind the
same fence, for staging work as for production, but for one copy the
owner has let stay outside it for now (rule 7).

## 3. Alternatives Considered

- **Widen edge-hosting.** One role for the edge and the origin. Lost on
  edge-hosting's own idea: an edge and a status surface that fail with
  the origin they front tell no one anything at the moment it matters.
- **The key in the login's own store** (ADR-038), synchronised like its
  other secrets. Lost on gzapp's ADR-044 §5 rule 13: `fabric-secrets sync`
  leaves a plain file on the agents' host, which shares a node, a volume
  and its copies with the platform VMs, and a key in clear there undoes
  the encryption of their data volumes for anyone who can read both
  guests.
- **One key for both hosts, the gate a rule.** Cheaper: no person's step
  before a production session. Lost: a rule in a charter is read by a
  session that may not follow it, and the owner chose the fence.
- **The hypervisor credential loaded like a staging key, its acts on
  production gated by a rule.** No step before a staging machine is
  sized. Lost: the account acts on the node, production and the
  agents' host among its guests (rule 7), so a staging session would
  hold production and the agents' host, which
  the reason for the fence rules out.
- **The hypervisor layer to a second role.** Keeps a hypervisor
  credential and a VM key in different hands. Deferred, not rejected:
  one holder per project is what the owner chose now; rule 7 keeps the
  two uses apart inside it, and rule 7 is what a split would start from.
- **The coordinator's key, as on fabric-h2 (ADR-048 §5 rule 1).** Lost:
  the coordinator does not own what a project builds, and gzapp's rule
  10 names the operating role as the one that enters.
- **The passphrase held in the keyring, not the opened secret.** One
  entry per fence opens every file under it whenever it is wanted.
  Lost (A 2026-12-31): a read of the entry is then every file of the
  fence, and every copy of them the agents' host's backups keep, until
  the owner changes the passphrase and every file is made again; only
  writing a new file needs the passphrase, and that is done with the
  owner present.
- **No holder: the owner types the passphrase at every use.** Nothing
  readable stays in memory between uses. Lost: a staging host's reboot,
  and every call a piece of work makes through the hypervisor
  credential, would wait for the owner, which the fence's lifetime
  already bounds.

## 4. Rationale

The project has already decided the custody, the network path and the
single account; the fabric's part is a role to hold them, an exception
to rule 8 narrow enough to name, and the conditions on its own host. A
fence for production costs the owner a step per production session,
which is the gate the owner asked for anyway; what it buys is that a
staging session, or one that misreads its brief, holds nothing that
reaches production: neither the production key, its volume key nor
the hypervisor credential is loaded without the word, but for the copy rule 7 names
as the owner's exception.

## 5. Binding Rules

1. `platform-ops` operates a project's platform hosts through each
   host's one operating account, and the hypervisor layer that carries
   them. It owns neither what the services are (the project's roles)
   nor the edge in front of them (edge-hosting): from the forward into
   the platform's network inward is platform-ops', the name, the
   certificate and the edge proxy before it are edge-hosting's. One
   holder per project, the login `platform-ops-<project>` with the
   project id's dots written as hyphens; where that passes the 32
   characters a login may have, the login is named at provisioning.
2. A platform host is reached, not placed: it has no row in
   `runtime/hosts/registry.json`, and no fabric login, daemon, checkout
   or store is installed on it. The holder is placed on the agents' host
   alone. The platform host's sshd and firewall are the project's
   decision (gzapp's ADR-044 §5 rule 10), carried out by the holder.
   With no registry row, the host's keys are not pinned through
   ADR-048 §5 rule 5. They are pinned in a known-hosts file of the
   holder's own that holds nothing else, `~/.ssh/known_hosts.platform`,
   one line per key, from a read on the host itself: the install's own
   output of the keys, or the owner reading them at the console. They
   are never read from `ssh-keyscan`, a first connection's prompt or
   `accept-new`, which trust whatever answers on the network the key is
   about to cross. The holder's ssh to a platform host names that file
   as `UserKnownHostsFile`, with `GlobalKnownHostsFile none`,
   `StrictHostKeyChecking yes` and `UpdateHostKeys no`, so ssh trusts no
   other file, neither learns a key the host announces nor drops one it
   stops offering: the file changes only by hand. A
   key that differs from the pin is a refusal said to the owner, and it
   is re-pinned only from a new read on the host.
3. The holder makes one ssh key per platform host, in its own account
   on the agents' host. A key, and the platform host's volume key,
   rests only encrypted under a passphrase the owner holds off the node
   that carries the platform host (gzapp's ADR-044 §5 rule 13): never in
   the holder's store, never through `fabric-secrets sync`, never in a
   message, a commit or a log, an agent session's transcript included.
   After a reboot the owner supplies the passphrase, and an ssh key is
   used from a key agent that holds it in memory. Every other secret,
   the volume key and the hypervisor credential (rule 7), rests as a
   file of its own, encrypted under the passphrase of its fence; the
   fences are the owner's to choose (for gzapp: staging, production,
   hypervisor), and each fence's passphrase is distinct from every
   other passphrase and disk-encryption key slot the owner holds, which
   the owner affirms at each load. The owner types a passphrase only at
   a terminal of the holder's login, never through an agent session or
   any terminal whose output is recorded; it
   reaches the kernel or the decrypting program on standard input or a
   pipe, never as an argument or in the environment, and nothing caches
   it. What stays held after the owner opens a file is the opened
   secret, never the passphrase: one entry of the kernel's `user` key
   type in the holder's own user keyring, its timeout no longer than
   the lifetime of the word it was opened for. A fence no word gates
   (staging, rule 4) sets no timeout: its entry is held as its ssh key
   is, until it is revoked or the agents' host restarts. A passphrase is held only
   while a new file is written under its fence, and dropped as soon as
   that file is written and proven to open. An entry is removed by
   revoking it, which ends a read through every link to it, not by
   unlinking it alone.
4. Production is gated on the owner's word, as a fence: the production
   host's key, its volume key, and the hypervisor credential (rule 7, but for the copy
   it names as the owner's exception), are unlocked into memory only
   for the piece of work an owner's word names, with a
   lifetime, and removed when that work ends or the lifetime does; the
   word is quoted in the job that used it. A staging host's key, and its
   volume key, may stay loaded; a passphrase never does (rule 3). What
   the fence does not stop: between the word and the
   removal, the session the word was given to, and whoever can act as the
   login that holds it on the host it is unlocked on — that host's
   operator, who holds sudo there (on develop-qzapp the coordinator's own
   login), and the coordinator through hostexec (ADR-048 §5 rule 1);
   and an account's secret, or a ticket made from it, that a session
   obtained in that window, which the removal does not revoke. A key
   agent signs and never hands its key out; a keyring entry hands the
   secret itself to every process of the login that reads it while it
   is held, and neither its expiry nor its revocation takes back a
   read. A secret read is ended only by a new one, and a passphrase
   read only by a new passphrase with every file under it made again.
5. Before a key or the hypervisor credential is unlocked on a host —
   the agents' host, or develop-qzapp for devex-tooling's token (rule
   7) — that host has no unencrypted swap, stores no core dump and
   cannot hibernate (no resume device, hibernation refused by its
   power manager), read back and written to `docs/live-checks/`
   (gzapp's ADR-044 §2.8). Each load into a keyring is read back as
   well: the holder's user keyring before and after it, by each
   entry's serial, description and expiry, never its payload, and the
   coordinator is sent the new entry's serial and timeout. The
   one exception is devex-tooling's copy, which rule 7 lets stay in its
   store on develop-qzapp until that host passes.
6. The key's line on a platform host carries `from=` the narrowest
   network that holds every address the agents' host is leased on the
   network they share, or the one address where that lease is reserved
   (as ADR-048 §5 rule 1 has it for the coordinator), and no agent,
   port or X11 forwarding. It forces no command: operating a host needs a shell.
   What keeps the other environment's VM out is that VM's own firewall
   (gzapp's ADR-044 §5 rule 10), and that it holds no key.
7. The hypervisor credential is the holder's use of the administrative
   account the owner holds on the provider's node (gzapp's ADR-044
   §2.8), an account, not an ssh key. What it reaches is its effective
   permissions on the node: among its guests the project's platform VMs
   and the agents' host, which is a guest of the same node, and as used
   so far it also created a guest, placed install media on the node's
   storage and read the node's network configuration, so every act on
   the node through it, creating, resizing and removing guests and their
   storage included, is under this rule. Its permissions are read back
   and written to the operator's live checks before the next owner's
   word for any credential of the account. It rests as rule 3 keeps
   it, never beside a VM key in one file, and is unlocked only behind
   rule 4's fence, for staging work as for production. It is never a way
   into a guest: no command, file, password or key call through the
   guest agent, no console login to administer it, no read of its disks
   (gzapp's ADR-044 §5 rule 12). The account is the only one: no user,
   token or pool narrower than it is to be had, and its permissions hold
   none of the rights that would make one, so it cannot be scoped. Its
   reach is every guest of the node, the agents' host included, with the
   console, guest-agent and disk-copying rights on each, and "never a
   way into a guest" is held by this rule and the fence of rules 4 and
   5, not by the provider. Every credential of the account an agent
   holds is under the same custody and fence, and no agent holds one but
   its API token, which has two holders, each with its own copy:
   `platform-ops-<project>` and devex-tooling, placed on different
   hosts. Each copy rests as rule 3 keeps it, out of its holder's
   store and never through `fabric-secrets sync`, and is unlocked only
   behind rules 4 and 5 on the host its holder is placed on, for the
   work an owner's word names, with one exception the owner accepted:
   devex-tooling's copy stays in its store, loaded in its sessions and
   outside the fence, until the host it is placed on passes rule 5 (§8),
   and for that copy only this rule holds. The token is not rotated.
   What the fence leaves open: a snapshot that keeps memory, or a
   suspend to disk, of the agents' host writes its memory, with any key
   or credential unlocked there, to the node's storage, and the account
   may do either to any guest; this is read from the privileges'
   documented meaning, not run.
8. ADR-048 §5 rule 8's exception covers rule 3's keys, by an amendment
   of that record in the same change as this one. The hypervisor
   credential is no ssh key to an account; rule 7 governs it.

## 6. Consequences

- gzapp's operating agent has a role it is launched with, and its gap
  paragraph a login to name.
- A node reboot is downtime until the owner supplies the passphrase,
  and every production session waits for the owner's word: both are
  the owner's choice, not an accident of the build.
- The agents' host holds encrypted or no swap, stores no core dump and
  cannot hibernate, and any other host a credential of this record is unlocked on must
  hold the same first (rule 5), but for devex-tooling's copy on
  develop-qzapp, the exception rule 7 names.
- An unlocked production key on fabric-h2 is a shell on production's
  `gzops`, and whatever its sudo grants, for whoever runs as that login
  while it is loaded, and an
  unlocked hypervisor credential is every act its permissions on the
  node allow, every guest's included, for the same people (rule 4).
  devex-tooling's copy of the token moves out of its store once its host
  passes rule 5, and a VM on that node is created only on an owner's
  word. A volume key or the hypervisor credential held in the keyring
  is the secret itself to the same people, not a signature on request,
  for as long as it is held, and a read of it outlasts its removal: the
  token, never rotated (rule 7), stays good to whoever read it once
  (rules 3, 4). The operator's ADR-069 inventory gains that row in the change
  that creates the login (operator-fabric-h2's job j271).

## 7. Future Evolution

A second project with platform hosts gets its own holder under these
rules. Splitting the hypervisor layer into its own role reopens rule 7.
A fence that is a person's step every time may later become a
time-boxed grant the owner signs; that is a change to rule 4.

## 8. Decision Status

Accepted (the header names the owner's word), with the owner's answers
to the role, its remit and the gate given when it was drafted.

Built in part. The login has been launched, and the hypervisor
account's effective permissions have been read back, after that launch
rather than before it (rule 7; the operator's live check says so).
fabric-h2 passes rule 5 but for its hibernation clause (A 2026-12-31),
whose read is in the history note and reaches the operator's live
checks before the next key or credential is unlocked there (rule 5).
`platform-ops-gzapp` holds its copy of the token, handed over from
devex-tooling's, as rule 3 kept it before its file-per-secret clause
(A 2026-12-31). Both platform VMs run AlmaLinux 10.2, and on staging
`gzops` holds one key line restricted to the agents' host, both read
by the holder on that host.

Not built: the file-per-secret custody and the keyring hold of rule 3
(A 2026-12-31); until they are, both volumes' operating slot is the one
gzapp's ADR-044 §5 rule 13 names as its gap, the token stays held as
said above, and nothing is loaded into
a keyring before the coordinator's reply to the holder's read-back.
Production's release and operating account are the owner's statement
until the holder's key is first used there, and
devex-tooling's copy of the token is still in its store and loaded in
its sessions. develop-qzapp, the host it is placed on, fails rule 5's swap and
core-dump conditions, its hibernation unread, and the owner chose not to change that host now; the copy
moves into rule 3 custody once develop-qzapp passes, and stays open
until then with the owner's knowledge.

## References

- gzapp's ADR-044 §2.8 and §5 rules 10, 12 and 13 (the project's custody
  and network decisions this rests on)
- ADR-048 §5 rules 1 and 8; ADR-038 (an identity's store); ADR-010
  (provisioning, `new_agent.py`)
- the operator's ADR-069 (the inventory row, added with the login)
- `identities/roles/platform-ops/`, `identities/roles/edge-hosting/charter.md`

## Amendments

The body above reads current; each change's full note is in [history/ADR-074-amendments.md](history/ADR-074-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-12-14 | the hypervisor account is behind the production fence | Scope, §1, §2, §3, §4, §5 rules 1, 4, 5, 7, 8, §6, §8: the hypervisor credential, whose reach is its effective permissions on the node (read back before the next word), is unlocked only behind rule 4's fence and rule 5's precondition, and so is devex-tooling's API token of the same account; who else reaches a loaded key or credential |
| 2026-12-14 | a platform host's keys are pinned from a read on the host | §5 rule 2: the keys are pinned in the holder's own `~/.ssh/known_hosts.platform` from a read on the host, never a keyscan or a first connection; ssh names that file with `GlobalKnownHostsFile none`, `StrictHostKeyChecking yes` and `UpdateHostKeys no`; a changed key is refused and re-pinned only from a new read |
| 2026-12-30 | one unscopable account, its token held twice | header, §2, §4, §5 rules 4, 5, 7, §6, §8: no narrower user, token or pool is to be had, so the account reaches every guest and rule 7 with the fence of rules 4 and 5 is what holds; the token has two holders, `platform-ops-<project>` and devex-tooling, each copy under rule 3 custody, not rotated; a memory snapshot or suspend of the agents' host is named as open; devex-tooling's copy stays in its store, outside the fence, until its host passes rule 5, an exception the rule names; every other credential of the account stays bound; the first-launch read-back clause, spent, is gone |
| 2026-12-31 | a secret that is no ssh key rests in its own file and is held opened in the kernel keyring | header, §2, §3, §4, §5 rules 3, 4, 5, 7, §6, §8: the volume key and the hypervisor credential rest each in a file under its fence's passphrase, distinct from every other the owner holds; the owner types it at the holder's terminal only, never through a session; what is held is the opened secret in one `user` keyring entry with the word's timeout (staging's, none: until revoked or a restart), never the passphrase but while a new file is written; removal revokes; the production volume key is behind the fence; a held secret is readable by the login, and expiry takes back no read; rule 5 adds hibernation and a keyring read-back by serial, description and expiry |
| 2027-01-02 | the gzapp VMs' operating account is `gzops` | §2, §6, §8: the operating account on both platform VMs is `gzops`, not `op`, which is the owner's own administrative login on each; a production key is a shell on `gzops` and its sudo; §8's "no operating system" is gone: both run AlmaLinux 10.2, staging's read on the host, production's the owner's statement until the holder's key is used there; no rule changes |
