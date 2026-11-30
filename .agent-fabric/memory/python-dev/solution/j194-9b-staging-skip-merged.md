---
role: "python-dev"
class: solution
topic: "j194-9b-staging-skip-merged"
description: "j194 new_agent 9b skips only when the ADR-048 staging path is absent (lstat); #732 merged; arm and hook traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c67ee07e0b77d7af
---

## j194 new_agent 9b skips only when the ADR-048 staging path is absent (lstat); #732 merged; arm and hook traps

#732 merged 2026-11-29 (fe9c5045): `operator_ssh` in tools/fabric/provisioning/worker.py lstats `ssh_add_login.DEFAULT_STAGE` as the invoking account; only ENOENT/ENOTDIR is said and skipped, any other OSError or a hit goes to the script (whose refusal stops the run). A first version used `sudo -n test -d`, which read every failure (sudo refusal, timeout) as "absent": the review caught it (unknown is never absent).

**Why:** an sshd pin means the coordinator reaches the host (fabric-h2, AlmaLinux, no /rw); only the Qubes deck's ssh-operator.sh makes the staging.

**How to apply:** carried P3: ssh_add_login.py module docstring says "whose staging exists", exact is "not absent". Traps: provisioning PRs under 8 work commits arm only with the coordinator's AUTHORIZES@head (`--authorization <id>`); `fabric-review brief` needs `repository:` as a local path and `card_base:` on a re-review; the PreToolUse hook blocks any Bash call after a review hand-back until `fabric-pr post-review` has run (write the report with Write, post bare); `fabric-jobs deliver` refuses a merged PR, use `done`. Related: [[j190-rule13-040-live-check-done]].

*References: j190-rule13-040-live-check-done*

*Anchors: `tools/fabric/provisioning/worker.py::operator_ssh`, `tools/fabric/provisioning/ssh_add_login.py::DEFAULT_STAGE`*

*Observed 2026-11-29 (python-dev)*
