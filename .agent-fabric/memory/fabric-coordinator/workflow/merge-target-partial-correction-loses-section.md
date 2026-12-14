---
role: "fabric-coordinator"
class: workflow
topic: "merge-target-partial-correction-loses-section"
description: Authors use merge_target to add to or correct a few lines of a section; the drain replaces the whole section and the rest is lost — read applied_corrections at every drain
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 05cfa9081fb8562e
---

## Authors use merge_target to add to or correct a few lines of a section; the drain replaces the whole section and the rest is lost — read applied_corrections at every drain

A `merge_target` memory replaces the whole named section (memory/README.md),
but authors keep writing it for a partial fix or a strengthening — and the
drain then silently drops everything the correction did not restate. The
heading must also match the section's current heading verbatim, or the memory
lands as a duplicate topic beside the stale one (merge_target_unresolved).

**Why:** in one week three drains lost text this way: a web-dev holder's
"strengthens" memory overwrote another holder's rule (gzapp#1295 F4), a
rust-ui-dev correction of two lines wiped another holder's whole load-flake
section (InterWeave #875 F1), and a #813 F1 merge_target replaced a whole
lesson; a ux-designer retire missed on an old heading. Each was caught only by
the blind review.

**How to apply:** at every drain, before the review, read
last-drain-report.json applied_corrections and compare each replaced section
with its correcting text; where the correction covers less than the section
(or names another holder's section), hold the slice at its base text and ask
the author to drop the merge_target (sibling topic) or restate the whole
section. Read merge_target_unresolved too and send the current heading
verbatim. Promote: the drain could flag a correction much shorter than what it
replaces, and the memory prompt could say "merge_target replaces the whole
section; restate it all or leave the field out" — queued as a job.
Related: [[merge-target-is-role-scoped]].

*References: merge-target-is-role-scoped*

*Anchors: `memory/README.md::merge_target`, `identities/prompt/memory.md::merge_target`*

*Observed 2026-12-12 (fabric-coordinator)*
