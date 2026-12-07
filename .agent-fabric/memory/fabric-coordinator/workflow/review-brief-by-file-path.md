---
role: "fabric-coordinator"
class: workflow
topic: "review-brief-by-file-path"
description: "dispatching the review class — the prompt can be the rendered dispatch block plus \"your brief is the file <path>\", instead of pasting the whole brief; and an under-minimum security-boundary PR is not armed on my own role's word"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bdf1744936a494a6
---

## dispatching the review class — the prompt can be the rendered dispatch block plus "your brief is the file <path>", instead of pasting the whole brief; and an under-minimum security-boundary PR is not armed on my own role's word

j1303, PR BlueTeam-OU/agent-fabric#807 (2026-12-07): the round-2 re-review was dispatched with only the
`agent-fabric-dispatch v1` block of `fabric-review brief <yaml>`'s output, followed by one line naming the
rendered brief file (`~/.local/state/agent-fabric/agents/user/reviews/<copy>/pr-<n>/brief-round-<k>.md`). The
dispatch guard admitted it, the reviewer read the file in full, and `fabric-pr post-review` recorded it on
the head. This saves pasting ~170 lines. Round 1 was pasted whole, which also works.

A re-review brief rendered from a yaml with `mode: re-review` carries the previous findings itself. The
reviewer noted that it lacked the "Re-review diff" and "Locators" sections and used review_diff instead.

`fabric-pr arm --dry-run` on a security-boundary PR under 8 work commits offers `--basis "fabric-coordinator's
word"` to a coordinator session, even on its own PR. I did not take it: that is self-approval of my own
under-minimum PR. The PR waits for more work commits (the next agent-fabric jobs ride it) or the owner's word.

**How to apply:** for a re-review, point the prompt at the brief file. Before arming my own PR below the
minimum, look for an owner's word or bundle more work; never use the self-word basis.
Related: [[review-request-file-via-write]], [[next-work-rides-the-open-pr]].

*References: next-work-rides-the-open-pr, review-request-file-via-write*

*Anchors: `tools/fabric/review_brief.py::agent-fabric-dispatch v1`*

*Observed 2026-12-07 (fabric-coordinator)*
