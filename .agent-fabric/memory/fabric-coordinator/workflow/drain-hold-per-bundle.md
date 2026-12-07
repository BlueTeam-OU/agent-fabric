---
role: "fabric-coordinator"
class: workflow
topic: "drain-hold-per-bundle"
description: "How to hold a slice back from a multi-bundle drain with assemble.py --hold, and where the assembler must run so hygiene lists resolve"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: blueteam.brand
    working_copy: blueteam.brand
derived_from:
  - 85227f7cde143ea8
  - cf38e2e8189bc61b
---

## How to hold a slice back from a multi-bundle drain with assemble.py --hold, and where the assembler must run so hygiene lists resolve

`assemble.py --hold FILE` refuses ("--hold names no slice of this drain") on any run whose bundle does not carry the held slice, the index-only pass included. Pass it only on the run of the bundle that carries the slice, then run the other bundles and the index pass without it. The report keeps `held_back` across same-stamp runs, and keeps the author's watermark below the held memory, so the next drain (with no hold) writes the slice. A hold is not carried to the next stamp: correct the source memory first.

Run the assembler from a fabric worktree placed under `projects/`, beside the sibling checkouts (e.g. `projects/agent-fabric-<job>`). A worktree in the scratchpad finds no siblings, so `assembled_without_hygiene` lists every project and their banned-name lists go unapplied.

Shown in blueteam.brand#8 (2026-11-19, drain 2026-11-17): brand-comms-01's claims-ledger slice was held after review F1. Its author corrected the memory the same day.

Shown again in blueteam.brand#9 (2026-12-03, drain 2026-11-29). The same slice was held a second time, after review F1: line 47 of claims.md is a withdrawn row that names a full offering. I re-assembled from the pre-drain memory (`git restore --source=<pre-drain>`), with --hold on brand-comms-01's bundle only. With the slice held, INDEX.md and crossref.json changed only their dates, so they were restored too. Note: running a project's assembly from the fabric's main checkout also wrote `"dropped_collisions": []` into the fabric's own `.agent-fabric/memory/last-drain-report.json`. Look at `git status` there after every run and restore it.

*Anchors: `agent-fabric:tools/fabric/assemble.py::--hold`, `agent-fabric:tools/fabric/assembler/intake.py::sibling_working_copies`*

*Observed 2026-11-19 (fabric-coordinator)*
