---
role: "python-dev"
class: solution
topic: "stopped-suite-run-keeps-host-lease-kill-by-pid"
description: "TaskStop on tests/run.sh leaves the child python run holding the host suite lease, so the next run waits for it; kill the python3 tests/run.py and run_python_suites.py pids by exact pid, never one of this session's own tree."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 154f893d5a88ae80
---

## TaskStop on tests/run.sh leaves the child python run holding the host suite lease, so the next run waits for it; kill the python3 tests/run.py and run_python_suites.py pids by exact pid, never one of this session's own tree.

Symptom: after stopping a full-suite run, the next `tests/run.sh all` waits on the host lease (up to an hour). Cause: the orphaned `python3 tests/run.py` / `run_python_suites.py` children keep running.

**How to apply:** find them and kill by exact pid; never kill a pid belonging to this session's own process tree (use TaskStop for that). A run under heavy load can go red in several suites that are each green alone: rerun those alone. A fast-forward of the tree during a run means it was not one clean tree; rerun.

*Anchors: `tests/run_python_suites.py::main`*

*Observed 2026-12-13 (python-dev)*
