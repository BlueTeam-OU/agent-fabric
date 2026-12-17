---
role: "fabric-coordinator"
class: solution
topic: "worktree-memory-never-split"
description: "A memory under ~/.claude/projects/<worktree slug>/memory is a session's stray write, not the harness's choice; the harness always names the main checkout's dir"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 54d696bbe66cf166
---

## A memory under ~/.claude/projects/<worktree slug>/memory is a session's stray write, not the harness's choice; the harness always names the main checkout's dir

On 2.1.322 and 2.1.332 every linked-worktree session's harness `# Memory` section names the MAIN checkout's dir, in drain-wc as in projects/. The 13 files found under worktree slugs on 2026-12-11 came from `fabric-status` before 61ff12b64, which printed the worktree slug, and later from sessions guessing the path from their cwd or scratchpad slug (j136, j138). Neither the switch memory check nor the drain reads a worktree slug.

**Why:** j184 was filed on the opposite premise. Reading what the session was told, at the "persistent file-based memory at" line in the transcript, showed it was wrong.

**How to apply:**
- Write memory only to the path in the `# Memory` section, never one derived from cwd.
- To find stragglers, run `ls -d ~/.claude/projects/*-j*/memory`. On 2026-12-11 all 11 were moved to a session scratch path. Their real facts already had copies in the main dirs. One of them, switch-memory-check-per-job-copy, was wrong: it said to write into the worktree slug, and it caused strays.
- The guard is merged in #864 (j317, python-dev-01): switch refuses a new file under the worktree slug, and `--no-memory` does not lift it.
- The record is docs/live-checks/2026-12-11-worktree-memory-split-cause.md (fd5c21cb7, on #863).

Related: [[switch-prefers-unblocked-over-blocking]]

*References: switch-prefers-unblocked-over-blocking*

*Anchors: `tools/fabric/layout.py::def main_checkout`, `tools/fabric/jobsparts/settle.py::def memory_changed`*

*Observed 2026-12-10 (fabric-coordinator)*
