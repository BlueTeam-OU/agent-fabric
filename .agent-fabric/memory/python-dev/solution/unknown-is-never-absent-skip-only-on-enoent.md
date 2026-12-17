---
role: "python-dev"
class: solution
topic: "unknown-is-never-absent-skip-only-on-enoent"
description: "A precondition skip must fire only on a positively-known absence (lstat ENOENT/ENOTDIR as the invoking account); any other failure (sudo refusal, timeout, other OSError) is unknown and goes to the step that refuses, never read as absent."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b345be567cd0bef4
---

## A precondition skip must fire only on a positively-known absence (lstat ENOENT/ENOTDIR as the invoking account); any other failure (sudo refusal, timeout, other OSError) is unknown and goes to the step that refuses, never read as absent.

new_agent step 9b skips the ssh-add staging only when `ssh_add_login.DEFAULT_STAGE` is absent: `operator_ssh` lstats it as the invoking account and says and skips only on ENOENT/ENOTDIR. A first version used `sudo -n test -d`, which treated every failure as "absent"; review caught it. Rationale: an sshd pin means the coordinator reaches the host (no /rw); only the Qubes deck's ssh-operator.sh makes the staging.

**How to apply:** design skips from lstat-style probes whose errors are distinguishable; word docs as "not absent", not "exists". Provisioning PRs under 8 work commits arm only with `--authorization <id>`. `fabric-jobs deliver` refuses a merged PR; use `done`.

*Anchors: `tools/fabric/provisioning/worker.py::operator_ssh`, `tools/fabric/provisioning/ssh_add_login.py::DEFAULT_STAGE`*

*Observed 2026-12-13 (python-dev)*
