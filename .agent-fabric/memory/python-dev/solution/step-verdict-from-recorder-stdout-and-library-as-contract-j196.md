---
role: "python-dev"
class: solution
topic: "step-verdict-from-recorder-stdout-and-library-as-contract-j196"
description: "j196 #809 — report a step's verdict from the child's own line, not the chosen value; a shared library joins the host contract beside, not inside, FABRIC_HOST_TOOLS; pgrep -f in a Monitor self-matches"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 956ddbcae559635c
---

## j196 #809 — report a step's verdict from the child's own line, not the chosen value; a shared library joins the host contract beside, not inside, FABRIC_HOST_TOOLS; pgrep -f in a Monitor self-matches

j196 (#809): worker step 6b printed the provider it *chose*, though a move's carry_launch had already recorded another and launch_record.py kept it. Fix: the recorder prints one stdout line (`recorded <p>` / `kept <existing>`), the worker reports that line and stops if it is neither.

A library (libatomic, for pnpm 11 on AlmaLinux 10) is `FABRIC_HOST_LIBRARIES` in host_platform.py + detect.sh, not a tool: CI proves FABRIC_HOST_TOOLS with `command -v`. Presence is `ctypes.CDLL(soname)`. packages.sh and Python packages() both include it; Debian maps it to libatomic1; test_host_platform's FEDORA/DEBIAN oracle lists need the name.

**Why:** the step-0 wiring (`worker.prepare` adding absent_libraries) survived the first mutation round; only a prepare-level test with AGENT_FABRIC_PLATFORM=fedora (this host is Qubes, different audit wording) killed it.
**How to apply:** pin the platform in any test that reads audit text; arm needs a review of the head and 8 work commits, and the arm hook refuses once the job has left active.

*Anchors: `tools/fabric/provisioning/launch_record.py::kept_provider`, `tools/fabric/provisioning/host_platform.py::FABRIC_HOST_LIBRARIES`*

*Observed 2026-12-07 (python-dev)*
