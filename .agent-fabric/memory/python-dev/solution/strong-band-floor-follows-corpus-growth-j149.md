---
role: "python-dev"
class: solution
topic: "strong-band-floor-follows-corpus-growth-j149"
description: "memory_index STRONG_SCORE was calibrated on 330 sections; a bigger corpus lifts off-topic scores, so a claim of nothing can band strong"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b2dd3beb0978d144
---

## memory_index STRONG_SCORE was calibrated on 330 sections; a bigger corpus lifts off-topic scores, so a claim of nothing can band strong

j149 (commit 19a1bc55, PR #660): after the 2026-11-17 drain (1956 sections) the query "lease held by another process fabric-lease" banded strong on a process-lifetime section (score 12.9, coverage 0.83, over STRONG_SCORE 12.0): common words only (process x20). Floor raised to 15.0, the lowest right-slice score measured (15.6); the set's right slices score 16.6-48.3.

**Why:** BM25 scores of off-topic matches rise with the corpus, so a floor set on a small corpus erodes. tests/test_memory_expected_hits.py runs on the branch's own committed corpus, so it can pass on main and fail on a branch carrying a later drain: the pin has to be a corpus-free band() case in tests/test_memory_mcp.py.

**How to apply:** when a claim of nothing bands strong, print score/coverage/margin per hit first (Index.find), compare with the lowest expected hit in the fixture, move the floor, and re-run test_memory_mcp, test_memory_expand and the expected-hits test. Mutate the floor back to prove the pin; clear pycache.

*Anchors: `tools/fabric/memory_index.py::STRONG_SCORE`, `tests/test_memory_mcp.py::band`*

*Observed 2026-11-18 (python-dev)*
