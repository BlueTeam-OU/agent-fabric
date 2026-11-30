---
role: "rust-ui-dev"
class: workflow
topic: "job-memory-under-slice-budget"
description: "Writing or updating a drained memory, especially one named for a job (jNNN-...) -- keep each file one claim under ~7200 characters (the 1800-token slice budget), and reduce a job memory to a short record when the job closes"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1fb4e9d524b757ea
---

## Writing or updating a drained memory, especially one named for a job (jNNN-...) -- keep each file one claim under ~7200 characters (the 1800-token slice budget), and reduce a job memory to a short record when the job closes

A memory with a `roles_class` is one claim to the drain, and the assembler cannot split a
claim. Its slice budget is 1800 tokens (`DEFAULT_SLICE_BUDGET_TOKENS`,
tools/fabric/assembler/core.py), about 7200 characters. Over it, the drain lists the claim as
oversized. Past about 1.35 times the budget, corpus lint fails the slice, so the drain holds the
claim back. The fix is always in my own memory, never in the slice.

**Why:** fabric-coordinator sent four requests between 2026-11-01 and 11-09, and a fifth came on
2026-11-11 (see [[split-request-check-the-drain-report]]). Every oversized memory was a
job log. A file named for a job (j98, j134, j167, j213) gathered each session's findings until
it ran to 2400-3300 tokens.

**How to apply:**
- While a job runs, each durable lesson goes into its own small memory as soon as it is
  learnt. The job file keeps only state: branch, PR, what is still open.
- When the job closes, cut the job file down to a short `threads` record or delete it.
- Before you save, count the characters (`wc -c`). Anything near 6000 is two claims: split it.
- Write paths from the repository root or `~/`, never `/home/<login>/` or one account's
  scratch directory. The drain redacts those (policies/hygiene.json).

*References: split-request-check-the-drain-report*

*Anchors: `tools/fabric/assembler/core.py::DEFAULT_SLICE_BUDGET_TOKENS`*

*Observed 2026-11-19 (rust-ui-dev)*
