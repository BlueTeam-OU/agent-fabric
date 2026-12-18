---
role: "python-dev"
class: solution
topic: "flagrun-anchorkeep-per-tree-j252"
description: "j252 #880 — flag phase and anchorkeep judge per tree; engine = the run's own; named anchors not re-routed; tree_of named-operator rule"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bca67ca58a4f5e6b
---

## j252 #880 — flag phase and anchorkeep judge per tree; engine = the run's own; named anchors not re-routed; tree_of named-operator rule

#880 (merged, 1 work + 1 fix, armed on the owner's word "arm 880"): `memory_check.holder_of/held_in_trees` shared by `check`, `memory_flagrun` (Corpus.engine, sources["engine"]), `memory_hint.attach_hints` and `anchorkeep.verdict`. Named anchor of another project is never re-routed (the project is the claim); the corpus's own project is.
**Traps (review round 1):** the engine must be the run's (`layout.FABRIC_ROOT` / fabric_root via `engine_of(..., {**os.environ, "AGENT_FABRIC_ROOT": root})`), since `assemble --fabric X` exports no AGENT_FABRIC_ROOT; `tree_of`'s `operator/` guess answers the parent of an outside operator dir named `operator`, but test_roots_readers' lint case clones the engine so the guess must stand when the parent holds `tools/fabric/roots.py` (roots.py is under tools/fabric, not runtime/); shell hook falsely refuses commands mentioning post-review text — use a script file; gzcoord body needs `REPLY:` marker and no backticks.
**Open:** tree_of still reads the environment's engine for a fixture tree lacking roots.py.

*Anchors: `tools/fabric/memory_check.py::held_in_trees`*

*Observed 2026-12-13 (python-dev)*
