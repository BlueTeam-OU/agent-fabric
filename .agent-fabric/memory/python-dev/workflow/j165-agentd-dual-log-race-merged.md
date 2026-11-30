---
role: "python-dev"
class: workflow
topic: "j165-agentd-dual-log-race-merged"
description: "j165 #657 merged; test_control_agentd_dual first test raced the daemon's \"answered\" log line; repro recipe, review-report and CI traps"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 93fb44403fe678a3
---

## j165 #657 merged; test_control_agentd_dual first test raced the daemon's "answered" log line; repro recipe, review-report and CI traps

#657 (1 work, 0 fix) merged 2026-11-18, head 933d398d. agentd's handle() logs "answered ..." AFTER deliver(), so tests that read self.logs the moment a reply arrives race it; fixed with until() at the two sites (first dual test, InterWeave-alone test). F1 (P3, comment placed above the wrong assertion, wording overstates ordering) deferred.

**Why:** it never failed alone (5 clean runs, session env, CPU burners); it failed 2 of 8 only with three neighbour suites (test_control_dual, test_gzcoord_carrier_control_link, test_control_ctl) running at once, as the parallel runner has. The nightly log at 50c061f9 showed it ok.
**How to apply:** reproduce a load-only flake by running the file beside its neighbours with separate TMPDIRs, 8 times; read failures from the file's own output.
- A review report must be saved verbatim (de-indented subagent text plus the brief's dispatch header block); a condensed rewrite written by a heredoc was refused by the classifier as Undermining Oversight. Ask the owner, then use the Write tool with the verbatim text.
- brief request needs `mode: review` and `repository`; `range` from merge-base.
- Unrelated reds (EPEL download on almalinux, one test_gzcoord_protocol case on debian) cleared with `gh run rerun <id> --failed`.

*Anchors: `tests/test_control_agentd_dual.py::answered ping for h/op`, `tools/fabric/control/agentd.py::agentd: answered`*

*Observed 2026-11-18 (python-dev)*
