---
role: "fabric-coordinator"
class: solution
topic: "instruction-file-owner-is-taxonomy"
description: "Who to ask to change a managed project's AGENTS.md/CLAUDE.md — the taxonomy's path entry, not \"architect-cto per project\""
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 60205c8651b8e878
---

## Who to ask to change a managed project's AGENTS.md/CLAUDE.md — the taxonomy's path entry, not "architect-cto per project"

A managed project's instruction file belongs to whichever role's taxonomy entry
(`.agent-fabric/taxonomy.json` `.roles[].paths`) lists `AGENTS.md`/`CLAUDE.md`, not
to architect-cto by default. As read 2026-12-12 (j83): InterWeave and
agent-fabric-gateway are architect-cto; gzapi.ge, gzapi.brand and blueteam.brand are
brand-comms; gzapi.legal is legal-expert (legal-expert-ge works it); gzapp's
taxonomy lists no owner for AGENTS.md, so architect-cto holds it by charter.
Only one architect-cto login exists (develop-qzapp/architect-cto-01).

**Why:** j1099/j83's title said "architect-cto per project"; the tree disagreed for
four of seven repos.
**How to apply:** before a REQUEST about a project's instruction file, check its
taxonomy with `gh api ... contents/.agent-fabric/taxonomy.json`, and name the
holder by that. A per-repo `repos/<repo>.git.md` replaces the engine git.md whole
(see [[request-may-be-answered-on-main]] for checking main first).

*References: request-may-be-answered-on-main*

*Observed 2026-12-12 (fabric-coordinator)*
