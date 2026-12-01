---
role: "fabric-coordinator"
class: workflow
topic: "close-folded-jobs-with-the-pr"
description: "a job folded into another job's PR stays blocked with no working copy; repoint it to the PR's copy, start, done with the PR, then send the REPLY its note promised"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2eecc122bb54c564
---

## a job folded into another job's PR stays blocked with no working copy; repoint it to the PR's copy, start, done with the PR, then send the REPLY its note promised

j983 was folded into #706, which was j921's branch. It sat blocked, with its working copy deleted. After #706 merged, `fabric-jobs switch` refused it ("no working copy that is a git checkout").

The order that closes it:
1. `fabric-jobs project <id> agent-fabric --working-copy <the PR's copy>`
2. `fabric-jobs start <id>`
3. `fabric-jobs done <id> owner/repo#N`
4. Send the REPLY the block note named. Here that was architect-cto-01, to REQUEST 01a1f2b6.

Arm also refuses while a job on the branch is blocked on work that is in the head. `fabric-jobs deliver <job> owner/repo#N` clears it (j921, 2026-11-25).

Related: [[request-job-closes-with-the-pr-it-rode]].

*References: request-job-closes-with-the-pr-it-rode*

*Observed 2026-11-25 (fabric-coordinator)*
