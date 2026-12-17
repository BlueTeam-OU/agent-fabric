---
role: "devex-tooling"
class: workflow
topic: "memory-anchor-fix-at-source"
description: "a memory anchor on another repository's file needs the <project>: prefix, or it resolves against the corpus it drains into and reads stale; a drain's repair of a bundle is overwritten by the next harvest unless the memory file itself…"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d28e853a83feda5a
---

## a memory anchor on another repository's file needs the <project>: prefix, or it resolves against the corpus it drains into and reads stale; a drain's repair of a bundle is overwritten by the next harvest unless the memory file itself changes

The anchor form is `[<project>:]<path>::<symbol or literal>` (tools/fabric/anchors.py,
tools/fabric/memory_check.py). Without the prefix, the path is judged in the project the memory
drained under. Two things went wrong because of that:

- Three slices about agent-fabric code drained under agent-fabric-gateway because they were
  written in a gateway working copy. They were reported stale-hard, since the gateway has no
  `tools/fabric`.
- The 2026-10-31 drain fixed the gzapp anchors in its bundles only. The 2026-11-08 `--all` harvest
  then wrote the old anchors back from my files. The fix only holds once it is made in the memory
  file.

A drain also holds back a claim whose anchor literal no longer appears on main. It keeps main's
text and asks for the memory to be re-issued.

**How to apply:**

1. Prefix every anchor on a file that is not in the repository the memory describes
   (`gzapp:`, `interweave:`, `agent-fabric:`).
2. Choose an anchor literal that names the fact, not a line that is likely to be reworded.
3. When a drain reports a held-back or repaired anchor, edit my own memory file. Re-read the tree,
   then fix the anchor, and also the claim if the fact moved. Never rely on the bundle's repair.

Promotion candidate for fabric-coordinator: memory_check could flag an unprefixed anchor whose path
does not exist in the memory's own project at write time.

**A literal home path changes meaning in the drain.** The hygiene rule redacts `/home/<login>`
to `~`. A memory that names another account's home by its path, such as a hosted runner's
`[redacted]work`, therefore drains as `~/work`, which reads as my own home. That is a false
fact. Two of my memories had it (ci-apt-stall-measured, hosted-runner-sudo-nobody;
fabric-coordinator's REQUEST of 2026-11-20 and the corpus fix d838736b).
**How to apply:** name another account's home by role ("the runner account's home, its work/
directory"), never by a literal path. A path under my own home may stay, since `~` is correct
for it. Before a drain, run `grep -n '/home/' <memory dir>` and check each hit.

*Anchors: `agent-fabric:tools/fabric/anchors.py::is read only before the first`*

*Observed 2026-11-27 (devex-tooling)*
