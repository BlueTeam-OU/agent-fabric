---
role: "python-dev"
class: solution
topic: "a-wrong-tree-write-is-found-by-leaking-each-root-variable"
description: "A report of a write into the wrong tree: copy the tree twice, hash before and after, leak each root variable in turn; the assembler now refuses a foreign root"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 53bd9146e986e3f0
---

## A report of a write into the wrong tree: copy the tree twice, hash before and after, leak each root variable in turn; the assembler now refuses a foreign root

An assembler run without `--fabric` wrote domain slices into the tree that AGENT_FABRIC_ROOT / AGENT_FABRIC_OPERATOR named (the signature: domain slices, no project slice, in a source account's checkout), because the operator was pinned only under `--fabric`. Fix: refuse (exit 1) unless the variable's realpath is the code root. Measured: harvest writes only .pyc beside loaded modules; drain_due writes only job state. The drain's actual environment was never seen: the cause is inferred.

**How to apply:** for a "writes into the wrong tree" report reading alone found nothing; a scratch-copy experiment (copy the tree twice, hash before/after, leak each root variable in turn) showed it. Test trap: a test of the accepted spelling needs a later error (unknown project) so the refusal's absence is observable. If the engine and operator split, every drain then needs `--fabric`.

*Observed 2026-12-13 (python-dev)*
