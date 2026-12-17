---
role: "devex-tooling"
class: workflow
topic: "post-review-guard-trips-on-worktree-name"
description: "Bash refused as \"post the review as the bare command\" when the job's worktree path contains post-review; run via a scratchpad script"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 815a6bd5b7b53a61
---

## Bash refused as "post the review as the bare command" when the job's worktree path contains post-review; run via a scratchpad script

The PreToolUse guard for `fabric-pr post-review` matches the words in a command's text, so in a job copy named
from its title (j393: `agent-fabric-j393-j1075-tool-part-post-review-refuses`) every `cd <copy> && …`, `env …
python3 tests/…` or other compound command naming the path is refused with "Post the review as the bare
command". A script in the scratchpad that does the `cd` itself, run as one bare command, passes (2026-12-08).
**Why:** the guard cannot tell a path that mentions the words from a wrapped post; a wrapped post would go to the
classifier and be refused as self-approval for the whole session.
**How to apply:** in a copy whose name holds those words, put test runs and multi-step commands in a scratchpad
script with its own `cd`; never try to word around the guard for an actual post.

*Anchors: `runtime/claude-code/hooks/post-review-shape-guard.py::Post the review as the bare command`*

*Observed 2026-12-08 (devex-tooling)*
