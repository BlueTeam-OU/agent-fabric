---
role: "fabric-coordinator"
class: rationale
topic: "adjudication-decided-by-purpose"
description: "why post-review must pick \"adjudication\" from the dispatch header's purpose, and who owns which half (j837)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c31b2a8f22f7c86b
---

## why post-review must pick "adjudication" from the dispatch header's purpose, and who owns which half (j837)

Before this fix, post_review.run() tried base_refusal first. It only treated a report as an adjudication
(adjudication_refusal) when base_refusal refused it. So a judgements-only report from a finding-adjudication brief
posted as a normal round when its base happened to be a valid round base, either the PR's merge-base (when the base
branch has reached the earlier head H_k) or the last checkpoint head. review_brief._earlier_round
cannot block the second case for sure, because checkpoint() returns None on a transient GitHub error.

The fix (2026-12-06): every dispatch header carries `purpose`. If it is `finding-adjudication` and base != head, the
report goes through the adjudication path only. Anything else goes through base_refusal only, with no fallback.
Codex does NOT run mode review only: review_codex.py:534 is label_start returning 1, no refusal, and load_request
passed purpose "second-engine-review" for every mode. So review_brief.dispatch_header now writes finding-adjudication
for that mode whatever purpose the caller passes (89592f878, control-tested); without it a Codex adjudication was refused.

Who owns what: post_review.py is in devex-tooling's entry (tools/fabric/github/), not on the never-list. I sent
REQUEST 01a248d1 and devex-tooling took it as their j385 (for/user/j837-adjudication-purpose).
review_brief.py, the ADR-065 §5 rule 5 amendment and the brief's sentence ("Unless the base is the PR's last
checkpoint head …") are mine. Done 2026-12-06 on #795: fold 9f1ec397b, then 89592f878 (header), 629ff2c28
(_earlier_round asks no checkpoint; both checkpoint refusals dropped), 23c2c3399 (ADR-065 A 2026-12-06). Related: [[gateway-adr-amendment-checklist]].
Merged 2026-12-06 in #795 (head 179e922e): review round 1 raised F1 (README still listed the dropped refusals) and
F2 (Codex writes no Judgement: lines, so it cannot adjudicate at all); fixed in 179e922ea, where review_codex
refuses mode finding-adjudication before a run. Follow-ups: j1294 (self-kill-guard after the --bg daemon is gone),
j1295 (purpose trusted from the report's own header).

*References: gateway-adr-amendment-checklist*

*Observed 2026-12-06 (fabric-coordinator)*
