---
role: "fabric-coordinator"
class: solution
topic: "lint-child-names-its-operator-git"
description: "after step D, a test that runs lint over an operator tree other than the login's clone must export AGENT_FABRIC_OPERATOR_GIT=<that tree> (REF HEAD), or lint's arm.json history rule reports \"cannot be compared\""
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e5c103a6060db5ac
---

## after step D, a test that runs lint over an operator tree other than the login's clone must export AGENT_FABRIC_OPERATOR_GIT=<that tree> (REF HEAD), or lint's arm.json history rule reports "cannot be compared"

Since ADR-045 step D (agent-fabric #890), `lint._operator_base` reads the operator repository from
AGENT_FABRIC_OPERATOR_GIT/_REF only (never AGENT_FABRIC_OPERATOR); unset, it falls back to the login's
clone `~/projects/blueteam-fabric`. A lint child whose AGENT_FABRIC_OPERATOR names any other tree (a CI
checkout, a temp clone) then gets the #870 F2 finding "arm.json history cannot be compared: the operator
tree read (...) is no checkout of the operator repository ...". On a login whose clone IS the operator the
suite stays green, so the break shows only in blueteam-fabric's operator-checks CI.

Fix shape (agent-fabric #894, tests/test_roots_readers.py; also test_managed_settings.py): each child gets
`AGENT_FABRIC_OPERATOR_GIT=<tree>` and `AGENT_FABRIC_OPERATOR_REF=HEAD` (a clone of a CI checkout keeps no
origin/main). Reproduce locally by cloning the operator outside ~/projects and pointing
AGENT_FABRIC_OPERATOR at it. blueteam-fabric has no engine-ref, so its operator-checks takes agent-fabric
main: a merged engine fix needs only a re-run there, no fleet upgrade.

*Anchors: `tools/fabric/lint.py::_operator_base`, `tests/test_roots_readers.py::AGENT_FABRIC_OPERATOR_REF`*

*Observed 2026-12-14 (fabric-coordinator)*
