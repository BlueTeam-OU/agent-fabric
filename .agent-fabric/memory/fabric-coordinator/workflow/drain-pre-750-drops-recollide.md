---
role: "fabric-coordinator"
class: workflow
topic: "drain-pre-750-drops-recollide"
description: "an owner's collision drop from a drain before #750 (2026-12-01) re-collides once; carry the old word by key+evidence hash, the new report then records dropped_collisions"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 77b107db4508b257
---

## an owner's collision drop from a drain before #750 (2026-12-01) re-collides once; carry the old word by key+evidence hash, the new report then records dropped_collisions

The 2026-12-07 drain (j93) re-raised three collisions the owner had dropped on
2026-11-29 with the same key and evidence hash (brand-comms fleet-avatars,
python-dev TypedDict, rust-ui-dev vuln-ignore). Not an assembler defect:
agent-fabric's last-drain-report.json was written 2026-11-30 (96955f43b), before
#750 (32b50c237, 2026-12-01) added `dropped_collisions`, so there was nothing to
carry. Check with `git show origin/main:.agent-fabric/memory/last-drain-report.json`
for a `dropped_collisions` key before calling a repeat a tool defect.

**How to apply:** match each refused key's `@<evidence>` against the previous
report's `collision_decisions`; an identical key+hash the owner dropped is put
to the owner as "drop again on your <date> word" (one question for the set),
not re-argued pair by pair. The re-run with `--collision-decisions` writes
`dropped_collisions`, so the next drain carries them without asking.
Related: [[drain-on-h2-needs-hygiene-checkouts]].

*References: drain-on-h2-needs-hygiene-checkouts*

*Anchors: `tools/fabric/assemble.py::dropped_collisions`*

*Observed 2026-12-07 (fabric-coordinator)*
