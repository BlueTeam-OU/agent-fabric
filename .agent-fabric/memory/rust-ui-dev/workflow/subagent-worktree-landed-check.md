---
role: "rust-ui-dev"
class: workflow
topic: "subagent-worktree-landed-check"
description: "a leftover worktree-agent-* branch shows \"commits on no remote\" even when its work landed by cherry-pick; how to prove it landed before removing it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7a8f7731a0529e08
---

## a leftover worktree-agent-* branch shows "commits on no remote" even when its work landed by cherry-pick; how to prove it landed before removing it

fabric-branches reports a subagent worktree (.claude/worktrees/agent-*, branch worktree-agent-*) as "N commit(s) on no remote" and keeps it, because the session cherry-picks or re-commits a subagent's work rather than merging its branch, so the shas never reach main. Met in the 2026-12-01 hygiene round: three such worktrees in the InterWeave clone, all with every commit already on main.

**Why:** sha ancestry cannot answer "did this land"; the subject can, and for uncommitted leftovers so can the added lines.

**How to apply:** for each commit, `git log origin/main --fixed-strings --grep="<subject>"` (one hit = landed). For uncommitted changes, `git apply --check` against main is useless once main has moved; instead count which added lines (25+ chars) already appear in main's version of the same file (92 % and 97 % then, the misses being later-reworded comments and tests). Save the diff under ~/scratch before `git worktree remove --force` and `git branch -D`. Never do this for another login's worktree.

*Anchors: `agent-fabric:bin/fabric-branches::on no remote`*

*Observed 2026-12-01 (rust-ui-dev)*
