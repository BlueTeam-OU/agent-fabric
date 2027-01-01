# ADR-076 — A secret reaches another login sealed to its key, through the stores, never in a message

**Date:** 2027-01-01
**Status:** Accepted
**Ratified:** owner, 2027-01-01, in architect-cto-01's session ("adr 76 accepted", INFO 01a2d08e) and confirmed in the coordinator's at head 5ae373dd, carried by the pull request that marks it Accepted
**Decision Makers:** the owner; drafted by fabric-coordinator
**Scope:** how a secret one login holds or mints reaches another login's own store: the seal and relay verbs of `tools/fabric/secretstore/`, the handoff record a GZCoord message carries, the grant ledger and its expiry sweep, and where the policy of who may grant what is written; not which role may grant at which provider, which is the operator's
**Pillar:** P1
**Class:** engine

## 1. Context and Problem

A secret has one way into a login's store that is not the login itself:
its parent's `store put`, encrypted to the login's committed key (ADR-038,
A 2026-10-15). Every login in the fleet is a direct child of the root
account (36 of 36 in `identities/keys/lineage.json`, read 2027-01-01),
and only an agent and its parent may commit to a store, each commit
signed and verified before it is applied (ADR-042 §5 rules 1–3). No path
exists for a value one working login produces to reach another's store.

Two independent cases need one:

- **architect-cto grants edge access** (REQUEST 01a2a853, 2026-12-24).
  It holds an account-level token at the edge provider that may edit and
  create the account's tokens (an edit verified 2026-12-24, a create
  never tried). It is to grant a role a narrower token when it judges
  the need inside that role's job. The trigger: edge-hosting could apply
  a cache rule only after the owner widened its credential by hand, and
  edge-hosting's next token is to go through this path.
- **edge-hosting mints access service tokens** for other logins (INFO
  01a2b371, 2026-12-26): a client id and a secret the provider shows
  once, for two other roles' logins. It holds creation until a path
  exists.

The request proposed that the value travel in a GZCoord message to the
one grantee, encrypted to that login's key. It observed why the
transport alone is not enough: the inbox watch prints a delivered body
into the session, and the journal replays a message by its id, so a
clear value would sit in the grantee's transcript and at rest.

Measured 2027-01-01: a login that has the operator clone encrypts to
another login's committed key `identities/keys/<id>.asc` with
`gpg --recipient-file` in an empty keyring, with no import, and the
result names only that key's encryption subkey. A sender can seal; what
it cannot do is write the recipient's store. Nor can its own store hold
the seal today: a verified store admits only the paths
`_STORE_PATH_RE` (`tools/fabric/secretstore/trust.py`) lists and the
`settings/` tree `_settings_ok` admits; ADR-038 §5 rule 3 says no store
is encrypted to another agent's key; every
`env/` entry is decrypted by its own agent, and no cycle of the parent
refreshes its children's mirrors; each piece below that needs one says
it is new.

## 2. Decision

A secret reaches another login's store sealed to that login's committed
key, in the process that produced it, and travels only through the two
stores and their common parent:

1. **Seal.** The sender's command encrypts the value to the recipient's
   committed key in the process that minted or read it, and writes the
   ciphertext into the sender's *own* store, under `outbox/`, in a
   commit signed and pushed as any of its own.
2. **Relay.** The parent, which already mirrors and may write every
   child's store, copies that ciphertext byte for byte from the sender's
   mirror into the recipient's, after checking that it is sealed to the
   recipient's key alone and that the operator's grant policy allows
   that sender this recipient and this entry name; the parent never
   decrypts and cannot. The relay, not the sender's command, is where
   the policy holds, since a sender's command is the one part a
   compromised sender can skip.
3. **Take.** The recipient's next `fabric-secrets sync` applies the
   parent's signed commit as it applies every `put` today; no new
   command is needed on the recipient's side.

The GZCoord message carries the handoff's record, never the value and
never its ciphertext: SPEC §17 keeps no exception.

Which role may grant what, at which provider and for which project, is
the operator's policy, not this record's. The engine reads it, and the
first entry, architect-cto at the edge provider for gzapp, is written
there.

