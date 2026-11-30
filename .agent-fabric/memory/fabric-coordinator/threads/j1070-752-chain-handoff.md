---
role: "fabric-coordinator"
class: threads
topic: "j1070-752-chain-handoff"
description: "InterWeave #752 review chain: the first base already works; the blocker is review_checkpoint on a PR past GitHub's 250-commit cut (2026-11-24)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 59fd00ad274841cf
---

## InterWeave #752 review chain: the first base already works; the blocker is review_checkpoint on a PR past GitHub's 250-commit cut (2026-11-24)

The owner said on 2026-11-24 to arm p2p-network-dev-01's InterWeave#752. They arm their own PR (queue mode, architect-cto authority).

**Corrected 2026-11-24 (an earlier session got this wrong):** post_review base_refusal already takes `compare <base_branch>...<marker.head>`, which is the merge-base of main with the LINK's OWN head, not the PR's. I read it live: 00cb5b345 gives 37e348581, the fork point. The only refusal p2p observed was the ancestry check on base 8330f652c. No rule change is needed for the first base. My message 01a20da0 said otherwise; 01a20da4-925b corrected it.

**The real blocker:** #752 has 319 commits, past PR_COMMIT_LIST_CAP. review_checkpoint._checkpoint returns None when PrEvidence.commits is Incomplete, so every re-review base is refused. #698 (60c2d8d46) fixed the cut only on post_review's own membership check. The fix is with python-dev-01: REQUEST 01a20da4-1ddc, their job j272.

The plan for p2p: after j272 merges and the fleet is upgraded, a NEW review of 37e348581..00cb5b345 replaces link 1; then links 2-16 and two re-reviews, in strict order. Before that, check the held reports' card/config fingerprints, coverage of the fold paths (e286b75f8, 3f3bd9df8), gate 4c judgements (an adjudication after the chain if needed), and dismiss the three CodeQL alerts.

The lesson: read the rule's code against a live call before telling an agent what it refuses.

**Owner, 2026-11-24 (after 13:05Z): "wait for the fix".** I offered an admin merge of #752 under the owner's responsibility (`gh pr merge --admin`) and declined to write a gate-bypass script. The owner chose to wait for j272, then the normal chain and the arm. Do not re-offer the bypass.

**16:08Z: #752 MERGED; j1070 done. j1078+j1086 unblocked.** 15:44Z: #752 armed at 46041af91, merge queue position 1** (p2p REPLY 01a20e3a: 232 work, 47 fix, 43 merge; 41 reviews in 7 chains, 59 deferred by name). #700's fix read back live on this PR (link 2 accepted on base 00cb5b345). j1070 closes when #752 merges; then start j1078+j1086. #701 merged 14:43Z, distributed to all 30 accounts at dd26efd5.

*Observed 2026-11-24 (fabric-coordinator)*
