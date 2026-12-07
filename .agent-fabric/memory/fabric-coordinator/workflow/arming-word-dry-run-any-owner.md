---
role: "fabric-coordinator"
class: workflow
topic: "arming-word-dry-run-any-owner"
description: "before giving an arming word on a contributor's PR, read its gate with fabric-pr arm <n> --dry-run --any-owner"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1049fca3bd061a70
---

## before giving an arming word on a contributor's PR, read its gate with fabric-pr arm <n> --dry-run --any-owner

`fabric-pr arm <n> --dry-run` on another session's PR stops at "never arm
another session's PR" and shows nothing of the gate. Adding `--any-owner`
(allowed to the arming authority) prints the full gate: security-boundary
files, review on head, and every open finding with the exact
`--defer "<head8>:F<n>" "<why>"` it needs. Seen on PR 783 (j35, 2026-12-04).

**Why:** the word I send must name each deferral the arm will demand; guessing
it costs the contributor another round-trip.
**How to apply:** for a REQUEST asking for an arming word, run the
`--any-owner` dry-run, put each refused finding into the reply as a ready
`--defer` with its reason, and close the job with the reply
([[close-job-when-reply-is-the-acceptance]]).

The word is a REPLY whose **header** carries
`AUTHORIZES: <owner>/<repo>#<n>@<full head sha>`; `fabric-pr arm` refuses a
word that only names the PR in its body (783: 01a24253 refused, 01a24256
with the header armed it, 2026-12-04, j37). Put the header in the first
send.

*References: close-job-when-reply-is-the-acceptance*

*Anchors: `tools/fabric/github/arm.py::any-owner`*

*Observed 2026-12-04 (fabric-coordinator)*
