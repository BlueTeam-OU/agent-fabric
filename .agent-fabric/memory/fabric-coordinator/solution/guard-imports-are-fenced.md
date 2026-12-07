---
role: "fabric-coordinator"
class: solution
topic: "guard-imports-are-fenced"
description: what a guard imports from tools/fabric is CONTRIBUTOR_NEVER, held by a test_lint case with a pending set (j805, j1291)
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a35ba0e82e9f0132
---

## what a guard imports from tools/fabric is CONTRIBUTOR_NEVER, held by a test_lint case with a pending set (j805, j1291)

Every tools/fabric module a guard (tools/fabric/guards/*.py) imports belongs on CONTRIBUTOR_NEVER and in the
contributor entries' `excluding`, never the supply tier: the supply tier admits only code no guard, lint or runner
loads. roots.py was fenced on 2026-12-06 (commit 1a31cf98b on #795, j805): the authority guards take authority.json's
path from roots.git_path and know the engine by roots.py (contributors.ENGINE_MARKER).

test_lint case_a_contributor_entry_never_reaches_a_definition walks the guards' imports by ast and fails on an
unfenced one, except a `pending` set: the mechanism checkers commit_hooks.py imports (agent_text, context_reads,
evidence_caps, hidden_unicode, process_spawns, roots_bypass, state_writes, transport_calls, work_writes), whose JSON
lists are fenced but whose .py is python-dev's. Deciding them is j1291; empty the set when done.

Precondition 6 (nested operator with no authority.json) is closed by carries_engine, pinned in
test_agent_fabric_dir_authority; a control stubbing carries_engine False fails both cases. Related: [[fence-exclusion-held-by-lint]].

*References: fence-exclusion-held-by-lint*

*Anchors: `tools/fabric/lint.py::"tools/fabric/roots.py"`, `tests/test_lint.py::pending = {`*

*Observed 2026-12-05 (fabric-coordinator)*
