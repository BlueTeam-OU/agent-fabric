---
role: "fabric-coordinator"
class: solution
topic: "stored-id-alias-sweep-writers"
description: "aliasing a stored id (a project's renamed_from): the readers that take it as input are half the work; the ones that stamp, report or write it back from a binding are where review found the rest"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 126faaca184e5d99
---

## aliasing a stored id (a project's renamed_from): the readers that take it as input are half the work; the ones that stamp, report or write it back from a binding are where review found the rest

j1264 (2026-12-04, agent-fabric #779) renamed the deck's project id from herdr to
agent-fabric-fleetdeck. It added `renamed_from` plus a resolver (python-dev-02 j206), and
every command that takes an id was routed through it. Review then took 7 rounds and 18
findings.

The misses were not the readers that take an id as input. They were the places that carry
a stored id along:
- the drain's raw row filter (memory_use);
- memory_check's origin and anchor matching;
- the agent's binding, read by identity, the memory server stamp, gzmsg.whoami (both
  paths), control/sessions (agentd's 2 s state tick), the session-start write-back (which
  must resolve the value read under the lock, or it races a rebind), and role's deactivate
  row and binding write.

Each needed a guard that keeps the id when the resolver cannot answer: an older
identity.py mid-rollout, a malformed registry, SystemExit.

identity re-executes workingcopy.py on every call, so a module-level `sys.path.insert`
there leaked one entry per agentd tick until it was made idempotent.

**How to apply:** for the next alias of a stored value, grep every writer and stamper of
the raw field (`binding.project`, `bound_project`, row `project`), not only the `--project`
readers. Give each one a guarded resolve and a test that fails on its revert.

A commit in another repository's worktree is refused by the job-copy guard (ADR-037 rule
3). The deck's `.agent-fabric` follow-up became its own job, j1267.

*Anchors: `tools/fabric/workingcopy.py::def canonical_project`, `runtime/identity.py::def current_project`*

*Observed 2026-12-04 (fabric-coordinator)*
