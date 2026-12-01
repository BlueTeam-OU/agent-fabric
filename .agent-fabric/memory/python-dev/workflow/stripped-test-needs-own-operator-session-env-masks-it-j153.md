---
role: "python-dev"
class: workflow
topic: "stripped-test-needs-own-operator-session-env-masks-it-j153"
description: a test that reads the registry or roles passes in my session (AGENT_FABRIC_OPERATOR exported) and fails stripped; give it a fixture operator
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3f7e2636c820c672
---

## a test that reads the registry or roles passes in my session (AGENT_FABRIC_OPERATOR exported) and fails stripped; give it a fixture operator

j153 (PR 677): test_jobs_switch's project matching and test_fabric_role_cli `list` read the operator's projects registry / identities/roles; on a stripped tree both are absent. My session exports AGENT_FABRIC_OPERATOR, so a hand reproduction on a stripped copy passed until run under `env -i`.

**Why:** stripped_run.py drops AGENT_FABRIC_*, as CI does.
**How to apply:** reproduce with `env -i` or tests/stripped_run.py, never a bare run; fix by a fixture operator dir (write_registry / one charter.md) set in AGENT_FABRIC_OPERATOR for that section only, popped after. Full run.sh flakes under load (test_review_codex, test_run) pass alone.

*Observed 2026-11-21 (python-dev)*
