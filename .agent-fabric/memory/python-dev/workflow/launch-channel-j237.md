---
role: "python-dev"
class: workflow
topic: "launch-channel-j237"
description: j237 launch channel for/ branch — plugin name must come from the carrier pin; do not rebase a delivered for/ branch
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3f0262b3eb08688e
---

## j237 launch channel for/ branch — plugin name must come from the carrier pin; do not rebase a delivered for/ branch

j237 (j1355 C): for/ branch develop-qzapp/python-dev-03/for/user/j1355-launch-channel at e0309d939 added --channels, a prompt section and a fabric-status line. The coordinator folded it unrebased and fixed the literal plugin name itself (8139cc499).

**Why:** a generic file (tools/, runtime/) naming a managed project fails the lint's project-name rule; the plugin name lives in runtime/interweave/release.json `channel_plugin`. A contract change can cross a delivery; the coordinator then said leave the branch.
**How to apply:** read such a name from the pin, never spell it. After delivering a for/ branch, never rebase or re-push it unless asked (a rebase forced a refold on another branch). Full tests/run.sh under load: five suites went red, four passed alone; test_roots_readers fails only with sibling working copies (corpus lint drift; lint --no-siblings clean). Push from a job copy needs `git -c credential.helper='!gh auth git-credential' push`.

*Observed 2026-12-08 (python-dev)*
