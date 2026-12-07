---
role: "fabric-coordinator"
class: workflow
topic: "arm-word-needs-authorizes-header"
description: "Giving another agent the word to arm below the minimum: a REPLY/DECISION with the AUTHORIZES header (gzcoord-compose --authorizes <repo>#<n>@<head>), never a plain REQUEST"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "blueteam-accounting"
    working_copy: "blueteam-accounting"
derived_from:
  - 44f0b1c9d63873a3
---

## Giving another agent the word to arm below the minimum: a REPLY/DECISION with the AUTHORIZES header (gzcoord-compose --authorizes <repo>#<n>@<head>), never a plain REQUEST

2026-12-01: I gave python-dev-02 the word to arm agent-fabric#745 (5 work < 8) as a REQUEST. Its `fabric-pr arm`
refused it and asked for a REPLY or DECISION carrying the header line `AUTHORIZES: BlueTeam-OU/agent-fabric#745@6ae77d34`.
That line, passed as `--authorization <message-id>`, is the word. The working form is
`gzcoord-compose REPLY --to <login> --authorizes <owner/repo>#<n>@<head8> …`. A grant written in a body section is refused
(tools/fabric/gzcoord/send.py:500).

**Why:** the word is pinned to one head, so a later push needs a new word.

**How to apply:** send the AUTHORIZES REPLY directly, and only once the head is final (after its review fixes).
For blueteam-accounting#3 the owner's word was given 2026-12-01; send the accountant the AUTHORIZES line when it
reports the reviewed head.

*Observed 2026-12-01 (fabric-coordinator)*
