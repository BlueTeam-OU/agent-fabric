---
role: "fabric-coordinator"
class: workflow
topic: "drain-reset-to-pr-base-not-head"
description: "re-running a drain after its commit is on the branch: reset the fabric's memory dirs to the PR base, never HEAD, or the same-stamp report refuses with REPLACED SECTION STANDS"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b0d95052157c7ef4
---

## re-running a drain after its commit is on the branch: reset the fabric's memory dirs to the PR base, never HEAD, or the same-stamp report refuses with REPLACED SECTION STANDS

j93, 2026-12-07: after #813's drain commit 03a4c1f59 was on the branch, a
re-run for review fixes reset `.agent-fabric/memory` and `operator/memory`
with `git checkout -- <dirs>` (HEAD). HEAD's last-drain-report.json already
carried stamp 2026-12-07 and its applied_corrections, so the re-run merged
into it, and every section a removed correction had replaced was refused:
REPLACED SECTION STANDS, 6 runs exit 1, files written. Cost one 1.5 h run.

**How to apply:** reset the fabric worktree's memory dirs to the PR's base:
`git restore --source=<merge-base> --staged --worktree -- .agent-fabric/memory operator/memory; git reset -q`,
then `git clean -fd` on them, and check `git diff --quiet <merge-base> -- <dirs>`.
Project clones carry no drain commit until their half opens, so HEAD is right there.
The re-run's result is then committed on top of the drain commit as an Answers commit.
Related: [[drain-pre-750-drops-recollide]], [[drain-on-h2-needs-hygiene-checkouts]].

Resetting the dirs to the base is not enough either (same day, second
try): the superseded_harvests guard (#660) reads each slice's git log,
which still holds the drain commit, so every claim equal to what that
commit wrote is "a text an earlier commit held … not written" (db-admin
reply-only-job-close and ~300 more dropped). Re-run on a temporary branch
in the same worktree (the commit guard refuses another worktree): switch to
the pre-drain commit, cherry-pick the non-memory commits, run, commit there,
switch back and `git restore --source=<tmp> -- <dirs>` into an Answers commit.

*References: drain-on-h2-needs-hygiene-checkouts, drain-pre-750-drops-recollide*

*Anchors: `tools/fabric/assemble.py::REPLACED SECTION STANDS`*

*Observed 2026-12-07 (fabric-coordinator)*
