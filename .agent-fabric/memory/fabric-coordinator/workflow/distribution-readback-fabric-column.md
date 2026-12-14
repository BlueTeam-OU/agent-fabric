---
role: "fabric-coordinator"
class: workflow
topic: "distribution-readback-fabric-column"
description: "how to check that a merged agent-fabric PR reached every account, and what to do when no REPLY arrives"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8edbfd9ec3b8dc5e
  - d2d32b9403314e85
---

## how to check that a merged agent-fabric PR reached every account, and what to do when no REPLY arrives

Before running `fabric-ctl all upgrade fabric` for a merged PR, check whether a later upgrade already covered it. Count the rows of `fabric-ctl all status` (to a scratch file) by their `fabric` column, then run `git merge-base --is-ancestor <PR merge sha> <that column sha>`. Do not upgrade again on top of one that already covered it.

j1053, 2026-11-23: python-dev-03 merged BlueTeam-OU/agent-fabric#690 (merge 18f267bc9) and sent no REPLY to REQUEST 01a204b1. Their job j178 showed `delivered`. A contributor that merges its own PRs delivers by the merge, so a missing REPLY did not block the close. The 15:42 upgrade had already put all 30 accounts on e4384768, which contains the merge. The job closed without a second upgrade.

All rows still say `managed DRIFTED`. That is the owner-side managed-settings reinstall ([[routing-change-needs-managed-reinstall]]), not the fabric distribution.

**Two-hop laggards (j1349, 2026-12-09).** 
j1349, 2026-12-09: `fabric-ctl all upgrade fabric` with the owner's go (main 02d1cb93d). 30 accounts landed on 02d1cb93d. python-dev-01 and python-dev-04 were on 900903b54 and stopped at a7c241b83, which is older than main. The log said "upgraded" for both, and the error count was 0. Running `fabric-ctl <login> upgrade fabric` once more on each took them to 02d1cb93d. I did not establish the cause; the guess is that the old upgrade code took the first hop.

**How to apply:** after a fleet upgrade, count the rows of `fabric-ctl all status` by their `fabric` column. Do not stop at "upgraded" in the log. Upgrade each account not at main's head once more, which still falls under the same owner go ([[fleet-upgrade-needs-owner-go]], this note).

The #844 read-back, same day: `fabric-ctl all branches` merged = 6 on the user/InterWeave row. That equals the `deletable: true` count of `fabric-branches --json` in that copy. "last sweep" shows the 12-07 branch sweep, not later --worktrees runs.

*References: fleet-upgrade-needs-owner-go, routing-change-needs-managed-reinstall*

*Anchors: `bin/fabric-ctl::upgrade`*

*Observed 2026-11-23 (fabric-coordinator)*
