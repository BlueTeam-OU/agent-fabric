---
role: "python-dev"
class: workflow
topic: "arm-after-job-done-needs-start-alone-and-defer-j152"
description: "Arming a PR from a session whose job is delivered — start the job in its own call, dry-run needs --basis, a carried P3 needs --defer"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0363d5b45d337e86
---

## Arming a PR from a session whose job is delivered — start the job in its own call, dry-run needs --basis, a carried P3 needs --defer

j152 / #660 (2026-11-21): the owner's word to arm came after the job was
delivered. The PreToolUse hook refuses any command containing `fabric-pr arm`
while no job is active, even chained after `fabric-jobs start` — run
`fabric-jobs start <job>` in its own call first. `fabric-pr arm --dry-run`
also demands `--basis "<one line>"`. A carried P3 from an earlier chain
(F2 of j145) refuses the arm until `--defer "<raising head8>:F<n>" "<why>"`
is given; take the head8 from the refusal text. After the merge, close with
`fabric-jobs done <job> <repo>#<PR>`, and a REQUEST for distribution goes TO
the login holding fabric-coordinator (`fabric-ctl all presence`), never to the role.

**Why:** each of these cost a refused call.
**How to apply:** on an owner's arm word: start, gate, dry-run with basis (and defer), arm, then message.

Related: [[arm-at-eight-work-commits-ask-coordinator-first]], [[merged-pr-job-close-uses-done-with-pr-arg]].

*References: arm-at-eight-work-commits-ask-coordinator-first, merged-pr-job-close-uses-done-with-pr-arg*

*Anchors: `bin/fabric-pr::--defer`, `bin/fabric-pr::--basis`*

*Observed 2026-11-21 (python-dev)*
