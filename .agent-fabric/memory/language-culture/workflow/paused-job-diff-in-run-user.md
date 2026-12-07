---
role: "language-culture"
class: workflow
topic: "paused-job-diff-in-run-user"
description: "Uncommitted work set aside for a switch is in /run/user/<uid>/<job>/; the fresh session restores it with git apply"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "language-culture-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric-j196-ge"
derived_from:
  - 199a9329edc6af27
---

## Uncommitted work set aside for a switch is in /run/user/<uid>/<job>/; the fresh session restores it with git apply

When a session finishes the work but the hook refuses its commit (ADR-037 rule 3: the commit
belongs to a fresh session), and `fabric-jobs switch` asks for a clean copy, the change is set
aside as a diff in `$XDG_RUNTIME_DIR/<job>/` (`/run/user/<uid>/<job>/*.diff`) and the worktree is
cleaned. The fresh session then sees a clean tree that contradicts the job's note ("translation
done uncommitted"). Find the diff's path in the day's notes, then `git apply --check` and
`git apply`, lint and commit. Do not translate it again. j196, 2026-12-07, commit 20db2ae49.

*Anchors: `tools/fabric/jobsparts/settle.py::working copy clean`*

*Observed 2026-12-07 (language-culture)*
