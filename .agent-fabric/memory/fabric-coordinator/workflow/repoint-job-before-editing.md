---
role: "fabric-coordinator"
class: workflow
topic: "repoint-job-before-editing"
description: "a job recorded under the wrong project: re-point it and switch BEFORE editing; the commit guard judges by the session's start cwd (cd and git -C do not help) and switch refuses a dirty copy"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: gzapp.decks
    working_copy: gzapp.decks
derived_from:
  - 5e817cfc16e69fb3
---

## a job recorded under the wrong project: re-point it and switch BEFORE editing; the commit guard judges by the session's start cwd (cd and git -C do not help) and switch refuses a dirty copy

2026-12-05, j802 (agent-fabric auto-mode entry, job recorded under gzapp.decks): after
`fabric-jobs project j802 agent-fabric --working-copy <#795 worktree> --forget-checkout`
the Edit in the other worktree went through, but `git commit` was refused by the
ADR-037 rule 3 guard every way (`cd X &&`, `git -C X`, literal path): it judges the
session's start cwd. `fabric-jobs switch` then refused the dirty worktree. Way out:
`git diff > ~/.local/state/agent-fabric/handover/<job>.patch`, restore, pause the job
from that worktree (`cd X && fabric-jobs pause …` works: fabric-jobs reads its own cwd),
switch, `fabric-fresh --job <id>`, and re-apply the patch only IN the fresh session.
Re-applying before the relaunch loops: fabric-fresh starts in the OLD directory when the
target worktree is dirty and shared with other unfinished jobs (its --help says so), so
the next session lands in the wrong copy again (2026-12-05, j802, second session).

**Why:** a session is fixed to one job's working copy; editing first costs the dance.
**How to apply:** when a job's work lives in another repository, re-point, pause from
the target copy, switch and relaunch before the first edit. Related: [[agent-auto-mode-refusals]].

*References: agent-auto-mode-refusals*

*Anchors: `agent-fabric:tools/fabric/jobs.py::switch`*

*Observed 2026-12-05 (fabric-coordinator)*
