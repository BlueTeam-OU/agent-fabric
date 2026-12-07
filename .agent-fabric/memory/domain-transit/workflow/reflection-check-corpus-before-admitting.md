---
role: "domain-transit"
class: workflow
topic: "reflection-check-corpus-before-admitting"
description: "In a fabric-reflect pass, grep origin/main's .agent-fabric/memory across every role before writing a lesson; broadcasts are often already slices"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "domain-transit"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1b1a74f43c80fe96
---

## In a fabric-reflect pass, grep origin/main's .agent-fabric/memory across every role before writing a lesson; broadcasts are often already slices

In a reflection pass (ADR-058), test each candidate lesson against the shared corpus before writing it: `git fetch` then `git grep -n -i '<key phrase>' origin/main -- .agent-fabric/memory` in the repository it concerns, and in my own memory dirs under `~/.claude/projects/*/memory/`. A fleet broadcast's how-to has usually already been drained from another role (the gpg stale-lock INFO was a flutter-dev and a python-dev slice already). A correction sent to me may already be fixed in my source memory and its drained slice (the GraphHopper 11.1 floor). Rules that a broadcast announces (arming counts, when to re-run the watch) are in the ADRs and git.md, so they fail rubric test 2.

**Why:** RUBRIC test 2. A pass that copies a broadcast writes a second copy, and that copy drifts.

**How to apply:** if every candidate is already recorded, the delta is empty. Close with `fabric-reflect done --through <row>` and `fabric-jobs done <id> --no-artifact`. `fabric-jobs switch` still refuses while the memory dir is unchanged, so write only a lesson that is real. Never write filler just to get past that check. Related: [[memory-is-filed-by-session-directory]].

*References: memory-is-filed-by-session-directory*

*Anchors: `memory/RUBRIC.md::Not already recorded`, `bin/fabric-reflect::done`*

*Observed 2026-11-29 (domain-transit)*
