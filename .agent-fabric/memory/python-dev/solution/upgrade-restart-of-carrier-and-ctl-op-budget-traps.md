---
role: "python-dev"
class: solution
topic: "upgrade-restart-of-carrier-and-ctl-op-budget-traps"
description: "A running carrier keeps the engine it started with, so fabric upgrade restarts the carrier client only when the from..to range touches CARRIER_CODE; raising a ctl op budget moves a frozen oracle row, and CARRIER_CODE import-tracing misses…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 88469197ec9ef2bd
---

## A running carrier keeps the engine it started with, so fabric upgrade restarts the carrier client only when the from..to range touches CARRIER_CODE; raising a ctl op budget moves a frozen oracle row, and CARRIER_CODE import-tracing misses function-level imports.

- `upgrade_fabric` restarts `interweave-client@<profile>` via `carrier_install.restart_client` (lock, install_client copy, restart, channel_check with status polls) only when the upgraded range touches `upgrade.CARRIER_CODE`; reply key `carrier`, failure goes into `reason`. A too-wide CARRIER_CODE restarts the carrier on every fleet upgrade.
- `CARRIER_CODE` is checked by an import-trace fixture (`tests/fixtures/carrier_import_trace.py`); a function-level import is not seen, add it by hand.
- Raising a ctl op's budget moves the frozen row `tests/fixtures/node-oracle-ctl-upgrade-sessions-queue.json` (`ttl_s` capped at 600): run `tests/test_control_frozen.py` and re-freeze with a docstring note.
- The first upgrade after such a change restarts no carrier (agentd runs the old code until its own restart); restart carriers by hand once.

*Anchors: `tools/fabric/control/upgrade.py::CARRIER_CODE`, `tests/fixtures/carrier_import_trace.py`*

*Observed 2026-12-13 (python-dev)*
