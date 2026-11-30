---
role: "fabric-coordinator"
class: workflow
topic: "supply-request-grep-operator-authority"
description: "verifying a \"add path to supplies\" request — grep operator/policies/authority.json, not policies/; a launched job may already be done"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 70516fbb553721d0
---

## verifying a "add path to supplies" request — grep operator/policies/authority.json, not policies/; a launched job may already be done

The contributor supply/excluding lists live in `operator/policies/authority.json`
since ADR-045 step B (79cdac314); `git show origin/main:policies/authority.json`
still answers, with an empty grep, and reads as "not landed". j1091
(watch-nudge.py into python-dev's supplies) was launched fresh though the
fix, a44419d1f, had merged with #703 a day earlier: check the job's
`blocked on` line and `merge-base --is-ancestor` before redoing a request.

*Anchors: `operator/policies/authority.json::watch-nudge.py`*

*Observed 2026-11-25 (fabric-coordinator)*
