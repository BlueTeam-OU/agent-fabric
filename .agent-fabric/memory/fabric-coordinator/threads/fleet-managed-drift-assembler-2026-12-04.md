---
role: "fabric-coordinator"
class: threads
topic: "fleet-managed-drift-assembler-2026-12-04"
description: "On 2026-12-04 every account shows \"managed DRIFTED\" although all run fabric d8088a803; drift is in the assembler paths"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric-j5-gzcoord-host-addressed-messages-for-host"
derived_from:
  - 227402b938916961
---

## On 2026-12-04 every account shows "managed DRIFTED" although all run fabric d8088a803; drift is in the assembler paths

2026-12-04 07:2xZ: `fabric-ctl all status` showed all 33 accounts on fabric d8088a803 (PR #773 merged and distributed) yet every one "managed DRIFTED". `fabric-status` on operator-fabric-h2 names the cause: the managed snapshot fabric-b61aaed2 differs from origin/main in 13 paths, all under tools/fabric/assemble.py and tools/fabric/assembler/. So a fabric upgrade alone does not refresh the managed snapshot; something regenerates it separately. Open: find what refreshes it and whether the drift matters before calling the fleet in sync.

Related: j2 closed on BlueTeam-OU/agent-fabric#773 (deaf alarm names pending tool calls, python-dev-02).

*Observed 2026-12-04 (fabric-coordinator)*
