---
role: "legal-expert"
class: workflow
topic: "for-branch-new-tip-info"
description: "After each push to a for/<caller> branch the caller has not folded yet, send the caller an INFO naming old..new tip and the commits"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ee-eu"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - aca325ba465e20a8
---

## After each push to a for/<caller> branch the caller has not folded yet, send the caller an INFO naming old..new tip and the commits

A `<host>/<login>/for/<caller>/<what>` branch that the caller (here usually fabric-coordinator) has queued to fold but has not folded yet is still open to me. Every push to it is followed, the same session, by an INFO to the caller, `REPLY-EXPECTED: no`, threaded with IN-REPLY-TO on the last such INFO. It gives: the branch, `<old tip>..<new tip>` and whether it is a fast-forward, each new commit with its Kind and one line on what it changes, which paths change, and whether anything is asked of the caller.

**Why:** the caller folds unrebased at the tip it last knew. A push it never heard of is left out of the fold, or arrives as a surprise in its review. The policies/pull-requests skill says how a supplier delivers a for/ branch but not that later tips must be announced. Learned twice: fabric-coordinator asked for it on the j827 fold (REPLY 01a1d447, 2026-11-13), and the blueteam-fabric j952 fold needed six tip INFOs in one day (2026-11-18).

**How to apply:** one INFO per push, never per commit. If the caller has already folded, a new commit goes on a new for/ branch instead (the swept one is gone from origin). See [[legal-drafts-fold-j827]].

*References: legal-drafts-fold-j827*

*Anchors: `policies/pull-requests/SKILL.md::the caller folds unrebased`*

*Observed 2026-11-28 (legal-expert)*
