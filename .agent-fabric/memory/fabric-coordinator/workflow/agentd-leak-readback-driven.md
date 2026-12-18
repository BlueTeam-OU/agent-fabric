---
role: "fabric-coordinator"
class: workflow
topic: "agentd-leak-readback-driven"
description: "how to read back an agentd memory fix — drive requests at your own agentd and sample /proc VmRSS, compare undriven agentds; #852 was not enough, #889 closed it (flat 12-13)"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b53366fe391a9f8a
---

## how to read back an agentd memory fix — drive requests at your own agentd and sample /proc VmRSS, compare undriven agentds; #852 was not enough, #889 closed it (flat 12-13)

A merged memory-leak fix (#852, j244/j1366, 2026-12-10) did not end agentd growth: read back 2026-12-13 with all 32
accounts on a fabric containing 230e2722, own agentd grew 78.5M -> 164.2M over 300 `fabric-ctl user status`
(180-280 KB per request, linear after the first 60), and the 30 undriven agentds grew +7..13 MB in 18 min.

Procedure that decided it in ~20 minutes:
- `ps -eo pid,user:24,rss,etimes,args | grep 'tools/fabric/control/agentd\.py'`: a looser grep catches the claude
  session, bash wrappers and test fakes.
- Driven: loop `fabric-ctl <self> status` in rounds of 60, read `/proc/<pid>/status` VmRSS between rounds. Six rounds
  of 60 take longer than 600 s: run it in the background.
- Undriven: snapshot every agentd, then again ~20 min later, and join on pid.
- Control: an agentd that stays flat (fabric-probe's, 20M after 115h), which shows the sampler isn't what's moving.
- Confirm the fix is present per account through the `fabric-ctl all status` fabric column plus `git merge-base
  --is-ancestor <merge> <col>` locally. Other homes' checkouts can't be read by my login.

Reopened to python-dev-03 by REQUEST 01a26fa7-e3e0-763a-95c9-7389b4262043; j1366 blocked on it. Related:
[[distribution-readback-fabric-column]].

**Closed by #889 (j1482, 2026-12-13).** After distributing 5f48df468 to 32/32, the driven agentd was flat after a 60-request warm-up (101.0 -> 105.0 MB over rounds 2-4). The 29 undriven agentds had a median of +0.3 MB/h over 45 min (max +15.5, on the accounts with live sessions). Read-back sent as REPLY 01a27050. Skip the first ~20 min after a restart: every agentd falls from about 50 to 30 MB then, which hides any slope.

*References: distribution-readback-fabric-column*

*Anchors: `tests/test_module_load_bound.py::test_no_new_identity_classes_per_call`, `tools/fabric/gzcoord/paths.py::load_by_path`*

*Observed 2026-12-13 (fabric-coordinator)*
