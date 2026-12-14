# ADR-048 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-10-13 — loopback exempt from per-source penalties; MaxStartups above the deck's burst

§5 rule 1 gains two settings. On 2026-10-13 the fleet was restarted from
a session without an ssh-agent: every deck pane stopped at the key's
passphrase prompt, the abandoned connections counted as failed
authentications, and OpenSSH 10.0's PerSourcePenalties (authfail:5,
max:600) then dropped every new connection from 127.0.0.1 — the deck's
only address — so no account's session could start (sshd's journal:
"drop connection … penalty: failed authentication"). The deck also opens
about 75 connections at once, past the default MaxStartups 10:30:100.
The sshd listens on loopback only and takes keys only, so a penalty
there protects nothing. The owner's word, in the coordinator's session:
"yes, prepare the sshd exemption".

### Amendment 2026-10-31 — `attach`, the fifth word: the deck attaches to the account's harness pane

§5 rule 4 admits a fifth word, `attach`. FleetDeck part 2 (the owner's
approval of 2026-10-27 of rust-ui-dev-01's design) moves each account's
session out of the deck's ssh connection into the account's own headless
FleetDeck server, `agent-fabric-harness.service`, a user unit bootstrap
installs on every account; its one pane runs `enter --wait`. The deck no
longer starts a session over ssh: it attaches to that pane while the
account's tab is focused, and closing the connection leaves the session
running. `attach` is compared whole like the other four and reaches
`enter` as its mode `--attach`, so the root-owned `enter-ssh.conf` and
`enter` fence, the login shell and `record_client` are unchanged; the
refusal line names five words. `moveto --attach` is the same entry by
sudo. Built in agent-fabric #435; the read-back against the real binary
(the unit starts, attach draws, killing the ssh leaves claude, a stop
ends it with SIGTERM) waits for the owner's install of the binary
(install_fleetdeck.py) and goes to `docs/live-checks/`.

### Amendment 2026-11-04 — the harness pane's one `--resume`: after an idle account's `harness-restart`

§5 rule 4 says what the harness pane runs: `enter --wait`, which waits for
a person's Enter, at every start of `agent-fabric-harness.service` but one.
Restarting an account's harness to take a new fabric left its pane
waiting for an Enter until the owner went to it. The owner's word, 2026-11-04: a
restart that resumes the pane by itself, one account at a time, only an
idle one. `fabric-ctl <login|all> harness-restart` (python-dev-03's,
agent-fabric #478) checks the unit is active and every session in the
account's state record idle, has the account write a one-shot marker in
its own state directory (`harness_pane.py mark-resume`, as that login:
nothing writes into another login's home), restarts the unit, and reads
back a session that began after the restart; the unit's pane step that
finds the marker runs `--resume` and removes it. A marker older than ten
minutes, unreadable or not the account's own reads as none, and a restart
that fails after writing it removes it; when that removal fails too, the
marker lapses ten minutes after it was written, and a boot inside those
ten minutes resumes. The word set of `enter-ssh` is unchanged: `--resume`
was already one of its five. The read-back on three accounts is
docs/live-checks/2026-11-04-harness-restart.md.

### Amendment 2026-11-11 — A host reached over ssh listens beyond loopback; the coordinator's key on its operator

§7 left "more than one host: sshd beyond loopback" to the future. The
future arrived with `fabric-h2`, the second host (ADR-064 rule 1, A
2026-11-11), a VM on the Proxmox node s13337 that develop-qzapp
reaches over the LAN and its VPN.

One sshd there carries two things. The first is the coordinator's
hostexec to the operator account `op`, the registry's `ssh`, which
`fabric-host fabric-h2 check` read back live
(`docs/live-checks/2026-11-11-fabric-h2-registered.md`). The second,
later, is the deck's panes into each placed account. Rule 2 lets the
drop-in read only `/etc/ssh/authorized_keys/%u`. So once the drop-in
is applied there, the operator's own `~/.ssh/authorized_keys`, which
holds the coordinator's key today (put there by the owner with
`ssh-copy-id`), stops counting. The amendment puts that key in the
operator's file under `/etc/ssh/authorized_keys/`. It carries
`restrict` and a `from=` naming develop-qzapp's address as the host
sees it (10.10.10.3 in the live check). It has no forced command:
hostexec runs a command line, and a forced command would turn it into
`enter-ssh`'s five words. Rule 8 gains this key as its one exception.

The penalty exemption of 2026-10-13 is for loopback. Every client
there is local, and that does not carry over to a LAN address. The
deck's burst would come from one source, and whether it needs an
exemption is measured when an account is placed there, not assumed.

Until the drop-in is applied, `fabric-h2`'s entry pins the host keys
of AlmaLinux's own sshd. They were read on the host and match the
network scans. That sshd still accepts passwords, and no account is
placed there. The drop-in for a platform off Qubes (`ssh-operator.sh`
is the Qubes path) is still to be built, with the almalinux
provisioning profile (python-dev-02's j135).

Written by fabric-coordinator as job j706.

### Amendment 2026-11-12 — rule 1's ssh exception names no host

What changed: rule 1's exception for a host reached over `ssh` no longer
says "`fabric-h2` the first"; and the `from=` restriction names "the
coordinator's host's address as that host sees it" in place of a login's
host name.

Why: ADR-045 §5 rule 4. The ssh mechanism and the Qubes adapter (rules
2-8) are engine; which host is reached over ssh is
`runtime/hosts/registry.json`'s, and which host runs the coordinator is
the deployment's (docs/split/adr-classification.md, ADR-048 row).

### Amendment 2026-12-01 — off Qubes: one phase, staged under `/etc/agent-fabric-ssh/`, applied with a lockout guard

What changed: rule 6's closing sentence, "Off Qubes `/etc` persists:
phase two runs once, at provisioning", becomes the off-Qubes procedure
that `tools/fabric/provisioning/ssh_host.py` implements (#737,
python-dev-02's j196, on REQUEST 01a2285d). The staging is
`/etc/agent-fabric-ssh/`, root-only, never `/rw` and never a home:
the drop-in, one keys file per placed login forced to the installed
`enter-ssh` with `restrict,pty`, the operator's file (the
coordinator's key, `restrict` and `from=`, no forced command) kept
apart in `coordinator_keys/`, `enter-ssh` and its conf, a copy of the
script and the `restore.sh` that `ssh_add_login.py` runs for a newly
placed login. Apply keeps `/etc/ssh`'s files, writes the new ones,
runs `sshd -t` and `sshd -T`, restarts sshd, waits for its banner,
and, under `provision`, then for a fresh login of the operator from
the coordinator's address with the coordinator's key; anything short
of that puts the kept files back. The apply `restore.sh` runs for
`ssh_add_login.py` stops at the banner. Host keys are not made there. Rule 1's "no account
is placed there" now reads that a placed account is entered by
`moveto` alone until the apply is proved, since the registry places
`fabric-probe-h2` on fabric-h2 (ADR-069, A 2026-11-29). §7's "still
to be built" closes; the Scope names both scripts.

Why: on Qubes `/etc` is fresh at every boot and the coordinator does
not reach the AppVM over its sshd, so a failed restart costs a reboot.
On a host reached over `ssh` the sshd being replaced is the
coordinator's own way in, the only one besides the console, so the
change has to prove itself from the coordinator's side before it is
kept. A Qubes `ssh-operator.sh` run there would listen on loopback and
drop the operator from `AllowUsers`, which is why the off-Qubes path
is a separate script rather than a flag.

First run: fabric-h2, 2026-12-01, by the owner as root, proved and
kept (`docs/live-checks/2026-12-01-fabric-h2-sshd-off-qubes.md`).

Written by fabric-coordinator as job j1154.

### Amendment 2026-12-02 — an operator that is also a placed login: one keys file, the coordinator's line then the deck's

§5 rules 1, 3 and 6. An operator MAY also be a login placed on the
host it operates. `AllowUsers` names it once, and its one keys file
`/etc/ssh/authorized_keys/<login>` holds two lines: the coordinator's
key with `from=` and `restrict` and no forced command (rule 1), first,
then the deck's line forced to `enter-ssh` with `restrict,pty` (rule
3), as for any placed login. The staging keeps them apart (the deck
line in `authorized_keys/`, the coordinator's in `coordinator_keys/`),
so `ssh_add_login.py`'s one-operator-key check reads only the deck
line; `ssh_host.py`'s apply alone merges them. sshd takes the first
offered key that matches either line, so hostexec offers the
coordinator's key alone and no deck key may be the coordinator's
(PR 753's review, F1). All of this is python-dev-01's j283 (REQUEST
01a233de, shape agreed in REPLY 01a233e8, PR #752); until it lands,
`ssh_host.py` refuses an operator that is also placed.

Why: the owner, 2026-12-01/02, replaces fabric-h2's operator `op` with
a new agent, `operator-fabric-h2`, a second fabric-coordinator holder
with a Fleet Deck tab of its own ("fabric-coordinator, 2nd holder",
"Deck tab for op", "create a new agent and dismiss the old op"). A tab
needs the account placed; plan() refused an operator that was also
placed ("two keys files for one name"). Two files cannot be one
`AuthorizedKeysFile` path, so the lines share one file and the
coordinator's comes first, where a reader looking for hostexec's way
in finds it.

Not decided here: the registry naming operator-fabric-h2 fabric-h2's
operator, and its `operator_key` re-keyed (owner 2026-12-02, "ok,
re-key it"; ADR-038), land when the account is signed and proved.

Written by fabric-coordinator as job j1216.

### Amendment 2026-12-13 — the coordinator's `from=` names a network, not one address

§5 rule 1. The coordinator's line in the operator's keys file on a host
reached over `ssh` names, in `from=`, the network the coordinator's
host's address is drawn from as that host sees it, not one address.

Why: develop-qzapp's address as fabric-h2 sees it is a lease on the
LAN, and it has moved three times. It was 10.10.10.3 at registration
(2026-11-11, `docs/live-checks/2026-11-11-fabric-h2-registered.md`),
10.10.10.2 when `ssh_host.py` provisioned fabric-h2 (2026-12-01,
`runtime/hosts/README.md` step 14), and 10.10.10.3 again between
2026-12-12 16:52 and 2026-12-13 07:16. sshd then refused the
coordinator's key by its `from=`, and hostexec to fabric-h2 stopped.
The owner, 2026-12-13: the coordinator's `from=` is `10.10.10.*`.
On fabric-h2 the line was widened by hand to `from="10.10.10.0/24"`,
the previous file kept beside it under `/root/`; read back 2026-12-13
from `/etc/ssh/authorized_keys/operator-fabric-h2`.

What the network is: the narrowest that holds every address the
coordinator's host is leased there, never any address (`0.0.0.0/0`),
which `ssh_host.py` already refuses as `any`. `restrict` and the
missing forced command are unchanged, and the key is still the one key
that reaches the operator; the network only widens where it may come
from, inside a LAN the host already listens on.

Not decided here: a reservation for the coordinator's host on the
network's DHCP server, which would make one address hold again; it is
the network owner's, and the rule does not depend on it.

`ssh_host.py --from` took one address, so a re-provision would have
written one back. python-dev-01 made it take an address or a CIDR
network, the bare address for one host so an existing caller's line is
unchanged, and its journal proof accept a login from any address in
the network (#886, REQUEST 01a26f66, merged 2026-12-13 before this
amendment).

Written by fabric-coordinator as job j261.

### Amendment 2026-12-13 — rule 8: platform-ops' keys to a project's platform hosts (ADR-074)

Rule 8 kept every agent's own ssh key off another account, with one
exception: the coordinator's key on a reached host's operator. gzapp
decided that its platform VMs, `gzapp-staging-h3` and
`gzapp-production-h4`, are entered over ssh from the agents' host by
the agent role that operates them, one account each (gzapp's ADR-044 §5
rule 10). The owner, 2026-12-13, made that role `platform-ops`, its
first holder `platform-ops-gzapp` on fabric-h2, and its production key
a fence loaded only on the owner's word (ADR-074).

The exception is narrow on purpose: the target is a project's platform
host, which ADR-074 §5 rule 2 keeps out of the fabric's host registry
and free of agent accounts, so no agent's key reaches another agent.
Where the key rests, when production's is loaded and what its line
carries are ADR-074's rules 3, 4 and 6, not restated here.

Written by fabric-coordinator as job j263.
