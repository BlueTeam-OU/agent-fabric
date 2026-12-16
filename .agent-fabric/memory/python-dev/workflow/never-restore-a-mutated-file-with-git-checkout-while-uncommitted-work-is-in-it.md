---
role: "python-dev"
class: workflow
topic: "never-restore-a-mutated-file-with-git-checkout-while-uncommitted-work-is-in-it"
description: Commit before planting mutations, or undo a mutation by reverse edit, because git checkout of the file also wipes uncommitted edits in it
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2e468a8293fec9fa
---

## Commit before planting mutations, or undo a mutation by reverse edit, because git checkout of the file also wipes uncommitted edits in it

A mutation run ended with git checkout on the file and wiped an uncommitted docs edit in the same file; the second review round caught it as 'not fixed'.

**Why:** checkout restores the whole file.
**How to apply:** compose derives its project from a given repository through the jobs' registered projects and checks an explicit --project against it; a launcher file that sits on the security boundary arms below the minimum only with the owner's typed words in the basis. The hook refuses cd chained before fabric-pr (cd in its own call); post-review is the bare command and the reviewer's report is posted as returned, never condensed.

*Observed 2026-12-13 (python-dev)*
