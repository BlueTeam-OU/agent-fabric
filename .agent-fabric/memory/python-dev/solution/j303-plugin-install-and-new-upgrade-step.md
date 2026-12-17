---
role: "python-dev"
class: solution
topic: "j303-plugin-install-and-new-upgrade-step"
description: j303 plugin install action; a new upgrade_fabric step must be stubbed in every suite that calls it; names come from the pin
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f217c836257f8745
---

## j303 plugin install action; a new upgrade_fabric step must be stubbed in every suite that calls it; names come from the pin

j303 (branch for/user/j1355-account-channel): `control/carrier_plugin.py` installs the channel plugin; `upgrade.install_plugin` runs it after the roster step.
**Why:** my first full run was red only in test_operator_checkout, which patched `rerender_roster` but not the new step, so the real one ran; grep every test that calls upgrade_fabric (test_control_upgrade FabricFx, test_operator_checkout UpgradeFabricPin) when adding a step.
Plugin and marketplace names are the pin's `channel_plugin` (read via `managed_settings.channel_plugin`), never spelled in generic code or tests (project-name lint); the coordinator's branch carries the field, so base on it.
**How to apply:** a new signed op also touches sign.ACTION_OPS, opnames.OPS, ctl-usage.txt fixture, the frozen row-key list; mutation killer for "names hard-coded" is a renamed-pin test.

*Observed 2026-12-08 (python-dev)*
