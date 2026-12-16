---
role: "python-dev"
class: solution
topic: "rerender-a-running-pair-only-when-the-render-differs"
description: "A daemon allowlists the peers of the roster it was rendered from: a start on running units re-renders and restarts both only when the render differs; every failure before the restart says both still run on the old config"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 97e3f4e13df9e397
---

## A daemon allowlists the peers of the roster it was rendered from: a start on running units re-renders and restarts both only when the render differs; every failure before the restart says both still run on the old config

A daemon allowlists the peers of the roster its config was rendered from, so a new roster row was refused as UnauthorizedPeer by every running pair. The start verb with both units running reads `render-config` (stdout, under the render lease) and compares it with the file: identical = `already_running`; different or missing = port_range + reservation check, write the config, restart both, `rerendered`. No new op or argument: a later roster row reaches the fleet with the same verb on all accounts.

**Why:** every failure before the restart must say "both units still run on the previous config" and carry `units`; an unreadable port_range is `failed` (as on the start path), a missing reservation `refused`.

**How to apply:** the coordinator may add ADR commits onto the branch mid-review, so each head move needs a new blind review; post-review needs a report file (write the subagent's report to scratch) and a re-review mode only works after a first review is posted. A command mixing `$HOME` with `git commit`/`push` is refused by the job guard: use literal paths. See [[j175-held-roster-port]].

*References: j175-held-roster-port*

*Anchors: `tools/fabric/control/carrier_install.py::_render`, `tools/fabric/control/carrier_install.py::_config_differs`*

*Observed 2026-12-13 (python-dev)*
