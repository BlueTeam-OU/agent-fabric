# ADR-074 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-12-14 — the hypervisor account is behind the production fence

§5 rules 4 and 7. The record as accepted on 2026-12-13 fenced the
production host's key and put an act on production through the
hypervisor "under rule 4's gate", which a session had to choose to
follow. The blind review of BlueTeam-OU/agent-fabric#881 found that the
hypervisor credential stayed loaded outside the fence. gzapp's ADR-044
§2.8 says what it is: the owner's administrative account on the
provider's node. Its reach is its effective permissions on the node,
not a list of guests: as used so far it created a guest, placed
install media on the node's storage and read the node's network
configuration, and its guests hold production and the agents' host.
Rule 7 has the permissions read back before the next owner's word for
any credential of the account. So §4's "a staging session holds
nothing that reaches production" was not true. The owner chose the
fence on 2026-12-14, in the coordinator's session ("fence it as you
recommend"): the credential is unlocked only for work an owner's word
names, staging work included.

A full review of the next head found that devex-tooling has held an API
token of the same account in its own store since 2026-11-09 (it created
`fabric-h2` with it, j320), so §1's "the hypervisor layer has no holder"
was wrong and the fence could be walked past. The owner chose, on
2026-12-14 in the same session ("keep it and put it behind the fence"),
to keep the token and fence it: rule 7 puts every credential of the
account an agent holds under rule 3's custody and rules 4 and 5, and the
token leaves devex-tooling's store before the role's first launch. devex-tooling is placed on develop-qzapp, not the agents' host, so rules 4 and 5 bind the host a credential is unlocked on, and develop-qzapp's operator is the coordinator's own login; §8 lists the move as not built.

Rule 4 also names who reaches a loaded key or credential besides the
holder's session: the operator of the host it is unlocked on, who holds sudo, and the
coordinator through hostexec, and that a secret or ticket a session obtained in the window outlives the removal. Rule 1 says how a dotted project id
becomes a login, rule 8 that the hypervisor credential is outside
ADR-048 rule 8, and §6 that the operator's ADR-069 row lands with the login
(operator-fabric-h2's job j271). Citations of gzapp's records take the possessive, so they
never resolve to this repository's ADR-044.

### Amendment 2026-12-14 — a platform host's keys are pinned from a read on the host

§5 rule 2. A platform host has no row in the host registry, so
ADR-048 §5 rule 5, which pins a fabric host's keys in its row, does not
reach it, and the record named no other pin. The blind review of
BlueTeam-OU/agent-fabric#881 found the gap (F8), and gzapp's ADR-044
states no host-key rule to cite. The owner deferred the finding to this
round on 2026-12-14 ("fix all P3 that are waiting ... in one round").
Rule 2 now pins the keys in a file of the holder's that holds nothing
else, `~/.ssh/known_hosts.platform`, read on the host as ADR-048 rule 5
reads a fabric host's, and has a changed key refused rather than
accepted. The blind review of BlueTeam-OU/agent-fabric#893 (F3) found
that the default `~/.ssh/known_hosts` is no safe place for a pin:
OpenSSH's `UpdateHostKeys` is on by default with the default files, so
after a pinned key authenticates, ssh adds every other key the host
announces and drops pinned keys it no longer offers, which learns a key
with no read on the host. Naming a dedicated `UserKnownHostsFile` turns
that off, as it does for moveto's and `ssh-operator.sh`'s dedicated file
of fabric hosts, and the rule also says `UpdateHostKeys no` outright. The
re-review added `GlobalKnownHostsFile none`, so a key in the host's
system-wide file is not trusted either.

### Amendment 2026-12-30 — one unscopable account, its token held twice

§2, §4, §5 rules 4, 5 and 7, §6, §8 and the header. Rule 7 as amended on
2026-12-14 sent devex-tooling's API token of the hypervisor account out of
its store into rule 3 custody before `platform-ops-<project>`'s first
launch. The read of the account's effective permissions on 2026-12-17 (the
operator's live check of that date) found every privilege on `/vms`, the
console and the guest-agent file and command rights included, and none of
the rights that create a user, set an ACL or make a pool; the owner answered
on 2026-12-30 that no dedicated user or token is to be had. So the account
cannot be scoped, and rule 7 now says what holds "never a way into a guest":
the rule and the fence of rules 4 and 5, not the provider.

The same day the owner chose two holders rather than a move: devex-tooling
keeps its copy and `platform-ops-gzapp` gets one, each under rule 3 custody,
and the token is not rotated. The hand-over ran under the status quo the
owner named ("copy now"), from devex-tooling's store, already decrypted in
its sessions, over a one-time encrypted transfer to the holder's key, and
ended on 2026-12-31 with platform-ops-gzapp's copy under rule 3 on fabric-h2
and nothing of the transfer left on develop-qzapp (GZCoord REPLY
01a2ca4b-0158 and 01a2ca4b-0ae2). devex-tooling's own copy stays in its
store: develop-qzapp fails rule 5 on both counts (its read of 2026-12-30,
REPLY 01a2c863), the owner answered "not now" to changing that host, and its
custody follows when the host passes. §8 says it.

The residual named in rule 7 is the 2026-12-17 check's: a memory-keeping
snapshot or a suspend to disk writes a guest's memory to the node's storage,
the agents' host included, and the account holds both rights on every guest.
It is read from the privileges' documented meaning, not run. Closing it
would take the provider dropping those rights on that guest, the narrowing
the owner's answer says is not to be had.

Rule 7 keeps its clause binding every credential of the account an agent
holds, and adds that no agent holds one but the token, so a third holder is
a change to this record. It names devex-tooling's copy, outside the fence
until develop-qzapp passes rule 5, as the owner's exception where it states
the custody, rather than in §8 alone. The read-back before the role's first
launch is gone from the rule: the launch has happened, and §8 says the
read-back came after it. §6 states the agents' host's swap and core-dump
condition as standing, not pending. The blind review of
BlueTeam-OU/agent-fabric#969 (F2, F3, F5, and its note on the spent
read-back clause) found these.

