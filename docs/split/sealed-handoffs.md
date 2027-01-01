# Sealed handoffs — the build contract (ADR-076)

What the tooling that carries a secret from one login's store to another's must do, refuse
and prove. The decision is agent-fabric ADR-076 (Accepted 2027-01-01); its binding rules
are the authority and this file the acceptance a contributor builds to. Where this file
settles what the record leaves open (the relay's states, below), the settlement lands as an
ADR-076 amendment with the build, accepted by the owner before the pull request that
implements it merges. This file is engine: it names no company and no provider account.

## Terms

- **Sender**, **recipient**, **parent**: as ADR-076 §2. The parent is the agent
  `lineage.json` (operator `origin/main`) records as both logins' parent; today the root.
- **Handoff**: one `grants/<id>.json` record of form `mint` in the sender's store, with the
  ciphertext `outbox/<id>/client/<client>/<NAME>.gpg` beside it until the relay or the
  sweep removes it. `<id>` is a UUIDv7.
- **Widening**: a record of form `widen` (ADR-076 rule 6); no ciphertext, never relayed.
- **Grant record** (`grants/<id>.json`, clear, JSON): `schema` 1, `form` (`mint` or
  `widen`), `recipient` `{login, agent_id}`, `entry`, `provider`, `token_id` (the
  provider's id), `scope`, `expires` (RFC 3339 UTC), `reason`, `request` (the message id it
  answers), optional `revoke_failed` (true), optional `closed` (RFC 3339 UTC). Unknown keys
  refused by the reader, so a field is never silently ignored.
- **Relay record** (`relays/<sender-id>/<id>.json` in the parent's own store): `schema` 1,
  `sender`, `recipient` (login and agent id each), `entry`, `commit` (the recipient-store
  commit that wrote the entry), `sha256` of the bytes it wrote.
- **The relay commit** `C`: the commit in the recipient's store that writes `entry`, signed
  by the parent, whose message carries the trailers `Handoff: <id>` and
  `Handoff-Sender: <sender-agent-id>`. The cycle finds `C` by these trailers, never by
  message prose.
- **Grant policy**: the operator file `policies/handoff-grants.json` in blueteam-fabric,
  read at its `origin/main` (written by fabric-coordinator, job j1755). Shape:
  `{"schema": 1, "description", "grants": [{"granter_role", "provider", "project", "minting_key",
  "recipients": [{"role", "entries": ["client/<client>/<NAME>.gpg", …]}]}]}`.
  `description` is optional, a string, and read by no rule; any other top-level key the
  reader does not know refuses the whole file, as for the grant record.
  `minting_key` and every entry are of the client form, and `<client>` is the client
  `projects/registry.json` and `clients.json` give `project`; the reader refuses the whole
  file otherwise. **Absent file: no granter.** The relay refreshes no sender mirror, relays
  nothing, refuses every handoff it finds with `no grant policy`, and the grant command
  refuses before any mint.

## Slices and their gates

Three pull requests, in this order, each opened, reviewed and merged by the holder. A gate
between them is a distribution (`fabric-ctl all upgrade fabric`, the owner's go, after the
engine pin moves), read back on every account, parent first; the holder does not open the
next slice's seal or relay code for merge before the coordinator reports the read-back.

1. **The store's path set and the client namespace** (ADR-038 rule 10, the agent-store side;
   [company-stores.md](company-stores.md) §Terms "Client names", §Sync, and the Lanes line
   on name handling, as written there):
   - `_STORE_PATH_RE` (`secretstore/trust.py`) admits `client/<client>/<NAME>.gpg` (`<client>`
     a key of `clients.json`, `<NAME>` matching `NAME_RE`), `outbox/<uuid>/client/<client>/<NAME>.gpg`
     and `grants/<uuid>.json` in any agent's store, and `relays/<uuid>/<uuid>.json` only in
     the store of an agent `lineage.json` records as a parent (ADR-076 rule 2: a child
     granter's store holds `outbox/` and `grants/`). Nothing else changes in it. This regular expression
     and its parent condition are the security boundary of ADR-076 (§8): the review reads it
     as one, and the path-set cases below are its acceptance.
   - A second reader of `client/<client>/<NAME>.gpg`, separate from `names()`/`NAME_RE`
     (which stay `env/` only); `reserved.py` learns the `client/`, `outbox/`, `grants/` and
     `relays/` prefixes; `sync` writes each client's entries to
     `~/.config/agent-fabric/clients/<client>.env` (0600), never to `secrets.env`, and never
     reads `outbox/`, `grants/` or `relays/`; `fabric-secrets status` lists client entries
     by client; `fabric-secret-run` gives a client's file only in a working copy that
     resolves to that client (ADR-045 rule 5).
   - The parent's `store put` writes a client entry (`--client <client> NAME`), so that a
     minting key can be put in the client form (ADR-076 rule 8).
   - **Gate A**: merged and distributed, the verifier reads back on every account before
     any store holds a path it admits.
2. **Seal, relay, sweep, the cycle and the report** (ADR-076 rules 1–7, 9):
   - `fabric-grant` (one committed command; the operator's auto-mode entry names it, j1755)
     with verbs `mint`, `widen` and `sweep`; the provider seam below; the grant-policy
     reader; the early refusals of rule 8.
   - `fabric-secrets store relay` under `tools/fabric/secretstore/` (never
     `tools/fabric/relay.py`, the claude-bridge relay, which is supply tier), run by a new
     cycle of the parent's control agent (`tools/fabric/control/agentd.py`'s timers),
     reporting through `fabric-secrets status` on the parent and the `keys` op
     (`fabric-ctl keys`).
   - **Gate B**: merged and distributed, parent first.
3. **The company commands** (ADR-038 rule 10, [company-stores.md](company-stores.md) as
   written, job j386), plus ADR-076 rule 8's one exception: `company put` admits a
   holder-only name for the one granter role the grant policy names on that entry, in
   the client form, into that granter's store only. The first real grant (Done when)
   needs this slice: the minting key reaches the granter from the company store.

## The provider seam

A provider is a module under `tools/fabric/secretstore/providers/`, keyed by the grant
policy's `provider`, exposing `mint(scope, expires) -> (token_id, value)`,
`revoke(token_id)`, `widen(token_id, permissions)`, `narrow(token_id, permissions)` and
`carries_expiry: bool`. Each call reads the minting key from the granter's own store in
the same process; each returns or raises, and a raise is "not confirmed" to rules 1 and 7.
The value is a `bytes` object that never reaches `str`, a log, an argument or a file
before the seal. The suite's fake provider implements the same interface. The first real
adapter is the edge provider architect-cto's request 01a2a853 describes; architect-cto
answers questions about its API.

## The relay's states (settles review 6582485172's two carried risks)

The cycle enumerates handoffs from the `grants/` records of form `mint` in every granter
mirror it has just refreshed that have no relay record in the parent's store, and from
every `outbox/` path in those mirrors (an `outbox/` path with no record is refused:
`no grant record`). It never enumerates from `outbox/` alone, so a handoff whose
ciphertext is gone is still seen. For each, with `C` looked up in the recipient's freshly
fetched mirror by its trailers, `L` the relay record and `O` the outbox ciphertext:

| | C on the recipient's remote | L | O | the cycle does |
|---|---|---|---|---|
| 1 | no | no | yes | every rule-3 check, expiry, `closed` and `revoke_failed` among them; relays or refuses |
| 2 | no | no | no | nothing; rule 7's report holds the record while it is open |
| 3 | yes | no | yes | checks `C` is parent-signed and its blob is `O` byte for byte; writes `L`, removes `O` |
| 4 | yes | no | no | checks `C` is parent-signed; writes `L` with `C`'s blob's sha256; finished |
| 5 | yes | yes | yes | checks `L` names `C` and its sha256 is `O`'s; removes `O` |
| 6 | yes | yes | no | nothing; finished, whoever removed `O` (the relay or the sweep) |
| 7 | no | yes | any | refused and reported: a relay record with no relay commit |
| 8 | yes, bytes ≠ `O`, or `L` names another commit | any | any | refused and reported: the handoff id reused (rule 3) |

Two settlements follow from it:

- **Expiry, `closed` and `revoke_failed` gate only row 1**, the one step that writes a byte
  into the recipient's store. Once `C` is on the recipient's remote, finishing (rows 3–5)
  writes nothing there and is never refused for them: the token's life is the sweep's
  (rule 7), and a refused finish would leave an entry whose last commit is the parent's
  with no relay record, which rule 3's replace check would then refuse to every later grant
  of that name.
- **A handoff whose relay record exists and whose ciphertext the sweep removed is finished**
  (row 6), and one whose ciphertext the sweep removed before the relay record was written
  is finished by writing it from `C` (row 4).

Removing `O` from the sender's mirror when the sender's remote no longer has it is success,
not a conflict. The sweep in the sender is never told of a relay in flight and needs not be.

## Refusal tests (the acceptance)

Every case of ADR-076 §5 rule 9, one suite case each, plus: one case per row of the state
table above (rows 3, 4 and 5 each also past expiry and with the record `closed`, finished
and not refused); row 1 past expiry, refused; a grant policy absent, and one naming an
entry whose client is not its project's, each refusing as Terms says; a grant record with
an unknown key, refused; slice 1's path-set cases: each new path admitted, `relays/`
refused in a store whose agent is no parent, `outbox/<uuid>/env/<NAME>.gpg` and
`client/<not-a-client>/<NAME>.gpg` refusing the whole mirror, every previously refused
path still refused; sync writing a client entry to its client's file at 0600 and never to
`secrets.env`; `fabric-secret-run` refusing a client's file outside its client's working
copy.

## Lanes

- **python-dev** (its entry merges): the three slices, their tests and their bins, under
  `tools/` and `tests/` and `bin/`. `secretstore/lineage.py` is fenced: read it, never edit
  it; a change it needs is raised to fabric-coordinator.
- **fabric-coordinator** supplies, as commits onto the holder's branch before each slice
  opens: slice 1, the ADR-038 rule 3 and rule 10 amendments ADR-076 rules 2 and 8 name and
  the `company-stores.md` edits; slice 2, the ADR-076 amendment that writes the state table
  into rule 3 (the owner's word before merge), with the DIGEST and index; the operator's
  grant policy and auto-mode entry (j1755, in blueteam-fabric); the distributions at
  gates A and B.
- **architect-cto**: gzapp's sentence on which roles may receive an edge grant; answers on
  the edge provider's API.

## Out of scope

Which role may grant what (the operator's policy); any name moving into a company store
(the owner's review of [company-store-names.md](company-store-names.md)); a lineage deeper
than one parent (ADR-076 §7); any change to GZCoord (the handoff's `INFO` is a message of
today's grammar).

## Done when

Slices 1–3 merged and distributed; the refusal tests pass in `tests/run.sh`; the first real
grant, edge-hosting's read-only token from architect-cto, minted, relayed and synced, with
the relay's cycle and the sweep read back, is written to the operator's `docs/live-checks/`;
ADR-076 §8 and ADR-038 §8 say built.
