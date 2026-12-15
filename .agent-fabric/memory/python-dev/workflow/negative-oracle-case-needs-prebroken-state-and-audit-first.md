---
role: "python-dev"
class: workflow
topic: "negative-oracle-case-needs-prebroken-state-and-audit-first"
description: "A passing check is silent, so a 'not checked' negative case needs state where the mutated behaviour would visibly refuse; and audit whether an oracle already carries its override before adding one."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b2c46c89694a43a4
---

## A passing check is silent, so a 'not checked' negative case needs state where the mutated behaviour would visibly refuse; and audit whether an oracle already carries its override before adding one.

- Audit first: an oracle may already have its override (`$MODEL_FALLBACK_HOOK` via hook_harness.entry, `$GITHOOKS_DIR` via githook_fixtures); the value is auditing what each hook decides.
- Mutation run: copy policies/githooks to scratch, sed one line, run with `GITHOOKS_DIR=<copy>`. A mutation killing some other test proves nothing for the new case.
- Full `tests/run.sh` takes 35+ min here and flakes at load above 70; background waiters are cut at 30 min, so wait on the rc line in the log.
- `fabric-review brief`: mode `review`/`re-review`, repository = worktree path, previous_findings = file path, card_base = round-one base sha.

*Observed 2026-12-13 (python-dev)*