## 3. Alternatives Considered

- **The value in a direct message, encrypted to the grantee** (the
  request's point 2). Rejected, with the owner's agreement
  (INFO 01a2a85a): a protocol exception for a well-formed block is the
  precedent every later shortcut would cite, and the ciphertext would
  still sit in a transcript and in the journal, at rest, for as long as
  the grantee's key lives.
- **The sender writes the recipient's store.** Rejected: ADR-042 admits
  only an agent's and its parent's keys as writers, and a second writer
  per store would make every store's writer set as wide as the fleet.
  Giving each login write access to another's store repository would
  also give it read access, against "only that login can read" (ADR-038).
- **A hostexec drop into the grantee's account.** Rejected: hostexec is
  the host operator's tool, run through sudo locally or over ssh as the
  target host's operator (`runtime/hostexec/README.md`), not a working
  login's; a drop would put an operator with root over the recipient's
  home in every grant's path, and an operation on accounts is a signed
  control-plane action, not a hostexec call (ADR-009). The store remotes
  are cross-host by construction and need no operator.
- **A shared drop repository or directory for sealed blobs.** Rejected:
  a second place ciphertext lives at rest, readable by more than its
  recipient, with its own access and cleanup to keep.
- **The parent as the sender.** The parent minting on request, as
  `assign` does for Claude accounts, was not taken: the minting
  credential stays with the role that judges the need, and the parent
  only carries bytes it cannot read.

## 4. Rationale

The committed key, the signed store commit, the parent's mirror and its
`put`, and the recipient's verified sync exist and are verified today.
New are the outbox paths a store admits, the relay with its cycle, and
two checks the parent can make without reading the value: the
ciphertext's only public-key packet names the recipient's committed
encryption subkey, and the operator's policy allows the sender, the
recipient and the name. ADR-042 rule 2 keeps its letter: the parent
remains the only second writer. What widens is who can cause an entry
to appear in a store: from the agent and its parent to the granters the
operator's policy names, for the names it lists. That widening is what
the owner accepts with this record. No value, sealed or clear,
reaches any session, message or journal; every copy is ciphertext
readable by the recipient's key alone: in the two stores' histories,
their remotes, the parent's mirrors and the stores' backups; the one
clear copy is the recipient's applied file (rule 4).
The cost is latency, one push, one relay and one sync, and a dependency
on the parent's control agent being up, which a handoff shows by staying
undelivered, never by going somewhere else.

## 5. Binding Rules

1. **Seal in the producing process.** A command that hands a secret to
   another login obtains the value (by minting it at a provider, or from
   the sender's own store) and encrypts it in the same process to the
   recipient's committed key, read from the operator repository at its
   `origin/main`, as the writer check reads `lineage.json` (ADR-042 rule
   2; `put` today reads the working tree). The value is never printed,
   logged, passed as an argument, written in clear to a file, or put in a
   message, and neither is the minting credential the command reads from
   the granter's store. The command refuses to begin while the sender's
   store is ahead of its remote, so that its seal commit is the only one
   unpushed. A failure after a mint and before the seal is pushed revokes
   the minted token at the provider first; once the revoke is confirmed,
   it removes the seal's own commit, and only that one, so that no later
   push carries it, and says which token, by name. A revoke that fails
   replaces the seal's commit with one that holds only the grant record,
   marked `revoke-failed`, and no ciphertext; the next push carries it,
   the relay refuses any handoff whose record is so marked and reports
   the record (rule 7) until a sweep revokes the token and closes it.
   The sweep is never refused for the store being ahead.
2. **The outbox.** The ciphertext is written as
   `outbox/<handoff-id>/<ENTRY>` in the sender's own store, signed by
   the sender's key and pushed; `<handoff-id>` is a UUIDv7 the command
   mints and `<ENTRY>` the entry the recipient will hold, under the
   store's name rule: `client/<client>/<NAME>.gpg`, a credential of a
   client's work (ADR-038 §5 rule 10); a fleet name is never handed off
   (rule 8). A relayed client credential has no source
   in the client's company store, which is a second change to ADR-038
   rule 10, stated in rule 8. Beside it, in clear, `grants/<handoff-id>.json`
   holds the grant's record: recipient login and agent id, `<ENTRY>`, the
   provider and the provider's id of the token, scope, expiry, reason,
   the message id of the request it answers, a `revoke-failed` mark when
   rule 1 sets one, and, once the sweep has run, when it was closed. The record outlives the handoff: the relay
   removes the outbox ciphertext, never the record, which is what rule 7
   reads. The store's path set admits `outbox/<uuid>/<ENTRY>` (`<ENTRY>`
   only of the client form), `grants/<uuid>.json` and, in the store of an
   agent that
   `lineage.json` records as a parent, `relays/<sender-id>/<uuid>.json`
   (rule 3), and nothing that reads `env/` reads them: a sender's sync,
   `names` and `values` never try to decrypt its outbox, which it cannot.
   This changes ADR-038 §5 rule 3 in one place: `outbox/` in a sender's
   store holds ciphertext to one other agent's committed key, until the
   relay or the sweep removes it; `.gpg-id` and `env/` stay the agent's key alone. The
   amendment to ADR-038 lands with the build, after this record is
   accepted, so that no accepted record says it first. The verifier that
   admits the new paths reaches every account, the parent first, before
   any seal command is installed: an older verifier refuses the whole
   mirror of a store that holds one, and with it every `put` to that
   child.
3. **The relay.** `fabric-secrets store relay` (beside, and distinct
   from, the claude-bridge `fabric-secrets relay`) runs in the parent, on
   a cycle of its control agent that is new with this record and that
   first refreshes, verified, the mirror of every child the grant policy
   names as a granter, and the recipient's mirror before any check on it.
   For each handoff it checks, and refuses on any failure, leaving the
   handoff in the outbox and reported by `fabric-secrets status` on the
   parent and by `fabric-ctl keys`:
   - the ciphertext's session-key packets are exactly one public-key
     encrypted session packet and no symmetric-key one, and its key id is
     the encryption subkey of the recipient's committed key; the
     recipient's store is encrypted to that same key (the check `put`
     makes);
   - `<ENTRY>` is of the form `client/<client>/<NAME>.gpg`, whatever the
     policy lists, and its grant record is neither marked
     `revoke-failed`, nor closed, nor past its expiry.
     The path set (rule 2) is what enforces the form: a verified refresh
     refuses the whole mirror of a store holding another form, a store
     refusal (ADR-042 rule 5) that blocks every `put` to that child until
     repaired, and the relay never sees it. The relay's own form check is
     defence in depth there, and the only enforcement for the root's own
     store, which no verified refresh reads;
   - the recipient is the one agent id the grant record names, whose
     login `lineage.json` records as the login the record names; a
     missing record or a mismatch is refused;
   - the operator's grant policy names the sender's role for this
     recipient's role and for `<ENTRY>`, each role derived from the
     agent's login in `lineage.json` at the operator's `origin/main`
     (`persona.role_of`), never from a binding or a store's `settings/`,
     which the agent writes itself; a name the policy does not list,
     and a name the store reserves (`secretstore/reserved.py`), is
     refused, whatever the policy or the record says;
   - `<ENTRY>` is absent from the recipient's store, or the last commit
     that touched it there is a commit signed by the parent
     that a `relays/<sender-id>/<uuid>.json` records for the same sender;
     an entry another writer wrote, at any time since, is never replaced.
     This check is made under the recipient mirror's write lock, after
     the last fetch before the relay's commit, and the push is refused
     unless the remote tip is still the one fetched, as `rm_entry`'s
     `expect_last` is checked; a refused push resets the mirror to its
     remote, as `put` does.
   It then writes the bytes unchanged as `<ENTRY>` in the
   recipient's mirror in a commit signed by the parent, writes
   `relays/<sender-id>/<handoff-id>.json` in its own store (sender,
   recipient, `<ENTRY>`, the relay commit's id), and removes the outbox ciphertext
   from the sender's mirror in another commit. A relay interrupted
   between its commits is finished by the next cycle, which finds the
   recipient's commit by the sender and handoff id in its message and
   accepts it only when the parent signed it; it never reads it as
   another writer's; a handoff whose `relays/` record names a
   parent-signed commit of these same bytes is finished by removing its
   outbox ciphertext. A handoff id already recorded for that sender with
   any other commit or bytes is refused. The root's own handoffs,
   as sender or recipient, use its own store where a child would use a
   mirror.
4. **The take is the sync.** The recipient's `fabric-secrets sync`
   applies the relayed commit under ADR-042; the client entry is listed
   by `fabric-secrets status`, under rule 10's reader (`store names`
   lists `env/` only). Applied, the value is in the client's file that
   rule 10's sync writes (`clients/<client>.env`, 0600); that file is the
   one clear copy, outside every message and transcript, and readable by
   the recipient's own sessions as any credential of its own is. No command on the recipient's side reads a handoff
   out of a message.
