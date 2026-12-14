---
role: "fabric-coordinator"
class: solution
topic: "host-freeze-2026-10-04"
description: "develop-qzapp's per-account memory caps and systemd-oomd (applied by hand 2026-10-04) are gone after a reboot; check before assuming a quota exists"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8b9ef2b52544bc5e
  - 8f8b18b0c6b5c7bc
  - a2be5ff94543a9d3
  - e2cc8b436b047df6
---

## develop-qzapp's per-account memory caps and systemd-oomd (applied by hand 2026-10-04) are gone after a reboot; check before assuming a quota exists

The 2026-10-04 hand-applied host state (`/etc/systemd/system/user-.slice.d/50-agent-fabric-memory.conf` MemoryHigh=10G/MemoryMax=12G, `-.slice.d/50-agent-fabric-swap.conf` ManagedOOMSwap=kill, `systemd-oomd` enabled) was NOT present on 2026-12-08: every `user-*.slice` read `max`, the drop-in directory did not exist, oomd was inactive. Host booted 2026-12-01; no `/rw/config/rc.local.d` script restores them, and an AppVM keeps only `/rw` ([[appvm-persists-only-rw]]). This is why the 11:18Z global OOM on 2026-12-08 happened with no account bound.

Before re-enabling: with swap near 100%, ManagedOOMSwap=kill (90% default) fires at once and oomd kills a whole descendant cgroup, i.e. a harness unit with its session.

Check: `cat /sys/fs/cgroup/user.slice/user-*.slice/memory.high`; `systemctl is-active systemd-oomd`. Record: `operator/docs/live-checks/2026-12-08-harness-oom-policy.md` (j1361). Persisting it is j1362's.

*References: appvm-persists-only-rw*

*Anchors: `operator/docs/live-checks/2026-12-08-harness-oom-policy.md::Host state found on the way`*

*Observed 2026-12-08 (fabric-coordinator)*
