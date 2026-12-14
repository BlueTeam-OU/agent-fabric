---
role: "fabric-coordinator"
class: solution
topic: "upgrade-does-not-move-managed-snapshot"
description: "after distributing a merge, fabric-ctl status says \"managed DRIFTED\" — the root guard snapshot is per host and upgrade never moves it"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0938b69cc37c7781
  - a62e22b7e09db87c
---

## after distributing a merge, fabric-ctl status says "managed DRIFTED" — the root guard snapshot is per host and upgrade never moves it

`fabric-ctl all upgrade fabric` moves each account's checkout, never the root-owned guard snapshot under
`/usr/local/lib/agent-fabric/managed/` (ADR-043). After #792's distribution (2026-12-06) all 32 status rows read
`managed DRIFTED`: the snapshot was still 061c7009c (#789), 48 paths behind main. Per host, as root:
`sudo -n bin/fabric-managed install --sha $(git ls-remote origin refs/heads/main | cut -f1) --repo "$PWD"`,
then `bin/fabric-managed check` (in force) and `bin/fabric-managed probe` (exit 0). Done on fabric-h2 on the
owner's yes (j56); develop-qzapp's is develop-qzapp/user's (told in REPLY 01a24a03). It swaps the guards for
every session on the host, so ask the owner first.

2026-12-07 (j105): after the owner's fleet upgrade to 28ea6adf0, the owner pasted the status hint
`sudo <its agent-fabric checkout>/bin/fabric-managed install --sha <sha>` as the word; on fabric-h2 that is
`~/projects/agent-fabric` (pull it first). install, check (in force) and probe all exit 0; `fabric-ctl all status`
then read 32/32 `managed in force`, develop-qzapp's done on its side.

*Anchors: `tools/fabric/managed_settings.py::install --sha`, `tools/fabric/control/ctl.py::managed in force`*

*Observed 2026-12-06 (fabric-coordinator)*
