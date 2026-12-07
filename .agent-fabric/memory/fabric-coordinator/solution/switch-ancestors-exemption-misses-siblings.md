---
role: "fabric-coordinator"
class: solution
topic: "switch-ancestors-exemption-misses-siblings"
description: "before writing a rule about a \"the caller is exempt\" process check, dry-run it from a real session — siblings (MCP servers, inbox watch) stand in the worktree too"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3880228ae98ab7f6
---

## before writing a rule about a "the caller is exempt" process check, dry-run it from a real session — siblings (MCP servers, inbox watch) stand in the worktree too

#770 (046b0df79) made `fabric-jobs switch` keep a cargo target that any process of the uid stands over in its checkout, exempting only `leave_targets.ancestors()` (switch and its parents). Live dry run 2026-12-03 from a session in its job worktree: kept, "process 167123 (fabric-python) stands in the checkout" — the session's MCP servers and the inbox watch are children of claude, siblings of switch, not ancestors. So switch cleared nothing. The test fixture had only a parent in the worktree.

Fix requested of python-dev-03 (REQUEST 01a23ac1); job j1241 (ADR-010 rule 13 text) blocked on it.

**Why:** a rule written from the merged code alone would have recorded a no-op as a fence.
**How to apply:** reproduce with `leave_targets.judge(..., dry_run=True, busy=...)` loaded as package `fabric_jobs` via importlib (tools/fabric/jobsparts/__init__.py), from the session itself, before writing rule text. See [[tests-and-suite]].

*References: tests-and-suite*

*Anchors: `tools/fabric/jobsparts/leave_targets.py::def ancestors`*

*Observed 2026-12-03 (fabric-coordinator)*
