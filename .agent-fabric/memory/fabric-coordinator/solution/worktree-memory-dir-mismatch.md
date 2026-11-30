---
role: "fabric-coordinator"
class: solution
topic: "worktree-memory-dir-mismatch"
description: "a session in a git worktree: Claude Code's memory dir is the main checkout's slug, the fabric derives the worktree's — {memory_dir} fill and fabric-status disagree"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 593e6666e84c39fb
---

## a session in a git worktree: Claude Code's memory dir is the main checkout's slug, the fabric derives the worktree's — {memory_dir} fill and fabric-status disagree

Observed 2026-11-21 (j756) on 2.1.322: a session launched in the worktree ~/projects/agent-fabric-j718-owner-s-rule-2026-11-09 received the memory dir ~/.claude/projects/-home-user-projects-agent-fabric/memory/ (the repository's main checkout), while tools/fabric/layout.py default_memory_dir and fabric-status's memory line name -home-user-projects-agent-fabric-j718-owner-s-rule-2026-11-09/memory. Consequences: a localized harness replacement fills {memory_dir} with a dir the harness does not use, and fabric-status's "written since the last drain" counts the wrong dir. `fabric-jobs switch`'s memory check is NOT affected: it found the main-checkout dir (11-21, j1028). Recorded in docs/live-checks/2026-11-21-claude-code-harness-prompt.md; fix queued as a job. Related: [[coordinator-memory-lands-in-cwd-project]], [[harness-capture-model-dependent]].

*References: coordinator-memory-lands-in-cwd-project, harness-capture-model-dependent*

*Observed 2026-11-21 (fabric-coordinator)*
