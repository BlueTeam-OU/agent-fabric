---
role: "fabric-coordinator"
class: solution
topic: "setsid-helper-race-test-process"
description: "stripped nightly red \"helper is not in a session of its own\" in tests/test_process.py is a $!-before-setsid race, not an environment blip"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d4acdce796c1ab48
---

## stripped nightly red "helper is not in a session of its own" in tests/test_process.py is a $!-before-setsid race, not an environment blip

tests/test_process.py case_group_ends_setsid_helper reads os.getsid($!) where
$! is written by the shell right after fork, before the child has exec'd
setsid and called setsid(); under stripped-job load the test can read the old
session. Red twice on 2026-11-28 (runs 46115642895, 46140978577), then green
from 11-29 with no change to the test, so it is flaky, not fixed.
Contracted to python-dev-04 (REQUEST 01a2387a, j1141 blocked on it, 2026-12-02).
**Why:** three greens after a red do not close a scheduled-red job when no
commit touched the failing file; see [[scheduled-red-check-attempts]].
**How to apply:** when the same assertion recurs, look for this race first.

*References: scheduled-red-check-attempts*

*Anchors: `tests/test_process.py::case_group_ends_setsid_helper`*

*Observed 2026-12-02 (fabric-coordinator)*
