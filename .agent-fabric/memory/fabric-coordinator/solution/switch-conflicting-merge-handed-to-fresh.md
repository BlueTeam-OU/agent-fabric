---
role: "fabric-coordinator"
class: solution
topic: "switch-conflicting-merge-handed-to-fresh"
description: "fabric-jobs switch no longer refuses when origin/main conflicts with the next job's branch; it undoes the merge and the fresh session merges first (#662, ADR-037 rule 10 step 3, 2026-11-19)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 60adad02e4078eab
---

## fabric-jobs switch no longer refuses when origin/main conflicts with the next job's branch; it undoes the merge and the fresh session merges first (#662, ADR-037 rule 10 step 3, 2026-11-19)

Until 2026-11-19, `fabric-jobs switch` refused "merge it by hand" when
origin/main did not merge cleanly into the next job's existing branch,
while the ADR-037 rule 3 hook refused that very merge in the session that
had just ended a job — a deadlock (seen j945→j891); the workaround was
`fabric-fresh --job <id>` by hand.

BlueTeam-OU/agent-fabric#662 (python-dev-01, j258; merged 456282728,
distributed to all 30 accounts 2026-11-19) fixed it: switch undoes the
conflicting merge, starts the job on its branch and always prints the
fresh-session line naming the conflicting ref; the fresh session merges
origin/main first. Only a merge that cannot be undone is still refused.
ADR-037 amended (§5 rule 10 step 3). Test: tests/test_jobs_switch.py.

**How to apply:** a switch that prints fabric-fresh with a conflict note is
the designed path, not a failure: run it, and in the fresh session resolve
the origin/main merge before any other work. My own self-filed job j946 for
the same defect closed on #662 — a job I delegated closes on the
contributor's PR once verified on main and distributed.
Related: [[job-branch-via-switch]], [[delegated-jobs-batch-pd04-2026-11-11]].

*References: delegated-jobs-batch-pd04-2026-11-11, job-branch-via-switch*

*Observed 2026-11-19 (fabric-coordinator)*
