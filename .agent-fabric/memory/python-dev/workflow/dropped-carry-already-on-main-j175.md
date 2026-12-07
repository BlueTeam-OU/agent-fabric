---
role: "python-dev"
class: workflow
topic: "dropped-carry-already-on-main-j175"
description: "j175 REQUEST (carry an owner's key@evidence drop) was already on main via #750; check git log -S before building"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d68ee35809466bcb
---

## j175 REQUEST (carry an owner's key@evidence drop) was already on main via #750; check git log -S before building

j175: the requested carry of dropped key@evidence (report `dropped_collisions`, rule `carried-drop`) had landed in c0feb1b12/30c73e5f9 (#750, another python-dev's job) before my session started. I verified with `git log -S dropped_collisions`, ran tests/test_assemble_passes.py (38 pass), replied to the requester and closed `done "#750"`.
**Why:** a queued REQUEST can predate a merged fix, as in [[reported-bug-may-be-fixed-on-main-undistributed]].
**How to apply:** grep main's history for the contract's names first; the one gap left (literal "dropped <date>" line) was asked back, not built.

*References: reported-bug-may-be-fixed-on-main-undistributed*

*Observed 2026-12-01 (python-dev)*