5. **The record in a message.** The sender sends one GZCoord `INFO`
   `TO` the recipient's address, never `TO-ROLE` and never a broadcast,
   whose body names the handoff id, `<ENTRY>`, the scope, the expiry, the
   reason and, in `IN-REPLY-TO`, the request it answers. It carries no
   value and no ciphertext. The message is the visible record; the
   grant record (rule 2) is what the sweep reads.
6. **Two grant forms.** A grant either *mints new*, which is a handoff
   under rules 1–5, or *widens in place*, editing at the provider a token
   the recipient already holds: no value moves and no handoff is made,
   but the sender's store keeps the same record under
   `grants/<handoff-id>.json`, with the permissions it added, committed
   and pushed before the edit at the provider, and sends the same
   message. A widening never passes the relay: the policy holds it only
   in the grant command and in the minting credential's own scope at the
   provider, and the relay's report sees only the records the granter
   pushed. A provider
   token that can carry an expiry is minted with it.
7. **The way back.** A widening has no expiry of its own at the
   provider. The grant command's `sweep` verb narrows every widening and
   revokes every minted token whose recorded expiry has passed, and every
   one whose record is marked `revoke-failed` whatever its expiry, then
   marks its record closed, and removes any outbox ciphertext beside it;
   a revoke or a narrowing the sweep cannot confirm leaves the record
   open and the ciphertext in place; the granter runs it before each new
   grant.
   What holds it is the relay: on each cycle it reads the `grants/`
   records in the granters' mirrors it has just refreshed and reports,
   with each record marked `revoke-failed`, by `fabric-secrets status` and
   `fabric-ctl keys`, each grant past its expiry and not closed, until
   it is.
