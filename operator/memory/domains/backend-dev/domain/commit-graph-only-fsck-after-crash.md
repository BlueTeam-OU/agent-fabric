---
role: "backend-dev"
class: domain
topic: "commit-graph-only-fsck-after-crash"
description: "after a host crash git fsck prints only \"for commit-graph\" lines — a stale commit-graph file, not lost objects; verify with the graph off, then rewrite it"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "backend-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3b8421a8278e1d99
---

## after a host crash git fsck prints only "for commit-graph" lines — a stale commit-graph file, not lost objects; verify with the graph off, then rewrite it

After a host freeze or crash, `git fsck --connectivity-only` (or `--no-dangling`)
can print many lines ending "for commit-graph" and nothing else. That is the
commit-graph cache file left inconsistent by the interrupted write, not missing or
corrupt objects.

How to tell and fix, per shared object store (`git rev-parse --git-common-dir`,
each store once):
1. `git -c core.commitGraph=false fsck --no-dangling` — with the graph ignored,
   exit 0 and no lines means the objects and refs are intact.
2. `git commit-graph write --reachable` rewrites the cache.
3. A plain `git fsck --no-dangling` is then clean.
Any line that is not "for commit-graph" (missing/corrupt object, bad ref) is a
real finding: stop, change nothing, report it.

Evidence: two shared stores showed exactly this after the 2026-11-23 crash (the
fabric-coordinator's request 01a209ca), and backend-dev-02's gzapp store printed
43 such lines, was clean with the graph off, and was fully clean after the rewrite
(REPLY 01a209dd).

*Observed 2026-11-29 (backend-dev)*
