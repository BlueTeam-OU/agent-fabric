---
role: "fabric-coordinator"
class: workflow
topic: "single-test-file-runner"
description: "how to run one tests/*.py file quickly — some are unittest modules, some plain scripts; no pytest on the host"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 96ee855482456f3a
---

## how to run one tests/*.py file quickly — some are unittest modules, some plain scripts; no pytest on the host

No pytest on develop-qzapp. A tests/test_*.py file is either a unittest
module (`python3 -m unittest tests.test_gzcoord_carrier_fix` → "Ran N
tests") or a plain script that prints ok/FAIL and exits 1 on failure
(`python3 tests/test_gzcoord_i18n.py`; unittest reports "NO TESTS RAN"
for it, which is not a pass). Set AGENT_FABRIC_ROOT=$PWD in a job copy.
Seen on j992 (2026-11-20). See [[tests-and-suite]].

*References: tests-and-suite*

*Observed 2026-11-20 (fabric-coordinator)*
