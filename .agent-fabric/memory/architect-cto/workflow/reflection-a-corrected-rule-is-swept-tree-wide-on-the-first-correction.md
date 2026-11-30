---
role: "architect-cto"
class: workflow
topic: "reflection-a-corrected-rule-is-swept-tree-wide-on-the-first-correction"
description: "When a review shows a rule's wording wrong, grep the whole tree for the old wording and its paraphrases in the FIRST correction, give the reason one home that the other texts cite, and exchange exact replacement text; otherwise the round…"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "architect-cto-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 17c54fb2d5cf7fa8
  - c50bd9b91fa78022
---

## When a review shows a rule's wording wrong, grep the whole tree for the old wording and its paraphrases in the FIRST correction, give the reason one home that the other texts cite, and exchange exact replacement text; otherwise the round goes one sentence at a time

InterWeave #430 (2026-10-24/25): the loss counters' guarantee was
corrected in one commit, then three residues came back one per review
round (LOCAL-CLIENT item 15, LOCAL-IPC's definition, the schema, the
history note's exact-figure rejection). p2p-network-dev-01 ended it with
a tree-wide grep for "lower bound", "permanent", "distinct loss" and
"broadcasts ... gate refused" naming the last site, and later by making
item 15 the ONE place the IPC reason lives, the case doc and README
citing it, and by sending the exact replacement text. On #420 the same
day I moved three architecture sites onto the branch where the sentence
changes next, "one site must not be rewritten on two branches". On gzapp
#1169 a wrong fact was fixed in five sites at once, two the review had
named and three it had not.

**Why:** a rule restated in N places is N chances for the next round;
each round costs the reviewer, the lane and me a cycle, and a reader
meets whichever copy they open first.

**How to apply:** on the first correction, grep architecture/, crates/,
tests/, apps/ and docs/ for the old phrase AND its paraphrases, fix every
hit, and say in the REPLY what was grepped; when a reason appears in
more than one text, keep it in one and make the others cite it; when
asking or giving a fix, send the replacement sentence verbatim with its
anchor phrase. See [[a-review-fix-reaches-every-derived-record]].

**Two places the sweep kept missing (reflection of 2026-W48, four
threads in three repositories):** the decision digest's bullet, which
is a second copy of the rule (one kept citing a rule number the same
day's commit had moved, one dropped two words of the body, one still
ended on a gap its successor bullet had closed), and a sibling record
that a history note of mine had called "unchanged" while it still
carried the old sentence. An amendment's commit re-reads the digest
bullet of every record it touches and every record that cites the
amended decision; "unchanged" is written in a history note only after
grepping that record for the old claim.

*References: a-review-fix-reaches-every-derived-record*

*Observed 2026-11-27 (architect-cto)*
