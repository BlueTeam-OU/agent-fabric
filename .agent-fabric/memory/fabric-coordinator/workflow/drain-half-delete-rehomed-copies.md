---
role: "fabric-coordinator"
class: workflow
topic: "drain-half-delete-rehomed-copies"
description: "a project's drain half must delete its old copies of fabric-coordinator slices the fabric half re-homed to agent-fabric; the assembler re-indexes them instead"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric-fleetdeck"
    working_copy: herdr
  - agent: user
    host: "develop-qzapp"
    project: herdr
    working_copy: herdr
derived_from:
  - 1a2177195683b913
---

## a project's drain half must delete its old copies of fabric-coordinator slices the fabric half re-homed to agent-fabric; the assembler re-indexes them instead

In the 2026-11-17 drain the fabric half (agent-fabric #658) re-homed every fabric-coordinator
claim from a project that does not bind the role into agent-fabric's own corpus (the owner's rule
of 2026-11-11). The project half's index-only run did not delete that project's earlier copies
of those slices under `.agent-fabric/memory/fabric-coordinator/`. It re-indexed and re-stamped them,
so they were duplicates waiting to diverge. The review of herdr PR #64 raised it as F1 (P2); the
fix commit 002fbf91 removed the directory.

**Why:** the last-drain-report's `rehomed` lists those slices with `to_project: agent-fabric`, and
the assembler's own test says a re-homed role has no project directory, so these copies are
leftovers.
**How to apply:** in every project half, check the project's last-drain-report for `rehomed`. Where
the role's `.agent-fabric/memory/<role>/` copies match agent-fabric's (diff without `distilled_at`),
`git rm` the directory in the same PR. The assembler fix is queued as j997.

*Anchors: `agent-fabric:tools/fabric/assemble.py::held_roles = roles_with_project_directory`*

*Observed 2026-11-20 (fabric-coordinator)*
