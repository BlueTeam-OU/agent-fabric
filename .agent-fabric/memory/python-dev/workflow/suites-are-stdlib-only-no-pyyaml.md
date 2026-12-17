---
role: "python-dev"
class: workflow
topic: "suites-are-stdlib-only-no-pyyaml"
description: "tests in agent-fabric import only the standard library; PyYAML is no fabric dependency and fails CI on clean hosts"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 89973ec56ba21463
---

## tests in agent-fabric import only the standard library; PyYAML is no fabric dependency and fails CI on clean hosts

A test I wrote (tests/test_ci_operator_step_order.py, j232) imported `yaml`; it passed on this host and went red in CI (platform-smoke, almalinux, stripped jobs: ModuleNotFoundError: yaml). The coordinator replaced it with a stdlib loader on PR 860.

**Why:** no host provisions PyYAML; the request text said "PyYAML as the other workflow tests do", but no test in tests/ imports it (I grepped `import yaml` and found none, and did not stop on that).

**How to apply:** before importing any third-party module in a test, check that a sibling test already does and that CI's clean legs provide it; run new tests with `tests/stripped_run.py` or a clean interpreter, not only the host python. When a request's premise ("as the others do") finds no match in the tree, say so rather than proceed. See [[stripped-copy-before-push]].

*References: stripped-copy-before-push*

*Anchors: `tests/test_ci_operator_step_order.py::import yaml`*

*Observed 2026-12-10 (python-dev)*
