---
role: "fabric-coordinator"
class: threads
topic: "j1303-imported-history-state"
description: "ADR-045 step C signatures (j1303), 2026-12-06: guard half + records pushed on my branch; waits python-dev-04 j192 for/ hook branch to fold; then suite, PR, review; j1283 waits on it"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 17d9fe46c29e5063
---

## ADR-045 step C signatures (j1303), 2026-12-06: guard half + records pushed on my branch; waits python-dev-04 j192 for/ hook branch to fold; then suite, PR, review; j1283 waits on it

State 2026-12-06 (j1303). Branch develop-qzapp/user/feat/j1303-adr-045-step-c-signatures-signing has 2 work commits:
25dd57bdb (signing_policy `imported` shape + imported_tips, ban_unsigned_commits imported_excludes, CI path,
judged_commits(..., tips), schema, lint, tests/test_signing_policy.py cases) and 5d556c94c (ADR-057 §5 rule 10,
ADR-045 §8, move-plan step C paragraph, operator/policies/signing.json entry: tip 98c0c829 from agent-fabric 2a38b0be).

My first REQUEST 01a24ace routed the guard to python-dev-04, but tools/fabric/guards/ is CONTRIBUTOR_NEVER: re-cut by
REQUEST 01a24b7e. python-dev-04 (j192) delivers githooks_prepush wiring + tests/test_signing_imported.py on
develop-qzapp/python-dev-04/for/user/j192-imported-prepush, cut from 25dd57bdb. No PR of theirs.

Next: fold that branch unrebased, tests/run.sh green, open the PR (under the minimum of 8: one change, ask the owner's
word or bundle), blind review, arm. Then j1283 (blueteam-fabric step C push) unblocks.

**How to apply:** check a contributor's entry `excluding` and CONTRIBUTOR_NEVER before routing a guard change —
[[never-list-supply-tier]]. Side fact: j1289's live-check path is
operator/docs/live-checks/2026-12-06-fabric-h2-sshd-refuses-the-stripped-probe.md (91e412cdc on #794).

*References: never-list-supply-tier*

*Observed 2026-12-06 (fabric-coordinator)*
