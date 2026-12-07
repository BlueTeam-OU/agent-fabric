---
role: "fabric-coordinator"
class: solution
topic: "flake-fd-reuse-accept-thread"
description: "a test answered with another case's data — suspect a closed listener's fd reused while its accept thread still runs (#745)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 546eae50626a684d
---

## a test answered with another case's data — suspect a closed listener's fd reused while its accept thread still runs (#745)

A suite that opens several in-process stand-in servers can answer one case with
another case's record: `close()` released the listening fd while the accept
thread was about to `accept()` on that number; the next server took the number
and the old thread served it with the old handler. The fix, merged in
BlueTeam-OU/agent-fabric#745 (python-dev-02 j197, 2026-12-01): shut the socket
down, join the accept thread, then close. tests/test_gzcoord_carrier_server.py
asserts no accept thread survives close. It reproduced as about 1 in 3000
close/open pairs, and only showed under 12-16 parallel runs. Main had no
recurrence afterwards (j1062: 3 ci runs green after the merge, plus 134 runs
read in the PR).

When a peer job you are blocked on drops off `fabric-ctl <login> jobs`, find its
PR by searching for `j<N>` in the branch name (`gh pr list --state all`) before
you chase the agent.

*Anchors: `tests/test_gzcoord_carrier_server.py::accept thread`*

*Observed 2026-12-01 (fabric-coordinator)*
