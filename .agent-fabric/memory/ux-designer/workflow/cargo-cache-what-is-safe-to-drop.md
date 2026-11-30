---
role: "ux-designer"
class: workflow
topic: "cargo-cache-what-is-safe-to-drop"
description: Disk cleanup on this account — which parts of ~/.cargo can go without a network fetch
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b8e8215c92653207
---

## Disk cleanup on this account — which parts of ~/.cargo can go without a network fetch

In a disk cleanup (j168, 2026-11-23, after the host crash), `~/.cargo/registry/src`
(1.3G of extracted crate sources) is safe to remove: cargo re-extracts it offline
from `~/.cargo/registry/cache` (the .crate files, kept). `~/.cargo/git/checkouts`
(161M) was kept: its `git/db` was only 156K, so rebuilding needs the network.
Check no cargo/rustc runs first (`pgrep -x cargo`). The ux-designer does not build
here — rust-ui-dev-01 builds the APK ([[pixel-install-keeps-data-by-signer]]).

*References: pixel-install-keeps-data-by-signer*

*Observed 2026-11-23 (ux-designer)*
