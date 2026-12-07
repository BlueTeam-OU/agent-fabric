---
role: "python-dev"
class: solution
topic: "replay-keeps-cue-j216"
description: "j216 #782 — a stamp-only diff after five drains was a description flip between two bundles' titles; replay guard in write_slice, return value = written description"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 70adf36d9658c05a
---

## j216 #782 — a stamp-only diff after five drains was a description flip between two bundles' titles; replay guard in write_slice, return value = written description

The 2026-11-29 gateway "stamp-only" slice (`pipefail-head-sigpipe.md`) was not a stamp-only write: `write_slice` set `description` to the drained bundle's first claim title every run, so two agents' bundles (different titles, same memory) flipped it, and the last flip left only `distilled_at` changed. Reproduced with the real rust-services-dev-01 bundle on a scratch fabric (5390cd4eb) + gateway (af71e53) worktree; synthetic fixtures with one title never reproduced it.
Fix (#782, writer.py): a replay (same sections, evidence already in derived_from, on-disk cue one line) keeps the disk cue; `description = meta["description"]` after hygiene so the INDEX lists what the file carries. Review traps: a returned description skips intake's one-line/hygiene, so kept values must be re-checked; INDEX is built from write_slice's return, not regenerated from disk.
**Why:** looking for a second write path cost an hour; the diff, not the report, said what changed. **How to apply:** when a drain reports a stamp-only file, run the single bundle on clean trees and diff the whole file first. Arming under 8 commits needs a header AUTHORIZES from the coordinator.

*Anchors: `tools/fabric/assembler/writer.py::A REPLAY MOVES NOTHING`*

*Observed 2026-12-04 (python-dev)*
