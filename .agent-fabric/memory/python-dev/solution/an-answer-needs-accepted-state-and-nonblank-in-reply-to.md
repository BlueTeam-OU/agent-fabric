---
role: "python-dev"
class: solution
topic: "an-answer-needs-accepted-state-and-nonblank-in-reply-to"
description: "In settle.py an outbound row answers a request only if its state is accepted and in_reply_to is non-blank (_ANSWERS, shared by replied and owed_replies); failed, pending and empty-header sends answer nothing."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 45c84d893b18ddd7
---

## In settle.py an outbound row answers a request only if its state is accepted and in_reply_to is non-blank (_ANSWERS, shared by replied and owed_replies); failed, pending and empty-header sends answer nothing.

One predicate, `_ANSWERS` in `tools/fabric/jobsparts/settle.py` (outbound, `state='accepted'`, non-blank `in_reply_to`), is used by both `replied()` and `owed_replies()`; do not give the two readers separate filters. Test helper `World.journal` takes "out" (accepted), "out-failed", "out-pending"; a bare pending row is not an answer.

**Re-review mechanics:** a re-review of a fix range needs `card_base:` (the first round's base) in the request yaml, because the fix base is not on main. Pushing disarms an armed PR, so a lone P3 found after arming is carried and named, not fixed.

**Known gaps to check against the tree:** `policies/agent-jobs/SKILL.md` wording on what counts as an answer, and docstrings that omit that the owed window starts at the earlier of job and session start and that an undated row is owed. See [[blocker-and-settle-readers-share-one-answer-predicate]].

*References: blocker-and-settle-readers-share-one-answer-predicate*

*Anchors: `tools/fabric/jobsparts/settle.py::_ANSWERS`*

*Observed 2026-12-13 (python-dev)*
