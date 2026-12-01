---
role: "fabric-coordinator"
class: workflow
topic: "dispatched-job-closes-on-contributor-merge"
description: "a job of mine blocked \"dispatched to python-dev-NN\" may already be done — python-dev merges its own PR; grep main before working it"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 63afe337707010c7
---

## a job of mine blocked "dispatched to python-dev-NN" may already be done — python-dev merges its own PR; grep main before working it

A REQUEST job I dispatched to a python-dev holder (merges: true) needs no
fold from me: the holder merges its own PR, and the job only waits on my
close. j928 (2026-11-23): blocked "dispatched to python-dev-03", reactivated
by a switch; the fix was already on main via #690 (f7a849a21).

**Why:** no for/ branch ever comes to me, so nothing on my side signals the
landing; the job sits until I look.

**How to apply:** on taking such a job, `git log origin/main --grep` the
topic first; if landed, check the test on main, check `fabric-ctl all
status` shows the merged commit fleet-wide (else distribute), REPLY to the
reporter with the PR, then `fabric-jobs done <id> <pr> <sha>`. Related:
[[request-job-closes-with-the-pr-it-rode]], [[deferred-finding-job-closed-by-another-pr]].

*References: deferred-finding-job-closed-by-another-pr, request-job-closes-with-the-pr-it-rode*

*Anchors: `policies/authority.json::merges`*

*Observed 2026-11-23 (fabric-coordinator)*
