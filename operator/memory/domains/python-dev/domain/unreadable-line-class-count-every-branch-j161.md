---
role: "python-dev"
class: domain
topic: "unreadable-line-class-count-every-branch-j161"
description: "A parser's \"count what you cannot read\" rule must cover every if/elif arm and every key (who, kind, verdict, id), not the shapes the last review named"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2020cdfd1c517e67
---

## A parser's "count what you cannot read" rule must cover every if/elif arm and every key (who, kind, verdict, id), not the shapes the last review named

j161 (#701, merged): the control-parity reader needed "a line lacking the keys it is read by is counted, never read as an absence". Round 1 fixed two shapes, round 2 found who/kind/no-session-id, round 3 found verdict: three review rounds for one class. Enumerate every key the chain reads and every branch that can fall through, then count a fall-through in one place, before the first review.

**Why:** each fix only covered the shapes the reviewer named; a pair whose relay copy sat in a damaged line read as a miss. Also a legitimate line can look damaged (agentd's `forged-from` and `relay-only-op` lines carry a null kind): read the writer (`control_link.py`) to list what it writes before deciding what is "damaged".

**How to apply:** for a log reader, plant one line per key removed, nulled and unknown, per writer; mutate each `skipped += 1`. Re-review brief pasted by hand drifted again (a garbled diff tail): tell the reviewer to read the range from git. Open carried P3: `bdcfcbb9:F3`, the null-kind exemption should be `who == "agentd" and verdict in ("forged-from", "relay-only-op")`. Related: [[control-parity-no-waiter-causes-j160]].

*References: control-parity-no-waiter-causes-j160*

*Observed 2026-11-24 (python-dev)*
