---
role: "python-dev"
class: solution
topic: "roots-root-is-operator-engine-is-engine"
description: "roots helpers — an explicit root= is the OPERATOR tree, engine= is the engine's; handing the engine as root= works only through step B's shims (j179)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bb10b76d924c91d8
---

## roots helpers — an explicit root= is the OPERATOR tree, engine= is the engine's; handing the engine as root= works only through step B's shims (j179)

After ADR-045 step B, `roots.<helper>(root=X)` reads `X/<path>` as an operator tree, `engine=X` reads `<X>/operator/<path>` (or the exported AGENT_FABRIC_OPERATOR). `root=layout.FABRIC_ROOT` (assembler/report.py) and `owner_role`'s `root=root` (guards/commit_hooks.py) passed the engine as the operator and read the top-level shim; a fixture that lays the shim hides it. tests/test_roots_seam refuses `root=FABRIC_ROOT` now; the coordinator fixed owner_role.

Checked and right as they are (root=/fabric is an operator tree by contract, no non-test caller passes one): persona.agents/find, arm_policy.fleet_policy/load, secretstore/roles._locale_keys. hostexec.py deliberately ignores the exported operator: roots.hosts_registry(environ={}, engine=ROOT).

`tests/instance_fixtures.strip_instance` removes operator/ since 9f7a2fe9; a stripped run of the 22 DELIBERATE/STRIPPED_RED files gave 20 "red, deliberate", 2 ok.

**Why:** the move-plan rule "no reader depends on a shim"; shims hide exactly this class.
**How to apply:** when a reader passes a tree to roots, ask which tree it is; a test for a new reader needs a fixture WITHOUT the top-level shim. A converted test (path join to roots helper) must move from DELIBERATE to STRIPPED_RED in tests/test_tests_read_fixtures.py. See [[j175-step-b-fixtures-state]].

*References: j175-step-b-fixtures-state*

*Anchors: `tools/fabric/roots.py::operator_root`, `tests/test_roots_seam.py::ENGINE_AS_OPERATOR`, `tests/instance_fixtures.py::strip_instance`*

*Observed 2026-11-23 (python-dev)*
