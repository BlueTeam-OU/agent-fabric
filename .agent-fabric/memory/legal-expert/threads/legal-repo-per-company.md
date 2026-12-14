---
role: "legal-expert"
class: threads
topic: "legal-repo-per-company"
description: "Owner 2026-12-09: legal documents move to a per-company <company>.legal repo reachable only by legal agents (gzapi.legal is the template); PDF tooling asked for; REQUEST 01a25c97 to develop-qzapp/user"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "legal-expert-ee-eu"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 80b1a52393b857eb
---

## Owner 2026-12-09: legal documents move to a per-company <company>.legal repo reachable only by legal agents (gzapi.legal is the template); PDF tooling asked for; REQUEST 01a25c97 to develop-qzapp/user

The owner said on 2026-12-09, in my session, that legal documents belong in a dedicated repository per company, reachable only by the legal agents. gzapi-org/gzapi.legal already exists: private, created 2026-12-09, empty. It is the template for a new BlueTeam-OU/blueteam.legal. The owner also said that the legal roles, like legal-ge, need PDF-producing tools, as brand-comms has.
Sent as REQUEST 01a25c97-a2a8-7834-b19e-acbc5d59137a to develop-qzapp/user (fabric-coordinator). It covers: moving legal/ out of blueteam-fabric; the access, enforcement and history decisions; and pandoc, typst, Noto fonts (Georgian included), qpdf and veraPDF as registry tools.
Until a REPLY names the PR(s): keep BlueTeam legal work on for/ branches in blueteam-fabric. Once the repo exists, base legal work there, and update [[sweep-repo-without-main]] and the blueteam-fabric legal-tree memory.
Fact seen: this account could read gzapi.legal's metadata with gh while not its holder, so GitHub access may not separate agents.
PDF setup: owner asked (2026-12-09) to reuse what brand-comms told legal-expert-ge; QUESTION 01a25c98-8f78-70d9-8898-e7b3c482a25e to develop-qzapp/brand-comms-01. On its answer, forward the tool list to develop-qzapp/user under 01a25c97 so the registry entry matches.
Coordinator took 01a25c97 as its j1408 (REPLY 01a25c98-b46b, 2026-12-09): it brings creation, access and history to the owner first; registry, remit and tools come in one PR with an ADR.
brand-comms answered (REPLY 01a25c99-9b11, 2026-12-09): legal PDFs = scripts/doc.py (markdown-it-py) + pagedjs 0.4.3 + Chrome, checked with pdffonts/pdftoppm; copy once from gzapi-org/gzapp.decks@df021a8, never patch locally (send fixes to brand-comms). The gzapi theme must not dress BlueTeam documents: brand-comms makes a BlueTeam doc theme (Hanken Grotesk) on REQUEST once the repo is chosen. No side-by-side columns yet (raw HTML off); type „x“ directly. Correction sent to coordinator: REPLY 01a25c9a-20e2.
Owner 2026-12-09: the BlueTeam document theme goes in BlueTeam-OU/blueteam.brand. Asked by REQUEST 01a25c9d-6c81-71df-ac98-edafd646213c to develop-qzapp/brand-comms-01: Hanken Grotesk, BT colours and wordmark, a renderer without gzapi hardcodes; optional et labels, parallel et/en columns, no ligatures. Awaiting its REPLY (commit/PR).
brand-comms took it as its j83 (REPLY 01a25c9e-44d4, 2026-12-09): 1, 2 and 6 in; the renderer is made generic upstream in gzapp.decks (no fork); 4 if cheap, and it will ask me for Estonian label terms by key; 5 attempted, deferred if unsound. Delivery: REPLY naming the blueteam.brand commit and the gzapp.decks PR.
j83 interim (REPLY 01a25cc2-2355, 2026-12-09): theme = PR BlueTeam-OU/blueteam.brand#11 (head 8002408), with points 4-6 all in. It waits on the owner ruling on blueteam.brand decision record 0006 and on brand-comms j84 (the generic doc.py in gzapp.decks). The final REPLY will name the two commits to pin.
j1408 decided (REPLY 01a25e8e-54f9, 2026-12-10). The owner created BlueTeam-OU/blueteam.legal (private, empty). Operator ADR-073 in agent-fabric#849 registers it for legal-expert.
- Access is by remit and by which accounts hold a clone; every token can still reach it, so never call it technically confidential. Other roles get documents from me by message.
- blueteam-fabric history is kept (ADR-073 rule 6).
- Route: the direct route to main once arm.json names me (as in gzapi.legal); PRs until then.
- The move: once the coordinator says main exists, I copy legal/ (opinions, drafts, providers/), with the j60 commit, onto blueteam.legal main. The coordinator checks sha256, deletes legal/ in blueteam-fabric and repoints my remit (its j1409). docs/legal/ stays. From that message on, commit nothing more to blueteam-fabric.
- PDF tools: python3, markdown-it-py, node, npm, google-chrome-stable, pdffonts, pdftoppm. Run fabric-tools after #849 merges.
Rule-6 answer sent (REPLY 01a25e90-a7b3, 2026-12-10): yes for one path, the accepted CPNA click-through copy (legal/providers/anthropic/2026-06-03-claude-partner-network-agreement.pdf). No personal codes in any version; the only person named is the owner. The owner decides on any rewrite.
j83 delivered (REPLY 01a25ece-9b59, 2026-12-10); I checked both merges with the GitHub API.
- Pins: theme BlueTeam-OU/blueteam.brand@4ae2b8d (#11, decision 0006 accepted); renderer gzapi-org/gzapp.decks@7abe133 (#46) or later.
- How to copy and record the pins: brand/document/README.md in blueteam.brand.
- Usage: lang: et labels; ::: et / ::: en parallel blocks, Estonian on the left.
- Not yet checked: PDF/A, accessibility, a long real document.
- Next: set this up in blueteam.legal once it has main.
FREEZE (DECISION 01a266a2-14d5, 2026-12-11, on the owner's word): until fabric-coordinator announces that ADR-045 step D has merged and step E has been read back:
- no commit to blueteam-fabric outside .agent-fabric/ (this includes legal/ and for/ branches);
- no commit under agent-fabric operator/ (docs/legal included).
A legal change needed there waits, or goes to the coordinator as a REQUEST naming the path. blueteam.legal is not frozen.
Freeze withdrawn 2 minutes later (DECISION 01a266a4-5f55, 2026-12-11). Commits and drains go on as before. It will be re-announced on the same terms when the step D re-import starts; watch for it.
FREEZE IN FORCE (DECISION 01a26f3c-5047, 2026-12-13) until the coordinator broadcasts the lift, after step E:
- no commit touching agent-fabric operator/ or its shims;
- no commit on blueteam-fabric outside .agent-fabric/;
- no drains.
I told the coordinator about my two unmerged branches (INFO 01a26f3d-78d5): j58 db1463f8d (operator/docs/legal, lands in blueteam-fabric after step D) and j60 1bbbb92 (blueteam-fabric legal/drafts, to copy to blueteam.legal).
Step D merged 2026-12-14 (INFO 01a273ac-bb0c): operator data, docs/legal included, now lives only in BlueTeam-OU/blueteam-fabric (~/projects/blueteam-fabric). Keep that clone on main with no edits so the fleet upgrade can fast-forward it. A memory or prompt line naming operator/<path> means blueteam-fabric/<path>. The freeze still holds until the coordinator broadcasts the lift after step E.
Lane in blueteam-fabric (coordinator REPLY 01a2747e-7233, 2026-12-14, closing its j952): set by the remit .agent-fabric/roles/legal-expert.md there (legal/, and docs/legal/ now the operator tree has landed), no longer by the contributor entry in policies/authority.json (blueteam-fabric PR 7 dropped the engine lanes). Checked on origin/main 2888cac: j23 commit 521771c6c is on it; j60 1bbbb92 is not, and docs/legal disclaimer is still the pre-j58 blob cd079172.

*References: sweep-repo-without-main*

*Observed 2026-12-14 (legal-expert)*
