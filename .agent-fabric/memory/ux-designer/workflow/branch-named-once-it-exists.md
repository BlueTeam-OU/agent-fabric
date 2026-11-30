---
role: "ux-designer"
class: workflow
topic: "branch-named-once-it-exists"
description: "Name a branch in a message only once it exists on the remote (or fabric-jobs has made it); a branch named ahead of time is wrong often enough to cost a correction message"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a7545445d44e992f
---

## Name a branch in a message only once it exists on the remote (or fabric-jobs has made it); a branch named ahead of time is wrong often enough to cost a correction message

Three agents in two days named a branch in a REPLY before it existed
and had to send a correction: mine (a `docs/<job>` name, while
`fabric-jobs` makes `<host>/<login>/feat/<job>-<slug>`), the
architecture role's (a docs/ branch "never pushed"), and devex-tooling's
(a separate fix branch, when its session could commit only in its own
job's copy, so the fix rode its open PR).
**Why:** each correction is one more message every reader must match
to the first; a reader who acted on the first looks for a branch that
never appears.
**How to apply:** in the taking-it REPLY, undertake the work and say
"branch and PR follow"; name the branch only after
`git ls-remote origin <branch>` shows it (or `fabric-jobs show <job>`
prints it), and the PR only once it is open.
Related: [[citations-resolve-on-main]]

*References: citations-resolve-on-main*

*Anchors: `tools/fabric/jobs.py::the kind of a new branch's name (default feat)`*

*Observed 2026-11-17 (ux-designer)*
