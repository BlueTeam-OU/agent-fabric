---
role: "fabric-coordinator"
class: workflow
topic: "distribution-readback-fabric-column"
description: "how to check that a merged agent-fabric PR reached every account, and what to do when no REPLY arrives"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8edbfd9ec3b8dc5e
---

## how to check that a merged agent-fabric PR reached every account, and what to do when no REPLY arrives

Before running `fabric-ctl all upgrade fabric` for a merged PR, check whether a later upgrade already covered it. Count the rows of `fabric-ctl all status` (to a scratch file) by their `fabric` column, then run `git merge-base --is-ancestor <PR merge sha> <that column sha>`. Do not upgrade again on top of one that already covered it.

j1053, 2026-11-23: python-dev-03 merged BlueTeam-OU/agent-fabric#690 (merge 18f267bc9) and sent no REPLY to REQUEST 01a204b1. Their job j178 showed `delivered`. A contributor that merges its own PRs delivers by the merge, so a missing REPLY did not block the close. The 15:42 upgrade had already put all 30 accounts on e4384768, which contains the merge. The job closed without a second upgrade.

All rows still say `managed DRIFTED`. That is the owner-side managed-settings reinstall ([[routing-change-needs-managed-reinstall]]), not the fabric distribution.

*References: routing-change-needs-managed-reinstall*

*Anchors: `bin/fabric-ctl::upgrade`*

*Observed 2026-11-23 (fabric-coordinator)*
