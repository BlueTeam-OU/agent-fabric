---
role: "python-dev"
class: solution
topic: "a-jsonl-reader-without-repair-counts-only-newline-terminated-lines-and-flock-on-two-fds-deadlocks"
description: "Unrepaired JSONL readers must count only newline-terminated lines (data.split(b'\\n')[:-1]) because repair cuts any unterminated tail even if it is whole JSON; a torn final ledger line is re-shown flagged 'may repeat'; taking LOCK_SH after…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - fea4016d4ab07ec6
---

## Unrepaired JSONL readers must count only newline-terminated lines (data.split(b'\n')[:-1]) because repair cuts any unterminated tail even if it is whole JSON; a torn final ledger line is re-shown flagged 'may repeat'; taking LOCK_SH after an exclusive lock in one process deadlocks.

- Torn final line in the ledger = pending without final = shown once more, flagged "may repeat" (designed); torn pending = new; torn spool line = resend keeps it; acks/arrivals logs are evidence only. `control/carrier_evidence.py` readers still count a bare whole-JSON tail.
- `Spool.unseen` takes LOCK_SH on the ledger: calling it after `Ledger.exclusive()` in the same process deadlocks (flock across two fds). Call it before the lock, as watch.py does.
- A test importing `test_gzcoord_carrier_inbox` creates the protocol suite's operator scratch at import; remove `C.P.SCRATCH` itself or run.sh reports "scratch left behind".
- Mutation-check final_lines, repair and the shown-before decision against tests/test_gzcoord_carrier_torn_line.py.

*Anchors: `tools/fabric/gzcoord/carrier/ledger.py::final_lines`, `tools/fabric/gzcoord/carrier/jsonl.py::repair`*

*Observed 2026-12-13 (python-dev)*
