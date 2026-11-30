---
role: "python-dev"
class: solution
topic: "drain-defects-j176"
description: "j176 #682 — retire a re-homed role's project copy, bare agent-fabric anchor rewrite, scalar/split_inline_list; review-round and CI traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6bdba46d7cb677d7
---

## j176 #682 — retire a re-homed role's project copy, bare agent-fabric anchor rewrite, scalar/split_inline_list; review-round and CI traps

#682 (branch develop-qzapp/python-dev-03/feat/j176-drain-defects-one-pr-re-homed): `retires_rehomed_copy` / `retire_rehomed_copies` (assembler/intake.py) remove the fabric-coordinator project dir when the taxonomy does not bind it; they run after the crossref refusal loop in assemble.py and decide on `run.per_role` only (a co-owned claim is under shared/). `prefix_fabric_anchors` (anchorkeep.py) rewrites a bare `agent-fabric/<path>` to `agent-fabric:<path>` and says so under ANCHORS REWRITTEN. scalar() keeps a quote-ended non-YAML value as written; split_inline_list opens a quote only at an item start.

**Why:** the full suite caught what the focused suites did not: a generic-file lint refuses a managed project's name in a comment (no `InterWeave`/`herdr` in tools/ or tests/ comments). Editing the tree while `tests/run.sh` runs voids its verdict (rerun on the committed head). A re-review brief that names `previous_findings` is refused: the chain's last posted review is read itself.

**How to apply:** a wording-only finding on a contract text restarts the review on the new head; carry a named P3 with `--defer "<head8>:F<n>"` instead of chasing a third round. Open at the end: F12 (`hold_back` runs before `note_unbound_owners`, so a held co-owned slice recreates the retired dir; pre-existing order). CI `platform-smoke (debian, 2)` once failed on test_control_agentd's resident state-channel read (unrelated, rerun with `gh run rerun <id> --failed`).

**Merged:** #682 merged 2026-11-22 on head 27fd5f07 (1 work, 5 fix); armed with `--defer "27fd5f07:F12"` after the coordinator's REQUEST asked for it (it called the review "clean" while F12 was open: read the gate, not the message). A second REQUEST for the same arm queues a new job (j177): close it with the same merged-PR and reply artifacts, `fabric-jobs done <id> <owner/repo>#<n> reply:<id>` (a bare `pr:N` is refused), and `switch` still wants a memory change.

*Anchors: `tools/fabric/assembler/intake.py::retire_rehomed_copies`, `tools/fabric/assembler/anchorkeep.py::prefix_fabric_anchors`*

*Observed 2026-11-22 (python-dev)*
