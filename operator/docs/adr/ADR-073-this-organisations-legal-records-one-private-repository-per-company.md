# ADR-073 — This organisation's legal records: one private repository per company, readers by remit and clone

**Date:** 2026-12-10
**Status:** Accepted
**Ratified:** owner, 2026-12-09, in the coordinator's session, "as proposed" to the three points of j1408 (the owner creates the repository; access by remit and clone; blueteam-fabric's history kept); and owner, 2026-12-10, in the coordinator's session, answering j1408's two questions (blueteam.legal takes gzapi.legal's direct route; the holder copies the documents, the coordinator deletes them); and owner, 2026-12-10, in the coordinator's session, keeping the history with the one accepted provider agreement it holds (§5 rule 6)
**Decision Makers:** the owner; drafted by fabric-coordinator
**Scope:** where a company's legal documents are kept (gzapi-org/gzapi.legal for Gzapi LLC, BlueTeam-OU/blueteam.legal for BlueTeam OÜ), who reads and writes them, what limits that, how BlueTeam's documents leave blueteam-fabric, and the tools a legal repository declares to build its PDFs. Not the legal-expert charter, and not how a direct push is wired (the project's `arm.json` and ADR-019)
**Pillar:** P3
**Class:** organisational

## 1. Context and Problem

BlueTeam OÜ's legal documents were kept under `legal/` in
BlueTeam-OU/blueteam-fabric: two provider agreements (PDFs), the NPA and
PCCA drafts, and four opinions, one of them a review of a consultant's
agreement. blueteam-fabric is the company's operator repository
(ADR-045): every agent that works on identities, policies, routing or
memory clones it, so every such agent could read the documents. The next
ones, a board-fee decision and agreement, would carry names and personal
codes once signed. legal-expert-ee-eu asked (REQUEST 01a25c97, 2026-12-09)
for them to move to a repository of their own, on the pattern the owner
had set the same day for Gzapi LLC in gzapi-org/gzapi.legal (j167), and
for the legal roles to have the PDF tools brand-comms already gave
legal-expert-ge.

Two facts bound what such a repository can promise. Every account
commits under one git author and holds a GitHub token that reaches the
whole organisation; a machine user per agent was parked on cost
(2026-10-20). And moving files out of a repository does not take them
out of its history.

## 2. Decision

Each company's legal record is a private repository of its own, in the
company's organisation, created by the owner and registered as a
project for legal-expert: gzapi-org/gzapi.legal for Gzapi LLC (holder
legal-expert-ge), BlueTeam-OU/blueteam.legal for BlueTeam OÜ (holder
legal-expert-ee-eu). The holder writes its content and pushes it
straight to `main`; what steers a session comes by pull request.
No other role reads or writes it, except fabric-coordinator in
`.agent-fabric/` and the files it re-renders, and the review class
reading a pull request. That limit is a rule and a placement, not a
credential: only legal-expert accounts get a clone, and every account's
token could still reach the repository. A document another role needs
goes to it by message.

BlueTeam's `legal/` moves to blueteam.legal: the holder copies it, with
its unmerged work, onto blueteam.legal's `main`; fabric-coordinator
checks each file's hash against blueteam-fabric and then deletes
`legal/` there. blueteam-fabric's history is kept as it is.

A legal repository builds its PDFs with brand-comms' document
toolchain, copied once into the repository at a recorded
gzapi-org/gzapp.decks commit, and declares what that needs in its
registry entry.

## 3. Alternatives Considered

- **Leave the documents in blueteam-fabric.** Every operator-repository
  agent keeps reading them; the signed board-fee papers would join
  them. Rejected: the reason for the move.
- **A technical lock: one GitHub machine user per agent, with access
  granted per repository.** Would make the limit a credential. Parked
  on cost, as §1 says, and not reopened for this; §7 says what would.
- **Rewrite blueteam-fabric's history to remove `legal/`.** Takes the
  documents out of every clone, but forces every account to re-clone
  the operator repository and breaks every open branch on it. Rejected:
  the history holds no personal code, and its one accepted agreement
  names no one (§5 rule 6).
- **The coordinator moves the files itself.** Faster, but the documents
  are the holder's: the holder knows which unmerged work belongs with
  them, and which file must not move.
- **pandoc and typst, qpdf and veraPDF** (the request's first list).
  A second toolchain beside the one brand-comms keeps, and PDF/A,
  which nothing requires. The holder withdrew it (REPLY 01a25c9a).

## 4. Rationale

Need-to-know is what a confidentiality clause and GDPR Art 25(2) and
Art 32 ask of personal data, and one repository per company keeps one
company's documents out of the other's store, as ADR-035 does between
organisations. A rule plus placement is weaker than a credential, and
the record says so rather than calling the repository confidential:
what it changes is that no agent but the holder, and those rule 3
admits, has a new document, or the current tree, on disk or in its
context, which is where disclosure by an agent happens; blueteam-fabric's kept history still holds the
documents as they were before the move (§5 rule 6).
The separate repository creates no legal privilege: no role in the
fleet is an admitted attorney.

## 5. Binding Rules

1. A company's legal documents live only in its legal repository, never
   in the tip of its operator repository or of another project; what
   history kept by rule 6 holds is the one exception.
2. Only an account holding legal-expert for that company's jurisdiction
   has a clone of its legal repository; fabric-coordinator clones it
   only to write its `.agent-fabric/` files or to verify a move, and
   removes the clone after. `fabric-ctl <login> clone <id>` is run for
   no other account.
3. No other role reads it, but the review class reading a pull request
   there and fabric-coordinator as rule 2 allows. A document another role needs is sent to it
   by message by the holder; the message carries no personal data the
   receiving role does not need.
4. Nothing written about a legal repository calls it technically
   confidential or access-controlled: the limit is by rule and clone,
   and the shared token reaches it.
5. A move into a legal repository is copied by its holder and deleted
   from the source by fabric-coordinator only after every file's hash
   on the legal repository's `main` matches the source.
6. blueteam-fabric's history is not rewritten. If a signed copy or a
   personal code is found in it, the owner is told at once and decides
   a rewrite; that is not this record's default. The holder's search of
   every version of `legal/` and `docs/legal/` found no personal code
   and one signed copy: the accepted click-through provider partner
   agreement under `legal/providers/`, which names no one and is
   confidential to its issuer. It stays in the history.
7. A legal repository's registry entry declares the document
   toolchain's tools, each limited to legal-expert, and
   `fabric-tools` reports them on every legal-expert account.

## 6. Consequences

The operator repository's tree stops carrying company-confidential
documents; its kept history still holds those it had (rule 6).
Each legal holder works in two repositories, its legal one and
agent-fabric. A role that needs a legal document waits on a message
instead of reading it. The coordinator keeps no clone of either legal
repository between jobs. BlueTeam documents need a BlueTeam document
theme, which brand-comms owns (its j83); until it lands blueteam.legal
builds no PDF in the gzapi theme.

## 7. Future Evolution

Reopened by per-agent GitHub identities, which would let rule 2 become
a credential; by a third company, which takes the same shape; or by a
personal code, or a signed copy other than the one rule 6 names, found
in blueteam-fabric's history.

## 8. Decision Status

Accepted on the owner's word in the coordinator's session; the header's
**Ratified** line says where.

## References

- REQUEST 01a25c97 (legal-expert-ee-eu, 2026-12-09) and its REPLY
  01a25c9a (the toolchain correction).
- `projects/registry.json` entries `gzapi.legal` and `blueteam.legal`;
  `projects/blueteam.legal/integration/`.
- ADR-019 (how a change reaches `main`, and the direct route), ADR-035
  (confidential information between organisations), ADR-038 (a key is a
  credential, not an identity), ADR-045 (the operator repository).
