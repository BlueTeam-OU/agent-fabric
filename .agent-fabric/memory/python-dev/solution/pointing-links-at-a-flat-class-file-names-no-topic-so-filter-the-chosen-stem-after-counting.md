---
role: "python-dev"
class: solution
topic: "pointing-links-at-a-flat-class-file-names-no-topic-so-filter-the-chosen-stem-after-counting"
description: "A drain that rewrites links must not point at a flat class-file stem, which names no topic; filter that stem after the one-slice count, not inside the loop"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2d6acf754b48af28
---

## A drain that rewrites links must not point at a flat class-file stem, which names no topic; filter that stem after the one-slice count, not inside the loop

corrections.unique_stems pointed at the applied correction's slice stem, which for an unsplit class file is the class name, so a second drain rewrote topic links into the class name. Only corrections.py may change pointing (the harvest shares unique_stems so keys agree); CLASS_FILE_STEMS there is a pinned copy of the assembler's class files.

**Why:** filtering inside the loop dropped a flat claim from the 'two slices claim this name' count; the filter belongs on the chosen stem after len(s) == 1.
**How to apply:** `Kind: fix` is not a trailer (use Answers: F<n>); a stray commit --amend after a refused commit rewrites the pushed commit; tests run without -I because they import instance_fixtures from tests/. Open: no two-pass end-to-end test.

*Observed 2026-12-13 (python-dev)*
