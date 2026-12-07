---
role: "fabric-coordinator"
class: workflow
topic: "fleet-upgrade-needs-owner-go"
description: "Run no fleet-wide fabric-ctl all upgrade until the owner says go in that turn; a reinstall output or an agreed plan is not the go"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a7e3faa81c8e267b
---

## Run no fleet-wide fabric-ctl all upgrade until the owner says go in that turn; a reinstall output or an agreed plan is not the go

On 2026-12-06 (j1306, after #803 merged), the owner ran the managed reinstall. I took its output as the go and ran `fabric-ctl all upgrade fabric`. The owner said: "I have not told you to upgrade all. it is likely that the other operator was already doing this." 13 accounts answered `busy` because another upgrade was running, so the per-account lock in tools/fabric/control/upgrade.py (`busy.hold`) did its job.

**Why:** another operator session (operator-fabric-h2) may be running the same fleet step. An `all` run on top of it was never asked for, even though it was harmless here.

**How to apply:** after each owner step, report it and wait for an explicit "upgrade all", or for whatever the owner says next, before any `fabric-ctl all …` that changes accounts. The owner also asked for a guard against concurrent runs on each agent; see [[own-account-upgrade]].

*References: own-account-upgrade*

*Anchors: `tools/fabric/control/upgrade.py::an upgrade is already running on this account`*

*Observed 2026-12-06 (fabric-coordinator)*
