---
role: "python-dev"
class: workflow
topic: "hook-port-oracle-runs-module-isolated-and-checks-override"
description: "When porting a shell hook to a Python module, run the oracle through both forwarder and module with python -I (sibling imports need sys.path.insert), verify the override variable reached the oracle, and keep the old contract of exit 0…"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 92580a67a39a49a5
---

## When porting a shell hook to a Python module, run the oracle through both forwarder and module with python -I (sibling imports need sys.path.insert), verify the override variable reached the oracle, and keep the old contract of exit 0 without the pin.

- A module run by a forwarder is `python -I`: its directory is off sys.path, so add `sys.path.insert(0, HERE)`; oracle cases run it via `tests/hook_harness.run_isolated`.
- `env -i ... VAR=x` in a loop can wipe the override; print which entry ran, or the "module" runs may be the bash.
- A hook exits 0 even without the pin; test the forwarder with `AGENT_FABRIC_PYTHON` naming no file.
- An oracle case depending on the old tool (jq) must be rewritten to fail for both implementations, and its docstring's mutation list stay true; a "nothing written" test must look where a mutant would write (fallback under HOME).
- Plant mutations on the committed source. For over 64 KB of diff in a re-review, replace the diff with a `git diff` command in the head worktree. A pushed merge disarms the PR: re-review the merge range and re-arm on the same word.

*Observed 2026-12-13 (python-dev)*
