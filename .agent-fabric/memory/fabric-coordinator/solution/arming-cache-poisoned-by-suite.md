---
role: "fabric-coordinator"
class: solution
topic: "arming-cache-poisoned-by-suite"
description: "fabric-git-rules says \"the engine's git.md\" for a repo that has repos/<repo>.git.md — the suite (test_arm_cli) overwrote the account's arming-cache; fabric-pr gate <n> refreshes it"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - dd0df20a623f5c8f
---

## fabric-git-rules says "the engine's git.md" for a repo that has repos/<repo>.git.md — the suite (test_arm_cli) overwrote the account's arming-cache; fabric-pr gate <n> refreshes it

tests/test_arm_cli.py strips AGENT_FABRIC_* but keeps HOME/XDG_STATE_HOME, so a suite run writes the
account's real `arming-cache/gzapi-org/gzapp.json` (git_md "absent", policy from the mock) and adds ~155
rows to gh-ledger.jsonl. Measured 2026-12-13: present -> absent after one run; with XDG_STATE_HOME at a
scratch dir both stayed untouched. Ledger tell: 0.03 s calls, POST statuses/abcdef… fake shas.

Restore: `fabric-pr gate <any PR number of the repo>` (merged PRs work) re-reads the policy and git.md;
nothing else refreshes it without a PR. Fix queued as j273 (REQUEST python-dev-01: tests/run.py pins
state). j83 follow-up REQUESTs (01a27011-*) gate deletions on fabric-git-rules line 1.

*Anchors: `tests/test_arm_cli.py::AGENT_FABRIC_`, `tools/fabric/github/arm_policy.py::write_threshold_cache`*

*Observed 2026-12-13 (fabric-coordinator)*
