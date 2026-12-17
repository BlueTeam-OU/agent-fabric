---
role: "fabric-coordinator"
class: workflow
topic: "flaky-test-job-check-fix-on-main-first"
description: "A queued \"intermittent CI test\" job may already be fixed on main; check git log on the test file, then grep only FAIL lines in every failed run since"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 09ae90ae1feadac0
---

## A queued "intermittent CI test" job may already be fixed on main; check git log on the test file, then grep only FAIL lines in every failed run since

A job to chase an intermittent CI failure may already be fixed by a later PR. Example: j110 (move-store hangup test, 12-07) was fixed by #827 on 12-08, and the job sat for 6 days.

**Why:** the board queues such jobs and other roles fix the flake meanwhile. If you grep a failed run's log for the test name, its `ok` lines match too, so a test that passed looks like a recurrence. My first count showed "hangup=4" per run, and every one of those was an `ok` line.

**How to apply:** `git log -- <test> <code>` since the failure date, then `gh run list --workflow ci --created '>=<fix date>'` and `--log-failed` for each failed run. Grep with `"  FAIL .*<test words>"` only. Count the runs where the `ok` line appears as the control that the test ran. Close the job naming the fix PR. Related: [[request-may-be-answered-on-main]].

*References: request-may-be-answered-on-main*

*Anchors: `tests/test_move_agent.py::a hangup mid-carry removes the scratch directory`*

*Observed 2026-12-13 (fabric-coordinator)*
