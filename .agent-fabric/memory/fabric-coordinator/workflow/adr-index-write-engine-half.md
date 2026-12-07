---
role: "fabric-coordinator"
class: workflow
topic: "adr-index-write-engine-half"
description: "pre-commit says docs/adr/index.json stale after an engine-ADR edit, yet `adr.py check` is clean: index --write needs --root ."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e832ba4be9911bfc
---

## pre-commit says docs/adr/index.json stale after an engine-ADR edit, yet `adr.py check` is clean: index --write needs --root .

Since ADR-045 step B the records are two halves: the engine's `docs/adr` (ADR-043, for one) and the operator's `operator/docs/adr`. `fabric-python tools/fabric/adr.py index --write` and a bare `check` default to the operator half. So after amending an engine record they report "clean" and write nothing, while the pre-commit hook, which checks each half with the other named (`tools/fabric/guards/commit_hooks.py`), refuses "docs/adr/index.json: stale". The fix: `fabric-python tools/fabric/adr.py --root . index --write`. Reproduce the hook with `adr.py --root . check --other operator`. Also: §8 status may not carry a bare date. Write "(A <date>)", not "(<date>)". Seen 2026-12-06, j1306.

*Anchors: `tools/fabric/guards/commit_hooks.py::--other`, `tools/fabric/adr.py::stale or missing`*

*Observed 2026-12-06 (fabric-coordinator)*
