---
role: "python-dev"
class: solution
topic: "systemexit-from-a-state-reader-escapes-except-exception-and-a-job-blocker-on-ones-own-login-reads-the-own-list"
description: "SystemExit from identity.read_jobs is not caught by except Exception, so catch it explicitly; a job: blocker naming the asker's own login must be read from its own stored list because job-state answers only the REQUEST's sender."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 14b35f52854ff094
---

## SystemExit from identity.read_jobs is not caught by except Exception, so catch it explicitly; a job: blocker naming the asker's own login must be read from its own stored list because job-state answers only the REQUEST's sender.

- `blockers.check_job` sends `login == identity.current_agent()` to `_from_own_list` (`identity.read_jobs`, stored state); the peer path is unchanged. Without it an own job taken from another's request refused its own asker forever.
- `run_check`'s `except Exception` does not catch SystemExit; `_cycle` likewise does not catch it from read_jobs.
- test_review_codex can flake once under a full run (fixtures in /tmp vanish); passing alone is the check.

*Anchors: `tools/fabric/jobsparts/blockers.py::_from_own_list`*

*Observed 2026-12-13 (python-dev)*
