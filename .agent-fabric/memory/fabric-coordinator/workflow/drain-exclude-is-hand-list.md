---
role: "fabric-coordinator"
class: workflow
topic: "drain-exclude-is-hand-list"
description: "Drain skipped a role's bundle for a project: the driver's hand EXCLUDE list (run3.sh), not the assembler — drop names as bindings land"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3ecc555872435dde
---

## Drain skipped a role's bundle for a project: the driver's hand EXCLUDE list (run3.sh), not the assembler — drop names as bindings land

The 12-07 drain skipped devex-tooling's bundles for blueteam-accounting,
gzapp.decks, kutaisi-shop-transit (and the two settings repos) because
`~/drain-wc/2026-12-07/run3.sh` has an `EXCLUDE=` list carried by hand
from the 11-29 skip.json — the assembler never judged them. The bundles
stay readable in `~/.local/state/agent-fabric/agents/<login>/drain/<stamp>/<agent>/<project>.tar`
(claims/<agent>.json), so read the claims before deciding where they go.

j86 decision (2026-12-12): bind devex-tooling in all three taxonomies
(j227 .github/, j228 tests/ + .claude/, j229 .github/), and REQUEST
01a2688d to devex-tooling: re-file its 5 fabric-workflow memories under
agent-fabric; the decks solution claim stays. **How to apply:** at the
next drain, drop each `devex-tooling__<project>` from EXCLUDE only once
that project's binding has merged; the settings-repo entries are a
separate question, still open.

*Observed 2026-12-12 (fabric-coordinator)*
