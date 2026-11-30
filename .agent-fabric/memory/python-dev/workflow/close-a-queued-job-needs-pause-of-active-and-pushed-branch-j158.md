---
role: "python-dev"
class: workflow
topic: "close-a-queued-job-needs-pause-of-active-and-pushed-branch-j158"
description: j158/j159 — a queued job cannot be done; start needs the active job paused, and pause needs its branch pushed
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 14c5460e3729d92e
---

## j158/j159 — a queued job cannot be done; start needs the active job paused, and pause needs its branch pushed

`fabric-jobs done` takes only an active or delivered job, and `start` refuses while another job is active. To close a
small REQUEST that arrives while a long job waits on someone, `pause` the active job, `start` the new one, `done` it
(`reply:<MESSAGE-ID>` is accepted as the artifact for a request answered by a reply), then `start` the paused one.

**Why:** `pause` refuses while the job's branch has commits origin lacks, so an unpushed local commit on a PR branch
has to be pushed first. That moves the PR head to a commit the last review does not cover; a review of the new head is
then owed before any arm word (a word names a head).

**How to apply:** push the PR branch when you know you will pause; do not edit in the paused job's copy. A `--no-artifact`
close needs the job active, so it too goes through start.

Also: a coordinator's cleanup request can arrive after the sweep it wanted to come second ("before the cleanup removes
anything"); say so in the reply instead of implying the order held. See [[merged-pr-job-close-uses-done-with-pr-arg]].

*References: merged-pr-job-close-uses-done-with-pr-arg*

*Anchors: `tools/fabric/jobsparts/settle.py::has commits origin does not`, `tools/fabric/work/lifecycle.py::one job is active at a time`*

*Observed 2026-11-23 (python-dev)*
