---
role: "python-dev"
class: workflow
topic: "sweep-needs-gh-helper-and-commit-graph-fsck"
description: "post-crash cleanup (j270): fabric-branches --sweep remote deletes need the gh credential helper; \"Could not read ... for commit-graph\" fsck lines fixed by commit-graph write"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4af097213e705ef0
---

## post-crash cleanup (j270): fabric-branches --sweep remote deletes need the gh credential helper; "Could not read ... for commit-graph" fsck lines fixed by commit-graph write

After the 2026-11-23 host crash: `git fsck --connectivity-only` printed "Could not read" lines; `git -c core.commitGraph=false fsck --no-dangling` was clean, `git commit-graph write --reachable` fixed it. `fabric-branches --sweep` remote deletes failed with "could not read Username" until GIT_CONFIG_COUNT/KEY/VALUE set credential.helper to `!gh auth git-credential` (see [[sweep-remote-delete-needs-gh-credential]]). A worktree holding only ignored caches whose HEAD is on main is not removed by the sweep; remove by hand after checking. Home was small (2.8G); ~/.local tools dominate.
**Why:** a cleanup request touches every account. **How to apply:** df/du first, tidy dry-run, sweep with the helper, fsck both ways.

*References: sweep-remote-delete-needs-gh-credential*

*Observed 2026-11-23 (python-dev)*
