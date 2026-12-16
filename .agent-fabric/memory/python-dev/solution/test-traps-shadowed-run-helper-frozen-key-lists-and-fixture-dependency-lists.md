---
role: "python-dev"
class: solution
topic: "test-traps-shadowed-run-helper-frozen-key-lists-and-fixture-dependency-lists"
description: "Test traps when adding a control op or module: a test helper named run shadows TestCase.run so the body never executes, new top-level parse_args keys break the frozen test, fixture fabrics copy dependency lists by name, status --json keys…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7a7d06576ee92f32
---

## Test traps when adding a control op or module: a test helper named run shadows TestCase.run so the body never executes, new top-level parse_args keys break the frozen test, fixture fabrics copy dependency lists by name, status --json keys are frozen.

- A test helper named `run` shadows unittest's `TestCase.run`; the case body silently never runs (a surviving mutation is how it shows). Name helpers otherwise.
- A new top-level key in `parse_args`' default dict breaks `tests/test_control_frozen.py`: add keys only when given.
- The fixture fabric in `tests/test_launch_cli.py` copies jobs.py's dependency list by name: a new module jobs.py imports must be added there.
- status.py's frozen `--json` key list is in `tests/test_fabric_status.py`; a new status key needs it updated.
- One reader for a state (e.g. `tools/fabric/hold_view.py`): turn `SystemExit`/`OSError` from the raw reader into an "unreadable" value that counts as the restrictive state (held), never as absent.
- The job-copy guard refuses a chained `git commit` whose command carries `$HOME` (e.g. `env -i HOME="$HOME"`): split the calls.

*Anchors: `tests/test_control_frozen.py`, `tests/test_launch_cli.py`, `tests/test_fabric_status.py`*

*Observed 2026-12-13 (python-dev)*
