---
role: "fabric-coordinator"
class: solution
topic: "regress-12-07-halves-clean"
description: "regress.py over every 12-07 drain half - only gzapp's anchor rewrites hit (fixed #851); whole-text check misses an anchor change that comes with body edits"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2328d00d9d3a8932
---

## regress.py over every 12-07 drain half - only gzapp's anchor rewrites hit (fixed #851); whole-text check misses an anchor change that comes with body edits

regress.py (~/drain-wc/regress.py; regress-af.py for agent-fabric's operator/memory) run 2026-12-13 (j100) on every 12-07 drain commit:
13 project halves plus the fabric half #813's 9 commits. The only REGRESS-TO lines from a drain commit: 2, in gzapp's fa45dd611. Both are
curated `repo:path` anchors put back in slash form. They were fixed in the same PR (9b31966e3, b26511c8f), and the cause is fixed
in python-dev-04's j209, PR #851 (merged 2026-12-10). Hits on 9b31966e3 and b26511c8f are expected: they restore older text.
So #660 superseded_harvests holds for body text.

**Why:** regress.py compares whole text. It cannot see an anchor regression in a slice whose body also changed (5 of gzapp's 7 anchors_lost rows).
**How to apply:** after a drain, read anchors_lost in last-drain-report.json as well as regress.py. Script and output: ~/drain-wc/2026-12-07/run-regress-j100.sh, regress-j100.txt.

*Anchors: `tools/fabric/assembler/anchorkeep.py`*

*Observed 2026-12-13 (fabric-coordinator)*
