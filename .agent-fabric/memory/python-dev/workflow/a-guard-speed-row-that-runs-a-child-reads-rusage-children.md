---
role: "python-dev"
class: workflow
topic: "a-guard-speed-row-that-runs-a-child-reads-rusage-children"
description: "A guard speed row that runs the hook as a child cannot use process_time(): read RUSAGE_CHILDREN around the run; a mutation must burn MORE than the bound"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a1327ade185cefe6
---

## A guard speed row that runs the hook as a child cannot use process_time(): read RUSAGE_CHILDREN around the run; a mutation must burn MORE than the bound

- A guard speed row that runs the hook as a child cannot use `time.process_time()`: read `resource.getrusage(RUSAGE_CHILDREN)` user+system before and after `subprocess.run`. In-process rows use `process_time()`.
- Fix the class: the full run's red was a third file not named in the request; grep `monotonic` in all `*guard*` tests, leave rows testing a real wait or deadline.
- A mutation (busy-loop in the guard) must burn MORE than the bound; a 0.5 s burn stayed green under 2-3 s bounds and proved nothing. Condition it on input size to keep the suite fast.
- `tests/run.sh` with the session's `AGENT_FABRIC_ROOT` red a control test (pin version read from the main checkout); `env -u AGENT_FABRIC_ROOT tests/run.sh` is CI's shape. Corpus lint also goes red from a sibling checkout's INDEX drift: not the branch's.
- Guard tests are a security boundary: under 8 work commits arms only on the coordinator's AUTHORIZES; `fabric-review brief` wants `repository:` a local path.

*Observed 2026-12-13 (python-dev)*
