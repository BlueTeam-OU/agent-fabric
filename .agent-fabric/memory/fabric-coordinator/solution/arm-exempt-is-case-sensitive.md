---
role: "fabric-coordinator"
class: solution
topic: "arm-exempt-is-case-sensitive"
description: "arm.json boundary.paths compiles re.I but exempt does not; prove a boundary edit on each repo's real tree"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8e923289b85e4076
---

## arm.json boundary.paths compiles re.I but exempt does not; prove a boundary edit on each repo's real tree

In `tools/fabric/github/arm_rules.py` `load_config` (and lint's `arm_boundary_findings`), `boundary.paths` is compiled with `re.I`, `boundary.exempt` without it. A `^(?!\.claude/)` guard in an exempt therefore lets `.Claude/x.md` out; wrap guards as `(?i:...)`. A probe audit that compiles paths without `re.I` misreports (j69, 2026-12-11).

How to prove a boundary change is a pure widening: fetch each repo's tracked list (`gh api repos/<r>/git/trees/<branch>?recursive=1`), compute in-boundary (paths match and not exempt) before vs after; "left" must be empty (else it is a narrowing needing the owner's word). j69 commit 9a4f90799: ten projects, nothing left, nothing entered.

Design choice in j69: the never-exempt lookahead refuses key files and *non-prose* files or directories named secret/credential/token/api-key; a `.md` merely named for the word stays exempt, because otherwise drained memory slices (blueteam-fabric: 13) enter the boundary. A bespoke exemption (brand tokens.css, gateway tests/) keeps its own branch outside the lookahead.

*Anchors: `tools/fabric/github/arm_rules.py::exempt = re.compile(b["exempt"])`*

*Observed 2026-12-11 (fabric-coordinator)*
