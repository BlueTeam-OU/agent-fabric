---
role: "python-dev"
class: workflow
topic: "j261-reader-dependent-fix-line-merged-671"
description: "j261 merged in #671 — mirror the daemon's operator rule with its own parser and spelling; a piped watch eats the delivery; fold order for a supplied locale key"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3a38af04f6e9ff09
---

## j261 merged in #671 — mirror the daemon's operator rule with its own parser and spelling; a piped watch eats the delivery; fold order for a supplied locale key

#671 (2026-11-21): carrier `{fix}` depends on the reader (`placement.is_operator`, `carrier.fix_line`).

- A gate mirrored from the daemon must reuse the daemon's parser AND its string spelling (`control.js.json_parse`, `control.js.string`): four review rounds found NaN, depth, null host entries, then numbers past 2**53. F6 (spelling, `jsvalues.string`) stayed a deferred P3.
- Never pipe `gzcoord-inbox --until-delivery` through `head`: it cut a delivery's body. Redirect to a file and read it; a lost body is in `~/.local/state/agent-fabric/agents/<login>/interweave/inbox.jsonl`.
- A locale key for a caller's PR arrives as a `for/<caller>/...` commit on the head you named; fast-forward it, merge main once, suite, push, re-review the short range, re-arm (the arming dies with the head). `--defer` names the finding's ORIGINAL head (`c6af6446:F6`), not the new one.
- Stop-hook counts rule: every PR mentioned, even another agent's merged one, needs "(W work, F fix)" from `fabric-pr gate`.

**Why:** each cost a round or a re-run. **How to apply:** see above before the next mirrored-gate or locale-supply PR.

*Anchors: `tools/fabric/gzcoord/placement.py::is_operator`, `tools/fabric/gzcoord/transport/carrier.py::fix_line`*

*Observed 2026-11-21 (python-dev)*
