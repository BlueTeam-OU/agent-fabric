# Decision digest — looked up, never read whole

What is true now, one entry per record. Non-normative: where an entry and
its record disagree, the record wins. Look it up, never read it whole:
`fabric-adr lookup <word>…` answers the entries that mention every word,
`fabric-adr lookup` alone this table.

| Looking for | Record |
|---|---|
| personal data in AI tools; Max plan; client data; privacy notice; sub-processor | ADR-059 |
| this organisation's decentralization inventory: host, relay, key, observer, providers, undrained memory | ADR-069 |
| this organisation's porting programme: Wave 10, its projects' Node scripts, mjs | ADR-070 |
| this organisation's persona naming theme: which surnames, a first name's culture, the avatar house style | ADR-071 |
| legal documents: one private repository per company, blueteam.legal, gzapi.legal, who reads them, clone, PDF tools | ADR-073 |

### ADR-059 — Third-party personal data stays out of the Max plan (Accepted)

- The fleet keeps the Claude Max plan; no personal data of a client,
  its people or a site visitor goes into it (§2, §5 rule 1). The OpenAI
  business account is outside it; its processing agreement is offered,
  unverified, for the owner to confirm (§2).
- A 2026-10-16 — the OpenAI processing agreement is stated as offered
  and unverified, for the owner to confirm (Scope, §2).
- Work on a client's system uses cleaned data: no real commit history,
  no production access (§5 rule 2).
- The blueteam.ee privacy notice is true only while that practice is;
  a plan with a processing agreement needs a new record (§5 rules 3-4).
- Keywords: personal data, AI tools, Max, consumer plan, sub-processor,
  GDPR Article 28, privacy notice, client data.

### ADR-069 — This organisation's decentralization inventory (Accepted)

- The inventory of what this organisation's fabric depends on — one host and
  its logins, the relay and its copy, the signing keys, secrets, the
  observer, providers, knowledge, undrained memory, the owner — with each
  failure's cost and degraded mode or "none" (§1).
- Kept current: a change that adds, removes or moves a dependency amends
  this record's table in the same pull request (§5 rule 1).
- The second host for GZCoord over InterWeave is fabric-h2 (Proxmox node
  s13337); the owner waived its two-host check's held bound and control
  parity report (§5 rule 2).
- Split from ADR-034, which keeps the criterion and rules 2-5 these rows are measured against.
- A 2026-11-14 — fabric-h2's InterWeave range: public forward 195.69.140.18, any source, exposure accepted by the owner; ssh stays LAN (§1 row, §5 rule 2).
- A 2026-11-28 — gate 2: messages between sessions ride each account's InterWeave carrier, every account `carrier-only`; the relay and its copy stay in the control row; new rows for the InterWeave roster (coordinator's countersigning key) and the pinned InterWeave release (§1).
- A 2026-11-28 — SPIKE-004's five limits accepted by the owner for fabric-h2's first account (the two-host check's); forward and firewall read back from outside; a dial from the provider's LAN not measured (§5 rule 2).
- A 2026-11-29 — fabric-h2's `op` holds its own signing key (owner's word 11-24); every daemon accepts either operator's signature for all of `ACTION_OPS`, so a stolen fabric-h2 key can order any action on any account (§1 rows).
- A 2026-11-29 — fabric-h2 places its first agent, `fabric-probe-h2`, a throwaway for the two-host check; 31 of 32 logins stay on develop-qzapp (§1 row, Scope).
- A 2026-11-29 — `fabric-probe-h2`'s store puts the fleet's shared SSH key pair, `GH_TOKEN` and bridge token on fabric-h2, beside its own API keys, whose sshd still accepts passwords from the LAN; the op note's "keeps them off fabric-h2" no longer holds (§1 secrets row).
- A 2026-12-02 — fabric-h2's operator is `operator-fabric-h2`: its key replaces op's in the registry, its store too holds the fleet's shared values, 33 logins with two on fabric-h2, and that sshd takes public keys only (§1 rows, Scope).
- A 2026-12-02 — the owner extends fabric-h2's waiver and SPIKE-004's limits to its operator; `op` is a local console account, not a placed login: its sudoers file, keys and checkout gone, its store archived (§5 rule 2).
- A 2026-12-05 — `fabric-probe-h2` retired on the owner's word: placement and roster row dropped, its host copies of the shared values removed, not rotated, its store archived; `operator-fabric-h2` alone on fabric-h2, 32 logins (§1 rows, Scope).
- Keywords: inventory, single point of failure, host, relay, degraded mode, undrained memory, decentralization table, public forward, fabric-h2, operator_key, signing key, throwaway retired.

### ADR-070 — This organisation's porting programme: its projects' Node scripts move to Python (Accepted)

- Wave 10: a managed project's own Node scripts move to Python, once, by
  the holder of the path; ported with the old script as the oracle (§1, §5 rule 1).
- A fork's upstream code, application code and a framework's own
  configuration are never ported; exemptions are named in §1's inventory.
- Split from ADR-040, which keeps rules 1-9 and waves 0-9.
- Keywords: Wave 10, mjs, Node, managed projects, port, inventory, exempt, gzapp, gzapp.decks.

### ADR-071 — This organisation's persona naming theme and house style (Accepted)

- Surnames are deceased scientists from all over the world, none who
  worked toward a weapon; where the record is mixed the owner judges (§5 rule 1).
- A language-culture agent takes a surname of its own culture; no persona
  is a famous real person's name (§5 rule 2).
- Avatars in one house style written by brand-comms: warm, hand-painted
  anime, never a named studio's (§5 rule 3).
- Split from ADR-056, which keeps the persona mechanism under rules 3, 5, 7.
- Keywords: persona, surnames, scientists, weapons test, avatar, house style, anime, first name, culture.

### ADR-073 — This organisation's legal records: one private repository per company, readers by remit and clone (Accepted)

- A company's legal documents live only in its own private legal
  repository: gzapi.legal (legal-expert-ge), blueteam.legal
  (legal-expert-ee-eu); the holder writes, the owner decides (§2, §5 rule 1).
- Readers are limited by rule and by which accounts hold a clone, never
  by a credential; it is never called technically confidential (§5 rules 2-4).
- legal/ leaves blueteam-fabric: the holder copies, the coordinator
  deletes after a hash check; history kept (§5 rules 5-6).
- Keywords: legal, need-to-know, private, clone, blueteam.legal, gzapi.legal, PDF, doc.py, history.
