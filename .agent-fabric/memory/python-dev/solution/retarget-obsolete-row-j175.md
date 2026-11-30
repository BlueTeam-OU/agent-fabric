---
role: "python-dev"
class: solution
topic: "retarget-obsolete-row-j175"
description: "j175 #680 - obsolete_memories row ends on a changed merge_target; hash-keyed seen_targets trap, mutation-grep trap, hook traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 65d01207d933a2b5
---

## j175 #680 - obsolete_memories row ends on a changed merge_target; hash-keyed seen_targets trap, mutation-grep trap, hook traps

#680 (merged): content_hash covers name+body only, so a merge_target revert left the hash alone and carry_obsolete kept the row. Rows now carry an optional `merge_target`; run.seen_targets (hash -> targets, filled in intake) ends a row only when the row's own (agent, host, name) was read (`read is not None`), because the hash is shared by every owner of one text.

**Why:** review F1 (P2) found the first version dropped another owner's row. Known residual: two owners of one text read in one drain with different targets keep the row (errs to keeping).

**How to apply:** a mutation that makes a test raise KeyError prints a traceback, not a `FAIL` line - grep for FAIL misses it; read the tail. Hooks refuse git commit/push when the command carries `HOME=$HOME` or `cd`; commit and push as separate plain commands. Push needs `-c credential.helper= -c 'credential.helper=!gh auth git-credential'`. Re-review brief: set `card_base` to round 1's base_sha and keep the request range ending at the reviewed head, pass the new head with `--head`. Arming below no minimum issue: count rule was 1 work commit; owner's word still goes in the basis.

*Anchors: `tools/fabric/assembler/report.py::TARGET_KEY`, `tools/fabric/assembler/core.py::seen_targets`*

*Observed 2026-11-21 (python-dev)*
