---
role: "fabric-coordinator"
class: workflow
topic: "authorizes-is-a-header"
description: "An arm word (AUTHORIZES) sent in a REPLY section grants nothing; compose it with gzcoord-compose --authorizes"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 60790deef2b3ee19
---

## An arm word (AUTHORIZES) sent in a REPLY section grants nothing; compose it with gzcoord-compose --authorizes

`fabric-pr arm --authorization <id>` reads `AUTHORIZES: <owner>/<repo>#<n>@<sha>` from the message HEADER only. Put in the REPLY: section, gzcoord-send sends it anyway and warns afterwards: the word is void and a second message is needed (j207, PR 866, 2026-12-11: 01a264bb-773d void, 01a264bb-9dd7 the real one).

**Why:** the header is what arm parses; a section line is just prose.
**How to apply:** for any arm word, `gzcoord-compose REPLY --to <login> --in-reply-to <id> --authorizes <repo>#<n>@<sha> -o <file>`, fill REPLY:, then send. Related: [[arming-word-dry-run-any-owner]], [[message-body-via-write-not-heredoc]].

*References: arming-word-dry-run-any-owner, message-body-via-write-not-heredoc*

*Anchors: `bin/gzcoord-compose::--authorizes`*

*Observed 2026-12-11 (fabric-coordinator)*
