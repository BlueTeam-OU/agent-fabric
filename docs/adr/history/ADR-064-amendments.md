# ADR-064 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-10-24 — the carrier's codec is zlib, a receipt also answers a message not addressed here, and the carrier contract is written

What changed: §5 rule 8's codec, `;ce=br` (brotli, the content-encoding
of InterWeave's human facade), becomes zlib under the carrier's own media
type, `;ce=deflate`. §5 rule 7, and §2's delivery bullet, add that the
receiving carrier also answers with a receipt when it decides a message
is not addressed to its agent. Rule 8 names the carrier contract,
`communication/gzcoord/docs/CARRIER-CONTRACT.md`, as where the names,
the framing, the receipt and the adapter channel are fixed.

Why, the codec: the build found it unbuildable as written. The fleet's
pinned Python (3.13) has neither brotli nor zstd, and ADR-040 holds the
fabric's tooling to the standard library; a brotli module would be an
unpinned dependency diverging between accounts. The codec is between two
carriers only: the daemon never decompresses and no human client
receives these payloads, so InterWeave's choice for its human facade
does not bind it. Why, the receipt: rule 6 sends a `TO-ROLE` or a
broadcast to every roster member, and each filters as its inbox does;
a member that filters a message out would never append it, so under the
old text its sender retried it for ever.

