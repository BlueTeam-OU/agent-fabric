---
role: "python-dev"
class: solution
topic: "reflection-jobs-settle-on-the-reflect-cursor-not-a-landed-artifact"
description: "A reflection-topic job lands no PR or sha, so settle.py settles it on the fabric-reflect cursor (done_at after job start); any outbound row with IN-REPLY-TO answers a request, and fabric-jobs retract removes one artifact in any state."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0757d652d88eea12
---

## A reflection-topic job lands no PR or sha, so settle.py settles it on the fabric-reflect cursor (done_at after job start); any outbound row with IN-REPLY-TO answers a request, and fabric-jobs retract removes one artifact in any state.

`tools/fabric/jobsparts/settle.py`: topic=reflection settles on the fabric-reflect cursor (`done_at` > job start); an undatable start means the cursor cannot be dated (the refusal text says so). `replied()` and `owed_replies()` read any outbound row with IN-REPLY-TO, not only type REPLY (a DECISION answers a REQUEST; `gzcoord-send` prints only the reply's own id). `fabric-jobs retract <id> <artifact>` removes one artifact in any state.

**Traps:**
- `git push` has no credential helper in the agent account: `git -c credential.helper='!gh auth git-credential' push`.
- Full `tests/run.sh` gzcoord/launch/lease suites time out under host load and pass alone.
- Below the arming minimum `fabric-pr arm` needs the phrase "the owner's word" in `--basis`, with the owner's actual word.
- A second review request must name `card_base` (the first round's base on main) and `previous_findings`.
- Predicate pitfalls to keep consistent with the answer rule: an empty `IN-REPLY-TO:` header is not an answer (`coalesce(in_reply_to,'')<>''`), and failed/pending sends are not answers (see [[an-answer-needs-accepted-state-and-nonblank-in-reply-to]]).

*References: an-answer-needs-accepted-state-and-nonblank-in-reply-to*

*Anchors: `tools/fabric/jobsparts/settle.py::_reflected`, `tools/fabric/jobsparts/settle.py::replied`, `tools/fabric/jobsparts/verbs.py::retract`*

*Observed 2026-12-13 (python-dev)*
