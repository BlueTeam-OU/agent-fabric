---
role: "fabric-coordinator"
class: workflow
topic: "blocker-job-may-carry-the-fix"
description: "a job blocked on another agent's job may already be fixed by it — grep main for the fix before starting"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1dd9152ceae6bd16
  - 2e1ebdbdaf0022d9
  - fad24c94a90831c4
---

## a job blocked on another agent's job may already be fixed by it — grep main for the fix before starting

A job of mine blocked on another agent's job (`blocked on: job:<login>/<j>`) can be
done by that job: j696 (the launcher's RESTART NOT COMPLETED text naming fabric-fresh
at a bare shell) was blocked on python-dev-01's j224, whose PR #547 changed the same
lines (6b18e84c, with a test case at tests/test_launch_cli.py:1149). When the blocker
clears, first `git grep` origin/main for the defect's text and `git log -L` the lines;
if fixed, `fabric-jobs done <j> <owner/repo#N> <sha>` naming the other agent's artifact
— no commit of my own. See [[in-flight-branch-may-be-landed]], [[done-takes-merged-pr]].

Second case, j997 (2026-11-22): blocked on python-dev-03's j176; #682 (782353e3)
carried both halves (retire a re-homed role's project copy, `^[[` not a link), and
the live residue was already gone too — herdr (repo agent-fabric-fleetdeck, default
branch `master`, not main) retired its 6 fabric-coordinator copies in 002fbf91. So
check the managed repo's default branch for the residue as well as the fix. `done`
verifies evidence against the job's own repo: a sha in another repository is
refused as "did not land" — name the PR alone.

Third case, j1012 (2026-12-01): blocked on python-dev-01's j280, yet the fix
came from a third agent's PR — python-dev-02's j189, #743 (34b0e76ad, rehome pin
test in tests/test_assemble_drain_defects.py:92). The blocker's REPLY said so
(01a23124, read from `~/.local/state/agent-fabric/agents/<me>/interweave/inbox.jsonl`
by grepping the request id from the job log). So grep main for the defect's text
and test name, not only for the blocker's job id.

*References: done-takes-merged-pr, in-flight-branch-may-be-landed*

*Anchors: `tools/fabric/launch.py::RESTART NOT COMPLETED`*

*Observed 2026-11-10 (fabric-coordinator)*
