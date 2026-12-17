---
role: "fabric-coordinator"
class: workflow
topic: "short-message-id-resolve-from-arrivals"
description: "a job title cites a GZCoord id by its 8-hex prefix; compose refuses it as IN-REPLY-TO — resolve the full UUID from the state dir's arrival rows"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a40c352bdae1551b
  - df20a7d18ac8549e
---

## a job title cites a GZCoord id by its 8-hex prefix; compose refuses it as IN-REPLY-TO — resolve the full UUID from the state dir's arrival rows

Job titles carry message ids shortened to 8 hex (e.g. "REPLY 01a230d6"); `gzcoord-compose --in-reply-to`
refuses a prefix. `grep -rlE '<prefix>-[0-9a-f-]{27}' ~/.local/state/agent-fabric/agents/<login>/` finds every
candidate and the log that holds it (j1190: three ids shared one prefix): `gzcoord-arrivals.jsonl` /
`gzcoord-shown.jsonl` = received, `gzcoord-sent.jsonl` = mine, agentd `op":"presence"` rows = control traffic.
Confirm with `gzcoord-inbox --replay <id>` to a file and its `FROM:` line. (j1190, 2026-12-07)
An 8-hex UUIDv7 prefix is a ~1 min window: j1378 matched dozens. Filter the rows by the type named in the job
(`grep QUESTION interweave/inbox.jsonl`) — only that log held it there, not gzcoord-arrivals. (j1378, 2026-12-09)

*Anchors: `communication/gzcoord/i18n/en-US.json::validate.id-not-minted`*

*Observed 2026-12-09 (fabric-coordinator)*
