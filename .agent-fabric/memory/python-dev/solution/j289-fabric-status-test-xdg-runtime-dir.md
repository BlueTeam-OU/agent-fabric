---
role: "python-dev"
class: solution
topic: "j289-fabric-status-test-xdg-runtime-dir"
description: "a real-command fabric-status test read the live carrier via inherited XDG_RUNTIME_DIR; carrier-only is the default mode (merged #775)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f7a28d83abb66724
---

## a real-command fabric-status test read the live carrier via inherited XDG_RUNTIME_DIR; carrier-only is the default mode (merged #775)

A test running the real `bin/fabric-status` with a scratch AGENT_FABRIC_STATE_DIR still reads the live carrier: the transport mode defaults to carrier-only (`gzcoord/transport/mode.py` DEFAULT), whose position is the socket under `XDG_RUNTIME_DIR` (`carrier/position.py` section, journal_refusals, stranded). So a scratch env must also set `XDG_RUNTIME_DIR` to an empty dir; red locally, green in CI. Fixed in tests/test_drift.py, merged #775 (a2bfa2f4).

**Why:** the failure was invisible in CI (no carrier) and only showed on hosts with one running.
**How to apply:** any test of status/watch/drift that runs a real command builds env by removing variables, so XDG_RUNTIME_DIR leaks; set it to scratch. Sibling `tests/test_fabric_status.py` build_report calls still inherit it but assert nothing from it. Arming a 1-commit PR: `fabric-pr arm --authorization <id> --basis "..."` needs both flags; the AUTHORIZES must be a header, not body text. See [[suites-inherit-launch-stamps]].

*References: suites-inherit-launch-stamps*

*Anchors: `tests/test_drift.py::XDG_RUNTIME_DIR=runtime`, `tools/fabric/gzcoord/carrier/position.py::XDG_RUNTIME_DIR`*

*Observed 2026-12-03 (python-dev)*
