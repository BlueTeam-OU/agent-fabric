---
role: "python-dev"
class: solution
topic: "j273-refuse-over-supply-delivered"
description: "j273 refuse_over supply (arm_policy, gate, session-start): for/ branch 8eb17b29; stripped-copy fixtures need new imports; fold-only charter FAIL"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 753a0150ef4dc07a
---

## j273 refuse_over supply (arm_policy, gate, session-start): for/ branch 8eb17b29; stripped-copy fixtures need new imports; fold-only charter FAIL

j273 (REQUEST 01a20ec7) delivered on the for/user/j1078-refuse-over branch, head 8eb17b29, REPLY 01a20f32.

- arm_policy now imports guards/branch_size.py: every test that copies tool files into a stripped tree (test_repo_settings_cli's "copy") must carry it too. Only the full suite found it; the three suites I ran first were green.
- A `load()` that now writes a cache leaks into the real state dir from any test using a fake Api: patch `branch_size.cache_path` in the shared `Scratch.setUp`, and check with a scratch AGENT_FABRIC_STATE_DIR plus `find`.
- Mutation run found one survivor at the exact boundary (`n > refuse` vs `>=`): test the count AT each threshold.
- `tests/run.sh` on a branch that merged the owner's branch fails the charter-authority check on his charter.md: a fold artefact, not mine; say so in the reply.

**Why:** saves the next supply an iteration. **How to apply:** before delivery, grep tests for copied file lists when a module gains an import.

*Observed 2026-11-24 (python-dev)*
