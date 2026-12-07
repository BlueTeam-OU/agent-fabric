# ADR-069 — amendment history

### Amendment 2026-11-14 — fabric-h2's InterWeave range is a public forward from any source

Rule 2 said develop-qzapp reached fabric-h2 directly over the LAN and its
VPN. That stays true of ssh (ADR-048). For InterWeave, develop-qzapp is
the owner's laptop and travels, so no source address can be admitted;
on 2026-11-13 the owner asked the provider, who manages the OPNsense in
front of s13337, for a DNAT of 195.69.140.18 TCP 47100-47199 to
192.168.200.79 on the same ports, a WAN rule admitting it from any
source, and a static DHCP lease for the VM (devex-tooling's REQUEST
01a1d3c7-8b7d-718f-bb6e-c77c11fd9f70). ADR-064 rule 1, amended the same
day, allows that shape on the owner's word.

The owner's word, 2026-11-14, in the coordinator's session: the exposure
of InterWeave's handshake and parser to the internet is accepted as a
known limit for fabric-h2, over the whole range rather than one port
first. The question put to the owner named the gate as InterWeave's
Stage 18 adversarial gate; the record cites it as ADR-0034 §7's release
gate, the name this tree gives it. SPIKE-004's deferred limits were not
asked, so the record says they are still open. The forward is a new dependency, so §1 gains its row (rule 1).
No roster row names fabric-h2 until a probe from develop-qzapp reads
the forward back; until then the row's dependency is not relied on. Its
degraded mode is none documented: the relay binds loopback on
develop-qzapp and does not reach a second host (ADR-033 §7).

### Amendment 2026-11-28 — Gate 2: messages between sessions leave the relay

What changed: §1's "messages between sessions" row named the relay as
what every message depends on. Every account is now in `carrier-only`
(agent-fabric ADR-064 rule 11 and ADR-033 §2, amended the same day): in
that mode no relay transport is built, and a message depends on the
sender's and the addressee's own carrier and daemon units. The row now
says so; its failure is one account's, held by every sender's outbox
until the account returns (drill A), and its degraded mode is still the
human relay, whose trigger ADR-033 rule 7 now names as the sender's own
transport of record. The daily state copy carries the journal
(`secretstore/statecopy.py`, `EPISODIC`) and, since W15's state-copy
change (the cutover plan's gate-2 pull request, #728), the carrier's outbox (`STATE_FILES`:
`deliveries.jsonl`, `delivered.jsonl`), not its spool or ledger, whose
arrivals the journal holds; the row says so.

The relay's description and its 6-hourly copy moved from that row to
the control-plane row, which said "the same relay": control still rides
the relay under `control_carrier` `dual` until gate 3, its state stream
on the relay alone. The control row's failure and degraded-mode cells
are unchanged.

Two rows are new, the single points the cutover plan's §3 names as
coming with the move: the InterWeave roster, whose rows the
coordinator's key countersigns (`carrier/roster.py`; a roster that does
not verify leaves a carrier with no recipient and no inbound,
`carrier/engine.py` `refresh_roster`), and the pinned InterWeave release
(`runtime/interweave/release.json`). Both read "none documented": the
install's rollback (ADR-064 rule 14) exists in code but no live check
has read it back (ADR-034 rule 3). ADR-034 rule 1 wants the inventory
amended in the pull request that moves the dependency.

