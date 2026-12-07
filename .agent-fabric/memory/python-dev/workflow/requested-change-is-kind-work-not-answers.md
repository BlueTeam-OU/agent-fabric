---
role: "python-dev"
class: workflow
topic: "requested-change-is-kind-work-not-answers"
description: "the change a request asks for is Kind work; Answers is only for a finding of the PR's own review — mis-stamping lowers the work count"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3dfbb853d40ba12a
---

## the change a request asks for is Kind work; Answers is only for a finding of the PR's own review — mis-stamping lowers the work count

In j286 (PR 765) my first commit carried `Answers: request <id>`, which the gate counts as a review fix, so the PR showed 0 work, 5 fix; the coordinator's correction: the honest count was 1 work, 4 fix.
**Why:** `Answers:` marks a finding of the PR's own review; the requested change itself is work. See [[answers-trailer-marks-a-fix]].
**How to apply:** give the requested change `Kind: work` and cite the request in the body; `Answers:` only on commits that fix review findings. A PR under 8 work commits still arms only on the coordinator's AUTHORIZES id (`fabric-pr arm --authorization <id> --basis ...`).

*References: answers-trailer-marks-a-fix*

*Anchors: `tools/fabric/pr_gate.py::Answers`*

*Observed 2026-12-03 (python-dev)*
