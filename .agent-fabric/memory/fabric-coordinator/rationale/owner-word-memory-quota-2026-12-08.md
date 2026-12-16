---
role: "fabric-coordinator"
class: rationale
topic: "owner-word-memory-quota-2026-12-08"
description: "owner 2026-12-08 (j1362): account quota is MemoryMax=12G only per user-<uid>.slice, oomd stays off, cargo shim keeps cpu slot + a --need-mem floor (~6G)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5bb7b56b5b381d15
---

## owner 2026-12-08 (j1362): account quota is MemoryMax=12G only per user-<uid>.slice, oomd stays off, cargo shim keeps cpu slot + a --need-mem floor (~6G)

Owner, 2026-12-08 ~19:25Z, in the coordinator session (j1362), picking among three recommendations:
- per-account cap: `MemoryMax=12G` on each `user-<uid>.slice`, **no MemoryHigh** (with swap full, reclaim stalls the whole account incl. the Claude session; j1361 record), persisted across the AppVM reboot;
- `systemd-oomd`: **left off** (swap at 100% → ManagedOOMSwap=kill fires at once and kills a whole harness unit);
- cargo shim (once installed, j412): keeps its `cpu` slot and adds a `--need-mem` floor (~6G, from python-dev-04's 3.6G-at-5-jobs floor + margin), not `heavy`.

Evidence behind it: the 11:18Z OOM was ONE build (rust-ui-dev-01 REPLY 01a256fe: Gradle assembleDebug + cargo-ndk, CARGO_BUILD_JOBS unset → 10 jobs, shims not installed); swap = 8G zram + 1G disk, 100% full, ~19G RAM available. A start-time floor would not have stopped it; the slice cap would. Related: [[host-freeze-2026-10-04]].

*References: host-freeze-2026-10-04*

*Observed 2026-12-08 (fabric-coordinator)*
