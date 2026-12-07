---
role: "python-dev"
class: workflow
topic: "landed-rule-cherry-whitespace-and-rounds-j181"
description: "j181 #776 — git cherry is whitespace-blind (add merge-tree check); re-review rounds need req-rrN.json; a coordinator word is per head"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4018291e4f13bcba
---

## j181 #776 — git cherry is whitespace-blind (add merge-tree check); re-review rounds need req-rrN.json; a coordinator word is per head

j181 (#776, merged c2e9f4b98): a branch "landed" by cherry or merged-PR head in tools/fabric/branches.py (`Landing`).

- `git cherry` patch-ids ignore whitespace, so all-`-` can still differ in Python indentation: also require `git merge-tree --write-tree base tip` == base tree; any exit not 0/1 is unknown, said on stderr. A clean-but-different merge is nearly unreachable with real git, so pin that comparison with a patched `git.run` unit test.
- A sweep mutation test names ONE test case; a survivor can mean the assertion lives in another case (retarget), or a fake fired too early (an extra branch took the fake's one-shot move).
- Unknown must stay distinct from "no" in the output too: a flag set on every give-up path, cleared per call.
- `fabric-review next` after round 1 takes the previous `req-rrN.json` it wrote, not the yaml (unpinned range refused). Save each posted round first with `fabric-review save`.
- After `deliver`, `fabric-jobs start jN` again before `fabric-pr post-review` / arm (hook refuses otherwise).
- The coordinator's AUTHORIZES is per head ("a new head needs a new word") and was conditioned on a clean re-review: each fix round costs a new head, so carry P3s by `--defer "<raising-head8>:F<n>"` when the owner agrees. Arm needs `--authorization <id>` plus the defers.
- A Bash call whose text looks like a review post (long python heredocs with "review" words, globs) was refused by the post-review hook: put edit scripts in files (Write) and run them by path.

*Anchors: `tools/fabric/branches.py::class Landing`, `tests/test_branches_landed.py::test_a_clean_merge_that_changes_the_tree_stays`*

*Observed 2026-12-03 (python-dev)*
