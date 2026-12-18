---
role: "python-dev"
class: solution
topic: "cgroup-memory-readback-page-rounding-j204"
description: "j204 #831 — memory.max reads back rounded down to a page; reject sub-MiB caps; AppVM boot script must set running slices; cgroup v1 reads as zero slices"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a6ad0aa07df441f4
---

## j204 #831 — memory.max reads back rounded down to a page; reject sub-MiB caps; AppVM boot script must set running slices; cgroup v1 reads as zero slices

persist_host_settings.py `_memory` (#831): the kernel keeps MemoryMax in pages, so a read-back compares `want - want % SC_PAGE_SIZE`; a value under a page reads 0, so `memory_bytes` refuses under 1 MiB (a bare "12" for "12G" would be a zero-byte cap reported as success). A missing `cgroup.controllers` (v1/hybrid) must fail, not read as zero slices. On a Qubes AppVM the boot script runs after linger is enabled, so running slices already exist: it must `set-property --runtime` each, not only daemon-reload.

**Why:** three review rounds found these (F1, F2, F6 and the boot-script risk); fakes that write exact bytes hid F1/F6.
**How to apply:** a fake kernel in a test must round like the kernel; a read-back that can see zero targets needs a positive "the hierarchy is the one I expect" check. Not measured on the host: whether daemon-reload alone reaches a running slice (the coordinator's first `fabric-host develop-qzapp persist` settles it). A DECISION's `AUTHORIZES:` must be in the header, not a section.

*Observed 2026-12-08 (python-dev)*
