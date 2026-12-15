---
role: "domain-transit"
class: workflow
topic: "stale-origin-head-skews-branch-counts"
description: "fabric-branches counts against a local origin/HEAD that can be stale (pointing at a for/ branch), so main shows hundreds of commits 'off'; check ls-remote --symref before believing a big count"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "domain-transit"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 63e516dc42b59c75
---

## fabric-branches counts against a local origin/HEAD that can be stale (pointing at a for/ branch), so main shows hundreds of commits 'off'; check ls-remote --symref before believing a big count

In a hygiene sweep (2026-12-09, request 01a25c6b-ab17-7723-8d46-a31014424b7e), the blueteam-fabric clone
had a local `origin/HEAD` pointing at another agent's `for/` branch, while the remote's default was `main`.
`fabric-branches` trusted it and reported `main` as 1410 commits off the default, "work still owed".
It was nothing of the kind: `main...origin/main` was even.

**Why:** the skill covers a *missing* origin/HEAD (exit 2), but a *wrong* one is not detected; it is a
local ref that a past clone or set-head left behind, and the count silently uses it.
**How to apply:** when a sweep reports the checked-out default branch, or any branch, as far off the
default, run `git ls-remote --symref origin HEAD` first. If it disagrees, `git remote set-head origin --auto`
(a local ref only) and recount before bringing anything to the owner.

*Anchors: `bin/fabric-branches`*

*Observed 2026-12-09 (domain-transit)*
