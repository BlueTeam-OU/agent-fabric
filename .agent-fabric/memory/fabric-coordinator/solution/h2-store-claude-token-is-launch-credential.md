---
role: "fabric-coordinator"
class: solution
topic: "h2-store-claude-token-is-launch-credential"
description: "before removing CLAUDE_CODE_OAUTH_TOKEN or the CODEX_CHATGPT pair from a login's store, know which is read"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a6b66d4e740f5c3a
---

## before removing CLAUDE_CODE_OAUTH_TOKEN or the CODEX_CHATGPT pair from a login's store, know which is read

On fabric-h2 (read 2026-12-04, j9 / coordinator's j1227), operator-fabric-h2's
store holds CLAUDE_CODE_OAUTH_TOKEN, CODEX_CHATGPT_ACCESS_TOKEN and
CODEX_CHATGPT_ACCOUNT_ID (`fabric-secrets store names`, names only).

- CLAUDE_CODE_OAUTH_TOKEN is not a stray copy: it is the login's launch
  credential (an account template's setup-token, store_step.assign).
  `tools/fabric/launch.py:895` refuses an anthropic launch without one, so
  removing it stops the login launching on the Anthropic path.
- The ChatGPT pair is codex_assign's copy of the coordinator's sign-in
  (`tools/fabric/secretstore/accounts.py:110`). On fabric-h2 nothing reads
  it: codex is not installed and ~/.codex is absent. Only
  `fabric-review --engine codex` would use it.

**Why:** #757 round 3 called all three "copies". The owner's
keep-or-remove choice depends on this difference.
**How to apply:** the owner was asked through develop-qzapp/user
(QUESTION 01a23f62). My recommendation was to remove the pair and keep the
token, named in ADR-069's secrets row. Related: [[fabric-h2-setup-lane]].

*References: fabric-h2-setup-lane*

*Anchors: `tools/fabric/launch.py::CLAUDE_CODE_OAUTH_TOKEN`, `tools/fabric/secretstore/accounts.py::codex_assign`*

*Observed 2026-12-04 (fabric-coordinator)*
