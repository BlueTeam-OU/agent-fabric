---
role: "fabric-coordinator"
class: workflow
topic: "home-full-cargo-targets"
description: "when /home on the host fills up, cargo target directories are the cause; measure with fabric-ctl all disk, and each agent cleans its own"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 83c4e8efb4f3ff10
  - c6daa1ef13fa0c24
  - d061da996176a62f
  - d991cf3782b8f60e
---

## when /home on the host fills up, cargo target directories are the cause; measure with fabric-ctl all disk, and each agent cleans its own

2026-10-20: /home on develop-qzapp reached 98% (470M free at the worst), writes failed with ENOSPC, and a mutation run truncated files. `fabric-ctl all disk` found about 260G in cargo `target/` directories, 132G of it in one InterWeave worktree whose branch had already merged.

I sent one REQUEST per login to free its own targets. Within about 10 minutes, two of them had brought /home down to 60%.

Only the host operator can run `fabric-ctl <login> disk`. An agent cannot, so an ACCEPTANCE that asks the agent to measure says `du`.

Not fixed yet: nothing sweeps a merged worktree's target on its own. Related: [[tmpdir-in-home-2026-10-17]], [[agents-clean-stale-things]].

2026-11-13, the second time: ux-designer-01 reported /home at 100% (15M free). `fabric-ctl all disk` showed rust-ui-dev-01 167G, rust-ui-dev-02 64G, p2p-network-dev-01 48.8G and rust-services-dev-02 7.2G in target/. One REQUEST per login asked each to run `fabric-jobs tidy` (01a1d5a7-830f, -b27a, -d164, 01a1d5a8-03be). Now that it has happened twice, it is a fence: there is a job for a scheduled sweep or alarm. `fabric-ctl all disk` takes more than 120s, so run it in the background.

2026-12-02, the third time: /home at 100% (440K free, ~18:10Z) found by a suite red ("No space left on device"),
not by an alarm. `fabric-ctl all disk --timeout 120` in the background (the default 120 s wait timed out):
rust-ui-dev-01 92.6G and rust-ui-dev-02 70.1G in one InterWeave worktree target each, p2p-network-dev-01 10.6G;
homes sum ~400G of 639G, the rest unreadable to du (containers). REQUESTs 01a237bc-b81c, -c571, -d4a4. The fence
job from 11-13 has still not landed: a full disk surfaced through a failed test again.

2026-12-06, the fourth time, and the first caught early: the disk alarm (disk-alarm.json in my state dir) raised j1292
at 91% (62G free, 00:30Z), before anything failed. One REQUEST to rust-ui-dev-02 (01a248c3); its REPLY 01a248c6 came
within the hour: cargo clean on the j205 worktree (109 GiB) plus fabric-jobs tidy (86.9 GB), the active j219 target
(118G) kept until its PR lands. Read-back `df -h /home`: 62%, 246G free. So the alarm now works; a single
active InterWeave target still reaches ~120G, so expect the next alarm from that clone.

2026-12-09, the fifth time, caught early by the self-INFO alarm (01a25c33) at 91%: `fabric-ctl all disk --timeout 120` showed rust-ui-dev-02 206.7G and rust-ui-dev-01 27.6G in InterWeave job-copy targets. `fabric-jobs tidy` keeps an open job's target, so both ran `cargo clean` there by hand; plus a 45.5G stale worktree target tidy removed. 91% → 46% in ~15 min (REQUESTs 01a25c36-654a, -71fb). Open-job targets are the residual tidy cannot reach.

*References: agents-clean-stale-things, tmpdir-in-home-2026-10-17*

*Anchors: `tools/fabric/control/ctl.py::disk`*

*Observed 2026-12-06 (fabric-coordinator)*
