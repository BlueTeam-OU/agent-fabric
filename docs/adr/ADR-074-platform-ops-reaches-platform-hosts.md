# ADR-074 — platform-ops: an agent's own ssh keys reach a project's platform hosts and their hypervisor

**Date:** 2026-12-13
**Status:** Accepted
**Ratified:** owner, 2026-12-13, in the coordinator's session ("ADR-074 accepted")
**Decision Makers:** the owner (the role, its login and host, its hypervisor remit, the production gate as a fence); drafted by fabric-coordinator
**Scope:** the `platform-ops` role (`identities/roles/platform-ops/`, `identities/roles/catalog.json`); its holders' ssh keys to a project's platform hosts and the hypervisor credential beside them; the exception this makes to ADR-048 §5 rule 8; what the agents' host must hold before such a key is unlocked there
**Pillar:** P3
**Class:** engine

## 1. Context and Problem

gzapp's services are to run on two virtual machines, `gzapp-staging-h3`
and `gzapp-production-h4`, guests of one hypervisor node that also
carries `fabric-h2`, the agents' host (gzapp ADR-044 §2.8; the node's
tenant list of 2026-11-05 names "a fleet-agents VM, edge-hosting first",
and edge-hosting is placed on fabric-h2). gzapp has already decided how
those machines are entered: each has one operating account, reached over
ssh from the agents' host only, by a key, for "the agent role that
operates the VM", and never from the other environment's VM (gzapp
ADR-044 §5 rule 10). It has also decided where that key rests: on the
agents' host only under encryption whose passphrase the owner holds off
the node, unlocked after a node reboot into a key agent that keeps it in
memory, and never in the fabric's ordinary secret synchronisation, which
leaves a plain file (§5 rule 13, §2.8). Its gap paragraph of 2026-12-10
says the operating agent's login does not exist.

Three things in the fabric stand in the way. No role operates a host:
edge-hosting's charter stops before a request reaches an origin, and its
load-bearing idea, that what reports on a system shares nothing with it,
argues against one role running both the edge and the origin. No agent
holds an ssh key that reaches another account (ADR-048 §5 rule 8), the
only exception being the coordinator's key on a reached host's operator.
And the hypervisor layer, which the owner gave a new role on 2026-11-05,
has no holder.

The agents' host is not ready for such a key either: read on
2026-12-13, fabric-h2's swap is a plain LVM volume and systemd-coredump
stores dumps, both of which gzapp ADR-044 §2.8 forbids where the key
is held unlocked.

## 2. Decision

A new role, `platform-ops`, operates a project's platform: the virtual
machines its services run on, entered through each one's operating
account, and the hypervisor layer that carries them, kept apart from
them. Its first holder is `platform-ops-gzapp`, placed on fabric-h2,
reaching `op` on `gzapp-staging-h3` and `gzapp-production-h4`. Those two
are reached hosts, not placements: nothing of the fabric is installed on
them.

The holder makes one ssh key per platform host in its own account. A key
rests only as gzapp ADR-044 §5 rule 13 says, and is used from a key
agent that holds it in memory. Staging is free. Production is gated on
the owner's word, and the gate is a fence, not only a rule: the
production host's key is added to the agent for the piece of work the
word names, and removed when it ends.

## 3. Alternatives Considered

- **Widen edge-hosting.** One role for the edge and the origin. Lost on
  edge-hosting's own idea: an edge and a status surface that fail with
  the origin they front tell no one anything at the moment it matters.
- **The key in the login's own store** (ADR-038), synchronised like its
  other secrets. Lost on gzapp ADR-044 §5 rule 13: `fabric-secrets sync`
  leaves a plain file on the agents' host, which shares a node, a volume
  and its copies with the platform VMs, and a key in clear there undoes
  the encryption of their data volumes for anyone who can read both
  guests.
- **One key for both hosts, the gate a rule.** Cheaper: no person's step
  before a production session. Lost: a rule in a charter is read by a
  session that may not follow it, and the owner chose the fence.
- **The hypervisor layer to a second role.** Keeps a hypervisor
  credential and a VM key in different hands. Deferred, not rejected:
  one holder per project is what the owner chose now; rule 7 keeps the
  two uses apart inside it, and rule 7 is what a split would start from.
- **The coordinator's key, as on fabric-h2 (ADR-048 §5 rule 1).** Lost:
  the coordinator does not own what a project builds, and gzapp's rule
  10 names the operating role as the one that enters.

