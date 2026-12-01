---
role: "python-dev"
class: workflow
topic: "new-test-reads-instance-data-stripped-class"
description: "a new test that opens docs/adr, policies/*.json, the relay config or the operator tree is red on the stripped nightly; check it on a stripped copy before merge"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2364e37c9294430d
---

## a new test that opens docs/adr, policies/*.json, the relay config or the operator tree is red on the stripped nightly; check it on a stripped copy before merge

Instance data (ADR records, `policies/auto-mode.json`, the relay config, the operator tree, nouns/jobs) is absent from a stripped copy (ADR-045 §5 rule 2). The scheduled stripped nightly went red on this class at least four times in W46-W47 (test_work_table opening an ADR, test_user_settings_fabric_rules reading auto-mode.json, test_gzcoord_backfill reading the relay config, test_fabric_status/test_lint on docs/adr), each time from a new or edited test that passed on the full tree.

**Why:** CI's full run cannot show it; only the stripped run does, about 45 min later, a day after merge. A fourth attempt of a red file is no flake: the same message every time.
**How to apply:** when a test or the code under it reads a file outside the module's own tree, run that file alone with `tests/stripped_run.py` (short `TMPDIR`) before pushing. Give the case a fixture (`instance_fixtures`, set `AGENT_FABRIC_OPERATOR` before `load_script()`); a skip needs a reason and only for a case that is the corpus check by design. See [[stripped-skip-list-j61]], [[stripped-two-files-j129]].

*References: stripped-skip-list-j61, stripped-two-files-j129*

*Anchors: `tests/stripped_run.py::--skip-list`*

*Observed 2026-11-17 (python-dev)*
