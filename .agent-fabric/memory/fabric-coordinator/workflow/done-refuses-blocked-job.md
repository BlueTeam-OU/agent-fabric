---
role: "fabric-coordinator"
class: workflow
topic: "done-refuses-blocked-job"
description: "fabric-jobs done refuses a blocked job whose work already landed; start it, then done with the merged PR"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d03fbdbc3d6c505c
---

## fabric-jobs done refuses a blocked job whose work already landed; start it, then done with the merged PR

`fabric-jobs done` takes only an active or delivered job. A blocked job
whose work already merged is refused: "jN is blocked; done takes a job that
is active or delivered". Run `fabric-jobs start jN` first, then
`fabric-jobs done jN <merged PR>`. This happened with j286 on 2026-12-15,
closed on BlueTeam-OU/blueteam-fabric#8.

A parent job split into sub-jobs can also be fully landed by the time it is
switched to. j263 was closed on 2026-12-15 on agent-fabric#881 and
blueteam-fabric#8, and its remaining pieces were already their own jobs
(j270, j271). Read `git log origin/main` in each repository before working
such a job. See [[request-may-be-answered-on-main]].

**Why:** a stale blocked job keeps distorting the list and the order switch picks from.
**How to apply:** when a job is switched to, check its parts on origin/main of every repository it names before you work on it.

*References: request-may-be-answered-on-main*

*Observed 2026-12-15 (fabric-coordinator)*
