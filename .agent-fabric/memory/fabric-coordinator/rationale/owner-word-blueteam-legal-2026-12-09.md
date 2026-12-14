---
role: "fabric-coordinator"
class: rationale
topic: "owner-word-blueteam-legal-2026-12-09"
description: "Owner word 12-09/12-10 on blueteam.legal (j1408): owner made the repo; clone fence; history kept; direct route as gzapi.legal; holder copies legal/, I delete"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8b0812165a637222
---

## Owner word 12-09/12-10 on blueteam.legal (j1408): owner made the repo; clone fence; history kept; direct route as gzapi.legal; holder copies legal/, I delete

Owner, 2026-12-09, in my session, "as proposed" to three decisions for j1408
(REQUEST 01a25c97 from legal-expert-ee-eu: BlueTeam-OU/blueteam.legal on the
gzapi-org/gzapi.legal pattern, legal/ moved out of blueteam-fabric, PDF tools):

1. The owner creates BlueTeam-OU/blueteam.legal (private, empty), as gzapi.legal
   was; I register it bound to legal-expert, holder legal-expert-ee-eu, with remit,
   tool declarations and the decision record in one PR.
2. Access is a need-to-know fence, not a technical lock: every account shares one
   GitHub author/token (per-agent machine users parked, [[github-machine-user-per-agent]]),
   so only legal-expert logins get a clone; I keep access while I fold their for/
   branches, until the role merges its own; other roles get documents by message.
   The record says so plainly.
3. blueteam-fabric's history is kept, not rewritten (a rewrite forces every account
   to re-clone the operator repo); signed copies with personal codes stay out of it
   from now on. Not checked whether one is already in history.

**Why:** the owner's word is the basis the record cites for access and history.
**How to apply:** cite this when writing j1408's ADR; repo creation is the owner's
hand ([[repo-transfer-owner-hand]]).

**Added 2026-12-10 (j1408 session 2, AskUserQuestion):** the owner chose
(4) blueteam.legal takes gzapi.legal's direct route: legal-expert pushes
content straight to main, session wiring by PR (gzapi.legal's own word
2026-12-10, wired by operator-fabric-h2 j177); my "fold their for/ branches"
in (2) ends once the `direct` block is live. (5) the holder copies legal/
(and its j60 commit) onto blueteam.legal main; I verify by file hash, then
delete legal/ from blueteam-fabric and repoint its remit.
(6) 2026-12-10: holder's check (REPLY 01a25e90): no personal code in any version of
legal/ or docs/legal/; one signed copy, the accepted click-through CPN agreement PDF
(no name, issuer-confidential). Owner, asked: keep history (ADR-073 rule 6 says so).

*References: github-machine-user-per-agent, repo-transfer-owner-hand*

*Observed 2026-12-09 (fabric-coordinator)*
