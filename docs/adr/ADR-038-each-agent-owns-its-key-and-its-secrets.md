# ADR-038 — Each agent owns its key and its secrets

**Date:** 2026-09-29
**Status:** Accepted
**Ratified:** owner, 2026-09-29, by the merge of agent-fabric #63 (e00f750)
**Decision Makers:** the owner (the move off Doppler, a repository per agent, a key per agent, paper recovery, the parent's role, no assumed co-location); drafted by fabric-coordinator
**Scope:** every agent's credentials and the key that guards them: `tools/fabric/secret_store.py` behind `bin/fabric-secrets`; each agent's repository `<organisation>/fabric-agent-<id>` in the operator's configured GitHub organisation (ADR-039); `identities/keys/`; `~/.config/agent-fabric/secrets.env`, `env.sh` and their consumers; what a session's shell holds; filling a child's store (`fabric-secrets provision`); the migration from Doppler (ADR-012), complete; the Claude-account templates (ADR-031); each company's store, the `secrets_store` of a client in `projects/clients.json` (ADR-045), and what reaches an agent from it; provisioning (`runtime/provisioning/new-agent.sh`)
**Pillar:** P1
**Class:** engine

## 1. Context and Problem

An agent's secrets live in a third-party service: one Doppler config
per login, read with a service token that the account holds in plain.
The record of who holds what is the service's. Its backup is the
service's too. Moving the fleet to a host without the vendor's CLI means
moving the vendor.

The owner keeps personal secrets in a portable form instead: a git
repository of GPG-encrypted entries, opened with QtPass and browserpass.
With that form, the only thing left to back up is a key.

The fabric's invariant says who an agent is: its Linux login. Nothing
says what a key is to that identity. The gap is already visible. Every
account signs its git commits with the same key, the owner's,
imported by hand at provisioning. Cryptographically, the fleet is one
signer.

## 2. Decision

Each agent owns one key and one encrypted store, and the fabric's theory
of identity is extended to keys.

- **The login is the principal, and the key is its credential.** Never
  the reverse.
- **A key is an agent's when it is attested by lineage.** Its public half
  is committed under the agent's login, and it is certified by its
  parent, the coordinator that provisioned it.
- **An agent's secrets are readable by that login alone.** Anyone
  holding the committed public key can write into the store, so the
  parent supplies secrets without being able to read them.
- **Recovery is the owner's, one encrypted copy per agent,** opened only
  with the owner's recovery passphrase.
- **Rotation keeps the identity.** Retirement leaves no heir.
- **Placement is neither identity nor an assumption.** Agents may live
  on different hosts, and nothing here depends on their sharing one.
- **Authority stays apart from identity.**

The store is the agent's own private repository, `<organisation>/fabric-agent-<id>`
(the operator's configured GitHub organisation; the agent id, ADR-039), which holds its secrets and its settings
(A 2026-10-13). The secrets keep the layout pass(1) uses:
- a `.gpg-id` naming the key;
- one `env/<NAME>.gpg` per secret, the value on the first line.

Its settings — what configures the agent, not what it is doing: its bound
role, its own model layer, its harness, its persona (ADR-056) — are plain files under
`settings/`, which pass(1) does not read. Working state (jobs, plans,
notes, reviews) is not a setting and is not kept here; it is backed up
apart.

`fabric-secrets sync` reads it and writes the same
`~/.config/agent-fabric/secrets.env` as before. So every consumer is
unchanged, and only the source moves.

**What belongs to a company is kept by that company** (A 2026-10-15).
A credential that is no one agent's — a Claude account's template, a key
that mints other keys, the value every agent shares, a client's own
service token — is held in the store of the company it belongs to: the
operator, or a client, each named with its store in `projects/clients.json`
(ADR-045). The same pass layout, read by the fabric-coordinator holders
and the owner's recovery key. No agent but a fabric-coordinator holder reads
a company's store: what any other agent needs from one is put into its own,
as a shared value is today, and a client's credential is applied for that
client's working copies only.

## 3. Alternatives Considered

- **Keep Doppler.** The owner decided to leave it: a vendor holds the
  record and its backup, and the fleet's portability is the vendor's.
- **One repository for every agent, a folder each.** Every agent would
  clone every other agent's ciphertext and its history, and one agent's
  mistake would sit in the others' log.
- **A human master key as a recipient on every store.** One key would
  read the whole fleet, so losing it would expose everything. The owner
  chose a key per agent, each the sole reader of its own store.
- **Shares of a key held by other agents.** Accounts that share a host
  fail together: one compromise, or one lost disk, takes every share.
  Paper fails independently of any host.
- **age or sops instead of GPG.** Neither opens in QtPass or browserpass.
  GPG is already a required host tool for signing.

## 4. Rationale

The design reuses a standard format the owner already uses, so any
agent's store opens with the owner's own tools once its recovered key is
imported. It changes one seam: `secrets.env` stays the interface, so the
launcher, the inbox, the control agent, the MCP server and the shell
read what they read today.

It also makes custody follow the lane rule. An agent reads only its
own secrets. The parent writes, and is never able to read. The owner
recovers with the recovery passphrase, one agent at a time.

It survives the loss of a host. The ciphertext lives on GitHub and at
the parent, and the key's copy lives in Proton, encrypted to the owner's recovery key. Nothing depends on the agents'
sharing a machine.

## 5. Binding Rules

1. Each login has exactly one agent key, generated inside that account:
   a primary that only certifies, the agent's identity, and beneath it
   one subkey per use, encryption (the store), signing and
   authentication, so each use can be rotated alone and a leaked one
   opens nothing else. A key made before the split keeps its
   fingerprint and gains the subkeys it lacks (A 2026-09-29).
   Its private half leaves the account only as that agent's recovery copy:
   the paperkey text and revocation certificate, encrypted by the account
   to the owner's recovery key (`identities/recovery.asc`) and carried to
   the fleet's Proton Drive by the parent's backup. The recovery key's
   private half is protected by a passphrase only the owner knows and is
   kept only in Proton; no agent can read any recovery copy, its own
   included. A key held anywhere else is a stolen credential and is
   revoked (A 2026-09-29).
2. A key is an agent's only when both hold:
   - its public half is committed at `identities/keys/<id>.asc`, the
     agent's id (ADR-039);
   - the committed key carries a certification by the key of the parent
     recorded for that id in `identities/keys/lineage.json`
     (A 2026-09-29).
   The coordinator's own key is the root of the chain, committed the
   same way and recorded with no parent. Lint refuses a committed key
   without its parent's certification.
3. An agent's store is encrypted to that agent's key alone (`.gpg-id`).
   Only the agent and its parent write an entry (ADR-042 rule 2): the parent
   adds one with `fabric-secrets put` and fills a new agent's store that way
   (`fabric-secrets provision`: identity, an allowlist of shared names, a key
   of its own on each API) (A 2026-09-30) (A 2026-10-15). Only the agent
   decrypts. Under `settings/roles/` only the parent writes: a holder's
   addenda are installed by the parent and refused from the agent's own
   `settings-put` (ADR-060 §5 rule 3) (A 2026-10-17). No store is
   encrypted to another agent's key; a company's store (rule 10) is no
   agent's store (A 2026-10-15). A store's `.gpg-id`, `env/` and
   `client/` are the agent's key alone, with one exception, a handoff
   (ADR-076 rule 2): `outbox/<handoff-id>/client/<client>/<NAME>.gpg`
   in a sender's store holds ciphertext to one other agent's committed
   key until the relay or the sweep removes it, and beside it
   `grants/<handoff-id>.json` holds the grant's record in clear;
   `relays/<sender-id>/<handoff-id>.json`, clear, is admitted only in
   the store of an agent `lineage.json` records as a parent. No reader
   of `env/` or `client/` reads them (A 2027-01-01).
4. A key names no host. A login moved with its home keeps its key. A
   login rebuilt without its home is re-keyed: its new key is certified
   by its parent, and the old key is revoked.
5. No step between agents relies on a shared host or on crossing
   accounts:
   - certification travels through the agent-fabric repository;
   - `put` is a push to the child's repository;
   - sync is a signed control action (ADR-029);
   - a new account, which has no GitHub key until its first sync writes
     one, meets its store through its parent: its first commit as an
     armored git bundle the parent pushes (`store bundle | store
     seed-child`, store-enroll.sh `--born-now`), and its filled store back
     the same way before that sync (`store child-bundle | store
     take-bundle`, then `sync --no-pull`). A bundle carries only
     ciphertext, the key's fingerprint and the agent id, through the host
     executor's stdin and stdout; the child takes one only of its own store
     (A 2026-10-01).
6. Each key's recovery copy is written once at birth
   (`fabric-secrets store recovery-copy`), encrypted before it leaves the
   process and printing only a path, so it may run inside a model
   session. The recovery key is made by the owner in a terminal
   (`recovery-key init`, which asks for the passphrase). The paths that
   print a copy in the clear (`paper`, `paper --out`) refuse inside a
   model session (`CLAUDECODE` set). No secret value is ever shown to a
   model, put in a message, or written to a log (A 2026-09-29).
7. `fabric-secrets sync` reads the store alone; its exit codes are
   (A 2026-09-30):
   - 0: applied;
   - 1: unreadable;
   - 2: applied, with required names missing, or gh refusing `GH_TOKEN`;
   - 3: the store names another login, and nothing is applied.
8. Every account reads its own store; Doppler is removed from the code —
   its reader, `import-doppler`, the migration action, the enrolment and
   the Doppler templates — and nothing reads a source file. The migration
   compared the sha256 of every value sync applies (`values_sha256`),
   never a value, before and after each account's switch
   (A 2026-09-30).
9. No shell holds a secret (A 2026-10-06):
   - sync writes every string a tool reads into `secrets.env` (0600),
     which no shell sources; a tool that needs one reads it from there.
     Only names the registry marks `plain_env` also go to `env.sh`, the
     one file `~/.bashrc` sources; an unmarked name is a secret;
   - `GH_TOKEN` goes into gh's own configuration, so gh needs nothing in
     the environment;
   - the launcher gives the harness its own credential, from the file,
     and the relay token a project's `.mcp.json` header expands, and
     drops every other synced name it inherited;
   - a SessionStart hook, the session seal, unsets the harness's
     credentials and every synced secret in the file the harness sources
     into each Bash call, so no Bash call or subagent inherits one. It is
     a managed hook (ADR-043 rule 2), so a login's own settings cannot
     drop it, and its workspace copy also runs: an unset run twice does
     nothing (A 2026-11-03); `fabric-status` reads the session's
     sign-in from the harness process, fingerprinted.
   This keeps secrets out of what a session prints by accident. It does
   not keep them from a session that reads the file: the store's key has
   no passphrase, and anything running as the login can decrypt the
   store. Holding secrets in another account is §7.
10. A company's credentials are kept in the company's store
    (A 2026-10-15), the `secrets_store` of its client in
    `projects/clients.json`; the contract its tooling meets is
    `docs/split/company-stores.md`:
    - its recipients, in its `.gpg-id`, are the agent keys of the logins
      `policies/authority.json` lists as fabric-coordinator holders (that
      list, not a login's name), and the owner's recovery key. The
      recovery key is in this `.gpg-id` and in no agent's, because a
      company's store has no agent to be recovered through: a retired
      holder leaves no heir (rule 4), and the company's credentials
      outlive every holder. A holder is added in one merge and removed
      in a later one, each followed by a re-encryption of every company
      store to the list on `origin/main`, run by a holder that is still a
      recipient: after an addition, an existing holder's re-encryption
      and then the added holder's own; a removal merges only when the
      store's head is a checkpoint signed by a holder that remains, and,
      when the removed holder runs the backup, after its backup session
      (which stays in its own store, §6, never a company store's) is
      signed out and the backup moved to a remaining holder. Until
      a store is re-encrypted it is refused for every use but reading its
      recipients, cloning, re-encrypting, repairing and recovering it;
    - its commits are signed and verified as ADR-042 says of an agent's,
      with the holders as its only writers, because every agent's
      `GH_TOKEN` can push to it. Each commit records, inside its
      signature, the fabric commit whose holders it was written under and
      its client's key in `projects/clients.json`; one naming another
      client, or none, never verifies. A checkpoint (its first
      commit, a re-encryption, a repair, a recovery) holds the whole
      store, and every reader starts from the topologically newest one
      (no start when the newest are not ancestors of one another) signed by a
      holder now — never a retired holder's, and for a reader that has
      verified the store before, only one descending from what it
      verified, chosen over all parents — reading nothing before it: the
      company store's own base, in place of ADR-042 rule 4's, since it
      has no enrolment bundle and a current holder's signature anchors
      it. A commit with more than one parent never verifies. Each
      commit after the start must be signed by a holder now, who was one
      at the fabric commit it records, no older than its parent's; the
      first that is not stops the read. Its default branch refuses a
      force-push and a deletion, and a reader refuses a head that does
      not descend from the last head it verified;
    - a commit that does not verify stays, since nothing may force-push;
      a holder repairs the store with a checkpoint on top of it holding
      the last commit its own read verified. When no holder can read the
      store (a lost key, rule 4; every checkpoint's signer retired), the
      owner recovers it, in a terminal, from a backup bundle the owner
      identifies, re-encrypted with the recovery key; what came after the
      bundle is listed and lost, and the owner re-applies any revoke or
      rotation in it. Both are checkpoints like any other, so ADR-042
      rule 3 holds without exception;
    - no other agent decrypts it. What an agent needs is put into the
      agent's own store, write-only, by the agent's parent (ADR-042
      rule 2's only writer besides the agent; a holder that is not the
      parent is refused), and only for a name the store's own grants
      give that login. A key that mints other keys stays holder-only
      (§2), except one the operator's grant policy names for a granter
      role (ADR-076 rule 8): the granter's parent puts that one, in the
      client form, into the granter's store alone, with the policy in
      place of a `grants.json` row, and no agent but the granter and the
      holders holds it (A 2027-01-01);
    - the fleet's names — the operator's values of `provision share`'s
      allowlist, and what a holder command derives for every agent (a
      Claude account's token, the Codex sign-in) — are put as themselves
      and applied as today. Every other granted name, the operator's own
      included, is a client's:
      put under that client's namespace (`client/<client>/<NAME>`),
      applied by sync to that client's file (`clients/<client>.env`,
      0600), never to `secrets.env`, and given to a command only in a
      working copy that resolves to that client (ADR-045 rule 5). Like
      rule 9, this keeps a client's credential out of another client's
      work by accident, never from a session of the login that sets out
      to read it;
    - a name lives in one company's store, which is its source; an
      agent's copy is applied, never edited, and a rotation is set in
      the company's store, then put with `--replace`, then synced. A
      token relayed to an agent for a client's work (ADR-076) is that
      client's credential, in the client form, whose source is its
      relay, not a company store; its rotation is a new grant, never a
      `--replace` (A 2027-01-01);
    - a company's store is backed up with the agents' (§6) and its
      entry names are as visible as theirs.

## 6. Consequences

- **What the owner keeps:** the recovery passphrase, and a dedicated
  Proton account for the fleet, with 2FA and its recovery phrase. The
  account holds every store's backup (`fabric-secrets store backup`,
  bundles with a sha256 manifest, checked by `--verify`), every agent's
  recovery copy and the protected recovery key; it is shared read-only
  with the owner's own account. Reading a recovery copy needs both the
  account and the passphrase, so neither alone opens the fleet. The owner's own
  Proton account is never signed in on the agents' host. Opening a store
  needs its recovery copy and a GPG tool: `pass`, QtPass or browserpass.
- **The Proton session** is an entry of the backing-up login's own
  store (`PROTON_DRIVE_CREDENTIALS_STORE=pass`), readable by that login
  alone; `proton-drive auth login` is the owner's, in a browser.
- **What leaks:** entry names are visible to whoever can read the
  private repository. Values are not.
- **Key storage:** an agent's key has no passphrase, because agents
  decrypt unattended. The account's file permissions guard it, the same
  protection `secrets.env` has.
- **Commits:** each account signs with its own key's signing subkey,
  in OpenPGP or SSH form as the forge needs, and the shared key stops
  signing the fleet's work (ADR-057).

## 7. Future Evolution

- **The authentication subkey as each agent's SSH key** through
  gpg-agent, replacing the shared one; its own record, since it changes
  how every account reaches its remotes.
- **The identity key off the host:** only its subkeys kept online, the
  primary only in the recovery copy, once certifying no longer needs it
  there (the coordinator certifies children with its own).
- **Doppler off the fabric, not off the hosts:** the upgrade removes only
  what the fabric itself wrote (`~/.config/agent-fabric/secrets-source`).
  The Doppler CLI and its config (`~/.doppler`, `~/.local/bin/doppler`)
  stay: a managed project may keep its own application secrets there (gzapp
  loads its local stack with `doppler run`, project `gzapp-backend`), and
  the removal that took them from every account broke it (A 2026-10-07).
  The fabric's own Doppler project, which revokes every token it issued, is
  the owner's to close; a project's is that project's.
- **Hardware-held keys,** if an agent's host offers one.
- **Secrets out of the login's reach.** Rule 9 removes them from the
  environment only. A broker running as another account, handing one
  credential per call to the process that needs it, would remove them
  from what a session can read; it needs root on each host.

## 8. Decision Status

Accepted and in force. Every account reads its own store; a new account
is keyed by `store-enroll.sh` and filled by `fabric-secrets provision`.

Rule 10 is decided, not built: the company stores
(each client's `secrets_store` in `projects/clients.json`, a private
`agent-fabric-secrets` repository)
exist, private and empty; the tooling is `docs/split/company-stores.md`'s
contract, and which names move into which store is the owner's review of
`docs/split/company-store-names.md`. Until both land, the coordinator's
own store is the source of every shared name and template, as before.
Its agent-store side — the `client/` namespace, its sync to
`clients/<client>.env`, `fabric-secret-run`'s client form and the
parent's `put --client` — is built with ADR-076's first slice
(`docs/split/sealed-handoffs.md`), together with the store paths rule 3
admits for a handoff; the company commands are not (A 2027-01-01).

## References

- ADR-012 — credentials; the Doppler layout this replaced.
- ADR-031 — the Claude-account templates, in the coordinator's store until rule 10 moves them to the operator's.
- ADR-042 — store commits signed and verified; rule 10 applies it to a company's store.
- ADR-045 — the engine, the operator and the clients; each client's `secrets_store`.
- ADR-029 — the signed control actions that carry sync.
- ADR-003 — per-agent state, which a moved login carries.

## Amendments

The body above reads current; each change's full note is in [history/ADR-038-amendments.md](history/ADR-038-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-09-29 | The recovery copy and the backup go to Proton Drive | §5 rules 1 and 6, §6: Proton instead of paper; the backup |
| 2026-09-29 | Recovery copies are encrypted to the owner's recovery key | §5 rules 1 and 6, §6: option B, the passphrase-protected recovery key |
| 2026-09-29 | Keys and stores are named by the agent id | §2, §5 rule 2, Scope: `<id>.asc`, `agent-fabric-secrets-<id>` (ADR-039) |
| 2026-09-29 | One identity key per agent, a key per use beneath it | §5 rule 1, §7: a certify-only primary with encryption, signing and authentication subkeys |
| 2026-09-30 | Doppler is removed: every account reads its own store, and a parent fills a child's with provision | Scope, §5 rules 3, 5, 7, 8; §7; §8 |
| 2026-10-01 | A new account's store reaches it as a bundle | §5 rule 5: the first commit and the filled store travel as bundles through the parent; `sync --no-pull` once |
| 2026-10-06 | No secret in a session's shell | Scope, §5 rules 7 and 9, §7: secrets.env is sourced by no shell, env.sh holds plain values, gh holds GH_TOKEN, the launcher and SessionStart keep the session's shell free of secrets |
| 2026-10-07 | The fabric removes only its own Doppler leftover | §6: the upgrade removes only secrets-source; the Doppler CLI and its config stay for a project's use |
| 2026-10-13 | one repository per agent holds its secrets and its settings, in BlueTeam-OU | §2 |
| 2026-10-13 | Commits are signed by each agent's own key, as ADR-057 says | §6 Commits: the agent's signing subkey, OpenPGP or SSH; §7: per-agent signing leaves Future Evolution |
| 2026-10-15 | What belongs to a company is kept in that company's store | Scope, §2, §5 rules 3 and 10, §8: a store per client, read by the fabric-coordinator holders and the recovery key; its names reach an agent by put, a client's for that client's working copies only |
| 2026-10-15 | Only the agent and its parent write an entry | §5 rule 3: `put` is the parent's, and a store takes in commits only from the agent and its parent, as ADR-042 rule 2 says; holding the public key admits no one |
| 2026-10-17 | Holder addenda (ADR-060) | §5 rule 3: under settings/roles/ only the parent writes; settings-put refuses it |
| 2026-11-03 | The session seal is a managed hook | §5 rule 9: the SessionStart unset of the session's secrets runs as a managed hook (ADR-043 rule 2), its workspace copy kept beside it |
| 2026-11-12 | the stores' owner is the operator's configured GitHub organisation | Scope, §2 and §8: `BlueTeam-OU/fabric-agent-<id>` reads `<organisation>/fabric-agent-<id>`; the company stores are each client's `secrets_store` |
| 2027-01-01 | Sealed handoffs (ADR-076) | §5 rule 3: a sender's `outbox/` holds ciphertext to one other agent's key, `grants/` its record, `relays/` only a parent's; rule 10: a granter's minting key is put in the client form, a relayed token's source is its relay; §8: the agent-store side is built |
