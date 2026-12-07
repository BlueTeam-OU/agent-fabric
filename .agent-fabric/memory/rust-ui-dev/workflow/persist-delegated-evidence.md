---
role: "rust-ui-dev"
class: workflow
topic: "persist-delegated-evidence"
description: "A subagent's report and an in-flight run die with the session; write mutation/control results into the commit or job note on arrival, and in VERIFIED name only what this session ran or read"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0f33ebd39402c037
---

## A subagent's report and an in-flight run die with the session; write mutation/control results into the commit or job note on arrival, and in VERIFIED name only what this session ran or read

Twice in one week (2026-11-23..24) a status I sent claimed more verification than I held and had
to be corrected: once the subagent's mutation results were lost when the session ended and I had
not read the test's assertions myself; once a VERIFIED line said "all four rerun" when one case
had only the subagent's word.

- When a delegated run reports mutation, control or rerun results, copy them into the commit
  message or `fabric-jobs` note at once; the transcript does not survive the session.
- In a message's VERIFIED, list only what this session ran or read; anything else is marked
  "the agent's claim, not read" until read. This is the brief's evidence levels applied to
  delegation, where they slip most.

*Observed 2026-12-01 (rust-ui-dev)*
