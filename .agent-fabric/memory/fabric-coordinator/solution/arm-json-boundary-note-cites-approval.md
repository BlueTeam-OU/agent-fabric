---
role: "fabric-coordinator"
class: solution
topic: "arm-json-boundary-note-cites-approval"
description: "an arm.json boundary.changes note needs a PR #N, message id or relay seq; job ids alone fail corpus lint"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3f727baf6fe1ddc7
---

## an arm.json boundary.changes note needs a PR #N, message id or relay seq; job ids alone fail corpus lint

Corpus lint refuses an `arm.json` `boundary.changes` entry whose note cites
only job ids ("(j1295, j246)"): it wants an approval — a PR `#N`, a message
id or a relay seq. My supply 280ceaf13 to #846 had that problem, and it turned
platform-smoke and ci-ok red. The fix was f2ffef762, "(#846, j1295)" (j1415).

**Why:** the boundary guard reads the note as the record of who approved a
widening of the closure.
**How to apply:** when you add a boundary.changes entry, cite the PR that
carries it. Run `lint.py --no-siblings` before you hand the supply over.

*Anchors: `operator/projects/agent-fabric/integration/gh/arm.json::boundary`*

*Observed 2026-12-10 (fabric-coordinator)*
