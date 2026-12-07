---
role: "fabric-coordinator"
class: solution
topic: "sweep-landed-merge-tree-false-negative"
description: "fabric-branches' cherry rule kept 8 of 9 landed branches; merge-tree conflicts once main edits the code later; patch-id --verbatim replaces it"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a130b9c34c65f976
---

## fabric-branches' cherry rule kept 8 of 9 landed branches; merge-tree conflicts once main edits the code later; patch-id --verbatim replaces it

#776's landed rule (ADR-022 §5 r11, A 2026-12-03) asked `git cherry` all `-`, no merge, AND `git merge-tree --write-tree base tip` == base's tree. Read back 2026-12-05 on the control-plane main checkout: 8 of 9 cherry-landed `worktree-agent-*` branches kept, merge-tree exit 1 (conflict) on each, because main changed the same code after the patch landed. The merge-tree test only existed to guard whitespace (patch-id ignores it).

Replacement (A 2026-12-05, commit 5295d31d0 on the j1190 branch): each commit's `git patch-id --verbatim` among the default branch's non-merge commits since the merge base. Measured: the default id equals an indentation-only twin, `--verbatim` does not; binary twins with different blobs stay unequal; the same hunk at another @@ offset IS equal (named residual). Code contracted to python-dev-04 (REQUEST 01a24561-40c2). Live check: docs/live-checks/2026-12-05-sweep-landed-rule-readback.md.

Lesson: a read-back that only shows the rule firing on some branches proves little. Run `git cherry` over the branches it kept as well, to catch false negatives.

*Anchors: `tools/fabric/branches.py::Landing`, `docs/adr/ADR-022-the-session-lifecycle.md::patch-id --verbatim`*

*Observed 2026-12-05 (fabric-coordinator)*
