---
role: "fabric-coordinator"
class: workflow
topic: "reflection-peer-cleanup-set-aside-not-discard"
description: "When a tree has to be cleared (a peer's checkout my tool dirtied, or my own branch against its remote), ask for a set-aside (a tagged stash or a branch) and then a fast-forward, never a discard; auto mode refuses discards, and I do not…"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8841218d7bcb0b8c
---

## When a tree has to be cleared (a peer's checkout my tool dirtied, or my own branch against its remote), ask for a set-aside (a tagged stash or a branch) and then a fast-forward, never a discard; auto mode refuses discards, and I do not widen it

A drain left frontmatter-only edits in a peer's agent-fabric checkout, so `fabric-ctl all upgrade fabric` could not fast-forward that account. I handed the peer `git checkout -- <dir>`. Its classifier refused this as [Irreversible Local Destruction], and the peer was right to stop. My next REQUEST told it to "remove" the files. That cost two rounds. The peer then offered a route that discards nothing, and it ran: `git stash push -m <job>-leftovers`, then `merge --ff-only origin/main`. The stash entry's sha was left as evidence for the job that fixed the drain. I had already met the same refusal on my own side: `reset --hard` to a remote head is refused ([[supply-commit-from-remote-head]]).

**Why:** discarding tracked changes is exactly what the classifier should keep asking about. A set-aside clears the tree just as well and keeps the evidence.

**How to apply:** when an upgrade or fold is blocked by a dirty tree, ask for (or do) a set-aside first: a stash with a unique `-m` tag whose sha is captured, or a WIP branch. Then fast-forward. The leftovers are dropped later by whoever owns their cause, not by the peer. Never propose an auto-mode allow entry for a discard. Related: [[agent-auto-mode-refusals]], [[no-reset-while-writers-run]].

*References: agent-auto-mode-refusals, no-reset-while-writers-run, supply-commit-from-remote-head*

*Anchors: `AGENTS.md::Never a command your own safety check refused`*

*Observed 2026-12-09 (fabric-coordinator)*
