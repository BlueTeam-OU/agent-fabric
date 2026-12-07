---
role: "fabric-coordinator"
class: workflow
topic: "fold-request-may-have-landed-branch-moved"
description: "A fold REQUEST's named commit may already be on main while its for/ branch kept growing; check the named sha, not the branch tip"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - aec9d559b32c4219
---

## A fold REQUEST's named commit may already be on main while its for/ branch kept growing; check the named sha, not the branch tip

A fold REQUEST names a commit; the for/ branch it lives on can grow
afterwards. Before folding, check `git merge-base --is-ancestor <named sha>
origin/main` and the thread (`fabric-history --thread <id> --full`) for a
REPLY already naming a PR. j778 (2026-12-05): 24438c43 and its F4 fix
89b25462 had landed by #560 on 2026-11-11, and the REPLY 01a1cbbd had named
it. The branch tip had 5 later work commits on a base from before ADR-045
step B, which belong to j827's broader request and wait on #795 like j775.
Close with `fabric-jobs done <id> <pr> <sha>`; move the leftover commits
to the job that covers them. Related: [[request-job-may-be-done-before-launch]],
[[pre-move-supply-refused-by-authority-guard]].

*References: pre-move-supply-refused-by-authority-guard, request-job-may-be-done-before-launch*

*Anchors: `bin/fabric-jobs::done`*

*Observed 2026-12-05 (fabric-coordinator)*
