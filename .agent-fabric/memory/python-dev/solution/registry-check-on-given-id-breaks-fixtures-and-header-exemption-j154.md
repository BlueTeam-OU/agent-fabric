---
role: "python-dev"
class: solution
topic: "registry-check-on-given-id-breaks-fixtures-and-header-exemption-j154"
description: "j154 #677: refusing unregistered project ids broke five jobs suites; sender add of a REQUEST must stay exempt; git commit/merge/push with $HOME in the command is refused by the job guard"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6cc714f9d884280a
---

## j154 #677: refusing unregistered project ids broke five jobs suites; sender add of a REQUEST must stay exempt; git commit/merge/push with $HOME in the command is refused by the job guard

j154 (PR 677): `add --project` and `project` refuse an id the registry was read not to hold
(`tools/fabric/jobsparts/records.py::registered`, `require_registered`).

- Existing jobs suites named fake ids (`proj`, `elsewhere`, `fixture`, `unregistered`) against a
  populated registry; they now need those ids in the fixture operator (`write_operator_projects`).
  A registry with no projects (stripped tree) must refuse nothing, so tests that pass in a stripped
  tree hide this: run them with the engine tree's registry.
- The sender's `jobs-add --owner ... -- "<subject> (REQUEST id)"` carries the id the message headers
  named and is exempt; the review found the first draft refused it (`verbs.add` top). Exempt by the
  same shape that picks `SENDER_ADD_LABEL`.
- The mutation per clause takes ~10 min a run (test_jobs_switch); script them in one background
  python file with a backup of the source, five mutations, restore, cmp.
- A command that commits, merges or pushes and contains `$HOME`/`$TMPDIR` is refused by the job
  copy guard ("a directory this guard does not resolve"); keep those commands variable-free.
- `fabric-pr post-review` refuses a report whose brief base is not an ancestor of the head: the
  brief's base is the local origin/main at render time, so merge main again and re-render.

**Why:** each cost a round. **How to apply:** before refusing ids in a CLI, grep the tests for the
ids they give, and list every caller that passes a value it did not choose.

*Anchors: `tools/fabric/jobsparts/records.py::require_registered`*

*Observed 2026-11-21 (python-dev)*
