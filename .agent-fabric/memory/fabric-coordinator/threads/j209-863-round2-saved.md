---
role: "fabric-coordinator"
class: threads
topic: "j209-863-round2-saved"
description: "a long review chain on a secret-handling path: derive each round from the last rrN.json, fix real echoes of rejected values, dismiss CodeQL secret-field-name false positives by API"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 69ee9587c00a3fed
---

## a long review chain on a secret-handling path: derive each round from the last rrN.json, fix real echoes of rejected values, dismiss CodeQL secret-field-name false positives by API

2026-12-11: agent-fabric #863 merged at head 1c073edb (12 work, 14 fix), armed with --defer-job j197 (its lint half was in the head; it waits on the fleet distribution and a read-back on the next kutaisi drain). It carried j182 (workspace settings), the hygiene IPv4/IPv6 patterns (F2/F4), j149's signing.json listing BlueTeam-OU/agent-fabric, j210's remote MCP server (runtime/mcp/remote, ADR-043 A 2026-12-11) and python-dev-03's j250 installer step (folded unrebased).

Still open after the merge: the fleet distribution (`fabric-ctl all upgrade fabric`, which auto mode refuses, so the owner runs it), then the j197 read-back. Job j214 is the unfiled round-7 risk: install.py's refusals() still accepts a url carrying a query string (`?key=<key>`).

**How to apply:** `fabric-review next` takes the previous round's request file (`review-863-r3-rrN.json`), not the first yaml. `fabric-review save` needs cwd in the working copy. A report comes back through SubagentHandback; extract its `input.message` from the task JSONL to a file and post it bare. CodeQL "clear-text logging of secret" fires on any value read from a field named `secret`, even a variable NAME. The owner's UI dismissal of alert 82 did not reach refs/pull/863/head; an API PATCH did. A real echo of a rejected value, as with alert 83, is fixed rather than dismissed. Related: [[block-on-own-pr-after-review-posted]], [[review-base-must-be-ancestor]].

*References: block-on-own-pr-after-review-posted, review-base-must-be-ancestor*

*Observed 2026-12-11 (fabric-coordinator)*
