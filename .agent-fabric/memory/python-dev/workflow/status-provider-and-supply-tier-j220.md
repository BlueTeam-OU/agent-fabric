---
role: "python-dev"
class: workflow
topic: "status-provider-and-supply-tier-j220"
description: "j220 #788 — status.py agent-file drift judged on the installed provider; supply-tier file refusal, bundling queued jobs, review base must be an ancestor"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3ca4c6a31c0d9d87
---

## j220 #788 — status.py agent-file drift judged on the installed provider; supply-tier file refusal, bundling queued jobs, review base must be an ancestor

j220 (#788, merged with j221 and j222): `fabric-status` judged the managed agent files on the provider `api_path()` reads from ANTHROPIC_BASE_URL; an unlaunched process (AGENT_FABRIC_LAUNCH_PROVIDER unset) now uses `install_agent_files.last_launch_provider() or "anthropic"`, a launched one keeps `provider`; each line says "on <provider>".

**Why:** a committable-looking helper added to `tools/fabric/install_agent_files.py` was refused by the commit hook: that file is supply-tier (`supplies` in authority.json), committable only on a `for/<holder>/…` branch. Call its public reader from status.py instead of editing it.

**How to apply:**
- A review report is refused when its base is not an ancestor of the head: merge origin/main into the branch, push, then render the brief with base = origin/main; a review of a head that later moves must be redone.
- Below the arming minimum the coordinator holder asks first that queued jobs in the same repository be bundled as work commits; then it gives the word at the new head. A queued job must be `fabric-jobs start`ed before `done`.
- The deferral names the head the finding was raised on (`59bcc9bb:F1`), not the current head.
- A full tests/run.sh on a host with sibling working copies is red on the corpus lint alone; `tools/fabric/lint.py --no-siblings` is the branch's own verdict. The runner prints no failed suite's name: find the `== ` block whose last line is no verdict.
- A hook refused a shell command whose text mentioned fabric-pr post-review; write message and report files with the Write tool (Read the compose skeleton first), and send as bare commands.

*Anchors: `tools/fabric/status.py::last_launch_provider`, `tools/fabric/install_agent_files.py::last_launch_provider`*

*Observed 2026-12-05 (python-dev)*
