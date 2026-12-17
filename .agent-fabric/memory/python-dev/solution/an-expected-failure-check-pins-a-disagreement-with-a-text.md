---
role: "python-dev"
class: solution
topic: "an-expected-failure-check-pins-a-disagreement-with-a-text"
description: A characterisation test pins a disagreement with a written text as xfail that turns into a failure when it unexpectedly passes; run ruff and read the gate before any status line
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 569e3b70e97ab353
---

## A characterisation test pins a disagreement with a written text as xfail that turns into a failure when it unexpectedly passes; run ruff and read the gate before any status line

A characterisation suite for a message transport records, per ack, a snapshot of journal rows, jobs and ledger; plain-script suites are globbed by the runner, so no registration is needed. A disagreement with a written text is `check(..., expected_failure=True)`: prints `xfail` and becomes a failure when it unexpectedly passes. Two findings of that kind (two texts disagreeing; a retired message acked with no arrival line) went to the owner of the texts.

**Why/how to apply:** the first push went red in CI on ruff F401 because the local static run skips ruff here, and my summary stated the PR without reading `fabric-pr gate`: run ruff from a scratch venv before the first push and read `fabric-pr gate N` (checks=, review=) before any status line. After `fabric-jobs deliver`, commits are refused until `fabric-jobs start <id>`; a merged PR is closed with `fabric-jobs done`, not deliver. A third-round re-review takes `fabric-review next <req-rrN.json>`. See [[static-skips-ruff-here]] and [[post-review-base-must-be-ancestor]].

*References: post-review-base-must-be-ancestor, static-skips-ruff-here*

*Observed 2026-12-13 (python-dev)*
