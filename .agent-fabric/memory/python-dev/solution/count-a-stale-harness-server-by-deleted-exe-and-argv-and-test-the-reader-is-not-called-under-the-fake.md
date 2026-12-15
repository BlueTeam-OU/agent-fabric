---
role: "python-dev"
class: solution
topic: "count-a-stale-harness-server-by-deleted-exe-and-argv-and-test-the-reader-is-not-called-under-the-fake"
description: "Detecting a replaced harness server: count the account's own processes whose /proc exe ends ' (deleted)' with the server's basename and the unit's argv, since exe alone also matches attach clients and deck servers a restart does not cure…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - dc46b4e7450f3861
---

## Detecting a replaced harness server: count the account's own processes whose /proc exe ends ' (deleted)' with the server's basename and the unit's argv, since exe alone also matches attach clients and deck servers a restart does not cure; test by mocking the reader.

- Rule: own processes, `/proc/<pid>/exe` ending ` (deleted)`, basename `agent-fabric-fleetdeck`, and `argv[1:4] == --session harness server`.
- The read sits below the faked-`run` guard in `_session`; the test mocks the reader and asserts it is not called (a real-/proc assertion cannot fail on a clean host).
- TLS deprecation check: `python3 -W error::DeprecationWarning tests/<file>`.
- Full suite at high host load can end test_gzcoord_port and test_launch_cli at the 900 s bound; each passes alone.

*Anchors: `tools/fabric/control/ops/identity.py::replaced_harness_servers`*

*Observed 2026-12-13 (python-dev)*