## 4. Rationale

The project has already decided the custody, the network path and the
single account; the fabric's part is a role to hold them, an exception
to rule 8 narrow enough to name, and the conditions on its own host. A
fence for production costs the owner a step per production session,
which is the gate the owner asked for anyway; what it buys is that a
staging session, or one that misreads its brief, holds nothing that
reaches production.

## 5. Binding Rules

1. `platform-ops` operates a project's platform hosts through each
   host's one operating account, and the hypervisor layer that carries
   them. It owns neither what the services are (the project's roles)
   nor the edge in front of them (edge-hosting): from the forward into
   the platform's network inward is platform-ops', the name, the
   certificate and the edge proxy before it are edge-hosting's. One
   holder per project, the login `platform-ops-<project>`.
2. A platform host is reached, not placed: it has no row in
   `runtime/hosts/registry.json`, and no fabric login, daemon, checkout
   or store is installed on it. The holder is placed on the agents' host
   alone. The platform host's sshd and firewall are the project's
   decision (gzapp ADR-044 §5 rule 10), carried out by the holder.
3. The holder makes one ssh key per platform host, in its own account
   on the agents' host. A key, and the platform host's volume key,
   rests only encrypted under a passphrase the owner holds off the node
   that carries the platform host (gzapp ADR-044 §5 rule 13): never in
   the holder's store, never through `fabric-secrets sync`, never in a
   message, a commit or a log. After a reboot the owner supplies the
   passphrase, and the key is used from a key agent that holds it in
   memory.
4. Production is gated on the owner's word, as a fence: the production
   host's key is added to the key agent only for the piece of work an
   owner's word names, with a lifetime, and removed when that work ends
   or the lifetime does; the word is quoted in the job that used it. A
   staging host's key may stay loaded. What the fence does not stop: a
   session holding the loaded key between the word and the removal.
5. Before a key is unlocked on the agents' host, that host has no
   unencrypted swap and stores no core dump, read back and written to
   `docs/live-checks/` (gzapp ADR-044 §2.8).
6. The key's line on a platform host carries `from=` the narrowest
   network that holds every address the agents' host is leased on the
   network they share, or the one address where that lease is reserved
   (as ADR-048 §5 rule 1 has it for the coordinator), and no agent,
   port or X11 forwarding. It forces no command: operating a host needs a shell.
   What keeps the other environment's VM out is that VM's own firewall
   (gzapp ADR-044 §5 rule 10), and that it holds no key.
7. The hypervisor credential is the holder's, kept as rule 3 keeps a
   key and never beside a VM key in one file. It is never a way into a
   guest: no command, file, password or key call through the guest
   agent, no console login to administer it, no read of its disks
   (gzapp ADR-044 §5 rule 12). An act on the production VM through the
   hypervisor is under rule 4's gate.
8. ADR-048 §5 rule 8's exception covers rule 3's keys, by an amendment
   of that record in the same change as this one.

## 6. Consequences

- gzapp's operating agent has a role to be launched with, and its gap
  paragraph a login to name once `new_agent.py --host fabric-h2` has
  run after this merges.
- A node reboot is downtime until the owner supplies the passphrase,
  and every production session waits for the owner's word: both are
  the owner's choice, not an accident of the build.
- fabric-h2 needs encrypted or no swap, and core dumps not stored,
  before the role can work; that is a host change, the owner's to
  approve.
- An unlocked production key on fabric-h2 is a shell on production's
  `op` for whoever runs as that login while it is loaded; ADR-069's
  inventory carries the row.

## 7. Future Evolution

A second project with platform hosts gets its own holder under these
rules. Splitting the hypervisor layer into its own role reopens rule 7.
A fence that is a person's step every time may later become a
time-boxed grant the owner signs; that is a change to rule 4.

## 8. Decision Status

Accepted (the header names the owner's word), with the owner's answers
to the role, its remit and the gate given when it was drafted. Not built: the login does not exist, neither
platform VM has an operating system, and fabric-h2 fails rule 5.

## References

- gzapp ADR-044 §2.8 and §5 rules 10, 12 and 13 (the project's custody
  and network decisions this rests on)
- ADR-048 §5 rules 1 and 8; ADR-038 (an identity's store); ADR-010
  (provisioning, `new_agent.py`)
- operator ADR-069 (the inventory row)
- `identities/roles/platform-ops/`, `identities/roles/edge-hosting/charter.md`
