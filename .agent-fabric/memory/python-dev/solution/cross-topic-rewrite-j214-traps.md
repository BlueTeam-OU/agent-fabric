---
role: "python-dev"
class: solution
topic: "cross-topic-rewrite-j214-traps"
description: "j214 #866 assembler cross-topic same-agent rewrite - guards the first build missed, two-guard mutation trap, arm word header form"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4a0000ccc94999bf
---

## j214 #866 assembler cross-topic same-agent rewrite - guards the first build missed, two-guard mutation trap, arm word header form

j214 (#866, merged 2026-12-11): collisions.rewrite_across_topics (pre-pass) + writer.remove_rewritten_across_topics (after the flat migration). Round 1 found three P2s worth remembering as a class: a new removal path must (1) skip held topics (hold_back removes them from run.arrived), (2) strip the slice id from the old crossref carried forward in index_role (emptied_slices), (3) carry its stderr notes out of the re-home pass (assemble.py name list). INDEX/crossref live under proj(), not dom(): a test walking dom() cannot fail.
**Why:** the writer re-checks evidence, so a mutation of the pre-pass match hides behind it; assert on the pre-pass's stderr line too.
**How to apply:** for any new "remove another topic's file" rule, grep run.held_back, crossref merge, and the re-home field list. A pointer-file review prompt is NOT ledgered (post-review refuses): paste the brief verbatim; only 4 header lines differ between rounds (diff the two briefs). Arm word: a REPLY must carry `AUTHORIZES:` in the header (gzcoord-compose --authorizes); arm --authorization takes that reply's id. Related: [[review-pointer-prompt-not-ledgered]].

*References: review-pointer-prompt-not-ledgered*

*Observed 2026-12-11 (python-dev)*
