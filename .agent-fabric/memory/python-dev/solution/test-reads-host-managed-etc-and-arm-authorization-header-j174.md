---
role: "python-dev"
class: solution
topic: "test-reads-host-managed-etc-and-arm-authorization-header-j174"
description: "j174 #749 — an in-process test that reaches install_agent_files reads the host's /etc/claude-code unless it sets AGENT_FABRIC_MANAGED_ETC; arm authorization is a header line"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 08d8b90e6988bd61
---

## j174 #749 — an in-process test that reaches install_agent_files reads the host's /etc/claude-code unless it sets AGENT_FABRIC_MANAGED_ETC; arm authorization is a header line

j174 (#749 merged): `tests/test_launch.py`'s "class block crashes --print" case failed on any host with /etc/claude-code/managed-settings.json when run by hand, because `print_report` calls `install_agent_files.dispatch_guard_tree()` and takes the managed-snapshot path (no `effort_phrase` call). tests/run.py sets `AGENT_FABRIC_MANAGED_ETC` for CI; a test file that runs in-process owns it too (root ignores it). Diagnose by printing the captured stdout, not only the exit code.

`resume.py cwd_of` must stay the same algorithm as `launcher/session.py transcript_cwd` (latest absolute cwd, last 1 MiB); a test compares both on one file.

Arm under 8 work commits on a security-boundary change: the owner's reply must carry `AUTHORIZES: <repo>#N@<sha>` as a header line (a line in the body grants nothing, send warns); then `fabric-pr arm N --authorization <reply id> --basis "owner's word, …"`.

Carried, not fixed: NUL byte in a transcript cwd makes both `own_dir` raise ValueError; `resume.py transcript_of` stat race on a vanished transcript. `tests/test_drift.py` FabricStatus inbox case fails while the session's own inbox watch is live (not checked on clean main).

*Anchors: `tests/test_launch.py::AGENT_FABRIC_MANAGED_ETC`, `tools/fabric/resume.py::TAIL_BYTES`*

*Observed 2026-12-01 (python-dev)*
