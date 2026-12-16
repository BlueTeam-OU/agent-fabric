---
role: "fabric-coordinator"
class: workflow
topic: "distribution-job-check-status-first"
description: "a queued \"distribute\" job may already be done by the owner's fleet upgrade; read fabric-ctl all status and ancestry before asking anyone"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 21ce4bb317986134
---

## a queued "distribute" job may already be done by the owner's fleet upgrade; read fabric-ctl all status and ancestry before asking anyone

j105 (distribute #803/#804/#806) sat active until 2026-12-12 though the owner's fleet upgrade on 12-07 (to 28ea6adf0)
had already done it and python-dev-03's read-back (REPLY 01a25023) had already come back. Closing it took
`fabric-ctl all status` (claude column, fabric rev per account) plus `git merge-base --is-ancestor <pr merge> <rev>`
for each account's rev, and `fabric-history <topic> --full` for the read-back thread.

**How to apply:** for any distribute job, check those three first and close with `--no-artifact` naming the status
read; the next distribution then belongs to the newest queued distribute job (j146/j208 on 12-12), asked of the owner
as one line because auto mode refuses it ([[fleet-upgrade-refused-by-auto-mode]], [[upgrade-does-not-move-managed-snapshot]]).

The same holds for a blocker that reads "owner runs fabric-ctl all upgrade": j197 carried it from 12-11 to 12-14, when
status showed every account at b1c4e0543 or later, past #866/#863. Re-block on what is really left (there, the
read-back on drain j259) instead of asking the owner for an upgrade that already happened.

*References: fleet-upgrade-refused-by-auto-mode, upgrade-does-not-move-managed-snapshot*

*Anchors: `bin/fabric-ctl::upgrade`*

*Observed 2026-12-14 (fabric-coordinator)*
