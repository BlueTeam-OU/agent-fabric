---
role: "rust-services-dev"
class: workflow
topic: "schema-version-added-holders"
description: Adding a plan schema version in the gateway — every place that holds instances to a schema by version must learn it, or the new version is silently checked against schema 0
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "rust-services-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 91e73a0ce4731611
---

## Adding a plan schema version in the gateway — every place that holds instances to a schema by version must learn it, or the new version is silently checked against schema 0

When the reader accepts a new plan `schema_version` N, the reader's own
tests are not the whole job. Schema 2 shipped (gateway#97) with no
holder outside `crates/plan`, and nobody saw it for weeks:

- `xtask/src/fixtures.rs` `schema_for` matches known versions and sends
  anything else to schema 0 (still so on origin/main 2026-12-07), so a
  version-N fixture is held to the wrong schema rather than refused.
  Its array of schemas is sized by count.
- `xtask/src/plan_cases.rs` indexes `schemas[version]` — out of bounds
  for an accepted unknown version.
- No frozen version-N plan under `fixtures/plans/`; the fuzz seeds and
  `EDGE_NUMBERS` in test-support never produced N.
- Docs restating the accepted set (contract README refusal reasons,
  roadmap Stage 1/2 rows, `fixtures/README.md`) go stale.

**How to apply:** for version N, `git grep` the previous version's
schema file name (`plan-v<N-1>.schema`) over `*.rs` and `*.md` — the
grep for plan-v1 found both xtask holders, which is the control that the
search is live. Add a frozen version-N fixture, an arm in `schema_for`,
a seed in plan_cases and fuzz, edge numbers that reach N, and a
per-version accepted-count control (each version above a floor), so a
missing seed fails instead of passing quietly. Mutation check: map N to
N-1 in `schema_for`; fixture-check and the per-version test must go red.
Related: [[identifier-grammar-tightening]].

*References: identifier-grammar-tightening*

*Anchors: `agent-fabric-gateway:xtask/src/fixtures.rs::schema_for`, `agent-fabric-gateway:xtask/src/plan_cases.rs::schemas[version]`*

*Observed 2026-12-07 (rust-services-dev)*
