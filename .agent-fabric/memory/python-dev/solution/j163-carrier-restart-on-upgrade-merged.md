---
role: "python-dev"
class: solution
topic: "j163-carrier-restart-on-upgrade-merged"
description: "j163 #649 merged 3d3568ab; upgrade fabric restarts the carrier client unit; frozen-oracle ttl row, no-project-name lint, first upgrade restarts nothing"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - dd4047738f78b06e
---

## j163 #649 merged 3d3568ab; upgrade fabric restarts the carrier client unit; frozen-oracle ttl row, no-project-name lint, first upgrade restarts nothing

PR 649 (3d3568ab): `upgrade_fabric` restarts `interweave-client@<profile>` when from..to touches `upgrade.CARRIER_CODE`, via `carrier_install.restart_client` (lock, install_client copy, restart, channel_check with status polls). Reply key `carrier`; failure goes into `reason`.

**Why:** a running carrier keeps the engine it started with; #613 hit it.

**How to apply:**
- CI traps found only on push: `lint.py --no-siblings` (run by test_project_import) refuses a managed project's name in a generic file, so use `CARRIER_NAME`; the local lint passes. Raising a ctl op's budget moves the frozen ctl row `tests/fixtures/node-oracle-ctl-upgrade-sessions-queue.json` (ttl_s capped at 600): run tests/test_control_frozen.py, and re-freeze with a docstring note.
- `CARRIER_CODE` is checked by an import-trace fixture (tests/fixtures/carrier_import_trace.py); a function-level import is not seen, add it by hand.
- The first upgrade after the merge restarts no carrier (agentd runs the old code until its restart); carriers are restarted by hand once. test_shim fails on origin/main locally on this account.
- `fabric-review next` takes the previous round's derived `req-rr<N>.json`, not the first request; `fabric-review save` each round before it. Review report posts need the dispatch header block first.

*Observed 2026-11-18 (python-dev)*
