---
role: "legal-expert"
class: threads
topic: "consultant-agreement-review-2026-11"
description: "BlueTeam consultant (network participation) agreement review of 2026-11-11: where the opinion is, what is open, and why it is not in the public repo"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ee-eu"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8c2e89d02db1ad27
  - 9fea14aed207bd18
---

## BlueTeam consultant (network participation) agreement review of 2026-11-11: where the opinion is, what is open, and why it is not in the public repo

On 2026-11-11 the owner asked for a full review of blueteam_consultant_agreement_draft_EN.md (sha256 46f4abc9…), briefly public on blueteam.ee and removed the same day. The opinion was drafted in the session scratchpad (job j23), not committed: agent-fabric is a public repository and the draft quotes Anthropic Partner Program Guide mechanics that its own Art. 4.1 calls confidential. Where to keep it is the owner's choice.

Main findings: Art. 8.5 cites VÕS § 116 (withdrawal), but an indefinite framework is a kestvusleping ended under § 196 (§ 116(6)); the A1.8 resolutive condition is inverted (TsÜS § 102(3)); Art. 10.4 misreads Brussels I recast Art 25, which applies "regardless of their domicile" and has no force against Art 23 for employees; "owned by the client" fails AutÕS § 49(1) written form when the client is not a party; Annex B lacks the Art 13(1)(f) transfer information and the sub-processor case.

Open facts M1–M6: consultants' countries and form; who holds blueteam.ge; the CPNA's terms (unread); client-processor data; why date and place of birth; who represents the OÜ.

**Owner, 2026-11-11:** keep the opinion off any repository; it stays in the scratchpad and the owner decides where it lives. j23 blocked on clock to 2026-11-18 for M1–M6.

**Owner's answers, 2026-11-11:** consultants are individuals from Georgia, Switzerland or the EU; blueteam.ge is registered to BlueTeam OÜ; the owner also owns an inactive Georgian BlueTeam LLC, not a party. For Swiss defendants the court clause runs under Lugano 2007 Art 23 via Art 64(2)(a), not Brussels I recast. QUESTIONs sent: legal-expert-ch 01a1cad8-888f-7262-9607-12ded7b6f7f0, legal-expert-ge 01a1cad8-8a46-71a5-8bf6-67f520080872. blueteam.ge email: 1984 ehf, Iceland (owner). ch took it as its j20, ge answering; both reply under new ids. Still open: M3–M6.

