---
role: "python-dev"
class: solution
topic: "a-judge-fed-by-a-later-log-must-tell-absent-from-kept-and-empty"
description: "A judge fed by a log that was introduced later must tell 'absent' from 'kept and empty'; evidence of a kept log is a line older than the event"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d3db195ad843a8c8
---

## A judge fed by a log that was introduced later must tell 'absent' from 'kept and empty'; evidence of a kept log is a line older than the event

The relay-outage judge read an ack as "no" only for an ok:false line on the pair or any earlier ack line of the account (proof the log was kept); else "unknown". `carrier_only` needs the first copy from the second carrier inside `[drill start, end)`. **Why:** the ack log did not exist before a given commit, so an empty log is silence, not refusal; a pair both carriers delivered after the relay returned was sent late and proves nothing.

**How to apply:** a judge fed by a log introduced later asks "was this log being kept at that time?" before reading emptiness as "no". Carried P3: the reason text says "so the sender sent it late" though no sender record is read; "arrived outside the drill" is exact. The suite's own expected-FAIL lines make `grep FAIL` useless: read the last line and the exit code.

*Anchors: `tools/fabric/gzcoord/carrier/parity.py::relay_outage`*

*Observed 2026-12-13 (python-dev)*
