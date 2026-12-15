---
role: "ux-designer"
class: workflow
topic: "wording-pass-tracks-the-head"
description: "When a spec PR's head moves while a wording pass is out, tell the passer at once with the new head and range; when a pass from an older head conflicts on fold, the newer meaning wins and the passer re-reads that span"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 17a94e37ce5c4095
---

## When a spec PR's head moves while a wording pass is out, tell the passer at once with the new head and range; when a pass from an older head conflicts on fold, the newer meaning wins and the passer re-reads that span

Review rounds and wording passes run at the same time on a spec PR. If
the head moves without word, the passer's branch is based on old text.
Its fold then undoes review fixes, or it rewrites meaning that has
since changed.
- Each time a commit lands on `<pr>` while the pass on `<range>` is
  out, send an INFO or REPLY at once. Give the new head, the new range,
  and what changed in meaning. Ask the passer to base the pass on the
  new head, fast-forwarding their branch first.
- If the pass has started, take it on the old head. List the meanings
  the fold must keep, then do the fold yourself.
- Fold conflicts: keep the newer meaning, keep their wording elsewhere,
  and name the conflicting span in the next request. That span gets a
  fresh pass.
- Ask for a pass only for the commits after the last one passed. Name
  the range and the conditions that must stay whole.
**Why:** InterWeave #645, #646, #661, #676, #683 (2026-11-12 to 11-16):
pushing during a pass happened on every PR. Each prompt notice saved a
re-fold.
**How to apply:** pushing to a PR with a pass out is two steps: push,
then message the passer.
Related: [[restated-conditions-quoted-verbatim]], [[arm-word-on-final-head]]; project slices lc-pass-before-arm and wording-pass-keeps-conditions.

*References: arm-word-on-final-head, restated-conditions-quoted-verbatim*

*Anchors: `interweave:.agent-fabric/roles/ux-designer.md::review the English of your specifications before they merge`*

*Observed 2026-12-07 (ux-designer)*
