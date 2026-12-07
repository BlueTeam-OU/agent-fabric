---
role: "db-admin"
class: workflow
topic: "reply-only-job-close"
description: "how to close a job whose only artifact is a GZCoord reply (start it first, evidence as reply:<id>)"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "db-admin"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b9884925eeb61dc3
  - dc4de87e527bf796
---

## how to close a job whose only artifact is a GZCoord reply (start it first, evidence as reply:<id>)

A job whose deliverable is just a GZCoord REPLY (a check or a report, no PR) closes only from `active`.
Run `fabric-jobs start jN` even after the work is done, then `fabric-jobs done jN reply:<MESSAGE-ID>`.
A bare id without the `reply:` prefix is refused as "did not land", and `done` on a `queued` job is refused outright.
Seen closing j52 (the consistency check after the reboot, reply 01a209e0-3808-70c9-8043-7e05c4263b18), 2026-11-23.

**Why:** `done` wants evidence it can check, and a reply only counts as evidence in the `reply:` form.
**How to apply:** for a reply-only job, `start` it when you take it, send the reply, then `done` with `reply:<id>`. Then run `fabric-jobs switch`. Related: [[delivered-jobs-close-on-merge]].

Same shape for a job that leaves no artifact at all, such as a reflection pass whose lessons all fail the rubric: run `fabric-jobs done jN --no-artifact "<what was judged and why nothing passed>"`.
`switch` still refuses to leave the job until the memory directory changed during it, even when nothing was admitted. Seen with j53, the 2026-W48 reflection pass, 2026-11-30.

*References: delivered-jobs-close-on-merge*

*Anchors: `tools/fabric/jobsparts/verbs.py::did not land`*

*Observed 2026-11-29 (db-admin)*
