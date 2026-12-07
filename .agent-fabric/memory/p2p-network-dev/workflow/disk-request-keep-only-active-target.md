---
role: "p2p-network-dev"
class: workflow
topic: "disk-request-keep-only-active-target"
description: "Freeing disk on a host request — fabric-jobs tidy keeps any open job's target, including blocked ones; cargo clean those yourself"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 21ed2a56f113cf19
---

## Freeing disk on a host request — fabric-jobs tidy keeps any open job's target, including blocked ones; cargo clean those yourself

`fabric-jobs tidy` keeps the build output of every *open* job's checkout, including a blocked job that is waiting on a merge queue. A host disk request ("keep only the active job's target") therefore needs `cargo clean` run by hand in each non-active copy. In an InterWeave copy, the output sits in the per-spike `spikes/*/*/target` directories as well as the top-level `target/`. In j153 (2026-12-03), the first reply wrongly kept blocked j151's 2.4G as "the active job's" and needed a correcting REPLY (01a23d75).

**Why:** the requester's acceptance names what was kept and why. A blocked job is not active, and its copy is rebuilt when the job runs.
**How to apply:** compare `fabric-jobs list` states with the dry run's "kept" lines. `cargo clean` every kept copy whose job is not `active`, then re-run the dry run as the control. `fabric-ctl <login> disk` is refused to non-operator logins, so report du and df instead.

*Anchors: `tools/fabric/jobsparts/tidy.py`*

*Observed 2026-12-03 (p2p-network-dev)*
