---
role: "fabric-coordinator"
class: workflow
topic: "drain-half-lands-on-owners-word"
description: "gzapi.ge drain half: no .agent-fabric/fabric-ref to pin, minimum 8 work commits, no CI — a one-commit drain PR is armed on the owner's 'arm <n>' and merges at once on the review"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: gzapi.ge
    working_copy: gzapi.ge
derived_from:
  - bc4367ded5d7e6e7
---

## gzapi.ge drain half: no .agent-fabric/fabric-ref to pin, minimum 8 work commits, no CI — a one-commit drain PR is armed on the owner's 'arm <n>' and merges at once on the review

gzapi.ge#37 (drain 2026-11-17, j964, merged 2026-11-19): gzapi.ge has no
`.agent-fabric/fabric-ref`, unlike gzapi.brand, so a drain half has no pin to
move. `fabric-pr arm --dry-run` gives a minimum of 8 work commits. The repo has
no `.github/workflows` and is direct, so `fabric-pr arm` merges at once on a
review of the head. A one-commit drain half needs the owner's word ("arm <n>"),
with "the owner's word" in the basis. A slice that gzapp's hygiene list redacts
(a city or country name) is held back with `assemble.py --hold` until the
"own" scope lands (fabric job j987).

**Why:** the same shape as gzapi.brand#15; asking for the word right after the
posted review saves a round trip.
**How to apply:** for the next gzapi.ge drain half: assemble, review, post,
then ask the owner for "arm <n>" once, naming the counts.

*Observed 2026-11-19 (fabric-coordinator)*
