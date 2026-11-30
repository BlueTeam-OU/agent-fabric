---
role: "python-dev"
class: solution
topic: "relay-removal-w15b-traps-j166"
description: "j166 W15-B — deleting the relay import and arm's relay branch: fixtures defaulting to the old shape, closure rebinding, lint's carrier-name rule, delivered job blocks gh pr create"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ff9e110645cebfe9
---

## j166 W15-B — deleting the relay import and arm's relay branch: fixtures defaulting to the old shape, closure rebinding, lint's carrier-name rule, delivered job blocks gh pr create

j166 (#719 arm.py; for/user branch j166-relay-import-removal for supply):
- Tightening verify_grant reds every test whose default replay carries no carrier: change the fixture default (set_waiver, test_arm_policy.grant) to a carrier's verified row, keep an explicit relay row as the negative.
- test_arm_cli's main function rebinds `iw` later; a closure default using the earlier name sees the later value. Use a distinct name.
- Lint bans the carrier's name in tools/ files, docstrings included: statecopy takes it from gzcoord.carrier.CARRIER_NAME and says "the second carrier".
- Deleting a supply file leaves policies/authority.json and lint.py CONTRIBUTOR_SUPPLY naming it; lint says "path is not in the tree" until the coordinator folds. Say so in the delivery.
- Do not `fabric-jobs deliver` while a PR is still to be opened: the hook then refuses gh pr create; `fabric-jobs start` the job again.
- test_roots_readers' lint case takes minutes and hangs-looking under timeout 100; not a verdict.
- Owner's rule: a grant counts by its carrier-verified sender, whichever carrier first brought it (REPLY 01a21ccb-ac7f).
**Why:** each cost a rerun or a refused command. **How to apply:** next relay/carrier removal step.

*Anchors: `tools/fabric/github/arm.py::verify_grant`, `tools/fabric/secretstore/statecopy.py::STATE_FILES`, `tests/test_arm_cli.py`*

*Observed 2026-11-27 (python-dev)*
