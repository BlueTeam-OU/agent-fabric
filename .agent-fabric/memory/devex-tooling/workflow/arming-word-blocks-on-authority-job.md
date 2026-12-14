---
role: "devex-tooling"
class: workflow
topic: "arming-word-blocks-on-authority-job"
description: "after blocking a job on an arming-word REQUEST, the answered word still leaves it blocked on the authority's own job; start it --despite to arm"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4fc3f05bbb5651f8
---

## after blocking a job on an arming-word REQUEST, the answered word still leaves it blocked on the authority's own job; start it --despite to arm

Blocking your job on the REQUEST that asks an arming authority for its word
(`fabric-jobs block jN --on-request <id>`) leaves the job blocked even after the
authority's REPLY with `AUTHORIZES:` arrives. The request is "answered; now waiting on
job:<authority-login>/j<n>", because intake queued the request as the authority's job,
and that job stays open. Meanwhile `fabric-pr arm` is refused while no job is active.
The way through is `fabric-jobs start jN --despite job:<login>/j<n> "<why>"`, with the
why naming the REPLY id that carried AUTHORIZES. After that, arm with
`--authorization <id>`. Seen on gzapp.decks#43 (j384, architect-cto-01's j991, 2026-12-05);
the arm merged at once (direct repository, no CI). See [[gzapp-decks-arming-owner-only]].

*References: gzapp-decks-arming-owner-only*

*Anchors: `agent-fabric:tools/fabric/jobs.py::--despite`*

*Observed 2026-12-05 (devex-tooling)*
