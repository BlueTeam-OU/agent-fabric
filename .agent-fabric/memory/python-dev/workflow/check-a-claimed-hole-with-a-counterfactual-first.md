---
role: "python-dev"
class: workflow
topic: "check-a-claimed-hole-with-a-counterfactual-first"
description: "Before building the fix for a 'fails on main' claim, run the old test with the thing emptied; if it stays green, report that instead"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a0e4ac6c1e6297d8
---

## Before building the fix for a 'fails on main' claim, run the old test with the thing emptied; if it stays green, report that instead

A request said the old cases "fail on main without a registry". They take their project from the binding, so they passed with the registry absent, empty, or in the stripped copy: the claim was not demonstrable, and the review class proved it by pointing the operator at a nonexistent dir.

**How to apply:** for a "reads the live registry" request, first run the old file with the registry emptied; if it stays green, say so in the PR body (the counterfactual did not fail) before committing the fixture. A full-suite red in an agentd control test under load passed alone while a review and CI ran concurrently: name it as load.

*Observed 2026-12-13 (python-dev)*
