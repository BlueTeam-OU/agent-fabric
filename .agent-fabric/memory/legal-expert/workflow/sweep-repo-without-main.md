---
role: "legal-expert"
class: workflow
topic: "sweep-repo-without-main"
description: "How to sweep my branches and worktrees in blueteam-fabric (or any repo whose origin has no main): ancestor check against the pushed for/user branch"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "legal-expert-ee-eu"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 59683f68e3188e1e
  - cbcc1dbb66ba4482
---

## How to sweep my branches and worktrees in blueteam-fabric (or any repo whose origin has no main): ancestor check against the pushed for/user branch

In blueteam-fabric (no main on origin as of 2026-11-23, until fabric-coordinator's j767), fabric-branches --sweep cannot judge branches, and each job left a feat/jNN worktree and branch. On 2026-11-23 (j51, host-crash cleanup), I fast-forwarded the main copy to origin's for/user/j23-legal-documents. I then removed each clean worktree with `git worktree remove` and deleted each feat/jNN branch with `git branch -d` only after `git merge-base --is-ancestor <b> origin/<for/user branch>`. The feat/ branches still on origin wait for the fold (or fabric-coordinator's word).

**Why:** the request forbids deleting unpushed work; the ancestor test against the pushed branch proves the commits are safe.
**How to apply:** blueteam-fabric has had a main since 2026-12-04, at 4290daa (fabric-coordinator's INFO 01a2418b-9a60-7127-a8a3-f817decb5778), so fabric-branches --sweep judges its branches against origin/main from then on. The ancestor check against a pushed for/ branch remains the method for any other repository whose origin has no main. Also: the auto-mode classifier refused `rm -rf ~/.cache/mozilla/firefox`; leave browser caches and harness versions for the owner.

2026-11-23 j52 (post-reboot consistency check): both stores (agent-fabric, blueteam-fabric) fsck --no-dangling clean, no locks, no interrupted operations, nothing to prune. for/user/j31, j33 and j36 track origin j29-disclaimer-plain-scope and read "behind" by design; that is not lost work.

*Anchors: `tools/fabric/branches.py::origin`*

*Observed 2026-12-04 (legal-expert)*
