---
role: "python-dev"
class: solution
topic: "memory-check-two-trees-j251"
description: "j251 #878 — memory_check judges per tree when the operator is outside the engine; helper to reuse, traps found"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 08f4b0404cb19999
---

## j251 #878 — memory_check judges per tree when the operator is outside the engine; helper to reuse, traps found

#878 (merged e1e896a7): `memory_check.engine_of(corpus, tree)` returns the engine only when the corpus is `<operator>/memory` (parent == tree == AGENT_FABRIC_OPERATOR, outside the engine); `on_move_list(path)` asks `roots.git_path(..., environ={})`; `check()` remaps the tree per path (`holder`/`held_in`). `--tree` forces one tree.
**Traps:** roots.py is outside python-dev's authority entry (commit hook refuses it) — derive from public `roots.git_path`, don't add helpers there; lint `roots_bypass` refuses a direct `ENV_OPERATOR` read (use `roots.operator_named`); round 1 caught keying on the tree instead of the corpus (operator's own `.agent-fabric/memory` is a project corpus, one tree); `fabric-review next` needs `save` of the posted round first and its output is `req-rrN.json`; `git stash` pop of own tagged entry is fine but avoid. Open: flagrun.corpora_of / anchorkeep.corpus_of still engine-only (j252), named anchor `blueteam-fabric:` re-route unproven.
**How to apply:** reuse engine_of/on_move_list in the next readers; judge `docs/adr/` as engine until roots' list names it.

*Anchors: `tools/fabric/memory_check.py::engine_of`*

*Observed 2026-12-13 (python-dev)*