**Where the files are (durable, off-repo):** ~/handoff/2026-11-11-consultant-agreement-review.md (opinion, with ge's answer folded in as section 8) and ~/handoff/blueteam_consultant_agreement_draft_EN.md (the draft, sha256 46f4abc9). legal-expert-ge answered (REPLY 01a1cae0-6838-748b-9013-b347a059eec0); I answered its reciprocity question from TsMS § 620 (REPLY 01a1cae2-a856-7d1c-af56-69327574c041). ch answered 2026-11-11 (REPLY 01a1cae3-e5cb-7cd3-bfa9-48005a806e1c: reclassification risk moderate, four integration clauses to change; Lugano 19/20/21+23(5); Art. 121(3) PILA) and ge confirmed Art 68(2)(e) does not bar (REPLY 01a1cae2-ff6e); full texts in ~/handoff/j23-ch-reply-01a1cae3.txt and j23-ge-reply-01a1cae2.txt, now folded (section 9). Still open from the owner: M3 CPNA, M4 client data, M5 birth data, M6 representation.

**Owner, 2026-11-11 (later):** asked ch for its offered Art. 361/362 CO list (REQUEST 01a1caf0-acc2-7d00-a29e-44c52c9e5ea6, reply expected) for the Rome I Art. 8 comparison in opinion 4.7. Answered same day (REPLY 01a1caf6, Fedlex SR 220 status 1 Oct 2026, DE/FR/IT), saved in ~/handoff/j23-ch-list-reply.txt; Folded on the owner's word, 2026-11-11: section 9 (both ch replies), 4.7 Rome I comparison (TLS §§ 55/85/97/109, RaKS § 56(1) read 2026-11-11; who pays Estonian sick days 2–8 unread), 4.8 Swiss data section. Pre-fold copy in the session scratchpad only.

**Owner's answers, 2026-11-18:** M4 yes — consultants will handle data BlueTeam processes as processor for its clients (Annex B needs a sub-processor clause, Art 28(2),(4)). M5 no real need — drop date and place of birth. M6 — read the public e-Business Register entry myself. M3 — the owner will supply the CPNA/Guide text through a browser session I open for them. Folded M4–M6 into ~/handoff opinion 2026-11-18 (sha256 64ae254a; pre-fold copy ~/agent-fabric-tmp/j23-opinion-pre-2026-11-18.md); M6: register shows one board member who may represent alone. The .html copy in ~/handoff is now stale. Chrome opened with profile ~/agent-fabric-tmp/j23-chrome-profile for the CPNA.

**How to apply:** when the owner answers, finish the opinion and commit it only where the owner says; send the reclassification and court-clause questions to the Georgian or Swiss holder as M1 dictates.

**Owner, 2026-11-18 (later): M3 supplied, and where the files live.** The owner put the CPNA ("Last Updated: June 3, 2026", sha256 83bc6b1f…) and the CPN Services Program Guide ("Version 2, Effective 5 October 2026", 8 pp, sha256 b20a1b1a…) in ~/Downloads; copies are in ~/handoff (BlueTeam_OÜ_Claude_Partner_Network_Agreement.pdf, "CPN Services Program Guide_v2_100526.pdf"). Both are marked confidential. The owner then said "move these in your legal repo". No legal repo exists; asked, the owner chose the private repo BlueTeam-OU/blueteam-fabric (empty on GitHub on 2026-11-18, clone ~/projects/blueteam-fabric), under legal/. Plan: on branch develop-qzapp/legal-expert-ee-eu/for/user/j23-legal-documents put legal/providers/anthropic/2026-06-03-claude-partner-network-agreement.pdf, legal/providers/anthropic/2026-10-05-cpn-services-program-guide-v2.pdf and legal/opinions/2026-11-11-consultant-agreement-review.md (Kind: work), push, then send fabric-coordinator a REQUEST to fold it (the repo has no main yet). Then read both PDFs for M3 (CPNA §A, confidentiality, Representatives, governing law §9, Guide's services-track terms) and fold the findings into the opinion. This replaces the earlier rule that the opinion stays off every repository.

**2026-11-18 11:25Z:** the commit hook refused a commit in ~/projects/blueteam-fabric from the j23 session (ADR-037 rule 3: one job, one working copy). The three files are staged there on the for/user/j23-legal-documents branch, uncommitted; the work moved to job j39 (project blueteam-fabric), and j23 is blocked on j39. The M3 fold now happens in blueteam-fabric's legal/opinions copy, not ~/handoff.

**2026-11-18 11:27Z:** fabric-coordinator (REPLY 01a1ee67) says no main by hand. blueteam-fabric's main comes from move-plan step C (its j767, not scheduled). So: commit legal/ as an orphan root on the for/user/j23-legal-documents branch (the branch is already unborn, so the first commit is the root), push, no PR, then block j39 on job:user/j767. The legal-expert contributor entry there waits for that repo's taxonomy. j39 was started with --despite job:user/j952. Its commit needs a fresh session (`fabric-fresh --job j39`; switch cannot pick a branch while origin has no HEAD). M3 is read: the findings are in ~/handoff/j23-m3-cpna-findings-2026-11-18.md. Strongest finding: the Guide forbids passing incentives to "any individual", and the bench and sandbox are "employees". Fold the findings into the opinion in j39 after the push, as a second commit.

**2026-11-18 (j39 done, both commits pushed):** blueteam-fabric branch develop-qzapp/legal-expert-ee-eu/for/user/j23-legal-documents on origin: root 521771c (3 files, orphan, no main), then 6e247a8 (M3 folded; opinion sha256 14b3a9ff). Quotes re-verified against the PDFs in that session. Correction to the handoff findings: Guide §2.3 "Active certified individual" is "A person at your firm" (not "employee"); the employee wording is §2.1 tier table, §2.2 Registered note and §5.1 sandbox. Draft A2.5 gives consultants 70%/50% of the Customer Story Incentive: on the text a pass-through the Guide forbids (new 4.1a). Open: California-law attorney for CPNA B.1 breach and 4.1a (section 7); Program Specific Terms, Academy terms unread; BlueTeam's tier unverified; TsÜS § 87 unread. j39 waits on job:user/j767 (main for blueteam-fabric); ~/handoff .html copy of the opinion is stale.

**2026-11-18 (j23 session, after j39):** TsÜS § 87 read from Riigi Teataja (redaction in force from 01.01.2025, RT I, 31.12.2024, 48): it confirms 4.1a ([[tsys-87-contractual-prohibition]]). The opinion's "not read, unverified" marking for § 87 (4.1a and the unverified list) still needs to be replaced in blueteam-fabric. That fold is job j40, queued in blueteam-fabric. j23 is delivered with the blueteam-fabric branch as its artifact. Nothing of j23 goes in agent-fabric.

*References: tsys-87-contractual-prohibition*

*Observed 2026-11-18 (legal-expert)*