Its re-review (F2, F6) found the same exception missing where the DIGEST
bullet, §2, §4 and §6 state the custody, the fence and rule 5 without it;
each now names it. §6 no longer says the owner approved the agents' host's
change, which no record here cites.

Its next re-review (F7) found §2 and §4 missing from this amendment's
section list, and rules 4 and 5, with their DIGEST bullets, still stating
the fence and rule 5's precondition for devex-tooling's token with no
exception; they now name it.

### Amendment 2026-12-31 — a secret that is no ssh key rests in its own file and is held opened in the kernel keyring

The header, §2, §3, §4, §5 rules 3, 4, 5 and 7, §6, §8. gzapp's ADR-080 (Accepted
2026-12-31) forbids a data-encrypting secret derived from a signature,
which is what both platform volumes' operating slot was, and gzapp's
ADR-044 §2.8 (A 2026-12-31) left how a random key is held in memory
after the owner's passphrase to the operating role to propose.
platform-ops-gzapp proposed it to the coordinator in REQUEST
01a2cb7e: each volume key and the hypervisor token rest as a gpg
symmetric file under one of three owner passphrases (staging,
production, hypervisor, the owner's choice), and a kernel keyring
`user` entry in the holder's user keyring holds what the owner typed,
its timeout the word's lifetime, reaching gpg only on a pipe with
symmetric caching off.

Rule 3 said a key "is used from a key agent that holds it in memory",
and rule 4's fence was drawn around an agent that signs and never hands
its key out. A keyring entry hands its payload to every process of the
login, the coordinator through hostexec and the host's sudo holders
included, and removing it takes back no read. That is a change to the
record, not a read-back to add, so the coordinator answered it here.

Asked (QUESTION 01a2cc24), the holder agreed in REPLY 01a2cc25 that
nothing needs the passphrase held after the first open except writing a
new file under the fence (a re-wrap, a re-encryption's new key, a dump
the owner seals). So rule 3 holds the opened secret, never the
passphrase, and the passphrase only while a new file is written: a read
of an entry is then one secret, not every file of the fence and every
copy of them in the agents' host's backups. The holder asked for the
distinctness of each fence's passphrase from every other passphrase and
key slot the owner holds as a rule: an escrow slot equal to a fence's
passphrase would let a read open the volume from a disk image without
the file at all. The owner affirms it at each load, since only the
owner can. The typing path is rule 3's: the owner at a terminal of the
holder's login, never a session whose output reaches a transcript; on
standard input or a pipe, never argv or the environment. Removal is a
revocation, which ends reads through every link, as gzapp's
`infra/platform/host/custody.sh` on main already does.

Rule 4 puts the production volume key behind the fence beside the
production host's ssh key, lets staging's opened volume key stay held
as staging's ssh key may, and says what a keyring entry gives that an
agent did not. Rule 5 adds hibernation, because the kernel's key memory
reaches a disk that way (fabric-h2 on 2026-12-31: `/sys/power/state`
offers `disk`; `sleep.conf` refuses hibernation, hybrid sleep and
suspend-then-hibernate; no `resume=` on the kernel command line), and a
read-back of the keyring by serial, description and expiry, never a
payload, before and after each load. §3 records the two alternatives
weighed: the passphrase held, and no holder at all. The P-384 login
keys gzapp's ADR-080 §2.3 asks for are ssh keys and stay in the key
agent; the holder makes them under rule 3 as it made the ed25519 ones.

The owner accepted this amendment as written on 2026-12-31, in the
coordinator's session ("Accept as written"), before the agreeing REPLY
to 01a2cb7e and before staging's first load.

Its re-review (round 7 of #969) found three gaps. F10: rule 3 capped
every keyring entry's timeout at a word's lifetime, but staging has no
word and rule 4 lets its volume key stay loaded. The rule now says that a
fence no word gates sets no timeout: its entry is held as its ssh key
is, until it is revoked or the agents' host restarts, as the accepted
rule 4 lets a staging host's volume key "stay loaded". F11: §8 said the token is
held "under rule 3" while naming rule 3's new custody as not built; §8
now says how it is held until then, and rule 7 says "as rule 3 keeps it",
not "a key". F12: §4, §6 and the DIGEST bullets for rules 4 and 5 did not
name the production volume key or hibernation, and §6 now says that a read
outlasts removal and that the never-rotated token stays good once read.
Rule 3's typing path also names a recorded terminal beside an agent
session, as this note's account of the holder's answer does, and the
header names the owner's decision.

Its next re-review (round 8) found the row and this note's lead line
missing the header, §4 and rule 7, which round 7's answer edited (F13),
and §8 deferring fabric-h2's hibernation read to the first keyring load
while rule 5 asks it before any unlock (F14); both are answered, §8 no
longer describes the token's interim shape beyond rule 3's earlier
custody, and develop-qzapp's status names rule 5's three conditions.

### Amendment 2027-01-02 — the gzapp VMs' operating account is `gzops`

§2, §6 and §8; no rule changes. The record named `op` as the operating
account of `gzapp-staging-h3` and `gzapp-production-h4`, and §8 said
neither VM had an operating system. The holder, platform-ops-gzapp,
corrected both in its REPLY 01a27ad3-bf87-7ed3-ba81-e17fd69831fe of
2026-12-15, from reads on staging that day: `getent passwd` shows
`gzops` (uid 1001) as the operating account, holding one key line
`from=` the agents' host with `restrict`, and NOPASSWD sudo by the
owner's grant; `op` (uid 1000) is the owner's administrative login,
made at install, with no ssh key on staging. Staging runs AlmaLinux
10.2. On production the account and the release are the owner's
statement, and the holder's read waits on that host's key. The
coordinator did not read either host: the reads are the holder's. §6
now says that an unlocked production key is a shell on `gzops` with
whatever its sudo grants. The same REPLY's
finding on fabric-h2's guest agent went to operator-fabric-h2 and is
not this record's.
