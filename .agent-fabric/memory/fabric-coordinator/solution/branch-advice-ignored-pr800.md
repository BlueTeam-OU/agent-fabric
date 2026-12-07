---
role: "fabric-coordinator"
class: solution
topic: "branch-advice-ignored-pr800"
description: "advice_over 16 is a stderr line only: rust-ui-dev-02's InterWeave#800 went from 16 (11-29 13:04Z) to 33 work commits and opened its PR at ~38 commits; the refusal at 33 worked"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 69f1e710e4193b16
---

## advice_over 16 is a stderr line only: rust-ui-dev-02's InterWeave#800 went from 16 (11-29 13:04Z) to 33 work commits and opened its PR at ~38 commits; the refusal at 33 worked

2026-11-30, the owner asked why BlueTeam-OU/InterWeave#800 (j152 PR 4) passed 32 commits. Measured on the PR head:
47 commits = 33 work (22 rust-ui-dev's own, 11 folded from ux-designer 6, architect-cto 2, p2p-network-dev 2,
language-culture 1), 6 review-fix, 8 merges. Work #16 at 11-29 13:04Z; the PR opened 11-30 01:44Z, ~16 h later,
though its first fold was at 09:06Z (rule: a change that lands together opens its PR at its first fold). The
commit-msg hook refused #33 as designed; the owner's word went in as Owner-Word (b5aaeb7d6). The gap: between 16
and 32 the hook only prints one advisory line per commit, nothing refuses, and the plan sized "PR 4" as one unit
with five suppliers. Earlier PRs on the same plan: #795 55 commits, #787 30. Not verified: whether the agent read
the advisory lines (its transcript is its own home). Related: [[branch-size-warn-16-refuse-32]].

Owner 2026-11-30: "a matter of the wording of warning from 16 to 32, should be more enforcing. But still should
remain possible to arm till upper limit 32." So no new refusal: the commit-msg advice (branch_size.hook), the
session-start branch clause and identities/prompt/git.md now say STOP ADDING WORK, land it (PR, review, arm —
it still arms up to refuse_over), only fixes and delivered supplies meanwhile, and how many commits are left.
On the j1059 branch, after the drain commit 96955f43b.

*References: branch-size-warn-16-refuse-32*

*Anchors: `tools/fabric/guards/branch_size.py::hook`*

*Observed 2026-11-30 (fabric-coordinator)*
