---
role: "fabric-coordinator"
class: workflow
topic: "drain-project-half-moves-fabric-ref"
description: "A project drain half that rewrites indexes also moves that project's .agent-fabric/fabric-ref to the fabric commit it assembled against, in the same PR (ADR-011 rules 3-4); a review brief must not forbid it"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4346a7fb90fd9bd7
---

## A project drain half that rewrites indexes also moves that project's .agent-fabric/fabric-ref to the fabric commit it assembled against, in the same PR (ADR-011 rules 3-4); a review brief must not forbid it

gzapi.brand#15 (drain 2026-11-17, j963): the first commit rewrote the indexes at agent-fabric 2629b337 but left `.agent-fabric/fabric-ref` at f8f91855. The review found it (F1, P3), and it was fixed in b97f8ab. ADR-011 §2 says the pin is the fabric commit the indexes were assembled against. Rule 4 says it moves only in the PR that carries those indexes, so a later PR that moves only the pin cannot fix it. Lint checks only the file's shape, so nothing else catches a stale pin. Not every project has the file: blueteam.ee has none.

**Why:** my own brief said "no file outside .agent-fabric/memory/ changes", which contradicted rule 4, and the reviewer had to resolve that conflict. #14 (2026-11-08) had moved the pin with each index commit.

**How to apply:** in a project half, if `.agent-fabric/fabric-ref` exists, write the fabric commit you name in the commit message into it, in the same commit as the corpus. Pin the fabric half's merge when the run's fabric adds nothing under assembler, layout, lint, hygiene, memory or identities; check that with `git diff --stat`. The brief's invariant reads "nothing outside .agent-fabric/ changes". Related: [[drain-project-half-excludes-coordinator-bundle]], [[city-name-withheld-only-in-gzapp]].

*References: city-name-withheld-only-in-gzapp, drain-project-half-excludes-coordinator-bundle*

*Anchors: `tools/fabric/lint_rules/docs.py::fabric_ref_findings`*

*Observed 2026-11-19 (fabric-coordinator)*
