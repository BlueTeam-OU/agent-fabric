---
role: "python-dev"
class: workflow
topic: "drill-b-carrier-only-j187"
description: "j187 Drill B: how the six GZCoord functions behave in carrier-only; wait for a window with a background until-loop; fabric-jobs deliver takes reply:<id>"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f04ff1087a62bebc
---

## j187 Drill B: how the six GZCoord functions behave in carrier-only; wait for a window with a background until-loop; fabric-jobs deliver takes reply:<id>

j187 (2026-11-26): a drill REQUEST with a timed window is run by waiting in a background `until [ "$(date -u +%H%M)" -ge ... ]` loop (foreground sleep is blocked), then running the items in one call.
In carrier-only: `gzcoord-send` prints `sent REPLY <id>` (no seq); `gzcoord-inbox --replay <id>` reads the journal, cursor unchanged; `fabric-jobs add --request <id>` of a queued request refuses with "already jN (state)", exit 1; `fabric-pr arm N --dry-run --authorization <id>` is refused on the missing review first and prints nothing about the grant.
`fabric-jobs deliver jN reply:<id>` is the artifact form (no --reply flag). The inbox watch ends quiet every 115 min (exit 0): re-arm. A REQUEST arriving after a delivered job blocks `fabric-jobs switch` until answered.
**Why:** saves rediscovering the syntax. **How to apply:** next drill or REQUEST-after-delivery.

*Observed 2026-11-26 (python-dev)*
