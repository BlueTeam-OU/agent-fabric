---
role: "fabric-coordinator"
class: solution
topic: "helper-takes-claude-lease"
description: "any claude process of a login starts the interweave bridge and can steal the claude lease; --strict-mcp-config starts none"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e4d630021a562c21
---

## any claude process of a login starts the interweave bridge and can steal the claude lease; --strict-mcp-config starts none

Live check 2026-12-09 (j1370, PR #835, operator/docs/live-checks/2026-12-09-helper-claude-lease.md):
with the channel plugin enabled (managed or user scope), every `claude` process of a login starts
the claude-channel bridge whatever its `--channels`. A helper alive while the session restarts wins
the `claude` lease; doorbells are then accepted and lost, and the new session waits (EndpointInUse)
until the helper ends. `--strict-mcp-config` starts no plugin MCP server. ADR-064 rule 15 now
requires it on every non-session claude launch; follow-up j1383 (accounts.py, managed_settings probe).

Rig notes: transport-daemon refuses its profile inside `unshare -Um` (/home maps to uid 65534) —
run daemons outside, claude inside. Claude Code's debug log keeps only the bridge's FIRST stderr
write, so a lease taken on retry is invisible there; sample `transportctl status --json`
`ipc.active_leases` next time. Related: [[channel-live-check-2026-12-08]], [[claude-endpoint-doorbell-j1356]].

*References: channel-live-check-2026-12-08, claude-endpoint-doorbell-j1356*

*Anchors: `tools/fabric/memory_hint.py::--strict-mcp-config`, `docs/adr/ADR-064-gzcoord-over-interweave-one-host-dual-run.md::--strict-mcp-config`*

*Observed 2026-12-09 (fabric-coordinator)*
