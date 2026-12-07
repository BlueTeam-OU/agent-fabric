---
role: "legal-expert"
class: workflow
topic: "agent-fabric-legal-opinions-path"
description: "Where legal opinions live in agent-fabric after the ADR-045 move, and how a for/ branch with docs/legal/ gets folded"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "legal-expert-ch"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3c418080e5e58fde
---

## Where legal opinions live in agent-fabric after the ADR-045 move, and how a for/ branch with docs/legal/ gets folded

In BlueTeam-OU/agent-fabric, legal opinions sit under `operator/docs/legal/` on main, not `docs/legal/`. The two FADP opinions (2026-11-09 Swiss-marks notice, 2026-11-10 EU SCCs / US copy) landed there via fabric-coordinator's fold in agent-fabric#800 (merged 2026-12-06), byte-identical to the for/ branch tip.

A for/ branch touching `docs/legal/` was refused by the authority guard until agent-fabric#795 landed the base-link reading; it waited from 2026-11-13 to 2026-12-06. The coordinator folds unrebased and relocates paths itself.

**Why:** a new opinion written to the old path would need moving again.
**How to apply:** base new agent-fabric legal work on origin/main and write opinions under `operator/docs/legal/`; for blueteam-fabric, legal work is under `legal/` on its main (created 2026-12-04 at 4290daa).

*Anchors: `operator/docs/legal/2026-11-09-fadp-swiss-marks-blueteam-ee-notice.md::FADP`*

*Observed 2026-12-06 (legal-expert)*
