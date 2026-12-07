---
role: "python-dev"
class: solution
topic: "tidy-main-clone-rulings-j200"
description: "when changing fabric-jobs tidy holds or arming a PR below the minimum: main-clone release rule, kept-line wording, and the AUTHORIZES header arm needs"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5466bc18d66fe8f0
---

## when changing fabric-jobs tidy holds or arming a PR below the minimum: main-clone release rule, kept-line wording, and the AUTHORIZES header arm needs

`fabric-jobs tidy` (tools/fabric/jobsparts/tidy.py): `held_paths` returns `(held, released)`; only an ACTIVE job holds a main clone (`.git` a directory), whichever field names it; a linked worktree (`.git` a file) is held in every open state. A released clone is still kept when a process of the uid has its cwd in it (`lt.live_procs`, pid+comm), and the line names `process <pid> (<comm>) stands in…` or `process table unreadable (<cause>); a process may stand…` — never the job, and never a claim of a process that was not seen.

**Why:** a read-back job queued behind others pinned a project's whole build output.
**How to apply:** tests that expected a non-active job to hold a *main clone* must use a linked worktree (`git worktree add`) for the control. A coordinator's relayed word in a REPLY is not enough below the 8-commit minimum: `fabric-pr arm` refuses until a message with a header line `AUTHORIZES: <repo>#<n>@<head8>` arrives; ask for it with a REQUEST, then `arm --authorization <id> --basis …`. A redundant filter (released minus held) survived the mutation pass: drop code a mutation cannot fail. Push needs the gh credential helper; commits need a `Kind:` trailer (add it in the message, a `-m` subject alone is refused).

*Anchors: `tools/fabric/jobsparts/tidy.py::def standing`, `tools/fabric/jobsparts/tidy.py::released`*

*Observed 2026-12-01 (python-dev)*
