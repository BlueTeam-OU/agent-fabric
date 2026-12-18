---
role: "python-dev"
class: workflow
topic: "a-gate-mirrored-from-a-daemon-reuses-its-parser-and-spelling"
description: "A gate mirrored from the daemon must reuse the daemon's parser AND its string spelling; four review rounds found NaN, depth, null entries, then numbers past 2**53"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8c7b648f2d4a0d47
---

## A gate mirrored from the daemon must reuse the daemon's parser AND its string spelling; four review rounds found NaN, depth, null entries, then numbers past 2**53

A carrier `{fix}` line depends on who reads it (operator or not). A gate mirrored from the daemon must reuse the daemon's parser AND its string spelling (the JS-compatible JSON parse and string helpers): review rounds found NaN, depth, null host entries, then numbers past 2**53; the spelling case stayed a deferred P3.
- Never pipe `gzcoord-inbox --until-delivery` through `head`: it cut a delivery's body. Redirect to a file and read it; a lost body is in the account's inbox.jsonl.
- A locale key for a caller's PR arrives as a `for/<caller>/...` commit on the head you named: fast-forward it, merge main once, suite, push, re-review the short range, re-arm (arming dies with the head). `--defer` names the finding's ORIGINAL head.
- Stop-hook counts rule: every PR mentioned, even another agent's merged one, needs "(W work, F fix)" from `fabric-pr gate`.

*Anchors: `tools/fabric/gzcoord/placement.py::is_operator`, `tools/fabric/gzcoord/transport/carrier.py::fix_line`*

*Observed 2026-12-13 (python-dev)*
