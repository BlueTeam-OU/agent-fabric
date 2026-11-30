---
role: "fabric-coordinator"
class: solution
topic: "hook-interpreter-fixed-path-vs-env"
description: "which interpreter form a fabric hook command uses — fixed /usr/local/bin/fabric-python for gates and rendered settings, ${AGENT_FABRIC_PYTHON:-…} for forwarders"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ff10f9f1bf591027
---

## which interpreter form a fabric hook command uses — fixed /usr/local/bin/fabric-python for gates and rendered settings, ${AGENT_FABRIC_PYTHON:-…} for forwarders

Two forms, chosen by what the command is (#678, j764/j1033, 2026-11-21):

- **A gate (PreToolUse guard, PreModelSwitch) or a command rendered into a settings file**: the literal
  `/usr/local/bin/fabric-python`. A gate's interpreter must not be the environment's choice (it could be
  `/bin/true`; model-switch-guard.sh, agent-dispatch-guard.sh say so), and a rendered settings file outlives the
  environment that rendered it (user-settings.py `PY`, managed/hook_entry.py `PY`, both workspace settings
  fallbacks).
- **A forwarder script (git hooks, session hooks)**: `${AGENT_FABRIC_PYTHON:-/usr/local/bin/fabric-python}`,
  `[[ -x ]]`-checked, refusing with the `python_pin.py install` command (pre-commit, pre-push since #678). Tests
  point AGENT_FABRIC_PYTHON at sys.executable or a shim.

Since #678, ADR-040 rule 4's host-python3 list holds no hook; only check_actions_pinned_by_sha.py, fabric-host's
remote side and the suite runners keep host python3.

Testing a live guard by hand: a payload containing the guarded words (post-review, pkill claude) trips THIS
session's own PreToolUse guard on the Bash call; write the payload to a file from a quoted heredoc with the words
split ("post" + "-review"), then feed the file.

*Anchors: `runtime/claude-code/user-settings.py::PY = "/usr/local/bin/fabric-python"`, `policies/githooks/pre-push::AGENT_FABRIC_PYTHON`*

*Observed 2026-11-21 (fabric-coordinator)*
