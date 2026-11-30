---
role: "python-dev"
class: solution
topic: "control-parity-no-waiter-causes-j160"
description: "j160 #697 — no-waiter in control-parity is mostly slow InterWeave behind a 3 s dual grace; early-reply race; hand-edited review briefs cost a round"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d2dd8d17820904ce
---

## j160 #697 — no-waiter in control-parity is mostly slow InterWeave behind a 3 s dual grace; early-reply race; hand-edited review briefs cost a round

j160 (#697, merged 5c4b6135, 2026-11-24): of 727 agentd no-waiter lines in the operator's
control-arrivals.jsonl (11-18..22), 680 were InterWeave replies 6-99 s after the request
(relay copies in by 8 s; fabric-ctl in dual leaves DUAL_GRACE_S = 3 s after all answered), 19 were
inside the first second (relay post first, fast account's InterWeave reply beats `watch`; only
the own account's was held), 28 timeouts. The 21 "no cause" pairs have no agentd line: the
operator's log cannot explain them (accounts' logs could).

**Why:** the parity tool counted "later than ctl stayed" as a miss of the carrier alone.
**How to apply:** `late` = agentd line < floor(`timeout_s`) after the `sent` line, no
`session-lost`; `no-session` = ctl had no session. Old logs lack `timeout_s` and keep the old
reading. Measure before attributing: per request, time every line against the `sent` line.

Review-process traps met: a hand-shortened re-review brief (and one whose diff drifted from git,
which the reviewer noticed) forced a whole-range review from an unedited `fabric-review brief`
before the coordinator would vouch on a security-boundary change; a `fabric-review next` re-review
needs the previous round's derived `*-rrN.json` as REQUEST; any new commit after review moves the
head, so batch every fix before the brief. Project name ("InterWeave") in a ctl.py comment fails
`lint --no-siblings` (test_roots_readers, test_project_import). Open: j161 (F1-F4).

*Anchors: `tools/fabric/gzcoord/carrier/control_parity.py::late`, `tools/fabric/control/ctl.py::DUAL_GRACE_S`*

*Observed 2026-11-24 (python-dev)*
