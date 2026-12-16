---
role: "fabric-coordinator"
class: workflow
topic: "new-login-launch-provider-declare-in-profile"
description: "a new login provisioned without a Claude account records openrouter (ori); the owner wants new agents on anthropic Claude Code — declare launch_provider in blueteam-fabric routing/profiles.json agents.<login>"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2758086a2d904f57
---

## a new login provisioned without a Claude account records openrouter (ori); the owner wants new agents on anthropic Claude Code — declare launch_provider in blueteam-fabric routing/profiles.json agents.<login>

"ori" is the OpenRouter broker (`ori claude`); the launcher defaults to
`--provider openrouter`. new_agent's step 6b records the first launch's
provider: `anthropic` with a Claude account, `openrouter` under
`--no-claude-account` (runtime/provisioning/README.md). The owner,
2026-12-15, about platform-ops-gzapp (j271): "the new agent should start
with anthropic claude code harness, not with ori".

**Why:** a login provisioned before its Claude account exists lands on the
broker by default, and nobody notices until the owner sees it.

**How to apply:** for a new login, add `agents.<login>.launch_provider:
"anthropic"` in blueteam-fabric `routing/profiles.json` (the declaration
outranks the account's launch-provider.json, as for language-culture-*),
and ask the owner for the Claude account assignment in the same step.
Reading another account's state file via sudo is refused by auto mode;
the declaration makes the record moot.

*Anchors: `agent-fabric:tools/fabric/launcher/argv.py::"openrouter"`, `blueteam-fabric:routing/profiles.json::launch_provider`*

*Observed 2026-12-15 (fabric-coordinator)*