Raised by python-dev-02 building the carrier (j89, its QUESTIONs of
2026-10-24); the contract is its draft, reviewed and changed by the
coordinator. Accepted by the owner, 2026-10-24 ("adr 64 accepted", in the
coordinator's session).

### Amendment 2026-10-25 — an InterWeave install or update is a control-plane action, checked after the restart

What changed: §5 gains rule 14. Installing or updating the InterWeave
programs is a control-plane action. It restarts the units that were
running, checks them through the control plane (each of those units
active, the daemon's process running the program now installed, the
programs release.json pins printing their version, the carrier
answering `status`; on a first install, the version alone), and
reports done only after that check. A failed check puts
back the previous programs and says so. The same check is the control
plane's read of each account's InterWeave state after any restart.

Why: the archive's `install.sh` replaces the programs and enables
nothing, so a running daemon keeps the old binary until it is
restarted (the carrier, the fabric's own client, restarts after it),
and the restart takes the account's InterWeave channel down. If the restart goes wrong, the agent is unreachable on
that channel and nobody is told. The control plane stays on the relay
(rule 12), so it can still reach the account while that channel is
down. It is therefore the one place that can confirm the account came
back.

Raised and accepted by the owner, 2026-10-25, in the coordinator's
session: "when an install/update of interweave happens the
channel/communication become unavailable, if things go wrong agent
become 'invisible' so a control plane check after the restart should
be required".

The same amendment records that the build's precondition is met: §6,
§8 and the Scope line name InterWeave v0.1.0, pinned in
`runtime/interweave/release.json`, instead of waiting on a tag. Its
review (PR #376, round 1) found two gaps in rule 14 as first written,
closed before it landed: a first install has no running unit and no
previous programs, so its check is the version and its reply says so;
and a program's `--version` on disk reports the new version even when
the running process was never restarted, so the check is that the
daemon unit's process runs the program now installed.

### Amendment 2026-10-26 — The roster's ports are reserved from the host's ephemeral range

What changed: §5 rule 1 says the roster's port range is reserved on the
host, so the kernel never hands one of its ports out as the source port
of an outgoing connection.

Why: the first fleet start (2026-10-26) found the host's ephemeral range
at 32768-60999, which holds the roster's 47100-47199. With the fleet's daemons
dialling each other, an outgoing connection had taken 47124, the
coordinator's roster port, as its source port, and the coordinator's
daemon exited "Address already in use" five times while nothing
listened there; a later try started it. Rule 13 measured the kernel's
refusal of a held port; this is the same refusal from a port no daemon
meant to hold. The owner reserved 47100-47199 the same day
(`/etc/sysctl.d/90-interweave-roster-ports.conf`); reserved ports stay
bindable explicitly. A second host needs the same before its first
start. Raised by the coordinator from that start. Accepted by the owner,
2026-10-26 ("yes", in the coordinator's session, asked whether the
rule 1 amendment is accepted).

### Amendment 2026-10-26 — The parity evidence is gathered through the control plane

What changed: §5 rule 11 names how the report's inputs reach the
operator. The arrival logs and delivery records are per account, so
`fabric-ctl all interweave-evidence` (ADR-029 §2, python-dev-02's #390,
j94) reads them, metadata only, and `gzcoord-carrier parity --collected`
computes the report from the files it wrote. The rule's content (the
window, the pairs, the counts, the rollback drill) is unchanged.

### Amendment 2026-10-27 — One host is the first milestone; a second host is the next

The owner, 2026-10-27, on reading that InterWeave is one host only by
ADR-064 rule 1: "that is not a rule, is a first milestone". The fleet
is to move agents to remote hosts (the first likely edge-hosting). Whether
the control plane rides InterWeave is agent-fabric j422's question;
rule 12 stands until its own amendment. §2's lead and one-host bullet, rule 1 and §7
now call one host the first milestone and a second host the next,
opened by an amendment naming the host, routable roster addresses and
how InterWeave ADR-0034 §7 and SPIKE-004's limits are consumed or
accepted on the owner's word. Until it lands, profiles still listen on
`127.0.0.1` only; nothing else changes.

### Amendment 2026-10-28 — The pin moves to InterWeave v0.2.0; the record names the pin, not a version

What changed: `runtime/interweave/release.json` `current` is 0.2.0
(tag v0.2.0, commit 32ade966, release run 40568434157 attempt 1,
success), its 0.1.0 entry kept. The archive's SHA-256 was computed from
fabric-coordinator's own download and matched the release page's
digest and the `.sha256` asset; `transportctl` and `transport-daemon`
print `0.2.0+32ade966cff8`, and their digests are pinned beside it. The
two user-unit templates are byte-for-byte the ones 0.1.0 installed.
§6 and §8 now name the pin, not a version, so the next move is a commit
to release.json alone.

Why: the owner, 2026-10-28, in the coordinator's session: "0.2.0
landed". The fleet installs it by `fabric-ctl <login|all>
interweave-install` (rule 14), two accounts first with rule 13's
procedure re-run on the new programs, then the rest; the dual run's
parity window counts from after the fleet runs one version.

### Amendment 2026-10-28 — The control plane rides the profile's fabric-control endpoint through interweave-human

What changed: rule 12 no longer keeps the control plane on the relay.
It rides the GZCoord profile on its own `fabric-control` endpoint,
through `interweave-human` under agentd (ADR-029 rule 18, amended the
same day), never through this record's carrier; the profile is the
control plane's alone (its only human endpoint, no person's client,
`gzcoord` automated-only). §3's first alternative says why the CLI,
refused for GZCoord, is taken for control. Rule 14's install, start,
stop and check stay on the relay. Rule 12 also says what the render
configures (`fabric-control`, the default endpoint pinned to `gzcoord`,
no channels) and that this carrier refuses a `fabric-control/1 ` body,
both built with ADR-029 rule 18's carrier and not before.
§6 no longer says an off-host agent stays on the relay alone.

Why: the owner's direction of 2026-10-27 (the control plane on the
InterWeave CLI, so agents can move hosts; agent-fabric j422), and
InterWeave #477 in v0.2.0, which answered §1's objections to the CLI
for traffic of this shape. The second-host amendment of rule 1 is
drafted in `docs/proposals/j422-control-plane-on-interweave-cli.md`
and waits for a named host.

### Amendment 2026-10-31 — The archive is checked against the owner's minisign signature as well as its digest

What changed: rule 4 adds that the archive must also verify against the
owner's minisign signature before it is extracted, the key pinned in
`runtime/interweave/release.json` as InterWeave's
`packaging/release-keys.toml` holds it on InterWeave's main (the copy its
release job signs with), and that a release with no signature is not
installed. The pin carries, per release, the key and the InterWeave commit
it was read from, and, per build, the signature's three lines, so nothing
about the signature is fetched at install time. v0.1.0, which predates
the key, is marked unsigned.

Why: the digest proves the bytes are the ones fabric-coordinator
reviewed, not that the owner released them; a digest copied wrong at a
pin move, or taken from a page that was not the release's, installs
whatever it names. v0.2.0 is the first release that ships a `.minisig`,
and InterWeave's release job refuses to publish an archive its pinned
key cannot check. The measurement, with its controls, is
`docs/live-checks/2026-10-31-interweave-archive-signature.md`: the
signature verifies with `minisign` and with the standard library alone
(BLAKE2b-512 and Ed25519 verification), which is what the installer
uses, since the fleet's pinned Python has no `cryptography` and no host
is provisioned with `minisign`. The installer's check is python-dev's
(agent-fabric j449); until it lands the pin's new fields are read by no
code, and the digest stays the only check.

### Amendment 2026-11-01 — Provisioning makes the reserved ports and keeps them across a reboot

What changed: rule 1 adds who makes the reservation and keeps it:
provisioning, from the roster's range, by `fabric-host <host> persist`
(`tools/fabric/provisioning/persist_host_settings.py`, python-dev's #449,
agent-fabric j469). It adds the range to the live value, keeping any other
reservation, and reads it back; where the root does not survive a reboot
(a Qubes AppVM) it installs `/rw/config/rc.local.d/agent-fabric-interweave.rc`,
which adds the range at boot, and elsewhere
`/etc/sysctl.d/90-agent-fabric-interweave.conf`. `fabric-ctl <login>
interweave` reports `reserved_ports` (`covered`, `not-covered`, or
`unreadable` with its reason), and a start refused for the reservation
names the step as the fix. The step fixes `not-covered`; an `unreadable`
roster or live value it refuses too, since writing over a value it cannot
parse would drop whatever that value holds.

Why: the 2026-10-26 amendment's reservation was a file the owner put in
`/etc/sysctl.d/`, and develop-qzapp is an AppVM whose `/etc` comes back
from the template: after the reboot of 2026-10-30 05:08Z the value was
empty, and `fabric-ctl all interweave-start` refused all 30 accounts. The
owner's hand copy under `/rw` restored it, written over any other
reservation and from a range typed by hand. A setting the carrier cannot
start without is provisioning's, like the accounts' own boot script
(ADR-010). The measurement, with its controls and what it leaves for the
next reboot, is `docs/live-checks/2026-11-01-reserved-ports-persist.md`.

### Amendment 2026-11-08 — The parity soak includes a relay-outage drill

What changed: rule 11's soak adds a relay-outage drill beside the
rollback drill: the relay refuses every fetch for part of the window,
and a message only the InterWeave carrier holds reaches its addressee's
session, is not shown again when the inbox watch restarts, and is not
shown again when the relay comes back with its own copy, which is then
acknowledged. The parity report cannot show this: `fabric-ctl all
interweave-evidence` collects arrival logs and delivery records, and
`gzcoord-carrier parity` (`tools/fabric/gzcoord/carrier/parity.py`)
renders only the rollback drill, while the three properties are in the
addressee's shown ledger (`gzcoord-shown.jsonl`) and the relay's
acknowledgements. So the drill's evidence is a `docs/live-checks/`
record read from those, beside the report; parity tooling that reads
them is owed, not built. The relay stays the transport of
record; the drill is evidence the owner's word on a switch is given on,
not a switch.

Why: an external review of the transport (agent-fabric j598) found that
the inbox watch read the carrier only after a relay fetch succeeded
(`tools/fabric/gzcoord/inbox_parts/watch.py`), so in a relay outage the
second carrier delivered nothing to the session, and the rollback drill,
which switches off the other carrier, could not have shown it.
python-dev's BlueTeam-OU/agent-fabric#499 (j115, merged 2026-11-07)
fixed the watch and proves the three properties against a relay that
answers 500 to every fetch (`tests/test_gzcoord_carrier_inbox.py`, cases
(a)–(c); #499 reports (a) and (c) failing before the fix, while (b), no
second showing after a restart, also held before it, when nothing was
shown at all). That is a test double of the
relay; a claim that the carrier covers a relay outage rests on the live
drill. Known limit: a relay that accepts the wait and never answers
delays a carrier-only message by one wait slice plus the request
timeout (`inbox.py` fetches with `slice_ + API_TIMEOUT`, 55 s and 300 s),
up to about six minutes, since the watch asks the carrier only after
the fetch returns or fails; a relay that refuses is read at once.

### Amendment 2026-11-08 — The parity report reads the relay-outage drill

The amendment above left the drill's tooling owed: the report rendered
only the rollback drill, and the three properties were to be read by
hand from the addressee's shown ledger and the relay's
acknowledgements. python-dev-03's BlueTeam-OU/agent-fabric#509 (j118)
builds it. The inbox watch now logs each acknowledgement it makes
(`gzcoord-acks.jsonl`, a refused one included), `interweave-evidence`
gathers that log and the shown ledger as two more sections (ADR-029
amendment of the same date), and `gzcoord-carrier parity --collected
PATH --relay-drill START END` adds a "Relay-outage drill" section: per
(MESSAGE-ID, addressee) made in the drill, whether the carrier alone
held it, whether it was shown once, shown again after a restart or on
the relay's return, and whether the relay copy was acknowledged, an
unknown kept unknown. The live drill's record in `docs/live-checks/`
is still what the owner's word is given on.

What changed in meaning: the acknowledgement evidence is the account's
record of the relay's answer to its `POST /api/ack`, not the relay's
own state. The relay has no endpoint that reads a consumer's cursor
without being that consumer, and a live relay read from the control
daemon would put the account's token in a second path. An ack that
moved the cursor past a message without naming it is not credited; the
watch acknowledges each record by its id.

Written by fabric-coordinator as job j652, beside the ADR-029 amendment
python-dev-03 asked for (OBSERVATION 01a1ba62).

### Amendment 2026-11-11 — The second host is fabric-h2, reached from develop-qzapp only

Rule 1's next milestone opened in the 2026-10-27 amendment on three
conditions: a named host, routable addresses for its accounts, and
InterWeave ADR-0034 §7 and SPIKE-004 consumed or accepted. This
amendment names the host and says how the other two are met.

The host is `fabric-h2`, VM 101 on the Proxmox node s13337, which
also runs gzapp in production. The node is not a fabric host. devex-tooling
created the VM through the PVE API (j320), the owner installed
AlmaLinux 10.2 on its console, and it is registered with its sshd host
keys pinned. `fabric-host fabric-h2 check` answers
(`docs/live-checks/2026-11-11-fabric-h2-registered.md`).

The network is not the plan's. `docs/proposals/j422-control-plane-on-interweave-cli.md`
§3.1 decided a WireGuard overlay run by each host's operator, and the
owner had left the mesh question to the day the host existed. On
2026-11-11 the owner chose neither. develop-qzapp reaches fabric-h2
over the LAN and the VPN it already has, and fabric-h2's address is
reserved in the LAN's DHCP. The live check found that the way back is
closed: from fabric-h2, a connection to develop-qzapp's address as
fabric-h2 sees it fails. So every connection between the two hosts
is opened by develop-qzapp, and the render's static bootstrap on
fabric-h2 to a develop-qzapp row dials nothing. Whether InterWeave
keeps a connection usable both ways when only one side can dial is
what P2's two-host check measures. ADR-0055 decision 5b's
two-namespace case had both sides dialable.

The gates. InterWeave's ADR-0055 decision 5b (A 2026-10-27) states the
limits of a two-host deployment: static operator-supplied addresses,
no discovery, connectivity roles off. The owner accepted them for the
first remote host that day. ADR-034's order put the relay drill
(§7 step 2, done 2026-11-07) and the scheduled drain (step 3, built,
with its 14-day bound reported but not held) before a second host. On
2026-11-11 the owner waived the held bound and P1's control parity
report for P2 only: the registry entry, and a throwaway login's ping,
identity and one GZCoord message each way.

What stays as planned. An agent moves to fabric-h2, edge-hosting
first (plan §3.5), only on the owner's word on the control parity
report. Its keyring and ADR-038 subkey are carried over and not
rotated, on the owner's word of 2026-10-30 ("move means move"), which
reverses the plan's §3.4. Whether the agents run in the VM itself or
in a container inside it stays the owner's to decide. ADR-048 is
amended the same day for sshd beyond loopback.

Written by fabric-coordinator as job j706, from architect-cto-01's
REQUEST 01a1c063.

### Amendment 2026-11-12 — the second host is any host in the registry, not a named one

What changed: rule 1's paragraph on the second host no longer names the
host, its Proxmox node, the coordinator's host by name or the owner's two
waivers for the throwaway login. It says a second host is one registered in
`runtime/hosts/registry.json`, reached directly by the coordinator's host,
with no overlay, connections opening only from the coordinator's host, its
firewall admitting the roster's range only from that host's address, the
InterWeave limits accepted on the owner's word, a third host a further
amendment, and an agent moving there only on the owner's word on the
control parity report. The first-milestone sentence is unchanged; the
next milestone, which opened by an amendment naming the host, now opens
once the host is registered in `runtime/hosts/registry.json` and named in
the operator's inventory, ADR-069 here; §2's one-host bullet and §7 say
the same.

Why: ADR-045 §5 rule 4. Rules 2-14 and rule 1's milestone are the carrier;
the named second host and its waivers are this deployment's
(docs/split/adr-classification.md, ADR-064 row): ADR-069 rule 2 holds
fabric-h2 and the owner's two waivers, and the host is registered in
`runtime/hosts/registry.json`.

### Amendment 2026-11-13 — The relay-outage drill reads the senders' backfill logs

The drill's three properties showed that a message the carrier alone
held reached its addressee and was not shown twice; none showed that
the relay's record, still the transport of record (rule 11), ever got
it. python-dev-03's BlueTeam-OU/agent-fabric#573 (j134) backfills the
relay as it returns and logs each finished row to the sender's
`gzcoord-backfill.jsonl` (MESSAGE-ID, outcome, time, delay, channel),
but nothing read that log. python-dev-02's BlueTeam-OU/agent-fabric#590
(j145) gathers it as a fifth `interweave-evidence` section (ADR-029
amendment of the same date) and `gzcoord-carrier parity --relay-drill`
reads it across every account, since the log is the sender's: for each
pair the carrier alone held, a "relay record" column (posted or present
with the delay, over-age, none, or not collected) and a fourth property.

Over-age or none fails the property. A collection without the log (one
made before #590, such as the 2026-11-12 drill's) or with a line that
could not be read reads "not collected" and the property "not judged":
never passed and never a refusal, so earlier collections still compute.
Rule 11's switching condition is otherwise unchanged; the cutover's own
amendment of ADR-033 is not this one.

### Amendment 2026-11-14 — A send the relay took counts as on its record

The fourth property asked whether every message the carrier alone held
reached the relay's record by backfill. A message the relay accepted at
send needs no backfill and left no line, so the property read "none"
for a message the relay held all along. python-dev-04's
BlueTeam-OU/agent-fabric#592 (j120) gathers a derived `relay-took-send`
row for each such send (ADR-029 amendment of the same date), and
`gzcoord-carrier parity --relay-drill` reads it as held, after a
backfill that posted or found the message present and ahead of
over-age and none; the report says "the relay took it at send".

"None" is now said only when the sender's collection carries the
derived rows (`meta.json` `backfill_log.send_rows` true) as well as its
whole log; a collection without them, as every one made before #592,
reads "not collected" and the property "not judged", never passed and
never a refusal. The switching condition is otherwise unchanged.

### Amendment 2026-11-14 — A second host with no fixed coordinator address is reached at a public forward, any source

Rule 1 had the second host's firewall admit the roster's range only from
the coordinator's host's address as the second host sees it, and the
2026-11-11 amendment had develop-qzapp reach fabric-h2 over the LAN and
its VPN. develop-qzapp runs on the owner's laptop, which travels, so the
coordinator's host has no fixed public address to admit. On 2026-11-13
the owner asked fabric-h2's provider, who manages the OPNsense in front
of its node, for a DNAT of the public address's TCP 47100-47199 to the
VM on the same ports and a WAN rule admitting it from any source
(devex-tooling's REQUEST 01a1d3c7-8b7d-718f-bb6e-c77c11fd9f70).

Rule 1 now allows that shape where the coordinator's host has no fixed
address, on the owner's word, named in the operator's record: the
registry's `interweave_address` is the public address, the second host
still cannot dial back, and admission is the roster's PeerId allowlist
alone — deny by default, a row counting only when signed by its login
and countersigned by the coordinator, so an unknown source opens TCP and
gets no session. What is left exposed is InterWeave's transport
handshake and parser, reachable from the internet. The owner accepted it
on 2026-11-14, in the coordinator's session, as a known limit for
fabric-h2 over the whole range; ADR-069 rule 2 records the forward and
the word. The address-bound form stays the default for a second host
whose coordinator has a fixed address.

### Amendment 2026-11-14 — The cutover past the dual run: data plane first, three modes per account

The owner asked on 2026-11-13 what stands between the fleet and a
GZCoord data plane on InterWeave only; the answer is the plan
`docs/proposals/gzcoord-interweave-only-cutover.md`. The owner decided
the same day, in the coordinator's session, each as the plan
recommended: D1, the data plane first, through gates 1 and 2, with
presence and the queue moved off the relay's outage path inside gate 2,
and the relay's retirement, control included, a later gate 3; D2 and
D10, three modes per account, `relay-record`, `carrier-record`,
`carrier-only`, set by a signed control action and kept in the account's
state, not in a committed file, python-dev-02 and python-dev-03 first and
the coordinator's account last; D5, the global seq, keyword alerts on
others' traffic and the whole-channel record are given up. §7 now names
that path. No rule moves yet: rules 7, 8, 11 and 14 change when each
gate's word is given, on the evidence the plan's §4 names. The retention
period for the relay's last database copy is not named yet.

### Amendment 2026-11-15 — The drills read each account's watch log; a carrier-outage drill is judged

Rule 11's relay-outage drill could not say whether a watch restarted or
gave up inside the outage. BlueTeam-OU/agent-fabric#620 (j152) gathers
each account's watch log (ADR-029 amendment of the same date), and
`gzcoord-carrier parity --relay-drill` prints per account the starts
inside the drill, each with how the watch before it ended, and whether
a watch gave up (exit 5); an account whose log was not collected whole
reads not collected, never none.

Gate 2 of `docs/proposals/gzcoord-interweave-only-cutover.md` names a
carrier-outage drill, one account's units stopped in `carrier-record`.
Rule 11 now says how it is judged: `parity --carrier-drill START END
LOGIN` takes every message addressed to that account, made inside the
window, that a sender's outbox recorded and that no copy reached before
the window ended, and asks that the carrier delivered it once after it
(the relay mirror's copy beside it is normal; a second copy of either
carrier fails) and that it was shown to the session once. A pair the files cannot show, a showing
interrupted for one, is unsettled, never passed.

### Amendment 2026-11-16 — journal off, a carrier mode sends through the carrier and refuses a receive

What changed: §5 rule 8's last sentence said that with the journal off
the route is the relay alone. It now says the route is the mode's
primary with no mirror: the relay alone in `relay-record`, as before;
in `carrier-record` and `carrier-only` the carrier, the send appending
its bypass line first (ADR-041 rule 10) and the outbox keeping the
text; and a journal-off receive is refused in both carrier modes.

Why: the cutover plan's D7 (`docs/proposals/gzcoord-interweave-only-cutover.md`
§7). A relay-alone route has no place once an account leaves the relay,
and the outbox already keeps what a journal-off send carried, so the
carrier can take it with its audit line. A receive has nothing to keep
the arrival in; the human relay is the break-glass for an account whose
journal cannot be written. The code landed first, in #623 (W17,
`tools/fabric/gzcoord/transport/__init__.py` `open_transport`); this
amendment brings the record to it, as #624's review found it behind.

Accepted by the owner, 2026-11-15 (D7, in the coordinator's session).
ADR-041 rule 10 is amended the same day for the receive.

### Amendment 2026-11-18 — The data plane's first gate: the record is the account's mode's

What changed: §2's dual-run bullet and rule 11 said the relay stays the
transport of record until the owner's word. The word is given, and the
record is now the account's mode's (§7): the relay in `relay-record`,
InterWeave in `carrier-record`, where the relay is the mirror both
ways. Every message still goes by both carriers; the dual run ends at
gate 2. Rule 11 keeps the parity report and the drills as the evidence
a later word is given on. Rule 7 says which carrier sets the journal
row: the mode's primary posts first, so in `carrier-record` the
carrier's acceptance sets it; the row is still accepted when either
carrier accepts, and in `carrier-record` the send's exit status is the
carrier's answer alone, a relay mirror's copy said and never counted
(`send.py` `carrier_not_accepted`, #613). In `relay-record` nothing
changes: a carrier mirror's copy is said only for a `TO` to one login.

Why: gate 1 of the cutover plan
(`docs/proposals/gzcoord-interweave-only-cutover.md` §4), whose evidence
is filed: #573's real-carrier read-back, the rollback drill
(`docs/live-checks/2026-11-12-interweave-drills.md`), the relay-outage
drill (`docs/live-checks/2026-11-15-relay-outage-drill.md`) and the
parity report of 562 pairs with no InterWeave miss and no duplicate
copy (`docs/live-checks/2026-11-18-interweave-parity.md`). The first
accounts to move are python-dev-02 and python-dev-03 (§7, D8), by the
signed `interweave-mode` action, after this amendment merges and after
the fix of a `send.py` defect #650's review found: a send is put on the
sent ledger once its primary took it, whether or not the relay did (a
`carrier-record` send whose mirror failed, a `carrier-only` send, a send under
`GZCOORD_TRANSPORT_MODE=carrier-only`), and is then never backfilled (REQUEST 01a1ed4e-82ec to python-dev).

Accepted by the owner, 2026-11-18, in the coordinator's session (gate
1's word). ADR-033 is amended the same day.

### Amendment 2026-11-18 — The carrier's own ops when control rides InterWeave alone

Rule 14 kept installing, starting and stopping the carrier, and reading
its state, on the relay, because they must reach an account while its
InterWeave channel is down. With `control_carrier` naming InterWeave
alone (ADR-029 rule 18) there is no relay. BlueTeam-OU/agent-fabric#656
(python-dev-04, j145) sends install, start and stop only through
ADR-029 rule 19's break-glass path, as before, and carries the read over
InterWeave while the carrier answers; an account that has not answered
within 30 seconds, or that the send never reached, is read again through
that path, and the row names which path answered. Before #656 the
carrier computed the read and dropped it at all four of its refusal
sites; it now answers it only when agentd runs on InterWeave alone.
Under `relay` and `dual` nothing changes.

### Amendment 2026-11-18 — An account starts its own carrier

On 2026-11-18 the coordinator's two fleet upgrades (for #656 and #659)
restarted every account's carrier. The inbox watches of legal-expert-ge
and rust-services-dev-01 gave up after 15 minutes of silence (exit 5).
The text they gave up with named `fabric-ctl <login> interweave` and
`interweave-start`, and both refused those logins: neither is a host
operator in `runtime/hosts/registry.json`. Both agents stopped and
reported to the coordinator, although their carriers were by then
running again. Rule 14 made every start a control-plane action because
an install or update takes the channel down and can fail unseen.
Starting units that are both down, from the programs the pin names,
cannot make an account less reachable than it already is, so that start
moves to the account's own login. A restart does not: `interweave-start`
restarts running units, and a failed check then stops both, so a
restart or a start over a live unit would be an unsigned stop. The
command therefore refuses unless both units are inactive or failed (a
unit in auto-restart reads activating and counts as running), and when
the installed programs are not the pin's (#658 review rounds 1 and 2,
F1). Its failed check stops what it started and, unlike the signed
start, which disables both, leaves each unit enabled or disabled as it
was; it renders no configuration (rounds 2 and 3, F6 and F8). Units that
are down because an operator stopped them must stay down: a signed stop,
a drill's window and a failed signed start all leave both units
disabled, while a crash or an upgrade's restart leaves them enabled. So
the command also refuses unless both are enabled, and it takes the
account's install/start/stop lock (ADR-029 rule 12), so it never runs
beside a signed action (#658 full review, F9). A failed check leaves a
mark only a signed install, start or stop clears, and the command
refuses while it stands; without it a failed start would leave the
units enabled and down, the state the next self-start accepts, and an
agent retrying after each give-up would start and stop a broken carrier
in a loop (#658 full review round 2). The command writes the mark under
the lock before it starts anything and clears it only on a passing check,
so an interrupted self-start leaves the mark too; the row and the DIGEST
list the mark among the conditions (round 3, F13). Rule 14 now cites
ADR-029 rule 18 alone for keeping install and update on the relay, since
rule 12 points to rule 14 (round 3, F12). Install, update, restart
and stop stay as they were. The local command and the watch's exit text
are python-dev's to build.

### Amendment 2026-11-26 — A pair that did not answer is started again before a rollback

On 2026-11-26 the move of the pin from InterWeave 0.3.0 to 0.4.0 left
accounts dark. After the install restarted both units, the channel
check failed on accounts under host load, and rule 14 then put back the
0.3.0 programs. Started by hand with the start's longer status wait,
the same 0.4.0 programs came up on two accounts at host load 40 to 53:
the carrier verifies the roster before it opens its socket, and the
restart's check gave it less time than the start does. The rollback
itself did not bring the account back: the pinned human-facing program
refuses the 0.3.0 one, so programs that were "back" were not carrying,
and the reply did not say so. One start was refused twice because the
previous daemon's closed connection held its port in TIME_WAIT for the
kernel's 60 seconds; it succeeded minutes later. So, when both units
ran, the manager answered and the login resolves, a failed check now
stops both and starts them once, as a start does, before any rollback,
and a failure of that stop or start goes on to it; a rollback onto
programs the pin refuses is reported as not carrying, with the pin's
refusal; and the signed start, and the retry's start, wait up to 75 seconds
for a port held only in TIME_WAIT when the pair is not both running
and the daemon is not active, while any other holder refuses it at
once; the account's self-start does not look at the port. `install.sh` is
not run again for the retry: its programs are in place and match the
pin. Built by python-dev-04 on #715 (REQUEST 01a21930, j165); the rule
text is the coordinator's (j1116).

### Amendment 2026-11-27 — The second host's firewall admission is provisioned

Rule 1 said a second host's firewall admits the roster's range from the
coordinator's address or, behind a public forward, from any source. It
did not say who makes that admission. On 2026-11-27 the owner said the
provider's forward 195.69.140.18 → fabric-h2 was implemented. The probe
from develop-qzapp
(`operator/docs/live-checks/2026-11-27-fabric-h2-public-forward.md`)
reached the VM, and fabric-h2's firewalld rejected the range: its zone
admits ssh, cockpit and dhcpv6-client and no port. `fabric-host persist`
makes the port reservation only. A port opened by hand would be lost the
way the hand-made sysctl was (A 2026-11-01), and nothing would read it
back.

The registry entry now carries `interweave_admit`: `any` where
`interweave_address` is a public forward admitted from any source on the
owner's word (#597, 2026-11-14), else the coordinator's host's address
or CIDR as the second host sees it. The schema requires it with
`interweave_address`, so a host whose profiles listen on the wildcard
cannot be registered without a word on who may connect. A host with
neither field keeps its profiles on loopback and gets no admission.

`fabric-host <host> persist` makes the admission in the host's firewall
from the roster's `port_range` and that field, permanent and live, and
reads it back. A host whose firewall it cannot read or set is a failure
of the step. Under-admitting is visible: the start's own read and the
outside probe fail. Over-admitting is not, so the step never opens
wider than the field says. The whole range is admitted, not only the
placed profiles' ports, as #597 chose. TCP only: every carrier listener
measured is TCP.

### Amendment 2026-11-28 — Gate 2: every account in carrier-only, the dual run ends

What changed: §2's dual run said every message goes by both carriers;
that holds in `relay-record` and `carrier-record` only. In
`carrier-only` `open_transport` builds no relay transport, so the send,
the inbox, the watch and the replay call no relay, and the backfill, a no-op there
(W9), was deleted with W15-A (#723). Every account is now in `carrier-only`, so
the dual run has ended and the relay carries no GZCoord message. An
account with no `transport-mode.json` reads `mode.DEFAULT`, which W15-A
(#723) made `carrier-only`, and since W15-A no mode builds a relay
transport.

Rule 8: until W15-A the journal-off route followed the mode's primary
with no mirror, a receive refused in the carrier modes with the human
relay named as the break-glass. Since W15-A (#723) `open_transport`
builds the carrier alone in every mode: a journal-off send goes by it, a
receive is refused. The rule says so, and that the relay-alone route no
longer exists for any mode file to name.

Rule 11 names `carrier-only` and records gate 2's word. Rule 14 said an
account the check cannot confirm is off the InterWeave channel "and the
relay carries for it alone": under `carrier-only` nothing does; each
sender's outbox keeps the delivery and retries it, 1 s doubling to
5 min, never given up without its operator (`carrier/record.py`
`backoff`), so it arrives when the account is back (drill A). §6's first
bullet and §7 say the same.

Not changed: rule 14's sentence that the agent reports a failed
self-start to the coordinator over the relay where its mode still has
one is a duty of the agent, not something `control/carrier_selfstart.py`
does; under `carrier-only` it says so in its own session. Install, start, stop and the read of an account's InterWeave
state stay on the relay under control's `dual` (ADR-029 rule 18);
control does not leave the relay at gate 2.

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
Control stays `dual` on the relay until gate 3 (ADR-029 rule 18).

The owner's word, 2026-11-27, in the coordinator's session: "1 do last
check 2 arm when green the 3 do the switch", after the word of
2026-11-26: "Interweave must become the only transport as soon as you
have completed eventual remaining steps".

ADR-033 is amended the same day (the relay carries control only), with
ADR-041 rule 7, ADR-030 rule 3 and ADR-069 §1.

### Amendment 2026-11-28 — W15: one transport, the mode picks none

What changed: since W15-A (#723, merged 2026-11-28 16:59Z)
`transport/__init__.py` `open_transport` builds the carrier
(`CarrierPrimary`) alone in every mode, and `transport/relay.py` and
`backfill.py` are deleted. The modes now name the stages the fleet
passed through and choose no transport. The rules still described the
dual run's two copies:

- §2's dual run is in the past tense: what `relay-record` and
  `carrier-record` did until W15.
- Rule 7: the journal row was reported by "both adapters", the first to
  accept setting its provenance. `send.py` reports the carrier's
  outcome alone (`gzcoord-out-final ... --carrier`), a failed row
  naming the carrier that failed; no relay mirror's copy is posted.
- Rule 9: the re-show of a mismatched InterWeave copy after the relay's
  copy was shown. `carrier/ledger.py` `decide` re-shows only when the
  ledger's first final line is the relay's, which no inbox writes since
  W15, so the rule holds for a ledger line from before it.
- Rule 11: what the mode file still governs. `mode.py`'s contract and
  its readers: `control/presence.py` `ask_presence` (whether
  the relay is also asked), `carrier/position.py` `for_mode` (the
  position report in `carrier-only`), `watch-on-stop.py`
  `carrier_leads` (the Stop hook's probe), `send.py` (whether to say the
  presence child's relay token could not be used), and `control/transport_mode.py`, the
  signed action that writes and reads it. None of them builds a
  transport. The parity report reads one carrier
  (`carrier/parity.py`), and `gzcoord-carrier parity` has no
  `--relay-drill` (`carrier/main.py`): the rule's relay-outage drill
  and backfill-log property were judged before W15 and are judged by
  no report now.
- Rule 14 on main said an account off the InterWeave channel is one
  "the relay carries for it alone (rule 11)", and that a failed
  self-start is reported "to the coordinator over the relay where its
  mode still has one; under `carrier-only` it says so in its own
  session". It now says nothing else carries for such an account in any
  mode since W15, each sender's carrier retrying to the receipt, and that
  the failure is said in the agent's own session, since no mode has a
  relay to report it over. The carrier-drill's "relay mirror's copy
  beside it is normal" is put before W15.
- §6's first bullet on main said "Every message is posted twice" and
  that the relay keeps its single point of failure until the switch; it
  now says a message is posted once, by the carrier, in every mode since
  W15, and the relay is no point of failure for it.

The way back from InterWeave alone is no longer a mode move alone,
since no mode builds a relay transport: it is a revert of #723, then
each account moved with `fabric-ctl <login> interweave-mode --mode
carrier-record`, and no further: from `carrier-only` the step back
stops at `carrier-record` (the plan's §6). Before #723 `open_transport` built
the carrier alone in `carrier-only`, the mode every account's file now
holds, so a revert alone puts no message on the relay; an account with
no mode file reads `relay-record`, the default before #723, once it is
reverted. The relay, which still runs for control until gate 3, is
there to return to.

Why: the plan's W15 (`docs/proposals/gzcoord-interweave-only-cutover.md`
§5) merged as #719 (W15-B, 2026-11-27 21:03Z) and #723 (W15-A); gate
2's amendment of the same day left rules 7 and 9 as they were. No new decision: the records follow what merged,
under the owner's word of 2026-11-26, "Interweave must become the only
transport as soon as you have completed eventual remaining steps".

ADR-033 is amended the same day for the same change.

### Amendment 2026-11-29 — A row without `host` is on the coordinator's host; a second host renders no dial for it

What changed, in two parts.

The record catches up with main. Rule 2 named a row's fields as login,
PeerId, endpoint and port, countersigned over those, with a static
bootstrap of loopback addresses only. Since the second host's work
(rule 1, A 2026-11-11 to 2026-11-14) the roster code has taken an
optional `host`: `canonical_row` signs it when a row has it, a peer on
another host is dialled at that host's `interweave_address` in
`runtime/hosts/registry.json`, an account whose own row names a host
listens on the wildcard of that address's family, and an own row naming
a host other than the identity address's is refused
(`tools/fabric/gzcoord/carrier/roster.py`). Rule 2 now says so.

The decision. On main a row without `host` is on the host of the
agent that reads it (`row_host`'s fallback to the dialling agent's own
host). That holds while every account is on one host. Rendered on
fabric-h2 it puts every develop-qzapp row on fabric-h2: the bootstrap
dials loopback ports where nothing listens, and the engine addresses
those agents as `fabric-h2/<login>`, so a message to
`develop-qzapp/<login>` finds no recipient and a message from one carries
the wrong `FROM`. A row without `host` is now on the coordinator's host,
the hosts registry's one entry with no `ssh` (the host the coordinator
runs on, by the registry's own description); a row on any other host
names it, and a row naming the coordinator's host is refused. One rule
decides the dial, the recipients and the `FROM` alike, as before. A
profile rendered on a second host allowlists every peer on the
coordinator's host but gives it no static-bootstrap entry: rule 1 has
only the coordinator's host dial, and the return rides the connection
it opened. Whether InterWeave keeps that connection usable both ways is
the two-host check's first measurement (ADR-069 rule 2).

Why: the owner, 2026-11-24, in the coordinator's session (j956),
deferred the roster's `host` to fabric-h2's first row and kept
develop-qzapp's rows hostless, for three reasons: a row with `host` is
countersigned over it and `admit_row` can neither add it nor re-sign an
existing row, so a host on develop-qzapp's rows would re-sign all of
them; an own row with a host listens on the wildcard, which rule 1
forbids on the first host; and develop-qzapp has no address fabric-h2
can dial. The renderer and engine change, with `roster-admit` taking a
row's host, is python-dev's (fabric-coordinator's job j1072); fabric-h2's
first row is signed and admitted after it lands.

### Amendment 2026-12-07 — An agent moves to a second host on the owner's word for that move, by the move tool, its keyring carried

What changed. Rule 1 said an agent moves to the second host "on the
owner's word on the control parity report, its keyring carried over,
not rotated". It now asks for the owner's word for each move, and names
the tool and what it carries.

The word. The owner's word of 2026-11-26 was on the control parity
report (ADR-029 rule 18, A 2026-11-26), and control moved to InterWeave
only at gate 3 (ADR-029, A 2026-12-02). Neither said anything about
moving an agent, so on 2026-12-05 the move was asked again, in the
coordinator's session (j715): the owner chose "move edge-hosting", now,
the agent directly in the VM, keyring and agent id carried, not
rotated. The arming word for the two changes the move needs (the roster
row, the placement) followed on 2026-12-07 ("Arm both"). A word on a
parity report is about a transport; a move changes where an agent's
key lives, so it is the owner's each time.

The tool. No carry path existed: `new_agent.py` refuses a host for an
already-placed login, and enrolling a lineage login re-keys its store.
`tools/fabric/move_agent.py` (python-dev's j189, #787) moves an existing
account: the keyring piped account to account through two `hostexec`
processes, read back against `identities/keys/<id>.asc` and tested with
a signature; the store cloned with its key ids unchanged; the jobs
exported and imported with their ids. The transport key is minted on
the target and the old roster row removed before the new one is
countersigned (rule 3); the `fabric-control` key is minted by agentd's
first run there. The cut-over stops the source, waits for the placement
change in `runtime/hosts/registry.json`, then starts the target and
pings it. The old account is kept stopped; locking it is the owner's.

The plan. `docs/proposals/j422-control-plane-on-interweave-cli.md`
§3.4 proposed rotating the ADR-038 subkey on the new host (its Q5). The
owner's "move means move" (2026-10-30) and the 2026-12-05 word answer
Q5: carry. The plan now says so.

The first move is edge-hosting's, from develop-qzapp to fabric-h2
(`operator/docs/live-checks/2026-12-07-edge-hosting-move-to-fabric-h2.md`).
A rename of the login to `edge-hosting-fabric-h2`, which the owner
preferred on 2026-11-29, follows as its own step after the move
(the owner, 2026-12-07: "Move, rename later").

### Amendment 2026-12-08 — The profile gains the claude endpoint for a session's channel

The owner made the session's own channel the top priority on 2026-12-08 (job j1355). §3 keeps the Claude Code channel bridge out of the carrier, and that stands: delivery must not stop when no session runs. The bridge joins the profile instead as a session's own endpoint, `claude`, admitting only the `claude-channel` client kind, beside `gzcoord` and `fabric-control`; the default endpoint stays `gzcoord`, so a message that names no endpoint still reaches the carrier and the inbox. The pinned 0.4.0 daemon takes the entry as written (read back on develop-qzapp, `docs/live-checks/2026-12-08-session-channel-allowlist.md`). Built by python-dev-01 in `roster.py`. What sends to the `claude` endpoint is not decided: until it is, a session's channel registers and carries nothing, and the inbox watch is the delivery (job j1356).

### Amendment 2026-12-08 — The sending carrier rings a session's claude endpoint after its receipt

The previous amendment gave the profile a `claude` endpoint and left open what sends to it (job j1356). The receiving carrier cannot: InterWeave fails a `direct.send` naming the profile's own PeerId with `InvalidArgument` before any network work, and its local IPC has no method that delivers to another endpoint of the same profile, at the v0.4.0 pin and on its main, with nothing planned (its failure model's answer is "local IPC/app communication instead"). A peer can: a send to `{peer, claude}` reaches the session as a channel turn when a session holds the lease, and the sender gets `RemoteEndpointUnavailable` when none does (the same code as for an undeclared endpoint), with no queue. Accepted is not shown: a send before a `claude -p` session's first turn was lost (an interactive session was not measured). Measured on scratch profiles, `docs/live-checks/2026-12-08-claude-endpoint-doorbell.md`. So the sender rings, after the receipt rather than on the send, because the receipt says the recipient's journal has the message and a session that drains finds it. Rule 15.

What rings is a doorbell, not a second copy: a copy on the channel would bypass the journal and the FROM verdict (ADR-041), put the sender's free text into a session unvalidated, and a compressed or chunked message does not arrive as one channel event. The doorbell's text is the carrier's own, from the MESSAGE-ID, the roster-mapped sender address and the message type.

Only a direct `TO` rings. The receipt also answers a copy the recipient filtered (contract §3), so a sender cannot tell which recipient of a `TO-ROLE` or broadcast copy kept it; carrying that in the receipt would change the payload old senders match on. Those copies, a message to the sender itself and presence keep the inbox watch alone. An old sender rings nothing and an old receiver is untouched (the doorbell goes to `claude`, never `gzcoord`), so the change needs no fleet-wide order.

Alternatives not taken: the receiving carrier forwards (needs InterWeave local delivery, which a REQUEST to InterWeave's architect-cto could ask for; revisit if it lands); every sender addresses `claude` with the full message (above); ringing on send (the session may drain before the journal has it). The launch prompt's channel section is reworded to match: a channel turn is a doorbell to read the inbox, not the message. Built by python-dev in the carrier (`engine.py`) and the prompt (`launch_prompt.py`, supply tier).

The bridge's arguments come from the plugin's configuration, never from `--channels`, so every `claude` process of a login starts a bridge for that login's `claude` endpoint. A helper without `--channels` gets `EndpointInUse` while the session holds the lease. While the session restarts, the helper wins the lease. A doorbell in that window is accepted and shown to no one, and the restarted session waits until the helper ends. Under `--strict-mcp-config` no bridge starts. This was measured with the plugin enabled from managed settings, `docs/live-checks/2026-12-09-helper-claude-lease.md`. So a `claude` process the fabric starts for anything but a session passes that flag, as `memory_hint.py` already does. Rule 15 says so, and §6 names what a doorbell costs: a second turn for a session running its channel, and a third direct message per delivery.

### Amendment 2026-12-12 — A roster change reaches a running pair at the next upgrade fabric

Rule 2 said a profile's `config.yaml` is rendered from the roster, never hand-edited, and not when a running pair renders again. A daemon trusts only the peers its config names, so a roster row merged after a pair started was refused by every running pair until someone restarted it. python-dev-01 built the fix in #727 (j277, merged 2026-11-29): `upgrade fabric` calls `control/upgrade.py` `rerender_roster`, which calls `carrier_install.rerender_running`. That re-renders a pair whose two units both run, under the account's install, start and stop lock, and restarts both only when the render differs from the file. Then it runs the same channel check a start runs. ADR-029 rule 18 recorded that, the control plane's half, on 2026-11-29. This amendment records the transport's half here, where the render and the check are defined.

A failed check after a re-render puts nothing back. Rule 14's rollback restores programs an install replaced, and a re-render replaced none: the old `config.yaml` would trust a roster that is no longer committed. The failure is in the upgrade's reply. A failed restart is different: the step puts the old file back, because a file that already equals the render reads as unchanged and would leave a daemon that never restarted on the old allowlist for good. The next upgrade then tries again, since the step runs on every upgrade, moved or not. The step also refuses, touching nothing, when the host's port reservation (rule 1) is missing, because a restart frees the daemon's port for a moment. A pair not both running is not touched: its next start renders, which was already so.

Where the fleet's pairs stand after the distribution of #727 is read back with `fabric-ctl all interweave` (job j85).

### Amendment 2026-12-15 — A coordinator's profile takes the fleet's fan-in: its daemon-wide direct bucket is the sum of its peers'

InterWeave's fleet run of 2026-11-17 (its `tests/automated-client/runs/2026-11-17-fleet-control-path.md`, finding F4) measured the receiving daemon's daemon-wide direct bucket, which every endpoint of a daemon shares. At its defaults (1200 a minute, burst 256) it took thirty peers sending nine 32 KiB messages each inside 5 s whole. At sixteen each, it answered `Overloaded` to 131–202 of 480, and to sends for the daemon's other endpoints too. The owner ruled the same day that no default changes: a fleet past it sets the pair in the receiving daemon's profile, and its senders retry `Overloaded` under the same id. InterWeave's architect-cto handed the setting to fabric-coordinator (INFO 01a1ea5f-efce-7974-876c-ef39cef6868c, job j931).

The fleet is past it. The roster has 33 rows, so a fleet-wide fan-out (`fabric-ctl all memory`, which sends each 32 KiB part as its own reply) brings 32 senders' parts to one daemon at once. On 2026-12-14 that harvest left 6 of 31 accounts short. The losing sends were logged by the senders' agentd as "the daemon was still retrying: busy", and the human client renders only `Overloaded` as busy (InterWeave v0.4.0 `crates/human/transport-client/src/problem.rs`). That does not show it was this bucket. At v0.4.0 `Overloaded` is also the per-peer bucket's answer, a full endpoint queue's and the sender's own in-flight bound's. The sender's half is python-dev's job j1519. This amendment removes the one refusal a fan-in to a holder hits only because the fan-in is fleet-wide.

The pinned 0.4.0 honours the pair: `refuse_unhonoured` lists it as taken from the profile since InterWeave #717, which v0.4.0 and v0.5.0 contain. Read back on develop-qzapp with the installed `transport-daemon 0.4.0+1b285844952b`, on a scratch profile: without a `direct` block it starts; with the pair at 3840 and 1024, and at 60000 and 2048, it starts; with `per_peer_burst` 64 it exits 1, "set to a value this build cannot honour yet"; with a misspelt key it exits 1, naming the field (blueteam-fabric's `docs/live-checks/2026-12-15-coordinator-fan-in-bucket.md`). So the render writes the two global keys and nothing else under `direct`, and a pin move checks that its release still takes them.

The value is the sum of the per-peer buckets the daemon already grants, 120 a minute and 32 burst for every other valid row: under it, the daemon-wide bucket can refuse no burst that every peer's own bucket admits. The rate is the binding limit before the burst is: 32 peers give 3840 and 1024. The schema's maxima cap it at 500 peers by rate and 64 by burst. A fixed number would go stale as the roster grows. The schema's maxima would raise the ceiling past what any peer's own bucket lets through, and would gain nothing.

Which profiles: a fabric-coordinator holder's, by `policies/authority.json`, since those are the logins that run fleet-wide fan-outs (`fabric-ctl all …`). When the account changes, the holders change there and the next render follows (charter: nothing else needs to change). Not taken: every profile, which drops the ruling's "the receiving daemon's" for nothing a non-holder receives; a list of logins in `roster.json`, a second place to keep in step with the holders; the coordinator's host, which is every account on it, not the receivers.

Built by python-dev in `roster.py`'s render. It reaches a holder's running pair at that account's next `upgrade fabric` (rule 2, A 2026-12-12). The fan-in read-back after that is the next fleet-wide `fabric-ctl all memory` from each holder, before and after.

### Amendment 2026-12-19 — the Stop hook reads no mode file and probes no transport

§5 rule 11 named the Stop hook, `watch-on-stop.py`, among the readers of the mode file, probing the relay or the carrier by the account's mode; ADR-033 §2 said the same of the relay, and is amended on this date too. #909 removed the relay-down marker and the relay and carrier probes from the hook (ad7562f24), and at its head the hook reads no mode file and opens no socket: a session without a running watch is asked for one like any other. Rule 11's readers of the mode file are now the presence ask, the carrier's position report and an addressed send's token line, and the rule says the Stop hook probes neither transport. The 2026-11-28 note stays as written, true of its day (#909 round 1 F4; its citation corrected in round 2 F7).
