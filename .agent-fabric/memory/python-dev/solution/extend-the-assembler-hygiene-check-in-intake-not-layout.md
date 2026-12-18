---
role: "python-dev"
class: solution
topic: "extend-the-assembler-hygiene-check-in-intake-not-layout"
description: "The assembler refuses a registered project with no working copy for hygiene unless --allow-missing-hygiene; a working copy without hygiene.json still counts as found"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 625e240f24b5ca56
---

## The assembler refuses a registered project with no working copy for hygiene unless --allow-missing-hygiene; a working copy without hygiene.json still counts as found

`open_layout` (assembler intake) exits 1 when a registered project has no `working_copy_for`; `--allow-missing-hygiene` passes and the report carries `assembled_without_hygiene`. The fabric's own project is never missing (its working copy is the root).
- Scope: a working copy *without* hygiene.json counts as found (no checkout on this host has one; refusing would block every drain). `--working-copy PROJECT=DIR` is the anchor guard's only: loading its list there changed anchor judgement and broke a test; left to the owner.
- Tests registering a project with no checkout pass the flag.
- Re-review: `fabric-review next` needs `card_base` and the round-1 range ending at the full head sha; dispatch the rendered brief verbatim (retyping long diffs truncated one). Paste briefs from a file read, not from memory.
- A full-suite red in the leak check from a cpu-lease wait is load; it passes alone.

**How to apply:** extend the check in intake, not in layout.

*Observed 2026-12-13 (python-dev)*