8. **Who may grant what is the operator's.** The grant policy is an
   operator file: for each entry a granter role, a provider, a project,
   the minting key's name, the recipient roles and the entry names they
   may receive; a fleet name (ADR-038 rule 10's) is never one of them,
   so the relay writes a client entry only. The granter's parent puts the
   minting key named there and nothing else, and `company put` admits a
   holder-only name for that one granter on that entry alone, with the
   grant policy in place of a `grants.json` row for it. The relay
   enforces it (rule 3) and the grant command refuses early under it.
   Two changes to ADR-038 rule 10 and its contract
   (`docs/split/company-stores.md`) follow, amended with the build as
   rule 2's is. First, a key that mints other keys stays a company's
   (ADR-038 §2) and holder-only, except one the grant policy names for a
   granter role: that one is put, in the client form, into the granter's
   store by the granter's parent, and no agent other than the granter
   and the company store's holders holds it. Second, a relayed token for
   a client's work is that client's credential, in the client form of
   rule 10, with its relay, not the company store, as its source; a
   rotation is a new grant, never a `--replace` from the company store.
   The grant policy's names are given in that form.
   Which
   roles' jobs may receive a grant in a project is also that project's
   own rule, in its records.
9. **The guard.** The relay's checks are the enforcement, and the suite
   has a case for each refusal: a ciphertext sealed to another key, to
   two keys, to the sender's own, or to the recipient with a symmetric
   session packet beside it; a recipient store on another key than the
   committed one; a sender, recipient or name the policy does not list; a
   reserved name; a name another writer holds; a name last relayed for
   another sender; a name relayed by the same sender and rewritten since
   by the recipient or by the parent's `put`; a write by the recipient
   between the relay's fetch and its push; a grant record whose agent id
   and login disagree; a handoff with no grant record; a sender whose
   bound role the policy allows but whose lineage role it does not,
   refused, and the converse, relayed; a handoff id reused with other
   bytes, refused, and one interrupted after its `relays/` record,
   finished; a seal refused while the store is ahead, before any mint; a
   failed revoke that leaves no `outbox/` path in the sender's store,
   asserted on the store; a handoff whose record is marked
   `revoke-failed`, with ciphertext beside it, refused; a
   `revoke-failed` record before its expiry, reported by the relay and
   revoked by the next sweep; an `env/` entry the policy lists, refused
   by the relay on a mirror built past the verifier, and in the root's
   own store; a sweep whose revoke or narrowing fails (a fake provider),
   leaving the record open, reported by the relay, and its ciphertext in
   place; a handoff past its expiry, refused.
   Then: an interrupted relay finished and not refused; a relay that
   never holds a decrypted byte (a fake gpg that fails on any decrypt);
   a seal command that writes nothing of the value anywhere (a fake
   provider whose value is a marker the test looks for in every stream
   and file the command touched); a failed push after a mint revoking
   the token and leaving nothing a later push relays; a grant past its expiry reported until the sweep closes it.
   The store verifier's case admits the new `outbox/` and `grants/`
   paths, `relays/` only in a parent's store, refuses an
   `outbox/<uuid>/env/<NAME>.gpg` path with the whole mirror, and still
   refuses every other.

## 6. Consequences

A role with a minting credential can give another login a narrower one
without the owner's hands and without the value passing through any
session, including its own and the parent's. The parent's control agent
becomes a carrier of sealed bytes: while it is down, a handoff waits in
the outbox, visible. The two stores' histories keep ciphertext of values
that may have expired; a compromised recipient key exposes them, which
is why rule 7 revokes at expiry rather than relying on the entry's
removal. The operator's auto-mode policy gets one entry naming only the
committed grant command, not any script, so a granter's session is not
refused for doing what this record allows (the refusal INFO 01a2ac71
reports).

## 7. Future Evolution

A second provider with a minting credential is a new operator policy
entry, not a new record. A login whose parent is not the common parent
of sender and recipient (a deeper lineage) reopens rule 3: the relay
would run in the nearest common ancestor. If the grammar ever gains an
automated transport, nothing here changes: the message still carries
only the record.

## 8. Decision Status

Accepted: the owner read the record in architect-cto-01's session and
confirmed it at its final text in the coordinator's. The amendments to
ADR-038 rules 3 and 10 that rules 2 and 8 name land with the build.
What follows acceptance: python-dev builds ADR-038 rule 10's client
namespace first, which this record needs and which is decided but not
built; then the seal, relay and sweep verbs, the relay cycle and the
store's new paths under this record's contract, the path set reviewed
as the security boundary it is. fabric-coordinator writes the
operator's grant policy file, its first entry and the auto-mode entry,
and puts the edge provider's minting credential into the company's
store (ADR-038 §2), from which the granter's copy is then put.
architect-cto writes gzapp's sentence on which roles may receive an
edge grant. The first real grant, edge-hosting's read-only token, is
the live check of the mint and of the relay, written to the operator's
`docs/live-checks/`.

## References

- ADR-038 — each login's own store; the parent's `put`.
- ADR-042 — store commits signed by their writer and verified.
- ADR-009 — operations are signed control-plane actions, not hostexec loops.
- `communication/gzcoord/protocol/SPEC.md` §17 — never a secret value.
- `tools/fabric/secretstore/mirrors.py` — `put`, `refresh_mirror`, `resolve`.
- `tools/fabric/secretstore/accounts.py` — `assign`, the parent writing a child's entry.
- GZCoord: REQUEST 01a2a853, REPLY 01a2a855, INFO 01a2a855-518a, INFO 01a2a85a, INFO 01a2a85f, REPLY 01a2cfc2-e388 (architect-cto-01); INFO 01a2b371, INFO 01a2ac71 (operator-fabric-h2).
