---
role: "python-dev"
class: solution
topic: "carrier-name-banned-in-generic-files-and-server-stop-shutdown"
description: "j141 #639 — lint bans the carrier's name outside gzcoord/carrier, tests, README; Server.stop must shutdown() to wake accept; unused import slips past a host without ruff"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 76646c4dba908997
---

## j141 #639 — lint bans the carrier's name outside gzcoord/carrier, tests, README; Server.stop must shutdown() to wake accept; unused import slips past a host without ruff

j141 (#639, control_carrier takes the second carrier alone) traps:

- Lint's project-name rule fails any generic file (control/, tools/) that spells the carrier's name, in a constant, comment or message. Take it from `gzcoord.carrier.CARRIER_NAME` (`control/carrier_cfg.py` `SECOND_ONLY`) and phrase text as "the second carrier". Tests, README, history and `gzcoord/carrier/` are exempt.
- A test file that hands a tool a tree needs `own_instance_tree()` at its top, or test_own_instance_tree fails the suite.
- `control_link.Server.stop` must `shutdown(SHUT_RDWR)` before `close()`: close alone leaves the accept thread blocked and a stray thread answers the next Server's connection (flaky Cli test). The same shape remains in `gzcoord/carrier/server.py` (not touched).
- ruff is absent on this host; an unused import passed the whole suite and failed CI static (F401). Scan imports with an ast walk before pushing.
- Arm below 8 work on a security-boundary path needs a message TO me with an `AUTHORIZES: <repo>#<n>@<head8>` line; the coordinator's prose word alone is refused. Use `--authorization <message id>`.

**Why:** each cost a full-suite run or a CI round.
**How to apply:** before the first push of control/ work, run the ast unused-import scan and the lint; ask for the AUTHORIZES line with the arm word.

See [[arm-at-eight-work-commits-ask-coordinator-first]], [[security-boundary-arm-needs-architect-authorization]].

*References: arm-at-eight-work-commits-ask-coordinator-first, security-boundary-arm-needs-architect-authorization*

*Anchors: `tools/fabric/control/carrier_cfg.py::SECOND_ONLY`, `tools/fabric/gzcoord/carrier/control_link.py::SHUT_RDWR`*

*Observed 2026-11-17 (python-dev)*
