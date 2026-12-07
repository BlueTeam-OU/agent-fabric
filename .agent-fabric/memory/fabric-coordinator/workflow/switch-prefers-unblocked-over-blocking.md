---
role: "fabric-coordinator"
class: workflow
topic: "switch-prefers-unblocked-over-blocking"
description: "fabric-jobs switch with no id resumed a job whose blocker had just cleared ahead of a queued job ranked blocking"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ec7387b8b916f139
---

## fabric-jobs switch with no id resumed a job whose blocker had just cleared ahead of a queued job ranked blocking

2026-12-04, leaving j5: `fabric-jobs switch` (no id) made j1 active — a normal-priority job whose
peer blocker (language-culture-en/j506) had just cleared — while j14, priority blocking (develop-qzapp/user and
python-dev-03 waiting, and my REPLY 01a23d9a-8318 had promised it next), stayed queued. To take j14 I had to
`fabric-jobs pause j1 "<why>"` and then `fabric-jobs switch j14`; switch then refused to leave j1 until memory
changed, though j1 had not been worked. Read switch's pick before running the fresh it prints; name the job
when a blocking one is queued.

Again 2026-12-06, leaving j26: bare `switch` started j29 (its peer job python-dev-02/j208 had moved) over j57,
queued from python-dev-02's REQUEST 01a24acc whose PR 799 waits on my commit; pause j29 with a reason, then
`switch j57`, and the memory gate fired again on an unworked j29. Twice now: when a delivery queues a REQUEST
someone's PR waits on, run `fabric-jobs switch <that id>` straight away, never a bare switch. Candidate fence:
switch ranks a request-born job whose sender waits ahead of a job whose blocker merely cleared.

Third time, 2026-12-06, leaving j57: bare `switch` started the paused j29 again ("resumes paused work") over j58, a REQUEST whose sender waits with a 300 s proof login. A paused job comes back ahead of a queued request-born one. Same cure: `switch j58`; the gate fired on unworked j29 again. The candidate fence is overdue: raise it to python-dev with the three cases.

*Anchors: `tools/fabric/jobs.py::switch`*

*Observed 2026-12-03 (fabric-coordinator)*
