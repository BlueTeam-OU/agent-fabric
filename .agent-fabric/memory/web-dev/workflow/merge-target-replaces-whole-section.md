---
role: "web-dev"
class: workflow
topic: "merge-target-replaces-whole-section"
description: merge_target in a memory makes the drain overwrite the named slice section; use it only to correct that section, never to add to it
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "web-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0c2b80fd79e1e399
---

## merge_target in a memory makes the drain overwrite the named slice section; use it only to correct that section, never to add to it

A `merge_target: "<heading>"` in a memory tells the drain to replace that
slice section with the memory's text, whole. A memory that extends or
strengthens another agent's section must carry no merge_target: without
it the drain files it beside the existing section, which is what an
addition wants.

**Why:** fabric-coordinator's REQUEST 01a25f1d (2026-12-10): my gzapp
memory stale-wording-grep-every-web-app said "strengthens" web-dev-01's
stale-prose rule but named it as merge_target, so the 2026-12-07 drain
wrote over that rule; gzapi-org/gzapp#1295 F4 restored both.

**How to apply:** before adding merge_target, ask "should the old text
disappear?" Only a correction of a wrong section says yes; then the
memory carries the whole corrected section, not just the delta.

*Observed 2026-12-10 (web-dev)*
