---
role: "fabric-coordinator"
class: solution
topic: "live-checks-path-is-operator"
description: "git add docs/live-checks/<file> fails 'beyond a symbolic link' — docs/live-checks links to operator/docs/live-checks; stage the operator/ path"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 95b914c93b120b7b
---

## git add docs/live-checks/<file> fails 'beyond a symbolic link' — docs/live-checks links to operator/docs/live-checks; stage the operator/ path

In agent-fabric, `docs/live-checks` is a symlink to `../operator/docs/live-checks` (seen 2026-12-03, j1243, commit 1ab4e06dc).
Writing through the link works, but `git add docs/live-checks/<f>.md` is refused with "pathspec … is beyond a symbolic link".
Stage `operator/docs/live-checks/<f>.md` instead.

*Anchors: `docs/live-checks`*

*Observed 2026-12-03 (fabric-coordinator)*
