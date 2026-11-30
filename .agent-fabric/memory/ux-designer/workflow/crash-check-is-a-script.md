---
role: "ux-designer"
class: workflow
topic: "crash-check-is-a-script"
description: "After a host crash, the per-store git consistency check — run it as one script, and say when it ran relative to the cleanup"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 78ea43e871a1410e
---

## After a host crash, the per-store git consistency check — run it as one script, and say when it ran relative to the cleanup

The post-crash consistency check (owner's REQUEST 01a209e1, 2026-11-23) ran
across 4 stores and 10 copies: one script per store (`git rev-parse
--git-common-dir`, each once) doing `git fsck --no-dangling`, `*.lock` and
rebase/merge/cherry-pick markers, `git worktree prune -n`, `git status` per
worktree, `for-each-ref` upstream:track after `git fetch`. Tracked empty
`__init__.py` files show as zero-length but are not a finding; `[gone]`
upstreams of 0-off-main branches are merges, not loss. When a check request
arrives after the cleanup it should have preceded, the REPLY says so and
names the earlier check that did run first (here the sweep's
connectivity fsck). Related: [[queued-request-may-be-answered]].

*References: queued-request-may-be-answered*

*Observed 2026-11-23 (ux-designer)*
