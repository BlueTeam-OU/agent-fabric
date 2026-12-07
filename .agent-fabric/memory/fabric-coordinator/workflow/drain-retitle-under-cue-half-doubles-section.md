---
role: "fabric-coordinator"
class: workflow
topic: "drain-retitle-under-cue-half-doubles-section"
description: "An author who rewrites one memory under a new title that shares no more than half its cue tokens gets a second section beside the old one, not a retitle; the fix is the author's merge_target"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - aa07567ba6b7f6b9
---

## An author who rewrites one memory under a new title that shares no more than half its cue tokens gets a second section beside the old one, not a retitle; the fix is the author's merge_target

In the blueteam.ee half of the 2026-11-29 drain (j1174, BlueTeam-OU/blueteam.ee#19), brand-comms-01 rewrote its memory
`privacy-notice-page-held`: the title went from "... held on the date, two links, and two owner checks" to "... published
at 40a655a, ... nothing left to fill". There was no `merge_target`. The two headings share 8 of 21 cue tokens. ADR-050
rule 11 (`shares_cue`) needs more than half, so the assembler read the new title as a new section. The slice now holds a
"held" section and a "published" section side by side. The description and the INDEX line follow the new one. Lint is
clean, and regress.py says nothing.

**Why:** the assembler did what its rule says; the rule exists so that an unrelated new heading on the same topic is never
read as a retitle. Correcting this is the author's job, not the drain's.
**How to apply:** in every project half, check each `threads`/`solution` slice that the range changes for a second `## `
heading that contradicts the first. Name it in the commit and the PR, and send a REQUEST to the author asking for
`merge_target: "<old heading>"` (REQUEST 01a2431e, 2026-12-04). Do not edit the slice and do not hold the bundle.
Related: [[drain-date-only-misses-crossref]], [[drain-repair-at-source-not-bundle]].

*References: drain-date-only-misses-crossref, drain-repair-at-source-not-bundle*

*Anchors: `tools/fabric/assembler/slices.py::shares_cue`, `tools/fabric/assembler/collisions.py::cue_mates`*

*Observed 2026-12-04 (fabric-coordinator)*
