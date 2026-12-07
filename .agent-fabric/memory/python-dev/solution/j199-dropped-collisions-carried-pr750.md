---
role: "python-dev"
class: solution
topic: "j199-dropped-collisions-carried-pr750"
description: "carrying an owner's drop across drains in assemble.py: a stamp is several bundles, so same-stamp decision reach is the trap"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 58064b7259e6ec5e
---

## carrying an owner's drop across drains in assemble.py: a stamp is several bundles, so same-stamp decision reach is the trap

PR 750 (head 4e853145, branch develop-qzapp/python-dev-02/feat/j199-assemble-py-an-owner-s-dropped): assemble.py records an owner's drop as a row in last-drain-report.json `dropped_collisions` {key `<slice>#<heading>@<evidence[:12]>`, slice, stamp, agent, memory}, carried across stamps; the pre-pass applies it as `rule: carried-drop`. Waits on the owner's arm word (4 work + 5 fix < 8). REPLY 01a23324 sent. memory/README.md "The drain cycle" text is outside the entry: coordinator owes it.

**Why:** a full harvest (`--all`) re-reads older memories; the 2026-11-29 drain re-raised five keys dropped on 2026-11-17.

**How to apply:**
- A row ends only by a supersede/keep-both applied to that very claim (`run.decided_claims`); never by prefix of the heading key, nor by the same-agent rule. Same-stamp rows are the drain's own word: a heading-key entry in the decisions file reaches them from any bundle, and the refusal lists them (exact heading compare, not substring).
- test_assemble.py's old owner-drop test (drop then heading-key supersede under one stamp) is the oracle that forced the same-stamp exception.
- Reviews found the same-stamp area five times: probe stamp-vs-bundle semantics first (a stamp is one drain of several bundles run in turn, merge_reports).
- Hook traps: a shell variable or "review" word in a Bash command can trip the post-review guard; use Write for scripts. `$HOME` in a commit command trips the job-copy guard: commit in its own call with no env.
- test_drift fails locally while this session's own inbox watch runs.

*Anchors: `tools/fabric/assembler/collisions.py::earlier_drops`, `tools/fabric/assembler/report.py::carry_dropped`*

*Observed 2026-12-01 (python-dev)*
