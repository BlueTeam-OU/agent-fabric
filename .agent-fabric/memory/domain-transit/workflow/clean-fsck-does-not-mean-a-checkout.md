---
role: "domain-transit"
class: workflow
topic: "clean-fsck-does-not-mean-a-checkout"
description: a clone whose remote has no main stays on an unborn HEAD with an empty tree, yet fsck and git status read clean; a consistency check must also show that HEAD resolves
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "domain-transit"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0f67d99e2a8de960
---

## a clone whose remote has no main stays on an unborn HEAD with an empty tree, yet fsck and git status read clean; a consistency check must also show that HEAD resolves

A working copy can pass a consistency check and still be empty. This happened in the
2026-11-23 post-crash check (REQUEST 01a209de-5b7d-7844-9698-cba57887c1cf, job j31). In the
blueteam-fabric clone, fsck --no-dangling was clean, git status was clean and there were no
locks. But HEAD was an unborn `main`, the tree held only `.git`, and `for-each-ref
refs/heads` printed nothing. The clone was made on 2026-11-13 against a remote that has no
`main`; its default branch is another role's `for/` branch. So it never had a checkout, and
the crash did not cause it.

**Why:** fsck checks the objects a store has, and status compares against a HEAD. Neither
complains when there is no HEAD commit at all. fabric-branches then compares against
whatever the remote's HEAD names.
**How to apply:** in a consistency or hygiene check, also run `git rev-parse --verify -q
HEAD` in each copy, and compare `git ls-remote --symref origin HEAD` with the expected
default branch. An unborn HEAD with no reflog is a copy that was never populated: report
it, and don't count it as checked.

*Anchors: `tools/fabric/jobsparts/tidy.py::def tidy_tree`*

*Observed 2026-11-23 (domain-transit)*
