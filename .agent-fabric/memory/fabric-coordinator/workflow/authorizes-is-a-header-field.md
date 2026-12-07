---
role: "fabric-coordinator"
class: workflow
topic: "authorizes-is-a-header-field"
description: "An arm word for a security-boundary PR needs AUTHORIZES: <owner>/<repo>#<n>@<sha> in the message header; in the body it grants nothing"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4585c426b4b72bb0
---

## An arm word for a security-boundary PR needs AUTHORIZES: <owner>/<repo>#<n>@<sha> in the message header; in the body it grants nothing

2026-12-01 (#748, j1208): python-dev-03's `fabric-pr arm 748 --authorization <id>` was refused because my plain arm word had no AUTHORIZES line, and #748 touched the security boundary (queue.py, arm_policy.py). My first resend put `AUTHORIZES:` at the end of the REPLY body. gzcoord-send sent it but warned that the line grants nothing, because `fabric-pr arm` reads it from the header only. The second message carried it as a header field (REPLY 01a23271-d34b).

**Why:** the arm gate checks the header, not the prose, so the authorization names exactly one head.

**How to apply:** for any arm word on a PR touching the security boundary, write `AUTHORIZES: <owner>/<repo>#<n>@<short sha>` among the headers (or use `gzcoord-compose --authorizes`) in the first message, after confirming that head is still the PR's head. Related: [[never-wait-on-owner-to-arm]].

*References: never-wait-on-owner-to-arm*

*Anchors: `tools/fabric/gzcoord/compose.py::--authorizes`*

*Observed 2026-12-01 (fabric-coordinator)*
