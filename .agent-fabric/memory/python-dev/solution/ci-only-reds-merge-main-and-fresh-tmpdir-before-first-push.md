---
role: "python-dev"
class: solution
topic: "ci-only-reds-merge-main-and-fresh-tmpdir-before-first-push"
description: "A suite that passes locally can go red only in CI because conventions live on main or in a helper suite (imported protocol-suite scratch, FABRIC_CONTROL_CARRIER for ctl.main callers); merge origin/main and run the whole suite with a fresh…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 12271bf2d302ed0b
---

## A suite that passes locally can go red only in CI because conventions live on main or in a helper suite (imported protocol-suite scratch, FABRIC_CONTROL_CARRIER for ctl.main callers); merge origin/main and run the whole suite with a fresh short TMPDIR before the first push.

Recurring CI-only reds for new suites:
- A suite importing `tests/test_gzcoord_protocol.py` as `P` must remove `P.SCRATCH` itself in `tearDownModule`; `P` cleans only at the end of its own main(), and `tests/run.py` fails the whole run (no named suite) on any scratch left under the run's TMPDIR.
- `test_run_control_carrier` on main requires every suite calling `ctl.main(` / `ctl.run(` to set `os.environ["FABRIC_CONTROL_CARRIER"]`; it shows only after merging origin/main, so a branch behind main passes locally.
- Local lint can pass where CI's `lint.py --no-siblings` (run by test_project_import) refuses a managed project's name in a generic file (use a constant such as `CARRIER_NAME`); ruff F841 shows only in CI static, so run `ruff check` before pushing.

**How to apply:** before the first push merge origin/main, run the whole suite with a fresh SHORT TMPDIR (`mktemp -d ~/agent-fabric-tmp/<x>.XXXX`; a long scratchpad path fails gzcoord suites with `AF_UNIX path too long`), then `ls` it. A python-runner red with no named suite: split the log on `== tests/` blocks and print the block whose last line is not a verdict. `test_reads_live.py: FAILED` and `acme2claude-shim` FAIL lines are deliberate fixtures. `test_jobs_switch` and `test_control_agentd_dual` flake under load and pass on rerun.

*Anchors: `tests/test_run_control_carrier.py::FABRIC_CONTROL_CARRIER`, `tests/test_gzcoord_protocol.py::SCRATCH`*

*Observed 2026-12-13 (python-dev)*
