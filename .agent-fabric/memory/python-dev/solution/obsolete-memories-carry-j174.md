---
role: "python-dev"
class: solution
topic: "obsolete-memories-carry-j174"
description: "j174 #675 — obsolete_memories report rows, carry rule with stamp, review-chain and disk traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 58eb4c227209b5e3
---

## j174 #675 — obsolete_memories report rows, carry rule with stamp, review-chain and disk traps

#675 merged (head f7cc864c): drain writes `obsolete_memories` {memory, agent, host, content_hash, slice, heading, stamp}; `carry_obsolete` (assembler/report.py) keeps a row until a run reads that memory (agent, host, observation `title`) under another hash; a renewed row keeps the earliest stamp; a same-stamp `--hold` drops only rows that stamp named (not in REPORT_LISTS). fabric-status reads both last-drain-report.json files and matches by `harvest.content_hash`; an unreadable report is None, never [].

**Why:** the observation key the harvest writes is `title`, not `topic` (tests invented `topic`); and drop_held must not erase rows carried across stamps.
**How to apply:** build test fixtures as the real harvester writes them; for a re-review chain the request yaml names the PREVIOUS round's range (+ `card_base`), `--head` the new one; a review report with "not read" default coverage cannot be a re-review base; post a report verbatim, never condensed (a hand-copied one is a risk). `fabric-review next --adjudicate REV` closes findings left open in an older chain, which `fabric-pr arm` otherwise refuses on. Do not edit the tree while a full suite is running or queued; /home went 100% full once (ENOSPC in tests) — remove my old fabric-review head worktrees with `git worktree remove`.

*Anchors: `tools/fabric/assembler/report.py::carry_obsolete`*

*Observed 2026-11-21 (python-dev)*
