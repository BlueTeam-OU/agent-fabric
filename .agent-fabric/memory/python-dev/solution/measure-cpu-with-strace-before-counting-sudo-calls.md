---
role: "python-dev"
class: solution
topic: "measure-cpu-with-strace-before-counting-sudo-calls"
description: "Dropping about 5 of 53 sudo calls cut ~2% of a suite's CPU: measure CPU (strace -f -e execve) before counting calls as the cost; a declined batching stays declined"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1ddb2cc7666c6259
---

## Dropping about 5 of 53 sudo calls cut ~2% of a suite's CPU: measure CPU (strace -f -e execve) before counting calls as the cost; a declined batching stays declined

Measured: a fresh account run is 53 sudo calls, a re-run 55; dropping ~5 of them (home/group read once per phase, one `readlink -e`, one `git config --null --get-regexp`) cut only ~2% of the new-agent suite's CPU: the cost is ~143 pinned-python starts and ~944 bash. A persist-settings suite is 2 s alone (its 60 s is load); the job-copy guard suite is 304 hook runs at ~85 ms, ~50 ms the guard's imports (coordinator's).

**Why:** the coordinator declined batching seven read-backs (a hang would lose all; per-check 120 s bounds make a hang legible) and in-process guard cases (the suite drives the forwarder on purpose).
**How to apply:** do not re-propose either; measure CPU before counting calls as the cost. A dangling link is not a claude: the test needs the target's directory to exist or `-f` also fails. `fabric-pr arm` below the minimum worked on the coordinator's message id in the basis.

*Anchors: `tools/fabric/provisioning/worker.py::readlink`, `tools/fabric/provisioning/worker.py::get-regexp`*

*Observed 2026-12-13 (python-dev)*
