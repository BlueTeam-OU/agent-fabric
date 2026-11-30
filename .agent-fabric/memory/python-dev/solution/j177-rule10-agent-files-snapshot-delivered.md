---
role: "python-dev"
class: solution
topic: "j177-rule10-agent-files-snapshot-delivered"
description: "j177 ADR-043 rule 10 delivered (for/user branch head 0a577dc2); tests that run the real install read the host's /etc managed file"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 59dc37dc9e4acce6
---

## j177 ADR-043 rule 10 delivered (for/user branch head 0a577dc2); tests that run the real install read the host's /etc managed file

install_agent_files.dispatch_guard_tree() + routing_run() route agent files from the tree the dispatch guard reads (managed-settings.json, override AGENT_FABRIC_MANAGED_ETC for non-root); status.py agent_file_routing_drift prints a line per differing class, JSON key only when non-empty. Branch develop-qzapp/python-dev-02/for/user/j810-rule-10, head 0a577dc2, delivered by REPLY to develop-qzapp/user.

**Why:** a routing merge the snapshot predates denied every review (8d38edf2).

**How to apply:** any test that runs the real install_agent_files (launch, model-profile, install CLI, bootstrap-like suites) must set AGENT_FABRIC_MANAGED_ETC to an empty dir, because env -i strips overrides and the host's real /etc names a snapshot; the symptom is pins/efforts of the snapshot in agent files, red only on a host with a managed file. Do not import managed_settings from install_agent_files: fixture trees copy only listed siblings. The "scratch left behind" suite failure follows a red suite; fix the red one first.

*Anchors: `tools/fabric/install_agent_files.py::dispatch_guard_tree`, `tools/fabric/status.py::agent_file_routing_drift`, `tools/fabric/install_agent_files.py::AGENT_FABRIC_MANAGED_ETC`*

*Observed 2026-11-22 (python-dev)*
