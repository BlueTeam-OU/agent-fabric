---
role: "fabric-coordinator"
class: solution
topic: "status-agent-file-drift-provider-mismatch"
description: "fabric-status \"agent files ... differs from the snapshot\" outside a session can be a provider mismatch, not drift"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric-j5-gzcoord-host-addressed-messages-for-host"
derived_from:
  - 160d93b65be921b4
---

## fabric-status "agent files ... differs from the snapshot" outside a session can be a provider mismatch, not drift

fabric-status's "agent files <class>: ... (file) vs ... (snapshot)" lines judge the class files against the provider
of the *process* (status.py api_path reads ANTHROPIC_BASE_URL; unset = anthropic). install_agent_files writes them for
AGENT_FABRIC_LAUNCH_PROVIDER, else <state>/agents/<login>/launch-provider.json, else anthropic. A login provisioned with
`new_agent.py --no-claude-account` and no profile launch_provider gets openrouter recorded
(provisioning/launch_record.choose), so a plain-shell fabric-status on it shows false drift: code-review on the deepseek
pin, code-low low, code-medium/code-high high. The suggested `fabric-ctl all upgrade fabric` will not clear it.

Check: `routing.py --fabric <snapshot> pins|efforts --provider openrouter --role <r> --agent <login>` against the lines.
Found on fabric-probe-h2, 2026-12-04 (job j20). Fix requested from python-dev-03, REQUEST 01a241aa.

*Anchors: `tools/fabric/status.py::agent_file_routing_drift`, `tools/fabric/install_agent_files.py::last_launch_provider`, `tools/fabric/provisioning/launch_record.py::def choose`*

*Observed 2026-12-04 (fabric-coordinator)*
