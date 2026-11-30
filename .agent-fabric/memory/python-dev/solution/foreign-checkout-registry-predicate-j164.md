---
role: "python-dev"
class: solution
topic: "foreign-checkout-registry-predicate-j164"
description: "j164 #648: judging \"another repository's checkout\" for jobs; registry resolver over every remote, lint bans project names in tools/, post-review needs a verbatim file"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0a52a8cf3a05ba14
---

## j164 #648: judging "another repository's checkout" for jobs; registry resolver over every remote, lint bans project names in tools/, post-review needs a verbatim file

#648 (merged fd877c92): pause adopts a checkout's branch only when shown to be the job's own repository; switch and `project --forget-checkout` refuse a record shown to be another project's.

- A pre-j164 pause wrote `working_copy == worktree == foreign`, so comparing the worktree with the working copy proves nothing. The witness is the registry: `workingcopy.project_for_remote` over every listed remote, asking both the configured URL (`git config remote.origin.url`) and the resolved one (`remote get-url`). True / False only when it names another registered project / None otherwise. `artifacts.registry_repos` keeps only the first remote of a project and is wrong for this (review F6).
- The refusal must name a repair the repair verb accepts: with a foreign working copy it asks for `<a checkout of PROJECT>`, never the foreign DIR (review F5).
- `tools/` is generic: a comment naming a managed project (even in a "why") fails `tests/test_roots_readers.py` (lint in a clone) and platform-smoke red. Run that suite, not only lint on the tree, before push.
- Test world origins are local paths, so a registry-based predicate is never reached there; the tests set a github URL plus `url.<bare>.insteadOf` to keep fetch local.
- Review rounds took four dispatches; each needs a verbatim report file for `fabric-pr post-review N < file`; a comment-only fix commit still needs its own review of the head. Push needed `git -c credential.helper= -c credential.helper='!gh auth git-credential' push`.
- The repair for the incident jobs exists only after the coordinator distributes; the steps went to the reporting agent as an INFO, the distribution ask as a REQUEST.

**Why:** a project-level repair verb that a review showed would refuse its own printed command, and a CI red from a comment.
**How to apply:** any check of "is this checkout of that project" goes through the registry resolver over both URLs; unknown stays None.

*Anchors: `tools/fabric/jobsparts/branching.py::checkout_of_project`, `tools/fabric/workingcopy.py::project_for_remote`*

*Observed 2026-11-18 (python-dev)*
