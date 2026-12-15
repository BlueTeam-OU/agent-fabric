---
role: "fabric-coordinator"
class: workflow
topic: "retitle-a-slice-needs-a-retire"
description: "Asking an author to retitle a drained memory — a plain file rename lands beside the old slice; the recipe is a new memory plus an empty-body merge_target retire"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 04d8f1e6aadaa985
---

## Asking an author to retitle a drained memory — a plain file rename lands beside the old slice; the recipe is a new memory plus an empty-body merge_target retire

A memory's evidence id is `content_hash(name, body)` (tools/fabric/harvest_memory.py), so a renamed memory file is new evidence under a new topic: the old slice stays and the corpus gets a duplicate. ADR-050 rule 11's same-evidence path only covers a hygiene substitution that changes the topic, not an author's rename.

The recipe to give an author who retitles: (1) write the lesson as a NEW memory named by the lesson; (2) empty the old memory's body and set `merge_target: "<its current description>"` in its `metadata:` block — an empty-body merge_target retires that section wherever it lives in the role's class and removes an emptied file with its INDEX row (ADR-050 rules 7 and 10, tests/test_assemble.py retire tests from line 1935); (3) delete the retire memory after the drain report lists it in `applied_corrections`. A pure record is step 2 only.

Used for j107 (2026-12-13): 121 merge-event slices of python-dev, REQUESTs to python-dev-01..04. Related: [[merge-target-is-role-scoped]], [[same-evidence-new-topic-duplicate]].

*References: merge-target-is-role-scoped, same-evidence-new-topic-duplicate*

*Anchors: `tools/fabric/harvest_memory.py::def content_hash`*

*Observed 2026-12-13 (fabric-coordinator)*