Why: gate 2 of the cutover plan
(`docs/proposals/gzcoord-interweave-only-cutover.md` §4, "the relay
carries no GZCoord"). Its evidence: the fleet's `carrier-record` soak,
0 stranded (`docs/live-checks/2026-11-19-carrier-record-soak.md`); the
carrier-outage drill A and the relay-stop drill B, with W12's read-back
(`docs/live-checks/2026-11-26-gate-2-drills.md`, filed on #708), where
five of the six GZCoord functions were exercised; and the sixth on
2026-11-27: the relay stopped from 07:03:59Z to 07:06:03Z with
python-dev-02 and python-dev-03 in `carrier-only`, a DECISION from
python-dev-02 (01a21bd1-d8dd) replayed with carrier `interweave` and
`sender_verified` true, and `fabric-pr arm 716 --dry-run
--authorization` passing the journal, verified-sender, head and
presence-over-control steps, refused only at the role check, as it
should be. That last check's evidence is the coordinator's runtime
state, not in the tree. The switch: python-dev-02 and python-dev-03
in `carrier-only` from 07:03:45Z on 2026-11-27, their soak passed with
0 stranded; every other account but the coordinator's moved between
09:14:43Z and 09:21:02Z that day. W15-B (#719) merged at 21:03Z that
day and W15-A (#723) at 16:59Z on 2026-11-28; the coordinator's
account moved last, at 21:45Z on 2026-11-28, once
accountant-ee-blueteam-ou, registered by #726, read `carrier-only`:
31 accounts, read back 31 of 31 in `carrier-only`, 0 stranded.
Control stays `dual` on the relay until gate 3 (agent-fabric ADR-029 rule 18).

The owner's word, 2026-11-27, in the coordinator's session: "1 do last
check 2 arm when green the 3 do the switch", after the word of
2026-11-26: "Interweave must become the only transport as soon as you
have completed eventual remaining steps".

ADR-033, ADR-064, ADR-041 rule 7 and ADR-030 rule 3 are amended the same
day.

### Amendment 2026-11-28 — SPIKE-004's limits accepted for fabric-h2's first account

Rule 2 said the 2026-11-14 word did not answer SPIKE-004's deferred
limits for a public listener, and that no roster row names fabric-h2
until a probe from develop-qzapp reads the forward back. ADR-064 rule 1
asks this record to say how those limits are consumed or, on the
owner's word, accepted.

The question put to the owner, 2026-11-28, in the coordinator's session
(j860), named the four limits SPIKE-004's phase-B closing record
(InterWeave `architecture/roadmap/SPIKES.md`, the same text at the
pinned v0.4.0 and on main) carries by name: hole-punch success rates
against the NAT population in the wild, a public VM, a carrier's CGNAT,
and operationally independent relay and probe services. It also named
the fifth that the record leaves open for the owner: interface change
on real hardware.

The question said which of them are live here. fabric-h2 enables no
relay, DCUtR, AutoNAT or Kademlia, and develop-qzapp dials it directly,
so the first, third and fourth are not relied on. A public listener is
live, and so is interface change: develop-qzapp travels, and only it
redials, with backoff from 30 s to 5 min. The two-host check measures
interface change.

The owner chose "Accept, scoped": "All five as known limits for
fabric-h2, only for the throwaway two-host-check account; agents move
later on your word on the parity report." Nothing has consumed any of
the five, because both live checks were TCP connects with no InterWeave
daemon.

The forward was read back by the coordinator from develop-qzapp
(`docs/live-checks/2026-11-27-fabric-h2-public-forward.md`). So was the
VM's firewall admitting the whole range
(`docs/live-checks/2026-11-28-fabric-h2-firewall-admits-the-range.md`).
Both probes left through 2.35.202.83 while the VPN to 192.168.200.0/24
was up, a split tunnel, so the #597 review's hairpin case did not arise.
A dial from inside the provider's LAN is not measured.

InterWeave ADR-0055 decision 5b, whose limits ADR-064 rule 1 accepts for
fabric-h2, covers a private overlay. Its Revisit conditions name "a
second host reached across the open Internet" separately. That record
is InterWeave's, so the point goes to its architect-cto and this record
does not restate it.

### Amendment 2026-11-29 — fabric-h2's operator holds a signing key of its own

The owner's word of 2026-11-24, asked in the coordinator's session
(j956), against the coordinator's recommendation: mint an
`operator_key` for `op`, fabric-h2's operator. Before it, the
signed-actions row had one key, the coordinator's, and nothing on
fabric-h2 could order a control action.

`op` was enrolled as an agent of its own on 2026-11-29 (agent
01a22669-2548-7963-b348-e7b680d2f946, its key certified by the
coordinator, merged with #730), with its own store. That store's only
GitHub credential is a deploy key with write access to that one
repository. The fleet's shared SSH key and GH_TOKEN were not given to
it, which keeps them off fabric-h2 but does not bound what op's signing
key can order (below). Deploy keys were disabled at the enterprise, and the owner enabled
them that day for this. `fabric-ctl keygen` ran as `op` on fabric-h2:
the private half is in op's store, and the public half is fabric-h2's
`operator_key` in the hosts registry. A signature by the stored key
verifies against the committed key, and an unrelated key's does not
(`docs/live-checks/2026-11-29-fabric-h2-operator-key.md`).

`agentd.accept` takes an action from any registered operator whose
signature verifies against that operator's key, and nothing after it
scopes the action by the sender's host. So the key on fabric-h2 can
order every op in `sign.py` `ACTION_OPS`, on every account the control
plane reaches. That includes `jobs-add`, which puts work on agents that
do hold the shared credentials, and `hold`, `restart` and the carrier's
`-stop` and `-mode`. The row now says so. `agentd.operator_keys` re-reads
the registry for every record, so removing fabric-h2's `operator_key`
should withdraw that trust at the next pull. That is read from the
code; no live check has exercised it, so the row does not list it as a
degraded mode. The same day the row for every account was brought up
to date: two hosts are registered, and all 31 placed logins are on
develop-qzapp; `op`, fabric-h2's operator, is the one login there and
is not in `placement`.

### Amendment 2026-11-29 — fabric-h2 carries its first placed agent, a throwaway

`fabric-probe-h2` (agent 01a226fd-4593-705a-8cbe-9a897157efea, role
python-dev, no Claude account) was provisioned on fabric-h2 by
`new_agent.py` on 2026-11-29 and placed there in the hosts registry
(BlueTeam-OU/agent-fabric#733). It is the throwaway account of the
two-host check rule 2 names, and no work runs on it. So the every-account
row no longer says every login is on develop-qzapp: 31 of the 32 placed
logins are, and this one is on fabric-h2. Its loss costs the check, not
the fleet. The Scope line says the same. The review of #733 found the
row stale (F4), under rule 1's duty to amend the table in the pull
request that moves a dependency.

### Amendment 2026-11-29 — fabric-h2's throwaway carries the fleet's shared credentials

The note of 2026-11-29 on op's signing key says the fleet's shared SSH
key and GH_TOKEN were not given to op, "which keeps them off
fabric-h2". That held for op and stopped holding the same day:
`fabric-probe-h2`, provisioned on fabric-h2 by `new_agent.py`
(BlueTeam-OU/agent-fabric#733), got a store like any develop-qzapp
login's. Read on fabric-h2 the same evening, by name and fingerprint,
never by value:

- `~/.ssh/id_ed25519.pub` has the fingerprint of the coordinator's own
  key, the fleet's SSH key;
- `~/.config/agent-fabric/secrets.env` exports `GH_TOKEN`,
  `OPENAI_API_KEY`, `OPENROUTER_API_KEY` and
  `CLAUDE_BRIDGE_AUTH_TOKEN`. By design (`store_provision.py`), `share`
  copies the parent's own value of `SHARED_NAMES`: `GH_TOKEN`,
  `CLAUDE_BRIDGE_AUTH_TOKEN` and the SSH key pair, so those are the
  fleet's. The two API keys are `KEY_NAMES`, issued to the probe as
  its own. The values were not compared;
- `sshd -T` says `passwordauthentication yes`; sshd is reached from the
  LAN only (A 2026-11-14), and ADR-048's off-Qubes staging, which would
  turn passwords off, is not built.

So the secrets row now says the credentials are on fabric-h2, and that
a copy taken there has no degraded mode. Removing them from the
throwaway's store, or turning passwords off, is the owner's to decide;
this amendment records the state, not a remedy.

### Amendment 2026-12-02 — fabric-h2's operator is `operator-fabric-h2`

The owner, 2026-12-01/02, replaced fabric-h2's operator `op` with a new
agent, `operator-fabric-h2` (ADR-010 rule 14, ADR-048 A 2026-12-02,
fabric-coordinator's j1216), and accepted a re-key over moving op's key
("ok, re-key it"). `fabric-ctl keygen --force`, run as the new login,
put the private half in its own store and the public half in the
registry, so once that commit is pulled every daemon trusts the new key
and no longer op's. Read on fabric-h2 the same morning, by name only:
the new login's store holds `FABRIC_CONTROL_SIGNING_KEY` beside the
fleet's shared values (`SSH_PRIVATE_KEY`/`SSH_PUBLIC_KEY`, `GH_TOKEN`,
`CLAUDE_BRIDGE_AUTH_TOKEN`), as `new_agent.py` gives every agent login
(`store_step.py`: a human gets only the bridge token), and
`sshd -T` says `passwordauthentication no` since ADR-048's off-Qubes
apply (A 2026-12-01). The rows say so; Scope counts two logins on
fabric-h2. op's own account and store are not yet retired; nothing in
the registry trusts its key. Live check:
`docs/live-checks/2026-12-02-fabric-h2-operator-is-operator-fabric-h2.md`.

### Amendment 2026-12-02 — fabric-h2's waiver covers its operator; `op` is no agent

The owner's answer of 2026-12-02 ("also") extends §5 rule 2's waiver
for fabric-h2 to its operator, `operator-fabric-h2`: SPIKE-004's limits
are known limits for it as for the throwaway, and ADR-034 §7 step 3's
held bound and the control parity report are waived for it. Any other
agent still moves there only on the owner's word on that report.

`op` was the old operator and also the VM's install-time login (uid
1000, in `wheel`, the tty1 console). Asked how the console is kept,
the owner chose to keep `op` as a local console account for a person,
not a placed login (no ADR-044 kind; `placement` and sshd's
`AllowUsers` do not name it). It stops
being an agent: its NOPASSWD sudoers file, its agent and ssh keys, its
synced secrets and its checkout leave the host; it keeps the account,
`wheel` and a password the owner set, since nobody held the install
one. Its store's deploy key was removed and the store archived, and
sshd already refused it (ADR-048's apply of 2026-12-02). Its key stays
in `identities/keys/lineage.json` as its birth record; nothing trusts
it for an action. Live check:
`docs/live-checks/2026-12-02-fabric-h2-op-is-no-agent.md`.

### Amendment 2026-12-05 — fabric-h2's throwaway is retired

The owner retired `fabric-probe-h2` once the two-host tests were done
(fabric-coordinator's j1226, 2026-12-02), and on 2026-12-05 answered
`operator-fabric-h2`'s question "end the live session and strip?" with
yes, in that operator's session; the word is as the operator reported
it (REPLY 01a24803), not heard over GZCoord. The operator ran the strip
as op's of 2026-12-02: its user units, timers and linger off, its
sessions ended; its ssh and gpg keys, synced secrets, checkout,
binaries, Claude and ori state removed; the account locked with
`/sbin/nologin`, its uid and journal kept. Its store is archived with
no deploy key; its last push, the nightly backup of 20:39Z, went over
the fleet's shared user SSH key, not a deploy key. The registry no
longer places it and the InterWeave roster no longer carries its row,
so the provider's forward of port 47132 serves nothing.

The strip removed the probe's copies of the fleet's shared values (the
SSH key pair, `GH_TOKEN`, `CLAUDE_BRIDGE_AUTH_TOKEN`) and of its own
API keys; none was rotated, so a copy taken while it ran stays valid.
The shared values remain on fabric-h2 in `operator-fabric-h2`'s store.
Its key stays in `identities/keys/lineage.json` as its birth record.
The rows say so; Scope counts one login on fabric-h2.

The strip was finished 2026-12-06: sshd still offered the locked
account two ways in, closed by the provisioning of j58 and read back
in `docs/live-checks/2026-12-06-fabric-h2-sshd-refuses-the-stripped-probe.md`
(#794).
