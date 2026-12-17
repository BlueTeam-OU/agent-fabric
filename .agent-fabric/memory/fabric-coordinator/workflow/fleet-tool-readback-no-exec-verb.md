---
role: "fabric-coordinator"
class: workflow
topic: "fleet-tool-readback-no-exec-verb"
description: "after fabric-ctl all tools-install, no fabric-ctl verb runs `command -v <tool>` on another account; read back from the install's own lines + fabric-ctl all tools, own account by hand"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 63214f3b91864c56
---

## after fabric-ctl all tools-install, no fabric-ctl verb runs `command -v <tool>` on another account; read back from the install's own lines + fabric-ctl all tools, own account by hand

j1382/j1387 (2026-12-09): `fabric-ctl all tools-install rustup|ruff` prints installed/current/skipped/refused per account; skipped = role not pinned or no working copy of a declaring project (intended). Accounts held behind main (j1388 engine pin) refuse a tool whose pin their old code lacks ("the registry gives the tool no install pin"). No verb runs a command as another account, so the cargo-through-cpu-shim read-back is verified on my own account only (~/.local/bin/cargo is the shim, ~/.cargo/bin/cargo -> rustup); say that limit.

*Observed 2026-12-09 (fabric-coordinator)*
