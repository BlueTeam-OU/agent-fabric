---
role: "python-dev"
class: workflow
topic: "a-new-review-round-does-not-close-an-old-chain"
description: "fabric-pr arm refuses on a P3 raised by an earlier review chain; a new round does not close it, --defer names it; a store write with untimed git never sits in a Ticker's tick"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 01e1bfe747e32b43
---

## fabric-pr arm refuses on a P3 raised by an earlier review chain; a new round does not close it, --defer names it; a store write with untimed git never sits in a Ticker's tick

- `fabric-pr arm` refused on a P3 raised by an earlier chain in a prior session (the same defect the new review called F2). **A new review round does not close an old chain**: `--defer "<head8>:F<n>" "<why>"` names it; the honest alternative is an adjudication dispatch. Run the dry run first: arm needs `--basis` even for `--dry-run`; read the chains it lists.
- A store write with untimed git (fetch/push) must never sit in a Ticker's tick: run it on a daemon thread, one at a time, skipping a tick with a stderr line. Give the test a `.wait()` handle on the thread, not an enumerate-by-name join (that raced and flaked 1 in 6).
- A re-review brief is pasted verbatim into the dispatch; a mistyped context line had to be disclosed. Copy from the file, or keep the brief short.
- Platform-smoke red after a carrier exit-code change = a fake carrier in a CLI test still returning the old code.

*Anchors: `tools/fabric/control/agentd.py::background_record`*

*Observed 2026-12-13 (python-dev)*
